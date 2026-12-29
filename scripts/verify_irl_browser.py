"""Isolated browser acceptance using the Ariadne handler and synthetic assets."""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image, ImageDraw


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--ariadne',type=Path,required=True)
    p.add_argument('--port',type=int,default=18805)
    args=p.parse_args()
    sys.path.insert(0,str(args.ariadne.resolve()/'control-plane'))
    import server
    server.LOCAL_HTTP_ONLY=True
    server.PUBLIC_ORIGIN=f'http://127.0.0.1:{args.port}'
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from irl import webapi
    with tempfile.TemporaryDirectory(prefix='irl-browser-acceptance-') as tmp:
        root=Path(tmp); inbox=root/'inbox'; archive=root/'archive'
        inbox.mkdir(); archive.mkdir()
        def classify(path,**kwargs):
            return {'short_name':'Workshop Tools','category':'technology','subcategory':'tools',
                    'description':'Tools arranged on a workshop shelf.','tags':['tools'],
                    'asset_type':'graphic','confidence':.99},'synthetic fixture'
        cat,jobs=webapi.configure(root/'data',{'inbox':inbox,'archive':archive},classifier=classify,
                                   allow_writes=True,allow_cleanup=True)
        for n in range(47):
            name=f'Workshop tool {n:03d}.png'
            im=Image.new('RGB',(480,300),(30+n*3,65,85))
            ImageDraw.Draw(im).text((35,35),name,fill='white')
            im.save(inbox/name)
            ident=cat.index('inbox',name)
            if n==3:
                cat.review(ident,{'title':'Approved workshop identifier 42','category':'technology',
                                  'description':'Tools arranged on a workshop shelf.','tags':['tools']})
        class Handler(server.AriadneHandler):
            def do_POST(self):
                if not self.path.startswith('/irl/api/v1/'):
                    self.send_json({'error':'Outside isolated acceptance.'},403);return
                super().do_POST()
            def do_GET(self):
                if not self.path.startswith(('/image-reference-library','/irl/','/irl-ui.',
                                             '/reference-viewer.','/page-shell.','/workspace.css',
                                             '/favicon.svg','/ariadne-')):
                    self.send_json({'error':'Outside isolated acceptance.'},404);return
                super().do_GET()
            def send_bytes(self,payload,content_type,status=200,**kwargs):
                if 'text/html' in content_type and status==200:
                    banner=b'<div style="background:#634c21;color:white;padding:6px">Isolated acceptance - synthetic images and analysis</div>'
                    payload=re.sub(br'(<body[^>]*>)',lambda m:m.group(1)+banner,payload,count=1,flags=re.I)
                return super().send_bytes(payload,content_type,status,**kwargs)
        with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as host:
            print(f'Isolated acceptance on {server.PUBLIC_ORIGIN}/image-reference-library?view=inbox',flush=True)
            try: host.serve_forever()
            finally: jobs.close()


if __name__=='__main__': main()
