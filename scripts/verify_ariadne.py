"""Verify the local Ariadne HTTP adapter against a disposable VRL catalogue.

This imports the control-plane handler without starting the Rust host or any
generation runtime. No production catalogue or source files are used.
"""
import argparse
import base64
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from vrl.library import Library
from vrl.server import handler_for


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ariadne", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        lib = Library(temp)
        vrl = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(lib))
        os.environ["ARIADNE_VRL_URL"] = f"http://127.0.0.1:{vrl.server_port}"
        sys.path.insert(0, str(args.ariadne.resolve() / "control-plane"))
        import server as ariadne
        host = ThreadingHTTPServer(("127.0.0.1", 0), ariadne.AriadneHandler)
        origin = f"http://127.0.0.1:{host.server_port}"
        for srv in (vrl, host):
            threading.Thread(target=srv.serve_forever, daemon=True).start()

        def call(path, method="GET", body=None):
            headers = {"X-Forwarded-Proto":"https"}
            if body is not None:
                headers.update({"Origin":origin, "Content-Type":"application/json"})
            req = urllib.request.Request(origin + path, method=method, headers=headers,
                data=json.dumps(body).encode() if body is not None else None)
            with urllib.request.urlopen(req, timeout=15) as response:
                return response.read()

        def image(colour):
            out = io.BytesIO()
            Image.new("RGB", (64, 48), colour).save(out, "PNG")
            return base64.b64encode(out.getvalue()).decode()

        try:
            assert b"vrl-banner" in call("/create")
            assert b"/vrl/" in call("/visual-reference-library")
            assert b"Register asset" in call("/vrl/")
            assert json.loads(call("/vrl/api/v1/info"))["origins"]
            source = {"filename":"portrait.png", "data":image("teal")}
            inspected = json.loads(call("/vrl/api/v1/inspect", "POST", source))
            assert lib.assets()["total"] == 0
            asset = json.loads(call("/vrl/api/v1/assets", "POST", {
                **source, "title":"Test portrait", "origin":"photograph", "approved":True,
                "expected_sha256":inspected["facts"]["sha256"]}))
            import vrl_bridge
            assert vrl_bridge.approved_image(asset["id"])[0] == "image/png"
            candidate = json.loads(call("/vrl/api/v1/assets", "POST", {
                "filename":"candidate.png", "data":image("purple"), "title":"Candidate",
                "origin":"generated", "purpose":"reference", "approved":True}))
            assert candidate["approved"] and lib.assets()["total"] == 2
            print("PASS: Ariadne Create, workspace, proxy inspection, registration and approved-image adapter.")
            print("PASS: isolated candidate registration; no generation engine or Rust host started.")
        finally:
            for srv in (host, vrl):
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    main()
