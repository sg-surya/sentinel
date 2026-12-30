"""Bounded, offline operation inventory. Counts are call sites, not executions."""
import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from discovery import JS, LEX
from route_graph import route_operations

MAX_SITES = 12000

def source_scope(path):
    if re.search(r'(^|/)(?:tests?|__tests__|e2e|fixtures)/|\.(?:test|spec)\.(?:[jt]sx?|[mc][jt]s)$',path):return 'test'
    if re.search(r'(^|/)(?:scripts|tools|migrations|examples|docs)/',path):return 'auxiliary'
    return 'application_or_unknown'
FIRESTORE = {'getDoc':'read','getDocs':'read','getCountFromServer':'aggregate',
             'getDocFromServer':'read','getDocsFromServer':'read','getDocFromCache':'cache_read',
             'getDocsFromCache':'cache_read','setDoc':'write','addDoc':'write','updateDoc':'write',
             'deleteDoc':'delete','onSnapshot':'listener','writeBatch':'batch','runTransaction':'transaction'}
METHODS = {'get':'read','getAll':'read','set':'write','add':'write','update':'write','delete':'delete',
           'onSnapshot':'listener','count':'aggregate','commit':'batch_commit','runTransaction':'transaction',
           'batch':'batch','stream':'read'}
PRISMA = {'findMany':'read','findUnique':'read','findFirst':'read','count':'aggregate','aggregate':'aggregate',
          'groupBy':'aggregate','create':'write','createMany':'write','update':'write','updateMany':'write',
          'upsert':'write','delete':'delete','deleteMany':'delete'}
SUPABASE = {'select':'read','insert':'write','upsert':'write','update':'write','delete':'delete'}
HTTP = re.compile(r'(?<![\w$.])(?:fetch|axios(?:\.(?:get|post|put|patch|delete|request))?)\s*\(')
LOOP = re.compile(r'\b(?:for\s*\(|while\s*\(|\.map\s*\(|\.forEach\s*\()')
CACHE = re.compile(r'\b(?:cache|cached|memoize|revalidate|singleFlight|staleTime|readCache|persistentLocalCache)\b',re.I)
def mask(src):
    return LEX.sub(lambda m:re.sub(r'[^\n]',' ',m.group()),src)

def code_without_comments(src):
    return LEX.sub(lambda m:re.sub(r'[^\n]',' ',m.group()) if m.group('comment') else m.group(),src)

def matched_end(text,start):
    depth=0
    for i in range(start,min(len(text),start+3000)):
        c=text[i]
        if c=='(': depth+=1
        elif c==')':
            depth-=1
            if depth==0:return i+1
    return start

class DeepAudit:
    def __init__(self):
        self.sites=[];self.counts=Counter();self.files=defaultdict(Counter);self.scanned=0;self.repeat_keys=defaultdict(list);self.scopes=defaultdict(Counter)
    def inspect(self,path,source):
        if PurePosixPath(path).suffix not in JS:return
        self.scanned+=1
        scope=source_scope(path)
        code=mask(source); raw=code_without_comments(source)
        modular={}
        for m in re.finditer(r"""\bimport\s*\{([^}]+)\}\s*from\s*['"]firebase/firestore(?:/lite)?['"]""",raw):
            for part in m.group(1).split(','):
                names=part.strip().split()
                if names and names[0] in FIRESTORE:
                    modular[names[-1]]=(names[0],FIRESTORE[names[0]])
        # Prefer explicit provider markers; conventional admin/client aliases are only candidates.
        firestore_receiver=r'(?:adminDb|firestore|adminFirestore|db)'
        has_firebase=bool(re.search(r'firebase(?:-admin)?(?:/|[\'"])|\b(?:adminDb|firestore|adminFirestore)\b|\b(?:getFirestore|initializeFirestore)\s*\(',raw,re.I))
        if has_firebase:
            for m in re.finditer(r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*'+firestore_receiver+r'\s*\.(?:collection|doc|collectionGroup)\s*\(',code):
                firestore_receiver+='|'+re.escape(m.group(1))
        found=[]; chain_start={}
        if has_firebase and re.search(r'\b(?:runTransaction|writeBatch|batch)\s*\(',code):
            firestore_receiver+='|transaction|tx|batch'
        if modular:
            pattern=r'(?<![\w$.])('+ '|'.join(re.escape(x) for x in modular)+r')\s*\('
            for m in re.finditer(pattern,code):
                op,kind=modular[m.group(1)];found.append((m,'firestore',op,kind))
        if has_firebase:
            # Masked arguments may contain parentheses; inspect chained methods, not transport counts.
            for m in re.finditer(r'\b(?:'+firestore_receiver+r')\s*\.([A-Za-z_]\w*)\s*\(',code):
                op=m.group(1)
                if op in METHODS:found.append((m,'firestore',op,METHODS[op]));continue
                if op not in {'collection','collectionGroup','doc'}:continue
                end=matched_end(code,m.end()-1)
                for _ in range(12):
                    chain=re.match(r'\s*\.([A-Za-z_]\w*)\s*\(',code[end:end+3000])
                    if not chain:break
                    op=chain.group(1); pos=end+chain.start(1)
                    # Match against the entire code for correct offsets.
                    cm=re.compile(r'[A-Za-z_]\w*\s*\(').match(code,pos)
                    if op in METHODS and cm:
                        found.append((cm,'firestore',op,METHODS[op]));chain_start[cm.start()]=m.start()
                    newend=matched_end(code,end+chain.end()-1)
                    if newend<=end:break
                    end=newend
        for m in re.finditer(r'\b(?:prisma|prismaClient)\.[A-Za-z_]\w*\.([A-Za-z_]\w*)\s*\(',code):
            op=m.group(1)
            if op in PRISMA:found.append((m,'prisma',op,PRISMA[op]))
        for m in re.finditer(r'\b(?:supabase|supabaseClient)\.from\s*\(',code):
            end=matched_end(code,m.end()-1)
            chain=re.compile(r'\s*\.([A-Za-z_]\w*)\s*\(').match(code,end)
            if chain and chain.group(1) in SUPABASE:
                found.append((chain,'supabase',chain.group(1),SUPABASE[chain.group(1)]));chain_start[chain.start()]=m.start()
        for m in HTTP.finditer(code):found.append((m,'http','request','request'))
        seen=set()
        for m,provider,op,kind in sorted(found,key=lambda x:x[0].start()):
            line=code.count('\n',0,m.start())+1
            key=(m.start(),provider,op)
            if key in seen:continue
            seen.add(key)
            # Nearby lexical signals are not proof of actual loop, cache, or query semantics.
            before=code[max(0,m.start()-500):m.start()]
            after=code[m.start():min(len(code),m.end()+350)]
            signals=[]
            if LOOP.search(before):signals.append('near_loop')
            if kind in {'read','listener'} and op not in {'getDoc','getDocFromServer','findUnique','findFirst'} and not re.search(r'\b(?:limit|take|range)\s*[:(]',before[-200:]+after):signals.append('no_nearby_bound_marker')
            if CACHE.search(before+after):signals.append('near_cache_marker')
            if kind=='listener':signals.append('review_listener_cleanup')
            if kind=='request' and not re.search(r'\b(?:timeout|AbortSignal|signal|AbortController)\b',before[-200:]+after):signals.append('no_nearby_timeout_marker')
            self.counts[provider+':'+kind]+=1;self.files[path][kind]+=1;self.scopes[scope][provider+':'+kind]+=1
            if len(self.sites)<MAX_SITES:
                site={'path':path,'line':line,'provider':provider,'operation':op,'kind':kind,'scope':scope,'signals':signals}
                self.sites.append(site)
                # Identical calls within a file are review cues, not duplicate executions. Do not emit expressions or hashes.
                end=matched_end(code,m.end()-1)
                if end>=m.end() and kind in {'read','listener','request'}:
                    expression=raw[chain_start.get(m.start(),m.start()):end].strip()
                    self.repeat_keys[(path,provider,kind,expression)].append(site)
    def finalize(self,inv):
        by_file=[]
        routes=defaultdict(list)
        for r in inv.get('coverage_candidates',[]):routes[r['path']].append(r.get('pattern',''))
        for path,c in self.files.items():
            by_file.append({'path':path,'scope':source_scope(path),'counts':dict(c),'direct_route_patterns':sorted(set(routes.get(path,[])))})
        by_file.sort(key=lambda x:(-sum(x['counts'].values()),x['path']))
        repeated=[]
        for (_,provider,kind,_),sites in self.repeat_keys.items():
            if len(sites)>1:repeated.append({'path':sites[0]['path'],'provider':provider,'kind':kind,'lines':[x['line'] for x in sites]})
        repeated.sort(key=lambda x:(-len(x['lines']),x['path']))
        signals=Counter(s for site in self.sites for s in site['signals'])
        return {'kind':'STATIC_CALL_SITES','scanned_js_files':self.scanned,'counts':dict(self.counts),'counts_by_scope':{k:dict(v) for k,v in self.scopes.items()},'signals':dict(signals),
                'route_operation_candidates':route_operations(inv,self.files),'files':by_file,'sites':self.sites,'repeated_expression_candidates':repeated,'omitted_sites':sum(self.counts.values())-len(self.sites),
                'limitations':['Static heuristic call sites only; not document reads, billing, network requests, query cardinality or runtime execution counts.',
                'Import reachability includes explicit root TypeScript/JavaScript aliases; inherited configs, dynamic calls and wrappers may be missed. Nearby markers do not establish control flow or actual optimization.',
                'File scope labels use path conventions; application_or_unknown does not prove deployment. Exact repeated expressions may be legitimate distinct calls. No database connection, credentials, raw source strings or provider pricing.']}
