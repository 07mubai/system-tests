"""Case IDs and dedicated account roles for feedback regression."""

ACTIVE_CASES = {f"FBK-{n:03}": title for n, title in enumerate((
    "提交及回执", "图片上传预览", "反馈编辑及成员隔离", "企管处置",
    "双向评论", "撤回及锁定", "跨企业隔离", "授权添加、修改与移除",
    "新提交保留历史", "双击只提交一条", "r/w/x 权限矩阵",
), start=1)}

ROLE_LABELS = {
    "super": "超级管理员", "enterprise": "Zleap企业管理员",
    "enterprise2": "星维互动企业管理员", "member": "Zleap部门成员A",
    "memberB": "Zleap部门成员B", "other": "星维互动部门成员A",
    "member2B": "星维互动部门成员B",
}


def feedback_account(settings, role):
    alias = settings.options.get("feedback_account_aliases", {}).get(role)
    if alias:
        return next((a for a in settings.accounts if a.alias == alias), None)
    if role == "super":
        try:
            return settings.permission_cleanup_account()
        except ValueError:
            return None
    return next((a for a in settings.accounts if a.role == ROLE_LABELS[role]), None)
