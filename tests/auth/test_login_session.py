"""Session journeys plus explicitly labelled browser fault injection."""
import json
import uuid
from urllib.parse import urlsplit
import pytest
from playwright.sync_api import expect
from pages.login_page import FILES_SEARCH_BOX, PASSWORD_PATH
from support.auth_api import result, require_success, require_denied

pytestmark = [pytest.mark.auth, pytest.mark.pre_release, pytest.mark.post_release, pytest.mark.serial]

def assert_current_identity(login, account, open_app=True):
    cookies = {c['name']: c['value'] for c in login.page.context.cookies()}
    assert cookies.get('zleap_access') and cookies.get('zleap_refresh'), 'Session cookies are missing'
    me = require_success(login.runtime.api.me(cookies['zleap_access']), 'persisted session identity')
    assert str(me.get('user_id')) == account.user_id, 'Persisted session has another identity'
    assert str(me.get('home_space_id')) == account.home_space_id, 'Personal space changed across pages'
    if open_app:
        login.open_builtin_app()

@pytest.mark.case('AUTH-019')
def test_refresh_and_new_tab_keep_identity(login, account, new_login):
    res = login.password_login(account)
    login.assert_login(res, account)
    login.page.reload(wait_until='domcontentloaded')
    expect(login.page.get_by_role('button', name='文件夹', exact=True)).to_be_visible(timeout=30000)
    assert_current_identity(login, account)
    other = new_login()
    assert_current_identity(other, account)

@pytest.mark.case('AUTH-020')
def test_logout_revokes_session_and_syncs_tabs(login, account, new_login, runtime):
    data = login.assert_login(login.password_login(account), account)
    other = new_login()
    assert_current_identity(other, account)
    login.logout(account)
    require_denied(runtime.api.me(data['access_token']))
    require_denied(runtime.api.call('POST', '/auth/refresh', body={'refresh_token': data['refresh_token']}))
    expect(other.contact).to_be_visible(timeout=30000)
    other.assert_unauthenticated()
    runtime.event('logout_verified', server_revocation=True, cross_tab=True)

@pytest.mark.case('AUTH-021')
def test_anonymous_desktop_and_business_apis_are_protected(login, account, runtime):
    login.assert_unauthenticated()
    expect(login.page.get_by_role('navigation', name='应用 Dock', exact=True)).to_have_count(0)
    expect(login.page.get_by_role('textbox', name=FILES_SEARCH_BOX)).to_have_count(0)
    for path in ('/auth/me', '/spaces', '/productions', '/spaces/' + account.home_space_id + '/refs'):
        require_denied(runtime.api.call('GET', path))
    runtime.event('anonymous_access_denied', protected_routes=4)

@pytest.mark.case('AUTH-022')
def test_switch_accounts_resets_identity_and_space(login, account, second_account, runtime):
    assert account.user_id != second_account.user_id, 'Configured test accounts must be distinct'
    login.assert_login(login.password_login(account), account)
    first_space_url = urlsplit(login.last_app_url).path
    assert account.home_space_id in first_space_url, 'Files did not load account A personal space'
    login.logout(account)
    expect(login.page.get_by_test_id('window-layer').get_by_role('textbox', name=FILES_SEARCH_BOX)).to_have_count(0)
    login.assert_login(login.password_login(second_account), second_account)
    second_space_url = urlsplit(login.last_app_url).path
    assert second_account.home_space_id in second_space_url, 'Files retained another account space'
    assert second_space_url != first_space_url, 'Personal space APP request was reused across accounts'
    assert_current_identity(login, second_account, open_app=False)
    runtime.event('account_switch_verified', source=account.alias, target=second_account.alias,
                  identity_reset=True, personal_space_request_reset=True,
                  note='No seeded private content: cross-tenant row-level data isolation is outside this login case')

@pytest.mark.case('AUTH-023')
def test_real_refresh_rotation_and_replay_denied(login, account, runtime):
    old = login.assert_login(login.password_login(account), account, open_app=False)
    new = require_success(runtime.api.call('POST', '/auth/refresh', body={'refresh_token': old['refresh_token']}), 'real refresh rotation')
    runtime.remember(new)
    assert new.get('access_token') and new.get('refresh_token'), 'Refresh response omitted token pair'
    assert new['refresh_token'] != old['refresh_token'], 'Refresh token was not rotated'
    me = require_success(runtime.api.me(new['access_token']), 'rotated session')
    assert str(me.get('user_id')) == account.user_id, 'Refresh changed subject'
    require_denied(runtime.api.call('POST', '/auth/refresh', body={'refresh_token': old['refresh_token']}))
    require_success(runtime.api.me(new['access_token']), 'replay denial must not invalidate new session')
    runtime.event('refresh_rotation_verified', transport='supplementary_api', real_access_expiry_waited=False)

@pytest.mark.case('AUTH-023')
@pytest.mark.fault_injection
@pytest.mark.parametrize('valid_refresh', [True, False], ids=['refresh_recovers', 'invalid_refresh_returns_login'])
def test_browser_handles_expired_access(login, account, runtime, valid_refresh):
    login.assert_login(login.password_login(account), account, open_app=False)
    if not valid_refresh:
        login.page.context.add_cookies([{'name': 'zleap_refresh', 'value': 'qa-invalid-' + uuid.uuid4().hex,
                                        'url': runtime.settings.base_url, 'secure': True, 'sameSite': 'Lax'}])
    triggered, refreshes = [], []
    def expire_once(route):
        if not triggered:
            triggered.append(True)
            route.fulfill(status=401, content_type='application/json', body=json.dumps({'code':40100,'message':'QA simulated expired access','data':None}))
        else:
            route.continue_()
    login.page.route('**/api/v1/auth/me', expire_once)
    login.page.on('request', lambda r: refreshes.append(1) if r.url.endswith('/api/v1/auth/refresh') else None)
    with login.page.expect_response(lambda r:r.url.endswith('/api/v1/auth/refresh'), timeout=30000) as response:
        login.page.reload(wait_until='domcontentloaded')
    if valid_refresh:
        data = require_success(result(response.value), 'browser-triggered real refresh')
        runtime.remember(data)
        expect(login.page.get_by_role('button', name='文件夹', exact=True)).to_be_visible(timeout=30000)
        assert_current_identity(login, account)
    else:
        require_denied(result(response.value))
        expect(login.contact).to_be_visible(timeout=30000)
        login.assert_unauthenticated()
    login.page.evaluate('() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')
    assert len(refreshes) == 1, 'A single expiry produced a refresh retry loop'
    runtime.event('browser_expiry_handling_verified', access_expiry='browser_response_injection', refresh='real_server', recovered=valid_refresh)

@pytest.mark.case('AUTH-024')
@pytest.mark.fault_injection
@pytest.mark.parametrize('failure', ['network', 'business'])
def test_network_and_business_failures_are_recoverable(login, failure, runtime):
    path = PASSWORD_PATH
    hits = []
    def fail(route):
        hits.append(1)
        if failure == 'network':route.abort('failed')
        else:route.fulfill(status=200, content_type='application/json', body=json.dumps({'code':40000,'message':'QA simulated service rejection','data':None}))
    login.page.route('**' + path, fail)
    login.contact.fill('qa-browser-simulation')
    login.password.fill('synthetic-only')
    button = login.submit
    button.click()
    expect(login.alert.last).to_be_visible()
    expect(button).to_be_enabled()
    assert len(hits) == 1, 'Operation retried unexpectedly'
    login.assert_unauthenticated()
    runtime.event('browser_failure_recovery_verified', operation='password', failure=failure, server_failure_injected=False)
