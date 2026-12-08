"""Offline checks for the release report; no login or business writes.
Run: .venv/Scripts/python.exe scripts/check_message_reporting.py
"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from support.message_known_bugs import bugs_for
from support.message_report import write_plan, write_progress, write_report
from support.settings import Redactor

EDIT = 'tests/message/test_conversations.py::test_edit_cancel_save_and_persist[chromium]'
ROLE = 'tests/message/test_extended.py::test_role_event[chromium]'


class ReportChecks(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = {'run_dir': Path(self.temp.name), 'runtime': SimpleNamespace(events=[], cleanup=[]),
                      'settings': SimpleNamespace(base_url='https://example.test', stage='pre_release',
                                                  enterprise_scope='multi', ordinary_accounts=[object(), object()],
                                                  redactor=Redactor()),
                      'collected': [{'case_id': 'MESSAGE-017', 'nodeid': EDIT}], 'results': []}
        self.config = SimpleNamespace(getoption=lambda name, **kw: {'case_id': ['MESSAGE-017'], 'collectonly': False}.get(name, kw.get('default')))
        self.session = SimpleNamespace(config=self.config)

    def phase(self, status, phase='call', nodeid=EDIT, case='MESSAGE-017', reason=''):
        self.state['results'].append(dict(nodeid=nodeid, case_id=case, phase=phase, status=status,
                                          reason=reason, duration_seconds=1, failure_category=None))

    def report(self, code=0):
        write_plan(self.state)
        write_report(self.session, code, self.state)
        return json.loads((self.state['run_dir'] / 'results.json').read_text(encoding='utf-8'))

    def test_exact_bug_match_and_pass_can_recover(self):
        self.assertEqual(bugs_for(EDIT)[0]['task_id'], '51')
        self.assertEqual(bugs_for(ROLE), [])
        self.phase('passed')
        report = self.report()
        self.assertEqual(report['results'][0]['status'], 'passed')
        self.assertEqual(report['results'][0]['regression_result'], 'passed_pending_bug_review')
        self.assertEqual(report['release_gate'], 'passed')

    def test_parameter_bug_does_not_label_other_agent_routes(self):
        route = 'tests/message/test_agent_strategy.py::test_agent_strategy_matrix'
        self.assertEqual([b['task_id'] for b in bugs_for(route+'[chromium-specific-all-two-agents]')], ['54'])
        self.assertEqual(bugs_for(route+'[chromium-all-all-two-agents]'), [])
        self.assertEqual(bugs_for(route+'[chromium-specific-all-one-agent]'), [])
        self.assertEqual(bugs_for(route.replace('/', '\\')+'[chromium-specific-all-two-agents]')[0]['task_id'], '54')

    def test_html_can_link_two_distinct_defects_without_forced_failure(self):
        node = 'tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report[chromium]'
        self.assertEqual({b['task_id'] for b in bugs_for(node)}, {'53', '55'})

    def test_failed_is_not_xfail_and_both_phase_errors_survive(self):
        self.phase('failed', reason='receiver body stale')
        self.phase('failed', 'teardown', reason='cleanup failed')
        report = self.report(1)
        self.assertEqual(report['counts']['failed'], 1)
        self.assertEqual(report['release_gate'], 'failed')
        issues = json.loads((self.state['run_dir'] / 'issues.json').read_text(encoding='utf-8'))
        self.assertEqual(len(issues['entries'][0]['phase_results']), 2)
        self.assertEqual(issues['entries'][0]['known_bugs'][0]['task_id'], '51')
        text = (self.state['run_dir'] / 'issues.md').read_text(encoding='utf-8')
        self.assertIn('receiver body stale', text)
        self.assertIn('cleanup failed', text)

    def test_setup_block_is_unverified_bug_and_partial_is_redacted(self):
        self.state['settings'].redactor.add('private-example-secret')
        self.phase('blocked', 'setup', reason='[BLOCKED] private-example-secret missing prerequisite')
        write_progress(self.state)
        text = (self.state['run_dir'] / 'issues.partial.json').read_text(encoding='utf-8')
        self.assertNotIn('private-example-secret', text)
        report = self.report()
        self.assertEqual(report['release_gate'], 'blocked')
        self.assertEqual(report['results'][0]['regression_result'], 'unverified')

    def test_interruption_keeps_unexecuted_sibling(self):
        self.state['collected'].append({'case_id': 'MESSAGE-017', 'nodeid': EDIT.replace('[chromium]', '[other]')})
        self.phase('passed')
        report = self.report(2)
        self.assertEqual(report['counts']['not_executed'], 1)
        self.assertFalse(report['run_complete'])
        self.assertEqual(next(x for x in report['requirements'] if x['case_id'] == 'MESSAGE-017')['status'], 'not_executed')

    def test_collect_only_never_claims_execution_or_release_pass(self):
        self.config.getoption = lambda name, **kw: {'case_id': [], 'collectonly': True}.get(name, kw.get('default'))
        report = self.report()
        self.assertEqual(report['release_gate'], 'not_evaluated')
        self.assertEqual(report['execution_status'], 'collected_only')
        self.assertEqual(report['reported_executions'], 0)
        issues = json.loads((self.state['run_dir'] / 'issues.json').read_text(encoding='utf-8'))
        self.assertFalse(issues['entries'])

    def test_redaction_keeps_evidence_links_resolvable(self):
        node = "tests/message/test_roles.py::test_owner_admin[chromium]"
        self.state["collected"] = [{"case_id": "MESSAGE-029", "nodeid": node}]
        self.state["settings"].redactor.add("admin")
        from support.message_report import evidence_directory
        original = self.state["run_dir"] / evidence_directory(node)
        original.mkdir()
        (original / "data.json").write_text('{"status":"passed"}', encoding="utf-8")
        self.phase("passed", nodeid=node, case="MESSAGE-029")
        report = self.report()
        row = report["results"][0]
        self.assertNotIn("[REDACTED]", row["evidence_directory"])
        self.assertTrue(row["evidence_directory"].startswith("artifact-"))
        self.assertTrue(original.is_dir())
        self.assertTrue(row["evidence_files"])
        for file in row["evidence_files"]:
            self.assertTrue((self.state["run_dir"] / file).is_file())
        self.assertNotIn("admin", (self.state["run_dir"] / "results.json").read_text(encoding="utf-8"))

    def test_cleanup_error_is_release_failure(self):
        self.phase('passed')
        self.state['runtime'].cleanup.append({'case': 'MESSAGE-017', 'status': 'cleanup_error', 'issues': ['resource remains']})
        report = self.report()
        self.assertEqual(report['release_gate'], 'failed')
        self.assertEqual(len(report['cleanup_issues']), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
