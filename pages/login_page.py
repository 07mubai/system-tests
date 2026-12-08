import re
from playwright.sync_api import expect
from support.auth_api import result, require_success, require_denied
from support.onboarding import install_tour_skipper

PASSWORD_PATH = "/api/v1/auth/login/contact"

class LoginPage:
    def __init__(self, page, runtime):
        self.page, self.runtime = page, runtime
        install_tour_skipper(page, lambda control: runtime.event("onboarding_dismissed", control=control))
    @property
    def contact(self):
        return self.page.get_by_placeholder("手机号 / 邮箱 / 管理员账号", exact=True)
    @property
    def password(self):
        return self.page.get_by_placeholder(re.compile(r"^(?:请输入)?密码$"))
    @property
    def submit(self):
        return self.page.get_by_role("button", name="登录", exact=True)
    def open(self):
        self.page.goto(self.runtime.settings.base_url, wait_until="domcontentloaded")
        expect(self.contact).to_be_visible(timeout=30000)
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
    def assert_login(self, res, account, open_app=True):
        data = require_success(res, "UI login")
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
        expect(self.contact).to_be_visible()
        cookies = self.page.context.cookies()
        assert not any(c["name"] in ("zleap_access", "zleap_refresh") and c["value"] for c in cookies), "Failed login stored a credential"
        require_denied(self.runtime.api.me())
    def open_builtin_app(self):
        app = self.page.get_by_role("button", name="文件夹", exact=True)
        expect(app).to_be_visible(timeout=30000)
        if self.page.get_by_role("textbox", name="搜索空间内容").is_visible():
            self.page.get_by_test_id("window-layer").get_by_role("button", name="关闭", exact=True).first.click()
        with self.page.expect_response(lambda r: bool(re.search(r"/api/v1/spaces/[^/]+/refs(?:\?|$)", r.url))
                                       and r.request.method == "GET", timeout=30000) as pending:
            app.click()
        require_success(result(pending.value), "protected Files APP request")
        self.last_app_url = pending.value.url
        expect(self.page.get_by_role("navigation", name="我的空间", exact=True)).to_be_visible()
        expect(self.page.get_by_role("textbox", name="搜索空间内容")).to_be_visible()
        expect(self.page.get_by_test_id("app-load-failure")).to_have_count(0)
        expect(self.page.get_by_test_id("error-boundary-fallback")).to_have_count(0)
        self.runtime.event("builtin_app_verified", app="files")

    def logout(self, account):
        bar = self.page.get_by_role("banner", name="系统状态栏", exact=True)
        # Last statusbar button is the account avatar in the observed deployment.
        bar.get_by_role("button").last.click()
        observed = []
        def forward_logout(route):
            # Read the real upstream body before the UI immediately reloads.
            response = route.fetch(timeout=15000)
            observed.append(result(response))
            route.fulfill(response=response)
        self.page.route("**/api/v1/auth/logout", forward_logout, times=1)
        with self.page.expect_response(lambda r: r.url.endswith("/api/v1/auth/logout") and r.request.method == "POST", timeout=30000):
            self.page.get_by_role("button", name="退出登录", exact=True).click()
        expect(self.contact).to_be_visible(timeout=30000)
        assert len(observed) == 1, "UI did not issue current-session logout"
        require_success(observed[0], "current-session UI logout")
        expect(self.contact).to_be_visible(timeout=30000)
        self.assert_unauthenticated()
