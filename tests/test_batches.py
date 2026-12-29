import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image
from irl import batches, webapi
from irl.catalogue import Catalogue, dump, stamp
from irl.jobs import Jobs
from irl.filing import plan_asset, file_asset


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.inbox, self.archive = root/'inbox', root/'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.cat = Catalogue(root/'data', {'inbox':self.inbox,'archive':self.archive})
        self.ids = []
        for i in range(3):
            name = f'2026-01-0{i+1}-photo.png'
            Image.new('RGB',(20,20),(i*80,0,0)).save(self.inbox/name)
            self.ids.append(self.cat.index('inbox',name))

    def analysed(self):
        calls = []
        def classify(path, **kwargs):
            calls.append(path)
            return {'short_name':'Workshop Tools','category':'technology','subcategory':'tools',
                    'description':'Tools arranged on a workshop shelf.','tags':['tools'],
                    'asset_type':'graphic','confidence':0.7,'uncertainty':'Origin uncertain.'}, 'test'
        jobs = Jobs(self.cat,classify)
        try:
            job = jobs.submit('classify',root='inbox',ids=self.ids)
            deadline = time.monotonic()+10
            while time.monotonic()<deadline:
                state = jobs.detail(job)['job']['state']
                if state in ('completed','paused','failed'): break
                time.sleep(.03)
            self.assertEqual('completed',state)
        finally: jobs.close()
        self.assertEqual(3,len(calls))
        return job

    def test_saved_results_gate_deferral_and_guarded_filing(self):
        job = self.analysed()
        rows = batches.results(self.cat,job)['items']
        self.assertEqual(3,len(rows))
        self.assertTrue(all(r['concerns'] and not r['blocking'] for r in rows))
        self.assertTrue(all(self.cat.get(i)['enrichment'] for i in self.ids))
        row = rows[0]
        entry = {'id':row['id'],'token':row['token'],'acknowledged':False}
        with self.assertRaises(ValueError): batches.approve(self.cat,job,[entry])
        batches.defer(self.cat,job,[row['id']],True)
        entry['acknowledged'] = True
        with self.assertRaises(ValueError): batches.approve(self.cat,job,[entry])
        batches.defer(self.cat,job,[row['id']],False)
        fields = row['fields']
        item = dict(self.cat.get(row['id']),**fields)
        preview = plan_asset(self.cat,row['id'],item_override=item)
        self.assertFalse(any(self.archive.rglob('*.png')))
        self.assertEqual([row['id']],batches.approve(self.cat,job,[entry]))
        approved = self.cat.get(row['id'])
        self.assertEqual(fields['title'],approved['title'])
        self.assertEqual('reviewed',approved['status'])
        self.assertEqual('batch_analysis',approved['details']['field_provenance']['title']['source'])
        self.assertEqual(preview['relative'],plan_asset(self.cat,row['id'])['relative'])
        file_asset(self.cat,row['id'],True)
        self.assertTrue(batches.describe(self.cat,row['id'])['filed'])
        self.assertTrue((self.archive/preview['relative']).exists())
        self.assertFalse(self.cat.path('inbox',approved['path']).exists())

    def test_stale_and_previously_approved_metadata(self):
        job = self.analysed()
        row = batches.describe(self.cat,self.ids[0])
        self.cat.review(self.ids[0],{'title':'OVERLAY-042','category':'technology',
                                    'description':'Approved production identifier.','tags':['overlay'],
                                    'details':{'asset_type':'overlay'}})
        with self.assertRaises(ValueError):
            batches.approve(self.cat,job,[{'id':row['id'],'token':row['token'],'acknowledged':True}])
        reviewed = batches.describe(self.cat,self.ids[0])
        self.assertEqual('OVERLAY-042',reviewed['fields']['title'])
        self.assertFalse(reviewed['concerns'])
        self.assertEqual('OVERLAY-042',batches.candidate(dict(self.cat.get(self.ids[0]),status='needs_review'),
            {'short_name':'Other Title','category':'technology'})['title'])

    def test_collective_api_uses_prepared_destinations(self):
        job = self.analysed()
        jobs = Jobs(self.cat, allow_writes=True, allow_cleanup=True)
        self.addCleanup(jobs.close)
        with patch.object(webapi, '_instance', (self.cat,jobs)):
            _, _, prepared = webapi.dispatch('POST',f'/irl/api/v1/batches/{job}/prepare',{})
            self.assertFalse(prepared['errors'])
            entries, reserved = [], []
            for ident in sorted(self.ids):
                plan = prepared['plans'][ident]
                reserved.append(plan['relative'])
                entries.append(dict(id=ident,token=plan['token'],acknowledged=True,destination=plan['relative']))
            self.assertEqual(len(reserved),len(set(reserved)))
            route=f'/irl/api/v1/batches/{job}/approve-and-file'
            with self.assertRaises(ValueError): webapi.dispatch('POST',route,{'entries':entries})
            body={'entries':entries,'authorization':prepared['authorization'],'confirmed':True}
            _, _, result = webapi.dispatch('POST',route,body)
            with self.assertRaises(ValueError): webapi.dispatch('POST',route,body)
            deadline = time.monotonic()+10
            while time.monotonic()<deadline:
                state = jobs.detail(result['job'])['job']['state']
                if state in ('completed','paused','failed'): break
                time.sleep(.03)
            self.assertEqual('completed',state)
            self.assertTrue(all(batches.describe(self.cat,i)['filed'] for i in self.ids))
            self.assertTrue(all((self.archive / p).is_file() for p in reserved))

    def test_selection_state_uses_saved_analysis_and_preserves_explicit_membership(self):
        self.analysed()
        rows = batches.selection_state(self.cat,self.ids[:2])
        self.assertEqual(set(self.ids[:2]),{r['id'] for r in rows})
        self.assertTrue(all(r['workflow']=='review' and r['display_title']=='Workshop Tools' for r in rows))
        self.cat.review(self.ids[0],{'title':'Approved Tool Shelf','category':'technology',
                                     'description':'A shelf of workshop tools.','tags':['tools']})
        row = batches.selection_state(self.cat,[self.ids[0]])[0]
        self.assertEqual(('filing','Approved Tool Shelf'),(row['workflow'],row['display_title']))


if __name__ == '__main__': unittest.main()
