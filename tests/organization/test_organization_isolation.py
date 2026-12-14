"""ORG-005 企业隔离与入口裁剪：企业管理员视野、跨企业只读、成员/访客无入口。"""
import os

import pytest
from playwright.sync_api import expect

from support.organization import code_is, ok

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]
OWN_DEPT = int(os.environ.get("ORG_OWN_DEPT_ID", "5"))
CROSS_DEPT = int(os.environ.get("ORG_CROSS_DEPT_ID", "6"))


@pytest.mark.case("ORG-005")
def test_enterprise_admin_sees_only_own_tenant(org_live, record):
    admin = org_live("enterprise")
    admin.open_app()
    nav = admin.page.locator(".org-nav-item")
    expect(nav.filter(has_text="用户账号").first).to_be_visible()
    # 企业管理员没有平台级的权限配置与访问概览入口。
    expect(admin.page.locator('.org-nav-item[data-tour="org-nav-permissions"]')).to_have_count(0)
    expect(admin.page.locator('.org-nav-item[data-tour="org-nav-access"]')).to_have_count(0)
    record.shot(admin.page, "enterprise-admin-nav")

    ok(admin.api.dept(OWN_DEPT), "企业管理员读本企业部门")
    code_is(admin.api.dept(CROSS_DEPT), 40300, "企业管理员读跨企业部门")


@pytest.mark.case("ORG-005")
def test_member_and_guest_have_no_entry(org_live):
    member = org_live("member")
    member.expect_no_app_entry()
    code_is(member.api.get("/api/v1/users"), 40300, "成员读用户列表")

    guest = org_live("guest")
    guest.expect_no_app_entry()
    data = ok(guest.api.get("/api/v1/departments"), "访客读部门列表")
    rows = data if isinstance(data, list) else (data or {}).get("list") or []
    assert rows == [], "访客不应读到任何部门"
