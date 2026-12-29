"""Loopback HTTP API and standalone browser interface."""
import argparse
import base64
import binascii
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import traceback
from urllib.parse import parse_qs, urlsplit

from .library import CATEGORIES, KINDS, ORIGINS, PURPOSES, MAX_BYTES, Conflict, Library, encode
from reference_viewer import resource
from operation_state import registry, operation

WEB = Path(__file__).with_name("web")
ID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def handler_for(library):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # pythonw has no stderr unless the launcher redirects it.
            if sys.stderr is not None:
                super().log_message(format, *args)

        def reply(self, status, data, content_type="application/json; charset=utf-8"):
            if not isinstance(data, bytes):
                data = encode(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            request_id = self.headers.get("X-VRL-Request-ID", "")
            if re.fullmatch(r"[0-9a-f]{32}", request_id):
                self.send_header("X-VRL-Request-ID", request_id)
                if self.command == "PATCH" and sys.stdout is not None:
                    print(f"VRL HTTP PATCH status={status} content_type={content_type} request_id={request_id}", flush=True)
            self.end_headers()
            self.wfile.write(data)

        def valid_host(self):
            host = self.headers.get("Host", "").lower()
            return bool(re.fullmatch(r"(localhost|127\.0\.0\.1|\[::1\])(:\d+)?", host))

        def run_request(self, method):
            try:
                if not self.valid_host():
                    self.reply(403, {"error": "Loopback host required."})
                    return
                if self.headers.get("Sec-Fetch-Site") == "cross-site":
                    self.reply(403, {"error": "Cross-site requests are disabled."})
                    return
                if method != "GET":
                    origin = self.headers.get("Origin")
                    if origin and urlsplit(origin).netloc.lower() != self.headers.get("Host", "").lower():
                        self.reply(403, {"error": "Cross-origin writes are disabled."})
                        return
                    if self.headers.get_content_type() != "application/json":
                        raise ValueError("Expected application/json.")
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 36 * 1024 * 1024:
                        raise ValueError("Invalid request size.")
                    body = json.loads(self.rfile.read(length))
                    if not isinstance(body, dict):
                        raise ValueError("Expected a JSON object.")
                else:
                    body = {}
                parsed = urlsplit(self.path)
                path, query = parsed.path, parse_qs(parsed.query)
                if method == "GET" and path in ("/reference-viewer.js", "/reference-viewer.css"):
                    mime, data = resource(path[1:])
                    self.reply(200, data, mime)
                    return
                if method == "GET" and path in ("/", "/app.js", "/characters.js", "/style.css"):
                    file = {"/": "index.html", "/app.js": "app.js", "/characters.js": "characters.js", "/style.css": "style.css"}[path]
                    mime = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
                            "characters.js": "text/javascript; charset=utf-8",
                            "style.css": "text/css; charset=utf-8"}[file]
                    self.reply(200, (WEB / file).read_bytes(), mime)
                    return
                if method == "GET" and path == "/api/v1/info":
                    result = {"service": "visual-reference-library", "api_version": 1, "process_id": os.getpid(),
                              "categories": CATEGORIES, "kinds": KINDS,
                              "origins": ORIGINS, "purposes": PURPOSES,
                              "roots": list(library.roots), "max_bytes": MAX_BYTES}
                elif method == "GET" and path == "/api/v1/operations":
                    result = registry.snapshot("vrl")
                elif method == "GET" and path == "/api/v1/assets":
                    get = lambda key, default="": query.get(key, [default])[0]
                    approval = get("approved")
                    if approval not in ("", "true", "false"):
                        raise ValueError("Invalid approval filter.")
                    result = library.assets(get("q"), get("kind"), None if not approval else approval == "true",
                                            get("category"), max(0, int(get("offset", "0"))),
                                            min(100, max(1, int(get("limit", "60")))), get("origin"), get("purpose"))
                elif method == "POST" and path in ("/api/v1/assets", "/api/v1/inspect"):
                    data = None
                    if "data" in body:
                        try:
                            data = base64.b64decode(body["data"], validate=True)
                        except (binascii.Error, TypeError) as exc:
                            raise ValueError("Invalid base64 image.") from exc
                    with operation('vrl', 'Image inspection' if path.endswith('/inspect') else 'Image registration',
                                   'Verifying image contents' if path.endswith('/inspect') else 'Registering and indexing'):
                        if path.endswith("/inspect"):
                            self.reply(200, library.inspect(body, data))
                        else:
                            self.reply(201, library.register(body, data))
                    return
                elif (m := re.fullmatch(rf"/api/v1/assets/({ID})(?:/(content|thumbnail|history))?", path)):
                    ident, part = m.groups()
                    if method == "GET" and part == "content":
                        item, data = library.content(ident)
                        self.reply(200, data, item["mime"])
                        return
                    if method == "GET" and part == "thumbnail":
                        data = library.thumbnail(ident)
                        self.reply(200, data, "image/jpeg")
                        return
                    if method == "GET" and part == "history":
                        result = library.history(ident)
                    elif method == "GET" and not part:
                        result = library.asset(ident)
                    elif method == "PATCH" and not part:
                        result = library.update_asset(ident, body)
                    else:
                        raise KeyError("Route not found.")
                elif path == "/api/v1/character-templates" and method in ("GET", "POST"):
                    result = library.character_templates() if method == "GET" else library.save_character_template(body)
                elif (m := re.fullmatch(r"/api/v1/character-templates/([a-z][a-z0-9_-]{0,63})", path)) and method == "PATCH":
                    result = library.save_character_template(body, m[1])
                elif path == "/api/v1/characters" and method in ("GET", "POST"):
                    result = library.characters() if method == "GET" else library.create_character(body)
                elif (m := re.fullmatch(rf"/api/v1/characters/({ID})(/sources)?", path)):
                    ident, sources = m.groups()
                    if method == "GET" and not sources:
                        result = library.character(ident)
                    elif method == "PATCH" and not sources:
                        result = library.update_character(ident, body)
                    elif method == "POST" and sources:
                        result = library.add_character_source(ident, body.get("asset_id"))
                    else:
                        raise KeyError("Route not found.")
                elif method == "GET" and path == "/api/v1/references":
                    result = library.references()
                elif method == "POST" and path == "/api/v1/references":
                    self.reply(201, library.save_reference(body))
                    return
                elif (m := re.fullmatch(rf"/api/v1/references/({ID})(/history)?", path)):
                    ident, history = m.groups()
                    if method == "GET" and history:
                        result = library.history(ident)
                    elif method == "PATCH" and not history:
                        result = library.save_reference(body, ident)
                    else:
                        raise KeyError("Route not found.")
                else:
                    raise KeyError("Route not found.")
                self.reply(200, result)
            except Conflict as exc:
                self.reply(409, {"error": str(exc), "asset_id": exc.asset_id})
            except KeyError as exc:
                self.reply(404, {"error": str(exc).strip("'")})
            except (ValueError, TypeError, OverflowError) as exc:
                self.reply(400, {"error": str(exc)})
            except OSError:
                self.reply(503, {"error": "Source or catalogue storage is unavailable."})
            except sqlite3.Error:
                if sys.stderr is not None:
                    traceback.print_exc(file=sys.stderr)
                self.reply(500, {"error": "Catalogue operation failed. Check the VRL service log before retrying."})

        def do_GET(self):
            self.run_request("GET")

        def do_POST(self):
            self.run_request("POST")

        def do_PATCH(self):
            self.run_request("PATCH")

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Visual Reference Library")
    parser.add_argument("--data", type=Path, default=Path.home() / ".vrl")
    parser.add_argument("--config", type=Path, help="JSON file containing named source roots")
    parser.add_argument("--storage", type=Path, help="Independent managed asset storage directory")
    parser.add_argument("--port", type=int, default=18791)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
    roots = config.get("roots", {})
    library = Library(args.data, roots, args.storage or config.get("managed_storage") or os.environ.get("ARIADNE_VRL_STORAGE"))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(library))
    print(f"VRL listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
