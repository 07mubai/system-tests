"""Offline regression checks for interruption and closed-driver handling.
Run with: .venv/Scripts/python.exe scripts/check_execution_lifecycle.py
No platform accounts, network requests or business resources are used.
"""
import json
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import Error, TimeoutError
from support.auth_api import AuthAPI
from support.execution import close_context, execution_fields, stop_reason
from support.folder import CaseData
from support.settings import Redactor
from run_tests import run_pytest
import conftest as system_hooks


class LifecycleChecks(unittest.TestCase):
    def test_single_closed_page_does_not_abort_healthy_browser(self):
        browser = Mock()
        browser.is_connected.return_value = True
        self.assertIsNone(stop_reason(Error("Page.click: Target page, context or browser has been closed"), browser))

    def test_shared_disconnect_stops_run(self):
        browser = Mock()
        browser.is_connected.return_value = False
        self.assertIn("disconnected", stop_reason(Error("Page.click: Target page, context or browser has been closed"), browser))

    def test_timeout_and_product_assertion_keep_original_failure(self):
        self.assertIsNone(stop_reason(TimeoutError("Page.click: Timeout 30000ms exceeded")))
        self.assertIsNone(stop_reason(AssertionError("[PRODUCT] missing knowledge")))

    def test_closed_api_does_not_create_more_coroutines(self):
        request = Mock()
        request.fetch.side_effect = Error("APIRequestContext.fetch: Playwright connection closed")
        api = AuthAPI(request, "https://unused.invalid", Redactor())
        for _ in range(3):
            with self.assertRaises(Error):
                api.call("GET", "/spaces")
        self.assertEqual(request.fetch.call_count, 1)

    def test_context_close_only_ignores_known_closed_error(self):
        context, runtime = Mock(), Mock()
        context.close.side_effect = Error("BrowserContext.close: Target page, context or browser has been closed")
        close_context(context, runtime)
        runtime.event.assert_called_once()
        context.close.side_effect = Error("Unexpected protocol error")
        with self.assertRaisesRegex(Error, "Unexpected protocol"):
            close_context(context, runtime)

    def test_folder_setup_keeps_primary_error_when_evidence_browser_is_closed(self):
        spec = importlib.util.spec_from_file_location("folder_fixtures", Path(__file__).resolve().parents[1]/"tests/folder/conftest.py")
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        with TemporaryDirectory() as directory:
            browser, context, page, ui = Mock(), Mock(), Mock(), Mock()
            browser.new_context.return_value = context
            browser.is_connected.return_value = False
            context.new_page.return_value = page
            page.is_closed.return_value = True
            primary = TimeoutError("Original folder setup timeout")
            page.goto.side_effect = primary
            closed = Error("Target page, context or browser has been closed")
            page.locator.return_value.aria_snapshot.side_effect = closed
            page.locator.return_value.all.side_effect = closed
            ui.screenshot.side_effect = closed
            context.close.side_effect = closed
            runtime = SimpleNamespace(settings=SimpleNamespace(base_url="https://unused.invalid", redactor=Redactor()), event=Mock())
            data = SimpleNamespace(api=SimpleNamespace(rt=runtime), artifact_dir=Path(directory), note=Mock())
            request = SimpleNamespace(node=SimpleNamespace())
            with patch.object(fixtures, "FolderPage", return_value=ui):
                fixture = fixtures.folder_ui.__wrapped__(browser, {"state":{}, "api":data.api}, data, request)
                with self.assertRaises(TimeoutError) as caught:
                    next(fixture)
            self.assertIs(caught.exception, primary)
            context.close.assert_called_once()
            browser.remove_listener.assert_called_once()
            captures = {call.kwargs.get("artifact") for call in data.note.call_args_list}
            self.assertTrue({"startup-desktop.txt", "failure.png", "ui.txt", "app-windows"}.issubset(captures))
            diagnostics = json.loads((Path(directory)/"browser-diagnostics.json").read_text())
            self.assertFalse(diagnostics["browser_connected"])
            self.assertTrue(diagnostics["page_closed"])

    def test_message_setup_captures_failure_before_setup_report_exists(self):
        spec = importlib.util.spec_from_file_location("message_fixtures", Path(__file__).resolve().parents[1]/"tests/message/conftest.py")
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        with TemporaryDirectory() as directory:
            browser, context, page, ui = Mock(), Mock(), Mock(), Mock()
            browser.new_context.return_value = context
            context.new_page.return_value = page
            page.locator.return_value.all.return_value = []
            page.get_by_role.return_value.all.return_value = []
            primary = TimeoutError("Original message desktop navigation timeout")
            ui.open_desktop.side_effect = primary
            ui.page = page
            runtime = SimpleNamespace(settings=SimpleNamespace(redactor=Redactor()), event=Mock(), capture_response=Mock())
            api = SimpleNamespace(rt=runtime)
            ui.api = api
            data = SimpleNamespace(api=api, artifact_dir=Path(directory), note=Mock())
            # During fixture setup pytest has not created rep_setup yet.
            request = SimpleNamespace(node=SimpleNamespace(nodeid="offline-message"))
            account = {"state": {}, "api": api, "account": SimpleNamespace(username="offline")}
            with patch.object(fixtures, "MessagePage", return_value=ui):
                fixture = fixtures.message_clients.__wrapped__(browser, [account], data, request)
                with self.assertRaises(TimeoutError) as caught:
                    next(fixture)
            self.assertIs(caught.exception, primary)
            ui.capture_startup.assert_called_once_with("ui-0")
            self.assertTrue((Path(directory)/"ui-0.txt").exists())
            context.close.assert_called_once()
            browser.remove_listener.assert_called_once()

    def test_message_send_ignores_previous_submission_response(self):
        from support.message import MessagePage
        ui = object.__new__(MessagePage)
        ui.page, ui.data = Mock(), Mock()
        expected = {"message_id": "new-id", "content": "Current submission"}
        ui.api = SimpleNamespace(one=Mock(return_value=expected))
        listeners = []
        ui.page.on.side_effect = lambda event, callback: listeners.append(callback)
        def response(message):
            item = Mock(url="https://offline.invalid/api/v1/conversations/123/messages", status=200)
            item.request.method = "POST"
            item.json.return_value = {"code": 0, "data": message}
            return item
        current = response(expected)
        stale = response({"message_id": "old-id", "content": "Previous submission"})
        def submit(key):
            # The earlier request finishes last; arrival order cannot identify this send.
            for item in (current, stale):
                for callback in listeners:
                    callback(item)
        ui.editor.press.side_effect = submit
        with patch("support.message.expect"):
            actual = ui.send({"id": "123"}, expected["content"])
        self.assertEqual(actual, expected)
        ui.api.one.assert_called_once_with("123", expected["content"], message_id="new-id")
        ui.page.remove_listener.assert_called_once_with("response", listeners[0])
        # A matching message body must still have a successful business envelope.
        listeners.clear()
        ui.api.one.reset_mock()
        current.json.return_value = {"code": 50319, "data": expected}
        with patch("support.message.expect"), self.assertRaisesRegex(AssertionError, "business_code=50319"):
            ui.send({"id": "123"}, expected["content"])
        ui.api.one.assert_not_called()

    def test_disconnect_hook_blocks_case_and_stops_following_cases(self):
        with TemporaryDirectory() as directory:
            old_state = system_hooks.STATE.copy()
            try:
                system_hooks.STATE.update(settings=SimpleNamespace(redactor=Redactor()), run_dir=Path(directory), results=[], runtime=Mock())
                item = SimpleNamespace(nodeid="synthetic_closed_driver", funcargs={}, config=SimpleNamespace(getoption=lambda name: "folder"), session=SimpleNamespace(shouldstop=False),
                    get_closest_marker=lambda name: SimpleNamespace(args=["FOLDER-027"]) if name == "case" else None)
                report = SimpleNamespace(when="setup", longrepr="APIRequestContext.fetch: Playwright connection closed", sections=[], failed=True, skipped=False, outcome="failed", duration=0.01)
                call = SimpleNamespace(excinfo=SimpleNamespace(value=Error(report.longrepr)))
                hook = system_hooks.pytest_runtest_makereport(item, call)
                next(hook)
                with self.assertRaises(StopIteration):
                    hook.send(SimpleNamespace(get_result=lambda: report))
                self.assertIn("[INFRA]", item.session.shouldstop)
                row = json.loads((Path(directory)/"results.partial.json").read_text())[0]
                self.assertEqual(row["status"], "blocked")
                self.assertEqual(row["failure_category"], "infrastructure")
            finally:
                system_hooks.STATE.clear()
                system_hooks.STATE.update(old_state)

    def test_unavailable_cleanup_retains_ledger(self):
        with TemporaryDirectory() as directory:
            runtime = SimpleNamespace(api=SimpleNamespace(unavailable_reason="closed"), settings=SimpleNamespace(redactor=Redactor()), cleanup=[], case="offline", event=Mock())
            api = SimpleNamespace(rt=runtime)
            case = CaseData(api, "123", "QA-offline", Path(directory))
            case.cleanup()
            ledger = json.loads((Path(directory)/"data.json").read_text())
            self.assertTrue(ledger["retained"])
            self.assertEqual(runtime.cleanup[0]["status"], "cleanup_pending")

    def test_interrupt_waits_for_report_and_returns_two(self):
        with TemporaryDirectory() as directory:
            process = Mock(returncode=2)
            process.wait.side_effect = [KeyboardInterrupt(), 2]
            with patch("run_tests.subprocess.Popen", return_value=process):
                self.assertEqual(run_pytest(["unused"], {}, Path(directory)), 2)
            process.terminate.assert_not_called()
            receipt = json.loads((Path(directory)/"interruption.json").read_text())
            self.assertEqual(receipt["release_gate"], "failed")

    def test_unresponsive_child_is_stopped_after_bounded_wait(self):
        with TemporaryDirectory() as directory:
            process = Mock(returncode=1)
            process.wait.side_effect = [KeyboardInterrupt(), subprocess.TimeoutExpired("unused",20), 1]
            with patch("run_tests.subprocess.Popen", return_value=process):
                self.assertEqual(run_pytest(["unused"], {}, Path(directory)), 2)
            process.terminate.assert_called_once()

    def test_interrupted_or_infrastructure_run_never_complete(self):
        self.assertFalse(execution_fields(2)["run_complete"])
        self.assertEqual(execution_fields(2, "lost browser")["execution_status"], "infrastructure_stopped")
        self.assertTrue(execution_fields(0)["run_complete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
