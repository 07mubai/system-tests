import re
from playwright.sync_api import expect
from support.auth_api import result, require_success, require_denied
from support.onboarding import install_tour_skipper

PASSWORD_PATH = "/api/v1/auth/login/contact"
SEND_CODE_PATH = "/api/v1/auth/send-code"
CODE_LOGIN_PATH = "/api/v1/auth/login-or-register"
# The Files app search box was renamed from 搜索空间内容 to 搜索文件内容; accept both labels.
FILES_SEARCH_BOX = re.compile(r"^搜索(?:文件|空间)内容$")


class LoginPage:
    """Password and verification-code login on the two-tab login screen.

    Both forms stay mounted and only the hidden attribute switches panels, so
    every locator is scoped to its panel; a page-level locator such as the
    "登录" button would match both submit buttons.
    """
    def __init__(self, page, runtime):
        self.page, self.runtime = page, runtime
        install_tour_skipper(page, lambda control: runtime.event("onboarding_dismissed", control=control))

    @property
    def password_panel(self):
        return self.page.locator("#auth-panel-password")

    @property
    def code_panel(self):
        return self.page.locator("#auth-panel-code")

    @property
    def password_tab(self):
        return self.page.locator("#auth-tab-password")

    @property
    def code_tab(self):
        return self.page.locator("#auth-tab-code")

    @property
    def contact(self):
        return self.password_panel.get_by_placeholder("手机号 / 邮箱 / 管理员账号", exact=True)

    @property
    def password(self):
        return self.password_panel.get_by_placeholder("请输入密码", exact=True)

    @property
    def submit(self):
        # While a submission is pending the button is relabelled "正在登录…", so it
        # is located by class rather than by its changing accessible name.
        return self.password_panel.locator("button.auth-form__submit")

    @property
    def form(self):
        return self.password_panel.locator("form")

    @property
    def alert(self):
        """Inline failure text of the password form (replaces the old global toast)."""
        return self.password_panel.locator("[role=alert]")

    @property
    def code_contact(self):
        return self.code_panel.get_by_placeholder("请输入手机号或邮箱", exact=True)

    @property
    def code_input(self):
        return self.code_panel.get_by_placeholder("请输入验证码", exact=True)

    @property
    def send_code_button(self):
        return self.code_panel.locator("button.auth-form__inline")

    @property
    def code_submit(self):
        return self.code_panel.locator("button.auth-form__submit")

    @property
    def code_alert(self):
        """Inline failure text of the code form (send or login failure)."""
        return self.code_panel.locator("[role=alert]")

    def open(self):
        self.page.goto(self.runtime.settings.base_url, wait_until="domcontentloaded")
        expect(self.contact).to_be_visible(timeout=30000)
        return self

    def switch_to_code(self):
        self.code_tab.click()
        expect(self.code_tab).to_have_attribute("aria-selected", "true")
        expect(self.code_panel).to_be_visible()
        return self

    def switch_to_password(self):
        self.password_tab.click()
        expect(self.password_tab).to_have_attribute("aria-selected", "true")
        expect(self.password_panel).to_be_visible()
        return self

    def password_login(self, account, contact=None, password=None, enter=False):
        self.contact.fill(account.contact if contact is None else contact)
        self.password.fill(account.password if password is None else password)
        return self.submit_password(enter)

    def submit_password(self, enter=False):
        agreement = self.page.get_by_role("checkbox")
        if agreement.count() == 1 and agreement.is_visible() and not agreement.is_checked():
            agreement.check()
        self.runtime.throttle.reserve()
        with self.page.expect_response(lambda r: r.url.endswith(PASSWORD_PATH) and r.request.method == "POST") as pending:
            if enter:
                self.password.press("Enter")
            else:
                self.submit.click()
        return result(pending.value)

    def send_code(self, contact):
        """Send a verification code from the code tab; the send also consumes the per-IP login budget."""
        self.switch_to_code()
        self.runtime.wait_send_slot(contact)
        self.code_contact.fill(contact)
        expect(self.send_code_button).to_be_enabled()
        self.runtime.throttle.reserve()
        with self.page.expect_response(lambda r: r.url.endswith(SEND_CODE_PATH) and r.request.method == "POST") as pending:
            self.send_code_button.click()
        self.last_send_request = pending.value.request.post_data_json
        self.runtime.mark_code_sent(contact)
        return result(pending.value)

    def submit_code_login(self, contact, code, enter=False):
        """Fill the code tab and submit it; returns the login-or-register response."""
        self.switch_to_code()
        self.code_contact.fill(contact)
        self.code_input.fill(code)
        expect(self.code_submit).to_be_enabled()
        self.runtime.throttle.reserve()
        with self.page.expect_response(lambda r: r.url.endswith(CODE_LOGIN_PATH) and r.request.method == "POST") as pending:
            if enter:
                self.code_input.press("Enter")
            else:
                self.code_submit.click()
        self.last_code_login_request = pending.value.request.post_data_json
        return result(pending.value)

    def assert_code_login(self, res, contact, expected=None, open_app=True):
        """Verify a verification-code (or login-or-register) session and its identity."""
        data = require_success(res, "UI verification-code login")
        self.last_login = data
        assert isinstance(data, dict) and data.get("access_token") and data.get("refresh_token"), "Missing token pair"
        is_new = data.get("is_new_user") is True
        if expected is not None:
            assert is_new == expected, f"is_new_user was {data.get('is_new_user')}, expected {expected}"
        user = data.get("user") or {}
        self.runtime.remember(data)
        self.runtime.settings.redactor.add(user.get("username"), user.get("nickname"), user.get("user_id"), user.get("home_space_id"))
        assert user.get("user_id") and user.get("username"), "Code login returned an incomplete user"
        assert user.get("must_change_password") is not True, "[PRECONDITION] code-login account requires password change"
        me = require_success(self.runtime.api.me(data["access_token"]), "current identity")
        assert str(me.get("user_id")) == str(user.get("user_id")), "Login user and /auth/me disagree"
        assert me.get("username") == user.get("username"), "Identity changed after login"
        expect(self.code_contact).to_have_count(0, timeout=30000)
        self.runtime.event("identity_verified", kind="code_login", new_user=is_new, contact_masked=True)
        if open_app:
            self.open_builtin_app()
        return data

    def assert_code_login_rejected(self, res, message):
        """The code-login request failed with a verification error and left no session."""
        assert not res.ok, "Invalid verification code unexpectedly established a session"
        assert res.code == 40003, f"Unexpected code-login rejection contract: {res}"
        assert not isinstance(res.data, dict) or not res.data.get("access_token"), "Rejection returned credentials"
        expect(self.code_alert.last).to_contain_text(message)
        expect(self.code_submit).to_be_enabled()
        cookies = self.page.context.cookies()
        assert not any(c["name"] in ("zleap_access", "zleap_refresh") and c["value"] for c in cookies), "Rejected code login stored credentials"
        require_denied(self.runtime.api.me())

    def assert_login(self, res, account, open_app=True):
        data = require_success(res, "UI login")
        self.last_login = data
        assert isinstance(data, dict) and data.get("access_token") and data.get("refresh_token"), "Missing token pair"
        assert data.get("is_new_user") is not True, "An existing test account was unexpectedly registered"
        self.runtime.remember(data)
        user = data.get("user") or {}
        assert str(user.get("user_id")) == account.user_id and user.get("username") == account.username, "Login returned a different account"
        assert user.get("must_change_password") is not True, "[PRECONDITION] test account requires password change"
        me = require_success(self.runtime.api.me(data["access_token"]), "current identity")
        assert me.get("user_id") and str(me["user_id"]) == str(user.get("user_id")), "Login user and /auth/me disagree"
        assert me.get("username") == user.get("username"), "Identity changed after login"
        expect(self.contact).to_have_count(0, timeout=30000)
        self.runtime.event("identity_verified", account=account.alias)
        if open_app:
            self.open_builtin_app()
        return data

    def assert_unauthenticated(self):
        # Either tab can be in front after a failed/ended session; the visible panel is what matters.
        expect(self.page.locator("#auth-panel-password:not([hidden]) input, #auth-panel-code:not([hidden]) input").first).to_be_visible()
        cookies = self.page.context.cookies()
        assert not any(c["name"] in ("zleap_access", "zleap_refresh") and c["value"] for c in cookies), "Failed login stored a credential"
        require_denied(self.runtime.api.me())

    def open_builtin_app(self):
        app = self.page.get_by_role("button", name="文件夹", exact=True)
        expect(app).to_be_visible(timeout=30000)
        win = self.page.locator('.ds-window[data-app-id="space"]')
        if win.count() and win.last.is_visible():
            # Restored after a reload or a second tab: the dock button toggles the
            # window instead of reopening it, so verify the same protected Files
            # request against the current session rather than clicking.
            self.last_app_url = self.verify_files_api()
        else:
            with self.page.expect_response(lambda r: bool(re.search(r"/api/v1/spaces/[^/]+/refs(?:\?|$)", r.url))
                                           and r.request.method == "GET", timeout=30000) as pending:
                app.click()
            require_success(result(pending.value), "protected Files APP request")
            self.last_app_url = pending.value.url
        expect(self.page.get_by_role("navigation", name="我的文件", exact=True)).to_be_visible()
        expect(self.page.get_by_role("textbox", name=FILES_SEARCH_BOX)).to_be_visible()
        expect(self.page.get_by_test_id("app-load-failure")).to_have_count(0)
        expect(self.page.get_by_test_id("error-boundary-fallback")).to_have_count(0)
        self.runtime.event("builtin_app_verified", app="files")

    def verify_files_api(self):
        """Call the Files listing endpoint with this page's persisted session token.

        Uses the cookie rather than the object that performed the login so the
        second tab (created by new_login) verifies its own session.
        """
        cookies = {c["name"]: c["value"] for c in self.page.context.cookies()}
        token = cookies.get("zleap_access")
        assert token, "Session cookie is missing before the Files check"
        me = require_success(self.runtime.api.me(token), "persisted session identity")
        space = str(me.get("home_space_id") or "")
        assert space, "Current identity has no personal space id"
        path = f"/spaces/{space}/refs"
        require_success(self.runtime.api.call("GET", path, token), "protected Files APP request")
        return self.runtime.settings.base_url + "/api/v1" + path

    def logout(self, account):
        bar = self.page.get_by_role("banner", name="系统状态栏", exact=True)
        # Logout moved from the avatar popover (now a read-only user details dialog) to the
        # top-left Zleap logo menu. The menu opens on right-click in the redesigned bar and on
        # left-click in the build currently deployed on os-dev, so try right-click first.
        logo = bar.get_by_role("button", name="Zleap", exact=True)
        logout_item = self.page.get_by_role("menuitem", name="退出登录", exact=True)
        logo.click(button="right")
        gesture = "right_click"
        try:
            expect(logout_item).to_be_visible(timeout=3000)
        except AssertionError:
            logo.click()
            gesture = "left_click"
            expect(logout_item).to_be_visible()
        self.runtime.event("logout_menu_opened", gesture=gesture)
        observed = []
        def forward_logout(route):
            # Read the real upstream body before the UI immediately reloads.
            response = route.fetch(timeout=15000)
            observed.append(result(response))
            route.fulfill(response=response)
        self.page.route("**/api/v1/auth/logout", forward_logout, times=1)
        with self.page.expect_response(lambda r: r.url.endswith("/api/v1/auth/logout") and r.request.method == "POST", timeout=30000):
            logout_item.click()
        expect(self.contact).to_be_visible(timeout=30000)
        assert len(observed) == 1, "UI did not issue current-session logout"
        require_success(observed[0], "current-session UI logout")
        expect(self.contact).to_be_visible(timeout=30000)
        self.assert_unauthenticated()
