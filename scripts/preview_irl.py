"""Isolated Ariadne UI preview with synthetic images and a fake classifier."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time

from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vrl.library import Library
from vrl.server import handler_for


def main():
    p = argparse.ArgumentParser()
    p.add_argument('ariadne', type=Path); p.add_argument('--port', type=int, default=18803)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix='irl-preview-') as tmp:
        root = Path(tmp); archive = root / 'archive'; inbox = root / 'inbox'
        archive.mkdir(); inbox.mkdir()
        colours = ['#357b81','#6d688e','#548476','#8b705c','#527599','#727b56']
        for i in range(16):
            im = Image.new('RGB', (640, 400), '#142b38'); d = ImageDraw.Draw(im)
            d.rectangle((0, 0, 640, 210), fill=colours[i % len(colours)])
            d.ellipse((450-i*9, 45, 510-i*9, 105), fill='#e5bd7e')
            d.polygon([(0,320),(150,140+i*4),(310,280),(470,165),(640,260),(640,400),(0,400)], fill='#254b54')
            d.polygon([(0,365),(220,255),(400,330),(640,245),(640,400),(0,400)], fill='#142f39')
            im.save(archive / f'2026-06-{i+1:02d}-landscape.png')
        Image.new('RGB', (400, 640), '#72598a').save(inbox / '2026-07-01-portrait.png')
        config = root / 'config.json'; config.write_text(json.dumps({'data':str(root/'irl'), 'roots':{'archive':str(archive),'inbox':str(inbox)}}))
        os.environ['ARIADNE_IRL_CONFIG'] = str(config)
        lib = Library(root/'vrl'); vrl = ThreadingHTTPServer(('127.0.0.1',0), handler_for(lib))
        os.environ['ARIADNE_VRL_URL'] = f'http://127.0.0.1:{vrl.server_port}'
        sys.path.insert(0, str(a.ariadne.resolve()/'control-plane'))
        import server
        server.LOCAL_HTTP_ONLY = True
        server.PUBLIC_ORIGIN = f'http://127.0.0.1:{a.port}'
        # Exercise the checkout under review even before it is installed in Ariadne.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from irl import webapi
        cat, jobs = webapi.configure(root/'irl', {'archive':archive,'inbox':inbox},
            classifier=lambda p: ({'category':'nature','description':'Illustrated landscape','tags':['mountains'],
                                   'confidence':.82,'alternatives':[{'category':'places','confidence':.61}]}, 'preview-fake'),
            allow_writes=True, allow_cleanup=True)
        for name in cat.discover('archive'): cat.index('archive', name)
        ident = cat.index('inbox', '2026-07-01-portrait.png')
        jobs.submit('classify', ids=[ident])
        class PreviewHandler(server.AriadneHandler):
            def do_POST(self):
                if not self.path.startswith('/irl/api/v1/'):
                    self.send_json({'error':'Production actions are disabled in this preview.'}, 403); return
                super().do_POST()

            def do_PATCH(self):
                self.send_json({'error':'Production actions are disabled in this preview.'}, 403)

            def do_GET(self):
                allowed = ('/create', '/image-reference-library', '/visual-reference-library', '/irl/', '/irl-ui.',
                           '/vrl/', '/page-shell.', '/workspace.css', '/favicon.svg', '/ariadne-')
                if not self.path.startswith(allowed):
                    self.send_json({'error':'Production endpoints are disabled in this preview.'}, 404); return
                super().do_GET()

            def send_bytes(self, payload, content_type, status=200, **kwargs):
                if 'text/html' in content_type and status == 200:
                    banner = b'<div style="background:#634c21;color:white;padding:6px 16px;font:14px system-ui">Isolated preview - synthetic images and simulated AI</div>'
                    payload = re.sub(br'(<body[^>]*>)', lambda m: m.group(1)+banner, payload, count=1, flags=re.I)
                return super().send_bytes(payload, content_type, status, **kwargs)

        host = ThreadingHTTPServer(('127.0.0.1', a.port), PreviewHandler)
        threading.Thread(target=vrl.serve_forever, daemon=True).start()
        print(f'Isolated preview http://127.0.0.1:{a.port}/create (synthetic images, fake AI)', flush=True)
        try: host.serve_forever()
        except KeyboardInterrupt: pass
        finally:
            jobs.close(); host.server_close(); vrl.shutdown(); vrl.server_close()


if __name__ == '__main__': main()
