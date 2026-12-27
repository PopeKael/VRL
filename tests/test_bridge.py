import base64
import io
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from PIL import Image
from integration import vrl_bridge as bridge
from vrl.library import Library
from vrl.server import handler_for


class BridgeTests(unittest.TestCase):
    def test_launch_and_stop_owned_standalone_service(self):
        with tempfile.TemporaryDirectory() as temp:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            root = Path(__file__).resolve().parents[1]
            with patch.object(bridge, "BASE", f"http://127.0.0.1:{port}"), patch.dict(os.environ, {
                "ARIADNE_VRL_ROOT":str(root), "ARIADNE_VRL_DATA":temp
            }):
                try:
                    bridge.ensure_running()
                    self.assertTrue(bridge._ready())
                    self.assertIsNotNone(bridge._child)
                    self.assertTrue((Path(temp) / "catalogue.sqlite3").exists())
                finally:
                    bridge._stop_owned()

    def test_proxy_and_comfy_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            library = Library(Path(temp))
            image = io.BytesIO()
            Image.new("RGB", (16, 16), "green").save(image, "PNG")
            asset = library.register({"title":"Test", "kind":"photograph"}, image.getvalue())
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(library))
            received = []
            class Comfy(BaseHTTPRequestHandler):
                def do_POST(self):
                    received.append((self.path, self.headers["Content-Type"],
                                     self.rfile.read(int(self.headers["Content-Length"]))))
                    result = json.dumps({"name":"uploaded.png", "subfolder":""}).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(result)
            engine = ThreadingHTTPServer(("127.0.0.1", 0), Comfy)
            for srv in (server, engine):
                threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                with patch.object(bridge, "BASE", f"http://127.0.0.1:{server.server_port}"):
                    self.assertEqual(bridge.proxy_path("/vrl/api/v1/assets?q=hero"), "/api/v1/assets?q=hero")
                    target = bridge.proxy_path("/vrl/api/v1/inspect")
                    request = json.dumps({"filename":"test.png", "data":base64.b64encode(image.getvalue()).decode()}).encode()
                    status, _, body = bridge.request(target, "POST", request, "application/json")
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(body)["duplicate_id"], asset["id"])
                    self.assertEqual(library.assets()["total"], 1)
                    with self.assertRaises(ValueError):
                        bridge.proxy_path("/vrl/../../secret")
                    with self.assertRaises(ValueError):
                        bridge.approved_image(asset["id"])
                    library.update_asset(asset["id"], {"approved":True})
                    name = bridge.upload_comfy(asset["id"], f"http://127.0.0.1:{engine.server_port}")
                    self.assertEqual(name, "uploaded.png")
                    self.assertEqual(received[0][0], "/upload/image")
                    self.assertIn(image.getvalue(), received[0][2])
            finally:
                for srv in (server, engine):
                    srv.shutdown()
                    srv.server_close()
