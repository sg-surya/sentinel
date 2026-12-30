"""Static discovery. No project code is executed; all results are candidates."""
import re
from pathlib import PurePosixPath
import posixpath
from urllib.parse import urlsplit
from collections import Counter, defaultdict
import hashlib

JS={'.js','.jsx','.ts','.tsx','.mjs','.cjs','.vue','.svelte'}
PROVIDERS={
 'React':('frontend',('react',)), 'Vite':('build',('vite',)), 'Next.js':('framework',('next',)),
 'Vue':('frontend',('vue',)), 'Nuxt':('framework',('nuxt',)), 'Svelte':('frontend',('svelte',)),
 'React Router':('routing',('react-router','react-router-dom')), 'Express':('backend',('express',)),
 'Fastify':('backend',('fastify',)), 'Hono':('backend',('hono',)), 'Firebase':('backend-service',('firebase','firebase-admin')),
 'Supabase':('backend-service',('@supabase/supabase-js',)), 'OpenAI':('ai',('openai',)),
 'Google Gemini':('ai',('@google/generative-ai','@google/genai')), 'Anthropic':('ai',('@anthropic-ai/sdk',)),
 'Stripe':('payments',('stripe','@stripe/stripe-js')), 'Prisma':('database',('@prisma/client','prisma')),
 'PostgreSQL':('database',('pg','postgres')), 'MongoDB':('database',('mongodb','mongoose')),
 'Drizzle':('database',('drizzle-orm',)), 'Redis':('database',('redis','ioredis')),
 'Axios':('http',('axios',)), 'Playwright':('test',('@playwright/test','playwright')),
 'Vitest':('test',('vitest',)), 'Jest':('test',('jest',))
}
# Mask ordinary comments without destroying string literals or line positions. This is not a parser.
LEX=re.compile(r"""(?P<string>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)|(?P<comment>//[^\n]*|/\*[\s\S]*?\*/)""")
def uncomment(text):
    return LEX.sub(lambda m: re.sub(r'[^\n]',' ',m.group()) if m.group('comment') else m.group(),text)

def line(src,m): return src.count('\n',0,m.start())+1
def row(path,src,m,**kw): return {'path':path,'line':line(src,m),**kw}
def unique(rows,keys):
    seen=set(); out=[]
    for r in rows:
        k=tuple(r.get(x) for x in keys)
        if k not in seen: seen.add(k); out.append(r)
    return out
def package_root(spec):
    parts=spec.split('/')
    return '/'.join(parts[:2]) if spec.startswith('@') else parts[0]
def candidate_id(record):
    return 'D-'+hashlib.sha256(repr(sorted(record.items())).encode()).hexdigest()[:12]
def path_pattern(value):
    # Avoid recording arbitrary query strings, URL credentials, tokens or literal URLs.
    return value if re.fullmatch(r'[A-Za-z0-9_/.:*()[\]{}-]{1,160}',value) and '://' not in value else None
def next_segment(s):
    if re.fullmatch(r'\[\[\.\.\.[A-Za-z_]\w*\]\]',s): return ':'+s[5:-2]+'*'
    if re.fullmatch(r'\[\.\.\.[A-Za-z_]\w*\]',s): return ':'+s[4:-1]+'+'
    if re.fullmatch(r'\[[A-Za-z_]\w*\]',s): return ':'+s[1:-1]
    return s
def next_route(path):
    parts=path.split('/')
    for i,p in enumerate(parts):
        if p not in {'app','pages'}: continue
        tail=parts[i+1:]
        if not tail or not re.search(r'\.(?:[jt]sx?|mjs)$',tail[-1]): continue
        f=tail[-1].rsplit('.',1)[0]
        if p=='app':
            if f not in ('page','route'): continue
            seg=tail[:-1]
            if any(x.startswith('@') or x.startswith('_') or x.startswith('(.)') or x.startswith('(..)') for x in seg): return None
            seg=[x for x in seg if not (x.startswith('(') and x.endswith(')'))]
            kind='endpoint' if f=='route' else 'page'
        else:
            if f in {'_app','_document','_error','404','500'} or f.startswith('_'): continue
            seg=tail[:-1]+([] if f=='index' else [f]);kind='endpoint' if seg and seg[0]=='api' else 'page'
        pattern='/'+ '/'.join(next_segment(x) for x in seg)
        return kind,pattern
    return None

def config_aliases(config):
    """Strict JSON root config only. Never read external configs or expand outside root."""
    if not isinstance(config,dict): return []
    opts=config.get('compilerOptions',{})
    if not isinstance(opts,dict):return []
    base=opts.get('baseUrl','.')
    if not isinstance(base,str) or not re.fullmatch(r'[A-Za-z0-9_./-]+',base) or base.startswith('/') or '..' in base.split('/'):return []
    mappings=opts.get('paths',{})
    if not isinstance(mappings,dict):return []
    result=[]
    for key,targets in list(mappings.items())[:200]:
        if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9@_./*-]{1,200}',key) or key.startswith(('.','/')) or key.count('*')>1 or not isinstance(targets,list):continue
        safe=[]
        for target in targets[:20]:
            if isinstance(target,str) and re.fullmatch(r'[A-Za-z0-9_./*-]{1,200}',target) and not target.startswith('/') and '..' not in target.split('/') and target.count('*')==key.count('*'):
                safe.append(posixpath.join(base,target))
        if safe:result.append((key,safe))
    return sorted(result,key=lambda r:('*' in r[0],-len(r[0].split('*')[0]),r[0]))

def alias_targets(spec,aliases):
    for key,targets in aliases:
        m=re.fullmatch(re.escape(key).replace(r'\*','(.*)'),spec)
        if m:
            value=m.group(1) if m.groups() else ''
            if '..' in value.split('/') or value.startswith('/'):return []
            return [t.replace('*',value) for t in targets]
    return None

def resolve_import(path,spec,paths,aliases=()):
    bases=[posixpath.join(posixpath.dirname(path),spec)] if spec.startswith('.') else alias_targets(spec,aliases) or []
    for base in bases:
        base=posixpath.normpath(base)
        if base.startswith(('../','/')) or base=='..':continue
        candidates=[base]+[base+x for x in sorted(JS)]+[base+'/index'+x for x in sorted(JS)]
        if base.endswith(('.js','.mjs','.cjs')):
            candidates += [base.rsplit('.',1)[0]+ext for ext in ('.ts','.tsx')]
        result=next((x for x in candidates if x in paths),None)
        if result:return result
    return None

class Discovery:
    def __init__(self):
        self.routes=[]; self.endpoints=[]; self.entities=[]; self.components=[]; self.imports=[]
        self.http=[];self.relations=[];self.indexes=[];self.policies=[];self.env=set();self.notes=[]
        self.sources=set();self.exports=[];self.test_files=[];self.framework_routes=[];self.external_usage=[]
    def inspect(self,path,src):
        suffix=PurePosixPath(path).suffix
        self.sources.add(path)
        if suffix in JS:
            s=uncomment(src)
            for m in re.finditer(r"""\b(?:import|export)\s+(?:[^;\n]{0,1000}?\s+from\s*|\{[^}]{0,4000}\}\s+from\s*)?['"]([^'"\n]+)['"]|\b(?:require|import)\s*\(\s*['"]([^'"\n]+)['"]""",s):
                spec=m.group(1) or m.group(2)
                if re.fullmatch(r'[A-Za-z0-9@_./-]{1,200}',spec):
                    self.imports.append(row(path,s,m,specifier=spec))
            for m in re.finditer(r'\b(?:function|class|const|let|var)\s+([A-Z][A-Za-z0-9_]*)\b',s):
                # Heuristic candidate only; uppercase constants can match, so require JSX/render context.
                snippet=s[m.start():m.start()+1800]
                if re.search(r'<(?:[A-Za-z][\w.-]*|>)|\bReact\.createElement\s*\(',snippet):
                    self.components.append(row(path,s,m,name=m.group(1),kind='component-candidate'))
            for m in re.finditer(r'\b(?:function|const)\s+(use[A-Z][A-Za-z0-9_]*)\b',s):
                self.components.append(row(path,s,m,name=m.group(1),kind='hook-candidate'))
            if suffix in {'.vue','.svelte'}:
                self.components.append({'path':path,'line':1,'name':PurePosixPath(path).stem,'kind':'component-file'})
            # React Router declarations. Relative paths still need parent reconciliation.
            for m in re.finditer(r"""(?:<Route\b[^<>]{0,500}?\bpath\s*=\s*|\bpath\s*:\s*)['"]([^'"\n]+)['"]""",s):
                pat=path_pattern(m.group(1))
                if pat is not None:
                    self.routes.append(row(path,s,m,pattern=pat,kind='router-path',resolution='absolute' if pat.startswith('/') else 'relative-unresolved'))
            for m in re.finditer(r"""\b(?:app|router|server|fastify)\.(get|post|put|patch|delete|all|options|head)\s*\(\s*['"]([^'"\n]+)['"]""",s):
                pat=path_pattern(m.group(2))
                if pat is not None:self.endpoints.append(row(path,s,m,method=m.group(1).upper(),pattern=pat,kind='server-handler',resolution='mount-prefix-unverified'))
            nr=next_route(path)
            if nr:
                kind,pat=nr
                self.framework_routes.append({'path':path,'line':1,'pattern':pat,'kind':kind,'source':s})
            for m in re.finditer(r"""\b(fetch|axios(?:\.(?:get|post|put|patch|delete|request))?)\s*\(\s*['"]([^'"\n]+)['"]""",s):
                url=m.group(2)
                if url.startswith(('http://','https://')):
                    try: host=urlsplit(url).hostname
                    except ValueError: host=None
                    if host and re.fullmatch(r'[A-Za-z0-9.-]{1,253}',host):
                        self.http.append(row(path,s,m,client=m.group(1),kind='external-host',target=host))
                elif url.startswith('/') and not url.startswith('//'):
                    pat=path_pattern(url.split('?',1)[0].split('#',1)[0])
                    if pat: self.http.append(row(path,s,m,client=m.group(1),kind='relative-request',target=pat))
            for m in re.finditer(r"""\b(?:collection|collectionGroup)\s*\(\s*[^,\n]+,\s*['"]([A-Za-z0-9_-]{1,100})['"]""",s):
                self.entities.append(row(path,s,m,name=m.group(1),kind='firestore-collection-use'))
            for m in re.finditer(r"""\b(?:supabase|supabaseClient)\.from\s*\(\s*['"]([A-Za-z_][\w.]{0,100})['"]""",s):
                self.entities.append(row(path,s,m,name=m.group(1),kind='supabase-table-use'))
            for m in re.finditer(r'\b(?:process\.env|import\.meta\.env)\.([A-Z][A-Z0-9_]*)',s): self.env.add(m.group(1))
            if re.search(r'(^|/)(__tests__|tests?|e2e)/|\.(test|spec)\.(?:[jt]sx?|[mc][jt]s)$',path): self.test_files.append(path)
        elif suffix in {'.sql','.prisma','.rules'}:
            s=src
            for m in re.finditer(r'(?im)\b(CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?|model\s+)([A-Za-z_][\w.]*)',s):
                self.entities.append(row(path,s,m,name=m.group(2),kind='prisma-model' if suffix=='.prisma' else 'sql-table'))
            for m in re.finditer(r'(?i)\bREFERENCES\s+([A-Za-z_][\w.]*)\s*\(\s*([A-Za-z_]\w*)',s):
                self.relations.append(row(path,s,m,target=m.group(1),column=m.group(2),kind='foreign-key-reference'))
            for m in re.finditer(r'(?i)\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w.]*)\s+ON\s+([A-Za-z_][\w.]*)',s):
                self.indexes.append(row(path,s,m,name=m.group(1),table=m.group(2)))
            for m in re.finditer(r'(?i)\bCREATE\s+POLICY\s+(?:"[^"]+"|\w+)\s+ON\s+([A-Za-z_][\w.]*)',s):
                self.policies.append(row(path,s,m,table=m.group(1),kind='policy-declaration'))
            if suffix=='.rules':
                for m in re.finditer(r'(?m)\bmatch\s+(/[\w/{}/=*.-]+)\s*\{',s):
                    self.policies.append(row(path,s,m,pattern=m.group(1),kind='firestore-rule-scope'))
    def finalize(self,dependencies,aliases=()):
        if 'next' in dependencies:
            # Cookie options such as path: '/' in Next route handlers are not pages.
            next_api_files={r['path'] for r in self.framework_routes if r['kind']=='endpoint'}
            self.routes=[r for r in self.routes if r['path'] not in next_api_files]
        for r in self.framework_routes:
            if 'next' not in dependencies: continue
            src=r.pop('source')
            if r['kind']=='page': self.routes.append({**r,'resolution':'file-convention-candidate'})
            else:
                methods=sorted(set(re.findall(r'\bexport\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b',src)))
                for method in methods or ['UNKNOWN']:
                    self.endpoints.append({**r,'method':method,'resolution':'file-convention-candidate'})
        imports=[]; usage=defaultdict(set)
        for r in self.imports:
            spec=r['specifier']
            if spec.startswith('.') or alias_targets(spec,aliases) is not None:
                resolved=resolve_import(r['path'],spec,self.sources,aliases)
                imports.append({**r,'target':resolved,'import_kind':'relative' if spec.startswith('.') else 'alias','resolution':'resolved' if resolved else 'unresolved'})
            else:
                usage[package_root(spec)].add(r['path'])
        integrations=[]
        for name,(category,packages) in PROVIDERS.items():
            declared=sorted(set(packages)&dependencies)
            used=sorted(set().union(*(usage.get(p,set()) for p in packages)))
            if declared or used: integrations.append({'name':name,'category':category,'declared_packages':declared,'import_sites':used,'state':'import-observed' if used else 'declared-only'})
        routes=unique(self.routes,['path','line','pattern']); endpoints=unique(self.endpoints,['path','line','method','pattern'])
        coverage=[{'candidate_id':candidate_id(r),'pattern':r['pattern'],'path':r['path'],'line':r['line'],
                    'kind':'page' if r in routes else 'endpoint','method':r.get('method'),'static_status':'NOT_VERIFIED','runtime_status':'NOT_VERIFIED','expected_access':'UNKNOWN','reason':'','evidence':[]} for r in routes+endpoints]
        return {'route_candidates':routes,'endpoint_candidates':endpoints,'entity_candidates':unique(self.entities,['path','line','name','kind']),
                'component_candidates':unique(self.components,['path','line','name','kind']),
                'integration_details':integrations,'integration_candidates':[x['name'] for x in integrations],
                'http_request_candidates':unique(self.http,['path','line','kind','target']),
                'local_import_edges':imports,'foreign_key_candidates':self.relations,'index_candidates':self.indexes,
                'policy_candidates':self.policies,'environment_names':sorted(self.env),'test_file_candidates':sorted(set(self.test_files)),
                'coverage_candidates':coverage,
                'discovery_method':'Pattern-based static heuristics, not syntax-tree or runtime analysis.'}
