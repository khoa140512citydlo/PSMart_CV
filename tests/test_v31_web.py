"""V3.1 API isolation. Synthetic in-memory clients only. No trained checkpoint or shelf image required."""

import json
from pathlib import Path
import random
import statistics
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.psmart.bootstrap import configure
from src.psmart.v31 import web


class FakeRegistry:
    """Two distinct threshold maps exercise request routing without starting inference."""
    model_ids = web.NAMES
    report_models = web.NAMES
    dataset_verified = True
    dataset_name = web.DATASET_V3
    publishable = True
    prefer = True
    arm = 'E2a'
    chart = web.Registry.chart
    checked = web.Registry.checked

    def __init__(self, root, default, threshold):
        self.root = root
        self.default_model = default
        self.checkpoints = {k: SimpleNamespace(threshold=threshold) for k in self.model_ids}
        self.study = dict(arm=self.arm)
        self.summary = dict(training_version='V3.1', split='test')
        self.development = dict(training_version='V3.1', split='val')
        self.integrity = {}
        self.report_dir = root/'deliverables/v31'
        self.report_files = {}

    def ready(self, model):
        return model in self.checkpoints

    def unavailable_message(self, _):
        return 'Chưa sẵn sàng'

    def get(self, name):
        def analyze(contents):
            if bytes(contents) != b'fixture':
                raise web.demo.InvalidImage('invalid fixture')
            return {'model_id':name, 'threshold':self.checkpoints[name].threshold, 'detections':[]}
        return SimpleNamespace(analyze=analyze)


class RouteTests(unittest.TestCase):
    def setUp(self):
        project = configure()
        from fastapi.testclient import TestClient
        self.root = Path(self.enterContext(TemporaryDirectory(dir=project/'.cache/tmp')))
        home = self.root/'templates/web_demo'
        home.mkdir(parents=True)
        (home/'index.html').write_text('<html><head></head><body></body></html>', encoding='utf8')
        self.old = FakeRegistry(self.root, 'yolo11n', .25)
        self.new = FakeRegistry(self.root, 'yolo11s', .30)
        self.new.report_dir.mkdir(parents=True)
        for name in ('study.json','baseline_report.pdf','baseline_comparison.png'):
            p = self.new.report_dir/name
            p.write_bytes(json.dumps(self.new.study).encode() if name == 'study.json' else name.encode())
            self.new.report_files[name] = web.sha(p)
        self.enterContext(patch.object(web.demo,'DemoModels',return_value=self.old))
        self.enterContext(patch.object(web.demo,'load_sample_gallery',return_value={}))
        self.enterContext(patch.object(web,'Registry',return_value=self.new))
        self.client = self.enterContext(TestClient(web.create_app(self.root, device='cpu')))

    def test_versions_and_marker(self):
        page = self.client.get('/')
        self.assertIn(web.MARKER, page.text)
        self.assertEqual(page.headers['cache-control'], 'no-store')
        response = self.client.get('/api/versions')
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.json(), dict(default='v31', versions=['v3','v31'], ready=dict(v3=True,v31=True)))
        self.new.prefer = False
        self.assertEqual(self.client.get('/api/versions').json()['default'], 'v3')
        self.assertEqual(self.client.get('/api/samples').json()['total'], 0)

    def test_same_image_separate_model_thresholds(self):
        for prefix, name, score in [('', 'yolo11n', .25), ('/v31', 'yolo11s', .30)]:
            status = self.client.get(prefix+'/api/model').json()
            self.assertEqual(status['model_id'], name)
            self.assertEqual(status['threshold'], score)
            self.assertEqual(status['dataset'], web.DATASET_V3)
            self.assertEqual(status.get('training_version', 'V3'), 'V3.1' if prefix else 'V3')
            for model in web.NAMES:
                r = self.client.post(prefix+'/api/detect?model='+model, content=b'fixture',
                                     headers={'Content-Type':'image/jpeg'})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json()['model_id'], model)
                self.assertEqual(r.json()['threshold'], score)
                self.assertEqual(r.json().get('training_version', 'V3'), 'V3.1' if prefix else 'V3')

    def test_missing_checkpoint_never_falls_back(self):
        del self.new.checkpoints['ssdlite']
        self.assertEqual(self.client.get('/api/versions').json()['default'], 'v3')
        self.assertFalse(self.client.get('/v31/api/model?model=ssdlite').json()['ready'])
        self.assertTrue(self.client.get('/v31/api/model?model=yolo11n').json()['ready'])
        self.assertTrue(self.client.get('/api/model?model=ssdlite').json()['ready'])
        self.assertEqual(self.client.post('/v31/api/detect?model=ssdlite').status_code,503)
        self.assertEqual(self.client.get('/v31/api/experiments').status_code,503)

    def test_existing_upload_limits_and_errors(self):
        self.assertEqual(self.client.get('/v31/api/model?model=unknown').status_code,422)
        self.assertEqual(self.client.post('/v31/api/detect?model=unknown').status_code,422)
        self.assertEqual(self.client.post('/v31/api/detect',content='text').status_code,415)
        headers = {'Content-Type':'image/jpeg'}
        self.assertEqual(self.client.post('/v31/api/detect',content=b'',headers=headers).status_code,422)
        self.assertEqual(self.client.post('/v31/api/detect',content=b'invalid',headers=headers).status_code,422)
        headers['Content-Length'] = str(web.demo.MAX_UPLOAD_BYTES+1)
        self.assertEqual(self.client.post('/v31/api/detect',content=b'fixture',headers=headers).status_code,413)

    def test_downloads_and_integrity_after_start(self):
        self.assertEqual(self.client.get('/v31/api/experiments').json()['split'], 'test')
        self.assertEqual(self.client.get('/v31/api/experiments/development').json()['split'], 'val')
        self.assertEqual(self.client.get('/v31/api/study').json(), self.new.study)
        self.assertEqual(self.client.get('/v31/charts/baseline_report.pdf').content, b'baseline_report.pdf')
        self.assertEqual(self.client.get('/v31/baseline-comparison.pdf').content, b'baseline_report.pdf')
        self.assertEqual(self.client.get('/v31/baseline-comparison.png').content, b'baseline_comparison.png')
        self.assertEqual(self.client.get('/v31/charts/metadata.json').status_code,404)
        (self.new.report_dir/'baseline_report.pdf').write_bytes(b'changed')
        self.assertEqual(self.client.get('/v31/charts/baseline_report.pdf').status_code,503)
        (self.new.report_dir/'study.json').write_bytes(b'changed')
        self.assertEqual(self.client.get('/v31/api/study').status_code,503)
        self.assertEqual(self.client.get('/api/versions').json()['default'], 'v3')


class EvidenceTests(unittest.TestCase):
    def test_latency_requires_reproducible_sample_and_quantiles(self):
        val = list(range(100))
        spec = dict(checkpoint_sha256='fixture',threshold=.25)
        times = list(range(1,41))
        samples = [dict(image_id=k,model_ms=t,end_to_end_ms=t) for k,t in zip(random.Random(42).sample(val,40), times)]
        quantiles = statistics.quantiles(times,n=20,method='inclusive')
        stats = dict(median=20.5,p90=quantiles[17],p95=quantiles[18])
        timing = dict(**spec, samples=samples, split='val', seed=42, precision='fp32', batch=1,
                      cuda_sync=True, warmup='first 5 repeated twice', model_ms=stats,end_to_end_ms=stats)
        self.assertEqual(web._latency(timing,spec,val)['model_ms']['p95'],quantiles[18])
        for changes in (dict(cuda_sync=False),dict(samples=list(reversed(samples))),
                        dict(threshold=.28),dict(model_ms={**stats,'p95':1})):
            with self.assertRaises(ValueError):
                web._latency({**timing,**changes},spec,val)

    def test_validation_examples_and_threshold(self):
        root = configure()
        with TemporaryDirectory(dir=root/'.cache/tmp') as tmp:
            folder = Path(tmp)
            p = folder/'thresholds.csv'
            p.write_text('group,threshold,tp,fp,fn,precision,recall,f1\n'
                         'Micro · Ba lớp,1,0,0,1,,0,0\n'
                         'Micro · Ba lớp,0.5,1,0,0,1,1,1\n'
                         'Micro · Ba lớp,0,1,1,0,0.5,1,0.6666666666666666\n', encoding='utf8')
            metrics = dict(tp=1,fp=0,fn=0,support=1,map50_95=1,map50=1,precision=1,recall=1,f1=1)
            selected = dict(threshold=.5,validation_images=1,metrics=metrics)
            sources = dict(error_counts={side:{kind:0 for kind in kinds} for side,kinds in web.ERROR_GROUPS.items()},
                           dataset=web.DATASET_V3, split='val', class_names=web.CLASSES, iou=.5, images=1,
                           threshold=.5, metrics=metrics, examples={},sha256={'thresholds.csv':web.sha(p)})
            (folder/'analysis.json').write_text(json.dumps(sources),encoding='utf8')
            self.assertEqual(web._analysis(folder,selected,{})['curve'][1]['threshold'],.5)
            p.write_text('changed',encoding='utf8')
            with self.assertRaises(ValueError):
                web._analysis(folder,selected,{})
