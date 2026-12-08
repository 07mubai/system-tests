"""Reuse one verified login per role; open an isolated desktop per test."""
import pytest
from pages.login_page import LoginPage
from pages.settings_page import SettingsPage
from support.execution import close_context

CONTEXT = {"locale": "zh-CN", "timezone_id": "Asia/Shanghai",
           "viewport": {"width": 1440, "height": 900},
           "service_workers": "block", "reduced_motion": "reduce"}


def _accounts(settings):
    accounts = {"admin": settings.permission_cleanup_account(),
                "member": settings.folder_account(0)}
    guest = next((a for a in settings.accounts if "游客" in a.role), None)
    if guest:
        accounts["guest"] = guest
    return accounts


@pytest.fixture(scope="session")
def settings_accounts(browser, runtime, settings):
    if not settings.accounts:
        pytest.skip("[BLOCKED] No dedicated account configured for this URL")
    result = {}
    for role, account in _accounts(settings).items():
        prepared = runtime.prepare_account(account)
        context = browser.new_context(**CONTEXT)
        page = context.new_page()
        page.on("response", runtime.capture_response)
        login = LoginPage(page, runtime).open()
        data = login.assert_login(login.password_login(prepared), prepared, open_app=False)
        result[role] = {"account": prepared, "token": data["access_token"],
                        "state": context.storage_state()}
        close_context(context, runtime)
    return result


@pytest.fixture
def desk(browser, runtime, settings_accounts):
    """Return a factory; every call is a new desktop context with the same identity."""
    contexts = []

    def open_role(role):
        entry = settings_accounts.get(role)
        if entry is None:
            pytest.skip(f"[BLOCKED] 当前环境未配置 {role} 账号")
        context = browser.new_context(storage_state=entry["state"], **CONTEXT)
        contexts.append(context)
        page = context.new_page()
        page.on("response", runtime.capture_response)
        page.goto(runtime.settings.base_url, wait_until="domcontentloaded")
        runtime.event("settings_desktop_opened", role=role)
        return SettingsPage(page, runtime, entry["token"]).wait_desktop()

    yield open_role
    for context in reversed(contexts):
        close_context(context, runtime)
