"""Compare completed runs without mutating historical artifacts."""
import json
import re
from pathlib import Path

def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>20_000_000:raise ValueError('Invalid baseline artifact')
    return json.loads(path.read_text(encoding='utf-8'))

def compare(out,inv,summary,checks):
    root=out.parent.parent
    candidates=[]
    for run in root.iterdir():
        if run==out.parent or run.is_symlink() or not run.is_dir() or not re.fullmatch(r'\d{8}T\d{6}Z-[0-9a-f]{8}',run.name):continue
        if run.name[:16]>out.parent.name[:16]:continue
        for report in run.glob('report-*'):
            if report.is_symlink() or not report.is_dir() or not re.fullmatch(r'report-[0-9a-f]{8}',report.name):continue
            if any(not (report/n).is_file() or (report/n).is_symlink() for n in ('scores.json','findings.json','dashboard.html')):continue
            candidates.append(((report/'dashboard.html').stat().st_mtime,report))
    for _,report in sorted(candidates,reverse=True):
        try:
            old=read(report/'scores.json'); oldinv=read(report.parent/'inventory.json'); findings=read(report/'findings.json')
            if not old.get('fingerprint') or old['fingerprint']!=oldinv.get('fingerprint') or findings.get('fingerprint')!=old['fingerprint']:continue
            previous={x['id']:x['status'] for x in findings['checks']}
            if not previous:continue
            current={x['id']:x['status'] for x in checks}
            version=oldinv.get('engine_version')
            same_version=version==inv.get('engine_version')
            comparable=same_version and set(previous)==set(current) and old.get('project_scope')==summary.get('project_scope') and all((previous[k] in {'PASS','FAIL','PARTIAL'})==(current[k] in {'PASS','FAIL','PARTIAL'}) and (previous[k]=='NOT_APPLICABLE')==(current[k]=='NOT_APPLICABLE') for k in current)
            changes=[{'id':k,'before':previous.get(k,'NOT_PRESENT'),'after':current.get(k,'NOT_PRESENT')} for k in sorted(set(previous)|set(current)) if previous.get(k)!=current.get(k)]
            data={'baseline':str(report.relative_to(root)),'baseline_engine':version,'current_engine':inv.get('engine_version'),'same_source_fingerprint':old['fingerprint']==inv['fingerprint'],'score_comparable':comparable,
                  'before':{'health':old.get('overall'),'coverage':old.get('coverage'),'verdict':old.get('verdict')},'after':{'health':summary.get('overall'),'coverage':summary.get('coverage'),'verdict':summary.get('verdict')},'status_changes':changes,
                  'before_inventory':{'local_import_edges':len(oldinv.get('local_import_edges',[])),'operation_counts':oldinv.get('deep_operations',{}).get('counts',{})},
                  'after_inventory':{'local_import_edges':len(inv.get('local_import_edges',[])),'operation_counts':inv.get('deep_operations',{}).get('counts',{})},
                  'note':'Status transitions are not proof of fixes or regressions. Different engine, applicability or assessed check sets prohibit numerical score delta. Static operation counts never represent runtime savings.'}
            if comparable and isinstance(old.get('overall'),(int,float)) and isinstance(summary.get('overall'),(int,float)):data['health_delta']=round(summary['overall']-old['overall'],1)
            break
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    else:return None
    (out/'comparison.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    lines=['# Historical comparison','',f"Baseline: `{data['baseline']}`",f"Engine: {version} → {data['current_engine']}",f"Same source fingerprint: {data['same_source_fingerprint']}",'',data['note'],'','| Measure | Before | After |','|---|---|---|']
    for k in ('health','coverage','verdict'):lines.append(f"| {k} | {data['before'][k]} | {data['after'][k]} |")
    lines.append(f"\nNumeric health delta: {data.get('health_delta','Not comparable')}")
    lines+=['','## Inventory changes (analyzer coverage may differ)',f"Local import edges: {data['before_inventory']['local_import_edges']} → {data['after_inventory']['local_import_edges']}",'See comparison.json for operation counts.','','## Check status changes','| Check | Before | After |','|---|---|---|']
    lines.extend(f"| {r['id']} | {r['before']} | {r['after']} |" for r in changes)
    if not changes:lines.append('| No status changes | — | — |')
    (out/'reports'/'15-comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return data
