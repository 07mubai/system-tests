"""Wire Feedback scope into the shared application report format."""
from support import settings_report
from support.feedback_scope import ACTIVE_CASES

REPORT = dict(
    module="feedback", app_name="用户反馈", active_cases=ACTIVE_CASES,
    description="用户反馈提交、图片预览、编辑、处置、评论、撤回、企业隔离与 r/w/x 权限回归。",
    cleanup_note="用例在退出时还原临时授权和权限矩阵中的优先级变更，并读回确认。"
                 "临时授权和测试会话的清理记录见 cleanup.json。产品暂不支持删除反馈，本轮 QA-FBK 反馈保留，"
                 "新增反馈及断言证据见 feedback-evidence.json。",
    coverage_doc="docs/feedback-automation.md",
)


def write_plan(state):
    settings_report.write_plan(state, **REPORT)


def write_report(session, exitstatus, state):
    settings_report.write_report(session, exitstatus, state, **REPORT)
