#!/usr/bin/env python3
"""SENTINEL v1.0.0-rc.1: local inventory and evidence-linked report generator."""
import argparse
import collections
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sys
import uuid
from discovery import Discovery
from quality import Quality
from database import Database
from security import Security
from browser_probe import WebSignals, probe
from features import Features, estimated_token_cost

REGISTRY = Path(__file__).resolve().parents[1] / 'assets' / 'checks.json'
SKIP = {'.git','.sentinel','node_modules','dist','build','coverage','.next','.nuxt','.venv','venv','__pycache__','.cache','.turbo','.idea','.vscode'}
SOURCE = {'.js','.jsx','.ts','.tsx','.mjs','.cjs','.vue','.svelte','.py','.sql','.prisma','.rules','.css','.scss','.html'}
STATUS = {'PASS','FAIL','PARTIAL','NOT_VERIFIED','NOT_APPLICABLE','BLOCKED'}
SEVERITY = {'critical','high','medium','low','info'}
SENSITIVE = re.compile(r'(?i)(^\.env($|\.)|\.pem$|\.key$|\.p12$|service.account|credentials|secret)')
MAX_FILE = 2_000_000

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')

def fingerprint_and_inventory(root):
    digest=hashlib.sha256()
    counts=collections.Counter()
    dep=set(); scanner=Discovery(); quality=Quality(); database=Database(); security=Security(); web=WebSignals(); features=Features()
    skipped=[]; manifests=[]; total=0; loc=0; files=[]
    locks=[]; configs=[]; asset_count=0
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(base)/d).is_symlink() and (Path(base)/d).relative_to(root).as_posix() not in {'.claude/skills/sentinel','.agents/skills/sentinel'})
        for name in sorted(names):
            p=Path(base)/name; rel=p.relative_to(root).as_posix()
            if p.is_symlink() or not p.is_file(): continue
            if SENSITIVE.search(name):
                skipped.append(rel); continue
            try:
                size=p.stat().st_size
                if size>MAX_FILE:
                    with p.open('rb') as stream:
                        filehash=hashlib.sha256()
                        for chunk in iter(lambda:stream.read(65536),b''): filehash.update(chunk)
                    digest.update(rel.encode()+b'\0'+filehash.digest())
                    skipped.append(rel); total+=1; continue
                raw=p.read_bytes()
            except OSError:
                skipped.append(rel); continue
            digest.update(rel.encode()+b'\0'+hashlib.sha256(raw).digest())
            total+=1
            if name in {'package-lock.json','pnpm-lock.yaml','yarn.lock','bun.lock','bun.lockb','poetry.lock','uv.lock'}: locks.append(rel)
            if re.fullmatch(r'(?:vite|next|nuxt|tailwind|postcss|eslint|vitest|playwright)\.config\..+|tsconfig.*\.json|Dockerfile(?:\..+)?|docker-compose.*\.ya?ml|vercel\.json|firebase\.json|netlify\.toml',name) or rel.startswith('.github/workflows/'): configs.append(rel)
            if p.suffix.lower() in {'.png','.jpg','.jpeg','.svg','.webp','.gif','.woff','.woff2','.ico','.avif'}: asset_count+=1
            if p.suffix not in SOURCE and name!='package.json': continue
            try: src=raw.decode('utf-8')
            except UnicodeDecodeError: skipped.append(rel); continue
            if p.suffix in SOURCE:
                count=len(src.splitlines()); loc+=count; counts[p.suffix]+=1
                files.append({'path':rel,'lines':count})
                scanner.inspect(rel,src)
                quality.inspect(rel,src)
                database.inspect(rel,src)
                security.inspect(rel,src)
                web.inspect(rel,src)
                features.inspect(rel,src)
            if name=='package.json':
                try:
                    m=json.loads(src)
                    groups={}
                    for key in ['dependencies','devDependencies','peerDependencies','optionalDependencies']:
                        if isinstance(m.get(key),dict):
                            names_in_group=sorted(x for x in m[key] if re.fullmatch(r'[A-Za-z0-9@_./-]{1,200}',x))
                            dep.update(names_in_group); groups[key]=names_in_group
                    manifest_scripts=m.get('scripts',{})
                    manifests.append({'path':rel,'scripts':sorted(manifest_scripts) if isinstance(manifest_scripts,dict) else [],'dependency_groups':groups})
                except (ValueError,TypeError,AttributeError): skipped.append(rel)
    details=scanner.finalize(dep)
    inv={'schema_version':'1.0.0-rc.1','fingerprint':digest.hexdigest(), 'file_count':total,'source_file_count':len(files),'source_lines':loc,
         'source_extensions':dict(counts),'manifests':manifests,'dependencies':sorted(dep),'lockfiles':locks,'config_candidates':configs,
         'asset_count':asset_count,'source_files':files,
         'largest_source_files':sorted(files,key=lambda x:x['lines'],reverse=True)[:20],'excluded_or_unreadable':skipped,
         'limitations':['Pattern-based source inventory, not exhaustive or syntax-aware. Reconcile nested router paths, aliases, dynamic requests, service usage and live schema.',
                        'Sensitive filename content excluded; runtime, environment values and external state not fingerprinted. Static candidate names are not independently verified.'],
         **details}
    inv['candidate_counts']={k:len(inv[k]) for k in ['route_candidates','endpoint_candidates','entity_candidates','component_candidates','http_request_candidates','local_import_edges','integration_details','test_file_candidates']}
    inv['quality_candidates']=quality.finalize(inv,scanner.imports)
    inv['database_candidates']=database.finalize(inv)
    inv['security_candidates']=security.finalize(inv)
    inv['web_candidates']=web.finalize()
    inv['feature_api_candidates']=features.finalize(inv)
    return inv

def safe_dir(root, run=None, create=False):
    p=root/'.sentinel'
    for part in ['runs']+([run] if run else []):
        if p.is_symlink(): raise ValueError('Refusing symlink audit directory')
        p=p/part
    if p.is_symlink(): raise ValueError('Refusing symlink audit directory')
    if create: p.mkdir(parents=True,exist_ok=False)
    return p

def registry():
    return load(REGISTRY)['domains']

def init(root):
    inv=fingerprint_and_inventory(root)
    run=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    folder=safe_dir(root,run,True)
    write(folder/'inventory.json',inv)
    results=[{'id':c['id'],'status':'NOT_VERIFIED','observation':'','evidence':[],
              'severity':'info','impact':'','recommendation':'','verification':''} for d in registry() for c in d['checks']]
    write(folder/'assessment.json',{'version':'1.0.0-rc.1','fingerprint':inv['fingerprint'],'project':root.name,
         'discovery_summary':'','confirmed_routes':[],'confirmed_endpoints':[],'confirmed_entities':[],'feature_matrix':[{'candidate_id':r['candidate_id'],'pattern':r.get('pattern',''),'expected_behavior':'','observed_behavior':'','status':'NOT_VERIFIED','evidence':[]} for r in inv.get('coverage_candidates',[]) if r.get('kind')=='page'],
         'coverage_map':inv['coverage_candidates'],'confirmed_components':[],'confirmed_integrations':[],'confirmed_http_requests':[],'limitations':list(inv['limitations']),'checks':results})
    print(folder)

def esc(value):
    return html.escape(str(value),quote=True)

def md(value):
    return str(value).replace('|','\\|').replace('\n',' ')

def valid_evidence(items):
    return isinstance(items,list) and bool(items) and all(
        isinstance(ev,dict) and isinstance(ev.get('method'),str) and ev['method'].strip()
        and isinstance(ev.get('reference'),str) and ev['reference'].strip()
        for ev in items)

def report(root,run):
    if not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{8}',run): raise ValueError('Invalid run id')
    folder=safe_dir(root,run)
    for name in ['inventory.json','assessment.json']:
        if (folder/name).is_symlink(): raise ValueError('Refusing symlink input')
    inv=load(folder/'inventory.json'); a=load(folder/'assessment.json')
    if inv['fingerprint']!=a['fingerprint'] or fingerprint_and_inventory(root)['fingerprint']!=inv['fingerprint']:
        raise ValueError('Source changed or evidence candidate mismatch. Start a fresh audit.')
    expected={c['id'] for d in registry() for c in d['checks']}
    records={}
    for c in a['checks']:
        cid=c['id']; status=c['status']
        if cid in records or cid not in expected or status not in STATUS or c['severity'] not in SEVERITY:
            raise ValueError('Invalid check record: '+cid)
        if status in {'PASS','FAIL','PARTIAL'}:
            if not c.get('observation','').strip() or not c.get('evidence'):
                raise ValueError('Missing observation/evidence: '+cid)
            if not valid_evidence(c['evidence']):
                raise ValueError('Evidence must include method and reference: '+cid)
        if status in {'NOT_APPLICABLE','BLOCKED'} and not c.get('observation','').strip():
            raise ValueError('Justification required: '+cid)
        if status in {'FAIL','PARTIAL'} and (not c.get('recommendation','').strip() or not c.get('impact','').strip()):
            raise ValueError('Impact and recommendation required: '+cid)
        records[cid]=c
    if set(records)!=expected: raise ValueError('Missing checks')
    coverage_rows=a.get('coverage_map',[])
    if 'coverage_candidates' in inv:
        expected_routes={r['candidate_id'] for r in inv.get('coverage_candidates',[])}
        seen_routes=set()
        for r in coverage_rows:
            cid=r.get('candidate_id')
            if cid:
                if cid in seen_routes: raise ValueError('Duplicate coverage candidate: '+cid)
                seen_routes.add(cid)
            for key in ('static_status','runtime_status'):
                status=r.get(key,'NOT_VERIFIED')
                if status not in STATUS: raise ValueError('Invalid route coverage status')
                if status in {'PASS','FAIL','PARTIAL'} and not valid_evidence(r.get('evidence')):
                    raise ValueError('Route coverage status requires structured evidence: '+str(cid))
                if status in {'NOT_APPLICABLE','BLOCKED'} and not r.get('reason','').strip():
                    raise ValueError('Route coverage status requires reason: '+str(cid))
        if expected_routes-seen_routes: raise ValueError('Missing coverage candidates; retain and mark false positives NOT_APPLICABLE')
    features=a.get('feature_matrix',[])
    for row in features:
        status=row.get('status','NOT_VERIFIED')
        if status not in STATUS: raise ValueError('Invalid feature status')
        if status in {'PASS','FAIL','PARTIAL'} and not valid_evidence(row.get('evidence')):
            raise ValueError('Feature status requires structured evidence')
        if status in {'NOT_APPLICABLE','BLOCKED'} and not row.get('reason','').strip():
            raise ValueError('Feature status requires reason')
    def coverage_metric(key):
        applicable=[r for r in coverage_rows if r.get(key,'NOT_VERIFIED')!='NOT_APPLICABLE']
        assessed=sum(r.get(key) in {'PASS','FAIL','PARTIAL'} for r in applicable)
        return {'total':len(applicable),'assessed':assessed,'percentage':round(100*assessed/len(applicable),1) if applicable else None}
    route_coverage={'static':coverage_metric('static_status'),'runtime':coverage_metric('runtime_status')}

    # Avoid overwriting prior outputs; report versions remain separate.
    out=folder/('report-'+uuid.uuid4().hex[:8]); out.mkdir()
    reports=out/'reports'; reports.mkdir()
    discovery=['# Project discovery',f"Project: {md(a['project'])}",f"Fingerprint: {inv['fingerprint']}",
        f"Source files: {inv['source_file_count']} · Source lines: {inv['source_lines']} · Package names: {len(inv['dependencies'])}",
        '## Confirmed discovery',a.get('discovery_summary','') or 'Not yet reconciled by agent.']
    for key in ['confirmed_routes','confirmed_endpoints','confirmed_entities','confirmed_components','confirmed_integrations','confirmed_http_requests','feature_matrix','coverage_map']:
        discovery.extend(['## '+key.replace('_',' ').title(), '~~~json',json.dumps(a.get(key,[]),indent=2,ensure_ascii=False),'~~~'])
    candidate_counts=inv.get('candidate_counts',{})
    discovery+=['## Discovery counts (static candidates, not verified)']+['- '+k.replace('_',' ').capitalize()+': '+str(v) for k,v in candidate_counts.items()]
    discovery+=['## Route coverage (agent-recorded, not independently verified)',
        '| Pattern | Kind | Static | Runtime | Access | Source |','|---|---|---|---|---|---|']
    discovery.extend(f"| {md(r.get('pattern',''))} | {md(r.get('kind',''))} | {md(r.get('static_status','NOT_VERIFIED'))} | {md(r.get('runtime_status','NOT_VERIFIED'))} | {md(r.get('expected_access','UNKNOWN'))} | {md(r.get('path',''))} |" for r in coverage_rows)
    discovery+=['## Heuristic inventory (not verified)'  , '~~~json',json.dumps(inv,indent=2,ensure_ascii=False),'~~~']
    (reports/'00-project-discovery.md').write_text('\n\n'.join(discovery),encoding='utf-8')
    check_rows=[]
    scores=[]; blocker=[]; mandatory_gap=[]; issues=[]; unknown_total=0; assessed_total=0; applicable_total=0; other_gap=[]
    for idx,d in enumerate(registry(),1):
        rs=[records[c['id']] for c in d['checks']]
        applicable=sum(r['status']!='NOT_APPLICABLE' for r in rs)
        assessed=sum(r['status'] in {'PASS','FAIL','PARTIAL'} for r in rs)
        credit=sum(1 if r['status']=='PASS' else .5 if r['status']=='PARTIAL' else 0 for r in rs)
        score=round(100*credit/assessed,1) if assessed else None
        coverage=round(100*assessed/applicable,1) if applicable else None
        scores.append({'domain':d['title'],'score':score,'coverage':coverage,'assessed':assessed,'applicable':applicable})
        assessed_total+=assessed; applicable_total+=applicable; unknown_total+=applicable-assessed
        lines=[f"# {d['title']}",f'Score: {score if score is not None else "Unscored"} / 100 | Coverage: {coverage if coverage is not None else "N/A"}%',
                '| Check | Status | Severity | Observation |','|---|---|---|---|']
        for spec,r in zip(d['checks'],rs):
            status=r['status']
            check_rows.append({'domain':d['title'],'title':spec['title'],'mandatory':spec['mandatory'],**r})
            if status=='FAIL' and (spec['mandatory'] or r['severity']=='critical'): blocker.append(r['id'])
            elif spec['mandatory'] and status in {'PARTIAL','NOT_VERIFIED','BLOCKED'}: mandatory_gap.append(r['id'])
            elif status in {'FAIL','PARTIAL','NOT_VERIFIED','BLOCKED'}: other_gap.append(r['id'])
            if status in {'FAIL','PARTIAL'}: issues.append(r)
            lines.append(f"| {r['id']} {spec['title']} | {status} | {r['severity']} | {md(r['observation'])} |")
        for r in rs:
            lines += ['', '## '+r['id'], 'Evidence: '+json.dumps(r['evidence'],ensure_ascii=False),
                      'Impact: '+r['impact'],'Recommendation: '+r['recommendation'],'Verification: '+r['verification']]
        if d['id']=='code-quality' and inv.get('quality_candidates'):
            q=inv['quality_candidates']
            lines.extend(['','## Static quality metrics (candidates, not confirmed defects)',
                          '| Metric | Value |','|---|---:|'])
            lines.extend(f"| {md(k.replace('_',' '))} | {md(v)} |" for k,v in q['metrics'].items())
            lines.extend(['','## Candidate evidence','~~~json',json.dumps(q,indent=2,ensure_ascii=False),'~~~'])
        if d['id']=='database-engineering' and inv.get('database_candidates'):
            lines.extend(['','## Static database evidence candidates','~~~json',json.dumps(inv['database_candidates'],indent=2,ensure_ascii=False),'~~~'])
        if d['id']=='security-audit':
            lines.extend(['','## Static security review cues','~~~json',json.dumps(inv.get('security_candidates',{}),indent=2,ensure_ascii=False),'~~~'])
        if d['id'] in {'ui-ux-audit','performance-audit'}:
            lines.extend(['','## Static web review cues','~~~json',json.dumps(inv.get('web_candidates',{}),indent=2,ensure_ascii=False),'~~~'])
        if d['id'] in {'functionality-audit','api-ai-cost-audit'}:
            lines.extend(['','## Static feature and API review cues','~~~json',json.dumps(inv.get('feature_api_candidates',{}),indent=2,ensure_ascii=False),'~~~'])
        (reports/f"{idx:02}-{d['id']}.md").write_text('\n'.join(lines)+'\n',encoding='utf-8')
    discovery_gaps=[]
    if not a.get('discovery_summary','').strip(): discovery_gaps.append('Discovery has not been reconciled')
    if any(r.get(k,'NOT_VERIFIED') in {'NOT_VERIFIED','BLOCKED','PARTIAL','FAIL'} for r in coverage_rows for k in ('static_status','runtime_status')):
        discovery_gaps.append('Unresolved route or endpoint coverage')
    if any(r.get('status','NOT_VERIFIED') not in {'PASS','NOT_APPLICABLE'} for r in features):
        discovery_gaps.append('Unresolved feature journey evidence')
    verdict='NO-GO' if blocker else 'INCONCLUSIVE' if mandatory_gap or discovery_gaps or not assessed_total else 'REVIEW REQUIRED' if other_gap else 'GO CANDIDATE'
    vals=[s['score'] for s in scores if s['score'] is not None]
    overall=round(sum(vals)/len(vals),1) if vals else None
    coverage=round(100*assessed_total/applicable_total,1) if applicable_total else None
    summary={'verdict':verdict,'overall':overall,'coverage':coverage,'domains':scores,'blockers':blocker,
             'mandatory_gaps':mandatory_gap,'discovery_gaps':discovery_gaps,'unknown_checks':unknown_total,'route_coverage':route_coverage,'limitations':a.get('limitations',[]),'fingerprint':inv['fingerprint']}
    write(out/'scores.json',summary)
    write(out/'findings.json',{'schema_version':'1.0.0-rc.1','fingerprint':inv['fingerprint'],'checks':check_rows})
    (reports/'09-executive-summary.md').write_text('# Executive summary\n\n'+f'**{verdict}**\n\nHealth index: {overall} · Coverage: {coverage}%\n\nScores are diagnostic, not a production guarantee. Evidence content is not independently verified by this script.\n\n'+
      '\n'.join(f"- {s['domain']}: {s['score']} / 100 ({s['assessed']}/{s['applicable']} assessed)" for s in scores)+'\n\nBlockers: '+', '.join(blocker)+'\nMandatory gaps: '+', '.join(mandatory_gap)+'\nDiscovery gaps: '+', '.join(discovery_gaps)+'\n\nLimitations:\n'+ '\n'.join('- '+x for x in a.get('limitations',[])),encoding='utf-8')
    issues.sort(key=lambda r:['critical','high','medium','low','info'].index(r['severity']))
    (reports/'10-recommendations.md').write_text('# Recommendations\n\n'+('No confirmed issues recorded. This does not prove absence of defects.' if not issues else '\n\n'.join(f"## {r['id']} — {r['severity']}\n{r['recommendation']}\n\nImpact: {r['impact']}\n\nVerify: {r['verification']}" for r in issues)),encoding='utf-8')
    cards=''.join(f'<section><h2>{esc(s["domain"])}</h2><strong>{esc(s["score"] if s["score"] is not None else "Unscored")}</strong><p>Coverage: {esc(s["coverage"] if s["coverage"] is not None else "N/A")}% ({s["assessed"]}/{s["applicable"]})</p><progress max="100" value="{s["score"] or 0}"></progress></section>' for s in scores)
    links=''.join(f'<li><a href="reports/{esc(p.name)}">{esc(p.stem.replace("-"," "))}</a></li>' for p in sorted(reports.glob('*.md')))
    avoid=''.join(f'<li>{esc(r["id"])} — {esc(r["severity"])}: {esc(r["observation"])}</li>' for r in issues)
    coverage_html=' · '.join(f'{esc(k.title())}: {v["assessed"]}/{v["total"]} assessed' for k,v in route_coverage.items())
    inventory_cards=''.join(f'<section><h2>{esc(k.replace("_"," ").title())}</h2><strong>{esc(v)}</strong><p>Static candidates</p></section>' for k,v in inv.get('candidate_counts',{}).items())
    quality_metrics=inv.get('quality_candidates',{}).get('metrics',{})
    quality_cards=''.join(f'<section><h2>{esc(k.replace("_"," ").title())}</h2><strong>{esc(v if v is not None else "N/A")}</strong><p>Static heuristic</p></section>' for k,v in quality_metrics.items())
    table_rows=''.join(f'<tr data-status="{esc(r["status"])}" data-severity="{esc(r["severity"])}"><th scope="row">{esc(r["id"])} {esc(r["title"])}<small>{esc(r["domain"])}</small></th><td>{esc(r["status"])}</td><td>{esc(r["severity"])}</td><td>{esc(r["observation"] or "No evidence recorded")}</td><td>{esc(r["recommendation"] or "—")}</td></tr>' for r in check_rows)
    limitations_html=''.join(f'<li>{esc(x)}</li>' for x in a.get('limitations',[]))
    doc=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>SENTINEL report</title><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<style>body{{background:#0e141c;color:#e9eff5;font:16px system-ui;margin:0}}main{{max-width:1100px;margin:auto;padding:30px}}h1{{font-size:40px;margin:0}}h2{{font-size:18px}}p{{color:#bdc9d7}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}}section{{background:#18222f;border:1px solid #304050;border-radius:10px;padding:18px}}strong{{font-size:30px;color:#6ee7b7}}a{{color:#a5e7ff}}progress{{width:100%;accent-color:#6ee7b7}}li{{margin:8px 0}}small{{display:block;color:#bdc9d7;font-weight:normal}}label{{display:inline-block;margin:8px}}select,input{{font:inherit;padding:8px;background:#18222f;color:#e9eff5;border:1px solid #718096;border-radius:6px}}table{{border-collapse:collapse;width:100%;text-align:left}}th,td{{padding:12px;border-bottom:1px solid #304050;vertical-align:top}}.scroll{{overflow-x:auto}}[hidden]{{display:none!important}}</style><main>
<h1>SENTINEL</h1><p>{esc(a["project"])} · Engineering diagnostic</p>
<section><h2>{esc(verdict)}</h2><strong>{esc(overall if overall is not None else "Unscored")}</strong><p>Health index / 100 · Coverage {esc(coverage)}% · {len(blocker)} release blockers · {unknown_total} unassessed checks</p><p>Diagnostic only. Scores exclude unverified checks; they do not override release blockers. Claims require human review.</p></section>
<h2>Project discovery</h2><p>Route coverage: {coverage_html}</p><div class="grid">{inventory_cards}</div><h2>Code quality signals</h2><div class="grid">{quality_cards}</div><h2>Engineering domains</h2><div class="grid">{cards}</div><h2>Findings</h2><ul>{avoid or "<li>No confirmed findings recorded.</li>"}</ul><h2>All engineering checks</h2><p>Filter confirmed issues or unresolved evidence. No external requests.</p>
<label>Status <select id="status"><option value="">All</option>{''.join(f'<option>{esc(x)}</option>' for x in sorted(STATUS))}</select></label>
<label>Severity <select id="severity"><option value="">All</option>{''.join(f'<option>{esc(x)}</option>' for x in sorted(SEVERITY))}</select></label>
<label>Search <input id="search" type="search"></label><p id="visible" aria-live="polite"></p>
<div class="scroll"><table><thead><tr><th>Check</th><th>Status</th><th>Severity</th><th>Observation</th><th>Recommendation</th></tr></thead><tbody id="checks">{table_rows}</tbody></table></div>
<h2>Limitations</h2><ul>{limitations_html}</ul><h2>Reports and data</h2><ul>{links}<li><a href="scores.json">Scores JSON</a></li><li><a href="findings.json">All checks JSON</a></li></ul><p>Source fingerprint: {esc(inv["fingerprint"])}</p></main><script>
const status=document.getElementById('status'), severity=document.getElementById('severity'), search=document.getElementById('search');
const rows=Array.from(document.querySelectorAll('#checks tr'));
function filter(){{let count=0;for(const row of rows){{row.hidden=!!((status.value&&row.dataset.status!==status.value)||(severity.value&&row.dataset.severity!==severity.value)||!row.textContent.toLowerCase().includes(search.value.toLowerCase()));if(!row.hidden)count++;}}document.getElementById('visible').textContent=count+' of '+rows.length+' checks';}}
for(const el of [status,severity,search])el.addEventListener('input',filter);filter();
</script></html>'''
    (out/'dashboard.html').write_text(doc,encoding='utf-8')
    print(out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ['init','report','browser']:
        sp=sub.add_parser(action);sp.add_argument('--root',required=True)
        if action=='report': sp.add_argument('--run',required=True)
        if action=='browser':
            sp.add_argument('--url',required=True); sp.add_argument('--executable'); sp.add_argument('--authorized-local',action='store_true',required=True)
    cost=sub.add_parser('cost')
    for field in ['requests','input-tokens','output-tokens','input-rate','output-rate']:
        cost.add_argument('--'+field,required=True)
    args=parser.parse_args()
    if args.action=='cost':
        try:
            value=estimated_token_cost(args.requests,args.input_tokens,args.output_tokens,args.input_rate,args.output_rate)
            print(json.dumps({'estimated_cost':str(value),'basis':'Supplied rates per million tokens; excludes other charges'}))
            return 0
        except ValueError as e: parser.error(str(e))
    root=Path(args.root).resolve()
    if not root.is_dir(): parser.error('Project root must be a directory')
    try:
        if args.action=='init': init(root)
        elif args.action=='report': report(root,args.run)
        else:
            try: print(json.dumps(probe(args.url,args.executable),indent=2))
            except Exception:
                print('SENTINEL: browser probe failed; check authorized URL, Playwright and Chromium availability. Runtime NOT_VERIFIED.',file=sys.stderr)
                return 2
    except (ValueError,OSError,KeyError,TypeError,ImportError,RuntimeError) as e:
        print('SENTINEL:',e,file=sys.stderr);return 2
    return 0

if __name__=='__main__': sys.exit(main())
