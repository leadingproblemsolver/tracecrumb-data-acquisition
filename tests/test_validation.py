import unittest
from pathlib import Path
from tracecrumb_acquisition.validation import validate_repository

class ValidationTests(unittest.TestCase):
    def test_repository_static_validation(self):
        root=Path(__file__).parents[1]
        report=validate_repository(root,live=False)
        self.assertTrue(report.ok,report.errors)

if __name__=='__main__': unittest.main()
