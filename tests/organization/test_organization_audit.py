"""ORG-004 审计闭环：写操作落审计、action/keyword 可检索、详情可读、审计页可进入。"""
import time

import pytest
from playwright.sync_api import expect

from support.organization import ok
from tests.organization.conftest import cleanup_step

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]


def find_log(api, deadline, **query):
    """Audit persistence is asynchronous; poll until the write shows up."""
    while time.monotonic() < deadline:
        res = api.audit_logs(page_size=50, **query)
        if res.ok:
            rows = (res.data or {}).get("list") or []
            if rows:
                return rows
        time.sleep(1)
    return []


@pytest.mark.case("ORG-004")
def test_audit_trail(org_live, fixtures, record, runtime):
    admin = org_live("super")
    api = admin.api
    dept_name = fixtures.name("audit-dept")
    dept_id = None
    try:
        dept = ok(api.create_dept(dept_name), "审计造数：建部门")
        dept_id = dept["id"]
        deadline = time.monotonic() + 30

        rows = find_log(api, deadline, action="department.create")
        hit = next((x for x in rows
                    if str(x.get("target_id")) == str(dept_id)
                    or (x.get("detail") or {}).get("dept_name") == dept_name), None)
        assert hit is not None, f"按 action 未检索到部门创建审计：{dept_name}"

        keyword = api.audit_logs(keyword=dept_name, page_size=20)
        payload = ok(keyword, "keyword 过滤") or {}
        matched = payload.get("list") or []
        assert matched, f"keyword 未命中部门名：{dept_name}"
        row = next((x for x in matched if (x.get("detail") or {}).get("dept_name") == dept_name
                    or x.get("target_name") == dept_name), matched[0])
        assert row.get("action"), "审计记录缺少 action"
        assert row.get("operator_id") or row.get("operator_name"), "审计记录缺少操作人"
        assert (row.get("ts") or 0) > 0, "审计记录缺少时间戳"

        log_id = row.get("id") or hit.get("id")
        assert log_id, "审计记录缺少 id"
        detail = ok(api.audit_detail(log_id), "审计详情")
        assert detail, "审计详情为空"
        record.note("audit", {"dept_id": dept_id, "log_id": log_id, "action": row.get("action")})

        admin.open_app()
        admin.view("审计日志")
        expect(admin.page.locator('.org-nav-item[data-tour="org-nav-audit"]')).to_be_visible()
    finally:
        if dept_id:
            cleanup_step(runtime, "department", lambda: api.purge_dept(dept_id), dept_id)
