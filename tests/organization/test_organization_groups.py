"""ORG-003 组与授权：建组、成员增删、改名、白名单授权读回与撤销。"""
import pytest

from support.organization import has_subject, ok, whitelist_entries
from tests.organization.conftest import cleanup_step

pytestmark = [pytest.mark.organization, pytest.mark.pre_release, pytest.mark.serial]
ROOT_DEPT = 5


@pytest.mark.case("ORG-003")
def test_group_and_whitelist(org_live, fixtures, record, runtime):
    admin = org_live("super")
    api = admin.api
    group_name = fixtures.name("group")
    user = fixtures.user("grantee")
    group_id = user_id = None
    try:
        group = ok(api.create_group(group_name), "创建组")
        group_id = group["id"]
        assert group.get("name") == group_name

        created = ok(api.create_user(user, department_id=ROOT_DEPT), "创建授权对象用户")
        user_id = created["user_id"]

        ok(api.update_group(group_id, f"{group_name}-改名"), "组改名")
        ok(api.add_group_members(group_id, [user_id]), "添加组成员")
        members = ok(api.group_members(group_id), "读组成员")
        assert str(user_id) in str(members), "组成员列表缺少新成员"

        ok(api.remove_group_member(group_id, user_id), "移除组成员")
        after = ok(api.group_members(group_id), "移除后读组成员")
        assert str(user_id) not in str(after), "移除后组成员仍然存在"

        ok(api.grant_access("organization", "group", group_id, "rw"), "组授权")
        entries = whitelist_entries(api.app_members("organization"))
        assert has_subject(entries, "group", group_id), "应用空间名单中缺少该组"
        hit = next(x for x in entries if x.get("subject_type") == "group" and str(x["subject_id"]) == str(group_id))
        assert "r" in str(hit.get("perm_mask")), f"组授权读回不含 r：{hit.get('perm_mask')}"
        record.note("group", {"group_id": group_id, "perm_mask": str(hit.get("perm_mask"))})

        ok(api.revoke_access("organization", "group", group_id), "撤销组授权")
        after_revoke = whitelist_entries(api.app_members("organization"))
        assert not has_subject(after_revoke, "group", group_id), "撤销后组授权仍然存在"
    finally:
        if group_id:
            cleanup_step(runtime, "group-access",
                         lambda: api.revoke_access("organization", "group", group_id), group_id)
        if user_id and group_id:
            cleanup_step(runtime, "group-member",
                         lambda: api.remove_group_member(group_id, user_id), user_id)
        if user_id:
            cleanup_step(runtime, "user", lambda: api.disable_user(user_id), user_id)
        if group_id:
            cleanup_step(runtime, "group", lambda: api.delete_group(group_id), group_id)
