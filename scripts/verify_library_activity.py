"""Exercise a read-only source inbox with a disposable local catalogue."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl import webapi
from irl.jobs import Jobs
from operation_state import report
from integration.library_activity import preferred


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inbox', type=Path, required=True)
    parser.add_argument('--serve', action='store_true', help='Serve the disposable UI on loopback')
    parser.add_argument('--exercise-recovery', action='store_true',
                        help='Exercise cancellation, failure and worker restart with a controlled classifier')
    parser.add_argument('--real-classification', type=Path, metavar='ARIADNE_CONTROL_PLANE')
    args = parser.parse_args()
    classifier = lambda path: ({'category':'other', 'description':'Controlled test'}, 'test fixture')
    if args.real_classification:
        # The existing Rust admission lease is still required by this adapter.
        sys.path.append(str(args.real_classification))
        from irl.ariadne_ai import classify
        classifier = classify
    with tempfile.TemporaryDirectory(prefix='irl-activity-') as temporary:
        cat, jobs = webapi.configure(temporary, {'inbox':args.inbox}, classifier)
        try:
            if args.serve:
                class Handler(BaseHTTPRequestHandler):
                    def handle_request(self):
                        if self.path in ('/page-shell.css', '/page-shell.js'):
                            status, mime, data = 200, 'text/plain', b''
                        else:
                            body = None
                            if self.command == 'POST':
                                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                            try:
                                status, mime, data = webapi.dispatch(self.command, self.path, body)
                            except Exception as exc:
                                status, mime, data = 400, 'application/json', {'error':str(exc)}
                        if not isinstance(data, bytes):
                            data = json.dumps(data).encode()
                        self.send_response(status)
                        self.send_header('Content-Type', mime)
                        self.send_header('Content-Length', str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                    do_GET = do_POST = handle_request
                server = ThreadingHTTPServer(('127.0.0.1', 18792), Handler)
                print('Disposable test UI: http://127.0.0.1:18792/image-reference-library?view=inbox', flush=True)
                try:
                    server.serve_forever()
                finally:
                    server.server_close()
                return

            def wait(ident):
                last = None
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    state = next(j for j in jobs.list() if j['id'] == ident)
                    presentation = preferred()
                    signature = (state['state'], (state['operation'] or {}).get('stage'),
                                 presentation[0] if presentation else 'idle')
                    if signature != last:
                        print(signature, flush=True)
                        last = signature
                    if state['state'] in ('completed','paused','cancelled'):
                        return state
                    time.sleep(.1)
                raise TimeoutError(ident)

            start = time.monotonic()
            discovery = wait(jobs.submit('inventory', root='inbox'))
            print('Discovery:', discovery['total'], 'items in', round(time.monotonic()-start, 2), 'seconds', flush=True)
            assets = cat.search(root='inbox', limit=1)['items']
            if assets:
                asset = assets[0]['id']
                if args.exercise_recovery:
                    entered, release = threading.Event(), threading.Event()
                    def controlled(path):
                        report('waiting', 'Waiting for GPU')
                        entered.set()
                        release.wait(10)
                        report('working', 'AI analysis and classification')
                        return {'category':'other'}, 'controlled test'
                    jobs.classifier = controlled
                    cancelled = jobs.submit('classify', ids=[asset])
                    if not entered.wait(10):
                        raise TimeoutError('Classifier did not enter')
                    print('Controlled waiting:', preferred(), flush=True)
                    jobs.action(cancelled, 'cancel')
                    release.set()
                    assert wait(cancelled)['state'] == 'cancelled'
                    jobs.classifier = lambda path: (_ for _ in ()).throw(RuntimeError('Controlled failure'))
                    failed = jobs.submit('classify', ids=[asset])
                    assert wait(failed)['state'] == 'paused'
                    jobs.close()
                    jobs = Jobs(cat, lambda path: ({'category':'other'}, 'controlled test'))
                    jobs.action(failed, 'resume')
                    assert wait(failed)['state'] == 'completed'
                    print('Controlled cancellation, failure, restart and resume passed', flush=True)
                result = wait(jobs.submit('classify', ids=[asset]))
                print('Controlled classification:', result['state'], result['error'] or '', flush=True)
        finally:
            jobs.close()


if __name__ == '__main__':
    main()
