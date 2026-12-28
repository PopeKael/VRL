"""Serve a disposable copy of the real catalogue for internal browser review."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue
from irl import webapi


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--port', type=int, default=18804)
    a = p.parse_args()
    dbfile = (a.data / 'catalogue.sqlite3').resolve()
    wal = Path(str(dbfile) + '-wal')
    if wal.exists() and wal.stat().st_size: raise SystemExit('Use a checkpointed backup.')
    cfg = json.loads((a.data / 'config.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory(dir='.work') as tmp:
        with sqlite3.connect(dbfile.as_uri() + '?mode=ro&immutable=1', uri=True) as src:
            with sqlite3.connect(str(Path(tmp) / 'catalogue.sqlite3')) as dst: src.backup(dst)
        cat = Catalogue(tmp, cfg['roots'])
        webapi._instance = cat, SimpleNamespace(classifier=None, allow_writes=False, allow_cleanup=False)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = urlsplit(self.path).path
                if path in ('/image-reference-library', '/irl-ui.js', '/irl-ui.css') or path.startswith('/irl/api/'):
                    try:
                        status, mime, body = webapi.dispatch('GET', self.path)
                    except (OSError, ValueError, KeyError):
                        status, mime, body = 503, 'text/plain', b'Preview unavailable'
                else:
                    status, mime, body = 200, 'text/plain', b''
                if not isinstance(body, bytes): body = json.dumps(body).encode()
                self.send_response(status)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(('127.0.0.1', a.port), Handler) as server:
            print(f'Preview http://127.0.0.1:{a.port}/image-reference-library', flush=True)
            try: server.serve_forever()
            except KeyboardInterrupt: pass


if __name__ == '__main__': main()
