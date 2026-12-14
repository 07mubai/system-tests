"""Wire the organization scope into the shared application report format."""
from support import settings_report
from support.organization_scope import ACTIVE_CASES

REPORT = dict(
    module="organization", app_name="企业管理（组织）", active_cases=ACTIVE_CASES,
    description="企业管理组织模块：部门与成员、用户生命周期、组与授权、审计、企业隔离与入口裁剪、用户反馈冒烟。",
    cleanup_note="用例在 finally 中回收自建数据：部门按「停用成员 → purge 子部门 → purge 父部门」顺序删除，"
                 "组先撤权再删组并移除组成员，用户接口无删除能力只停用。每条回收结果记入 cleanup.json，"
                 "未成功回收的标识保留在 organization-evidence.json。",
    coverage_doc="docs/organization-automation.md",
)


def write_plan(state):
    settings_report.write_plan(state, **REPORT)


def write_report(session, exitstatus, state):
    settings_report.write_report(session, exitstatus, state, **REPORT)
