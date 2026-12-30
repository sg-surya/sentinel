"""Deterministic technical annexes; offline and source-value-free."""
import json
import html
from pathlib import Path

def md(v):
    return html.escape(str(v),quote=False).replace('|','\\|').replace('\n',' ')
def location(row):
    return md(row.get('path',''))+':'+str(row.get('line',''))
def write_deep_reports(out,inv,summary,detailed,scenarios):
    reports=out/'reports'
    ops=inv.get('deep_operations',{})
    plans=inv.get('verification_plan',[])
    results=summary.get('verification_results',[])
    db=[r for r in ops.get('sites',[]) if r['provider']!='http']
    http=[r for r in ops.get('sites',[]) if r['provider']=='http']
    (out/'operations.json').write_text(json.dumps(ops,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    data={'operation_counts':ops.get('counts_by_scope',{}).get('application_or_unknown',{}),'all_operation_counts':ops.get('counts',{}),'hotspots':ops.get('files',[])[:15],
          'route_graph':ops.get('route_operation_candidates',{}),'signals':ops.get('signals',{}),'repeated':ops.get('repeated_expression_candidates',[])[:20],
          'scenarios':scenarios,'plan':plans,'results':results,'findings':detailed,'coverage':summary.get('inspection_coverage',{}),'database_applicable':summary.get('project_scope',{}).get('database_status')!='NOT_APPLICABLE'}
    (out/'workload.json').write_text(json.dumps({'scenarios':scenarios,'basis':'Explicit user/agent supplied assumptions, never inferred from call sites. 30-day model; not a billing forecast.'},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    lines=['# Database and network operation intelligence','','**Static call sites — not document reads, billed writes, requests, or runtime measurements.**',
           f"Source files scanned (JS family): {ops.get('scanned_js_files','Unknown')}",'',
           '## Operation inventory','| Provider and operation | Candidate call sites |','|---|---:|']
    lines += [f'| {md(k)} | {v} |' for k,v in sorted(ops.get('counts',{}).items())] or ['| None detected (not proof of absence) | — |']
    lines+=['','## Scope separation','Test and operational script sites are not counted as application-or-unknown dashboard totals. Path convention labels are heuristic.']
    for scope,counts in sorted(ops.get('counts_by_scope',{}).items()):
        lines.append('- '+md(scope)+': '+md(', '.join(f'{k}: {v}' for k,v in sorted(counts.items()))))
    lines+=['','## Review hotspots','Files ordered by candidate operation count; route associations are direct file matches only.',
            '| File | Scope | Operation counts | Direct route patterns |','|---|---|---|---|']
    lines.extend('| '+md(r['path'])+' | '+md(r['scope'])+' | '+md(', '.join(f'{k}: {v}' for k,v in sorted(r['counts'].items())))+' | '+md(', '.join(r['direct_route_patterns']) or 'Shared / unresolved')+' |' for r in data['hotspots'])
    graph=data['route_graph']
    lines+=['','## Route-level import reachability',md(graph.get('basis','Not available in this engine version.')), '| Route | Direct sites | Reachable sites | Files | Unresolved edges | Truncated |','|---|---:|---:|---:|---:|---|']
    for r in sorted(graph.get('routes',[]),key=lambda x:-sum(x['reachable_counts'].values()))[:50]:
        lines.append(f"| {md(r.get('method') or 'PAGE')} {md(r['pattern'])} | {sum(r['direct_counts'].values())} | {sum(r['reachable_counts'].values())} | {r['reachable_files']} | {r['unresolved_edges']} | {r['truncated']} |")
    lines.append('Full route graph and top reachable operation modules in operations.json.')
    lines+=['','## Optimization review queue','| Signal | Count | Review action |','|---|---:|---|']
    actions={'near_loop':'Check batching, fan-out and per-item queries.','no_nearby_bound_marker':'Review cardinality, pagination and index usage; document reads are not necessarily unbounded.','near_cache_marker':'Verify cache key, TTL, invalidation, hit ratio and tenant isolation.','review_listener_cleanup':'Check unsubscribe, duplicated listeners and reconnect reads.','no_nearby_timeout_marker':'Check deadlines, retries and cancellation at the actual request boundary.'}
    lines.extend(f'| {md(k)} | {v} | {actions.get(k,"Review context")} |' for k,v in sorted(data['signals'].items()))
    lines+=['','## Repeated literal call-expression candidates','Exact expression repeats within one file; not proof of duplicate execution.']
    lines.extend('- '+md(r['path'])+' · '+md(r['provider'])+' / '+md(r['kind'])+' · lines '+', '.join(map(str,r['lines'])) for r in data['repeated'])
    if not data['repeated']:lines.append('No repeated expressions detected in supported patterns.')
    for title,sites in (('Database operation sites',db),('HTTP operation sites',http)):
        lines+=['','## '+title,'| Location | Provider | Operation | Review signals |','|---|---|---|---|']
        lines.extend(f"| {location(r)} | {md(r['provider'])} | {md(r['operation'])} / {md(r['kind'])} | {md(', '.join(r['signals']) or '—')} |" for r in sites[:150])
        if len(sites)>150:lines.append(f'{len(sites)-150} additional retained sites in operations.json.')
    lines+=['','## Limitations']+['- '+md(x) for x in ops.get('limitations',[])]
    if ops.get('omitted_sites'):lines.append(f"Site detail cap omitted {ops['omitted_sites']} rows; counts retain observed totals.")
    (reports/'11-operation-intelligence.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    lines=['# Workload and scaling model','','No live billing or telemetry accessed. User-supplied measurements are not independently verified; proposed values are estimates.']
    if not data['database_applicable']:lines+=['','**NOT APPLICABLE — database scope excluded with evidence.**']
    elif not scenarios:lines+=['','**NOT VERIFIED — no explicit workload scenario supplied.**','To estimate: capture per-journey document reads/writes using an authorized emulator or telemetry; distinguish document counts from SDK call counts, include listener initial/reconnect snapshots, cache hits, retries and fan-out. Record daily sessions and invocation frequency.']
    for r in scenarios:
        lines+=['','## '+md(r['journey']),md(r['basis'])+' — '+md(r['assumptions']),f"Daily sessions: {r['daily_sessions']} · Invocations per session: {r['invocations_per_session']}",
                '| Metric | Current model | Proposed model |','|---|---:|---:|']
        if r.get('measurement_reference'):lines.append('Measurement reference: '+md(r['measurement_reference']))
        for k in ('reads','writes'):
            for period in ('daily','monthly'):
                proposed=r.get(period+'_proposed')
                lines.append(f"| {period.title()} {k} | {r[period+'_current'][k]} | {proposed[k] if proposed else 'Not modeled'} |")
    (reports/'12-workload-model.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    lines=['# Execution and evidence coverage','','Executed script exit status is not test-suite completeness or runtime route proof.',
            '## Source review coverage',f"{data['coverage'].get('files',0)}/{data['coverage'].get('total_files',0)} scanned source files inspected; {data['coverage'].get('lines',0)}/{data['coverage'].get('total_lines',0)} distinct source lines inspected.",
            '## Discovered verification commands','| Script | Command | Status |','|---|---|---|']
    for p in plans:
        recent=next((r for r in reversed(results) if r.get('script')==p['id']),None)
        lines.append(f"| {md(p['id'])} | {md(p['command'])} | {md(recent['status'] if recent else p['status'])} |")
    if not plans:lines.append('| No supported root scripts detected | — | NOT EXECUTED |')
    lines+=['','## Execution receipts','| Command | Result | Exit code | Duration (ms) |','|---|---|---:|---:|']
    lines.extend(f"| {md(r['command'])} | {md(r['status'])} | {r['exit_code']} | {r['duration_ms']} |" for r in results)
    if not results:lines.append('| None | NOT EXECUTED | — | — |')
    (reports/'13-execution-evidence.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    lines=['# Detailed engineering findings','','Individual findings are separate from domain-level checks. Suspected signals are not confirmed defects.']
    if not detailed:lines+=['','No individual findings recorded. This is an incomplete risk register, not proof that the project has no issues.']
    for r in sorted(detailed,key=lambda x:('critical','high','medium','low','info').index(x['severity'])):
        lines+=['','## '+md(r['id'])+' — '+md(r['title']),md(r['status'])+' · '+md(r['severity'])+' · '+md(r['check_id']),
                '**Observation:** '+md(r['observation']),'**Impact:** '+md(r['impact']),'**Fix:** '+md(r['recommendation']),'**Verify:** '+md(r['verification']),'Evidence:']
        lines.extend('- '+md(ev['method'])+': '+md(ev['reference']) for ev in r['evidence'])
    (reports/'14-detailed-findings.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return data
