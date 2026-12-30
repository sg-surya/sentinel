"""Explicit scenario calculator. Never infer live traffic or costs from source."""
import math

LIMIT=10**12
def number(value,name):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not 0<=value<=LIMIT or not math.isfinite(value):
        raise ValueError('Invalid scenario number: '+name)
    return value

def calculate(rows):
    if not isinstance(rows,list) or len(rows)>100:raise ValueError('Expected at most 100 workload scenarios')
    result=[]; names=set()
    for row in rows:
        name=row.get('journey','')
        if not isinstance(name,str) or not name.strip() or len(name)>120 or name in names:raise ValueError('Unique journey name required')
        names.add(name)
        basis=row.get('basis')
        if basis not in {'ESTIMATED','USER_SUPPLIED_MEASUREMENT'}:raise ValueError('Explicit workload evidence basis required')
        rationale=row.get('assumptions','')
        if not isinstance(rationale,str) or not rationale.strip():raise ValueError('Workload assumptions required')
        if basis=='USER_SUPPLIED_MEASUREMENT' and (not isinstance(row.get('measurement_reference'),str) or not row['measurement_reference'].strip()):raise ValueError('User-supplied measurements require sanitized measurement reference')
        sessions=number(row.get('daily_sessions'),'daily_sessions')
        frequency=number(row.get('invocations_per_session'),'invocations_per_session')
        before=row.get('current',{}); proposed=row.get('proposed')
        if proposed is not None and not isinstance(proposed,dict):raise ValueError('Invalid proposed workload')
        def daily(values):
            return {key:round(number(values.get(key),key)*sessions*frequency,4) for key in ('reads','writes')}
        baseline=daily(before); modeled=daily(proposed) if proposed is not None else None
        output={'journey':name,'basis':basis,'assumptions':rationale,'daily_sessions':sessions,'invocations_per_session':frequency,
                'per_invocation':{k:before[k] for k in ('reads','writes')},'daily_current':baseline,'daily_proposed':modeled,
                'monthly_current':{k:round(v*30,4) for k,v in baseline.items()}}
        if basis=='USER_SUPPLIED_MEASUREMENT':output['measurement_reference']=row['measurement_reference']
        if modeled is not None:
            output['monthly_proposed']={k:round(v*30,4) for k,v in modeled.items()}
            output['daily_difference']={k:round(baseline[k]-modeled[k],4) for k in baseline}
        result.append(output)
    return result
