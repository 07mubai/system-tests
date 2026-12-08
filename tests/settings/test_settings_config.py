"""System configuration switches persist to the backend and stay admin-only."""
import pytest
from pages.settings_page import wait_for
pytestmark = [pytest.mark.settings, pytest.mark.pre_release, pytest.mark.serial]

SWITCHES = [
    ("数据源自动同步", "connector.enabled"),
    ("通知邮件外发", "notify.external.enabled"),
    ("实时更新", "realtime.enabled"),
    ("任务自动派发", "scheduler.enabled"),
]


@pytest.mark.case("SETTINGS-002")
def test_config_switches_write_through(desk):
    admin = desk("admin").section("系统配置")

    def value(key):
        return admin.data("GET", "/configs/" + key).get("config_value")

    originals = {}
    for name, key in SWITCHES:
        before = value(key)
        assert before in ("0", "1"), f"{name} 未读到有效配置值：{before}"
        switch = admin.row_switch(name)
        admin.wait_switch(name, before, f"{name} 界面初值")

        def written(response, key=key):
            return "/configs/" + key in response.url and response.request.method == "PUT"

        response = admin.click_expect(switch.click, written)
        assert response is not None and response.status == 200, \
            f"{name} 未发出成功的 PUT /configs/{key}"
        after = wait_for(lambda b=before, k=key: (lambda v: v if v != b else None)(value(k)),
                         label=f"{key} 回读变化")
        admin.wait_switch(name, after, f"{name} 切换后界面")

        response = admin.click_expect(switch.click, written)
        assert response is not None and response.status == 200, f"{name} 还原未发出 PUT"
        wait_for(lambda b=before, k=key: True if value(k) == b else None,
                 label=f"{name} 还原")
        originals[key] = before

    member = desk("member")
    denied = member.api("PUT", "/configs/connector.enabled",
                        {"config_value": "0", "level": "system"})
    assert denied.code == 40300, f"成员写入应返回 40300，实际 {denied}"
    assert value("connector.enabled") == originals["connector.enabled"], \
        "成员写入被拒后配置值发生变化"
