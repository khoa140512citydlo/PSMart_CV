"""Serve the local inspection workspace alongside the locked V3 and V3.1 APIs."""

import argparse
import asyncio
from contextlib import asynccontextmanager, suppress
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from .bootstrap import project_path
from .inspection_store import HistoryError, InspectionStore
from .v31 import web


def storage_folder(root, qa_dir):
    """QA runs always have their own database, never the live inspection history."""
    base = project_path(root, 'runtime/shelf_monitor')
    if qa_dir is None:
        return base
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', qa_dir) or Path(qa_dir).is_reserved():
        raise ValueError('Tên thư mục thử không hợp lệ.')
    return project_path(base, 'qa/' + qa_dir)


def create_app(root=None, *, device='auto', qa_dir=None):
    if root is None:
        root = web.start()
    from fastapi import FastAPI, Request
    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import FileResponse, JSONResponse, Response
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from fastapi.staticfiles import StaticFiles

    upstream = web.create_app(root, device=device)
    templates = project_path(root, 'templates/shelf_monitor')
    history = InspectionStore(storage_folder(root, qa_dir))
    # Reuse both mounted handlers and their original registries, including upload
    # bounds, model selection, inference locks, orientation and error semantics.
    services = {r.path: r.app for r in upstream.routes if r.path in ('', '/v31')}

    async def evict_previews():
        while True:
            await asyncio.sleep(60)
            await run_in_threadpool(history.expire)

    @asynccontextmanager
    async def lifespan(app):
        # Mounted applications do not have their lifespan run automatically.
        async with upstream.router.lifespan_context(upstream):
            app.state.samples = {item[2]: code for code, item in services[''].state.sample_gallery.items()}
            task = asyncio.create_task(evict_previews())
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
                history.clear_pending()

    app = FastAPI(title='PS MART Shelf AI', lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    app.state.history = history
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1', 'testserver'])

    @app.exception_handler(HistoryError)
    async def invalid_request(request, exc):
        return JSONResponse({'detail': {'code': exc.code, 'message': str(exc)}},
                            status_code=exc.status, headers=web.NO_STORE)

    async def run_store(method, *args):
        try:
            return await run_in_threadpool(method, *args)
        except (sqlite3.Error, OSError, ValueError) as exc:
            raise HistoryError(503, 'history_unavailable',
                               'Không thể truy cập lịch sử trên máy. Kiểm tra ổ đĩa rồi thử lại.') from exc

    def register_inference(prefix, service):
        handler = next(r.endpoint for r in service.routes if r.path == '/api/detect')

        @app.post(prefix + '/api/detect')
        async def detect(request: Request, model: str | None = None):
            source = sha256()

            async def receive():
                message = await request.receive()
                source.update(message.get('body', b''))
                return message

            # Stream the original body exactly once through the frozen upload validator.
            child_request = Request(dict(request.scope, app=service), receive)
            result = await handler(child_request, model)
            digest = source.hexdigest()
            sample = app.state.samples.get(digest)
            claimed = request.headers.get('X-Shelf-Sample')
            if claimed and sample != claimed:
                raise HistoryError(422, 'sample_mismatch', 'Ảnh không khớp mẫu Policenta đã chọn.')
            token = await run_store(history.remember, result, digest, sample)
            return JSONResponse(dict(result, inspection_token=token, sample_id=sample), headers=web.NO_STORE)

    for prefix, service in services.items():
        register_inference(prefix, service)

    @app.get('/api/inspections')
    async def list_inspections():
        items = await run_store(history.list_items)
        return JSONResponse({'qa': qa_dir is not None, 'items': items}, headers=web.NO_STORE)

    @app.post('/api/inspections')
    async def save_inspection(request: Request):
        if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
            raise HistoryError(415, 'json_required', 'Hãy gửi thông tin lượt kiểm tra ở định dạng JSON.')
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 32768:
                raise HistoryError(413, 'record_too_large', 'Thông tin lượt kiểm tra quá lớn.')
            body.extend(chunk)
        try:
            data = json.loads(body)
        except (ValueError, RecursionError) as exc:
            raise HistoryError(422, 'invalid_json', 'Thông tin lượt kiểm tra không hợp lệ.') from exc
        return JSONResponse(await run_store(history.save, data), headers=web.NO_STORE)

    @app.get('/api/inspections/{key}')
    async def inspection(key: str):
        return JSONResponse(await run_store(history.detail, key), headers=web.NO_STORE)

    @app.get('/api/inspections/{key}/image')
    async def image(key: str, thumbnail: bool = False):
        jpeg = await run_store(history.image, key, thumbnail)
        return Response(jpeg, media_type='image/jpeg', headers=web.NO_STORE)

    @app.delete('/api/inspections/{key}')
    async def delete(key: str):
        await run_store(history.delete, key)
        return JSONResponse({'deleted': key}, headers=web.NO_STORE)

    @app.get('/')
    def home():
        return FileResponse(templates/'index.html', media_type='text/html', headers=web.NO_STORE)

    class Assets(StaticFiles):
        def file_response(self, full_path, stat_result, scope, status_code=200):
            return FileResponse(full_path, stat_result=stat_result, status_code=status_code,
                                headers=web.NO_STORE)

    app.mount('/monitor', Assets(directory=templates/'static', check_dir=False), name='monitor')
    app.mount('/', upstream)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8767)
    parser.add_argument('--device', choices=('auto', 'cpu', '0'), default='auto')
    parser.add_argument('--qa-dir', help='Isolated local QA database name')
    args = parser.parse_args()
    root = web.start()
    import uvicorn

    app = create_app(root, device=args.device, qa_dir=args.qa_dir)
    uvicorn.run(app, host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()
