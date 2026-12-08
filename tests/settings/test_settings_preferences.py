"""Keyboard shortcut rebinding, default application mapping and wallpaper."""
import json
import re
import pytest
from playwright.sync_api import Error as PlaywrightError
from pages.settings_page import wait_for
from support.auth_api import require_success, result
pytestmark = [pytest.mark.settings, pytest.mark.pre_release, pytest.mark.serial]


def _without_system_default(label):
    return re.sub(r"[（(]系统默认[)）]", "", str(label)).strip()


@pytest.mark.case("SETTINGS-005")
def test_keyboard_shortcut_rebind(desk):
    member = desk("member").section("键盘快捷键")
    row = member.row("打开搜索")

    def keys():
        return " ".join(row.inner_text().replace("打开搜索", "").split())

    initial = keys()
    assert re.search(r"Ctrl\s*K", initial, re.I), f"「打开搜索」初始应为 Ctrl K，实际 {initial}"
    try:
        row.locator("button").first.click()
        member.page.wait_for_timeout(400)
        member.page.keyboard.press("Control+Alt+j")
        member.page.wait_for_timeout(800)

        rebound = keys()
        assert "J" in rebound, f"改绑后应显示 Ctrl+Alt+J，实际 {rebound}"
        stored = member.page.evaluate("() => localStorage.getItem('zleap_keybindings')")
        try:
            override = (json.loads(stored).get("data") or {}).get("shell.spotlight")
        except (TypeError, ValueError):
            override = None
        assert override and override.get("alt") is True \
            and str(override.get("key")).lower() == "j", \
            f"本地 keybindings 未记录 Ctrl+Alt+J：{stored}"
    finally:
        try:
            current = keys()
            if not re.search(r"Ctrl\s*K", current, re.I) or "Alt" in current:
                row.locator('button[aria-label="恢复默认"]').click(timeout=10000)
                member.page.wait_for_timeout(800)
        except PlaywrightError:
            pass

    reset = keys()
    assert re.search(r"Ctrl\s*K", reset, re.I) and "Alt" not in reset, \
        f"恢复默认后应回到 Ctrl K，实际 {reset}"


@pytest.mark.case("SETTINGS-006")
def test_default_application_mapping(desk):
    member = desk("member")
    page = member.page
    path = "/apps/file-defaults?match_type=extension&match_value=md&role=open"

    def handler():
        return member.data("GET", path)

    # Empty means no personal preference: the page follows the system default.
    before = handler()

    def open_md():
        member.section("默认应用", wait_rows=False)
        page.wait_for_timeout(2000)
        page.locator(".ant-select").first.click()
        page.wait_for_timeout(400)
        page.keyboard.type("md")
        page.wait_for_timeout(700)
        page.keyboard.press("Enter")
        page.wait_for_timeout(1500)

    def options():
        page.locator(".ant-select-dropdown:visible .ant-select-item-option").first.wait_for(
            timeout=8000)
        return page.locator(
            ".ant-select-dropdown:visible .ant-select-item-option").all_inner_texts()

    def choose_app(target):
        page.locator(".ant-select").last.click()
        page.wait_for_timeout(900)
        candidates = options()
        pick = next((o for o in candidates if _without_system_default(o) == target), None)
        if pick is None:
            pick = next((o for o in candidates if target and target in _without_system_default(o)),
                        None)
        assert pick, f"应用下拉中未找到「{target}」，候选：{' / '.join(candidates)}"
        page.locator(".ant-select-dropdown:visible .ant-select-item-option",
                     has_text=pick).first.click()
        page.wait_for_timeout(700)

    def save(action="PUT"):
        button = page.locator('button:has-text("保存默认应用")')
        wait_for(lambda: True if not button.is_disabled() else None, label="保存按钮可用")
        with page.expect_response(
                lambda r: "/apps/file-defaults" in r.url and r.request.method == action,
                timeout=20000) as captured:
            button.click()
        page.wait_for_timeout(1500)
        return captured.value

    def restore_api():
        """Deterministic last-resort restore; keeps the user's original preference."""
        if before.get("app_id"):
            member.data("PUT", path + "&space_id=0", {"app_id": before["app_id"],
                                                      "handler_id": before["handler_id"]})
        else:
            member.api("DELETE", path)

    try:
        open_md()
        current = _without_system_default(
            " ".join(page.locator(".ant-select").last.inner_text().split()))
        page.locator(".ant-select").last.click()
        page.wait_for_timeout(800)
        other = next((_without_system_default(o) for o in options()
                      if _without_system_default(o) and _without_system_default(o) != current),
                     None)
        assert other, "没有可切换的其它应用"
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)

        choose_app(other)
        saved = require_success(result(save("PUT")), "save default application")
        persisted = handler()
        assert str(persisted.get("app_id")) == str(saved.get("app_id")) and \
            str(persisted.get("handler_id")) == str(saved.get("handler_id")), \
            f"默认应用未持久化：保存 {saved}，回读 {persisted}"

        if not before.get("app_id"):
            # With no personal preference the reset button becomes the only way back.
            open_md()
            reset = page.locator('button:has-text("恢复系统默认")')
            wait_for(lambda: True if not reset.is_disabled() else None, label="恢复系统默认可用")
            with page.expect_response(
                    lambda r: "/apps/file-defaults" in r.url and r.request.method == "DELETE",
                    timeout=20000) as captured:
                reset.click()
            page.wait_for_timeout(1500)
            require_success(result(captured.value), "reset default application")
            assert not (handler() or {}).get("app_id"), "恢复系统默认后仍存在个人偏好"
    finally:
        restored = handler() or {}
        if str(restored.get("app_id") or "") != str(before.get("app_id") or ""):
            restore_api()
            restored = handler() or {}
        assert str(restored.get("app_id") or "") == str(before.get("app_id") or ""), \
            "默认应用未还原到测试前状态"


@pytest.mark.case("SETTINGS-008")
def test_wallpaper_switch_and_restore(desk):
    member = desk("member")
    original = member.wallpaper()
    assert original, "未读到桌面布局中的 wallpaper"
    before = original

    member.section("外观与壁纸", wait_rows=False)
    member.page.wait_for_timeout(2500)
    swatches = member.swatches()
    assert len(swatches) >= 2, f"纯色色板数量异常：{len(swatches)}"

    target = next((s for s in swatches if not s["pressed"]
                   and (before.get("type") != "solid" or s["hex"] != before.get("value"))), None) \
        or next((s for s in swatches if s["hex"] != before.get("value")), None)
    assert target, "没有可切换的其它纯色色板"

    def written(response):
        return "/desktop/layout" in response.url and response.request.method == "POST"

    response = member.click_expect(lambda: member.click_swatch(target["label"]), written)
    assert response is not None and response.status == 200, \
        "切换壁纸未触发成功的 POST /desktop/layout"
    after = wait_for(
        lambda: (lambda w: w if w and w.get("type") == "solid"
                 and w.get("value") == target["hex"] else None)(member.wallpaper()),
        label="壁纸写入桌面布局")
    assert after, "壁纸未写入桌面布局"

    try:
        if before.get("type") == "default":
            member.click_restore_default()
        else:
            back = next((s for s in swatches if s["hex"] == before.get("value")), None)
            assert back, f"原壁纸 {before} 不在纯色色板中，无法按界面还原"
            member.click_swatch(back["label"])
        restored = wait_for(
            lambda: (lambda w: w if w and w.get("type") == before.get("type")
                     and w.get("value") == before.get("value") else None)(member.wallpaper()),
            label="壁纸还原")
        assert restored, "壁纸未还原到原值"
    finally:
        member.runtime.event("wallpaper_restored", wallpaper=before)
