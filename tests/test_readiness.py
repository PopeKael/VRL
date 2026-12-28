import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image
from irl.catalogue import Catalogue, digest, dump, stamp
from irl.filing import file_asset, cleanup_inbox, plan_asset
from irl.filing_policy import safe_component, slug
from irl import reconciliation
from irl.jobs import Jobs
from vrl.library import Library


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.inbox, self.archive = self.base/'inbox', self.base/'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.cat = Catalogue(self.base/'data', {'inbox':self.inbox,'archive':self.archive})

    def image(self, path, colour='red'):
        Image.new('RGB',(48,32),colour).save(path)

    def asset(self, name='IMG001.png', colour='red'):
        self.image(self.inbox/name,colour)
        return self.cat.index('inbox',name)

    def test_batch_approval_filing_links_and_duplicates(self):
        first = self.asset('thumbnail.png')
        second = self.asset('another.png')
        with self.cat.connect() as db:
            for ident in (first,second):
                db.execute('INSERT INTO suggestions VALUES(?,?,?,?)',
                           (ident,dump({'category':'technology','subcategory':'studio','description':'Desk','tags':['desk']}),'test',stamp()))
                db.execute("UPDATE assets SET status='needs_review' WHERE id=?", (ident,))
        self.cat.approve_suggestions([first,second])
        a = file_asset(self.cat,first,True)
        b = file_asset(self.cat,second,True)
        self.assertEqual(a['archive_asset'],b['archive_asset'])
        dest = self.cat.get(a['archive_asset'])
        self.assertEqual('technology/studio',dest['category'])
        self.assertEqual(2,len(dest['filing_links']))
        cleanup_inbox(self.cat,first,True)
        cleanup_inbox(self.cat,second,True)
        self.assertEqual(2,self.cat.summary()['filed'])
        self.assertFalse((self.inbox/'thumbnail.png').exists())

    def test_collision_and_failed_copy_never_overwrite(self):
        ident = self.asset('overlay.png')
        self.cat.review(ident,{'title':'Festive overlay','category':'other'})
        plan = plan_asset(self.cat,ident)
        target = self.cat.path('archive',plan['relative'])
        target.parent.mkdir(parents=True)
        self.image(target,'blue')
        original = digest(target)
        self.assertNotEqual(plan['relative'],plan_asset(self.cat,ident)['relative'])
        with patch('irl.filing.shutil.copyfileobj',side_effect=OSError('network failure')):
            with self.assertRaises(OSError): file_asset(self.cat,ident,True)
        self.assertEqual(original,digest(target))
        self.assertTrue((self.inbox/'overlay.png').exists())
        filed = file_asset(self.cat,ident,True)
        self.assertTrue(filed['source_retained'])

    def test_reconcile_rename_modify_missing_and_offline(self):
        ident = self.asset('one.png')
        (self.inbox/'one.png').rename(self.inbox/'renamed.png')
        plan = reconciliation.inspect(self.cat,'inbox')
        self.assertEqual('relocated',plan['changes'][0]['kind'])
        reconciliation.apply(self.cat,plan)
        self.assertEqual('renamed.png',self.cat.get(ident)['path'])
        self.image(self.inbox/'renamed.png','blue')
        plan = reconciliation.inspect(self.cat,'inbox')
        self.assertEqual('modified',plan['changes'][0]['kind'])
        reconciliation.apply(self.cat,plan)
        (self.inbox/'renamed.png').unlink()
        plan = reconciliation.inspect(self.cat,'inbox')
        self.assertEqual('missing',plan['changes'][0]['kind'])
        reconciliation.apply(self.cat,plan)
        self.assertEqual(1,self.cat.summary()['exceptions'])
        self.inbox.rename(self.base/'offline')
        with self.assertRaises(OSError): reconciliation.inspect(self.cat,'inbox')

    def test_scope_skips_approved_and_unattended_is_gated(self):
        first = self.asset('first.png')
        second = self.asset('second.png','blue')
        self.cat.review(first,{'title':'Approved','category':'nature'})
        jobs = Jobs(self.cat,lambda p: ({'category':'nature','tags':[]},'test'))
        try:
            with self.assertRaises(ValueError):
                jobs.submit('classify',root='inbox',mode='autonomous_file')
            job = jobs.submit('classify',root='inbox',mode='analysis_only',batch_size=1)
            end = time.monotonic()+8
            while time.monotonic()<end:
                row = next(r for r in jobs.list() if r['id']==job)
                if row['state']=='completed': break
                time.sleep(.05)
            self.assertEqual('completed',row['state'])
            self.assertEqual('reviewed',self.cat.get(first)['status'])
            self.assertEqual('analysed',self.cat.get(second)['status'])
        finally: jobs.close()

    def test_vrl_storage_change_requires_existing_verified_copies(self):
        library = Library(self.base/'vrl',storage_dir=self.base/'fast')
        path = self.base/'sample.png'; self.image(path)
        item = library.register({'title':'Sample'},path.read_bytes())
        with self.assertRaises(ValueError): Library(self.base/'vrl',storage_dir=self.base/'slow')
        slow = self.base/'slow'; slow.mkdir()
        for f in (self.base/'fast').iterdir(): (slow/f.name).write_bytes(f.read_bytes())
        moved = Library(self.base/'vrl',storage_dir=slow)
        self.assertEqual(path.read_bytes(),moved.content(item['id'])[1])

    def test_irl_import_materialises_existing_linked_vrl_asset(self):
        import hashlib
        library = Library(self.base/'vrl', roots={'photos':self.inbox})
        path = self.inbox/'linked.png'
        self.image(path)
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        linked = library.register({'title':'Linked','root':'photos','path':path.name})
        imported = library.register({'title':'Imported','expected_sha256':sha,
            'provenance':{'irl_asset_id':'test-irl','sha256':sha}},data)
        self.assertEqual(linked['id'],imported['id'])
        self.assertIsNone(imported['root'])
        self.assertTrue(imported['managed_copy_added'])
        path.unlink()
        self.assertEqual(data,library.content(linked['id'])[1])
        with library.connect() as db:
            actions = [r[0] for r in db.execute('SELECT action FROM events ORDER BY seq')]
        self.assertIn('linked_source_preserved',actions)
        self.assertIn('managed_copy_added',actions)

    def test_windows_name_rules(self):
        self.assertEqual('hello-world',slug('Hello / World'))
        for name in ('CON','LPT1.txt','../escape','bad:name'):
            with self.assertRaises(ValueError): safe_component(name)

    def test_associations_search_and_undo(self):
        ident = self.asset()
        self.cat.review(ident,{'title':'Studio','category':'technology',
            'details':{'asset_type':'graphic','origin':'digital artwork','origin_basis':'inferred',
                       'collections':['Winter Collection'],'entities':['Example Person']}})
        self.assertEqual(1,self.cat.search('Winter',sort='relevance')['total'])
        self.cat.review(ident,{'details':{'collections':['Summer Collection']}})
        self.assertEqual(0,self.cat.search('Winter')['total'])
        self.cat.undo_review(ident)
        self.assertEqual(1,self.cat.search('Winter')['total'])
