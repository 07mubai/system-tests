"""Explicit environment selection and a blocking release gate."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime
from types import SimpleNamespace
from support.settings import Settings, load_environments
from support.browser_setup import ensure_browser

ROOT = Path(__file__).resolve().parent


def run_pytest(command, env, directory):
    """Let pytest finish its interrupt report before returning to the terminal."""
    process = subprocess.Popen(command, cwd=ROOT, env=env)
    try:
        return process.wait()
    except KeyboardInterrupt:
        print("\nTEST_RUN_INTERRUPTED: waiting for pytest cleanup/report (up to 20 seconds)", flush=True)
        # The child shares the console and receives the same Ctrl+C event.
        try:
            process.wait(timeout=20)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        (directory / "interruption.json").write_text(json.dumps({
            "execution_status": "interrupted", "release_gate": "failed",
            "child_exit_code": process.returncode,
            "cleanup": "Check cleanup.json and per-case data.json; interrupted cleanup may be incomplete.",
        }, indent=2), encoding="utf-8")
        print("Interrupted run evidence:", directory, flush=True)
        return 2

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--module", choices=["auth", "folder", "message", "settings", "feedback", "organization"], default="auth")
    p.add_argument("--stage", choices=["pre_release", "post_release"], default="pre_release")
    p.add_argument("--target-url")
    p.add_argument("--headless", action="store_true", help="Default execution mode")
    p.add_argument("--browser-channel", choices=["chromium", "chrome", "msedge"],
                   help="Optional Playwright Chromium channel (Chrome/Edge must already be installed)")
    p.add_argument("--headed", action="store_true", help="Show browser when Windows supports it")
    p.add_argument("--case-id", action="append", default=[])
    p.add_argument("--run-name")
    p.add_argument("--collect-only", action="store_true", help="List selected tests without logging in or creating data")
    p.add_argument("--check-config", action="store_true", help="Check URL/account mapping offline without launching a browser")
    a = p.parse_args()
    if a.module == "feedback" and a.stage != "pre_release":
        p.error("用户反馈模块只支持发版前测试环境")
    if a.stage == "post_release" and not a.target_url:
        p.error("正式环境每轮必须通过 --target-url 明确选择，不能复用上次选择")
    try:
        target_url = a.target_url or load_environments()["pre_release"]
        options = {"target_url": target_url, "stage": a.stage,
                   "production_selected": a.stage == "post_release"}
        settings = Settings(SimpleNamespace(getoption=lambda name: options[name]))
    except (ValueError, OSError) as error:
        print("CONFIG_ERROR:", str(error), flush=True)
        return 3
    if a.check_config:
        print("TARGET:", settings.base_url)
        print("STAGE:", settings.stage)
        print("ACCOUNT_SOURCE:", "URL profile" if settings.profile_selected else "legacy test configuration")
        print("CONFIGURED_ACCOUNTS:", len(settings.accounts))
        print("ORDINARY_MEMBERS:", len(settings.ordinary_accounts))
        print("ENTERPRISE_SCOPE:", settings.enterprise_scope)
        print("GUESTS:", sum("游客" in account.role for account in settings.accounts))
        print("No login, browser launch or remote writes performed.")
    if not settings.accounts and not a.collect_only:
        print("CONFIG_ERROR: No accounts configured for this URL; fill config/settings.local.json (see docs/environment-accounts.md)")
        return 3
    if a.check_config:
        return 0
    directory = ROOT / "runs" / (a.run_name or datetime.now().strftime(a.module.upper() + "-%Y%m%d-%H%M%S"))
    if directory.exists():
        p.error("Run directory already exists; choose a new run name to preserve evidence")
    directory.mkdir(parents=True)
    command = [sys.executable, "-m", "pytest", "tests/" + a.module, "--browser", "chromium", "--stage", a.stage,
               "--module", a.module, "--target-url", target_url, "--run-dir", str(directory),
               "--html", str(directory / "report.html"), "--self-contained-html", "-v"]
    if a.collect_only:command.append("--collect-only")
    if a.headed:command.append("--headed")
    if a.browser_channel:command += ["--browser-channel", a.browser_channel]
    if a.stage == "post_release":command.append("--production-selected")
    for case in a.case_id:command += ["--case-id", case]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
    if not a.collect_only and not ensure_browser(directory, env, headed=a.headed, channel=a.browser_channel):
        print("RELEASE_GATE: blocked (browser environment unavailable)")
        return 3
    rc = run_pytest(command, env, directory)
    result_file = directory / "results.json"
    if not result_file.exists():
        return rc or 2
    summary = json.loads(result_file.read_text(encoding="utf-8"))
    print("REPORT:", directory / "report.md")
    print("RELEASE_GATE:", summary["release_gate"])
    return rc if a.collect_only else rc or (3 if summary["release_gate"] != "passed" else 0)

if __name__ == "__main__":
    sys.exit(main())
