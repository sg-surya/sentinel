"""Bounded lexical import reachability, never an execution graph."""
from collections import defaultdict, Counter, deque

def route_operations(inv, files, max_depth=8, max_nodes=200, max_routes=500):
    edges=defaultdict(set); unresolved=defaultdict(int)
    for edge in inv.get('local_import_edges',[]):
        if edge.get('target'):edges[edge['path']].add(edge['target'])
        else:unresolved[edge['path']]+=1
    results=[]; cached={}
    routes=inv.get('coverage_candidates',[])
    for r in routes[:max_routes]:
        start=r['path']
        if start not in cached:
            queue=deque([(start,0)]); seen={start}; truncated=False
            while queue:
                path,depth=queue.popleft()
                for target in sorted(edges[path]-seen):
                    if depth>=max_depth or len(seen)>=max_nodes:
                        truncated=True;continue
                    seen.add(target);queue.append((target,depth+1))
            counts=Counter()
            modules=[]
            for path in sorted(seen):
                if files.get(path):
                    counts.update(files[path])
                    modules.append({'path':path,'counts':dict(files[path])})
            modules.sort(key=lambda x:(-sum(x['counts'].values()),x['path']))
            cached[start]={'direct_counts':dict(files.get(start,{})),'reachable_counts':dict(counts),'reachable_files':len(seen),
                           'unresolved_edges':sum(unresolved[p] for p in seen),'truncated':truncated,'top_operation_modules':modules[:10]}
        results.append({'candidate_id':r.get('candidate_id'),'path':start,'pattern':r.get('pattern'),'method':r.get('method'),**cached[start]})
    return {'routes':results,'omitted_routes':max(0,len(routes)-max_routes),'max_depth':max_depth,'max_nodes':max_nodes,
            'basis':'Unique source files reachable through lexical local imports; not executed operations. Shared modules overlap between routes; never sum route totals. Framework layouts, type-only imports, conditional execution and dynamic imports may be misrepresented.'}
