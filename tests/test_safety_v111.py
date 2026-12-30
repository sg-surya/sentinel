import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'

class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        self.secret='SYNTHETIC_TEST_VALUE_12345'
        (self.root/'app.js').write_text('const apiKey = "'+self.secret+'";\nconst x = 1;\n// -----BEGIN PRIVATE KEY-----\nFAKE_KEY_PAYLOAD\n// -----END PRIVATE KEY-----\n',encoding='utf8')
        (self.root/'.env').write_text('PASSWORD='+self.secret,encoding='utf8')
        self.run_dir=pathlib.Path(self.cli('init').stdout.strip())
    def tearDown(self): self.tmp.cleanup()
    def cli(self,*args,code=0):
        r=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(self.root)],capture_output=True,text=True)
        self.assertEqual(r.returncode,code,r.stderr)
        return r
    def inspect(self,*args,code=0):
        return self.cli('inspect','--run',self.run_dir.name,'--file','app.js',*args,code=code)
    def assessment(self):
        return json.loads((self.run_dir/'assessment.json').read_text())
    def save(self,a):
        (self.run_dir/'assessment.json').write_text(json.dumps(a),encoding='utf8')
    def record(self,a,reference='app.js:2'):
        a['checks'][0].update(status='PARTIAL',severity='medium',observation='const apiKey = "'+self.secret+'"',evidence=[{'method':'source_inspection','reference':reference}],impact='risk',recommendation='remove literal')
    def report(self,code=0):
        return self.cli('report','--run',self.run_dir.name,code=code)
    def test_masked_excerpt_and_report(self):
        r=self.inspect()
        self.assertNotIn(self.secret,r.stdout)
        self.assertNotIn('FAKE_KEY_PAYLOAD',r.stdout)
        self.assertIn('const x = 1;',r.stdout)
        a=self.assessment(); self.record(a); self.save(a)
        out=pathlib.Path(self.report().stdout.strip())
        for p in out.rglob('*'):
            if p.is_file(): self.assertNotIn(self.secret,p.read_text(encoding='utf8'))
    def test_block_sensitive_paths(self):
        for path in ('.env','../other.js','/tmp/foo.js','C:foo.js',r'C:\foo.js',r'\foo.js' if sys.platform=='win32' else '/foo.js'):
            r=self.cli('inspect','--run',self.run_dir.name,'--file',path,code=2)
            self.assertNotIn(self.secret,r.stdout+r.stderr)
        self.inspect('--start','1','--end','121',code=2)
    def test_missing_or_wrong_range_receipts_rejected(self):
        a=self.assessment();self.record(a);self.save(a)
        self.assertIn('missing current-run',self.report(code=2).stderr)
        self.inspect('--start','1','--end','1')
        self.assertIn('missing current-run',self.report(code=2).stderr)
        self.inspect('--start','2','--end','2')
        self.report()
    def test_previous_assessment_and_receipts_rejected(self):
        a=self.assessment();self.record(a);self.save(a);self.inspect()
        old=self.run_dir
        self.run_dir=pathlib.Path(self.cli('init').stdout.strip())
        self.save(a)
        self.assertIn('different run',self.report(code=2).stderr)
        a['run_id']=self.run_dir.name
        a['version']='1.1.0-rc.1';self.save(a)
        self.assertIn('different run',self.report(code=2).stderr)
        a['version']=json.loads((self.run_dir/'inventory.json').read_text())['engine_version'];self.save(a)
        (self.run_dir/'inspections.jsonl').write_bytes((old/'inspections.jsonl').read_bytes())
        self.assertIn('missing current-run',self.report(code=2).stderr)
