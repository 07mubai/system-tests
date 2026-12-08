"""System Settings application page object and observation helpers."""
import time
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from support.auth_api import require_success


def wait_for(predicate, label="条件", timeout=15.0, interval=0.5):
    """Poll a UI/API observation until it becomes truthy; fail with the last value."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            last = predicate()
            if last:
                return last
        except (AssertionError, PlaywrightError) as error:
            last = str(error)
        time.sleep(interval)
    raise AssertionError(f"{label} 超时：{last}")


class SettingsPage:
    LAYOUT_PREFIX = "zleap_agentos_desktop_layout:"
    READ_LAYOUT = """(prefix) => {
      const key = Object.keys(localStorage).find((x) => x.startsWith(prefix));
      if (!key) return null;
      const raw = JSON.parse(localStorage.getItem(key));
      return raw?.data?.layout ?? raw?.data ?? null;
    }"""
    READ_SWATCHES = """() => [...document.querySelectorAll('button[aria-label]')]
      .filter((el) => el.className.includes('grid') && el.className.includes('size-6')
        && el.className.includes('rounded-full'))
      .map((el) => {
        const nums = (getComputedStyle(el).backgroundColor.match(/\\d+/g) || [])
          .slice(0, 3).map(Number);
        const hex = nums.length === 3
          ? '#' + nums.map((n) => n.toString(16).padStart(2, '0')).join('') : null;
        return {label: el.getAttribute('aria-label'), hex,
                pressed: el.getAttribute('aria-pressed') === 'true'};
      })
      .filter((x) => x.hex)"""

    def __init__(self, page, runtime, token):
        self.page, self.runtime, self.token = page, runtime, token
        self.page.set_default_timeout(30000)

    @property
    def nav(self):
        return self.page.locator('[data-tour="system-nav"]')

    @property
    def rows(self):
        return self.page.locator(".system-settings-row")

    def api(self, method, path, body=None, token=None):
        return self.runtime.api.call(method, path, token or self.token, body)

    def data(self, method, path, body=None):
        return require_success(self.api(method, path, body), f"{method} {path}") or {}

    def wait_desktop(self):
        self.page.locator("text=/已连接|Connected/").first.wait_for(timeout=120000)
        self.page.wait_for_timeout(2500)
        for _ in range(3):
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(250)
        return self

    def open(self):
        self.wait_desktop()
        for _ in range(3):
            busy = self.page.locator(
                '.mission-control:visible, [aria-label="平铺所有窗口"]:visible').count()
            if busy == 0:
                break
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(800)
        self.page.locator('button[aria-label="系统设置"]').click(timeout=60000)
        self.nav.wait_for(timeout=90000)
        return self

    def section(self, label, wait_rows=True):
        self.open()
        skip = self.page.get_by_text("跳过", exact=True)
        if skip.count():
            try:
                skip.first.click(timeout=5000)
            except PlaywrightTimeout:
                pass
        self.nav.get_by_text(label, exact=True).first.click()
        self.page.wait_for_timeout(1500)
        if wait_rows:
            try:
                self.rows.first.wait_for(timeout=20000)
            except PlaywrightTimeout:
                pass
        return self

    def nav_text(self):
        try:
            return "|".join(self.nav.inner_text().split())
        except PlaywrightError:
            return ""

    def row_index(self, name):
        return self.rows.evaluate_all(
            "(els, n) => els.findIndex((e) => e.innerText.trim().startsWith(n))", name)

    def row(self, name):
        index = self.row_index(name)
        assert index >= 0, f"未找到设置行：{name}"
        return self.rows.nth(index)

    def row_switch(self, name):
        return self.row(name).locator("button[role=switch]").first

    def switch_state(self, name):
        return self.row_switch(name).get_attribute("aria-checked")

    def wait_switch(self, name, expected, label=None, timeout=10):
        """Wait for the rendered switch, which re-renders one frame after the backend write."""
        expected = "true" if expected in (True, "1", "true") else "false"
        return wait_for(lambda: True if self.switch_state(name) == expected else None,
                        label or f"{name} 开关状态 {expected}", timeout=timeout)

    def click_expect(self, action, predicate, timeout=20000):
        """Run a UI action and capture the matching response; None means nothing observed."""
        try:
            with self.page.expect_response(predicate, timeout=timeout) as observed:
                action()
            return observed.value
        except PlaywrightTimeout:
            return None

    def click_center(self, locator):
        """Scroll to the viewport centre before a real mouse click.

        The settings content uses a sticky header, which intercepts Playwright's
        automatic click point for lower swatches; centring keeps it a normal click.
        """
        locator.first.evaluate("(e) => e.scrollIntoView({block: 'center'})")
        self.page.wait_for_timeout(600)
        box = locator.first.bounding_box()
        assert box, "目标控件没有可用边界，无法点击"
        self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        self.page.wait_for_timeout(300)

    def wallpaper(self):
        layout = self.page.evaluate(self.READ_LAYOUT, self.LAYOUT_PREFIX) or {}
        return layout.get("wallpaper")

    def swatches(self):
        return self.page.evaluate(self.READ_SWATCHES)

    def click_swatch(self, label):
        selector = f'button[aria-label="{label}"]'
        self.page.locator(selector).first.wait_for(timeout=20000)
        self.click_center(self.page.locator(selector))

    def click_restore_default(self):
        button = self.page.locator('button:has-text("恢复默认")')
        assert button.count(), "未找到「恢复默认」按钮"
        self.click_center(button)
