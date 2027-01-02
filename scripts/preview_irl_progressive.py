"""Preview progressive browsing with an isolated catalogue and simulated indexing.

Use --data to take a read-only SQLite backup of an existing catalogue. Thumbnails
are synthetic and no original files, production jobs or AI services are accessed.
"""
import argparse
from contextlib import closing
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl import webapi
from irl.catalogue import Catalogue


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, help='Source catalogue directory, opened read-only')
    parser.add_argument('--port', type=int, default=18806)
    parser.add_argument('--cold-catalogue', action='store_true',
                        help='Initialize the serving catalogue on the first request, with a writer active.')
    args = parser.parse_args()
    (Path.cwd() / '.work').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='irl-progressive-', dir=Path.cwd() / '.work') as tmp:
        root = Path(tmp)
        os.environ['ARIADNE_IRL_DIAGNOSTICS'] = str(root / 'diagnostics')
        if args.data:
            source = sqlite3.connect((args.data / 'catalogue.sqlite3').resolve().as_uri() + '?mode=ro',
                                     uri=True, timeout=3)
            try:
                with closing(sqlite3.connect(root / 'catalogue.sqlite3')) as dest:
                    deadline = time.monotonic() + 25
                    def progress(status, remaining, total):
                        if time.monotonic() > deadline:
                            raise TimeoutError('Live catalogue backup exceeded 25 seconds; preview cancelled.')
                    source.backup(dest, pages=256, progress=progress, sleep=.05)
                    with dest:
                        dest.execute("UPDATE jobs SET state='paused' WHERE state IN ('queued','running','stopping')")
            finally:
                source.close()
        cat, jobs = webapi.configure(root, {'archive': root / 'archive', 'inbox': root / 'inbox'})
        (root / 'archive').mkdir()
        (root / 'inbox').mkdir()
        if not args.data:
            with cat.connect() as db:
                db.executemany("""INSERT INTO assets(id,root,path,path_key,sha256,size,mtime_ns,
                  width,height,format,title,status,created,image_date) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  [(f'00000000-0000-0000-0000-{i:012d}', 'archive', f'{i}.jpg', f'{i}.jpg',
                    '', 1, 1, 640, 400, 'JPG', f'Study {i:03}', 'indexed', '2026-01-01',
                    f'2026-01-{i % 28 + 1:02}') for i in range(100)])

        def synthetic_thumbnail(ident):
            digest = hashlib.sha256(ident.encode()).digest()
            colour = tuple(55 + x // 2 for x in digest[:3])
            image = Image.new('RGB', (320, 240), colour)
            draw = ImageDraw.Draw(image)
            draw.polygon([(0, 190), (100, 80), (200, 170), (270, 105), (320, 155),
                          (320, 240), (0, 240)], fill='#183d48')
            out = io.BytesIO()
            image.save(out, 'JPEG', quality=82)
            return out.getvalue()

        Catalogue.thumbnail = lambda self, ident: synthetic_thumbnail(ident)
        if args.cold_catalogue:
            config = root / 'preview-config.json'
            config.write_text(json.dumps({'data': str(root), 'roots': {
                'archive': str(root / 'archive'), 'inbox': str(root / 'inbox')}}), encoding='utf-8')
            os.environ['ARIADNE_IRL_CONFIG'] = str(config)
            jobs.close()
            webapi._instance = None
        stop = threading.Event()

        def index_in_background():
            info = SimpleNamespace(st_size=1, st_mtime_ns=1)
            run = str(os.getpid())
            for batch in range(1000):
                if stop.is_set():
                    break
                with cat.connect() as db:
                    cat.inventory_batch(db, 'benchmark', [(f'{run}-{batch}-{i}.jpg', info) for i in range(25)])
                if stop.wait(.05):
                    break

        class Handler(BaseHTTPRequestHandler):
            def send_bytes(self, data, mime, status=200):
                self.send_response(status)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def send_json(self, data, status=200):
                self.send_bytes(json.dumps(data).encode(), 'application/json', status)

            def do_GET(self):
                path = urlsplit(self.path).path
                allowed = (path in ('/image-reference-library', '/irl-ui.js', '/irl-ui.css',
                                    '/reference-viewer.js', '/reference-viewer.css') or
                           path in ('/irl/api/v1/info', '/irl/api/v1/taxonomy', '/irl/api/v1/operations',
                                    '/irl/api/v1/historical', '/irl/api/v1/historical/status',
                                    '/irl/api/v1/assets') or
                           (path.startswith('/irl/api/v1/assets/') and path.endswith('/thumbnail')))
                if allowed and webapi.handle(self):
                    return
                if path in ('/page-shell.css', '/page-shell.js'):
                    self.send_bytes(b'', 'text/css' if path.endswith('.css') else 'text/javascript')
                else:
                    self.send_json({'error': 'Preview is read-only.'}, 403)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
        worker = threading.Thread(target=index_in_background, daemon=True)
        worker.start()
        print(f'Isolated preview ready http://127.0.0.1:{args.port}/image-reference-library?view=historical&perf=1',
              flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            worker.join()
            server.server_close()
            if webapi._instance:
                webapi._instance[1].close()
            else:
                jobs.close()


if __name__ == '__main__':
    main()
