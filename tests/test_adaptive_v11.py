import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'
class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def put(self,path,text):
        p=self.root/path; p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf8')
    def cli(self,*args,code=0):
        r=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(self.root)],capture_output=True,text=True)
        self.assertEqual(r.returncode,code,r.stderr)
        return pathlib.Path(r.stdout.strip()) if r.stdout.strip() else None,r.stderr
    def fixture(self,stack):
        self.put('package.json',json.dumps({'dependencies':stack}))
        self.put('src/App.tsx','export const App=()=> <main>Hello</main>')
        self.put('.agents/skills/unrelated/scripts/a.py','print("not application code")')
        self.put('brag-output-2026-10-02-200408/example.html','<img src="ignore">')
        run,stderr=self.cli('init')
        return run,json.loads((run/'inventory.json').read_text()),json.loads((run/'assessment.json').read_text())
    def test_frontend_profile_and_scope(self):
        run,inv,a=self.fixture({'vite':'1','react':'1'})
        self.assertEqual(inv['project_profile']['database_recommendation'],'CONFIRM_ABSENCE')
        self.assertEqual([x['path'] for x in inv['source_files']],['src/App.tsx'])
        self.assertTrue(all(c['status']=='NOT_VERIFIED' for c in a['checks']))
        self.cli('inspect','--run',run.name,'--file','package.json')
        a['scope'].update(database_status='NOT_APPLICABLE',database_reason='Frontend only after source review',database_evidence=[{'method':'source_inspection','reference':'package.json'}])
        (run/'assessment.json').write_text(json.dumps(a))
        out,stderr=self.cli('report','--run',run.name)
        self.assertIn('Dashboard and concise',stderr)
        self.assertIn('complete',(run/'progress.jsonl').read_text())
        self.assertFalse((out/'reports/02-database-engineering.md').exists())
        summary=json.loads((out/'scores.json').read_text())
        db=next(d for d in summary['domains'] if d['domain']=='Database Engineering')
        self.assertIsNone(db['score'])
        self.assertEqual(db['applicable'],0)
        self.assertIn('Out of scope domains',(out/'dashboard.html').read_text())
        self.assertNotIn('~~~json',(out/'reports/00-project-discovery.md').read_text())
    def test_database_indicators_cannot_be_ignored(self):
        run,inv,a=self.fixture({'react':'1','firebase':'1'})
        self.assertTrue(inv['project_profile']['database_indicators'])
        a['scope'].update(database_status='NOT_APPLICABLE',database_reason='bad assumption',database_evidence=[{'method':'source_inspection','reference':'package.json'}])
        (run/'assessment.json').write_text(json.dumps(a))
        _,err=self.cli('report','--run',run.name,code=2)
        self.assertIn('Database indicators present',err)
    def test_next_cookie_path_is_not_page_and_runtime_evidence(self):
        self.put('package.json','{"dependencies":{"next":"1","react":"1"}}')
        self.put('src/app/page.tsx','export default function Page(){return <main/>}')
        self.put('src/app/api/auth/route.ts','export async function POST(){cookies.set("a","b",{path:"/"});}')
        run,_=self.cli('init')
        inv=json.loads((run/'inventory.json').read_text())
        self.assertEqual(len(inv['route_candidates']),1)
        self.assertEqual(len(inv['endpoint_candidates']),1)
        a=json.loads((run/'assessment.json').read_text())
        self.cli('inspect','--run',run.name,'--file','src/app/page.tsx')
        a['coverage_map'][0].update(runtime_status='PASS',evidence=[{'method':'source_inspection','reference':'src/app/page.tsx'}])
        (run/'assessment.json').write_text(json.dumps(a))
        _,err=self.cli('report','--run',run.name,code=2)
        self.assertIn('Runtime route status requires runtime evidence',err)

if __name__=='__main__':unittest.main()
