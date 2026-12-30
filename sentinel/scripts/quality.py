"""Bounded, deterministic source quality heuristics; never execute project code."""
from collections import Counter, defaultdict
import hashlib
import re
from discovery import JS, uncomment, package_root

WINDOW=8
MAX_WINDOWS=150_000
MAX_GROUP_OCCURRENCES=12
MAX_GROUPS=100
MAX_FILE_LINES=100_000
MAX_DETAIL_ROWS=200

def digest_lines(lines):
    return hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()

def strongly_connected(nodes, edges):
    """Iterative Kosaraju SCC; avoid stack-limit issues on large graphs."""
    adj={n:set() for n in nodes}; rev={n:set() for n in nodes}
    for a,b in edges:
        if a in adj and b in adj: adj[a].add(b);rev[b].add(a)
    seen=set();order=[]
    for root in sorted(nodes):
        if root in seen: continue
        seen.add(root);stack=[(root,iter(sorted(adj[root])))]
        while stack:
            node,children=stack[-1]
            nxt=next(children,None)
            if nxt is None: order.append(node);stack.pop()
            elif nxt not in seen: seen.add(nxt);stack.append((nxt,iter(sorted(adj[nxt]))))
    seen=set();out=[]
    for root in reversed(order):
        if root in seen: continue
        seen.add(root);stack=[root];group=[]
        while stack:
            node=stack.pop();group.append(node)
            for nxt in sorted(rev[node],reverse=True):
                if nxt not in seen: seen.add(nxt);stack.append(nxt)
        if len(group)>1 or root in adj[root]: out.append(sorted(group))
    return sorted(out)

class Quality:
    def __init__(self):
        self.windows=defaultdict(list);self.occurrence_counts=Counter()
        self.files=[];self.window_count=0;self.partial_files=[];self.eligible_lines=0
        self.warnings=[]
    def inspect(self,path,src):
        suffix='.'+path.rsplit('.',1)[-1] if '.' in path else ''
        if suffix not in JS: return
        s=uncomment(src)
        physical=s.splitlines()
        normalized=[]
        for i,l in enumerate(physical,1):
            # Strip only surrounding whitespace; don't normalize strings or token values.
            v=l.strip()
            if v and not re.fullmatch(r'[{}();,\[\]]+',v): normalized.append((i,v))
        self.eligible_lines+=len(normalized)
        # Raw decision keyword count is a density signal, NOT cyclomatic complexity.
        # Mask strings so literal text doesn't inflate keyword counts.
        code=re.sub(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`""",' ',s)
        decisions=len(re.findall(r'\b(?:if|else\s+if|for|while|case|catch)\b|&&|\|\|',code))
        self.files.append({'path':path,'physical_lines':len(physical),'eligible_lines':len(normalized),
                           'decision_token_candidates':decisions,'large_file_candidate':len(physical)>=400})
        if len(normalized)>MAX_FILE_LINES:
            self.partial_files.append(path); return
        for offset in range(max(0,len(normalized)-WINDOW+1)):
            if self.window_count>=MAX_WINDOWS:
                self.partial_files.append(path);break
            chunk=normalized[offset:offset+WINDOW]
            key=digest_lines([x[1] for x in chunk])
            self.window_count+=1
            self.occurrence_counts[key]+=1
            if len(self.windows[key])<MAX_GROUP_OCCURRENCES:
                self.windows[key].append({'path':path,'start_line':chunk[0][0],'end_line':chunk[-1][0],
                                          'eligible_start':offset,'eligible_end':offset+WINDOW-1})
    def finalize(self,inventory,import_rows):
        groups=[];ranges=defaultdict(list);truncated=False
        duplicate_keys=sorted((k for k,n in self.occurrence_counts.items() if n>1),
                              key=lambda k:(-self.occurrence_counts[k],k))
        for key in duplicate_keys:
            rows=self.windows[key]
            # Distinct, non-overlapping candidates only, including within a file.
            selected=[];last={}
            for r in sorted(rows,key=lambda x:(x['path'],x['eligible_start'])):
                if r['eligible_start']<=last.get(r['path'],-1): continue
                selected.append(r);last[r['path']]=r['eligible_end']
            if len(selected)<2: continue
            if len(groups)>=MAX_GROUPS: truncated=True
            else:
                groups.append({'id':'DUP-'+key[:16],'occurrences':[{k:v for k,v in r.items() if not k.startswith('eligible_')} for r in selected],
                               'observed_windows':self.occurrence_counts[key],'occurrence_list_capped':self.occurrence_counts[key]>MAX_GROUP_OCCURRENCES})
            for r in selected: ranges[r['path']].append((r['eligible_start'],r['eligible_end']))
        overlap_count=0
        for intervals in ranges.values():
            merged=[]
            for a,b in sorted(intervals):
                if merged and a<=merged[-1][1]+1: merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
                else: merged.append((a,b))
            overlap_count+=sum(b-a+1 for a,b in merged)
        edges=[(r['path'],r['target']) for r in inventory.get('local_import_edges',[]) if r.get('target')]
        nodes=set(x['path'] for x in self.files)
        cycles=strongly_connected(nodes,edges)
        used={package_root(r['specifier']) for r in import_rows if not r['specifier'].startswith('.')}
        direct=set()
        for m in inventory.get('manifests',[]):
            direct.update(m.get('dependency_groups',{}).get('dependencies',[]))
        # Package can be used in scripts, config, CSS, alias or dynamic imports.
        unobserved=sorted(direct-used)
        incomplete=bool(self.partial_files or truncated or any(n>MAX_GROUP_OCCURRENCES for n in self.occurrence_counts.values()))
        return {'method':'Static JS/TS/Vue/Svelte heuristics; no AST, no code execution, not a lint/type-check result.',
                'metrics':{'analyzed_files':len(self.files),'eligible_nonblank_lines':self.eligible_lines,
                           'duplicate_candidate_lines_lower_bound':overlap_count,
                           'duplicate_candidate_percent_lower_bound':round(100*overlap_count/self.eligible_lines,2) if self.eligible_lines else None,
                           'duplicate_groups_shown':len(groups),'duplicate_windows_evaluated':self.window_count,
                           'circular_import_groups':len(cycles),'large_file_candidates':sum(f['large_file_candidate'] for f in self.files),
                           'direct_dependencies_without_observed_static_import':len(unobserved),
                           'unresolved_relative_imports':sum(r.get('resolution')=='unresolved' and r.get('import_kind','relative')=='relative' for r in inventory.get('local_import_edges',[])),
                           'unresolved_alias_imports':sum(r.get('resolution')=='unresolved' and r.get('import_kind')=='alias' for r in inventory.get('local_import_edges',[]))},
                'duplicate_groups':groups,'circular_import_groups':cycles[:MAX_DETAIL_ROWS],
                'largest_files':sorted(self.files,key=lambda x:(-x['physical_lines'],x['path']))[:MAX_DETAIL_ROWS],
                'dependencies_without_observed_static_import':unobserved[:MAX_DETAIL_ROWS],
                'analysis_incomplete':incomplete,'partially_scanned_files':sorted(set(self.partial_files)),
                'limitations':['Duplicate candidates use exact trimmed nonblank eight-line windows; overlaps merged. Reported percentage is a lower bound for this heuristic, not semantic duplication.',
                               'SCCs are cycles in resolved local source imports; type-only/lazy imports and framework behavior require review.',
                               'Unobserved direct dependency import is not proof of unused code. Scripts, CSS, config, workspace aliases and dynamic usage can be missed.',
                               'File length threshold (400 lines) and decision token counts are review signals, not quality verdicts or maintainability scores.',
                               'Analysis caps are disclosed; candidates contain locations and hashes, not literal source snippets.']}
