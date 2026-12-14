"""Enterprise Administration (organization) desktop session."""
import hashlib
import json
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect

from pages.login_page import LoginPage
from support.organization import OrganizationAPI

APP = "企业管理"
SEARCH = "聚焦搜索"
TREE_ENTERPRISE = "默认企业"
NAV_TOUR = {"部门": "org-nav-departments", "用户账号": "org-nav-users",
            "审计日志": "org-nav-audit", "权限配置": "org-nav-permissions",
            "访问概览": "org-nav-access"}
APP_DESCRIPTION = re.compile("维护部门、成员、负责人")


class OrgSession:
    """One isolated logged-in desktop. API calls reuse the same bearer token."""

    def __init__(self, page, runtime, role, account):
        self.role, self.page, self.runtime = role, page, runtime
        self.base_url = runtime.settings.base_url
        page.set_default_timeout(15000)
        # Cold desktops (guest/first login) can exceed the 15 s default navigation budget.
        page.set_default_navigation_timeout(45000)
        page.on("response", runtime.capture_response)
        prepared = runtime.prepare_account(account)
        login = LoginPage(page, runtime).open()
        data = login.assert_login(login.password_login(prepared), prepared, open_app=False)
        self.account = prepared
        self.user_id = str((data.get("user") or {}).get("user_id") or prepared.user_id)
        self.api = OrganizationAPI(page.request, self.base_url, data["access_token"])
        scripts = page.locator("script[src]").evaluate_all(
            "els => els.map(e => new URL(e.src).pathname)")
        runtime.event("deployment_observed", account=account.alias,
                      asset_fingerprint=hashlib.sha256(json.dumps(scripts).encode()).hexdigest()[:16])

    # --- navigation --------------------------------------------------------
    def open_app(self):
        """Launch the Enterprise Administration app through the focused search."""
        self.page.bring_to_front()
        self.page.goto(self.base_url, wait_until="domcontentloaded")
        # A reused session keeps the app window open; the window title would otherwise
        # shadow the search result and swallow the click.
        if self.page.locator(".org-nav-item").first.is_visible():
            self.runtime.event("organization_app_reused", role=self.role)
            return
        search = self.page.get_by_role("button", name=SEARCH)
        expect(search).to_be_visible(timeout=30000)
        search.click()
        self.page.locator('input[placeholder="搜索"]').first.fill(APP)
        spotlight = self.page.locator(".ds-spotlight-backdrop")
        result = (spotlight.get_by_text(APP, exact=True).first if spotlight.count()
                  else self.page.get_by_text(APP, exact=True).first)
        # The highlighted match is a <mark>; dispatching bubbles to the result handler
        # without waiting on the desktop's stalled actionability checks.
        result.dispatch_event("click")
        expect(self.page.locator(".org-nav-item").first).to_be_visible(timeout=30000)
        expect(self.page.locator(".org-nav-item").first).to_be_visible(timeout=30000)
        expect(self.page.get_by_test_id("app-load-failure")).to_have_count(0)
        self.runtime.event("organization_app_opened", role=self.role)

    def view(self, name):
        tour = NAV_TOUR.get(name)
        item = (self.page.locator(f'.org-nav-item[data-tour="{tour}"]') if tour
                else self.page.locator(".org-nav-item").filter(has_text=name).first)
        expect(item).to_be_visible()
        item.click()
        self._settle()
        return item

    def _settle(self):
        try:
            self.page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        self.page.wait_for_timeout(500)

    def reveal_enterprise(self, label=None):
        """The tree only expands the admin's own enterprise by default."""
        node = self.page.locator(".org-tree-label").filter(has_text=label or TREE_ENTERPRISE).first
        if node.count():
            # Tree nodes carry a click shield; a dispatched click is the stable path.
            node.dispatch_event("click")
            self.page.wait_for_timeout(800)

    # --- entry visibility --------------------------------------------------
    def expect_no_app_entry(self):
        """Members and guests have no organization entry; the app card description identifies it."""
        self.page.goto(self.base_url, wait_until="domcontentloaded")
        search = self.page.get_by_role("button", name=SEARCH)
        if not search.is_visible():
            return
        # A busy desktop keeps the button "unstable"; dispatch the event directly and
        # wait for the spotlight input instead of Playwright's actionability retries.
        search.dispatch_event("click")
        box = self.page.locator('input[placeholder="搜索"]').first
        expect(box).to_be_visible()
        box.fill(APP)
        self.page.wait_for_timeout(3000)
        expect(self.page.get_by_text(APP_DESCRIPTION)).to_have_count(0)


def response_path(response):
    return urlsplit(response.url).path
