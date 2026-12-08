"""Build the reviewed November 19 aggregation without rewriting source run evidence."""
import html
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = 'FOLDER-20261118-acceptance'
GROUP_RUN = 'FOLDER-20261119-groups5'
LOCAL_RUN = 'FOLDER-20261119-groups-local2'
DISPOSITION = 'FOLDER-group-disposition-20261119-105102-440102'
OUTPUT = 'FOLDER-20261119-acceptance'


def read_run(run):
    return json.loads((ROOT / 'runs' / run / 'results.json').read_text(encoding='utf8'))



def render_html(report):
    def esc(value):
        return html.escape(str(value), quote=True)
    stats = report['counts']
    table = ''.join('<tr><td>' + esc(row['case_id']) + '</td><td class="' + esc(row['status']) + '">' + esc(row['status']) + '</td><td>' + esc(row['source_run']) + '</td><td><code>' + esc(row['nodeid']) + '</code></td></tr>' for row in report['results'])
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>文件夹 APP 验收汇总</title>'
            '<style>body{max-width:1400px;margin:36px auto;padding:0 24px;font:15px/1.7 system-ui;color:#243044}h1{font-size:28px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{border:1px solid #dce1e8;padding:8px;text-align:left}th{background:#f0f3f8}code{overflow-wrap:anywhere}.passed{color:#12724b}.failed{color:#bd2424}.blocked{color:#966000}.count{font-size:20px;font-weight:600}a{color:#175dcc}</style>'
            '<h1>文件夹 APP 验收汇总 · 2026-11-19</h1><p>测试环境：os-beta.zleap.com · 发版前</p>'
            '<p class="count">验收不通过：44 项 · ' + esc(stats['passed']) + ' 通过 · ' + esc(stats['failed']) + ' 失败 · ' + esc(stats['blocked']) + ' 阻塞</p>'
            '<p>按 31 个功能组归并：25 通过、4 失败、2 阻塞。历史全量、RSS 复跑与本次组分享/本地选择器定向验证汇总；并非今日全量重跑。原始证据不改写。</p>'
            '<p>本次消息组与项目组分享通过。Agent 身份及本地目录真实授权读取仍阻塞。项目通过 API 创建、成员通过 UI 邀请；组分享仅覆盖只读权限，组外账号来自另一企业。</p>'
            '<p>成功数据和 12 份脚本故障/探查账本对应数据已清理，另清理 1 个残留组；4 项历史失败复现数据继续保留。普通账号执行分享，权限账号仅用于被拒绝后的登记测试组清理。</p>'
            '<p><a href="../../docs/latest-folder-acceptance.md">验收说明</a> · <a href="../../docs/folder-automation-coverage.md">覆盖边界</a> · <a href="../' + GROUP_RUN + '/report.html">组分享原始报告</a> · <a href="../' + DISPOSITION + '/disposition.json">清理账本</a> · <a href="results.json">完整 JSON</a></p>'
            '<table><thead><tr><th>用例</th><th>结果</th><th>来源轮次</th><th>执行函数</th></tr></thead><tbody>' + table + '</tbody></table></html>')


def main():
    previous = read_run(PREVIOUS)
    rows = [r for r in previous['results'] if r['case_id'] not in ('FOLDER-021', 'FOLDER-026')]
    for run, case in [(GROUP_RUN, 'FOLDER-021'), (LOCAL_RUN, 'FOLDER-026')]:
        current = read_run(run)
        assert current['environment'] == previous['environment']
        rows += [{**r, 'source_run': run} for r in current['results'] if r['case_id'] == case]
    rows.sort(key=lambda r: (r['case_id'], r['nodeid']))
    assert len({r['nodeid'] for r in rows}) == len(rows) == 44
    counts = {s: sum(r['status'] == s for r in rows) for s in ('passed', 'failed', 'blocked', 'skipped')}
    assert counts == dict(passed=38, failed=4, blocked=2, skipped=0)
    requirements = []
    for n in range(1, 32):
        case = f'FOLDER-{n:03}'
        parts = [r for r in rows if r['case_id'] == case]
        status = next(s for s in ('failed', 'blocked', 'skipped', 'passed') if any(r['status'] == s for r in parts))
        requirements.append(dict(case_id=case, status=status, executions=len(parts)))
    group_counts = dict(Counter(r['status'] for r in requirements))
    assert group_counts == dict(passed=25, failed=4, blocked=2)
    disposition = ROOT / 'runs' / DISPOSITION / 'disposition.json'
    cleanup = json.loads(disposition.read_text(encoding='utf8'))
    assert len(cleanup['cases']) == 12 and all(r['status'] == 'deleted_and_verified' for r in cleanup['cases'])
    assert all(r['status'] == 'deleted_and_verified' for r in cleanup['orphan_groups'])
    assert not cleanup['session_cleanup_issues']
    current_cleanup = json.loads((ROOT / 'runs' / GROUP_RUN / 'cleanup.json').read_text(encoding='utf8'))
    assert len([r for r in current_cleanup if r['resource'] == 'folder_business_data']) == 2
    assert all(r['status'] in ('deleted_and_purged', 'revoked_and_verified') for r in current_cleanup)
    report = {**previous, 'date': '2026-11-19', 'release_gate': 'failed',
        'aggregation': '2026-11-18 full run + RSS correction, with FOLDER-021 replaced by the November 19 message/project/Agent branches and FOLDER-026 replaced by the native picker probe. This is not a fresh full-system or full-folder rerun.',
        'sources': list(dict.fromkeys(previous['sources'] + [GROUP_RUN, LOCAL_RUN])),
        'counts': counts, 'function_group_counts': group_counts, 'requirements': requirements, 'results': rows,
        'group_fixture_disposition': str(disposition.relative_to(ROOT)),
        'account_scope': {'historical_full_run': 'Enterprise administrator/leader accounts; historical results were not rerun under ordinary accounts.',
            'group_rerun': 'Ordinary owner and receiver in one enterprise; nonmember in another enterprise.',
            'permission_account': 'Used only for deleting registered test groups after the ordinary owner receives 40300.'},
        'coverage_limits': {'FOLDER-021': 'Message group creation uses UI. Project fixture is created through API with manual Git setup; project member invitation uses UI. File/folder read-only grants, receiver UI/content read, nonmember denial, write denial and revocation passed. Agent identity, same-enterprise nonmember, group rw/rwx and project UI creation remain uncovered.',
            'FOLDER-026': 'Real showDirectoryPicker triggers CDP fileChooserOpened without backendNodeId. Interception cancels the native chooser, so directory authorization, hierarchy and content reading remain unverified. No mock or manual-assisted mode is implemented.'}}
    out = ROOT / 'runs' / OUTPUT
    out.mkdir(exist_ok=False)
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    lines = ['# 文件夹 APP 汇总验收报告（2026-11-19）', '',
        '环境：https://os-beta.zleap.com/；发版前。', '',
        '**验收不通过：44 个执行项，38 通过、4 失败、2 阻塞。31 个功能组：25 通过、4 失败、2 阻塞。**', '',
        '这是历史全量与定向复跑汇总，不表示 11 月 19 日重新执行了全部用例。每条结果保留 source_run，原报告与证据不改写。', '',
        '本次两类组分享通过；Agent 接收方仍阻塞。本地目录真实选择器已触发，目录授权和内容读取仍阻塞。4 项历史失败继续保留，详见 docs/latest-folder-acceptance.md。', '',
        '普通账号执行分享测试；仅删除登记测试组遇到权限拒绝时使用权限账号。成功用例已清理，12 份脚本故障/探查数据账本与一个残留组已按 ID 清理核验。', '',
        '| 功能组 | 状态 | 执行数 |', '|---|---|---|']
    lines += [f"| {r['case_id']} | {r['status']} | {r['executions']} |" for r in requirements]
    lines += ['', '## 执行明细与来源', '', '| 用例 | 结果 | 来源 | 执行函数 |', '|---|---|---|---|']
    lines += [f"| {r['case_id']} | {r['status']} | {r['source_run']} | `{r['nodeid']}` |" for r in rows]
    lines += ['', '## 证据', '', f'- 两类组分享原始报告：../{GROUP_RUN}/report.html。',
              f'- 本地选择器证据：../{LOCAL_RUN}/tests_folder_test_folder_entries.py__test_real_local_directory_picker_chromium_/data.json。',
              f'- 定向清理账本：../{DISPOSITION}/disposition.json。',
              '- 完整覆盖边界：../../docs/folder-automation-coverage.md。',
              '- 历史失败及保留对象：../../docs/latest-folder-acceptance.md。']
    (out / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    (out / 'report.html').write_text(render_html(report), encoding='utf8')
    print(out)
    print(counts)


if __name__ == '__main__':
    main()
