import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from irl import historical_gallery
from pathlib import Path

from irl import webapi


class GalleryBatchTests(unittest.TestCase):
    def test_snapshot_serves_without_repeating_sql(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat, jobs = webapi.configure(root / 'data', {'archive': root})
            try:
                data = historical_gallery._read(cat)
                historical_gallery._save(cat, data)
                historical_gallery.snapshot(cat)
                with patch.object(historical_gallery, '_read', side_effect=AssertionError('unexpected read')):
                    for sort in ('oldest', 'newest'):
                        status, _, body = webapi.dispatch('GET', '/irl/api/v1/assets?root=archive'
                            '&historical=1&quick=1&compact=1&sort=' + sort)
                        self.assertEqual(status, 200)
                        self.assertEqual(body['items'], [])
            finally:
                jobs.close()
                webapi._instance = None

    def test_cold_process_loads_persisted_snapshot_without_catalogue_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat, jobs = webapi.configure(root / 'data', {'archive': root})
            try:
                data = historical_gallery._read(cat)
                historical_gallery._save(cat, data)
                with patch.object(historical_gallery, '_read', side_effect=AssertionError('unexpected scan')):
                    loaded = historical_gallery.snapshot(cat)
                self.assertIsNotNone(loaded)
                self.assertEqual(loaded['assets'], data['assets'])
            finally:
                jobs.close()
                webapi._instance = None

    def test_ordered_quick_pages_match_full_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat, jobs = webapi.configure(root / 'data', {'archive': root})
            try:
                with cat.connect() as db:
                    db.executemany(
                        """INSERT INTO assets(id,root,path,path_key,sha256,size,mtime_ns,
                        width,height,format,title,status,created,image_date)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        [(f'id-{i:03}', 'archive', f'{i}.jpg', f'{i}.jpg', '', 1, 1,
                          10, 10, 'JPG', str(i), 'indexed', '2026-01-01',
                          f'2026-01-{i % 28 + 1:02}') for i in range(49)])
                historical_gallery._save(cat, historical_gallery._read(cat))
                for historical in (False, True):
                    for direction in ('oldest', 'newest'):
                        params = f'root=archive&quick=1&compact=1&sort={direction}'
                        if historical:
                            params += '&historical=1'
                        def page(offset, limit):
                            return webapi._dispatch('GET', '/irl/api/v1/assets?' + params +
                                                   f'&offset={offset}&limit={limit}')[2]
                        whole = page(0, 42)
                        parts = [page(i, 6) for i in range(0, 42, 6)]
                        self.assertEqual([r['id'] for r in whole['items']],
                                         [r['id'] for p in parts for r in p['items']])
                        self.assertTrue(parts[-1]['has_more'])
                        self.assertFalse(page(42, 6)['items'] == [])
                        self.assertIsNone(parts[0]['total'])
            finally:
                jobs.close()
                webapi._instance = None
