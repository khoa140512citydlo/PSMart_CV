"""Isolated V3.1 web registry. The original V2/V3 server and training ledger stay read-only."""

import argparse
from contextlib import asynccontextmanager
import json
import logging
from math import isfinite
import random
import statistics

from .. import web_demo as demo
from ..bootstrap import project_path
from ..build_public_v0 import read_csv
from ..policenta_detector_data import CLASS_NAMES_V3 as CLASSES, DATASET_V3
from ..web_development import ERROR_GROUPS, _curve
from ..web_evidence import _count, _locked_files, _metrics, _rate
from . import final, gate, study
from .evidence import DATA, LOCK, NAMES, OLD, REGISTRY, SEAL, check, key, read, sha, start, verify

LOGGER = logging.getLogger(__name__)
RELEASE = 'V3.1'
NO_STORE = {'Cache-Control': 'no-store'}
INVALID = (*demo.INVALID_ARTIFACT, IndexError, OverflowError)
STUDY_PLOTS = {f'baseline_{key}.png': 'image/png' for key in
               ('ablation','seeds','epochs','transfer','sizes','error_types')}
CHARTS = {**demo.REPORT_CHARTS, **STUDY_PLOTS, 'baseline_comparison.png': 'image/png',
          'baseline_comparison.pdf': 'application/pdf'}
MARKER = '<meta name="shelf-versions" content="/api/versions">'


def _latency(record, spec, val_ids):
    ids = random.Random(42).sample(val_ids, 40)
    check(record['checkpoint_sha256'] == spec['checkpoint_sha256'] and
          record['threshold'] == spec['threshold'] and record['seed'] == 42 and
          record['batch'] == 1 and record['split'] == 'val' and record['precision'] == 'fp32'
          and record['cuda_sync'] is True and record['warmup'] == 'first 5 repeated twice'
          and [s['image_id'] for s in record['samples']] == ids, 'Invalid V3.1 timing protocol')
    values = {}
    for field in ('model_ms', 'end_to_end_ms'):
        samples = [s[field] for s in record['samples']]
        check(all(isfinite(t) and t > 0 for t in samples), 'Invalid timings')
        q = statistics.quantiles(samples, n=20, method='inclusive')
        values[field] = dict(median=statistics.median(samples), p90=q[17], p95=q[18])
        check(values[field] == record[field], 'Timing differs from measured samples')
    return values


def _analysis(folder, selected, codes):
    analysis = read(folder / 'analysis.json')
    val = selected['metrics']
    check(analysis['dataset'] == DATASET_V3 and analysis['split'] == 'val' and
          tuple(analysis['class_names']) == CLASSES and analysis['iou'] == .5 and
          analysis['images'] == selected['validation_images'] and
          analysis['threshold'] == selected['threshold'], 'Wrong validation analysis')
    for field in ('tp', 'fp', 'fn', 'support', 'map50_95', 'map50', 'precision', 'recall', 'f1'):
        check(analysis['metrics'][field] == val[field], 'Different validation scores')
    errors, examples = {}, {}
    for side, kinds in ERROR_GROUPS.items():
        errors[side] = {k: _count(analysis['error_counts'][side][k]) for k in kinds}
        check(sum(errors[side].values()) == val[side], 'Inconsistent validation error counts')
    for kind, sample in analysis['examples'].items():
        side = sample['side']
        row = codes[sample['code']]
        check(sample['kind'] == kind and errors[side][kind] > 0 and row['image_id'] == sample['image_id'],
              'Unverified example, group or image')
        width, height = int(row['width']), int(row['height'])
        x1, y1, x2, y2 = sample['target' if side == 'fn' else 'prediction']
        check(0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height, 'Example outside image')
        examples[kind] = dict(side=side, code=sample['code'], box=[x1/width, y1/height, x2/width, y2/height])
    path = folder / 'thresholds.csv'
    digest = sha(path)
    check(analysis['sha256']['thresholds.csv'] == digest, 'Changed validation curve')
    points, best = _curve(path, digest, val['support'], selected['threshold'])
    check(all(best[k] == val[k] for k in ('precision', 'recall', 'f1')), 'Unverified threshold')
    return dict(errors=errors, examples=examples, curve=points)


def _learning(root, run, name, selected):
    t = selected['training']
    if name == 'ssdlite':
        path = project_path(run / name, root / t['history'])
        epochs = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
        scores = [row['validation_map50_95'] for row in epochs]
    else:
        scores = [row['metrics/mAP50-95(B)'] for row in t['history']]
    check(len(scores) == t['epochs_completed'] and 1 <= t['best_epoch'] <= len(scores) <= 30,
          'Invalid learning curve')
    return [_rate(v) for v in scores]


class Registry(demo.DemoModels):
    """Share only the V3 input set and inference implementation, never a fallback detector."""

    def __init__(self, root, device, dataset_verified):
        self.publishable = False
        self.prefer = False
        self.integrity = {}
        self.initial_check = dataset_verified
        self.arm = None
        super().__init__(root, demo.RUN_PATH, device, dataset_name=DATASET_V3, report_dir='deliverables/v31')

    def _v3_report(self, report_dir):
        self.model_ids = NAMES
        self.report_models = ()
        self.report_dir = project_path(self.root / 'deliverables', self.root / report_dir)
        root, reg, db = self.root, self.root / REGISTRY, self.root / DATA
        try:
            check(self.initial_check and sha(db/'lock.json') == LOCK, 'V3 data unavailable')
            lock = _locked_files(db, ('manifest.csv', 'ignore_regions.json', 'splits.json'))
            self.dataset_verified = True
            path = reg / 'pretest_seal.json'
            self.seal_hash = sha(path)
            check(sha(reg/'plan.json') == final.PLAN_HASH and self.seal_hash == read(reg/'seal_digest.json')['sha256'],
                  'V3.1 seal missing or changed')
            doc = read(path)
            gate.validate_seal(doc, read(db/'splits.json')['test'])
            check(doc['arm'] != 'smoke' and doc['seed'] == 42 and doc['dataset'] == DATA.as_posix()
                  and tuple(doc['class_names']) == CLASSES and doc['arm'] == read(reg/'choice.json')['arm']
                  and doc['default_model'] == max(NAMES, key=lambda n: study.rank(doc['models'][n])),
                  'Wrong V3.1 model choice')
            self.arm, self.default_model = doc['arm'], doc['default_model']
            for name in NAMES:
                try:
                    self._bind(name, doc, lock)
                except INVALID:
                    LOGGER.warning('Unverified V3.1 detector %s', name, exc_info=True)
            if len(self.checkpoints) == len(NAMES):
                self._export(doc, lock)
        except INVALID:
            LOGGER.warning('V3.1 report not available', exc_info=True)

    def _bind(self, name, doc, lock):
        root, db = self.root, self.root / DATA
        spec = doc['models'][name]
        run = project_path(root / 'outputs/train', root / spec['run'])
        check(run.name.startswith('v31_' + key(self.arm, name) + '_'), 'Run from a different version')
        for p in (run/'configuration.json', run/name/'selection.json', run/spec['checkpoint']):
            check(sha(project_path(run, p)) == doc['hashes'][p.relative_to(root).as_posix()], 'Changed source')
        cfg = read(run/'configuration.json')
        check(cfg['arm'] == self.arm and cfg['name'] == name and cfg['seed'] == 42 and cfg['purpose'] == 'train'
              and cfg['test_used'] is False and cfg['precision'] == 'fp32' and cfg['dataset'] == DATA.as_posix()
              and tuple(cfg['class_names']) == CLASSES and cfg['lock_sha256'] == LOCK
              and cfg['plan_sha256'] == final.PLAN_HASH and cfg['label'] == spec['label']
              and cfg['manifest_sha256'] == lock['metadata_sha256']['manifest.csv']
              and cfg['ignore_regions_sha256'] == lock['metadata_sha256']['ignore_regions.json'], 'Wrong input')
        validation = read(run/'validation_results.json')
        check(set(validation) == {name} and all(spec[k] == validation[name][k]
              for k in ('threshold','metrics','checkpoint','checkpoint_sha256')), 'Selection changed')
        self.checkpoints[name] = demo.validate_checkpoint(name, db, run, cfg['input_sizes'], validation)
        self.runs[name] = run

    def ready(self, model_id):
        try:
            cp = self.checkpoints.get(model_id)
            return bool(cp and sha(cp.path) == cp.digest and sha(self.root / DATA / 'lock.json') == LOCK
                        and sha(self.root / REGISTRY / 'pretest_seal.json') == self.seal_hash)
        except INVALID:
            return False

    def _export(self, doc, lock):
        root, reg, dest = self.root, self.root / REGISTRY, self.report_dir
        check(final.verified(root) == doc, 'Unregistered final comparison')
        files = []
        for filename in ('results_lock.json', 'timing_lock.json'):
            table = read(reg/filename)
            verify(root, table)
            self.integrity.update(table)
            files.append(reg/filename)
        receipt = reg/'v31_export.json'
        exported = read(receipt)
        check(set(exported) == {(dest/'metadata.json').relative_to(root).as_posix()},
              'Release receipt must identify exactly the V3.1 metadata')
        verify(root, exported)
        self.integrity[receipt.relative_to(root).as_posix()] = sha(receipt)
        metadata = read(dest/'metadata.json')
        check(metadata['dataset'] == DATASET_V3 and metadata['seed'] == 42
              and metadata['arm'] == self.arm and tuple(metadata['class_names']) == CLASSES
              and metadata['default_model'] == self.default_model
              and metadata['runs'] == {name: s['run'] for name, s in doc['models'].items()}, 'Wrong report binding')
        self.report_files = metadata['files']
        check({'study.json','baseline_comparison.png',*demo.REPORT_CHARTS,*STUDY_PLOTS} <= set(self.report_files),
              'Missing exported charts')
        files.append(reg/'pretest_seal.json')
        for name, run in self.runs.items():
            files.extend(run/name/'v3_analysis'/f for f in ('analysis.json','thresholds.csv'))
        for path in files:
            check(metadata['sources'][path.relative_to(root).as_posix()] == sha(path), 'Changed analysis')
        verify(root, metadata['sources'])
        verify(dest, self.report_files)
        # Predictions are verified at startup. Each response also rechecks its signed inputs.
        for path, digest in metadata['sources'].items():
            if path.endswith(('analysis.json', 'thresholds.csv', 'selection.json', 'train_evaluation.json',
                              'epoch_history.jsonl', 'results.csv', 'choice.json', 'pretest_seal.json',
                              'results_lock.json', 'timing_lock.json', 'manifest.csv', 'lock.json')):
                self.integrity[path] = digest
        self.integrity[(dest/'metadata.json').relative_to(root).as_posix()] = sha(dest/'metadata.json')
        self.study = read(dest/'study.json')
        choice = read(reg/'choice.json')
        check(self.study['arm'] == self.arm and self.study['choice'] == choice
              and self.study['default_model'] == self.default_model and tuple(self.study['class_names']) == CLASSES
              and self.study['screen'] == read(reg/'screen.json')
              and self.study['combination'] == read(reg/'combination.json'), 'Study differs from sealed choices')
        self.summary, self.development = self._reports(doc, lock)
        check(sha(root/OLD/'pretest_seal.json') == SEAL, 'Missing V3 reference')
        old = read(root/OLD/'pretest_seal.json')
        old_map = old['models'][old['default_model']]['metrics']['map50_95']
        self.prefer = bool(choice['adopt'] and doc['models'][self.default_model]['metrics']['map50_95'] > old_map)
        self.report_models = self.model_ids
        self.publishable = True

    def _reports(self, doc, lock):
        root, reg = self.root, self.root / REGISTRY
        manifest = read_csv(root / DATA / 'manifest.csv')
        rows = [row for row in manifest if row['split'] == 'val']
        val_ids = [row['image_id'] for row in rows]
        codes = {r['code']: r for r in rows if r['ignore_full_image'] == '0'}
        train, val, test = (lock['splits'][s] for s in ('train', 'val', 'test'))
        common = dict(dataset=DATASET_V3, training_version=RELEASE, arm=self.arm, seed=42,
                      default_model=self.default_model, validation_images=len(rows), validation_scored=len(codes))
        summary = dict(**common, source='Policenta v15', split='test', classes=demo.class_metadata(DATASET_V3),
                       test_images=test['images'], ignored_images=test['fully_ignored'], scored_images=test['eligible'],
                       latency_images=40, device=read(reg/'environment.json')['device'], precision='FP32', batch=1,
                       narrow_short_side=32, narrow_reference_long_side=640, models=[])
        dev = dict(**common, split='val', policy=self.arm, train_images=train['images'],
                   train_scored=train['eligible'], models=[], ablation=[])
        for name in NAMES:
            run, spec = self.runs[name], doc['models'][name]
            item = final.verify_score(root, name, doc)
            quality = _metrics(item['metrics'], test, CLASSES, test['fully_ignored'])
            timing = _latency(read(reg/f'timed_{name}.json'), spec, val_ids)
            model = dict(id=name, name=demo.MODELS[name][0], threshold=spec['threshold'])
            summary['models'].append(dict(**model, metrics=quality, latency=timing, image_size=spec['size']))
            selected = read(run/name/'selection.json')
            t = selected['training']
            train_record = read(run/name/'train_evaluation.json')
            validation = selected['metrics']
            training = train_record['metrics']
            check(train_record['images'] == train['eligible'] and not train_record['augmentation']
                  and train_record['checkpoint_sha256'] == spec['checkpoint_sha256']
                  and train_record['threshold'] == spec['threshold'], 'Wrong training evidence')
            expected = dict(arm=self.arm, seed=42, threshold=spec['threshold'], best_epoch=t['best_epoch'],
                            epochs=t['epochs_completed'], budget=selected['g1_budget'], test=item['metrics'],
                            train=training, validation=validation)
            check(all(self.study['models'][name][k] == value for k, value in expected.items()),
                  'Study differs from selected model')
            analysis = _analysis(run/name/'v3_analysis', selected, codes)
            dev['models'].append(dict(**model, **analysis, best_epoch=t['best_epoch'],
                  epochs_completed=t['epochs_completed'], learning=_learning(root, run, name, selected),
                  train={k: training[k] for k in ('map50_95', 'f1')},
                  validation={k: validation[k] for k in ('map50_95','f1','precision','recall')}))
        return summary, dev

    def checked(self):
        check(self.publishable and all(self.ready(n) for n in NAMES), 'Incomplete V3.1 release')
        verify(self.root, self.integrity)
        check(sha(self.report_dir/'study.json') == self.report_files['study.json'], 'Changed study')
        return self

    def chart(self, name):
        path = project_path(self.report_dir, name)
        check(path == self.report_dir/name and sha(path) == self.report_files[name], 'Changed chart')
        return path


def create_app(root=None, *, device='auto'):
    """Mount a separate model registry while keeping every original V3 endpoint available."""
    if root is None:
        root = start()
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import FileResponse, HTMLResponse

    legacy = demo.create_app(root, device=device, dataset_name=DATASET_V3)
    child = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # The V3 handlers validate images and limits and resolve models from request.app.state.
    handlers = {route.path: route.endpoint for route in legacy.routes
                if route.path in ('/api/model', '/api/detect')}

    @asynccontextmanager
    async def lifespan(app):
        async with legacy.router.lifespan_context(legacy):
            app.state.models = legacy.state.models
            child.state.models = await run_in_threadpool(Registry, root, device, app.state.models.dataset_verified)
            app.state.v31 = child.state.models
            yield

    api = FastAPI(title='PS MART Shelf AI', lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @api.get('/')
    def home():
        template = project_path(root, 'templates/web_demo/index.html').read_text(encoding='utf8')
        return HTMLResponse(template.replace('</head>', '  ' + MARKER + '\n</head>', 1), headers=NO_STORE)

    @api.get('/api/versions')
    def versions():
        old, new = api.state.models, api.state.v31
        try:
            new.checked()
            available = True
        except INVALID:
            available = False
        return dict(default='v31' if available and new.prefer else 'v3', versions=['v3','v31'],
                    ready=dict(v3=all(old.ready(k) for k in NAMES), v31=available))

    @child.get('/api/model')
    def status(request: Request, model: str | None = None):
        response = handlers['/api/model'](request, model)
        return dict(**response, training_version=RELEASE, arm=child.state.models.arm)

    @child.post('/api/detect')
    async def detect(request: Request, model: str | None = None):
        response = await handlers['/api/detect'](request, model)
        return dict(**response, training_version=RELEASE, arm=child.state.models.arm)

    def unavailable():
        return HTTPException(503, detail={'code':'results_unavailable',
                                           'message':'Chưa xác minh được báo cáo V3.1.'})

    def checked():
        try:
            return child.state.models.checked()
        except INVALID:
            raise unavailable() from None

    @child.get('/api/experiments')
    def experiments():
        return checked().summary

    @child.get('/api/experiments/development')
    def development():
        return checked().development

    @child.get('/api/study')
    def comparison():
        return checked().study

    @child.get('/charts/{name}')
    def download(name: str):
        if name not in CHARTS:
            raise HTTPException(404, detail={'code':'asset_missing','message':'Không tìm thấy biểu đồ.'})
        models = checked()
        if name == 'baseline_comparison.pdf' and name not in models.report_files:
            name = 'baseline_report.pdf'
        try:
            return FileResponse(models.chart(name), media_type=CHARTS[name], headers=NO_STORE)
        except INVALID:
            raise unavailable() from None

    @child.get('/baseline-comparison.png')
    def png():
        return download('baseline_comparison.png')

    @child.get('/baseline-comparison.pdf')
    def pdf():
        return download('baseline_comparison.pdf')

    @api.middleware('http')
    async def no_cache(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == '/api/versions' or request.url.path.startswith('/v31/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    api.mount('/v31', child)
    api.mount('/', legacy)
    return api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--device', choices=('auto','cpu','0'), default='auto')
    args = parser.parse_args()
    root = start()
    import uvicorn
    uvicorn.run(create_app(root, device=args.device), host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()
