import json
from pathlib import Path
import tempfile
import time
import unittest

from PIL import Image
from irl.catalogue import Catalogue, dump, stamp, encode_thumbnail
from irl.filing import file_asset, cleanup_inbox
from irl.job_state import describe, superseded
from irl.jobs import Jobs


class BatchReadinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.inbox, self.archive = base/'inbox', base/'archive'
        self.inbox.mkdir(); self.archive.mkdir()
        self.roots = {'inbox':self.inbox,'archive':self.archive}
        self.cat = Catalogue(base/'data',self.roots)
        Image.new('RGB',(40,30),'red').save(self.inbox/'IMG123.png')
        self.ident = self.cat.index('inbox','IMG123.png')

    def test_approved_title_persists_and_searches_after_reopen(self):
        self.cat.review(self.ident,{'title':'Nutritional Supplement Container','category':'food/Supplement'})
        filed = file_asset(self.cat,self.ident,True)
        archive = filed['archive_asset']
        self.cat.review(archive,{'title':'Approved Container'})
        reopened = Catalogue(self.cat.data,self.roots)
        self.assertEqual('Approved Container',reopened.get(archive)['title'])
        self.assertEqual(1,reopened.search('Approved Container',root='archive')['total'])
        row = reopened.search(root='archive',compact=True)['items'][0]
        self.assertNotEqual(row['title'],row['filename'])
        self.assertFalse((self.inbox/'IMG123.png').exists())

    def test_filing_counters_cover_verified_and_cleanup(self):
        self.cat.review(self.ident,{'title':'Red Image','category':'other'})
        self.assertEqual(1,self.cat.summary()['ready_to_file'])
        file_asset(self.cat,self.ident,True)
        s = self.cat.summary()
        self.assertEqual((0,1,0,1),(s['ready_to_file'],s['archive_verified'],s['awaiting_cleanup'],s['filed']))
        self.assertEqual(0,s['active_inbox'])
        self.assertEqual(0,self.cat.search(root='inbox',compact=True)['total'])
        self.assertEqual(0,self.cat.search(root='inbox',status='awaiting_cleanup',compact=True)['total'])
        self.assertEqual(1,self.cat.search(root='archive',compact=True)['total'])
        cleanup_inbox(self.cat,self.ident,True)
        s = self.cat.summary()
        self.assertEqual((0,1,0,1),(s['ready_to_file'],s['archive_verified'],s['awaiting_cleanup'],s['filed']))

    def test_job_detail_exposes_progress_counts(self):
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',
                       ('progress','file','paused','{}',stamp(),stamp(),'Paused by operator.'))
            for item,state in [('a','done'),('b','error'),('c','pending')]:
                db.execute('INSERT INTO job_items(job_id,item,state) VALUES(?,?,?)',('progress',item,state))
        jobs=Jobs(self.cat)
        try:
            row=jobs.detail('progress')['job']
            self.assertEqual((3,2),(row['total'],row['done']))
        finally: jobs.close()

    def test_historical_pause_is_not_next_action(self):
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',
                ('old','classify','paused','{}',stamp(),stamp(),'No verified full-GPU residency profile'))
            db.execute('INSERT INTO job_items(job_id,item) VALUES(?,?)',('old',self.ident))
            db.execute('INSERT INTO suggestions VALUES(?,?,?,?)',(self.ident,dump({'category':'food'}),'test',stamp()))
            self.assertTrue(superseded(db,'old','classify'))
        self.assertNotEqual('paused',self.cat.workflow()['next_action']['kind'])
        jobs = Jobs(self.cat)
        try:
            row = next(r for r in jobs.list() if r['id']=='old')
            self.assertEqual('Superseded',row['status_info']['label'])
            with self.assertRaises(ValueError): jobs.action('old','resume')
        finally: jobs.close()

    def test_pause_reasons_and_restart(self):
        for error,label in [('Paused by operator.','Manually paused'),
                            ('Interrupted; resume explicitly.','Interrupted by restart'),
                            ('GPU admission denied','Waiting for resources or calibration'),
                            ('Invalid response','Failed · checkpoint retained')]:
            self.assertEqual(label,describe('paused',error)['label'])
        with self.cat.connect() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',
                       ('interrupted','classify','running','{}',stamp(),stamp(),''))
            db.execute("INSERT INTO job_items(job_id,item,state) VALUES(?,?,'running')",('interrupted',self.ident))
        jobs = Jobs(self.cat)
        try:
            end=time.monotonic()+5
            while time.monotonic()<end:
                row=jobs.detail('interrupted')['job']
                if row['state']=='paused': break
                time.sleep(.03)
            self.assertEqual('Interrupted by restart',row['status_info']['label'])
            with self.cat.connect() as db:
                self.assertEqual('pending',db.execute('SELECT state FROM job_items WHERE job_id=?',('interrupted',)).fetchone()[0])
        finally: jobs.close()

    def test_jpeg_thumbnail_preserves_orientation_and_source(self):
        path=self.inbox/'oriented.jpg'
        image=Image.new('RGB',(1600,900),'blue')
        exif=image.getexif(); exif[274]=6
        image.save(path,exif=exif)
        before=path.read_bytes()
        import io
        with Image.open(io.BytesIO(encode_thumbnail(path))) as thumb:
            self.assertLessEqual(thumb.width,320)
            self.assertLessEqual(thumb.height,240)
            self.assertLess(thumb.width,thumb.height)
        self.assertEqual(before,path.read_bytes())
