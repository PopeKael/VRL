import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from irl.catalogue import Catalogue
from irl.jobs import Jobs
from operation_state import OperationRegistry, registry, report
from integration import library_activity


def wait_for(predicate, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(.03)
    raise AssertionError('Timed out waiting for operation')


class OperationTests(unittest.TestCase):
    def test_priority_and_terminal_dwell(self):
        r = OperationRegistry()
        r.publish('a', 'irl', 'Discovery', 'working', 'Discovering', 2)
        r.publish('a', 'irl', 'Discovery', 'success', 'Complete')
        self.assertEqual(r.snapshot()[0]['done'], 2)
        with patch.object(library_activity, 'registry', r):
            r.publish('test-a', 'irl', 'First', 'working', 'Discovering')
            r.publish('test-b', 'irl', 'Second', 'waiting', 'Waiting for GPU')
            self.assertEqual(library_activity.preferred()[0], 'working')
            r.publish('test-a', 'irl', 'First', 'success', 'Complete')
            self.assertEqual(library_activity.preferred()[0], 'waiting')
            r.publish('test-b', 'irl', 'Second', 'error', 'Failed')
            self.assertEqual(library_activity.preferred()[0], 'error')

    def test_cancel_failure_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inbox = base / 'inbox'
            inbox.mkdir()
            source = inbox / 'sample.png'
            Image.new('RGB', (64, 48), 'red').save(source)
            cat = Catalogue(base / 'data', {'inbox': inbox})
            entered, release = threading.Event(), threading.Event()

            def classify(path):
                report('waiting', 'Waiting for GPU')
                entered.set()
                release.wait(5)
                report('working', 'AI analysis')
                return {'category':'nature'}, 'test'

            jobs = Jobs(cat, classify)
            try:
                discovery = jobs.submit('inventory', root='inbox')
                wait_for(lambda: any(j['id']==discovery and j['state']=='completed' for j in jobs.list()))
                asset = cat.search(root='inbox')['items'][0]['id']
                ident = jobs.submit('classify', ids=[asset])
                self.assertTrue(entered.wait(5))
                self.assertTrue(any(x['id']=='irl:'+ident and x['state']=='waiting' for x in registry.snapshot()))
                jobs.action(ident, 'cancel')
                release.set()
                wait_for(lambda: not any(j['id']==ident and j['state']=='running' for j in jobs.list()))
                self.assertIsNone(cat.get(asset)['suggestion'])
                jobs.classifier = lambda path: (_ for _ in ()).throw(RuntimeError('controlled failure'))
                failure = jobs.submit('classify', ids=[asset])
                wait_for(lambda: any(j['id']==failure and j['state']=='paused' for j in jobs.list()))
                wait_for(lambda: any(x['id']=='irl:'+failure and x['state']=='error' for x in registry.snapshot()))
            finally:
                release.set()
                jobs.close()
            restarted = Jobs(cat, lambda path: ({'category':'nature'}, 'test'))
            try:
                wait_for(lambda: any(x['id']=='irl:'+failure and x['stage']=='Paused after failure' for x in registry.snapshot()))
                restarted.action(failure, 'resume')
                wait_for(lambda: any(j['id']==failure and j['state']=='completed' for j in restarted.list()))
                self.assertEqual(cat.get(asset)['suggestion']['category'], 'nature')
            finally:
                restarted.close()
