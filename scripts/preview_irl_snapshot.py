"""Serve the native Ariadne UI against a temporary live catalogue snapshot.

All source roots are read-only through this server. No inference or filing runs.
"""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('ariadne', type=Path)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--port', type=int, default=18804)
    parser.add_argument('--enrichment-test', action='store_true',
                        help='Enable simulated single-image enrichment and approval on the isolated snapshot only.')
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf-8-sig'))
    with tempfile.TemporaryDirectory(prefix='irl-snapshot-') as temp:
        data = Path(temp)
        source = sqlite3.connect((Path(config['data'])/'catalogue.sqlite3').resolve().as_uri()+'?mode=ro', uri=True)
        target = sqlite3.connect(data/'catalogue.sqlite3')
        try:
            source.backup(target)
            target.execute("UPDATE jobs SET state='paused',error='Snapshot only' WHERE state IN ('queued','running')")
            target.commit()
        finally:
            target.close(); source.close()
        sys.path.insert(0, str(args.ariadne.resolve()/'control-plane'))
        import server
        server.LOCAL_HTTP_ONLY = True
        server.PUBLIC_ORIGIN = f'http://127.0.0.1:{args.port}'
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from irl import webapi
        def fixture(path, **kwargs):
            return ({'short_name':'Person in Workshop','description':'A person in a workshop with tools and shelves.',
                     'category':'people','subcategory':'individual','tags':['workshop','tools'],
                     'asset_type':'image','origin':'unknown','confidence':0.7,
                     'uncertainty':'Origin cannot be determined from appearance.'}, 'preview fixture')
        _, jobs = webapi.configure(data, config['roots'], classifier=fixture if args.enrichment_test else None,
                                   allow_writes=False, allow_cleanup=False)

        class SnapshotHandler(server.AriadneHandler):
            def do_GET(self):
                allowed = ('/image-reference-library', '/irl/', '/irl-ui.', '/reference-viewer.',
                           '/page-shell.', '/workspace.css', '/favicon.svg', '/ariadne-')
                if not self.path.startswith(allowed):
                    self.send_json({'error':'Outside snapshot preview.'}, 404); return
                super().do_GET()

            def do_POST(self):
                path = self.path.split('?', 1)[0]
                if args.enrichment_test and re.fullmatch(
                    r'/irl/api/v1/assets/4ab81732-b98a-4059-9876-b9ff28e387d5/(enrich|enrichment/accept)', path):
                    return super().do_POST()
                if not (path == '/irl/api/v1/jobs' or
                        re.fullmatch(r'/irl/api/v1/assets/[0-9a-f-]{36}/inspect-provenance', path)):
                    self.send_json({'error':'Only discovery and metadata inspection are available.'}, 403); return
                if path == '/irl/api/v1/jobs':
                    # Do not accept a job type supplied by the browser.
                    try:
                        length = int(self.headers.get('Content-Length', '0'))
                        if not 0 < length <= 1024:
                            raise ValueError()
                        body = json.loads(self.rfile.read(length))
                        if body != {'kind':'inventory','root':'inbox'}:
                            raise ValueError()
                        if not self._camera_request_origin_is_trusted(require_origin=True):
                            raise ValueError()
                        self.send_json({'id':jobs.submit('inventory', root='inbox')})
                    except (ValueError, TypeError):
                        self.send_json({'error':'Only inbox discovery is available.'}, 403)
                    return
                super().do_POST()

            def send_bytes(self, payload, content_type, status=200, **kwargs):
                if 'text/html' in content_type and status == 200:
                    banner = b'<div style="background:#634c21;color:white;padding:6px 16px">Catalogue snapshot - isolated metadata writes, no filing or AI</div>'
                    payload = re.sub(br'(<body[^>]*>)', lambda m: m.group(1)+banner, payload, count=1, flags=re.I)
                return super().send_bytes(payload, content_type, status, **kwargs)

        host = ThreadingHTTPServer(('127.0.0.1', args.port), SnapshotHandler)
        print(f'Snapshot preview http://127.0.0.1:{args.port}/image-reference-library?view=inbox', flush=True)
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            jobs.close(); host.server_close()


if __name__ == '__main__':
    main()
