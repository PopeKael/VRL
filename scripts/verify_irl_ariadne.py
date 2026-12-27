"""Exercise the installed Ariadne HTTP handler with disposable roots and VRL."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import urllib.request

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vrl.library import Library
from vrl.server import handler_for


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('ariadne', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        archive, inbox = root / 'archive', root / 'inbox'
        archive.mkdir(); inbox.mkdir()
        source = inbox / '2026-02-03-valley.png'
        Image.new('RGB', (80, 50), 'teal').save(source)
        original = source.read_bytes()
        config = root / 'irl.json'
        config.write_text(json.dumps({'data': str(root / 'irl'), 'roots': {'archive': str(archive), 'inbox': str(inbox)}}), encoding='utf-8')
        os.environ['ARIADNE_IRL_CONFIG'] = str(config)
        library = Library(root / 'vrl')
        vrl = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(library))
        os.environ['ARIADNE_VRL_URL'] = f'http://127.0.0.1:{vrl.server_port}'
        sys.path.insert(0, str(args.ariadne.resolve() / 'control-plane'))
        import server
        from irl import webapi
        cat, jobs = webapi.configure(root / 'irl', {'archive': archive, 'inbox': inbox},
            classifier=lambda p: ({'category':'nature','description':'Valley','tags':['hills'],'confidence':.8}, 'test'))
        host = ThreadingHTTPServer(('127.0.0.1', 0), server.AriadneHandler)
        origin = f'http://127.0.0.1:{host.server_port}'
        for srv in (vrl, host): threading.Thread(target=srv.serve_forever, daemon=True).start()

        def call(path, data=None):
            headers = {'X-Forwarded-Proto':'https'}
            if data is not None: headers.update({'Origin':origin, 'Content-Type':'application/json'})
            req = urllib.request.Request(origin + path, headers=headers,
                data=json.dumps(data).encode() if data is not None else None)
            with urllib.request.urlopen(req, timeout=30) as response: return response.read()

        def api(path, data=None): return json.loads(call('/irl/api/v1/' + path, data))
        try:
            assert b'Image Reference Library' in call('/create')
            assert b'Discover from IRL' in call('/visual-reference-library')
            assert b'irl-ui.js' in call('/image-reference-library')
            assert b'irl-ui.js' in call('/visual-reference-library/discover')
            job = api('jobs', {'kind':'scan', 'root':'inbox'})['id']
            def wait(ident):
                end = time.monotonic() + 15
                while time.monotonic() < end:
                    row = next(x for x in api('jobs') if x['id'] == ident)
                    if row['state'] == 'completed': return
                    if row['state'] == 'paused': raise AssertionError(row)
                    time.sleep(.05)
                raise AssertionError('Job timed out')
            wait(job)
            ident = api('assets?root=inbox')['items'][0]['id']
            wait(api('jobs', {'kind':'classify', 'ids':[ident]})['id'])
            assert api('assets/' + ident)['suggestion']['category'] == 'nature'
            api('assets/' + ident + '/review', {'category':'nature', 'title':'Valley'})
            imported = api('assets/' + ident + '/import', {'title':'Valley', 'origin':'photograph'})
            assert library.asset(imported['id'])['provenance']['irl_asset_id'] == ident
            assert not library.asset(imported['id'])['approved']
            assert api('assets/' + ident + '/import', {'title':'Valley'})['duplicate']
            assert source.read_bytes() == original
            print('PASS: Ariadne pages, scan, fake classification, review, VRL import and duplicate handling.')
            print('PASS: original unchanged. No Rust host, GPU or production catalogue used.')
        finally:
            jobs.close()
            for srv in (host, vrl): srv.shutdown(); srv.server_close()


if __name__ == '__main__': main()
