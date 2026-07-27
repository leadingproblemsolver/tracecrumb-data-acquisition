import unittest
from tracecrumb_acquisition.apify import actor_path, choose_actor

class ApifyTests(unittest.TestCase):
    def test_actor_path(self):
        self.assertEqual(actor_path('apify/google-search-scraper'),'apify~google-search-scraper')

    def test_discovery_alias(self):
        entry={'category':'x','discovery_actor':'owner/actor'}
        self.assertEqual(choose_actor(entry,'primary'),'owner/actor')

if __name__=='__main__': unittest.main()

from pathlib import Path
import tempfile


class FakeApifyClient:
    def request_json(self, method, url, **kwargs):
        if '/runs?' in url:
            return {'data': {'id': 'run123', 'status': 'READY'}}
        if '/actor-runs/run123?' in url:
            return {'data': {'id': 'run123', 'status': 'SUCCEEDED', 'usageTotalUsd': 0.12}}
        if '/actor-runs/run123/dataset/items' in url:
            return [{'url': 'https://example.com/a', 'body': 'content'}]
        raise AssertionError(url)


class ApifyRunTests(unittest.TestCase):
    def test_run_preserves_raw_dataset_and_manifest(self):
        from tracecrumb_acquisition.apify import run_actor
        root=Path(tempfile.mkdtemp())
        result=run_actor(actor_id='owner/actor',actor_input={'q':'x'},category='reddit_thread',batch_id='b1',query='x',storage_root=root,token='secret',client=FakeApifyClient())
        self.assertEqual(result['run_id'],'run123')
        self.assertTrue(Path(result['raw_path']).exists())
        self.assertTrue((root/'00_manifests/reddit_thread/b1.json').exists())
