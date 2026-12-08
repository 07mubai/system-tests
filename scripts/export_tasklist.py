"""Export a complete task list through the installed zleap-task CLI."""
from __future__ import annotations
import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path


def redact_temporary_urls(value):
    if isinstance(value, dict):
        return {key: redact_temporary_urls(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_temporary_urls(item) for item in value]
    if isinstance(value, str) and 'X-Amz-Signature=' in value:
        return value.split('?', 1)[0]
    return value


def run_cli(cli: str, target: str, *args: str):
    proc = subprocess.run([cli, *args, '--target', target], capture_output=True, text=True, encoding='utf-8', timeout=90)
    if proc.returncode:
        raise RuntimeError(f'CLI command failed ({proc.returncode}): {proc.stderr[:800]}')
    return redact_temporary_urls(json.loads(proc.stdout))


def export(cli: str, target: str, list_id: str, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    lists = run_cli(cli, target, 'tasklist', 'list')
    groups = run_cli(cli, target, 'group', 'list', list_id)
    fields = run_cli(cli, target, 'tasklist', 'fields', list_id)
    records, pages, page = [], [], 1
    while True:
        result = run_cli(cli, target, 'api', 'POST', f'/api/v1/bitable/tables/{list_id}/records/query', '--data', json.dumps({'page': page, 'page_size': 200}))
        batch = result.get('list', [])
        pages.append(result)
        records.extend(batch)
        total = int(result['total'])
        if len(records) >= total:
            break
        if not batch:
            raise RuntimeError('Empty page before all tasks were exported')
        page += 1
        if page > 10000:
            raise RuntimeError('Pagination exceeded limit')
    if len({str(r['id']) for r in records}) != total or len(records) != total:
        raise RuntimeError('Export task count does not match reported total')
    stamp = datetime.now().astimezone().isoformat()
    payloads = {'tasklists.json': lists, 'groups.json': groups, 'fields.json': fields,
                'tasks.json': {'target': target, 'list_id': list_id, 'exported_at': stamp, 'total': total, 'list': records},
                'query-pages.json': pages}
    for name, value in payloads.items():
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    names = {str(g['id']): g['name'] for g in groups['list']}
    lines = ['# zleap-os v1.0 全部任务', '', f'- 来源：{target}', f'- 导出时间：{stamp}', f'- 共 {total} 条任务；未按完成状态筛选。', '',
             '| ID | 分组 | 标题 | 状态 | 已完成 |', '|---|---|---|---|---|']
    for r in records:
        d = r['data']
        title = str(d.get('1', '')).replace('|', '\\|').replace('\n', ' ')
        lines.append(f"| {r['id']} | {names.get(str(r.get('group_id')), '未分组')} | {title} | {d.get('4', '')} | {d.get('2', False)} |")
    for r in records:
        d = r['data']
        lines.extend(['', f"## 任务 {r['id']}：{d.get('1', '')}", '', f"分组：{names.get(str(r.get('group_id')), '未分组')}；负责人ID：{d.get('3', [])}", '', str(d.get('88', '（无描述）'))])
    (output / 'tasks.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'output': str(output.resolve()), 'total': total, 'pages': len(pages)}, ensure_ascii=False))
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', default=str(Path.home() / 'bin/zleap-task.exe'))
    parser.add_argument('--target', default='https://beta.zexrtq.com')
    parser.add_argument('--list-id', default='1')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    export(args.cli, args.target, args.list_id, args.output)
