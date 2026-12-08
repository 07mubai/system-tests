"""Offline checks for folder scope/reporting; no browser or network."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from support.environment_scope import selection
from support.folder_report import write_plan, write_report


class FolderScopeChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.settings = SimpleNamespace(base_url='https://offline.example.test', stage='post_release',
            enterprise_scope='single', ordinary_accounts=[object()],
            redactor=SimpleNamespace(clean=lambda value: value))
        self.collected = [
            dict(nodeid='folder::recent', case_id='FOLDER-025', prerequisite_status='eligible', prerequisite_reason=''),
            dict(nodeid='folder::shared', case_id='FOLDER-025', prerequisite_status='blocked', prerequisite_reason='[BLOCKED] Second member missing')]
        self.state = dict(run_dir=self.directory, settings=self.settings, collected=self.collected,
                          results=[], runtime=None, environment_exclusions=[])

    def report(self, collect_only=False):
        config = SimpleNamespace(getoption=lambda name, default=None: {
            'collectonly': collect_only, 'case_id': ['FOLDER-025']}.get(name, default))
        write_report(SimpleNamespace(config=config), 0, self.state)
        return json.loads((self.directory/'results.json').read_text(encoding='utf-8'))

    def test_single_enterprise_sharing_needs_members_not_second_enterprise(self):
        item = SimpleNamespace(fixturenames=['other_api'], get_closest_marker=lambda name: None)
        self.assertEqual(selection(self.settings, item, 'folder')[0], 'blocked')
        self.settings.ordinary_accounts.append(object())
        self.assertEqual(selection(self.settings, item, 'folder')[0], 'eligible')

    def test_plan_separates_single_member_and_receiver(self):
        write_plan(self.state)
        plan = json.loads((self.directory/'test-plan.json').read_text(encoding='utf-8'))
        self.assertEqual(plan['ordinary_member_accounts'], 1)
        self.assertEqual([x['prerequisite_status'] for x in plan['tests']], ['eligible', 'blocked'])
        self.assertIn('FOLDER-021', plan['excluded_case_ids'])
        self.assertIn('FOLDER-026', plan['manual_case_ids'])

    def test_collection_is_not_execution_or_release_result(self):
        report = self.report(collect_only=True)
        self.assertEqual(report['release_gate'], 'not_evaluated')
        self.assertEqual(report['execution_status'], 'collected_only')
        self.assertFalse(report['run_complete'])
        self.assertEqual(report['reported_executions'], 0)
        self.assertEqual(report['counts']['passed'], 0)

    def test_passed_recent_does_not_hide_blocked_receiver(self):
        self.state['results'] = [
            dict(nodeid='folder::recent', case_id='FOLDER-025', status='passed', duration_seconds=1, reason=''),
            dict(nodeid='folder::shared', case_id='FOLDER-025', status='blocked', duration_seconds=0, reason='[BLOCKED] Second member missing')]
        report = self.report()
        requirement = next(x for x in report['requirements'] if x['case_id']=='FOLDER-025')
        self.assertEqual(requirement['status'], 'blocked')
        self.assertEqual(report['release_gate'], 'blocked')
        self.assertEqual(report['counts']['passed'], 1)
        self.assertEqual(report['counts']['blocked'], 1)

    def test_missing_sibling_result_cannot_pass(self):
        self.state['results'] = [dict(nodeid='folder::recent', case_id='FOLDER-025', status='passed', duration_seconds=1, reason='')]
        report = self.report()
        self.assertEqual(report['release_gate'], 'blocked')
        self.assertEqual(next(x for x in report['requirements'] if x['case_id']=='FOLDER-025')['status'], 'not_executed')


if __name__ == '__main__':
    unittest.main(verbosity=2)
