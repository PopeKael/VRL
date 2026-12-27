"""Exercise the local API with a read-only photo and a simulated renderer."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageOps
from integration import vrl_bridge
from vrl.library import Library
from vrl.server import handler_for


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--photo", type=Path, required=True)
    photo = parser.parse_args().photo.resolve(strict=True)
    before = hashlib.sha256(photo.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as temp:
        library = Library(temp, {"source":photo.parent})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(library))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        vrl_bridge.BASE = base
        def api(path, method="GET", body=None):
            req = urllib.request.Request(base + "/api/v1/" + path, method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Content-Type":"application/json"} if body is not None else {})
            with urllib.request.urlopen(req) as response:
                return json.load(response)
        try:
            inspected = api("inspect", "POST", {"root":"source", "path":photo.name})
            assert inspected["facts"]["sha256"] == before
            assert library.assets()["total"] == 0
            asset = api("assets", "POST", {"kind":"photograph", "title":"Verification photo",
                                            "root":"source", "path":photo.name,
                                            "expected_sha256":inspected["facts"]["sha256"]})
            assert api("inspect", "POST", {"root":"source", "path":photo.name})["duplicate_id"] == asset["id"]
            api("assets/" + asset["id"], "PATCH", {"approved":True})
            ref = api("references", "POST", {"name":"Verification reference", "category":"objects",
                        "asset_ids":[asset["id"]], "master_id":asset["id"]})
            _, data = vrl_bridge.approved_image(asset["id"])
            # This CPU transformation stands in for a renderer during the test.
            with Image.open(io.BytesIO(data)) as image:
                candidate = ImageOps.grayscale(image)
                candidate.thumbnail((512, 512))
                output = io.BytesIO()
                candidate.save(output, "PNG")
            generated = api("assets", "POST", {"kind":"generated", "title":"Simulated candidate",
                "data":base64.b64encode(output.getvalue()).decode(),
                "provenance":{"renderer":"CPU test simulation", "reference_id":asset["id"]}})
            api("assets/" + generated["id"], "PATCH", {"approved":True})
            updated = api("references/" + ref["id"], "PATCH", {"asset_ids":[generated["id"]]})
            assert len(updated["versions"]) == 2
            assert hashlib.sha256(photo.read_bytes()).hexdigest() == before
            print("PASS: linked photo, approved reference, selected through adapter, simulated candidate, "
                  "approved reusable version; original hash unchanged.")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
