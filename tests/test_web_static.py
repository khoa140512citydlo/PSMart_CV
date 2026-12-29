"""Regression checks for unchanged demo URLs after a local frontend update."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.psmart import web_demo
from src.psmart.bootstrap import configure


class DemoStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = configure()

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir=self.project / ".cache/tmp")))
        self.templates = self.root / "templates/web_demo"
        self.enterContext(patch.object(web_demo, "DemoModels", return_value=SimpleNamespace(dataset_verified=True)))
        self.enterContext(patch.object(web_demo, "load_sample_gallery", return_value={}))

    def client(self, version):
        from fastapi.testclient import TestClient

        return TestClient(web_demo.create_app(self.root, dataset_name=version, device="cpu"))

    def test_html_stylesheets_and_imports_ignore_old_cache_validators(self):
        files = {
            "index.html": b'<script type="module" src="/static/app.js"></script>v1',
            "static/app.css": b'@import "./theme/base.css"; /* v1 */',
            "static/theme/base.css": b"/* v1 */",
            "static/app.js": b'import "./views/gallery.js"; // v1',
            "static/views/gallery.js": b'export const version = "v1";',
        }
        for version in (web_demo.DATASET_NAME, web_demo.DATASET_V3):
            for name, content in files.items():
                target = self.templates / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            with self.client(version) as client:
                for name, content in files.items():
                    with self.subTest(version=version, file=name):
                        target = self.templates / name
                        url = "/" if name == "index.html" else "/" + name
                        initial = client.get(url)
                        self.assertEqual(initial.status_code, 200)
                        self.assertEqual(initial.headers["cache-control"], "no-store")
                        self.assertEqual(initial.content, content)
                        # Simulate an update preserving both the file size and timestamp.
                        old = target.stat()
                        updated = content.replace(b"v1", b"v2")
                        target.write_bytes(updated)
                        os.utime(target, ns=(old.st_atime_ns, old.st_mtime_ns))
                        for headers in ({"If-Modified-Since": initial.headers["last-modified"]},
                                        {"If-None-Match": initial.headers["etag"]}):
                            response = client.get(url, headers=headers)
                            self.assertEqual(response.status_code, 200)
                            self.assertEqual(response.headers["cache-control"], "no-store")
                            self.assertEqual(response.content, updated)

    def test_other_static_assets_keep_conditional_requests(self):
        static = self.templates / "static"
        static.mkdir(parents=True)
        (static / "shelf.svg").write_bytes(b"<svg/>")
        with self.client(web_demo.DATASET_V3) as client:
            response = client.get("/static/shelf.svg")
            self.assertEqual(response.status_code, 200)
            cached = client.get("/static/shelf.svg", headers={"If-None-Match": response.headers["etag"]})
            self.assertEqual(cached.status_code, 304)
            self.assertEqual(client.get("/static/missing.js").status_code, 404)

    def test_api_fixtures_do_not_require_a_template_directory(self):
        with self.client(web_demo.DATASET_V3) as client:
            self.assertEqual(client.get("/").status_code, 404)
            self.assertEqual(client.get("/api/samples").status_code, 200)
