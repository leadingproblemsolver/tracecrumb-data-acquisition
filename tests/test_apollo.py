import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tracecrumb_acquisition.apollo import ApolloConfig, build_params, dependency_levels, flatten, read_config, resolve_macro
from tracecrumb_acquisition.errors import ConfigurationError


class ApolloTests(unittest.TestCase):
    def test_date_macros(self):
        self.assertEqual(resolve_macro("{{today}}",date(2026,7,26)),"2026-07-26")
        self.assertEqual(resolve_macro("{{today-30d}}",date(2026,7,26)),"2026-06-26")

    def test_flatten(self):
        self.assertEqual(flatten({"a":{"b":1},"c":[1,2]}),{"a.b":1,"c":"1;2"})

    def test_dependency_levels(self):
        rows=[
            {"run_order":"1","config_file":"a.csv","depends_on":"","expected_output":"a-results.csv","search_name":"a"},
            {"run_order":"2","config_file":"b.csv","depends_on":"","expected_output":"b-results.csv","search_name":"b"},
            {"run_order":"3","config_file":"c.csv","depends_on":"b-results.csv","expected_output":"c-results.csv","search_name":"c"},
        ]
        self.assertEqual([[r["config_file"] for r in level] for level in dependency_levels(rows)],[['a.csv','b.csv'],['c.csv']])

    def test_path_traversal_rejected(self):
        config=ApolloConfig(Path("bad.csv"),{
            "search_name":"bad","endpoint":"https://api.apollo.io/api/v1/mixed_people/api_search",
            "result_key":"people","per_page":"10","max_pages":"1","output_file":"../bad.csv"
        })
        from tracecrumb_acquisition.apollo import validate_config
        with self.assertRaises(ConfigurationError): validate_config(config)

    def test_repository_config_builds_dynamic_dates(self):
        root=Path(__file__).parents[1]
        config=read_config(root/'configs/apollo/06_TC_S5_Triggered_Accounts_organization_api.csv')
        params=dict(build_params(config,1,Path(tempfile.mkdtemp()),today=date(2026,7,26)))
        self.assertEqual(params['organization_job_posted_at_range[min]'],'2026-06-26')
        self.assertEqual(params['organization_job_posted_at_range[max]'],'2026-07-26')

if __name__=='__main__': unittest.main()

class FakeApolloClient:
    def request_json(self, method, url, **kwargs):
        return {'people': [{'id': 'p1', 'name': 'Engineer'}]}


class ApolloRunTests(unittest.TestCase):
    def test_run_config_writes_output_and_manifest(self):
        from tracecrumb_acquisition.apollo import run_config
        root=Path(tempfile.mkdtemp())
        config=ApolloConfig(Path('test.csv'),{
            'search_name':'test','endpoint':'https://api.apollo.io/api/v1/mixed_people/api_search',
            'result_key':'people','per_page':'10','max_pages':'1','output_file':'results.csv'
        })
        result=run_config(config,root,api_key='secret',client=FakeApolloClient())
        self.assertEqual(result['record_count'],1)
        self.assertTrue((root/'results.csv').exists())
        self.assertTrue((root/'manifests/test.json').exists())
