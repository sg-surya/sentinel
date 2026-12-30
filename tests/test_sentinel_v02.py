import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'
class SentinelTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=pathlib.Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def put(self,name,value):
        p=self.root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(value,encoding='utf8')
    def run_cli(self,*args,code=0):
        p=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(self.root)],capture_output=True,text=True)
        self.assertEqual(p.returncode,code,p.stderr)
        return pathlib.Path(p.stdout.strip()) if p.stdout.strip() else None
    def init(self):
        p=self.run_cli('init'); return p,json.loads((p/'inventory.json').read_text())
    def test_vite_express_discovery_and_redaction(self):
        self.put('package.json',json.dumps({'dependencies':{'react':'1','vite':'1','react-router-dom':'1','express':'1','firebase':'1','@supabase/supabase-js':'1','openai':'1'}}))
        self.put('src/App.tsx',"""import React from 'react';
import Dashboard from './Dashboard';
import { BrowserRouter, Route } from 'react-router-dom';
import { collection } from 'firebase/firestore';
import { createClient } from '@supabase/supabase-js';
const DashboardApp = () => <Route path="/dashboard" element={<Dashboard/>}/>;
const settings = {path: 'settings'};
// const fake = {path:'/comment-only'};
const result = fetch('https://service.example/v1/chat?key=DO_NOT_LEAK');
const result2 = fetch('/api/users?page=1');
collection(db, 'users');
supabase.from('profiles');
const name = import.meta.env.VITE_PUBLIC_URL;
""")
        self.put('src/Dashboard.tsx','export function Dashboard(){ return <div>Hi</div> };')
        self.put('server/index.ts',"router.get('/api/users', handler); router.post('/api/users', handler);")
        self.put('db/schema.sql','CREATE TABLE users (id TEXT);\nCREATE TABLE profiles (user_id TEXT REFERENCES users(id));\nCREATE INDEX ix_profile ON profiles(user_id);\nCREATE POLICY own ON profiles USING (true);')
        self.put('firestore.rules','match /users/{userId} { allow read: if true; }')
        self.put('src/App.test.tsx','test("app", ()=>{});')
        self.put('package-lock.json','{}')
        self.put('.env','PRIVATE_API_KEY=DO_NOT_LEAK')
        self.put('node_modules/fake/index.js',"router.get('/ignored',x)")
        path,inv=self.init()
        self.assertEqual({r['pattern'] for r in inv['route_candidates']},{'/dashboard','settings'})
        self.assertEqual({r['method'] for r in inv['endpoint_candidates']},{'GET','POST'})
        self.assertIn('Dashboard',{c['name'] for c in inv['component_candidates']})
        self.assertIn({'path':'src/App.tsx','line':2,'specifier':'./Dashboard','target':'src/Dashboard.tsx','import_kind':'relative','resolution':'resolved'},inv['local_import_edges'])
        self.assertEqual({x['target'] for x in inv['http_request_candidates']},{'service.example','/api/users'})
        self.assertEqual({e['name'] for e in inv['entity_candidates']},{'users','profiles'})
        self.assertEqual(len(inv['foreign_key_candidates']),1)
        self.assertEqual(len(inv['index_candidates']),1)
        self.assertEqual(len(inv['policy_candidates']),2)
        self.assertIn('VITE_PUBLIC_URL',inv['environment_names'])
        self.assertEqual(inv['test_file_candidates'],['src/App.test.tsx'])
        self.assertNotIn('DO_NOT_LEAK',json.dumps(inv))
        providers={x['name']:x for x in inv['integration_details']}
        self.assertEqual(providers['OpenAI']['state'],'declared-only')
        self.assertEqual(providers['Supabase']['state'],'import-observed')
        a=json.loads((path/'assessment.json').read_text())
        self.assertEqual(len(a['coverage_map']),4)
        self.assertTrue(all(x['runtime_status']=='NOT_VERIFIED' for x in a['coverage_map']))
    def test_next_conventions(self):
        self.put('package.json','{"dependencies":{"next":"1","react":"1"}}')
        self.put('src/app/(public)/page.tsx','export default function Home(){return <main/>}')
        self.put('src/app/(private)/dashboard/[id]/page.tsx','export default function Page(){return <div/>}')
        self.put('src/app/api/users/route.ts','export async function GET(){}\nexport async function POST(){}')
        self.put('pages/blog/[...slug].tsx','export default function Blog(){}')
        self.put('pages/api/status.ts','export default function handler(){}')
        self.put('pages/_app.tsx','export default function App(){}')
        _,inv=self.init()
        self.assertEqual({x['pattern'] for x in inv['route_candidates']},{'/','/dashboard/:id','/blog/:slug+'})
        self.assertEqual({(x['method'],x['pattern']) for x in inv['endpoint_candidates']},{('GET','/api/users'),('POST','/api/users'),('UNKNOWN','/api/status')})
    def test_reports_and_staleness(self):
        self.put('src/App.tsx','export function App(){ return <main/> }')
        path,_=self.init()
        out=self.run_cli('report','--run',path.name)
        self.assertEqual(len(list((out/'reports').glob('*.md'))),15)
        self.assertEqual(json.loads((out/'scores.json').read_text())['verdict'],'INCONCLUSIVE')
        self.assertIn('Project discovery',(out/'dashboard.html').read_text())
        a=json.loads((path/'assessment.json').read_text())
        check=next(c for c in a['checks'] if c['id']=='SEC-01')
        check.update(status='FAIL',severity='critical',observation='Fixture check',evidence=[{'method':'test','reference':'src/App.tsx:1'}],impact='Risk',recommendation='Fix',verification='Test again')
        (path/'assessment.json').write_text(json.dumps(a))
        out=self.run_cli('report','--run',path.name)
        self.assertEqual(json.loads((out/'scores.json').read_text())['verdict'],'NO-GO')
        check['evidence']=[];(path/'assessment.json').write_text(json.dumps(a))
        self.run_cli('report','--run',path.name,code=2)
        self.put('src/App.tsx','changed')
        self.run_cli('report','--run',path.name,code=2)
if __name__=='__main__': unittest.main(verbosity=2)
