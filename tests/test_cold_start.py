import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from irl.catalogue import Catalogue


class ColdStartTests(unittest.TestCase):
    def test_existing_catalogue_browses_while_writer_is_active(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Catalogue(root, {'archive': root})
            writer = sqlite3.connect(root / 'catalogue.sqlite3')
            writer.execute('BEGIN IMMEDIATE')
            finished = threading.Event()
            result = []

            def open_and_browse():
                try:
                    cat = Catalogue(root, {'archive': root})
                    result.append(cat.search(root='archive', compact=True)['total'])
                except Exception as exc:
                    result.append(exc)
                finally:
                    finished.set()

            thread = threading.Thread(target=open_and_browse)
            thread.start()
            try:
                completed_while_locked = finished.wait(2)
            finally:
                writer.rollback()
                writer.close()
                thread.join(20)
            self.assertTrue(completed_while_locked, 'Cold browsing waited for a writer')
            self.assertEqual([0], result)

    def test_missing_defaults_are_restored_on_initialization(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cat = Catalogue(root, {'archive': root})
            with cat.connect() as db:
                db.execute("DELETE FROM taxonomy WHERE name='people'")
            restored = Catalogue(root, {'archive': root})
            self.assertIn('people', restored.taxonomy()['subjects'])
