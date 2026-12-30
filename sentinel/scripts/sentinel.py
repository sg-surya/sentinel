#!/usr/bin/env python3
"""SENTINEL v1.3.0-rc.1: local inventory and evidence-linked report generator."""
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
from discovery import Discovery, config_aliases
from quality import Quality
from database import Database
from security import Security
from browser_probe import WebSignals, probe
from features import Features, estimated_token_cost
from scope import profile
from dashboard import render_dashboard
from safe_source import excerpt, redact_lines
from deep_audit import DeepAudit
from workload import calculate
from execution import plan, run_script

ENGINE_VERSION = "1.3.0-rc.1"

REGISTRY = Path(__file__).resolve().parents[1] / 'assets' / 'checks.json'
SKIP = {'.git','.sentinel','node_modules','dist','build','coverage','.next','.nuxt','.venv','venv','__pycache__','.cache','.turbo','.idea','.vscode','.agents','.claude','.cursor','.opencode','.windsurf','.gemini'}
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
    dep=set(); scanner=Discovery(); quality=Quality(); database=Database(); security=Security(); web=WebSignals(); features=Features(); deep=DeepAudit()
    skipped=[]; manifests=[]; total=0; loc=0; files=[]
    locks=[]; configs=[]; asset_count=0; alias_configs={}
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(base)/d).is_symlink() and not re.fullmatch(r'brag-output(?:-\d{4}-\d{2}-\d{2}-\d{6})?',d))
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
            if rel in {'tsconfig.json','jsconfig.json'}:
                try: alias_configs[rel]=config_aliases(json.loads(raw))
                except (ValueError,TypeError): pass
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
                deep.inspect(rel,src)
            if name=='package.json':
                try:
                    m=json.loads(src)
                    groups={}
                    for key in ['dependencies','devDependencies','peerDependencies','optionalDependencies']:
                        if isinstance(m.get(key),dict):
                            names_in_group=sorted(x for x in m[key] if re.fullmatch(r'[A-Za-z0-9@_./-]{1,200}',x))
                            dep.update(names_in_group); groups[key]=names_in_group
                    manifest_scripts=m.get('scripts',{})
                    manager=m.get('packageManager','')
                    manager=manager.split('@',1)[0] if isinstance(manager,str) else ''
                    manifests.append({'path':rel,'package_manager':manager if manager in {'npm','pnpm','yarn','bun'} else 'unknown','scripts':sorted(manifest_scripts) if isinstance(manifest_scripts,dict) else [],'dependency_groups':groups})
                except (ValueError,TypeError,AttributeError): skipped.append(rel)
    details=scanner.finalize(dep,alias_configs.get("tsconfig.json",alias_configs.get("jsconfig.json",[])))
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
    inv['project_profile']=profile(inv)
    inv['deep_operations']=deep.finalize(inv)
    inv['verification_plan']=plan(manifests,locks)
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

def progress(folder,stage,message):
    print('SENTINEL | '+message,file=sys.stderr,flush=True)
    if folder:
        # Append only to the run's own progress file; never follow a symlink.
        target=folder/'progress.jsonl'
        if target.is_symlink(): raise ValueError('Refusing symlink progress file')
        with target.open('a',encoding='utf-8') as handle:
            handle.write(json.dumps({'stage':stage,'message':message},ensure_ascii=False)+'\n')

def init(root):
    progress(None,'discovery','Discovering application files and integrations')
    inv=fingerprint_and_inventory(root)
    run=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    folder=safe_dir(root,run,True)
    inv.update(run_id=run,engine_version=ENGINE_VERSION)
    write(folder/'inventory.json',inv)
    progress(folder,'profile','Inventory and project profile ready; review scope and evidence')
    results=[{'id':c['id'],'status':'NOT_VERIFIED','observation':'','evidence':[],
              'severity':'info','impact':'','recommendation':'','verification':''} for d in registry() for c in d['checks']]
    write(folder/'assessment.json',{'version':ENGINE_VERSION,'run_id':run,'fingerprint':inv['fingerprint'],'project':root.name,
         'discovery_summary':'','confirmed_routes':[],'confirmed_endpoints':[],'confirmed_entities':[],'feature_matrix':[{'candidate_id':r['candidate_id'],'pattern':r.get('pattern',''),'expected_behavior':'','observed_behavior':'','status':'NOT_VERIFIED','evidence':[]} for r in inv.get('coverage_candidates',[]) if r.get('kind')=='page'],
         'scope':{'project_type':inv['project_profile']['project_type'],'database_status':'UNCONFIRMED','database_reason':'','database_evidence':[]},
         'coverage_map':inv['coverage_candidates'],'confirmed_components':[],'confirmed_integrations':[],'confirmed_http_requests':[],'detailed_findings':[],'workload_scenarios':[],'limitations':list(inv['limitations']),'checks':results})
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
    fresh=inv.get('engine_version') in {'1.1.1-rc.1','1.2.0-rc.1',ENGINE_VERSION}
    deep_run=inv.get('engine_version') in {'1.2.0-rc.1',ENGINE_VERSION}
    if fresh and (inv.get('run_id')!=run or a.get('run_id')!=run or a.get('version')!=inv.get('engine_version')):
        raise ValueError('Assessment belongs to a different run; initialize and inspect again')
    receipt_path=folder/'inspections.jsonl'
    if receipt_path.is_symlink(): raise ValueError('Refusing symlink inspection receipts')
    receipts=[json.loads(line) for line in receipt_path.read_text(encoding='utf-8').splitlines() if line] if receipt_path.is_file() else []
    def validate_source_receipts(items):
        if not fresh: return
        for ev in items:
            if ev.get('method','').lower() not in {'source_inspection','static','source','source_review'}: continue
            ref=ev.get('reference','').replace('\\','/')
            m=re.fullmatch(r'(.+?)(?::(\d+)(?:-(\d+))?)?',ref)
            if not m: raise ValueError('Source evidence requires a project-relative file and optional line range')
            file,first,last=m.groups()
            if not any(isinstance(r,dict) and r.get('run_id')==run and r.get('path')==file and (not first or r['start']<=int(first)<=int(last or first)<=r['end']) for r in receipts):
                raise ValueError('Source evidence missing current-run inspection receipt: '+file)

    verification_path=folder/'verification.jsonl'
    if verification_path.is_symlink(): raise ValueError('Refusing symlink verification receipts')
    executions=[json.loads(line) for line in verification_path.read_text(encoding='utf-8').splitlines() if line] if verification_path.is_file() else []
    executions=[r for r in executions if isinstance(r,dict) and r.get('run_id')==run]
    def executed(script):
        return next((r.get('status')=='PASS' for r in reversed(executions) if r.get('script')==script),False)
    if inv['fingerprint']!=a['fingerprint'] or fingerprint_and_inventory(root)['fingerprint']!=inv['fingerprint']:
        raise ValueError('Source changed or evidence candidate mismatch. Start a fresh audit.')
    scope=a.get('scope',{})
    scope_status=scope.get('database_status','UNCONFIRMED')
    if scope_status not in {'UNCONFIRMED','APPLICABLE','NOT_APPLICABLE'}: raise ValueError('Invalid database scope')
    project_profile=inv.get('project_profile') or profile(inv)
    if scope_status=='NOT_APPLICABLE':
        if project_profile['database_indicators']: raise ValueError('Database indicators present; reconcile them before excluding database domain')
        if not scope.get('database_reason','').strip() or not valid_evidence(scope.get('database_evidence')):
            raise ValueError('Database scope exclusion requires justification and evidence')
        validate_source_receipts(scope['database_evidence'])
    progress(folder,'validation','Validating assessment evidence and source fingerprint')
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
            validate_source_receipts(c['evidence'])
        if status in {'NOT_APPLICABLE','BLOCKED'} and not c.get('observation','').strip():
            raise ValueError('Justification required: '+cid)
        if status in {'FAIL','PARTIAL'} and (not c.get('recommendation','').strip() or not c.get('impact','').strip()):
            raise ValueError('Impact and recommendation required: '+cid)
        if deep_run and status=='PASS' and cid in {'OPS-01','OPS-02','SEC-02','UX-01','UX-04','PRF-02','AIF-01','AIF-02','AIF-03'}:
            runtime=any(isinstance(ev,dict) and ev.get('method','').lower() in {'runtime','browser','browser_probe','test','integration_test','e2e','measurement','executed_test','http_probe'} for ev in c.get('evidence',[]))
            # Agent-reported runtime is still not independently attested. Build/tests require current-run script receipt.
            supported={p['id'] for p in inv.get('verification_plan',[]) if p.get('supported')}
            if cid=='OPS-01' and 'build' in supported:runtime=executed('build')
            if cid=='OPS-02' and 'test' in supported:runtime=executed('test')
            if not runtime:
                c={**c,'status':'PARTIAL','observation':c['observation']+' Runtime evidence is missing; this is not a complete pass.',
                   'impact':c.get('impact') or 'Release behavior remains unverified.',
                   'recommendation':c.get('recommendation') or 'Execute the relevant authorized checks in an isolated synthetic environment.',
                   'verification':c.get('verification') or 'Record current-run results and coverage.'}
        if scope_status=='NOT_APPLICABLE' and cid.startswith('DAT-'):
            c={**c,'status':'NOT_APPLICABLE','severity':'info','observation':scope['database_reason'],
               'evidence':scope['database_evidence'],'impact':'','recommendation':'','verification':''}
        records[cid]=c
    if set(records)!=expected: raise ValueError('Missing checks')
    coverage_rows=a.get('coverage_map',[])
    if 'coverage_candidates' in inv:
        expected_routes={r['candidate_id'] for r in inv.get('coverage_candidates',[])}
        seen_routes=set()
        route_index={x['candidate_id']:x for x in inv.get('coverage_candidates',[])}
        for r in coverage_rows:
            cid=r.get('candidate_id')
            if cid:
                if cid in seen_routes: raise ValueError('Duplicate coverage candidate: '+cid)
                seen_routes.add(cid)
                if deep_run and cid in route_index and any(r.get(k)!=route_index[cid].get(k) for k in ('path','pattern','kind','method','line')):raise ValueError('Route candidate identity changed; retain original and add confirmed route separately')
            if deep_run and r.get('static_status') in {'PASS','PARTIAL','FAIL'}:
                if not valid_evidence(r.get('evidence')):raise ValueError('Static route evidence required')
                validate_source_receipts(r['evidence'])
                target=route_index.get(cid,r)
                # A blanket inspection of a layout or another endpoint is not route-file review.
                direct=any(isinstance(x,dict) and x.get('run_id')==run and x.get('path')==target.get('path') and x.get('start',0)<=target.get('line',1)<=x.get('end',0) for x in receipts)
                cited=any(ev.get('method','').lower() in {'source_inspection','static','source','source_review'} and (ev['reference'].replace('\\','/')==target.get('path') or ev['reference'].replace('\\','/').startswith(str(target.get('path'))+':')) for ev in r.get('evidence',[]))
                if not direct or not cited:
                    r['static_status']='NOT_VERIFIED'
                    r['reason']='No current-run inspection covering this route declaration.'
            for key in ('static_status','runtime_status'):
                status=r.get(key,'NOT_VERIFIED')
                if status not in STATUS: raise ValueError('Invalid route coverage status')
                if status in {'PASS','FAIL','PARTIAL'} and not valid_evidence(r.get('evidence')):
                    raise ValueError('Route coverage status requires structured evidence: '+str(cid))
                if status in {'PASS','FAIL','PARTIAL'}: validate_source_receipts(r['evidence'])
                if key=='runtime_status' and status in {'PASS','FAIL','PARTIAL'} and not any(
                    ev.get('method','').lower() in {'runtime','browser','browser_probe','test','integration_test','e2e','measurement','executed_test','http_probe'} for ev in r.get('evidence',[])):
                    raise ValueError('Runtime route status requires runtime evidence: '+str(cid))
                if status in {'NOT_APPLICABLE','BLOCKED'} and not r.get('reason','').strip():
                    raise ValueError('Route coverage status requires reason: '+str(cid))
        if expected_routes-seen_routes: raise ValueError('Missing coverage candidates; retain and mark false positives NOT_APPLICABLE')
    features=a.get('feature_matrix',[])
    if deep_run:
        expected_features={r['candidate_id'] for r in inv.get('coverage_candidates',[]) if r['kind']=='page'}
        actual_features=[r.get('candidate_id') for r in features if r.get('candidate_id')]
        if expected_features-set(actual_features) or len(actual_features)!=len(set(actual_features)):raise ValueError('Retain each discovered feature row exactly once')
    for row in features:
        status=row.get('status','NOT_VERIFIED')
        if status not in STATUS: raise ValueError('Invalid feature status')
        if status in {'PASS','FAIL','PARTIAL'} and not valid_evidence(row.get('evidence')):
            raise ValueError('Feature status requires structured evidence')
        if status in {'PASS','FAIL','PARTIAL'}: validate_source_receipts(row['evidence'])
        if deep_run and status=='PASS' and not any(ev.get('method','').lower() in {'runtime','browser','browser_probe','test','integration_test','e2e','measurement','executed_test','http_probe'} for ev in row.get('evidence',[])):
            row['status']='PARTIAL';row['reason']='No runtime journey evidence; static review only.'
        if status in {'NOT_APPLICABLE','BLOCKED'} and not row.get('reason','').strip():
            raise ValueError('Feature status requires reason')
    detailed=a.get('detailed_findings',[])
    if not isinstance(detailed,list) or len(detailed)>500: raise ValueError('At most 500 detailed findings allowed')
    finding_ids=set()
    for item in detailed:
        if not isinstance(item,dict) or not re.fullmatch(r'F-[A-Za-z0-9_-]{1,40}',item.get('id','')) or item['id'] in finding_ids:
            raise ValueError('Detailed findings require unique F- identifiers')
        finding_ids.add(item['id'])
        if item.get('check_id') not in expected or item.get('severity') not in SEVERITY or item.get('status') not in {'CONFIRMED','SUSPECTED'}:
            raise ValueError('Detailed finding requires check, severity and confidence')
        if not all(isinstance(item.get(k),str) and item[k].strip() for k in ('title','observation','impact','recommendation','verification')):
            raise ValueError('Detailed finding requires concrete observation, impact, fix and verification')
        if not valid_evidence(item.get('evidence')):raise ValueError('Detailed finding requires evidence')
        validate_source_receipts(item['evidence'])
    scenarios=calculate(a.get('workload_scenarios',[]))
    if scope_status=='NOT_APPLICABLE' and scenarios:raise ValueError('Database workload scenarios cannot be supplied for excluded database scope')
    def clean_text(value):
        return '\n'.join(redact_lines(value)) if isinstance(value,str) else value
    for record in records.values():
        for key in ('observation','impact','recommendation','verification'):
            record[key]=clean_text(record.get(key,''))
    for row in coverage_rows:
        for key in ('reason','expected_access'):
            if key in row: row[key]=clean_text(row[key])
    for row in features:
        for key in ('expected_behavior','observed_behavior','reason'):
            if key in row: row[key]=clean_text(row[key])
    for item in detailed:
        for key in ('title','observation','impact','recommendation','verification'):
            item[key]=clean_text(item[key])
    for item in scenarios:
        for key in ('journey','assumptions','measurement_reference'):
            if key in item:item[key]=clean_text(item[key])
    a['discovery_summary']=clean_text(a.get('discovery_summary',''))
    a['limitations']=[clean_text(x) for x in a.get('limitations',[])]
    scope['database_reason']=clean_text(scope.get('database_reason',''))
    def coverage_metric(key):
        applicable=[r for r in coverage_rows if r.get(key,'NOT_VERIFIED')!='NOT_APPLICABLE']
        assessed=sum(r.get(key) in {'PASS','FAIL','PARTIAL'} for r in applicable)
        return {'total':len(applicable),'assessed':assessed,'percentage':round(100*assessed/len(applicable),1) if applicable else None}
    route_coverage={'static':coverage_metric('static_status'),'runtime':coverage_metric('runtime_status')}

    ranges=collections.defaultdict(list)
    for r in receipts:
        if isinstance(r,dict) and r.get('run_id')==run and isinstance(r.get('start'),int) and isinstance(r.get('end'),int):
            ranges[r['path']].append((r['start'],r['end']))
    source_lengths={r['path']:r['lines'] for r in inv.get('source_files',[])}
    inspected_lines=0; inspected_files=0
    for path,intervals in ranges.items():
        if path not in source_lengths:continue
        end=0
        for first,last in sorted(intervals):
            first=max(1,first); last=min(source_lengths[path],last)
            if last>=first and last>end:
                inspected_lines+=last-max(end+1,first)+1;end=last
        if end:inspected_files+=1
    inspection_coverage={'files':inspected_files,'total_files':len(source_lengths),'lines':inspected_lines,'total_lines':sum(source_lengths.values())}
    # Avoid overwriting prior outputs; report versions remain separate.
    out=folder/('report-'+uuid.uuid4().hex[:8]); out.mkdir()
    reports=out/'reports'; reports.mkdir()
    discovery=['# Project discovery',f"Project: {md(a['project'])}",f"Fingerprint: {inv['fingerprint']}",
        f"Source files: {inv['source_file_count']} · Source lines: {inv['source_lines']} · Package names: {len(inv['dependencies'])}",
        '## Confirmed discovery',a.get('discovery_summary','') or 'Not yet reconciled by agent.']
    discovery+=['## Confirmed discovery counts','| Category | Records |','|---|---:|']
    for key in ['confirmed_routes','confirmed_endpoints','confirmed_entities','confirmed_components','confirmed_integrations','confirmed_http_requests']:
        discovery.append(f"| {key.replace('_',' ').title()} | {len(a.get(key,[]))} |")
    discovery+=['## Project profile',md(scope.get('project_type') or project_profile['project_type']),
                'Database scope: '+scope_status.replace('_',' ').title(),
                '## Route coverage (agent-recorded, not independently verified)',
                '| Pattern | Kind | Static | Runtime | Access | Source |','|---|---|---|---|---|---|']
    discovery.extend(f"| {md(r.get('pattern',''))} | {md(r.get('kind',''))} | {md(r.get('static_status','NOT_VERIFIED'))} | {md(r.get('runtime_status','NOT_VERIFIED'))} | {md(r.get('expected_access','UNKNOWN'))} | {md(r.get('path',''))} |" for r in coverage_rows[:200])
    if len(coverage_rows)>200: discovery.append(f"Additional {len(coverage_rows)-200} rows in assessment.json.")
    discovery+=['## Evidence','See the run-level [inventory.json](../../inventory.json) and [assessment.json](../../assessment.json) for the complete candidate and feature records. Candidate counts are not confirmed defects.']
    (reports/'00-project-discovery.md').write_text('\n'.join(discovery)+'\n',encoding='utf-8')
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
            if status in {'FAIL','PARTIAL'}: issues.append({**r,'title':spec['title']})
            lines.append(f"| {r['id']} {spec['title']} | {status} | {r['severity']} | {md(r['observation'])} |")
        for r in rs:
            if not (r['evidence'] or r['impact'] or r['recommendation'] or r['verification']): continue
            lines += ['', '## '+r['id']]
            if r['evidence']:
                lines += ['Evidence:']+['- '+md(ev.get('method',''))+': '+md(ev.get('reference','')) for ev in r['evidence']]
            for key in ('impact','recommendation','verification'):
                if r.get(key): lines.append(key.title()+': '+md(r[key]))
        if d['id']=='code-quality' and inv.get('quality_candidates'):
            q=inv['quality_candidates']
            lines.extend(['','## Static quality metrics (candidates, not confirmed defects)','| Metric | Value |','|---|---:|'])
            lines.extend(f"| {md(k.replace('_',' '))} | {md(v)} |" for k,v in q['metrics'].items())
            lines.extend(['','### Largest file candidates','| File | Lines |','|---|---:|'])
            lines.extend(f"| {md(r['path'])} | {r['physical_lines']} |" for r in q.get('largest_files',[])[:10])
        if d['id']=='database-engineering' and applicable:
            lines.extend(['','## Database signals (candidates)','| Metric | Value |','|---|---:|'])
            lines.extend(f"| {md(k.replace('_',' '))} | {md(v)} |" for k,v in inv.get('database_candidates',{}).get('metrics',{}).items())
        if d['id'] in {'security-audit','ui-ux-audit','performance-audit','functionality-audit','api-ai-cost-audit'} and applicable:
            key={'security-audit':'security_candidates','ui-ux-audit':'web_candidates','performance-audit':'web_candidates',
                 'functionality-audit':'feature_api_candidates','api-ai-cost-audit':'feature_api_candidates'}[d['id']]
            counts=inv.get(key,{}).get('counts',{})
            # Keep only relevant counters for overlapping domains; raw evidence lives once in inventory.
            selections={'ui-ux-audit':{'image_missing_alt_candidate','unlabelled_input_candidate','error_marker','loading_marker'},
                        'performance-audit':{'lazy_loading_marker','loading_marker'},
                        'functionality-audit':{'placeholder_candidate','synthetic_delay_candidate','persistence_marker'},
                        'api-ai-cost-audit':{'request_candidate','timeout_marker','retry_marker','quota_marker'}}
            selected=selections.get(d['id'],set(counts))
            lines.extend(['','## Relevant static signals (not confirmed defects)'])
            lines.extend('- '+md(k.replace('_',' '))+': '+str(v) for k,v in counts.items() if k in selected)
            if not any(k in selected for k in counts): lines.append('No matching static signals; this is not proof of absence.')
        if applicable:
            lines.extend(['','Full candidate evidence is stored in [inventory.json](../../inventory.json). Review candidate signals before treating them as issues.'])
            (reports/f"{idx:02}-{d['id']}.md").write_text('\n'.join(lines)+'\n',encoding='utf-8')
        else:
            scores[-1]['scope_note']='No applicable checks: '+(scope.get('database_reason') if d['id']=='database-engineering' and scope_status=='NOT_APPLICABLE' else 'All checks justified as not applicable')
    discovery_gaps=[]
    if not a.get('discovery_summary','').strip(): discovery_gaps.append('Discovery has not been reconciled')
    if any(r.get(k,'NOT_VERIFIED') in {'NOT_VERIFIED','BLOCKED','PARTIAL','FAIL'} for r in coverage_rows for k in ('static_status','runtime_status')):
        discovery_gaps.append('Unresolved route or endpoint coverage')
    if any(r.get('status','NOT_VERIFIED') not in {'PASS','NOT_APPLICABLE'} for r in features):
        discovery_gaps.append('Unresolved feature journey evidence')
    latest_execution={r.get('script'):r for r in executions}
    blocker.extend('EXEC-'+script.upper() for script in ('build','test') if latest_execution.get(script,{}).get('status')=='FAIL')
    mandatory_gap.extend('EXEC-'+script.upper() for script in ('build','test') if latest_execution.get(script,{}).get('status')=='TIMEOUT')
    blocker.extend(x['id'] for x in detailed if x['status']=='CONFIRMED' and x['severity']=='critical')
    if any(x['status']=='SUSPECTED' and x['severity'] in {'critical','high'} for x in detailed):other_gap.append('Unresolved high-risk candidates')
    if deep_run and not detailed and any(r['status'] in {'FAIL','PARTIAL'} for r in records.values()):discovery_gaps.append('Individual risk register not populated')
    if any(x['status']=='CONFIRMED' for x in detailed):other_gap.append('Detailed confirmed findings')
    verdict='NO-GO' if blocker else 'INCONCLUSIVE' if mandatory_gap or discovery_gaps or not assessed_total else 'REVIEW REQUIRED' if other_gap else 'GO CANDIDATE'
    vals=[s['score'] for s in scores if s['score'] is not None]
    overall=round(sum(vals)/len(vals),1) if vals else None
    coverage=round(100*assessed_total/applicable_total,1) if applicable_total else None
    summary={'engine_version':inv.get('engine_version'),'run_id':run,'verdict':verdict,'overall':overall,'coverage':coverage,'domains':scores,'blockers':blocker,
             'mandatory_gaps':mandatory_gap,'discovery_gaps':discovery_gaps,'project_scope':{'project_type':scope.get('project_type',project_profile['project_type']),'database_status':scope_status,'database_reason':scope.get('database_reason','')},'unknown_checks':unknown_total,'route_coverage':route_coverage,'limitations':a.get('limitations',[]),'fingerprint':inv['fingerprint'],'inspection_coverage':inspection_coverage,'verification_results':executions,'source_inspection_receipts':sum(isinstance(r,dict) and r.get('run_id')==run for r in receipts)}
    write(out/'scores.json',summary)
    write(out/'findings.json',{'schema_version':ENGINE_VERSION,'fingerprint':inv['fingerprint'],'checks':check_rows,'detailed_findings':detailed})
    (reports/'09-executive-summary.md').write_text('# Executive summary\n\n'+f'**{verdict}**\n\nHealth index: {overall} · Coverage: {coverage}%\n\nCurrent-run source inspection receipts: {summary["source_inspection_receipts"]}\n\nSource review: {inspected_files}/{len(source_lengths)} files; {inspected_lines}/{sum(source_lengths.values())} distinct lines. Runtime route coverage: {route_coverage["runtime"]["percentage"]}%.\n\nScores are diagnostic, not a production guarantee. Evidence content is not independently verified by this script.\n\n'+
      '\n'.join(f"- {s['domain']}: {s['score'] if s['score'] is not None else 'Unscored'} / 100 ({s['assessed']}/{s['applicable']} assessed)" if s['applicable'] else f"- {s['domain']}: Not applicable — {s.get('scope_note','')} " for s in scores)+'\n\nBlockers: '+', '.join(blocker)+'\nMandatory gaps: '+', '.join(mandatory_gap)+'\nDiscovery gaps: '+', '.join(discovery_gaps)+'\n\nLimitations:\n'+ '\n'.join('- '+x for x in a.get('limitations',[])),encoding='utf-8')
    issues.sort(key=lambda r:['critical','high','medium','low','info'].index(r['severity']))
    (reports/'10-recommendations.md').write_text('# Recommendations\n\n'+('No confirmed issues recorded. This does not prove absence of defects.' if not issues else '\n\n'.join(f"## {r['id']} — {r['severity']}\n{r['recommendation']}\n\nImpact: {r['impact']}\n\nVerify: {r['verification']}" for r in issues)),encoding='utf-8')
    from deep_report import write_deep_reports
    deep_data=write_deep_reports(out,inv,summary,detailed,scenarios)
    from comparison import compare
    deep_data["comparison"]=compare(out,inv,summary,check_rows)
    render_dashboard(out,inv,a,summary,check_rows,issues,deep_data)
    progress(folder,'complete','Dashboard and concise engineering reports generated')
    print(out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ['init','report','browser']:
        sp=sub.add_parser(action);sp.add_argument('--root',required=True)
        if action=='report': sp.add_argument('--run',required=True)
        if action=='browser':
            sp.add_argument('--url',required=True); sp.add_argument('--executable'); sp.add_argument('--authorized-local',action='store_true',required=True)
    inspect=sub.add_parser('inspect')
    inspect.add_argument('--root',required=True);inspect.add_argument('--run',required=True)
    inspect.add_argument('--file',required=True);inspect.add_argument('--start',type=int,default=1);inspect.add_argument('--end',type=int,default=80)
    verify=sub.add_parser('verify')
    verify.add_argument('--root',required=True);verify.add_argument('--run',required=True)
    verify.add_argument('--check',required=True);verify.add_argument('--authorized-local',action='store_true',required=True)
    verify.add_argument('--timeout',type=int,default=90)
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
        elif args.action=='verify':
            if not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{8}',args.run) or not 1<=args.timeout<=180: raise ValueError('Invalid run or timeout')
            folder=safe_dir(root,args.run)
            if (folder/'inventory.json').is_symlink():raise ValueError('Refusing symlink inventory')
            inv=load(folder/'inventory.json')
            if inv.get('run_id')!=args.run or fingerprint_and_inventory(root)['fingerprint']!=inv['fingerprint']:raise ValueError('Start a fresh audit before execution')
            target=folder/'verification.jsonl'
            if target.is_symlink():raise ValueError('Refusing symlink verification receipts')
            result=run_script(root,folder,args.run,args.check,args.timeout)
            with target.open('a',encoding='utf-8') as f:f.write(json.dumps(result)+'\n')
            print(json.dumps(result))
        elif args.action=='inspect':
            if not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{8}',args.run): raise ValueError('Invalid run id')
            folder=safe_dir(root,args.run)
            if not folder.is_dir() or (folder/'inventory.json').is_symlink() or not (folder/'inventory.json').is_file(): raise ValueError('Run not initialized')
            result=excerpt(root,args.file,args.start,args.end)
            receipt=folder/'inspections.jsonl'
            if receipt.is_symlink(): raise ValueError('Refusing symlink inspection receipts')
            with receipt.open('a',encoding='utf-8') as f:
                f.write(json.dumps({'run_id':args.run,**{k:result[k] for k in ('path','start','end')}})+'\n')
            print(json.dumps(result,ensure_ascii=False))
        else:
            try: print(json.dumps(probe(args.url,args.executable),indent=2))
            except Exception:
                print('SENTINEL: browser probe failed; check authorized URL, Playwright and Chromium availability. Runtime NOT_VERIFIED.',file=sys.stderr)
                return 2
    except (ValueError,OSError,KeyError,TypeError,ImportError,RuntimeError) as e:
        print('SENTINEL:',e,file=sys.stderr);return 2
    return 0

if __name__=='__main__': sys.exit(main())
