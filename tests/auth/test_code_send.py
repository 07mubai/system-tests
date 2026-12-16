"""Verification-code sending on the redesigned two-tab login screen.

Sending is real: the phone contact goes through the configured SMS channel and
the email contact through the configured SMTP channel. Each contact is sent at
most once per run because the server allows one send per contact per 60 seconds.
"""
import re
import pytest
from playwright.sync_api import expect
from support.auth_api import require_success

pytestmark = [pytest.mark.auth, pytest.mark.pre_release, pytest.mark.serial]

COUNTDOWN = re.compile(r"^\d+s 后重发$")


def _contact(contacts, kind):
    value = (contacts or {}).get(kind, "")
    if not value:
        pytest.skip(f"[BLOCKED] 未配置 {kind} 测试联系方式；请在本地 verification_contacts 中填写")
    return value


@pytest.mark.case("AUTH-009")
def test_login_mode_switch_syncs_contacts(login, verification_contacts):
    """Switching tabs shows the right panel and only carries a valid phone/email across."""
    phone = _contact(verification_contacts, "phone")
    login.contact.fill("qa-admin-account")
    login.password.fill("synthetic-only")
    login.switch_to_code()
    expect(login.code_contact).to_have_value("")
    expect(login.password_panel).to_be_hidden()
    login.code_contact.fill(phone)
    login.switch_to_password()
    expect(login.contact).to_have_value(phone)
    expect(login.password).to_have_value("synthetic-only")
    expect(login.code_panel).to_be_hidden()
    login.switch_to_code()
    expect(login.code_contact).to_have_value(phone)
    expect(login.code_input).to_have_value("")
    login.runtime.event("login_mode_switch_verified", synced="phone", admin_username_not_carried=True)


@pytest.mark.case("AUTH-010")
def test_phone_send_code(login, verification_contacts):
    """The configured phone receives a code from the code tab and the resend countdown starts."""
    phone = _contact(verification_contacts, "phone")
    res = login.send_code(phone)
    assert login.last_send_request == {"contact": phone, "scene": "login"}, "UI sent an unexpected send-code payload"
    data = require_success(res, "phone send-code")
    dev_code = str((data or {}).get("dev_code") or "")
    if dev_code:
        assert re.fullmatch(r"\d{6}", dev_code), "dev_code is not a six-digit code"
        expect(login.code_input).to_have_value(dev_code)
    else:
        # Real SMS channel: the code must not be readable by the automation.
        expect(login.code_input).to_have_value("")
    expect(login.page.get_by_text("验证码已发送")).to_be_visible()
    expect(login.send_code_button).to_be_disabled()
    expect(login.send_code_button).to_have_text(COUNTDOWN)
    login.runtime.event("code_sent", channel="sms", dev_code_returned=bool(dev_code))


@pytest.mark.case("AUTH-011")
def test_email_send_code_and_resend_rate_limit(login, runtime, verification_contacts):
    """The configured email goes through the SMTP channel; the same contact cannot resend within 60s."""
    email = _contact(verification_contacts, "email")
    res = login.send_code(email)
    assert login.last_send_request == {"contact": email, "scene": "login"}, "UI sent an unexpected send-code payload"
    delivered = res.ok
    if delivered:
        expect(login.page.get_by_text("验证码已发送")).to_be_visible()
        expect(login.send_code_button).to_have_text(COUNTDOWN)
    else:
        # A configured environment without SMTP answers with a business failure, not a timeout.
        assert res.code in (50000, 50002), f"Unexpected email channel rejection: {res}"
        expect(login.code_panel.locator("[role=alert]")).to_contain_text("验证码发送失败")
        expect(login.send_code_button).to_be_enabled()
    second = runtime.api.call("POST", "/auth/send-code", body={"contact": email, "scene": "login"})
    assert second.code == 42900, f"Same contact was not rate limited within 60s: {second}"
    login.runtime.event("code_sent", channel="email", dev_code_returned=False, rate_limited=True)
    if not delivered:
        pytest.skip("[BLOCKED] 当前环境邮箱通道未启用或未配置（" + str(res.payload.get("message")) + "）；"
                    "发送失败提示与 60 秒重发限流已验证，邮箱验证码投递未通过")


@pytest.mark.case("AUTH-012")
def test_invalid_or_empty_code_contact_blocks_send(login):
    """An invalid contact is rejected in place and an empty contact disables the send button."""
    login.switch_to_code()
    requests = []
    login.page.on("request", lambda r: requests.append(1) if r.url.endswith("/api/v1/auth/send-code") else None)
    login.code_contact.fill("abc")
    expect(login.send_code_button).to_be_enabled()
    login.send_code_button.click()
    expect(login.code_panel.locator("[role=alert]")).to_contain_text("请输入正确的手机号或邮箱")
    expect(login.code_contact).to_have_attribute("aria-invalid", "true")
    assert not requests, "An invalid contact still triggered a send-code request"
    login.code_contact.fill("13800000000")  # synthetic number, no request is issued on edit
    expect(login.code_panel.locator("[role=alert]")).to_have_count(0)
    login.code_contact.fill("")
    expect(login.send_code_button).to_be_disabled()
    login.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert not requests, "Editing the contact issued a send-code request"
    login.runtime.event("code_contact_validation_verified", invalid_blocked=True, empty_disabled=True)
