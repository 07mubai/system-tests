"""Dispose only reviewed 2026-11-18 script-failure fixtures; preserve original ledgers.

Default is read-only inventory. --apply performs ID-scoped cleanup after validating
all live resources against the original case root and dedicated account owners.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright
from support.settings import Settings
from support.runtime import Runtime
from support.folder import FolderAPI, CaseData

# Reviewed failures caused by the test script, plus one incomplete old cleanup.
# Product failures (knowledge synchronization, shared trash semantics, and external
# RSS timeouts) are deliberately absent from this fixed allowlist.
REVIEWED = set(map(str, [
    13475, 13493, 13529, 13530, 13531, 13532, 13539, 13543, 13544,
    *range(13545, 13555), 13562, 13577, 13449, 13450, 13451, 13452,
    13464, 13465, 13467, 13511, 13512, 13514,
]))

class Config:
    def getoption(self, key):
        return {'target_url': 'https://os-beta.zleap.com/', 'stage': 'pre_release'}.get(key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    ledgers = {}
    for path in (ROOT / 'runs').glob('FOLDER-*/**/data.json'):
        obj = json.loads(path.read_text(encoding='utf-8'))
        sid = str(obj['root_id'])
        if sid in REVIEWED:
            assert sid not in ledgers, f'Duplicate historical ledger {sid}'
            assert obj['root_name'].startswith('QA1118'), f'Unexpected root name {sid}'
            assert not obj.get('task_ids') and not obj.get('connector_ids'), f'Unexpected async dependency {sid}'
            ledgers[sid] = (path, obj)
    assert set(ledgers) == REVIEWED, 'Reviewed ledger missing; no cleanup performed'
    output = ROOT / 'runs' / ('FOLDER-history-disposition-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    output.mkdir()
    settings = Settings(Config())
    state = {'environment': settings.base_url, 'mode': 'apply' if args.apply else 'read_only',
             'reason': 'Reviewed script failures corrected and reverified; product failure fixtures retained',
             'original_ledgers_modified': False, 'roots': [], 'session_cleanup': []}

    def save():
        (output / 'disposition.json').write_text(settings.redactor.clean(json.dumps(state, ensure_ascii=False, indent=2)), encoding='utf-8')

    with sync_playwright() as playwright:
        request = playwright.request.new_context()
        runtime = Runtime(settings, request)
        try:
            accounts = settings.accounts[:2]
            apis = {}
            for account in accounts:
                runtime.prepare_account(account)
                apis[account.user_id] = FolderAPI(runtime, runtime.sessions[-1]['access_token'])
            primary = apis[accounts[0].user_id]
            plans = []
            # Preflight every allowlisted root before any deletion.
            for sid, (source, obj) in ledgers.items():
                spaces = list(map(str, obj['space_ids']))
                files = list(map(str, obj['production_ids']))
                owners = {}
                checked = set()

                def inspect_space(space_id, expected_parent=None):
                    if space_id in checked:
                        return
                    checked.add(space_id)
                    response = primary.call('GET', f'/spaces/{space_id}')
                    if not response.ok:
                        assert response.code in (40400, 40401), f'Unexpected space read {space_id}: {response}'
                        return
                    detail = response.data
                    if space_id == sid:
                        assert detail['name'] == obj['root_name'], f'Historical root name changed {sid}'
                    else:
                        assert str(detail['parent_id']) in spaces, f'Space escaped reviewed root {space_id}'
                        if expected_parent:
                            assert str(detail['parent_id']) == expected_parent
                    owner = str(detail['owner_id'])
                    assert owner in apis, f'Unexpected space owner {space_id}'
                    owners[space_id] = apis[owner]
                    children = primary.folders(space_id)
                    productions = primary.files(space_id)
                    assert len(children) < 100 and len(productions) < 100, 'Bounded inventory truncated; stop'
                    for file in productions:
                        pid = str(file['production_id'])
                        if pid not in files:
                            files.append(pid)
                    for child in children:
                        child_id = str(child['id'])
                        assert str(child['parent_id']) == space_id
                        if child_id not in spaces:
                            spaces.append(child_id)
                        inspect_space(child_id, space_id)

                for space_id in list(spaces):
                    inspect_space(space_id)
                for pid in files:
                    response = primary.call('GET', f'/productions/{pid}')
                    if not response.ok:
                        assert response.code in (40400, 40401), f'Unexpected file read {pid}: {response}'
                        continue
                    detail = response.data
                    assert str(detail['space_id']) in spaces, f'File escaped reviewed root {pid}'
                    # Production detail exposes producer identity, not owner_id;
                    # deletion authority follows its verified containing space.
                    parent = str(detail['space_id'])
                    assert parent in owners, f'Live file has no verified containing space {pid}'
                    owners[pid] = owners[parent]
                # Prior rw cleanup failed before deleting a receiver-created child.
                if sid == '13514':
                    owners['13515'] = apis[accounts[1].user_id]
                row = {'root_id': sid, 'root_name': obj['root_name'], 'source_ledger': str(source.relative_to(ROOT)),
                       'space_ids': spaces, 'production_ids': files, 'status': 'preflight_verified'}
                state['roots'].append(row)
                plans.append((obj, spaces, files, owners, row))
            save()
            if args.apply:
                for obj, spaces, files, owners, row in plans:
                    directory = output / obj['root_id']
                    directory.mkdir()
                    runtime.case = 'history_cleanup:' + obj['root_id']
                    data = CaseData(primary, obj['root_id'], obj['root_name'], directory)
                    data.spaces, data.productions, data.owners = spaces, files, owners
                    try:
                        data.cleanup(False)
                        for path in [f'/spaces/{x}' for x in spaces] + [f'/productions/{x}' for x in files]:
                            check = primary.call('GET', path)
                            assert not check.ok and check.code in (40400, 40401), f'Resource still readable: {path}: {check}'
                        row['status'] = 'deleted_purged_and_read_verified'
                    except Exception as exc:
                        row['status'] = 'cleanup_failed'
                        row['error'] = str(exc)
                    save()
                    print(obj['root_id'], row['status'], flush=True)
        finally:
            state['session_cleanup'] = runtime.cleanup_since(0)
            state['cleanup_records'] = runtime.cleanup
            save()
            request.dispose()
    counts = {}
    for row in state['roots']:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    (output / 'README.md').write_text(
        '# 历史测试数据定向处置\n\n'
        '环境：os-beta.zleap.com。仅处理固定清单中的脚本失败遗留及一次未完成清理；原历史结果和账本不修改。\n\n'
        f'执行模式：{state["mode"]}；结果：{counts}。\n\n'
        '知识库失败、共享回收站需求差异、RSS外部超时的复现数据继续保留。完整ID与验证结果见 disposition.json。\n', encoding='utf-8')
    print('DISPOSITION:', output)
    return 1 if state['session_cleanup'] or any(r['status'] == 'cleanup_failed' for r in state['roots']) else 0


if __name__ == '__main__':
    raise SystemExit(main())
