"""Case IDs, role accounts and fixture naming for Enterprise Administration."""

ACTIVE_CASES = {f"ORG-{n:03}": title for n, title in enumerate((
    "部门与成员主链路", "用户生命周期", "组与授权", "审计闭环",
    "企业隔离与入口裁剪", "用户反馈冒烟",
), start=1)}

ROLE_LABELS = {
    "super": "超级管理员", "enterprise": "Zleap企业管理员",
    "enterprise2": "星维互动企业管理员", "member": "Zleap部门成员A",
    "memberB": "Zleap部门成员B", "guest": "游客A", "other": "星维互动部门成员A",
}


def organization_account(settings, role):
    """Resolve a dedicated account per role; role text is only a selector, never a grant."""
    alias = settings.options.get("organization_account_aliases", {}).get(role)
    if alias:
        found = next((a for a in settings.accounts if a.alias == alias), None)
        if found:
            return found
        # The privileged account is configured separately from the role accounts.
        try:
            privileged = settings.permission_cleanup_account()
        except ValueError:
            return None
        return privileged if privileged.alias == alias else None
    if role == "super":
        try:
            return settings.permission_cleanup_account()
        except ValueError:
            return None
    label = ROLE_LABELS[role]
    if role == "guest":
        return next((a for a in settings.accounts if "游客" in a.role), None)
    return next((a for a in settings.accounts if a.role == label), None)
