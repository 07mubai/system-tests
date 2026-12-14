"""ORG-001 部门与成员主链路：创建、树挂载、改名、成员阻止 purge、停用后回收。"""
import pytest
from playwright.sync_api import expect

from support.organization import code_is, ok
from tests.organization.conftest import cleanup_step

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]


@pytest.mark.case("ORG-001")
def test_departments_and_members(org_live, fixtures, record, runtime):
    admin = org_live("super")
    api = admin.api
    parent_name, child_name = fixtures.name("dept-parent"), fixtures.name("dept-child")
    parent_id = child_id = user_id = None
    try:
        parent = ok(api.create_dept(parent_name), "创建父部门")
        parent_id = parent["id"]
        assert parent["dept_name"] == parent_name
        assert parent.get("parent_id") in (None, ""), f"根部门不应带父级：{parent.get('parent_id')}"

        child = ok(api.create_dept(child_name, parent_id), "创建子部门")
        child_id = child["id"]
        assert str(child["parent_id"]) == str(parent_id), "子部门 parent_id 未指向父部门"
        assert str(ok(api.dept(child_id), "读回子部门")["parent_id"]) == str(parent_id)

        # UI：部门树默认只展开企业分支，先展开再断父子节点可见。
        admin.open_app()
        admin.view("部门")
        admin.reveal_enterprise()
        expect(admin.page.get_by_text(parent_name, exact=False).first).to_be_visible()
        expect(admin.page.get_by_text(child_name, exact=False).first).to_be_visible()
        record.shot(admin.page, "department-tree")

        renamed = f"{parent_name}-改名"
        ok(api.rename_dept(parent_id, renamed), "部门改名")
        assert ok(api.dept(parent_id), "改名后读回")["dept_name"] == renamed

        # 有启用成员时 purge 必须被拒绝；建用户时直接挂到子部门即建立成员关系。
        user = fixtures.user("dept-member")
        created = ok(api.create_user(user, department_id=child_id), "创建部门成员")
        user_id = created["user_id"]
        assert str(created.get("department_id")) == str(child_id), "新建用户未落到指定部门"
        members = ok(api.dept_members(child_id), "读部门成员")
        assert any(str(x.get("user_id", x)) == str(user_id) for x in members), "部门成员列表缺少新用户"

        code_is(api.purge_dept(child_id), 40900, "有启用成员的部门 purge")
        ok(api.disable_user(user_id), "停用成员")
        ok(api.purge_dept(child_id), "停用成员后 purge 子部门")
        child_id = None
        ok(api.purge_dept(parent_id), "purge 父部门")
        parent_id = None
        record.note("departments", {"parent": parent_name, "child": child_name, "renamed": renamed,
                                    "user_id": user_id})
    finally:
        if user_id:
            cleanup_step(runtime, "user", lambda: api.disable_user(user_id), user_id)
        for dept_id, label in ((child_id, "child"), (parent_id, "parent")):
            if dept_id:
                cleanup_step(runtime, f"department-{label}", lambda d=dept_id: api.purge_dept(d), dept_id)
