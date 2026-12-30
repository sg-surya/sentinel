import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'
sys.path.insert(0,str(RUNNER.parent))
from deep_audit import DeepAudit
from workload import calculate

class DeepTests(unittest.TestCase):
    def test_operations_known_fixture(self):
        a=DeepAudit()
        a.inspect('src/app/page.tsx',"""import { getDocs as loadDocs, setDoc, onSnapshot } from 'firebase/firestore';
const q = query(collection(db,'sample'),limit(10));
const x = loadDocs(q);
const y = loadDocs(q);
setDoc(ref, {value: 1});
onSnapshot(q, callback);
for (const item of rows) { adminDb.collection('things').doc(item.id).get(); }
adminDb.collection('things').doc('fake').update({value:2});
prisma.user.findMany({take:10});
supabase.from('things').select('*');
fetch('https://example.invalid/?token=synthetic-secret');
const text = "fetch('ignore')";
// setDoc(ref, payload)
""")
        r=a.finalize({'coverage_candidates':[{'path':'src/app/page.tsx','pattern':'/'}]})
        self.assertEqual(r['counts'],{'firestore:read':3,'firestore:write':2,'firestore:listener':1,'prisma:read':1,'supabase:read':1,'http:request':1})
        self.assertEqual(r['repeated_expression_candidates'][0]['lines'],[3,4])
        self.assertEqual(r['files'][0]['direct_route_patterns'],['/'])
        self.assertNotIn('synthetic-secret',json.dumps(r))
        self.assertNotIn('example.invalid',json.dumps(r))
        a.inspect('scripts/probe.mjs','fetch("/probe")'); result=a.finalize({})
        self.assertEqual(result['counts_by_scope']['auxiliary']['http:request'],1)
        self.assertEqual(result['counts_by_scope']['application_or_unknown']['http:request'],1)
    def test_workload_explicit_assumptions(self):
        row={'journey':'Dashboard','basis':'ESTIMATED','assumptions':'Ten sessions, two refreshes each',
             'daily_sessions':10,'invocations_per_session':2,'current':{'reads':5,'writes':1},'proposed':{'reads':2,'writes':1}}
        r=calculate([row])[0]
        self.assertEqual(r['daily_current'],{'reads':100,'writes':20})
        self.assertEqual(r['monthly_proposed'],{'reads':1200,'writes':600})
        with self.assertRaises(ValueError):calculate([{**row,'basis':'MEASURED'}])
        with self.assertRaises(ValueError):calculate([{**row,'daily_sessions':-1}])
        with self.assertRaises(ValueError):calculate([{**row,'daily_sessions':True}])
        self.assertEqual(calculate([]),[])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def put(self,name,data):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data,encoding='utf-8')
    def cli(self,*args,code=0):
        p=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(self.root)],capture_output=True,text=True)
        self.assertEqual(p.returncode,code,p.stderr);return p
    def fixture(self):
        self.put('package.json',json.dumps({'dependencies':{'next':'1','firebase':'1'},'scripts':{'test':'node --test sample.test.mjs'}}))
        self.put('sample.test.mjs','import test from "node:test"; import assert from "node:assert/strict"; test("ok",()=>assert.equal(1,1));')
        self.put('src/app/page.tsx','export default function Page(){return <main/>}\n// fixture')
        self.put('src/app/another/page.tsx','export default function Page(){return <main/>}')
        self.put('src/lib/db.ts','import {getDocs} from "firebase/firestore";\ngetDocs(q);\ngetDocs(q);')
        run=pathlib.Path(self.cli('init').stdout.strip())
        return run,json.loads((run/'assessment.json').read_text()),json.loads((run/'inventory.json').read_text())
    def test_receipt_coverage_and_detailed_findings(self):
        run,a,inv=self.fixture()
        self.assertIn('sample.test.mjs',inv['test_file_candidates'])
        self.cli('inspect','--run',run.name,'--file','src/app/page.tsx')
        self.cli('inspect','--run',run.name,'--file','src/app/page.tsx','--start','2','--end','2')
        self.cli('inspect','--run',run.name,'--file','src/lib/db.ts')
        for r in a['coverage_map']:
            r.update(static_status='PASS',evidence=[{'method':'source_inspection','reference':'src/app/page.tsx:1'}])
        a['detailed_findings']=[{'id':'F-db-1','check_id':'DAT-02','severity':'medium','status':'SUSPECTED','title':'Repeated call candidate',
          'observation':'Same call appears twice','impact':'Potential extra reads','recommendation':'Verify whether both calls run for one journey',
          'verification':'Measure document reads in emulator','evidence':[{'method':'source_inspection','reference':'src/lib/db.ts:2-3'}]}]
        (run/'assessment.json').write_text(json.dumps(a))
        out=pathlib.Path(self.cli('report','--run',run.name).stdout.strip())
        s=json.loads((out/'scores.json').read_text())
        self.assertEqual(s['route_coverage']['static']['assessed'],1)
        self.assertEqual(s['inspection_coverage']['lines'],5)
        self.assertIn('F-db-1',(out/'reports/14-detailed-findings.md').read_text())
        self.assertIn('Not verified',(out/'dashboard.html').read_text())
        self.assertIn('Repeated call candidate',(out/'dashboard.html').read_text())
        self.assertTrue((out/'operations.json').exists())
    def test_runtime_pass_downgraded(self):
        run,a,_=self.fixture()
        self.cli('inspect','--run',run.name,'--file','package.json')
        c=next(c for c in a['checks'] if c['id']=='OPS-02')
        c.update(status='PASS',observation='Test script declared',evidence=[{'method':'source_inspection','reference':'package.json'}])
        (run/'assessment.json').write_text(json.dumps(a))
        out=pathlib.Path(self.cli('report','--run',run.name).stdout.strip())
        result=next(c for c in json.loads((out/'findings.json').read_text())['checks'] if c['id']=='OPS-02')
        self.assertEqual(result['status'],'PARTIAL')
    @unittest.skipUnless(shutil.which('npm') and shutil.which('node'),'Optional npm fixture unavailable')
    def test_real_authorized_script_execution(self):
        run,a,inv=self.fixture()
        self.cli('verify','--run',run.name,'--check','test',code=2)
        r=json.loads(self.cli('verify','--run',run.name,'--check','test','--authorized-local').stdout)
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['exit_code'],0)
        self.assertEqual(r['run_id'],run.name)
        out=pathlib.Path(self.cli('report','--run',run.name).stdout.strip())
        self.assertIn('npm run test',(out/'reports/13-execution-evidence.md').read_text())
        self.assertIn('PASS',(out/'reports/13-execution-evidence.md').read_text())
    @unittest.skipUnless(shutil.which('npm') and shutil.which('node'),'Optional npm fixture unavailable')
    def test_real_failed_test_blocks_release(self):
        self.put('package.json',json.dumps({'scripts':{'test':'node -e \"process.exit(3)\"'}}))
        run=pathlib.Path(self.cli('init').stdout.strip())
        r=json.loads(self.cli('verify','--run',run.name,'--check','test','--authorized-local').stdout)
        self.assertEqual(r['exit_code'],3)
        out=pathlib.Path(self.cli('report','--run',run.name).stdout.strip())
        result=json.loads((out/'scores.json').read_text())
        self.assertEqual(result['verdict'],'NO-GO')
        self.assertIn('EXEC-TEST',result['blockers'])
