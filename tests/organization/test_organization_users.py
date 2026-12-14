"""ORG-002 用户生命周期：新建、搜索、改名、停用/启用、调整部门、状态筛选。"""
import os

import pytest
from playwright.sync_api import expect

from support.organization import ok
from tests.organization.conftest import cleanup_step

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]
ROOT_DEPT = int(os.environ.get("ORG_ROOT_DEPT_ID", "5"))


@pytest.mark.case("ORG-002")
def test_user_lifecycle(org_live, fixtures, record, runtime):
    admin = org_live("super")
    api = admin.api
    user = fixtures.user("user")
    user_id = None
    try:
        created = ok(api.create_user(user, department_id=ROOT_DEPT), "创建用户")
        user_id = created["user_id"]
        assert str(created.get("department_id")) == str(ROOT_DEPT), "新建用户未落到根部门"
        assert created.get("entity_status") == "active", "新建用户初始状态不是 active"

        renamed = f"{user['nickname']}-改"
        ok(api.update_user(user_id, {"nickname": renamed}), "编辑昵称")
        assert ok(api.user(user_id), "改名后读回")["nickname"] == renamed

        # UI：用户账号页按昵称搜索，再用状态筛选定位已停用用户。
        ok(api.disable_user(user_id), "停用用户")
        assert ok(api.user(user_id), "停用后读回")["entity_status"] == "disabled"

        admin.open_app()
        admin.view("用户账号")
        search = admin.page.locator('input[placeholder*="搜索昵称"]').first
        search.fill(renamed)
        search.press("Enter")
        expect(admin.page.get_by_text(renamed, exact=False).first).to_be_visible()

        field = admin.page.locator("#entity_status")
        # Ant Select opens on keyboard interaction; focusing avoids the click stability
        # wait that a refreshing table keeps failing.
        field.focus()
        field.press("ArrowDown")
        # The table may already contain a 已停用 status tag, and the accessibility list is
        # hidden in the DOM; only the opened dropdown portal is a valid click target.
        dropdown = admin.page.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden)")
        expect(dropdown).to_be_visible()
        option = dropdown.locator(".ant-select-item-option").filter(has_text="已停用").first
        expect(option).to_be_visible()
        option.click()
        admin.page.get_by_role("button", name="应用").first.click()
        expect(admin.page.get_by_text(renamed, exact=False).first).to_be_visible()
        record.shot(admin.page, "user-disabled-filter")

        ok(api.enable_user(user_id), "启用用户")
        assert ok(api.user(user_id), "启用后读回")["entity_status"] == "active"

        ok(api.set_user_department(user_id, ROOT_DEPT), "调整部门")
        assert str(ok(api.user(user_id), "部门调整后读回")["department_id"]) == str(ROOT_DEPT)
        record.note("user", {"user_id": user_id, "nickname": renamed})
    finally:
        if user_id:
            cleanup_step(runtime, "user", lambda: api.disable_user(user_id), user_id)
