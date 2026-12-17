"""Verification-code login (phone and email) on the redesigned two-tab login screen.

The code is sent through the UI and resolved from the delivered message: the
send-code response's dev_code on a mock channel, or an IMAP mailbox configured
in local settings for the email contact. Real SMS has no readable source, so
phone cases report blocked when the environment returns no dev_code.
"""
import re
import time
import uuid
import pytest
from playwright.sync_api import expect
from support.runtime import wait_until_time
from support.verification import CodeUnavailable, acquire_code, assert_code_login_request

COUNTDOWN = re.compile(r"^\d+s 后重发$")

pytestmark = [pytest.mark.auth, pytest.mark.pre_release, pytest.mark.serial]


def _contact(contacts, kind):
    value = (contacts or {}).get(kind, "")
    if not value:
        pytest.skip(f"[BLOCKED] 未配置 {kind} 测试联系方式；请在本地 verification_contacts 中填写")
    return value


def _sent_code(login, runtime, kind, contact):
    try:
        return acquire_code(login, runtime, kind, contact)
    except CodeUnavailable as error:
        pytest.skip(f"[BLOCKED] {error}")


def _verify_code_login_flow(login, runtime, kind, contact):
    """Positive journey: send, submit the delivered code, verify the session, open Files."""
    code = _sent_code(login, runtime, kind, contact)
    res = login.submit_code_login(contact, code)
    assert_code_login_request(login, contact, code)
    data = login.assert_code_login(res, contact, expected=None)
    runtime.event("code_login_verified", channel=kind, new_user=data.get("is_new_user") is True,
                  code_source=login.last_acquired_code_source)
    return data


@pytest.mark.case("AUTH-013")
def test_phone_code_login(login, runtime, verification_contacts):
    """A code sent to the configured phone logs the contact in through the code tab."""
    phone = _contact(verification_contacts, "phone")
    _verify_code_login_flow(login, runtime, "phone", phone)


@pytest.mark.case("AUTH-014")
def test_email_code_login(login, runtime, verification_contacts):
    """A code sent to the configured email logs the contact in through the code tab."""
    email = _contact(verification_contacts, "email")
    _verify_code_login_flow(login, runtime, "email", email)


@pytest.mark.case("AUTH-015")
def test_wrong_code_rejected_and_correct_code_still_works(login, runtime, verification_contacts):
    """A wrong code is rejected inline with 40003 and does not consume the valid code."""
    email = _contact(verification_contacts, "email")
    code = _sent_code(login, runtime, "email", email)
    wrong = "000000" if code != "000000" else "111111"
    res = login.submit_code_login(email, wrong)
    login.assert_code_login_rejected(res, "验证码错误")
    runtime.event("wrong_code_rejected", channel="email", business_code=res.code)
    good = login.submit_code_login(email, code)
    assert good.ok, f"The valid code no longer works after a single wrong attempt: {good}"
    login.assert_code_login(good, email, expected=None)


@pytest.mark.case("AUTH-016")
def test_empty_and_nonexistent_code(login, runtime):
    """An empty code cannot be submitted; a code that was never sent is reported as expired."""
    login.switch_to_code()
    contact = f"qa-no-code-{uuid.uuid4().hex[:8]}@example.com"
    login.code_contact.fill(contact)
    login.code_input.fill("")
    expect(login.code_submit).to_be_disabled()
    login.code_input.fill("123456")
    expect(login.code_submit).to_be_enabled()
    res = login.submit_code_login(contact, "123456")
    login.assert_code_login_rejected(res, "验证码已过期，请重新获取")
    runtime.event("nonexistent_code_rejected", business_code=res.code, synthetic_contact=True)


@pytest.mark.case("AUTH-017")
def test_five_wrong_codes_lock_the_code(login, runtime, verification_contacts):
    """Five wrong attempts invalidate the code; the correct code is rejected afterwards."""
    email = _contact(verification_contacts, "email")
    code = _sent_code(login, runtime, "email", email)
    wrong = "000000" if code != "000000" else "111111"
    # Sending also counts against the per-IP login window; start the deliberate five-failure burst
    # from a clean window so each attempt reaches code verification instead of the rate limiter.
    runtime.throttle.wait_window_clear()
    for attempt in range(1, 5):
        res = login.submit_code_login(email, wrong)
        assert res.code == 40003, f"Wrong attempt {attempt} returned an unexpected contract: {res}"
        expect(login.code_alert.last).to_contain_text("验证码错误")
    fifth = login.submit_code_login(email, wrong)
    assert fifth.code == 40003, f"Fifth wrong attempt returned an unexpected contract: {fifth}"
    expect(login.code_alert.last).to_contain_text("验证码错误次数过多，请重新获取")
    expect(login.code_submit).to_be_enabled()
    runtime.event("code_locked_after_failures", channel="email", attempts=5, business_code=fifth.code)
    # Both the IP (5/min) and contact (5/min) windows must roll over before the locked code can be retried.
    wait_until_time(time.monotonic() + 62)
    after = login.submit_code_login(email, code)
    login.assert_code_login_rejected(after, "验证码已过期，请重新获取")
    runtime.event("locked_code_discarded", correct_code_rejected=True, business_code=after.code)


@pytest.mark.case("AUTH-018")
def test_resend_covers_old_code_and_login_is_single_use(login, runtime, verification_contacts):
    """The send button enters the 60s countdown, resend is rate limited, a new send replaces the
    old code, and a consumed code cannot be replayed."""
    email = _contact(verification_contacts, "email")
    first = _sent_code(login, runtime, "email", email)
    expect(login.send_code_button).to_be_disabled()
    expect(login.send_code_button).to_have_text(COUNTDOWN)
    limited = runtime.api.call("POST", "/auth/send-code", body={"contact": email, "scene": "login"})
    assert limited.code == 42900, f"Resend within 60s was not rate limited: {limited}"
    second = _sent_code(login, runtime, "email", email)
    if second != first:
        stale = login.submit_code_login(email, first)
        login.assert_code_login_rejected(stale, "验证码错误")
        runtime.event("old_code_replaced_on_resend", channel="email")
    res = login.submit_code_login(email, second)
    login.assert_code_login(res, email, expected=None)
    login.logout(None)
    replay = login.submit_code_login(email, second)
    login.assert_code_login_rejected(replay, "验证码已过期，请重新获取")
    runtime.event("code_login_single_use", replay_rejected=True, business_code=replay.code)
