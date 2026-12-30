"""Exercise the real TLS gateway, core VRL dispatch and bridge with a temporary catalogue."""
import ast
import datetime
import importlib
import importlib.util
import io
import ipaddress
import json
import os
from pathlib import Path
import ssl
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlparse

from PIL import Image
from vrl.library import Library
from vrl.server import handler_for

ARIADNE = Path(__file__).resolve().parents[2] / "Ariadne" / "control-plane"
AVAILABLE = (ARIADNE / "https_gateway.py").is_file() and importlib.util.find_spec("cryptography") is not None


@unittest.skipUnless(AVAILABLE, "Sibling Ariadne checkout and cryptography are required")
class GatewayIntegrationTests(unittest.TestCase):
    def test_save_approval_master_and_persistence_over_tls(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sys.path.insert(0, str(ARIADNE))
            try:
                gateway = importlib.import_module("https_gateway")
                bridge = importlib.import_module("vrl_bridge")
            finally:
                sys.path.remove(str(ARIADNE))
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "VRL test")])
            now = datetime.datetime.now(datetime.timezone.utc)
            cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                    .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
                    .not_valid_after(now+datetime.timedelta(days=1))
                    .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
                    .add_extension(x509.BasicConstraints(ca=True, path_length=None), True).sign(key, hashes.SHA256()))
            cert_path, key_path = root/"cert.pem", root/"key.pem"
            cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                  serialization.NoEncryption()))
            context = ssl.create_default_context(cafile=str(cert_path))
            library = Library(root/"catalogue")
            servers = []
            def start(server):
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                servers.append((server, thread))
                return server.server_port
            try:
                vrl_port = start(ThreadingHTTPServer(("127.0.0.1", 0), handler_for(library)))
                # Compile the actual core dispatch methods without importing or starting
                # the production core's unrelated services.
                tree = ast.parse((ARIADNE/"server.py").read_text(encoding="utf-8"))
                cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "AriadneHandler")
                methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in {"vrl_request", "do_PATCH"}]
                namespace = {"urlparse":urlparse, "vrl_request_id":gateway.vrl_request_id,
                             "vrl_trace":gateway.vrl_trace, "SHUTDOWN_REQUESTED":False}
                exec(compile(ast.Module(body=methods, type_ignores=[]), str(ARIADNE/"server.py"), "exec"), namespace)
                class Core(BaseHTTPRequestHandler):
                    vrl_request = namespace["vrl_request"]
                    do_PATCH = namespace["do_PATCH"]
                    def do_GET(self): self.vrl_request()
                    def do_POST(self): self.vrl_request()
                    def _camera_request_origin_is_trusted(self, **_): return self.headers.get("Origin") == "https://ariadne.test"
                    def send_bytes(self, data, mime, status):
                        self.send_response(status); self.send_header("Content-Type", mime)
                        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
                    def send_json(self, data, status=200):
                        self.send_bytes(json.dumps(data).encode(), "application/json", status)
                    def log_message(self, *_): pass
                core_port = start(ThreadingHTTPServer(("127.0.0.1", 0), Core))
                edge = gateway.create_gateway({"bind":"127.0.0.1", "port":0, "allowed_peers":["127.0.0.1"],
                    "certificate":str(cert_path), "private_key":str(key_path),
                    "core_url":f"http://127.0.0.1:{core_port}", "ollama_url":f"http://127.0.0.1:{core_port}"})
                edge_port = start(edge)
                with patch.object(bridge, "BASE", f"http://127.0.0.1:{vrl_port}"), patch.dict(os.environ, {"LOCALAPPDATA":directory}):
                    def call(path, method="GET", body=None):
                        headers = {"Origin":"https://ariadne.test", "X-VRL-Request-ID":"a"*32}
                        if body is not None: headers["Content-Type"] = "application/json"
                        req = urllib.request.Request(f"https://127.0.0.1:{edge_port}/vrl/api/v1/" + path,
                            data=json.dumps(body).encode() if body is not None else None, method=method, headers=headers)
                        with urllib.request.urlopen(req, context=context, timeout=10) as response:
                            self.assertTrue(response.headers["Content-Type"].startswith("application/json"))
                            return json.load(response)
                    with self.assertRaises(urllib.error.HTTPError) as unsupported:
                        call("assets", "TRACE")
                    self.assertEqual(unsupported.exception.code, 501)
                    self.assertEqual(unsupported.exception.headers.get_content_type(), "application/json")
                    self.assertIn("request method", json.load(unsupported.exception)["message"])
                    import base64
                    image = io.BytesIO(); Image.new("RGB", (32, 40), "red").save(image, "PNG")
                    asset = call("assets", "POST", {"title":"Test portrait", "data":base64.b64encode(image.getvalue()).decode(),
                                                     "provenance":{"irl_asset_id":"test-source"}})
                    aid = asset["id"]
                    saved = call("assets/"+aid, "PATCH", {"title":"Edited portrait", "tags":["portrait"]})
                    self.assertEqual(saved["title"], "Edited portrait")
                    self.assertFalse(saved["approved"])
                    call("assets/"+aid, "PATCH", {"approved":True})
                    ref = call("references", "POST", {"name":"Test character", "category":"characters", "asset_ids":[aid]})
                    call("references/"+ref["id"], "PATCH", {"master_id":aid})
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        call("assets/"+aid, "PATCH", {"approved":False})
                    self.assertEqual(error.exception.code, 409)
                    self.assertEqual(error.exception.headers.get_content_type(), "application/json")
                    reopened = Library(root/"catalogue")
                    self.assertEqual(reopened.asset(aid)["provenance"]["irl_asset_id"], "test-source")
                    self.assertTrue(reopened.asset(aid)["approved"])
                    self.assertEqual(reopened.references()[0]["master_id"], aid)
                    log = (root/"Ariadne"/"vrl-http.log").read_text(encoding="utf-8")
                    self.assertIn('"hop":"https-gateway"', log)
                    self.assertIn('"hop":"ariadne-core"', log)
                    self.assertIn('"status":409', log)
                    self.assertNotIn("Edited portrait", log)
            finally:
                for server, thread in reversed(servers):
                    server.shutdown(); server.server_close(); thread.join(timeout=3)
                # Windows cannot remove the temporary log while its handler is open.
                if gateway._vrl_log:
                    for handler in list(gateway._vrl_log.handlers):
                        gateway._vrl_log.removeHandler(handler); handler.close()
                    gateway._vrl_log = None
