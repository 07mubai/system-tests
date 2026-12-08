"""Submitted bugs are metadata; actual assertions always determine pytest outcomes."""

KNOWN_BUGS = (
    {
        "task_id": "54",
        "title": "MESSAGE-033 群聊明确仅@一个Agent时，两个Agent均被唤醒回复",
        "tracker": "https://beta.zexrtq.com/",
        "list": "zleap-os v1.0", "group": "消息", "progress": "开发中", "assignee": "邓祥柏",
        "receipt": "task-sync/20261125-MESSAGE-033/README.md",
        "tests": ("tests/message/test_agent_strategy.py::test_agent_strategy_matrix[chromium-specific-all-two-agents]",),
    },
    {
        "task_id": "55",
        "title": "MESSAGE-054 读取文件夹生成HTML报告重复返回50319，已保存产物但执行失败",
        "tracker": "https://beta.zexrtq.com/",
        "list": "zleap-os v1.0", "group": "消息", "progress": "开发中", "assignee": "邓祥柏",
        "receipt": "task-sync/20261125-MESSAGE-054/README.md",
        "tests": ("tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report",),
    },
    {
        "task_id": "53",
        "title": "MESSAGE-054 超级助手生成 HTML 报告后，消息中的文件链接无法点击预览",
        "tracker": "https://beta.zexrtq.com/",
        "list": "zleap-os v1.0",
        "group": "消息",
        "progress": "开发中",
        "assignee": "邓祥柏",
        "receipt": "task-sync/20261124-MESSAGE-054/README.md",
        "tests": ("tests/message/test_agent.py::test_agent_reads_nonempty_folder_saves_and_reopens_html_report",),
    },
    {
        "task_id": "51",
        "title": "编辑消息后接收方正文未实时同步，切换会话后刷新",
        "tracker": "https://beta.zexrtq.com/",
        "list": "zleap-os v1.0",
        "group": "消息",
        "progress": "开发中",
        "assignee": "邓祥柏",
        "receipt": "task-sync/20261124-MESSAGE-017/README.md",
        "tests": (
            "tests/message/test_conversations.py::test_realtime_send_edit_recall_without_reload",
            "tests/message/test_conversations.py::test_edit_cancel_save_and_persist",
        ),
    },
    {
        "task_id": "50",
        "title": "消息引用草稿刷新后丢失文件夹引用",
        "tracker": "https://beta.zexrtq.com/",
        "list": "zleap-os v1.0",
        "group": "消息",
        "progress": "开发中",
        "assignee": "邓祥柏",
        "receipt": "task-sync/20261124-MESSAGE-036/README.md",
        "tests": ("tests/message/test_agent.py::test_folder_reference_insert_remove_and_draft",),
    },
)


def bugs_for(nodeid):
    """Match a function or exact parameter node, never unrelated branches."""
    normalized = nodeid.replace("\\", "/")
    identity = normalized.split("[", 1)[0]
    return [{k: v for k, v in bug.items() if k != "tests"}
            for bug in KNOWN_BUGS
            if any((normalized == target if "[" in target else identity == target)
                   for target in bug["tests"])]
