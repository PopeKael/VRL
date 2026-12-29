import tempfile
import threading
import time
import unittest
from pathlib import Path

from PIL import Image
from irl import batches, webapi
from irl.catalogue import Catalogue, digest
from irl.jobs import Jobs
from unittest.mock import patch


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.inbox, self.archive = root/'inbox', root/'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.cat = Catalogue(root/'data', {'inbox':self.inbox, 'archive':self.archive})
        self.ids = []
        for n in range(47):
            name = f'Workshop image {n}.png'
            Image.new('RGB', (20,20), (n, 30, 90)).save(self.inbox/name)
            self.ids.append(self.cat.index('inbox', name))

    def wait(self, jobs, ident):
        deadline = time.monotonic()+30
        while time.monotonic()<deadline:
            row = jobs.detail(ident)['job']
            if row['state'] in ('completed','paused','cancelled','failed'):
                self.assertEqual('completed', row['state'])
                self.assertEqual(0, row['failed'])
                return
            time.sleep(.02)
        self.fail('Job did not finish')

    def test_consecutive_analysis_and_guarded_filing(self):
        calls = []
        def classify(path, **kwargs):
            calls.append(path)
            return {'short_name':'Workshop Tools', 'category':'technology',
                    'description':'Tools arranged on a workshop shelf.', 'tags':['tools'],
                    'asset_type':'graphic', 'confidence':.99}, 'fixture'
        jobs = Jobs(self.cat, classify, allow_writes=True, allow_cleanup=True)
        self.addCleanup(jobs.close)
        with patch.object(webapi, '_instance', (self.cat,jobs)):
            for ids in (self.ids[:1], self.ids[1:7], self.ids[7:]):
                analysis = jobs.submit('classify', root='inbox', ids=ids)
                self.wait(jobs, analysis)
                self.assertTrue(all(self.cat.path('inbox',self.cat.get(i)['path']).exists() for i in ids))
                self.assertEqual(len(ids), self.cat.search(root='inbox',status='needs_review')['total'])
                self.assertEqual(0, self.cat.summary()['ready_to_file'])
                if len(ids)==6:
                    self.cat.review(ids[0], {'title':'Approved workshop identifier 42', 'category':'technology',
                                             'description':'Tools arranged on a workshop shelf.','tags':['tools']})
                    self.assertEqual(1,self.cat.summary()['ready_to_file'])
                group = batches.create(self.cat,ids)['id']
                prepared = batches.prepare(self.cat,group)
                entries = [dict(id=i,token=p['token'],destination=p['relative'],acknowledged=True)
                           for i,p in prepared['plans'].items()]
                self.assertEqual(len(ids),len(entries))
                route = f'/irl/api/v1/batches/{group}/approve-and-file'
                body = dict(entries=entries,authorization=prepared['authorization'],confirmed=True)
                _,_,response = webapi.dispatch('POST',route,body)
                with self.assertRaises(ValueError): webapi.dispatch('POST',route,body)
                self.wait(jobs,response['job'])
                self.assertEqual(0,self.cat.search(root='inbox',status='awaiting_cleanup')['total'])
                for i in ids:
                    a=self.cat.get(i)
                    self.assertEqual('filed',a['lifecycle'])
                    self.assertFalse(self.cat.path('inbox',a['path']).exists())
                    self.assertEqual(a['sha256'],digest(self.cat.path('archive',a['filing_links'][0]['path'])))
                if len(ids)==6:
                    self.assertEqual('Approved workshop identifier 42',self.cat.get(ids[0])['title'])
        self.assertEqual(47,len(calls))
        self.assertEqual(0,self.cat.summary()['active_inbox'])

    def test_duplicate_analysis_is_rejected_while_running(self):
        entered, release = threading.Event(), threading.Event()
        def classify(path, **kwargs):
            entered.set(); release.wait(5)
            return {'category':'technology','description':'A workshop tool.'}, 'fixture'
        jobs=Jobs(self.cat,classify)
        try:
            job=jobs.submit('classify',root='inbox',ids=self.ids[:1])
            self.assertTrue(entered.wait(5))
            with self.assertRaises(ValueError): jobs.submit('classify',root='inbox',ids=self.ids[:1])
            release.set(); self.wait(jobs,job)
        finally:
            release.set(); jobs.close()
