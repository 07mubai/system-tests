"""Folder reports retain per-case outcome and explicit branch coverage limits."""
from support.execution import execution_fields
from support.environment_scope import describe
import json
from pathlib import Path
from support.folder_scope import ACTIVE_CASES, EXCLUDED_CASES, MANUAL_CASES

def write_plan(state):
    settings = state['settings']
    plan = {'module': 'folder', 'environment': settings.base_url, 'stage': settings.stage,
            **describe(settings), 'not_applicable': state.get('environment_exclusions', []),
            'excluded_case_ids': EXCLUDED_CASES, 'manual_case_ids': MANUAL_CASES,
            'executions': len(state['collected']), 'tests': state['collected']}
    (state['run_dir']/'test-plan.json').write_text(
        settings.redactor.clean(json.dumps(plan, ensure_ascii=False, indent=2)), encoding='utf-8')
    lines = ['# 文件夹 App 本轮执行清单', '', f"环境：{settings.base_url}",
             f"企业范围：{settings.enterprise_scope}；普通成员账号：{len(settings.ordinary_accounts)}。", '',
             '同企业共享、权限与所有权移交需要两个独立普通成员；单企业不代表只有一个账号。',
             'eligible 仅表示满足账号数量条件；实际登录、应用和计算节点仍需运行时验证。',
             '账号不足的分支在登录和创建测试数据前记为 blocked；不适用分支不执行、不计通过。', '',
             '|功能编号|测试节点|账号前提|原因|', '|---|---|---|---|']
    lines += [f"|{x['case_id']}|`{x['nodeid']}`|{x['prerequisite_status']}|{x['prerequisite_reason'] or '—'}|"
              for x in state['collected']]
    lines += ['', '## 环境不适用分支', '']
    lines += [f"- {x['case_id']}：`{x['nodeid']}`；{x['reason']}" for x in plan['not_applicable']] or ['无。']
    lines += ['', '## 用户确认的范围排除', '',
              'FOLDER-021 暂不纳入自动化；FOLDER-026 为手工校验。两者均不计为自动化通过或阻塞。']
    (state['run_dir']/'test-plan.md').write_text(settings.redactor.clean('\n'.join(lines)), encoding='utf-8')


def write_report(session,exitstatus,state):
    directory=state['run_dir'];rt=state['runtime'];redactor=state['settings'].redactor
    collect_only=session.config.getoption('collectonly',default=False)
    rows=[]
    for test in state['collected']:
        phases=[r for r in state['results'] if r['nodeid']==test['nodeid']]
        terminal=next((r for s in ('failed','blocked','skipped','passed') for r in phases if r['status']==s),None)
        if terminal:rows.append({**terminal,'duration_seconds':round(sum(r['duration_seconds'] for r in phases),3)})
        else:rows.append({**test,'status':'not_executed','duration_seconds':0,
                          'reason':'仅收集，未执行业务测试' if collect_only else '本测试节点未产生执行结果'})
    counts={s:sum(r['status']==s for r in rows) for s in ('passed','failed','blocked','skipped','not_executed')}
    requirements=[]
    for case in ACTIVE_CASES:
        parts=[r for r in rows if r['case_id']==case]
        status=next((s for s in ('failed','blocked','skipped','passed') if any(r['status']==s for r in parts)),'not_executed')
        if status=='passed' and any(r['status']=='not_executed' for r in parts):status='not_executed'
        if not parts and any(r['case_id']==case for r in state.get('environment_exclusions',[])):status='not_applicable'
        requirements.append({'case_id':case,'status':status,'executions':len(parts)})
    gate='not_evaluated' if collect_only else 'failed' if counts['failed'] or exitstatus not in (0,5) else 'blocked' if counts['blocked'] or counts['skipped'] or counts['not_executed'] or not rows else 'passed'
    selected=bool(session.config.getoption('case_id'))
    if not selected and any(r['status']=='not_executed' for r in requirements) and gate=='passed':gate='blocked'
    fields=execution_fields(exitstatus,state.get('stop_reason'))
    if collect_only:fields.update(execution_status='collected_only',run_complete=False)
    summary={**fields,'environment':state['settings'].base_url,'stage':state['settings'].stage,'module':'folder',**describe(state['settings']),'not_applicable':state.get('environment_exclusions',[]),'counts':counts,'release_gate':gate,'gate_scope':'selected_cases' if selected else 'implemented_folder_cases','requirements':requirements,'excluded_case_ids':EXCLUDED_CASES,'manual_case_ids':MANUAL_CASES,'results':rows,'collected_executions':len(state['collected']),'reported_executions':sum(r['status']!='not_executed' for r in rows),'pytest_exit_code':exitstatus,'verification_code_login':'excluded_by_user','coverage_note':'A passed test confirms only its named assertions. See docs/folder-automation-coverage.md for remaining scope branches.'}
    for filename,data in [('results.json',summary),('events.json',rt.events if rt else []),('cleanup.json',rt.cleanup if rt else [])]:
        (directory/filename).write_text(redactor.clean(json.dumps(data,ensure_ascii=False,indent=2)),encoding='utf-8')
    lines=['# 文件夹 APP 自动化执行报告','',f"环境：{summary['environment']}",f'门禁：{gate}',f"执行状态：{summary['execution_status']}",f"停止原因：{summary['execution_stop_reason'] or '无'}",f'执行结果：{counts}','','失败保持 failed；前置条件不足记 blocked。通过只代表用例实际断言的分支，完整范围与未自动化分支见 docs/folder-automation-coverage.md。','','|功能组|结果|执行数|','|---|---|---|']
    lines += [f"|{r['case_id']}|{r['status']}|{r['executions']}|" for r in requirements]
    lines += ['', f"企业范围：{summary['enterprise_scope']}；普通成员账号：{summary['ordinary_member_accounts']}。", '账号条件与阻塞分支见 test-plan.md；仅收集用例时门禁为 not_evaluated，不代表实际测试结果。']
    lines += ['', '范围调整：FOLDER-021 暂不纳入自动化；Agent 已有全部文件夹操作权限，无需共享。FOLDER-026 改为手工校验，未计为自动化通过或阻塞。']
    lines += ['', '## 环境不适用分支', '']
    lines += [f"- {x['case_id']}：`{x['nodeid']}`；{x['reason']}" for x in summary['not_applicable']] or ['无。']
    for row in rows:
        if row['status']!='passed':lines += ['',f"## {row['nodeid']}",'',row['status'],'','```text',row['reason'],'```']
    lines += ['','## 数据及证据','','每条用例子目录的 data.json 登记本轮空间、文件、任务及保留原因。失败截图涵盖文件夹及已打开的应用窗口，输入框遮挡；不生成认证 trace/HAR/video。成功数据定向删除和永久清理；失败数据保留，RSS先停用。审计记录允许留存。']
    (directory/'report.md').write_text(redactor.clean('\n'.join(lines)),encoding='utf-8')
