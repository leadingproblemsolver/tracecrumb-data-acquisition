import json
import tempfile
import unittest
from pathlib import Path

from tracecrumb_acquisition.quality import evaluate, normalize_record, process_records


class QualityTests(unittest.TestCase):
    def sample(self,url='https://example.com/postmortem'):
        return {
            'url':url,'title':'Database incident postmortem','author':'Reliability Team',
            'created_at':'2026-07-01T12:00:00Z',
            'body':'Incident timeline and root cause analysis. '+('Reliable operational evidence. '*20),
        }

    def test_accepts_substantive_incident_report(self):
        record=normalize_record(self.sample(),category='incident_report',actor_id='a/b',query='incident',batch_id='b1',run_id='r1',collected_at='2026-07-26T00:00:00Z')
        result=evaluate(record,relevance_terms=['incident'])
        self.assertTrue(result['acceptance_tests']['passed'],result['acceptance_tests'])

    def test_rejects_missing_content(self):
        raw={'url':'https://example.com/x','title':'Incident','created_at':'2026-07-01T12:00:00Z'}
        record=normalize_record(raw,category='incident_report',actor_id='a/b',query='incident',batch_id='b1',run_id='r1',collected_at='2026-07-26T00:00:00Z')
        result=evaluate(record,relevance_terms=['incident'])
        self.assertIn('AT-005',result['acceptance_tests']['failed_test_ids'])

    def test_duplicate_is_separated(self):
        root=Path(tempfile.mkdtemp())
        report=process_records([self.sample(),self.sample()],category='incident_report',actor_id='a/b',query='incident',batch_id='b1',run_id='r1',collected_at='2026-07-26T00:00:00Z',storage_root=root,relevance_terms=['incident'])
        self.assertEqual(report['accepted_count'],1)
        self.assertEqual(report['duplicate_count'],1)

if __name__=='__main__': unittest.main()
