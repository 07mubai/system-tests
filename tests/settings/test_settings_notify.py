"""Per-application notification switches and Do Not Disturb persistence."""
import pytest
from pages.settings_page import wait_for
pytestmark = [pytest.mark.settings, pytest.mark.pre_release, pytest.mark.serial]

APPS = ("消息", "任务", "联系人", "系统", "文件夹")


@pytest.mark.case("SETTINGS-003")
def test_notification_app_switch_persists(desk):
    guest = desk("guest")

    def apps():
        return guest.data("GET", "/notifications/settings").get("apps") or {}

    before = apps()
    was_on = (before.get("task") or {}).get("enabled") is True
    guest.section("通知")
    guest.page.wait_for_timeout(1200)  # let React attach handlers before the first click

    list_text = " | ".join(guest.rows.all_inner_texts())
    for name in APPS:
        assert name in list_text, f"通知应用列表缺少「{name}」"

    index = guest.row_index("任务")
    assert index >= 0, "未找到「任务」应用行"
    guest.rows.nth(index).click()
    guest.page.wait_for_timeout(1500)
    assert guest.page.get_by_text("允许通知").first.is_visible(), "应用详情未显示「允许通知」"

    switch = guest.rows.locator("button[role=switch]").first
    assert switch.get_attribute("aria-checked") == ("true" if was_on else "false"), \
        "任务通知开关初值与后端不一致"

    def written(response):
        return "/notifications/settings" in response.url and response.request.method == "PUT"

    response = guest.click_expect(switch.click, written)
    assert response is not None and response.status == 200, "切换任务通知未写入后端"
    flipped = wait_for(
        lambda: True if (apps().get("task") or {}).get("enabled") is (not was_on) else None,
        label="task.enabled 回读变化")

    response = guest.click_expect(switch.click, written)
    assert response is not None and response.status == 200, "还原任务通知未写入后端"
    wait_for(lambda: True if (apps().get("task") or {}).get("enabled") is was_on else None,
             label="task.enabled 还原")


@pytest.mark.case("SETTINGS-004")
def test_dnd_flag_persists_and_syncs(desk):
    first = desk("guest")

    def dnd(client):
        return client.data("GET", "/notifications/settings").get("dnd_flag")

    before = dnd(first)
    assert before in (0, 1), f"免打扰标志异常：{before}"
    first.section("通知")
    first.page.wait_for_timeout(1200)
    switch = first.row_switch("免打扰")
    expected = "true" if before == 1 else "false"
    rendered = wait_for(
        lambda: switch.get_attribute("aria-checked")
        if switch.get_attribute("aria-checked") in ("true", "false") else None,
        label="免打扰开关渲染")
    assert rendered == expected, f"免打扰初值与后端不一致（dnd_flag={before}, ui={rendered}）"

    switch.click()
    try:
        flipped = wait_for(lambda: (lambda v: v if v != before else None)(dnd(first)),
                           label="dnd_flag 变化", timeout=10)
    except AssertionError:
        switch.click()  # retry once when the first click lands before handlers attach
        flipped = wait_for(lambda: (lambda v: v if v != before else None)(dnd(first)),
                           label="dnd_flag 变化", timeout=10)
    assert flipped != before, "免打扰开关未写入后端"

    try:
        fresh = desk("guest").section("通知")
        fresh_switch = fresh.row_switch("免打扰")
        assert fresh_switch.get_attribute("aria-checked") == ("true" if flipped == 1 else "false"), \
            "新会话免打扰状态未同步"
    finally:
        switch = first.row_switch("免打扰")
        if switch.get_attribute("aria-checked") != expected:
            switch.click()
        wait_for(lambda: True if dnd(first) == before else None, label="dnd_flag 还原")
