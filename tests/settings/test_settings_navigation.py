"""System Settings entry and role-specific navigation."""
import pytest
pytestmark = [pytest.mark.settings, pytest.mark.pre_release, pytest.mark.serial]

ADMIN_NAV = ["账号与安全", "通知", "通用", "外观与壁纸", "键盘快捷键", "默认应用",
             "空间存储", "模型配置", "系统配置", "计算节点", "企业管理"]
MEMBER_NAV = ["账号与安全", "通知", "通用", "外观与壁纸", "键盘快捷键", "默认应用",
              "存储", "模型配置"]
MEMBER_HIDDEN = ["系统配置", "计算节点", "企业管理"]


@pytest.mark.case("SETTINGS-001")
def test_navigation_renders_by_role(desk):
    admin = desk("admin").section("账号与安全")
    admin_nav = admin.nav_text()
    for item in ADMIN_NAV:
        assert item in admin_nav, f"系统管理员导航缺少「{item}」：{admin_nav}"

    member = desk("member").section("账号与安全")
    member_nav = member.nav_text()
    for item in MEMBER_NAV:
        assert item in member_nav, f"成员导航缺少「{item}」：{member_nav}"
    for item in MEMBER_HIDDEN:
        assert item not in member_nav, f"成员不应看到「{item}」：{member_nav}"
    # The member sees the entry point but must not be able to write system configuration.
    denied = member.api("PUT", "/configs/realtime.enabled",
                        {"config_value": "0", "level": "system"})
    assert denied.code == 40300, f"成员写入系统配置应返回 40300，实际 {denied}"
