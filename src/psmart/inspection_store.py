"""Local, opt-in history of completed shelf inspections. No model or dataset writes."""

from base64 import b64decode
from collections import OrderedDict
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import re
import secrets
import sqlite3
from threading import Lock
from time import monotonic
from unicodedata import normalize
from uuid import uuid4

from .bootstrap import project_path


class HistoryError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def _text(value, limit, *, required=False):
    if isinstance(value, str):
        value = normalize('NFC', value.strip())
        if (len(value) <= limit and (value or not required)
                and all(c.isprintable() or (not required and c in '\n\r\t') for c in value)):
            return value
    label = 'Mã kệ cần có từ 1 đến 64 ký tự.' if required else 'Ghi chú tối đa 1.000 ký tự.'
    raise HistoryError(422, 'invalid_text', label)


def _validate(data):
    allowed = {'inspection_token', 'shelf_code', 'note', 'reviews'}
    if not isinstance(data, dict) or data.keys() - allowed:
        raise HistoryError(422, 'invalid_record', 'Chỉ được gửi mã kết quả, mã kệ, ghi chú và quyết định rà.')
    token = data.get('inspection_token')
    if not isinstance(token, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{43}', token):
        raise HistoryError(422, 'invalid_token', 'Chưa có kết quả hợp lệ để lưu.')
    reviews = data.get('reviews', {})
    if (not isinstance(reviews, dict)
            or not all(isinstance(k, str) and re.fullmatch(r'[1-9][0-9]{0,5}', k)
                       and v in ('flag', 'reject') for k, v in reviews.items())):
        raise HistoryError(422, 'invalid_reviews', 'Quyết định rà G1 không hợp lệ.')
    return sha256(token.encode()).hexdigest(), {
        'shelf_code': _text(data.get('shelf_code'), 64, required=True),
        'note': _text(data.get('note', ''), 1000),
        'reviews': reviews,
    }


def _thumbnail(jpeg):
    from PIL import Image

    data = BytesIO()
    with Image.open(BytesIO(jpeg), formats=['JPEG']) as image:
        image.thumbnail((288, 216), Image.Resampling.LANCZOS)
        image.save(data, 'JPEG', quality=84)
    return data.getvalue()


def _missing():
    return HistoryError(404, 'inspection_missing', 'Không tìm thấy lượt kiểm tra này.')


@dataclass(frozen=True)
class _Pending:
    deadline: float
    jpeg: bytes
    metadata: str

    @property
    def size(self):
        return len(self.jpeg) + len(self.metadata)


class InspectionStore:
    """Memory holds the exact snapshot until consent. SQLite gets one atomic row per saved token."""

    ttl_seconds = 20 * 60
    max_entries = 64
    max_bytes = 96 * 1024 * 1024

    def __init__(self, folder):
        self.folder = folder
        self.path = project_path(folder, 'inspections.sqlite3')
        self._lock = Lock()
        self._pending = OrderedDict()
        self._bytes = 0

    def _pop(self, digest):
        pending = self._pending.pop(digest)
        self._bytes -= pending.size

    def _purge(self):
        now = monotonic()
        while self._pending:
            key = next(iter(self._pending))
            if self._pending[key].deadline > now:
                break
            self._pop(key)

    def expire(self):
        with self._lock:
            self._purge()

    def clear_pending(self):
        with self._lock:
            self._pending.clear()
            self._bytes = 0

    def remember(self, result, source_digest, sample_id):
        """Input is the locked detector's response, never a box or image supplied by the save form."""
        image = result['image']
        prefix, separator, encoded = image['data_url'].partition(',')
        if not separator or prefix != 'data:image/jpeg;base64':
            raise HistoryError(500, 'invalid_preview', 'Ảnh xem lại không hợp lệ.')
        jpeg = b64decode(encoded, validate=True)
        metadata = {k: result[k] for k in ('model_id', 'model', 'dataset', 'threshold', 'detections')}
        metadata.update(
            training_version=result.get('training_version', 'V3'),
            width=image['width'], height=image['height'], inference_ms=result.get('inference_ms'),
            sample_id=sample_id, image_sha256=source_digest, inspected_at=_now(),
        )
        snapshot = json.dumps(metadata, allow_nan=False, separators=(',', ':'))
        token = secrets.token_urlsafe(32)
        digest = sha256(token.encode()).hexdigest()
        with self._lock:
            self._purge()
            pending = _Pending(monotonic() + self.ttl_seconds, jpeg, snapshot)
            if pending.size > self.max_bytes:
                raise HistoryError(413, 'preview_too_large', 'Ảnh quá lớn để giữ trong phiên.')
            while self._pending and (len(self._pending) >= self.max_entries
                                     or self._bytes + pending.size > self.max_bytes):
                self._pop(next(iter(self._pending)))
            self._pending[digest] = pending
            self._bytes += pending.size
        return token

    def _existing(self, digest, annotations):
        if not self.path.exists():
            return None
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute('SELECT record FROM inspections WHERE token_hash=?', (digest,)).fetchone()
        if not row:
            return None
        saved = json.loads(row[0])
        if any(saved[k] != v for k, v in annotations.items()):
            raise HistoryError(409, 'inspection_conflict',
                               'Kết quả đã được lưu. Hãy phân tích lại để tạo một lượt mới.')
        return saved

    def _insert(self, digest, record, jpeg):
        thumb = _thumbnail(jpeg)
        encoded = json.dumps(record, allow_nan=False, separators=(',', ':'))
        self.folder.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS inspections (
                           id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL,
                           created_at TEXT NOT NULL, record TEXT NOT NULL,
                           jpeg BLOB NOT NULL, thumbnail BLOB NOT NULL)''')
            db.execute('''INSERT INTO inspections (id,token_hash,created_at,record,jpeg,thumbnail)
                          VALUES (?,?,?,?,?,?)''',
                       (record['id'], digest, record['created_at'], encoded, jpeg, thumb))

    def save(self, data):
        digest, annotations = _validate(data)
        with self._lock:
            self._purge()
            pending = self._pending.get(digest)
            if pending is None:
                existing = self._existing(digest, annotations)
                if existing is not None:
                    return existing
                raise HistoryError(410, 'inspection_expired', 'Kết quả đã hết hạn. Hãy phân tích lại ảnh trước khi lưu.')
            record = json.loads(pending.metadata)
            boxes = record['detections']
            g1_ids = {str(d['id']) for d in boxes if d['class_id'] == 0}
            if not annotations['reviews'].keys() <= g1_ids:
                raise HistoryError(422, 'not_g1', 'Chỉ có thể đánh dấu các khung G1 của kết quả này.')
            counts = {k: sum(d['class_code'] == k for d in boxes) for k in ('G1', 'G2', 'G3')}
            for choice in ('flag', 'reject'):
                counts[choice] = sum(v == choice for v in annotations['reviews'].values())
            record.update(id=uuid4().hex, created_at=_now(), counts=counts, **annotations)
            self._insert(digest, record, pending.jpeg)
            self._pop(digest)  # Release only after commit. An interrupted write remains retryable.
            return record

    def list_items(self):
        with self._lock:
            if not self.path.exists():
                return []
            result = []
            with closing(sqlite3.connect(self.path)) as db:
                for row, in db.execute('SELECT record FROM inspections ORDER BY created_at DESC, rowid DESC'):
                    item = json.loads(row)
                    del item['detections'], item['reviews']
                    result.append(item)
            return result

    def _get(self, key, query):
        with self._lock:
            if self.path.exists():
                with closing(sqlite3.connect(self.path)) as db:
                    row = db.execute(query, (key,)).fetchone()
                    if row is not None:
                        return row[0]
        raise _missing()

    def detail(self, key):
        return json.loads(self._get(key, 'SELECT record FROM inspections WHERE id=?'))

    def image(self, key, thumbnail=False):
        if thumbnail:
            return self._get(key, 'SELECT thumbnail FROM inspections WHERE id=?')
        return self._get(key, 'SELECT jpeg FROM inspections WHERE id=?')

    def delete(self, key):
        with self._lock:
            if self.path.exists():
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute('PRAGMA secure_delete=ON')
                    if db.execute('DELETE FROM inspections WHERE id=?', (key,)).rowcount:
                        return
        raise _missing()
