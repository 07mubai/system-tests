"""Prepare explicitly required applications through the public installation API."""
import time
from urllib.parse import urlencode


def _opens(handler, extension):
    return 'open' in (handler.get('roles') or []) and extension in [
        value.lower().lstrip('.') for value in (handler.get('extensions') or [])
    ]


def ensure_open_handler(case_data, app_key, extension):
    """Install a missing prerequisite once and verify its real registered handler.

    The app remains an account prerequisite. Per-case business files are cleaned
    separately, and existing installations are reused without updating them.
    """
    d = case_data
    extension = extension.lower().lstrip('.')
    installed = d.api.ok('GET', '/apps/installed?space_id=0')
    app = next((row for row in installed if row.get('app_key') == app_key), None)
    created = app is None
    if created:
        matches = []
        page = 1
        while True:
            query = urlencode({'keyword': app_key, 'page': page, 'page_size': 100})
            catalog = d.api.ok('GET', '/apps?' + query)
            rows = catalog['items']
            matches.extend(row for row in rows if row.get('app_key') == app_key)
            if not rows or page * 100 >= int(catalog['total']):
                break
            page += 1
        assert len(matches) == 1, f'[PRECONDITION] Expected one installable catalog app: {app_key}'
        app = matches[0]
        assert app.get('runtime_available'), f'[PRECONDITION] App runtime unavailable: {app_key}'
        detail = d.api.ok('GET', '/apps/' + str(app['id']))
        manifest = detail.get('manifest_cache') or {}
        declared = manifest.get('fileHandlers')
        runtime_ui = (manifest.get('runtime') or {}).get('ui') or {}
        registry_manifest = (manifest.get('schema') == 'zleap.app/2'
                             and runtime_ui.get('type') == 'builtin'
                             and runtime_ui.get('registry_ref'))
        # Schema v2 builtin apps delegate handlers to the runtime registry.
        # The installed handler endpoint below remains the acceptance check.
        if declared is not None or not registry_manifest:
            assert any(_opens(h, extension) for h in (declared or [])), \
                f'[PRECONDITION] Catalog app does not declare {extension} open support: {app_key}'
        else:
            d.note('app_handler_runtime_registry', app_key=app_key,
                   schema=manifest['schema'], registry_ref=runtime_ui['registry_ref'])
        d.note('app_prerequisite_install_requested', app_key=app_key, app_id=str(app['id']), space_id=0)
        installation = d.api.ok('POST', f"/apps/{app['id']}/install", {'app_id': str(app['id']), 'space_id': 0})
        d.note('app_prerequisite_installed', app_key=app_key, app_id=str(app['id']),
               installation_id=str(installation['id']), retained_as='test_account_prerequisite')

    deadline = time.monotonic() + 15
    while True:
        installed = d.api.ok('GET', '/apps/installed?space_id=0')
        installed_app = next((row for row in installed if row.get('app_key') == app_key), None)
        handlers = d.api.ok('GET', '/apps/file-handlers?space_id=0')
        candidates = [h for h in handlers if h.get('app_key') == app_key and _opens(h, extension)]
        if installed_app and candidates:
            break
        if time.monotonic() >= deadline:
            d.note('app_prerequisite_registration_failed', app_key=app_key,
                   installed=installed_app is not None, handlers=handlers)
            raise AssertionError(f'[PRODUCT] Installed prerequisite has no registered {extension} open handler: {app_key}')
        time.sleep(0.5)
    assert installed_app.get('runtime_available'), f'[PRECONDITION] Installed runtime unavailable: {app_key}'
    handler = candidates[0]
    d.note('app_prerequisite_ready', app_key=app_key, app_id=str(handler['app_id']),
           handler_id=handler['handler_id'], installed_this_run=created,
           retained_as='test_account_prerequisite')
    return handler
