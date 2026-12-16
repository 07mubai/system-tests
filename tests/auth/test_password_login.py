import json
import uuid
import pytest
from playwright.sync_api import expect
from pages.login_page import PASSWORD_PATH
from support.checks import rejected_login

pytestmark = [pytest.mark.auth, pytest.mark.pre_release, pytest.mark.post_release, pytest.mark.serial]

@pytest.mark.case("AUTH-001")
def test_account_password_success(login, password_account):
    """One configured account per identifier type logs in and opens Files."""
    login.assert_login(login.password_login(password_account), password_account)

@pytest.mark.case("AUTH-002")
def test_bound_phone_password_success(login, account):
    if not account.phone:pytest.skip("[BLOCKED] Bound phone is required")
    login.assert_login(login.password_login(account, contact=account.phone), account)

@pytest.mark.case("AUTH-003")
@pytest.mark.parametrize("contact,password", [("", ""), ("qa-empty-field", ""), ("", "synthetic-password")],
                         ids=["both_empty", "password_empty", "contact_empty"])
def test_empty_fields_prevent_requests(login, contact, password):
    requests = []
    login.page.on("request", lambda r: requests.append(r) if r.url.endswith(PASSWORD_PATH) else None)
    login.contact.fill(contact)
    login.password.fill(password)
    expect(login.submit).to_be_disabled()
    login.password.press("Enter")
    login.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert not requests, "Empty fields submitted a login request"
    login.assert_unauthenticated()

@pytest.mark.case("AUTH-004")
def test_wrong_password(login, account):
    rejected_login(login, login.password_login(account, password="QA-invalid-" + uuid.uuid4().hex))

@pytest.mark.case("AUTH-005")
def test_nonexistent_account_does_not_login(login, account):
    registration_requests = []
    login.page.on("request", lambda r: registration_requests.append(1) if "/auth/login-or-register" in r.url or "/auth/register" in r.url else None)
    rejected_login(login, login.password_login(account, contact="qa-nonexistent-" + uuid.uuid4().hex,
                                               password="QA-invalid-" + uuid.uuid4().hex))
    assert not registration_requests, "Password rejection triggered account registration"
    # Server database noncreation is not inspectable with this user account.
    login.runtime.event("nonexistent_password_account_rejected", registration_endpoint_used=False)

@pytest.mark.case("AUTH-006")
def test_contact_trim(login, account):
    login.assert_login(login.password_login(account, contact="  " + account.contact + "  "), account)

@pytest.mark.case("AUTH-006")
def test_password_is_not_trimmed(login, account):
    rejected_login(login, login.password_login(account, password=" " + account.password + " "))

@pytest.mark.case("AUTH-007")
def test_password_mask_and_toggle(login):
    login.password.fill("synthetic-only")
    expect(login.password).to_have_attribute("type", "password")
    login.password_panel.get_by_role("button", name="显示密码", exact=True).click()
    expect(login.password).to_have_attribute("type", "text")
    expect(login.password).to_have_value("synthetic-only")
    login.password_panel.get_by_role("button", name="隐藏密码", exact=True).click()
    expect(login.password).to_have_attribute("type", "password")

@pytest.mark.case("AUTH-007")
def test_enter_submits_login(login, account):
    login.assert_login(login.password_login(account, enter=True), account)

@pytest.mark.case("AUTH-008")
@pytest.mark.fault_injection
def test_pending_request_prevents_duplicate_submission(login):
    """Park the request in the browser, verify the pending UI blocks resubmission, then release a simulated error."""
    held = []
    # The handler only parks the request. Playwright's sync API must not be called
    # from inside a route callback: doing so leaves the request unresolved and the
    # simulated failure never reaches the page.
    def park(route):
        held.append(route)
    login.page.route("**" + PASSWORD_PATH, park)
    login.contact.fill("qa-pending-only")
    login.password.fill("synthetic-only")
    login.submit.click()
    expect(login.submit).to_be_disabled()
    expect(login.submit).to_have_text("正在登录…")
    assert held, "Pending form did not issue the login request"
    login.form.evaluate("form => {form.requestSubmit(); form.requestSubmit();}")
    login.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert len(held) == 1, "Pending form generated duplicate requests"
    held[0].fulfill(status=200, content_type="application/json",
                    body=json.dumps({"code": 40000, "message": "QA simulated login failure", "data": None}))
    expect(login.alert.last).to_have_text("QA simulated login failure")
    expect(login.submit).to_be_enabled()
    login.assert_unauthenticated()
