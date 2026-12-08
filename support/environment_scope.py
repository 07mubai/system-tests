"""Environment prerequisites resolved during collection, before browser/data setup."""
def selection(settings, item, module):
    if settings.enterprise_scope == "single" and item.get_closest_marker("cross_enterprise"):
        return "not_applicable", "单企业环境：跨企业分支不适用，未执行，不计通过。"
    marker = item.get_closest_marker("requires_members")
    required = int(marker.args[0]) if marker else (1 if module in ("message", "folder") else 0)
    fixtures = set(item.fixturenames)
    if fixtures & {"pair", "group", "other_api"}:
        required = max(required, 2)
    if "nonmember_api" in fixtures:
        required = max(required, 3)
    available = len(settings.ordinary_accounts)
    if available < required:
        return "blocked", (f"[BLOCKED] 本用例需要 {required} 个普通成员账号，当前目标环境已配置 {available} 个；"
                           "请在对应 URL 的 accounts 中补齐独立账号。")
    return "eligible", ""


def describe(settings):
    return {"enterprise_scope": settings.enterprise_scope,
            "ordinary_member_accounts": len(settings.ordinary_accounts)}
