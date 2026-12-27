import base64
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from PIL import Image
from vrl.library import Conflict, Library
from vrl.server import handler_for


def image_bytes(color="red"):
    out = io.BytesIO()
    Image.new("RGB", (32, 24), color).save(out, "PNG")
    return out.getvalue()


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.photos = root / "photos"
        self.photos.mkdir()
        self.original = self.photos / "portrait.png"
        self.original.write_bytes(image_bytes())
        self.library = Library(root / "data", {"photos": self.photos})

    def test_read_only_registration_and_duplicate(self):
        before = self.original.read_bytes()
        asset = self.library.register({"kind":"photograph", "title":"Portrait", "root":"photos", "path":"portrait.png"})
        self.assertEqual(before, self.original.read_bytes())
        self.assertEqual(self.library.content(asset["id"])[1], before)
        with self.assertRaises(Conflict) as caught:
            self.library.register({"kind":"generated", "title":"Copy"}, before)
        self.assertEqual(caught.exception.asset_id, asset["id"])
        self.assertEqual(len(list(self.library.blobs.iterdir())), 0)
        self.original.write_bytes(image_bytes("blue"))
        with self.assertRaises(Conflict):
            self.library.content(asset["id"])

    def test_root_traversal_and_invalid_data(self):
        for path in ("../data/catalogue.sqlite3", str(self.original)):
            with self.assertRaises(ValueError):
                self.library.register({"kind":"photograph", "title":"X", "root":"photos", "path":path})
        with self.assertRaises(ValueError):
            self.library.register({"kind":"generated", "title":"X"}, b"not an image")

    def test_reference_versions_approval_and_history(self):
        a = self.library.register({"kind":"photograph", "title":"Portrait", "root":"photos", "path":"portrait.png"})
        b = self.library.register({"kind":"generated", "title":"Candidate"}, image_bytes("blue"))
        ref = self.library.save_reference({"name":"Character", "category":"characters", "asset_ids":[a["id"]]})
        with self.assertRaises(ValueError):
            self.library.save_reference({"master_id":a["id"]}, ref["id"])
        self.library.update_asset(a["id"], {"approved":True, "tags":["hero"]})
        ref = self.library.save_reference({"master_id":a["id"], "asset_ids":[b["id"]]}, ref["id"])
        self.assertEqual([v["ordinal"] for v in ref["versions"]], [1, 2])
        with self.assertRaises(Conflict):
            self.library.update_asset(a["id"], {"approved":False})
        self.assertEqual(self.library.assets("hero", approved=True)["total"], 1)
        self.assertEqual(self.library.assets(category="characters")["total"], 2)
        self.assertEqual(len(self.library.history(ref["id"])), 2)
        self.assertTrue(self.library.thumbnail(a["id"]).startswith(b"\xff\xd8"))
        reopened = Library(self.library.data, {"photos":self.photos})
        self.assertEqual(reopened.references()[0]["master_id"], a["id"])

    def test_http_standalone_workflow(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.library))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        def call(path, method="GET", body=None, headers=None):
            h = {"Content-Type":"application/json"} if body is not None else {}
            h.update(headers or {})
            req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                         method=method, headers=h)
            with urllib.request.urlopen(req) as response:
                return response.read()
        self.assertIn(b"Visual Reference Library", call("/"))
        photo = json.loads(call("/api/v1/assets", "POST",
            {"kind":"photograph", "title":"Portrait", "root":"photos", "path":"portrait.png"}))
        call("/api/v1/assets/" + photo["id"], "PATCH", {"approved":True})
        ref = json.loads(call("/api/v1/references", "POST",
            {"name":"Hero", "category":"characters", "asset_ids":[photo["id"]], "master_id":photo["id"]}))
        self.assertEqual(ref["master_id"], photo["id"])
        self.assertEqual(call("/api/v1/assets/" + photo["id"] + "/content"), self.original.read_bytes())
        generated = json.loads(call("/api/v1/assets", "POST",
            {"kind":"generated", "title":"Candidate", "data":base64.b64encode(image_bytes("blue")).decode(),
             "provenance":{"source":"test renderer", "reference_id":photo["id"]}}))
        call("/api/v1/assets/" + generated["id"], "PATCH", {"approved":True})
        call("/api/v1/references/" + ref["id"], "PATCH", {"asset_ids":[generated["id"]]})
        self.assertEqual(len(json.loads(call("/api/v1/references"))[0]["versions"]), 2)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            call("/api/v1/assets", "POST", {}, {"Origin":"https://example.com"})
        self.assertEqual(caught.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
