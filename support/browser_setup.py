"""Check the browser once before collecting business tests."""
import json
import subprocess
import sys
from pathlib import Path


def probe(headed=False, channel=None):
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=not headed, channel=channel, timeout=30000)
            browser.close()
        return {"status": "ready"}
    except Exception as exc:
        message = str(exc)
        return {
            "status": "missing" if "Executable doesn't exist" in message else "launch_error",
            "detail": message.splitlines()[0] if message else type(exc).__name__,
        }


def check_browser(env, headed=False, channel=None):
    command = [sys.executable, str(Path(__file__).resolve()), "--probe"]
    if headed:
        command.append("--headed")
    if channel:
        command.append(f"--channel={channel}")
    try:
        result = subprocess.run(command, env=env, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=45)
        if result.returncode:
            return {"status": "launch_error", "detail": "Browser probe process failed"}
        return json.loads(result.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return {"status": "launch_error", "detail": "Browser probe could not complete"}


def ensure_browser(directory, env, headed=False, channel=None):
    state = check_browser(env, headed, channel)
    installed = False
    if state["status"] == "missing" and channel in (None, "chromium"):
        print("BROWSER_SETUP: missing Chromium; installing with this Python environment", flush=True)
        install = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], env=env)
        installed = install.returncode == 0
        if installed:
            state = check_browser(env, headed, channel)
        else:
            state = {"status": "install_error", "detail": "Chromium installation failed"}
    state["installed_by_runner"] = installed
    state["channel"] = channel or "default"
    (directory / "preflight.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    if state["status"] != "ready":
        print("BROWSER_SETUP_ERROR:", state["detail"], flush=True)
        if channel in ("chrome", "msedge"):
            print("Install the selected browser or omit --browser-channel to use Playwright Chromium.", flush=True)
        else:
            print("Repair command: .\\.venv\\Scripts\\python.exe -m playwright install chromium", flush=True)
        print("PREFLIGHT:", directory / "preflight.json", flush=True)
        return False
    print("BROWSER_SETUP: Chromium launch verified", flush=True)
    return True


if __name__ == "__main__":
    channel = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--channel=")), None)
    print(json.dumps(probe(headed="--headed" in sys.argv, channel=channel), ensure_ascii=False))
