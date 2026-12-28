"""Isolated browsers, session cleanup, redaction and per-requirement reports."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
import pytest
from playwright.sync_api import expect, Error as PlaywrightError
from support.execution import is_closed_error, stop_reason, execution_fields
from pages.login_page import LoginPage
from support.settings import Settings, ROOT, load_environments
from support.runtime import Runtime
from support.scope import ACTIVE_CASES, EXCLUDED_CASES
from support.folder_scope import ACTIVE_CASES as ACTIVE_FOLDER_CASES
from support.message_scope import ACTIVE_CASES as ACTIVE_MESSAGE_CASES
from support.settings_scope import ACTIVE_CASES as ACTIVE_SETTINGS_CASES
from support.feedback_scope import ACTIVE_CASES as ACTIVE_FEEDBACK_CASES
from support.organization_scope import ACTIVE_CASES as ACTIVE_ORGANIZATION_CASES

STATE = {"results": [], "runtime": None, "settings": None, "run_dir": None, "collected": []}

def pytest_addoption(parser):
    g = parser.getgroup("zleap-system")
    g.addoption("--target-url", default=load_environments()["pre_release"], dest="target_url")
    g.addoption("--stage", choices=["pre_release", "post_release"], default="pre_release")
    g.addoption("--production-selected", action="store_true", default=False, dest="production_selected")
    g.addoption("--run-dir", default=None)
    g.addoption("--module", choices=["auth", "folder", "message", "settings", "feedback", "organization"], default="auth")
    g.addoption("--case-id", action="append", default=[], help="Execute requirement ID; may repeat")

def pytest_configure(config):
    STATE["results"] = []
    STATE["collected"] = []
    STATE["environment_exclusions"] = []
    STATE["stop_reason"] = None
    STATE["runtime"] = None
    try:
        settings = Settings(config)
    except (ValueError, OSError) as error:
        raise pytest.UsageError(str(error)) from None
    if config.getoption("module") == "feedback" and settings.stage != "pre_release":
        raise pytest.UsageError("用户反馈模块只支持发版前测试环境")
    STATE["settings"] = settings
    path = config.getoption("run_dir") or ROOT / "runs" / datetime.now().strftime(config.getoption("module").upper()+"-%Y%m%d-%H%M%S")
    STATE["run_dir"] = Path(path)
    STATE["run_dir"].mkdir(parents=True, exist_ok=True)
    config._system_run_dir = STATE["run_dir"]
    # Auth secrets must never be written into trace/HAR/video/storageState.
    for attr in ("tracing", "video", "screenshot"):
        if hasattr(config.option, attr):
            setattr(config.option, attr, "off")

def pytest_collection_modifyitems(config, items):
    selected = set(config.getoption("case_id"))
    active = {"auth": ACTIVE_CASES, "folder": ACTIVE_FOLDER_CASES,
              "message": ACTIVE_MESSAGE_CASES, "settings": ACTIVE_SETTINGS_CASES,
              "feedback": ACTIVE_FEEDBACK_CASES, "organization": ACTIVE_ORGANIZATION_CASES}[config.getoption("module")]
    unknown = selected - set(active)
    if unknown:
        raise pytest.UsageError("Unknown or excluded case IDs: " + ", ".join(sorted(unknown)))
    keep, drop = [], []
    for item in items:
        marker = item.get_closest_marker("case")
        if not marker:
            raise pytest.UsageError("Every system test must map to a requirement")
        case = marker.args[0]
        if case not in active:
            drop.append(item)
            continue
        production_excluded = config.getoption("stage") == "post_release" and not item.get_closest_marker("post_release")
        if production_excluded or (selected and case not in selected):
            drop.append(item)
        else:
            from support.environment_scope import selection
            status, reason = selection(STATE["settings"], item, config.getoption("module"))
            if status == "not_applicable":
                STATE["environment_exclusions"].append({"nodeid": item.nodeid, "case_id": case,
                                                        "status": status, "reason": reason})
                drop.append(item)
            else:
                if status == "blocked":
                    item.add_marker(pytest.mark.skip(reason=reason))
                keep.append(item)
    if drop:
        items[:] = keep
        config.hook.pytest_deselected(items=drop)
    from support.environment_scope import selection
    STATE["collected"] = [{"nodeid": x.nodeid, "case_id": x.get_closest_marker("case").args[0],
                           "prerequisite_status": selection(STATE["settings"], x, config.getoption("module"))[0],
                           "prerequisite_reason": selection(STATE["settings"], x, config.getoption("module"))[1]}
                          for x in items]
    if config.getoption("module") == "message":
        from support.message_report import write_plan
        write_plan(STATE)
    elif config.getoption("module") == "folder":
        from support.folder_report import write_plan
        write_plan(STATE)
    elif config.getoption("module") == "settings":
        from support.settings_report import write_plan
        write_plan(STATE)
    elif config.getoption("module") == "feedback":
        from support.feedback_report import write_plan
        write_plan(STATE)
    elif config.getoption("module") == "organization":
        from support.organization_report import write_plan
        write_plan(STATE)

@pytest.fixture(scope="session")
def settings():
    return STATE["settings"]

@pytest.fixture(scope="session")
def base_url(settings):
    return settings.base_url

@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "zh-CN", "timezone_id": "Asia/Shanghai",
            "viewport": {"width": 1440, "height": 960}, "service_workers": "block"}

@pytest.fixture(scope="session")
def runtime(playwright, settings, pytestconfig):
    req = playwright.request.new_context(ignore_https_errors=False)
    rt = Runtime(settings, req)
    STATE["runtime"] = rt
    yield rt
    # Revoke any sessions deferred by application fixtures or created during failed setup.
    verified = sum(1 for row in rt.cleanup if row.get("resource") == "test_session")
    problems = rt.cleanup_since(verified) if verified < len(rt.sessions) else []
    if not rt.api.unavailable_reason:
        try:
            req.dispose()
        except PlaywrightError as error:
            if not is_closed_error(error):
                raise
            rt.event("request_context_already_closed")
    if pytestconfig.getoption("module") == "feedback":
        assert not problems, "Feedback test session cleanup failed; see cleanup.json"

@pytest.fixture
def account(settings, runtime):
    if not settings.accounts:
        pytest.skip("[BLOCKED] No dedicated account configured")
    return runtime.prepare_account(settings.accounts[0])

def pytest_generate_tests(metafunc):
    if "password_account" in metafunc.fixturenames:
        by_type = {}
        for index, configured in enumerate(STATE["settings"].accounts):
            kind = "email" if "@" in configured.contact else "phone" if configured.contact.isdigit() else "administrator"
            by_type.setdefault(kind, index)
        metafunc.parametrize("password_account", list(by_type.values()) or [None],
                             ids=list(by_type) or ["missing-account"], indirect=True)

@pytest.fixture
def password_account(request, settings, runtime):
    if request.param is None:
        pytest.skip("[BLOCKED] No dedicated password-login account configured")
    return runtime.prepare_account(settings.accounts[request.param])

@pytest.fixture
def second_account(settings, runtime):
    if len(settings.accounts) < 2:
        pytest.skip("[BLOCKED] A second dedicated account is required")
    return runtime.prepare_account(settings.accounts[1])

@pytest.fixture(autouse=True)
def case_lifecycle(request, runtime):
    runtime.case = request.node.nodeid
    offset = len(runtime.sessions)
    runtime.event("case_started")
    yield
    # App modules can reuse isolated logins across cases.
    problems = [] if request.config.getoption("module") in ("folder", "message", "settings", "feedback", "organization") else runtime.cleanup_since(offset)
    runtime.event("case_cleanup", created_business_objects=getattr(runtime, "business_created", 0), audit_retained=True,
                  sessions=len(runtime.sessions)-offset, issues=len(problems))
    assert not problems, "Test session cleanup failed; see cleanup.json"

@pytest.fixture(scope="session")
def verification_contacts(settings):
    return settings.verification_contacts

@pytest.fixture
def login(page, runtime):
    page.set_default_timeout(15000)
    page.on("response", runtime.capture_response)
    lp = LoginPage(page, runtime).open()
    scripts = page.locator('script[src]').evaluate_all("els => els.map(e => new URL(e.src).pathname)")
    runtime.event("deployment_observed", asset_fingerprint=hashlib.sha256(json.dumps(scripts).encode()).hexdigest()[:16])
    return lp

@pytest.fixture
def new_login(context, runtime):
    def factory():
        p = context.new_page()
        p.on("response", runtime.capture_response)
        p.goto(runtime.settings.base_url, wait_until="domcontentloaded")
        expect(p.get_by_role("button", name="文件夹", exact=True)).to_be_visible(timeout=30000)
        return LoginPage(p, runtime)
    return factory

@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, "rep_" + report.when, report)
    error = call.excinfo.value if call.excinfo else None
    reason = stop_reason(error, item.funcargs.get("browser"))
    if reason:
        STATE["stop_reason"] = reason
        item.session.shouldstop = "[INFRA] " + reason
        if STATE["runtime"]:
            STATE["runtime"].event("execution_stopped", reason=reason)
    redactor = STATE["settings"].redactor
    if report.longrepr:
        # Remove sensitive fixture arguments/locator values from ALL pytest reporters.
        if isinstance(report.longrepr, tuple):
            report.longrepr = (*report.longrepr[:2], redactor.clean(report.longrepr[2]))
        else:
            report.longrepr = redactor.clean(str(report.longrepr))
    report.sections = [(name, redactor.clean(body)) for name, body in report.sections]
    if report.when == "call" or report.failed or (report.when == "setup" and report.skipped):
        reason = redactor.clean(str(report.longrepr)) if report.longrepr else ""
        infrastructure = bool(stop_reason(error, item.funcargs.get("browser")))
        status = "blocked" if infrastructure or (report.skipped and "[BLOCKED]" in reason) else report.outcome
        marker = item.get_closest_marker("case")
        row = {"nodeid": item.nodeid, "case_id": marker.args[0], "phase": report.when,
               "status": status, "duration_seconds": round(report.duration, 3), "reason": reason,
               "simulated": bool(item.get_closest_marker("fault_injection")),
               "failure_category": "infrastructure" if infrastructure else None}
        if report.failed and not marker.args[0].startswith("FOLDER-"):
            page = item.funcargs.get("page")
            if page and not page.is_closed():
                name = re.sub(r"[^A-Za-z0-9_.-]", "_", item.nodeid)[:150] + ".png"
                try:
                    # Hide notifications (may contain dev_code), avatar and all entered text.
                    page.add_style_tag(content=".ant-message, [data-agent-secret] {visibility:hidden!important}")
                    page.screenshot(path=str(STATE["run_dir"] / name),
                        mask=[page.locator("input,textarea,[contenteditable=true]"),
                              page.locator('[data-testid="window-layer"]'),
                              page.get_by_role("banner", name="系统状态栏", exact=True),
                              page.get_by_role("main", name="桌面画布", exact=True)])
                    row["screenshot"] = name
                except Exception:
                    row["screenshot"] = "capture_unavailable"
        STATE["results"].append(row)
        (STATE["run_dir"] / "results.partial.json").write_text(
            json.dumps(STATE["results"], ensure_ascii=False, indent=2), encoding="utf-8")
        if item.config.getoption("module") == "message":
            from support.message_report import write_progress
            write_progress(STATE)

def pytest_sessionfinish(session, exitstatus):
    if session.config.getoption("module") == "message":
        from support.message_report import write_report
        write_report(session, exitstatus, STATE)
        return
    if session.config.getoption("module") == "folder":
        from support.folder_report import write_report
        write_report(session, exitstatus, STATE)
        return
    if session.config.getoption("module") == "settings":
        from support.settings_report import write_report
        write_report(session, exitstatus, STATE)
        return
    if session.config.getoption("module") == "feedback":
        from support.feedback_report import write_report
        write_report(session, exitstatus, STATE)
        return
    if session.config.getoption("module") == "organization":
        from support.organization_report import write_report
        write_report(session, exitstatus, STATE)
        return
    directory = STATE["run_dir"]
    rt = STATE["runtime"]
    rows = STATE["results"]
    # Aggregate setup/call/teardown to one terminal outcome per collected test.
    aggregated = []
    for collected in STATE["collected"]:
        phases = [r for r in rows if r["nodeid"] == collected["nodeid"]]
        terminal = next((r for status in ("failed", "blocked", "skipped", "passed") for r in phases if r["status"] == status), None)
        if terminal:
            aggregated.append({**terminal, "duration_seconds": round(sum(r["duration_seconds"] for r in phases), 3)})
    rows = aggregated
    counts = {s: sum(x["status"] == s for x in rows) for s in ("passed", "failed", "blocked", "skipped")}
    coverage = []
    for n in range(1, 25):
        case = f"AUTH-{n:03}"
        parts = [r for r in rows if r["case_id"] == case]
        status = next((s for s in ("failed", "blocked", "skipped", "passed") if any(r["status"] == s for r in parts)), "not_selected")
        if case in EXCLUDED_CASES:
            status = "excluded"
        coverage.append({"case_id": case, "status": status, "executions": len(parts)})
    summary = {**execution_fields(exitstatus, STATE.get("stop_reason")), "environment": STATE["settings"].base_url, "stage": STATE["settings"].stage,
        "counts": counts, "requirements": coverage, "results": rows, "pytest_exit_code": exitstatus,
        "release_gate": "failed" if counts["failed"] or exitstatus not in (0, 5) else "blocked" if counts["blocked"] or counts["skipped"] or not rows or len(rows) != len(STATE["collected"]) else "passed",
        "collected_executions": len(STATE["collected"]), "reported_executions": len(rows),
        "browser": session.config.getoption("browser"),
        "active_case_ids": list(ACTIVE_CASES), "excluded_case_ids": list(EXCLUDED_CASES),
        "verification_code_login": "in_scope; requires delivered code from dev_code or configured IMAP mailbox, otherwise blocked",
        "verification_contacts_configured": sorted(STATE["settings"].verification_contacts),
        "verification_code_sources_configured": {k: v["mode"] for k, v in sorted(STATE["settings"].code_sources.items())},
        "excluded_branches": {},
        "contact_send_rate_limit_seconds": 60,
        "gate_scope": "selected_cases" if session.config.getoption("case_id") else "login_module",
        "configured_password_identifiers": sorted(set("email" if "@" in a.contact else "phone" if a.contact.isdigit() else "administrator" for a in STATE["settings"].accounts)),
        "not_verified": ["Real access-token wall-clock expiry (browser response injection only)", "DB-level absence of nonexistent username registration", "Seeded cross-tenant private row isolation"]}
    if rt:
        for filename,data in (("events.json", rt.events), ("cleanup.json", rt.cleanup)):
            (directory/filename).write_text(STATE["settings"].redactor.clean(json.dumps(data,ensure_ascii=False,indent=2)),encoding="utf-8")
    (directory/"results.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    lines = ["# 登录自动化执行报告", "", f"环境：{summary['environment']}",
             f"登录模块门禁：{summary['release_gate']}（{summary['gate_scope']}）", f"参数化执行结果：{counts}",
             "", "缺少前置条件的 pytest skipped 在本报告中记为 blocked，不计通过。",
             "验证码发送已纳入范围：AUTH-009 登录方式切换与凭证隔离，AUTH-010 手机号发码，AUTH-011 邮箱发码与 60 秒重发限流，AUTH-012 联系方式校验。"
             "验证码登录（AUTH-013～018）也已纳入范围：手机号/邮箱验证码登录、错误验证码、空码与未发送验证码、连续 5 次输错锁定、60 秒重发与一次性使用。"
             "验证码登录需要能读取投递的验证码（接口返回 dev_code，或本地 verification_code_sources 配置的 IMAP 邮箱）；真实短信通道无法读取验证码时，相关用例记为 blocked。",
             "", "| 范围 | 结果 | 执行数 |", "|---|---|---|"]
    lines += [f"| {r['case_id']} | {r['status']} | {r['executions']} |" for r in coverage]
    lines += ["", "## 未通过项", ""]
    for row in rows:
        if row["status"] != "passed":
            lines += [f"### {row['nodeid']}", "", f"状态：{row['status']}", "", "```text", row["reason"], "```", ""]
    lines += ["## 验证边界", "", "密码标识类型：" + str(summary["configured_password_identifiers"]), "账号文件中的角色说明不作为用户名；仅使用其绑定手机号，身份预检通过真实接口读取 user_id 与用户名进行后续比对。", "账号密码以外的 APP 业务操作不属于本轮登录模块。", "AUTH-023 自动刷新触发使用浏览器局部响应注入；服务端刷新与令牌轮换真实执行。", "未验证项：" + "; ".join(summary["not_verified"]), "", "## 数据清理", "", "本模块不创建业务文件或账号；仅建立独立测试会话，退出结果见 cleanup.json。审计记录留存。",
              "失败证据保留在本次运行目录；密码、验证码、Cookie、Token不写入报告，认证 trace/HAR/video关闭。"]
    (directory/"report.md").write_text("\n".join(lines),encoding="utf-8")


def pytest_metadata(metadata):
    for key in list(metadata):
        if key not in ("Python", "Platform", "Packages", "Plugins"):
            metadata.pop(key, None)
