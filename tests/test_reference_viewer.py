import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from PIL import Image
from irl.catalogue import Catalogue
from irl import webapi
from reference_viewer import resource
from vrl.library import Library
from integration.vrl_bridge import proxy_path


class ReferenceViewerTests(unittest.TestCase):
    def test_library_imports_are_independent(self):
        for module, excluded in [('vrl.server', 'irl'), ('irl.webapi', 'vrl')]:
            code = (f"import sys; sys.modules[{excluded!r}] = None; "
                    f"import {module}; from reference_viewer import resource; "
                    "assert resource('reference-viewer.js')[1]")
            subprocess.run([sys.executable, '-B', '-c', code], check=True)

    def test_source_pixels_and_no_source_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            photos = root / 'photos'; photos.mkdir()
            path = photos / '2026-01-02-test.png'
            Image.new('RGB', (1600, 900), 'navy').save(path)
            original = path.read_bytes()
            cat = Catalogue(root / 'irl', {'archive':photos})
            ident = cat.index('archive', path.name)
            thumb = cat.thumbnail(ident)
            mime, full = cat.original(ident)
            self.assertEqual('image/png', mime)
            self.assertEqual(original, full)
            self.assertEqual((1600, 900), Image.open(io.BytesIO(full)).size)
            self.assertLess(Image.open(io.BytesIO(thumb)).width, 1600)
            lib = Library(root / 'vrl', {'photos':photos})
            asset = lib.register({'title':'Test', 'root':'photos', 'path':path.name})
            self.assertEqual(original, lib.content(asset['id'])[1])
            self.assertEqual(hashlib.sha256(original).digest(), hashlib.sha256(path.read_bytes()).digest())
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError): cat.original(ident)

    def test_tiff_full_size_lossless_and_resources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); photos = root / 'photos'; photos.mkdir()
            path = photos / 'image.tiff'
            Image.new('RGB', (1200, 800), 'red').save(path)
            cat = Catalogue(root / 'data', {'archive':photos})
            ident = cat.index('archive', path.name)
            mime, data = cat.original(ident)
            self.assertEqual('image/png', mime)
            self.assertEqual((1200, 800), Image.open(io.BytesIO(data)).size)
        self.assertTrue(webapi.handles('/reference-viewer.js'))
        self.assertIn(b'naturalWidth', resource('reference-viewer.js')[1])
        self.assertEqual('/reference-viewer.css', proxy_path('/vrl/reference-viewer.css'))
        with self.assertRaises(KeyError): resource('../secret')
