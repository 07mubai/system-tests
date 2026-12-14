"""ORG-006 用户反馈冒烟：成员提交、回执、超管反馈管理可见。"""
import pytest
from playwright.sync_api import expect

from pages.feedback_page import MANAGE, FeedbackSession
from support.execution import close_context
from support.organization_scope import organization_account

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]


@pytest.mark.case("ORG-006")
def test_member_submits_and_admin_reviews(browser, browser_context_args, runtime, settings,
                                          fixtures, record):
    contexts = []

    def session(role):
        account = organization_account(settings, role)
        if account is None:
            pytest.skip(f"[BLOCKED] 请在当前环境配置 {role} 账号")
        context = browser.new_context(**browser_context_args)
        contexts.append(context)
        return FeedbackSession(context.new_page(), runtime, role, account)

    try:
        member = session("member")
        title = fixtures.name("feedback")
        feedback = member.submit(title, "企业管理冒烟：成员提交，超管在反馈管理中查看。")
        assert feedback.receipt, "提交后未返回反馈编号"
        expect(member.page.get_by_text(feedback.receipt, exact=False).first).to_be_visible()

        admin = session("super")
        panel = admin.panel(MANAGE)
        row = admin.row(panel, feedback)
        expect(row).to_be_visible()
        expect(row.get_by_text(title, exact=True)).to_be_visible()
        item = admin.item(feedback)
        assert item["title"] == title, "超管读回的反馈标题与提交不一致"
        assert item["status"] == "pending", f"新反馈初始状态不是待处理：{item['status']}"
        record.shot(row, "feedback-row")
        record.note("feedback", {"title": title, "receipt": feedback.receipt})
    finally:
        for context in reversed(contexts):
            close_context(context, runtime)
