import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch, MagicMock
from contextlib import contextmanager
import io
import sys
import types
import threading

from PIL import Image
from irl.catalogue import Catalogue, digest, image_date
from irl.filing import file_asset, cleanup_inbox
from irl.jobs import Jobs


def picture(path, colour='red'):
    Image.new('RGB', (80, 50), colour).save(path)


class IRLTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.inbox, self.archive = self.base / 'inbox', self.base / 'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.source = self.inbox / '2026-02-03-valley.png'
        picture(self.source)
        self.cat = Catalogue(self.base / 'data', {'inbox': self.inbox, 'archive': self.archive})

    def wait_job(self, jobs, ident, state='completed'):
        end = time.monotonic() + 8
        while time.monotonic() < end:
            row = next(x for x in jobs.list() if x['id'] == ident)
            if row['state'] == state: return row
            time.sleep(.03)
        self.fail('Job did not reach ' + state + ': ' + repr(jobs.list()))

    def test_index_search_duplicates_and_source_change(self):
        original = self.source.read_bytes()
        ident = self.cat.index('inbox', self.source.name)
        self.assertEqual(ident, self.cat.index('inbox', self.source.name))
        duplicate = self.archive / 'copy.png'; duplicate.write_bytes(original)
        other = self.cat.index('archive', duplicate.name)
        self.assertEqual([other], self.cat.get(ident)['duplicates'])
        self.cat.review(ident, {'title':'Valley study', 'category':'nature', 'tags':['mountains']})
        self.assertEqual(1, self.cat.search('mountains', category='nature')['total'])
        self.assertEqual(original, self.source.read_bytes())
        self.assertTrue(self.cat.thumbnail(ident).startswith(b'\xff\xd8'))
        picture(self.source, 'blue')
        with self.assertRaises(ValueError): self.cat.content(ident)
        self.cat.index('inbox', self.source.name)
        self.assertEqual('needs_review', self.cat.get(ident)['status'])

    def test_browse_order_search_and_compact_results(self):
        for name in ('2024-01-01-city.png', '2025-02-01-forest.png', '2023-03-01-city.png'):
            picture(self.archive / name)
            self.cat.index('archive', name)
        newest = self.cat.search(root='archive', compact=True)['items']
        self.assertTrue(newest[0]['title'].startswith('2025'))
        self.assertEqual('filename', newest[0]['date_source'])
        self.assertNotIn('metadata', newest[0])
        oldest = self.cat.search(root='archive', sort='oldest')['items']
        self.assertTrue(oldest[0]['title'].startswith('2023'))
        self.assertEqual(2, self.cat.search('city', sort='relevance')['total'])
        for order in ('recently_added', 'alphabetical'):
            self.assertEqual(1, len(self.cat.search(root='archive', sort=order, limit=1)['items']))
        with self.assertRaises(ValueError): self.cat.search(sort='invalid')
        self.assertEqual('capture', image_date({'capture_date':'2020:04:05 12:30:00'}, '2024-01-01-x.jpg', 0)[1])
        self.assertEqual('filesystem', image_date({}, '2024-99-99-x.jpg', 0)[1])

    def test_review_undo_and_conflict_guard(self):
        ident = self.cat.index('inbox', self.source.name)
        before = self.cat.get(ident)
        self.cat.review(ident, {'title':'Reviewed', 'category':'nature/mountains'})
        self.assertEqual(1, self.cat.search(category='nature')['total'])
        restored = self.cat.undo_review(ident)
        self.assertEqual(before['title'], restored['title'])
        with self.assertRaises(ValueError): self.cat.undo_review(ident)

    def test_failed_scan_items_can_be_retried(self):
        bad = self.inbox / 'broken.png'; bad.write_bytes(b'invalid')
        jobs = Jobs(self.cat)
        try:
            ident = jobs.submit('scan', root='inbox'); row = self.wait_job(jobs, ident)
            self.assertEqual(1, row['failed']); self.assertEqual(1, len(jobs.detail(ident)['errors']))
            picture(bad, 'blue'); jobs.action(ident, 'retry')
            row = self.wait_job(jobs, ident); self.assertEqual(0, row['failed'])
        finally: jobs.close()

    def test_path_safety_and_invalid_images(self):
        for path in ('../archive/a.png', str(self.source), ''):
            with self.assertRaises(ValueError): self.cat.path('inbox', path)
        (self.inbox / 'bad.png').write_bytes(b'not an image')
        with self.assertRaises(OSError): self.cat.index('inbox', 'bad.png')

    def test_filing_opt_in_verified_and_idempotent(self):
        ident = self.cat.index('inbox', self.source.name)
        self.cat.review(ident, {})
        with self.assertRaises(ValueError): file_asset(self.cat, ident)
        before = digest(self.source)
        result = file_asset(self.cat, ident, True)
        target = self.archive / 'Other' / '2026' / self.source.name
        self.assertEqual(before, digest(target)); self.assertFalse(self.source.exists())
        self.assertFalse(result['source_retained'])
        self.assertEqual(result, file_asset(self.cat, ident, True))
        target.write_bytes(b'conflict')
        with self.assertRaises(ValueError): file_asset(self.cat, ident, True)
        self.assertEqual(b'conflict', target.read_bytes())

    def test_interrupted_stage_recovered(self):
        ident = self.cat.index('inbox', self.source.name); self.cat.review(ident, {})
        from irl.filing import initialise
        from irl.catalogue import stamp
        initialise(self.cat)
        dest = '2026/02/' + self.source.name
        stage = dest + '.test.partial'
        partial = self.cat.path('archive', stage); partial.parent.mkdir(parents=True); partial.write_bytes(b'partial')
        with self.cat.connect() as db:
            db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?)',
                       ('test', ident, dest, digest(self.source), stage, 'planned', stamp()))
        before=digest(self.source)
        file_asset(self.cat, ident, True)
        self.assertFalse(partial.exists()); self.assertEqual(before, digest(self.cat.path('archive', dest)))

    def test_cleanup_requires_verified_destination_and_retains_recovery(self):
        ident = self.cat.index('inbox', self.source.name); self.cat.review(ident, {})
        original = self.source.read_bytes()
        with self.assertRaises(ValueError): cleanup_inbox(self.cat, ident, True)
        from irl.filing import _file_asset
        _file_asset(self.cat, ident)
        with self.assertRaises(ValueError): cleanup_inbox(self.cat, ident)
        destination = self.archive / 'Other' / '2026' / self.source.name
        destination.write_bytes(b'changed')
        with self.assertRaises(ValueError): cleanup_inbox(self.cat, ident, True)
        self.assertEqual(original, self.source.read_bytes())
        destination.write_bytes(original)
        saved = cleanup_inbox(self.cat, ident, True)
        self.assertEqual(original, saved.read_bytes()); self.assertFalse(self.source.exists())
        self.assertEqual(saved, cleanup_inbox(self.cat, ident, True))

    def test_assisted_batch_persists_review_results(self):
        ids = [self.cat.index('inbox', self.source.name)]
        for n in range(39):
            name = f'batch-{n}.png'
            picture(self.inbox / name)
            ids.append(self.cat.index('inbox', name))
        jobs = Jobs(self.cat, lambda path: ({'category':'nature','tags':['hill']}, 'fixture'))
        try:
            ident = jobs.submit('classify', root='inbox', ids=ids, mode='assisted')
            self.wait_job(jobs, ident)
            row = next(r for r in jobs.list() if r['id']==ident)
            self.assertEqual((40, 40, 0), tuple(row[k] for k in ('total','done','failed')))
            self.assertTrue(all(self.cat.get(i)['status']=='needs_review' for i in ids))
            self.assertTrue(all(self.cat.get(i)['suggestion'] for i in ids))
            self.assertTrue(self.source.exists())
            self.assertEqual([], list(self.archive.iterdir()))
        finally:
            jobs.close()

    def test_background_scan_classify_and_resume(self):
        def classify(path): return {'category':'nature','description':'A valley','tags':['hill'],'confidence':.8}, 'fake'
        jobs = Jobs(self.cat, classify)
        try:
            self.wait_job(jobs, jobs.submit('scan', root='inbox'))
            ident = self.cat.search(root='inbox')['items'][0]['id']
            self.wait_job(jobs, jobs.submit('classify', ids=[ident]))
            self.assertEqual('needs_review', self.cat.get(ident)['status'])
            self.assertEqual('nature', self.cat.get(ident)['suggestion']['category'])
        finally: jobs.close()

    def test_fast_inventory_then_verified_scan(self):
        jobs = Jobs(self.cat)
        try:
            self.wait_job(jobs, jobs.submit('inventory', root='inbox'))
            item = self.cat.search(root='inbox')['items'][0]
            self.assertEqual('unverified', item['status']); self.assertEqual('', item['sha256'])
            self.assertEqual([], self.cat.get(item['id'])['duplicates'])
            self.assertTrue(self.cat.thumbnail(item['id']).startswith(b'\xff\xd8'))
            self.wait_job(jobs, jobs.submit('scan', root='inbox'))
            verified = self.cat.get(item['id'])
            self.assertEqual(digest(self.source), verified['sha256'])
            self.assertEqual('indexed', verified['status'])
        finally: jobs.close()

    def test_maintenance_yields_to_application_jobs(self):
        ident = self.cat.index('inbox', self.source.name)
        entered, release = threading.Event(), threading.Event()
        original = self.cat.prepare_index
        def slow(*args, **kwargs):
            entered.set(); release.wait(5)
            return original(*args, **kwargs)
        with patch.object(self.cat, 'prepare_index', side_effect=slow):
            maintenance = Jobs(self.cat, maintenance=True)
            app = None
            try:
                scan = maintenance.submit('scan', root='inbox')
                self.assertTrue(entered.wait(5))
                app = Jobs(self.cat, lambda p: ({'category':'nature','tags':[]}, 'fake'))
                classify = app.submit('classify', ids=[ident])
                release.set()
                self.wait_job(app, classify)
                self.assertTrue(maintenance.stop.is_set())
                self.wait_job(app, scan)
            finally:
                release.set(); maintenance.close()
                if app: app.close()

    def test_interrupted_job_resumes(self):
        from irl.catalogue import stamp
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)', ('interrupted','scan','running',json.dumps({'root':'inbox'}),stamp(),stamp(),''))
            db.execute('INSERT INTO job_items VALUES(?,?,?,?)', ('interrupted',self.source.name,'running',''))
        jobs = Jobs(self.cat)
        try:
            self.wait_job(jobs, 'interrupted', 'paused')
            jobs.action('interrupted','resume'); self.wait_job(jobs, 'interrupted')
        finally: jobs.close()

    def test_denied_inference_pauses_and_autonomous_requires_rules(self):
        ident = self.cat.index('inbox', self.source.name)
        def denied(path): raise RuntimeError('Host denied admission')
        jobs = Jobs(self.cat, denied)
        try:
            with self.assertRaises(ValueError): jobs.submit('classify', ids=[ident], mode='autonomous')
            job = jobs.submit('classify', ids=[ident]); self.wait_job(jobs, job, 'paused')
            jobs.action(job, 'cancel'); self.wait_job(jobs, job, 'cancelled')
            self.assertIsNone(self.cat.get(ident)['suggestion'])
        finally: jobs.close()

    def test_vision_adapter_requires_and_releases_host_lease(self):
        from irl.ariadne_ai import classify
        events = []
        @contextmanager
        def lease(*args, **kwargs):
            events.append('admitted')
            try: yield {}
            finally: events.append('released')
        host = types.SimpleNamespace(DEFAULT_ENDPOINT='http://127.0.0.1:11434', inference_lease=lease)
        response = io.BytesIO(json.dumps({'response':json.dumps({'category':'nature','tags':['hill'],'confidence':.8})}).encode())
        with patch.dict(sys.modules, {'ollama_runtime':host}), patch('irl.ariadne_ai.urlopen', return_value=response) as request:
            result, model = classify(self.source)
        self.assertEqual(['admitted','released'], events)
        self.assertEqual('nature', result['category']); request.assert_called_once()
        @contextmanager
        def denied(*args, **kwargs):
            raise RuntimeError('Host denied admission')
            yield
        host.inference_lease = denied
        with patch.dict(sys.modules, {'ollama_runtime':host}), patch('irl.ariadne_ai.urlopen') as request:
            with self.assertRaises(RuntimeError): classify(self.source)
            request.assert_not_called()

    def test_vision_adapter_uses_host_workload_and_model_activity(self):
        from irl.ariadne_ai import classify
        events = []

        @contextmanager
        def gpu():
            events.append('gpu acquired')
            try: yield
            finally: events.append('gpu released')

        @contextmanager
        def activity(model, *, context_length):
            self.assertEqual(4096, context_length)
            events.append('model acquired')
            try: yield
            finally: events.append('model released')

        host = types.SimpleNamespace(DEFAULT_ENDPOINT='http://127.0.0.1:11434', inference_lease=None)
        with patch.dict(sys.modules, {'ollama_runtime': host}), patch('irl.ariadne_ai.urlopen', side_effect=OSError('offline')):
            with self.assertRaises(OSError):
                classify(self.source, gpu_admission=gpu, model_activity=activity)
        self.assertEqual(['gpu acquired', 'model acquired', 'model released', 'gpu released'], events)


if __name__ == '__main__': unittest.main()
