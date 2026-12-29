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
        self.assertFalse(filed['source_retained'])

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

    def test_active_inbox_history_and_reappearing_path(self):
        ident = self.asset('history.png')
        self.cat.review(ident, {'title':'Approved','category':'nature'})
        from irl.filing import _file_asset
        _file_asset(self.cat, ident)
        cleanup_inbox(self.cat, ident, True)
        self.assertEqual(0, self.cat.search(root='inbox')['total'])
        self.assertEqual(1, self.cat.search(root='inbox', status='source_removed')['total'])
        self.assertEqual(0, self.cat.summary()['active_inbox'])
        self.image(self.inbox/'history.png', 'blue')
        with self.cat.connect() as db:
            self.cat.inventory_batch(db, 'inbox', [('history.png', (self.inbox/'history.png').stat())])
        self.assertEqual('source_removed', self.cat.get(ident)['status'])
        self.assertEqual(1, self.cat.summary()['exceptions'])
        with self.assertRaises(ValueError): self.cat.index('inbox','history.png')
        with self.assertRaises(ValueError): self.cat.review(ident, {'title':'Changed'})
        with self.assertRaises(ValueError): self.cat.undo_review(ident)

    def test_inspection_reconciles_only_technical_fields(self):
        ident = self.asset('portrait.png')
        self.cat.review(ident, {'title':'Wazza in the Workshop','category':'people/wazza',
                                'description':'Approved description','tags':['approved']})
        original = (self.inbox/'portrait.png').read_bytes()
        with self.cat.connect() as db:
            db.execute('UPDATE assets SET width=0,height=0 WHERE id=?',(ident,))
        first = self.cat.inspect_provenance(ident)
        second = self.cat.inspect_provenance(ident)
        item = self.cat.get(ident)
        self.assertEqual(first, second)
        self.assertEqual((48,32),(item['width'],item['height']))
        self.assertEqual(('Wazza in the Workshop','people/wazza','Approved description',['approved']),
                         (item['title'],item['category'],item['description'],item['tags']))
        self.assertEqual('extracted',item['metadata']['source_inspection']['state'])
        self.assertEqual(original,(self.inbox/'portrait.png').read_bytes())
        (self.inbox/'portrait.png').unlink()
        with self.assertRaises(OSError): self.cat.inspect_provenance(ident)
        item = self.cat.get(ident)
        self.assertEqual('unavailable',item['metadata']['source_inspection']['state'])
        self.assertEqual('Wazza in the Workshop',item['title'])
        self.assertIn('source_provenance',item['metadata'])

    def test_workflow_uses_persisted_review_and_paused_reason(self):
        ident = self.asset()
        self.cat.review(ident, {'title':'Ready','category':'nature'})
        self.assertEqual(('file',ident),tuple(self.cat.workflow()['next_action'][k] for k in ('kind','asset')))
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs(id,kind,state,request,created,updated,error) VALUES(?,?,?,?,?,?,?)',
                       ('paused-job','classify','paused','{}','1','1','GPU admission denied'))
        from irl.filing import _file_asset
        _file_asset(self.cat, ident)
        self.assertEqual('cleanup',self.cat.workflow()['next_action']['kind'])
        cleanup_inbox(self.cat, ident, True)
        action = self.cat.workflow()['next_action']
        self.assertEqual('paused',action['kind'])
        self.assertEqual('GPU admission denied',action['reason'])

    def test_dismissal_survives_registry_restart_and_reappears_on_change(self):
        from irl import webapi
        from operation_state import registry
        ident = 'irl:11111111-1111-1111-1111-111111111111'
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs(id,kind,state,request,created,updated,error) VALUES(?,?,?,?,?,?,?)',
                       (ident[4:],'classify','paused','{}','1','1','GPU unavailable'))
        self.addCleanup(registry.forget, ident)
        with patch.object(webapi, '_instance', (self.cat, None)):
            registry.publish(ident,'irl','Classification','error','Paused')
            rows = webapi.dispatch('GET','/irl/api/v1/operations')[2]['items']
            token = next(r['ack_token'] for r in rows if r['id']==ident)
            webapi.dispatch('POST','/irl/api/v1/acknowledge',{'id':ident,'token':token})
            registry.forget(ident)
            registry.publish(ident,'irl','Classification','warning','Paused')
            rows = webapi.dispatch('GET','/irl/api/v1/operations')[2]['items']
            self.assertFalse(any(r['id']==ident for r in rows))
            with self.cat.connect() as db:
                db.execute("UPDATE jobs SET updated='2' WHERE id=?",(ident[4:],))
            rows = webapi.dispatch('GET','/irl/api/v1/operations')[2]['items']
            self.assertTrue(any(r['id']==ident for r in rows))
