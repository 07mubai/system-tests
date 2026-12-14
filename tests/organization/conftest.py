"""Isolated organization desktops per role, plus run-local evidence and fixtures."""
import json
from datetime import datetime
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from pages.organization_page import OrgSession
from support.execution import close_context
from support.organization import Fixtures
from support.organization_scope import organization_account

# Application shells (especially the feedback window) can take longer than the
# Playwright default of 5 s to mount on a cold desktop.
expect.set_options(timeout=30000)


@pytest.fixture(scope="session")
def org_live(browser, browser_context_args, runtime, settings):
    sessions, contexts, identities = {}, [], set()

    def session(role):
        if role not in sessions:
            account = organization_account(settings, role)
            if account is None:
                pytest.skip(f"[BLOCKED] 请在当前环境配置企业管理角色 {role} 的专用账号")
            assert account.contact not in identities, "企业管理角色需要相互独立的账号"
            context = browser.new_context(**browser_context_args)
            contexts.append(context)
            sessions[role] = OrgSession(context.new_page(), runtime, role, account)
            identities.add(account.contact)
        return sessions[role]

    yield session
    for context in reversed(contexts):
        close_context(context, runtime)


class OrgEvidence:
    def __init__(self, directory, redactor):
        self.directory = directory
        self.redactor = redactor
        self.run_id = uuid4().hex[:10]
        self.cases = {}

    def write(self):
        payload = json.dumps(self.redactor.clean_data({"run_id": self.run_id, "cases": self.cases}),
                             ensure_ascii=False, indent=2)
        (self.directory / "organization-evidence.json").write_text(payload, encoding="utf-8")

    def note(self, node, key, value):
        self.cases.setdefault(node, {})[key] = value
        self.write()


@pytest.fixture(scope="session")
def org_evidence(pytestconfig, settings):
    return OrgEvidence(pytestconfig._system_run_dir, settings.redactor)


@pytest.fixture
def fixtures():
    return Fixtures()


@pytest.fixture
def record(request, org_evidence):
    node = request.node.nodeid

    class CaseEvidence:
        def shot(self, locator, label):
            name = request.node.name.replace("[", "-").replace("]", "")
            filename = f"{name}-{label}-{datetime.now():%H%M%S}.png"
            try:
                locator.screenshot(path=org_evidence.directory / filename, timeout=20000)
            except Exception:
                # Evidence capture must not turn a verified assertion into a failure.
                org_evidence.note(node, label + "-screenshot", "capture_unavailable")
                return None
            org_evidence.note(node, label + "-screenshot", filename)
            return filename

        def note(self, key, value):
            org_evidence.note(node, key, value)

        @property
        def run_id(self):
            return org_evidence.run_id

    return CaseEvidence()


def cleanup_step(runtime, resource, action, identifier):
    """Record the outcome of a best-effort cleanup so leftovers stay visible."""
    entry = {"case": runtime.case, "resource": resource, "target": str(identifier)}
    try:
        action()
    except Exception as error:  # cleanup must not mask the case result
        entry["status"] = "cleanup_failed"
        entry["reason"] = str(error)[:300]
    else:
        entry["status"] = "done"
    runtime.cleanup.append(entry)
    runtime.event("organization_cleanup", **entry)
    return entry["status"]
