"""Isolated live Feedback sessions and run-local evidence."""
import json
import struct
import zlib
from uuid import uuid4

import pytest

from pages.feedback_page import FeedbackSession
from support.execution import close_context
from support.feedback_scope import feedback_account


@pytest.fixture(scope="session")
def live(browser, browser_context_args, runtime, settings):
    sessions, contexts, identities = {}, [], set()

    def session(role):
        if role not in sessions:
            account = feedback_account(settings, role)
            if account is None:
                pytest.skip(f"[BLOCKED] 请在当前环境配置反馈角色 {role} 的专用账号")
            assert account.contact not in identities, "反馈角色需要相互独立的账号"
            context = browser.new_context(**browser_context_args)
            contexts.append(context)
            sessions[role] = FeedbackSession(context.new_page(), runtime, role, account)
            identities.add(account.contact)
        return sessions[role]

    yield session
    for context in reversed(contexts):
        close_context(context, runtime)


class FeedbackEvidence:
    def __init__(self, directory, redactor):
        self.directory = directory
        self.redactor = redactor
        self.run_id = uuid4().hex[:12]
        self.cases = {}

    def write(self):
        (self.directory / "feedback-evidence.json").write_text(
            json.dumps(self.redactor.clean_data(self.cases), ensure_ascii=False, indent=2), encoding="utf-8")

    def note(self, node, key, value):
        self.cases.setdefault(node, {})[key] = value
        self.write()

    def submit(self, actor, suffix, content, *, node="shared-fixture", image=None, double=False):
        title = f"QA-FBK-{self.run_id}-{suffix}"
        # The title also makes a write discoverable if the acknowledgement times out.
        self.note(node, suffix, {"owner": actor.role, "title": title, "retention": "feedback_deletion_unsupported"})
        feedback = actor.submit(title, content, image=image, double=double)
        self.cases[node][suffix].update(receipt=feedback.receipt)
        self.write()
        return feedback


@pytest.fixture(scope="session")
def feedback_evidence(pytestconfig, settings):
    return FeedbackEvidence(pytestconfig._system_run_dir, settings.redactor)


@pytest.fixture(scope="session")
def feedback_image(feedback_evidence):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    width, height = 320, 200
    pixels = b"".join(b"\0" + bytes((40 + row // 2, 90, 190)) * width for row in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    run_id = feedback_evidence.run_id
    path = feedback_evidence.directory / f"feedback-upload-{run_id}.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
                     chunk(b"tEXt", b"Run ID\0" + run_id.encode("ascii")) +
                     chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    return path


@pytest.fixture
def record(request, feedback_evidence, live):
    node = request.node.nodeid

    class CaseEvidence:
        def actor(self, role):
            return live(role)

        def title(self, suffix):
            return f"QA-FBK-{feedback_evidence.run_id}-{suffix}"

        def feedback(self, suffix, role="member", image=None, double=False):
            return feedback_evidence.submit(
                self.actor(role), suffix, "用户反馈自动化测试 " + self.title(suffix),
                node=node, image=image, double=double)

        def note(self, key, value):
            feedback_evidence.note(node, key, value)

        def shot(self, locator, label):
            test_id = request.node.name.replace("[", "-").replace("]", "")
            filename = f"{test_id}-{label}.png"
            locator.screenshot(path=feedback_evidence.directory / filename, timeout=5000)
            self.note(label + "-screenshot", filename)

    return CaseEvidence()
