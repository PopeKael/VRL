from datetime import date
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from irl.catalogue import Catalogue
from irl.filing import file_asset, plan_asset
from irl.filing_policy import archive_filename, validate_filename


class ArchiveNamingTests(unittest.TestCase):
    def test_ariadne_state_identifiers_survive_saved_suggestions(self):
        from irl.batches import candidate
        from irl.filing_policy import archive_filename
        from datetime import date
        item = {'title':'ariadne_error_cromakey','path':'ariadne_error_cromakey.png','status':'needs_review',
                'category':'','description':'','tags':[],'details':{}}
        fields = candidate(item, {'short_name':'Fantasy Character','category':'people'})
        self.assertEqual('Ariadne Error Cromakey',fields['title'])
        self.assertEqual('2026-12-20-ariadne-error-cromakey.png',
                         archive_filename(dict(item,**fields),date(2026,12,20),'.png'))

    def test_generated_names_use_saved_semantics_and_preserve_extension(self):
        item = {'title':'ariadne-image-20261220T050522761865Z-97bf05a0_2026-12-21_21-21-43',
                'suggestion':{'short_name':'Automated Manufacturing Facility'}}
        self.assertEqual('2026-12-20-automated-manufacturing-facility.PNG',
                         archive_filename(item,date(2026,12,20),'.PNG'))
        self.assertEqual('2026-12-20-neon-harmony.png',archive_filename(
            {'title':'Neon Harmony_2026-12-25_07-59-02'},date(2026,12,20),'.png'))
        self.assertEqual('2026-12-20-klf-sofa-001.png',archive_filename(
            {'title':'KLF_SOFA_001','details':{'asset_type':'overlay'}},date(2026,12,20),'.png'))
        for name in ('2026-12-20-ariadne-image-97bf05a0.png','2026-12-20-img-1234.jpg',
                     '2026-12-20-scene-2026-12-21-21-21-43.png','2026-12-20-untitled-thumbnail.png'):
            with self.assertRaises(ValueError): validate_filename(name)
        with self.assertRaises(ValueError): archive_filename({'title':'IMG_1234'},date.today(),'.jpg')

    def test_reserved_destinations_and_changed_plan_are_guarded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); inbox=root/'inbox'; archive=root/'archive'; inbox.mkdir(); archive.mkdir()
            cat=Catalogue(root/'data',{'inbox':inbox,'archive':archive}); ids=[]
            for i in range(2):
                name=f'2026-12-20-source-{i}.png'
                Image.new('RGB',(20,20),(i*100,0,0)).save(inbox/name)
                ident=cat.index('inbox',name); ids.append(ident)
                cat.review(ident,{'title':'Factory Interior','category':'technology','description':'Industrial factory interior.'})
            first=plan_asset(cat,ids[0])['relative']
            second=plan_asset(cat,ids[1],reserved={first})['relative']
            self.assertNotEqual(first,second)
            with self.assertRaises(ValueError): file_asset(cat,ids[0],True,second)
            self.assertFalse(list(archive.rglob('*.png')))
            file_asset(cat,ids[0],True,first)
            file_asset(cat,ids[1],True,second)
            self.assertTrue((archive/first).is_file()); self.assertTrue((archive/second).is_file())
            self.assertEqual(ids[0],cat.get(cat.get(ids[0])['filing_links'][0]['id'])['metadata']['filing_sources'][0]['asset_id'])
