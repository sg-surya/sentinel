"""Read-only database schema and query candidates; never connect to a database."""
import re
from pathlib import PurePosixPath
from discovery import JS, uncomment

IDENT=r'[A-Za-z_][\w.]*'
LIMIT=4000
def location(path,src,m,**fields):
    return {'path':path,'line':src.count('\n',0,m.start())+1,**fields}
def split_top(s):
    pieces=[]; start=0; depth=0; quoted=None
    for i,c in enumerate(s):
        if quoted:
            if c==quoted and (i==0 or s[i-1]!='\\'): quoted=None
        elif c in "'\"": quoted=c
        elif c=='(': depth+=1
        elif c==')': depth-=1
        elif c==',' and depth==0: pieces.append(s[start:i]); start=i+1
    return pieces+[s[start:]]
def block(s,start):
    depth=1; quote=None
    for i in range(start,min(len(s),start+100_000)):
        c=s[i]
        if quote:
            if c==quote and (i==0 or s[i-1]!='\\'): quote=None
        elif c in "'\"": quote=c
        elif c=='(': depth+=1
        elif c==')':
            depth-=1
            if depth==0:return s[start:i]
    return None
class Database:
    def __init__(self):
        self.tables=[]; self.models=[]; self.queries=[]; self.migrations=[]; self.controls=[];self.capped=False
    def add(self,key,row):
        items=getattr(self,key)
        if len(items)<LIMIT: items.append(row)
        else:self.capped=True
    def inspect(self,path,src):
        ext=PurePosixPath(path).suffix
        if ext=='.sql':
            s=re.sub(r'/\*[\s\S]*?\*/|--[^\n]*',lambda m:re.sub(r'[^\n]',' ',m.group()),src)
            if re.search(r'(^|/)(migrations?|migration)/',path,re.I): self.add('migrations',path)
            for m in re.finditer(r'(?i)\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?('+IDENT+r')\s*\(',s):
                body=block(s,m.end())
                columns=[]; constraints=[]
                if body is not None:
                    for part in split_top(body):
                        part=part.strip()
                        c=re.match(r'('+IDENT+r')\s+([A-Za-z][\w]*)',part)
                        if re.match(r'(?i)^(constraint|primary|foreign|unique|check)\b',part):
                            constraints.append(re.match(r'\w+',part).group().lower())
                        elif c:
                            columns.append({'name':c.group(1),'type':c.group(2),'not_null':bool(re.search(r'(?i)\bNOT\s+NULL\b',part)),
                                            'primary_key':bool(re.search(r'(?i)\bPRIMARY\s+KEY\b',part)),'unique':bool(re.search(r'(?i)\bUNIQUE\b',part)),
                                            'references':bool(re.search(r'(?i)\bREFERENCES\b',part))})
                self.add('tables',location(path,s,m,name=m.group(1),columns=columns,table_constraints=constraints,body_parsed=body is not None))
            for m in re.finditer(r'(?i)\bALTER\s+TABLE\s+('+IDENT+r')\s+(ENABLE|DISABLE|FORCE)\s+ROW\s+LEVEL\s+SECURITY',s):
                self.add('controls',location(path,s,m,kind='rls-'+m.group(2).lower(),table=m.group(1)))
            for m in re.finditer(r'(?i)\b(?:BEGIN|COMMIT|ROLLBACK)\s*;',s): self.add('controls',location(path,s,m,kind='transaction-statement'))
        elif ext=='.prisma':
            for m in re.finditer(r'(?m)^\s*model\s+('+IDENT+r')\s*\{([\s\S]*?)^\s*\}',src):
                fields=[]
                for l in m.group(2).splitlines():
                    f=re.match(r'\s*([A-Za-z_]\w*)\s+([A-Za-z_]\w*(?:\[\]|\?)?)\b',l)
                    if f: fields.append({'name':f.group(1),'type':f.group(2),'id_marker':'@id' in l,'relation_marker':'@relation' in l})
                self.add('models',location(path,src,m,name=m.group(1),fields=fields,index_marker='@@index' in m.group(2),unique_marker='@@unique' in m.group(2)))
        elif ext in JS:
            s=uncomment(src)
            for m in re.finditer(r'(?<![\w$])(findMany|findUnique|findFirst|select|onSnapshot|getDocs|runTransaction|writeBatch|transaction|\$transaction)\s*\(',s):
                name=m.group(1)
                tail=s[m.start():min(len(s),m.start()+600)]
                kind='transaction-or-batch' if name in {'runTransaction','writeBatch','transaction','$transaction'} else 'query-or-listener'
                self.add('queries',location(path,s,m,operation=name,kind=kind,bound_marker=bool(re.search(r'\b(?:take|limit|range|pageSize)\b',tail)),filter_marker=bool(re.search(r'\b(?:where|eq|filter)\b',tail))))
    def finalize(self,inventory):
        return {'metrics':{'sql_table_candidates':len(self.tables),'prisma_model_candidates':len(self.models),'query_call_candidates':len(self.queries),
            'migration_files_observed':len(self.migrations),'rls_and_transaction_markers':len(self.controls),'index_candidates':len(inventory.get('index_candidates',[])),
            'policy_candidates':len(inventory.get('policy_candidates',[]))},'tables':self.tables,'models':self.models,'query_sites':self.queries,
            'migration_files':self.migrations,'control_markers':self.controls,'indexes':inventory.get('index_candidates',[]),'policy_declarations':inventory.get('policy_candidates',[]),
            'relationships':inventory.get('foreign_key_candidates',[]),'truncated':self.capped,
            'limitations':['Schema syntax subset; quoted identifiers, nested expressions, dialect-specific DDL and migration replay require review.',
            'Query markers are nearby lexical hints, not evidence of bounded or unbounded execution. No live schema, credentials, explain plans or backup tests were accessed.']}
