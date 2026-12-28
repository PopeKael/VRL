import json
from pathlib import Path
import tempfile
import time
import unittest

from PIL import Image
from irl.catalogue import Catalogue, dump, stamp
from irl.filing import plan_asset
from irl.jobs import Jobs
from irl.semantic import assess_title, quality, snapshot


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.inbox, self.archive = base/'inbox', base/'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.cat = Catalogue(base/'data', {'inbox':self.inbox,'archive':self.archive})
        self.path = self.inbox/'IMG20261228123125.png'
        Image.new('RGB',(32,24),'red').save(self.path)
        self.ident = self.cat.index('inbox',self.path.name)

    def test_title_and_approved_filename(self):
        for title in ('IMG20261228123125','S__23126052','dashboard','20261228123125'):
            self.assertNotEqual('meaningful',assess_title(title))
        self.assertEqual('meaningful',assess_title('OVERLAY-042','overlay'))
        self.cat.review(self.ident,{'title':'Workshop Tools','category':'technology'})
        self.assertTrue(plan_asset(self.cat,self.ident)['filename'].endswith('-workshop-tools.png'))
        self.assertTrue(self.path.exists())

    def test_pending_selective_approval_and_conflicts(self):
        self.cat.review(self.ident,{'title':'Workshop Portrait','category':'people/wazza'})
        initial = self.cat.get(self.ident)
        eid = self.cat.save_enrichment(self.ident,{'short_name':'Person in Workshop',
            'category':'people','subcategory':'individual','description':'A smiling person among workshop tools.',
            'tags':['tools'],'origin':'ai-generated','origin_evidence':'Uncertain visual inference',
            'entities':['Invented Person']},'test',snapshot(initial))
        pending = self.cat.get(self.ident)
        self.assertEqual('Workshop Portrait',pending['title'])
        self.assertIn('title',pending['enrichment']['payload']['conflicts'])
        self.assertNotIn('entities',pending['enrichment']['payload']['values'])
        result = self.cat.accept_enrichment(self.ident,eid,['description','tags','origin'])
        self.assertEqual('Workshop Portrait',result['title'])
        self.assertEqual('people/wazza',result['category'])
        self.assertEqual('inferred',result['details']['origin_basis'])
        self.assertEqual('ai_suggestion',result['details']['field_provenance']['description']['source'])
        self.cat.review(self.ident,{'title':'Operator change'})
        with self.assertRaises(ValueError): self.cat.accept_enrichment(self.ident,eid,['title'])

    def test_individual_approval_does_not_approve_record(self):
        item = self.cat.get(self.ident)
        eid = self.cat.save_enrichment(self.ident,{'short_name':'Workshop Tools','description':'Tools on a workshop shelf.',
            'category':'technology','tags':['tools']},'test',snapshot(item))
        result = self.cat.accept_enrichment(self.ident,eid,['description'])
        self.assertNotEqual('reviewed',result['status'])
        self.assertEqual(item['title'],result['title'])

    def test_quality_configuration_and_exceptions(self):
        item = self.cat.get(self.ident)
        self.assertIn('Descriptive title required',quality(item,self.cat.data))
        candidate = dict(item,title='Workshop Tools',description='Tools on a workshop shelf.',
                         category='technology',suggestion={'confidence':0.99,'uncertainty':'Possible ambiguity'})
        self.assertIn('Unresolved uncertainty requires review',quality(candidate,self.cat.data))
        (self.cat.data/'semantic-quality.json').write_text(json.dumps({'types':{'overlay':{'exempt':True}}}))
        item['details'] = {'asset_type':'overlay'}
        self.assertEqual([],quality(item,self.cat.data))

    def test_enrichment_job_and_failure_preserve_record(self):
        def classify(path, **kwargs):
            self.assertEqual(self.path,path)
            self.assertIn('title',kwargs['context'])
            return {'short_name':'Red Image','category':'other','description':'A plain red image.','tags':['red']},'test'
        jobs = Jobs(self.cat,classify)
        try:
            ident = jobs.submit('enrich',ids=[self.ident])
            end = time.monotonic()+8
            while time.monotonic()<end:
                job = jobs.detail(ident)['job']
                if job['state'] in ('completed','paused'): break
                time.sleep(.03)
            self.assertEqual('completed',job['state'])
            self.assertIsNotNone(self.cat.get(self.ident)['enrichment'])
            def denied(*args, **kwargs): raise RuntimeError('GPU denied')
            jobs.classifier = denied
            ident = jobs.submit('enrich',ids=[self.ident])
            end = time.monotonic()+8
            while time.monotonic()<end:
                job = jobs.detail(ident)['job']
                if job['state']=='paused': break
                time.sleep(.03)
            self.assertEqual('paused',job['state'])
            self.assertIn('GPU denied',job['error'])
            self.assertIsNotNone(self.cat.get(self.ident)['enrichment'])
        finally: jobs.close()
