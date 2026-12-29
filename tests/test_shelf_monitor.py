"""No trained weights, real shelf photos, live database or research artifacts are used."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.psmart import shelf_monitor as monitor
from src.psmart.bootstrap import configure


BASE = '/api/inspections'


def photo(color='red', rotated=False):
    from PIL import Image

    buffer = BytesIO()
    exif = Image.Exif()
    if rotated:
        exif[274] = 6
    Image.new('RGB', (480, 320), color).save(buffer, 'JPEG', exif=exif)
    return buffer.getvalue()


class RegistryDouble:
    dataset_verified = True
    arm = 'E2a'
    available = True
    default_model = 'yolo11n'
    calls = 0

    def __init__(self, threshold):
        self.threshold = threshold

    def ready(self, model):
        return self.available

    def unavailable_message(self, model):
        return 'Chưa sẵn sàng'

    def get(self, model):
        def analyze(raw):
            self.calls += 1
            image, preview = monitor.web.demo.prepare_image(raw)
            rows = [
                dict(id=1, class_id=0, class_code='G1', confidence=.95, box=[20, 30, 35, 63]),
                dict(id=2, class_id=1, class_code='G2', confidence=.61, box=[2, 30, 40, 80]),
                dict(id=3, class_id=0, class_code='G1', confidence=.58, box=[250, 44, 278, 91]),
            ]
            return dict(
                image=dict(width=image.width, height=image.height, data_url=preview),
                dataset=monitor.web.DATASET_V3, model_id=model, model=monitor.web.demo.MODELS[model][0],
                threshold=self.threshold, inference_ms=2.5, detections=[] if model == 'ssdlite' else rows,
            )

        return SimpleNamespace(analyze=analyze)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        project = configure()
        from fastapi.testclient import TestClient

        self.client_type = TestClient
        self.root = Path(self.enterContext(TemporaryDirectory(dir=project/'.cache/tmp')))
        template = self.root/'templates/shelf_monitor'
        (template/'static').mkdir(parents=True)
        (template/'index.html').write_text('Monitor', encoding='utf8')
        (template/'static/demo.js').write_text('true', encoding='utf8')
        self.sample = photo()
        gallery = {'P087': ('sample', 'P087.jpg', sha256(self.sample).hexdigest())}
        self.old = RegistryDouble(.2)
        self.new = RegistryDouble(.4)
        self.old_init = self.enterContext(patch.object(monitor.web.demo, 'DemoModels', return_value=self.old))
        self.new_init = self.enterContext(patch.object(monitor.web, 'Registry', return_value=self.new))
        self.enterContext(patch.object(monitor.web.demo, 'load_sample_gallery', return_value=gallery))
        self.app = monitor.create_app(self.root, device='cpu', qa_dir='suite')
        self.client = self.enterContext(TestClient(self.app))
        self.store = self.app.state.history

    def run_detection(self, prefix='/v31', model='yolo11n', data=None, headers=None):
        return self.client.post(prefix+'/api/detect?model='+model, content=data or self.sample,
                                headers={'Content-Type': 'image/jpeg', **(headers or {})})

    def form(self, **kwargs):
        response = self.run_detection(**kwargs)
        self.assertEqual(response.status_code, 200)
        return dict(inspection_token=response.json()['inspection_token'], shelf_code=' K-01 ', note='Kệ giấy')

    def test_router_and_opt_in(self):
        self.assertEqual(self.client.get('/').text, 'Monitor')
        asset = self.client.get('/monitor/demo.js')
        self.assertEqual(asset.text, 'true')
        self.assertEqual(asset.headers['cache-control'], 'no-store')
        self.assertEqual(self.client.get('/api/samples').json()['total'], 1)
        for prefix in ('', '/v31'):
            for name in monitor.web.NAMES:
                self.form(prefix=prefix, model=name)
        self.old_init.assert_called_once()
        self.new_init.assert_called_once()
        self.assertEqual(self.old.calls, 4)
        self.assertEqual(self.new.calls, 4)
        self.assertEqual(self.client.get(BASE).json(), {'items': [], 'qa': True})
        self.assertFalse(self.store.folder.exists())

    def test_full_result_survives_restart_without_inference(self):
        data = dict(self.form(headers={'X-Shelf-Sample': 'P087'}), reviews={'1': 'flag', '3': 'reject'})
        saved = self.client.post(BASE, json=data).json()
        self.assertEqual(saved['shelf_code'], 'K-01')
        self.assertEqual(saved['sample_id'], 'P087')
        self.assertEqual(saved['threshold'], .4)
        self.assertEqual(saved['training_version'], 'V3.1')
        self.assertEqual(saved['counts'], dict(G1=2, G2=1, G3=0, flag=1, reject=1))
        self.assertEqual(saved['reviews'], data['reviews'])
        self.assertEqual(len(saved['detections']), 3)
        self.assertIsNotNone(datetime.fromisoformat(saved['inspected_at']).tzinfo)
        self.assertLessEqual(saved['inspected_at'], saved['created_at'])
        detail = BASE + '/' + saved['id']
        self.old.available = self.new.available = False
        with self.client_type(monitor.create_app(self.root, device='cpu', qa_dir='suite')) as reopened:
            self.assertEqual(reopened.get(detail).json(), saved)
            self.assertEqual(reopened.get(detail+'/image').status_code, 200)
            self.assertEqual(reopened.post(BASE, json=data).json(), saved)
            self.assertEqual(reopened.post(BASE, json=dict(data, note='Khác')).status_code, 409)
            self.assertEqual(reopened.post('/v31/api/detect', content=self.sample).status_code, 503)
            self.assertEqual(self.new.calls, 1)
        with self.client_type(monitor.create_app(self.root, device='cpu')) as live:
            self.assertEqual(live.get(BASE).json(), {'items': [], 'qa': False})
            self.assertEqual(live.get(detail).status_code, 404)
            self.assertFalse(live.app.state.history.path.exists())

    def test_exif_source_versions_order_delete_and_no_recreation(self):
        from PIL import Image

        original = photo('blue', rotated=True)
        form = self.form(prefix='', model='ssdlite', data=original)
        first = self.client.post(BASE, json=form).json()
        self.assertIsNone(first['sample_id'])
        self.assertEqual(first['image_sha256'], sha256(original).hexdigest())
        self.assertEqual(first['training_version'], 'V3')
        self.assertEqual(first['threshold'], .2)
        self.assertEqual(first['detections'], [])
        self.assertEqual((first['width'], first['height']), (320, 480))
        detail = BASE + '/' + first['id']
        for suffix, expected in [('', (320, 480)), ('?thumbnail=true', (144, 216))]:
            response = self.client.get(detail+'/image'+suffix)
            self.assertEqual(response.headers['cache-control'], 'no-store')
            with Image.open(BytesIO(response.content)) as jpeg:
                self.assertEqual(jpeg.size, expected)
                self.assertIsNone(jpeg.getexif().get(274))
        # A gallery image sent directly still belongs to the demonstration history.
        second = self.client.post(BASE, json=self.form()).json()
        rows = self.client.get(BASE).json()['items']
        self.assertEqual([r['id'] for r in rows], [second['id'], first['id']])
        self.assertEqual(rows[0]['sample_id'], 'P087')
        self.assertNotIn('detections', rows[0])
        self.assertEqual(self.client.delete(detail).json(), {'deleted': first['id']})
        for url in (detail, detail+'/image', detail+'/image?thumbnail=true'):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.assertEqual(self.client.post(BASE, json=form).status_code, 410)
        self.assertEqual(len(self.client.get(BASE).json()['items']), 1)

    def test_double_click_and_concurrent_retries_are_idempotent(self):
        form = self.form()
        with ThreadPoolExecutor(max_workers=4) as executor:
            records = list(executor.map(self.store.save, [form] * 5))
        self.assertEqual(len({r['id'] for r in records}), 1)
        self.assertEqual(len(self.store.list_items()), 1)
        self.assertEqual(self.new.calls, 1)

    def test_failed_write_rollback_and_retry(self):
        self.client.post(BASE, json=self.form())
        other = self.form()
        with closing(sqlite3.connect(self.store.path)) as db:
            db.execute("CREATE TRIGGER fail_test AFTER INSERT ON inspections BEGIN SELECT RAISE(ABORT,'test'); END;")
            self.assertEqual(self.client.post(BASE, json=other).status_code, 503)
            self.assertEqual(len(self.store.list_items()), 1)
            db.execute('DROP TRIGGER fail_test')
        self.assertEqual(self.client.post(BASE, json=other).status_code, 200)
        self.assertEqual(len(self.store.list_items()), 2)

    def test_expiry_and_memory_bound(self):
        with patch.object(self.store, 'max_entries', 1):
            a = self.form()
            b = self.form()
            self.assertEqual(self.client.post(BASE, json=a).status_code, 410)
            self.assertEqual(self.client.post(BASE, json=b).status_code, 200)
        with patch.object(self.store, 'ttl_seconds', 0):
            expired = self.form()
        response = self.client.post(BASE, json=expired)
        self.assertEqual(response.status_code, 410)
        self.assertEqual(response.json()['detail']['code'], 'inspection_expired')

    def test_validation_does_not_trust_boxes_reviews_or_images(self):
        self.assertEqual(self.run_detection(headers={'X-Shelf-Sample': 'P014'}).status_code, 422)
        self.assertEqual(self.run_detection(data=b'bad').status_code, 422)
        self.assertEqual(self.run_detection(model='unknown').status_code, 422)
        data = self.form()
        for bad in [
            dict(shelf_code='  '), dict(shelf_code='X'*65), dict(note='x'*1001), dict(note=None),
            dict(sample_id=None), dict(detections=[]), dict(model_id='yolo11s'), dict(image='fake'),
            dict(threshold=.99), dict(reviews={'2': 'reject'}), dict(reviews={'99':'reject'}),
            dict(reviews={'1': 'other'}), dict(reviews=[]), dict(inspection_token='../'),
        ]:
            self.assertEqual(self.client.post(BASE, json=dict(data, **bad)).status_code, 422, bad)
        self.assertEqual(self.client.post(BASE, json=['unexpected']).status_code, 422)
        self.assertEqual(self.client.post(BASE, json={'note': 'x'*33000}).status_code, 413)
        self.assertEqual(self.client.post(BASE, content=b'{}').status_code, 415)
        self.assertEqual(self.client.post(BASE, content=b'{', headers={'Content-Type':'application/json'}).status_code, 422)
        self.assertFalse(self.store.path.exists())
        self.assertEqual(self.client.post(BASE, json=data).status_code, 200)

    def test_isolated_storage_names(self):
        for name in ('', '..', '../live', 'x:y', '.hidden', 'qa/test', 'qa\\test', 'CON'):
            with self.assertRaises(ValueError):
                monitor.storage_folder(self.root, name)


if __name__ == '__main__':
    unittest.main()
