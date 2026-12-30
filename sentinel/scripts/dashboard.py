"""Render the bundled, versioned dashboard. All report data are HTML-escaped."""
import html
import re
from pathlib import Path

TEMPLATE=Path(__file__).resolve().parents[1]/'assets'/'dashboard.html'
STATUS=['PASS','FAIL','PARTIAL','NOT_VERIFIED','BLOCKED','NOT_APPLICABLE']
SEVERITY=['critical','high','medium','low','info']
def e(v): return html.escape(str(v),quote=True)
def percent(v): return 'N/A' if v is None else f'{v}%'
def score(v): return 'Unscored' if v is None else str(v)
def metric(label,value,note=''):
    return f'<div class="card"><span class="muted">{e(label)}</span><span class="metric">{e(value)}</span><small>{e(note)}</small></div>'
def options(items):
    return ''.join(f'<option value="{e(x)}">{e(x.replace("_"," ").title())}</option>' for x in items)
def check_row(r):
    evidence=''.join(f'<li>{e(x.get("method",""))}: {e(x.get("reference",""))}</li>' for x in r.get('evidence',[]) if isinstance(x,dict))
    detail=f'<details><summary>Evidence and recommendation</summary><ul>{evidence or "<li>No evidence recorded.</li>"}</ul><p><b>Impact:</b> {e(r.get("impact") or "—")}</p><p><b>Next step:</b> {e(r.get("recommendation") or "—")}</p><p><b>Verify:</b> {e(r.get("verification") or "—")}</p></details>'
    return f'<tr data-status="{e(r["status"])}" data-severity="{e(r["severity"])}"><th scope="row">{e(r["id"])} {e(r["title"])}<small>{e(r["domain"])}</small></th><td>{e(r["status"].replace("_"," "))}</td><td>{e(r["severity"])}</td><td>{e(r.get("observation") or "No evidence recorded")}{detail}</td></tr>'
def render_dashboard(out,inv,a,summary,checks,issues,deep):
    domain_cards=[]; skipped=[]
    for d in summary['domains']:
        if not d['applicable']:
            skipped.append(f'<li><b>{e(d["domain"])}</b> — {e(d.get("scope_note","Not applicable"))}</li>')
            continue
        arc=score(d['score'])
        meter='' if d['score'] is None else f'<progress aria-label="Health score" max="100" value="{e(d["score"])}"></progress>'
        domain_cards.append(f'<article class="card"><h3>{e(d["domain"])}</h3><span class="metric">{e(arc)}</span><p>Coverage {e(percent(d["coverage"]))} · {d["assessed"]}/{d["applicable"]} assessed</p>{meter}</article>')
    verdict=summary['verdict']
    descriptions={'NO-GO':'Resolve confirmed release blockers before deploying.','INCONCLUSIVE':'Required evidence is missing; complete verification before making a release decision.','REVIEW REQUIRED':'Review remaining findings and coverage gaps.','GO CANDIDATE':'Configured checks meet the diagnostic gate; human approval is still required.'}
    priorities=''.join(f'<article class="issue"><span class="severity" data-severity="{e(r["severity"])}">{e(r["severity"])} · {e(r["id"])}</span><h3>{e(r["title"])}</h3><p>{e(r["observation"])}</p><p><b>Next:</b> {e(r["recommendation"])}</p></article>' for r in issues[:5])
    if len(issues)>5: priorities+=f'<p class="muted">See all {len(issues)} recommendations in the report bundle.</p>'
    rc=summary['route_coverage']
    routes=''.join(f'<tr><td>{e(r.get("pattern",""))}<small>{e(r.get("method") or r.get("kind",""))}</small></td><td>{e(r.get("static_status","NOT_VERIFIED"))}</td><td>{e(r.get("runtime_status","NOT_VERIFIED"))}</td><td>{e(r.get("expected_access","UNKNOWN"))}</td></tr>' for r in a.get('coverage_map',[])[:200])
    if len(a.get('coverage_map',[]))>200: routes+='<tr><td colspan="4">Additional records available in assessment.json</td></tr>'
    candidate_labels={'route_candidates':'Page route candidates','endpoint_candidates':'API endpoint candidates','entity_candidates':'Data entity candidates','component_candidates':'Component candidates','http_request_candidates':'HTTP call candidates','local_import_edges':'Local import candidates','integration_details':'Integration candidates','test_file_candidates':'Test file candidates'}
    coverage=deep.get('coverage',{})
    operations=''.join(metric(k.replace(':',' · ').replace('_',' ').title(),v,'Static call sites') for k,v in sorted(deep['operation_counts'].items()))
    hotspots=''.join(f'<tr><td>{e(r["path"])}</td><td>{e(r["scope"])}</td><td>{e(", ".join(f"{k}: {v}" for k,v in sorted(r["counts"].items())))}</td><td>{e(", ".join(r["direct_route_patterns"]) or "Shared / unresolved")}</td></tr>' for r in deep['hotspots'])
    scenario_cards=[]
    for r in deep['scenarios']:
        baseline=r['daily_current']; after=r['daily_proposed']
        scenario_cards.append(f'<article class="card"><h3>{e(r["journey"])}</h3><p>{e(r["basis"])} · {e(r["assumptions"])}</p><div class="grid">{metric("Reads/day (model)",baseline["reads"])}{metric("Writes/day (model)",baseline["writes"])}{metric("Proposed reads/day",after["reads"] if after else "Not modeled")}{metric("Proposed writes/day",after["writes"] if after else "Not modeled")}</div></article>')
    commands=[]
    for p in deep['plan']:
        recent=next((r for r in reversed(deep['results']) if r.get('script')==p['id']),None)
        commands.append(f'<tr><td>{e(p["command"])}</td><td>{e(recent["status"] if recent else p["status"])}</td><td>{e(recent["duration_ms"] if recent else "—")}</td></tr>')
    findings=[]
    for r in sorted(deep['findings'],key=lambda x:SEVERITY.index(x['severity'])):
        evidence=''.join(f'<li>{e(x["method"])}: {e(x["reference"])}</li>' for x in r['evidence'])
        findings.append(f'<article class="issue"><span class="severity" data-severity="{e(r["severity"])}">{e(r["severity"])} · {e(r["status"])} · {e(r["id"])}</span><h3>{e(r["title"])}</h3><p>{e(r["observation"])}</p><details><summary>Impact, fix and verification</summary><p><b>Impact:</b> {e(r["impact"])}</p><p><b>Fix:</b> {e(r["recommendation"])}</p><p><b>Verify:</b> {e(r["verification"])}</p><ul>{evidence}</ul></details></article>')
    if deep['findings']:
        selected=sorted(deep['findings'],key=lambda x:(x['status']!='CONFIRMED',SEVERITY.index(x['severity'])))[:5]
        priorities=''.join(f'<article class="issue"><span class="severity" data-severity="{e(r["severity"])}">{e(r["severity"])} · {e(r["status"])} · {e(r["id"])}</span><h3>{e(r["title"])}</h3><p>{e(r["observation"])}</p><p><b>Next:</b> {e(r["recommendation"])}</p></article>' for r in selected)
    graph=deep.get('route_graph',{})
    graph_rows=''.join(f'<tr><td>{e(r.get("method") or "PAGE")} {e(r["pattern"])}</td><td>{sum(r["direct_counts"].values())}</td><td>{sum(r["reachable_counts"].values())}</td><td>{r["reachable_files"]}</td><td>{r["unresolved_edges"]}</td></tr>' for r in sorted(graph.get('routes',[]),key=lambda x:-sum(x['reachable_counts'].values()))[:15])
    comparison=deep.get('comparison')
    values={'ROUTE_GRAPH':graph_rows or '<tr><td colspan="5">No route graph available</td></tr>', 'COMPARISON':('<p>Previous run: '+e(comparison['baseline'])+' · '+e(comparison['note'])+'</p><a href="reports/15-comparison.md">View historical comparison</a>') if comparison else '<p>No prior completed run found.</p>','OPERATIONS':operations or '<p>No supported call sites detected; this is not proof of absence.</p>',
            'HOTSPOTS':hotspots or '<tr><td colspan="4">No hotspots detected</td></tr>',
            'WORKLOAD':''.join(scenario_cards) or ('<p>Database scope excluded with evidence.</p>' if not deep['database_applicable'] else '<div class="card"><strong>Not verified</strong><p>No workload measurements or assumptions supplied. Source call sites cannot be converted into billed reads or writes.</p></div>'),
            'EXECUTIONS':''.join(commands) or '<tr><td colspan="3">No supported root scripts detected</td></tr>',
            'FILE_REVIEW':metric('Source files reviewed',f'{coverage.get("files",0)}/{coverage.get("total_files",0)}')+metric('Distinct source lines reviewed',f'{coverage.get("lines",0)}/{coverage.get("total_lines",0)}'),
            'DETAILED_FINDINGS':''.join(findings) or '<p>No individual findings recorded. The risk register is incomplete.</p>',
            'PROJECT':e(a['project']),'PROJECT_TYPE':e(summary['project_scope']['project_type']),'VERDICT':e(verdict),'VERDICT_EXPLANATION':e(descriptions[verdict]),
            'HERO_METRICS':metric('Health index',score(summary['overall']),'Assessed checks only')+metric('Assessment coverage',percent(summary['coverage']))+metric('Runtime route coverage',percent(rc['runtime']['percentage']))+metric('Release blockers',len(summary['blockers']))+metric('Unassessed checks',summary['unknown_checks'])+metric('Source inspections',summary.get('source_inspection_receipts',0),'Current-run receipts; not proof of correctness'),
            'PRIORITIES':priorities or '<p>No assessed findings recorded. Review missing evidence below.</p>',
            'DOMAINS':''.join(domain_cards) or '<p>No applicable domains recorded.</p>','SKIPPED':('<details><summary>Out of scope domains</summary><ul>'+''.join(skipped)+'</ul></details>') if skipped else '',
            'DISCOVERY':metric('Source files',inv['source_file_count'])+metric('Source lines',inv['source_lines'])+''.join(metric(candidate_labels.get(k,k.replace('_',' ').title()),v) for k,v in inv.get('candidate_counts',{}).items()),
            'ROUTE_COVERAGE':' · '.join(f'{e(k.title())}: {v["assessed"]}/{v["total"]} assessed' for k,v in rc.items()),'ROUTES':routes or '<tr><td colspan="4">No route candidates recorded</td></tr>',
            'QUALITY':''.join(metric(k.replace('_',' ').title(),v if v is not None else 'N/A','Static heuristic') for k,v in inv.get('quality_candidates',{}).get('metrics',{}).items()),
            'STATUS_OPTIONS':options(STATUS),'SEVERITY_OPTIONS':options(SEVERITY),'CHECKS':''.join(check_row(r) for r in checks),
            'REPORT_LINKS':''.join(f'<li><a href="reports/{e(p.name)}">{e(p.stem[3:].replace("-"," ").title())}</a></li>' for p in sorted((out/'reports').glob('*.md'))),
            'LIMITATIONS':''.join(f'<li>{e(x)}</li>' for x in summary.get('limitations',[])),
            'FINGERPRINT':e(summary['fingerprint'])}
    template=TEMPLATE.read_text(encoding='utf-8')
    # Substitution is one pass. User strings resembling placeholders remain plain text.
    doc=re.sub(r'\{\{([A-Z_]+)\}\}',lambda m:values[m.group(1)],template)
    (out/'dashboard.html').write_text(doc,encoding='utf-8')
