"""Two small synthetic projects: known cues, not real-app or host benchmarks."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'

class ReleaseTests(unittest.TestCase):
    def run_cli(self,root,*args,code=0):
        p=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(root)],capture_output=True,text=True)
        self.assertEqual(p.returncode,code,p.stderr)
        return pathlib.Path(p.stdout.strip()) if p.stdout.strip() else None
    def snapshot(self,root):
        return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file() and '.sentinel' not in p.relative_to(root).parts}
    def test_paired_fixture_oracle_and_source_preservation(self):
        # Known expected cues are independent of the scanner's output.
        for flawed in (False,True):
            with self.subTest(flawed=flawed), tempfile.TemporaryDirectory() as tmp:
                root=pathlib.Path(tmp)
                (root/'package.json').write_text('{"dependencies":{"react":"1","vite":"1","express":"1"}}')
                (root/'App.tsx').write_text('<Route path="/dashboard" element={<Dashboard/>}/>;\n'+
                    ('<img src="x"/>;\nconst apiKey="fixtureSecret123";\n// TODO implement\n' if flawed else '<img alt="Dashboard" src="x"/>;\n'))
                (root/'server.js').write_text("router.get('/api/users',requireAuth);\n")
                (root/'schema.sql').write_text('CREATE TABLE users (id INTEGER PRIMARY KEY);')
                before=self.snapshot(root);run=self.run_cli(root,'init')
                inv=json.loads((run/'inventory.json').read_text())
                checks=[len(inv['route_candidates'])==1,len(inv['endpoint_candidates'])==1,
                        inv['database_candidates']['metrics']['sql_table_candidates']==1,
                        inv['security_candidates']['counts'].get('secret_literal',0)==int(flawed),
                        inv['web_candidates']['counts'].get('image_missing_alt_candidate',0)==int(flawed),
                        inv['feature_api_candidates']['counts'].get('placeholder_candidate',0)==int(flawed)]
                self.assertEqual(sum(checks),6)
                self.assertNotIn('fixtureSecret123',json.dumps(inv))
                out=self.run_cli(root,'report','--run',run.name)
                self.assertEqual(json.loads((out/'scores.json').read_text())['verdict'],'INCONCLUSIVE')
                self.assertEqual(self.snapshot(root),before)
    def test_release_gate_and_missing_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);(root/'App.tsx').write_text('<Route path="/" element={<Home/>}/>;')
            run=self.run_cli(root,'init');p=run/'assessment.json';a=json.loads(p.read_text())
            a['discovery_summary']='Synthetic fixture only'
            for c in a['checks']:
                c.update(status='PASS',observation='Simulated check record for scoring test only',evidence=[{'method':'fixture','reference':'App.tsx:1'}])
            def verdict():
                p.write_text(json.dumps(a));out=self.run_cli(root,'report','--run',run.name)
                return json.loads((out/'scores.json').read_text())['verdict']
            self.assertEqual(verdict(),'INCONCLUSIVE')
            for row in a['coverage_map']:
                row.update(static_status='PASS',runtime_status='NOT_APPLICABLE',reason='Simulated test fixture',evidence=[{'method':'fixture','reference':'App.tsx:1'}])
            for row in a['feature_matrix']:
                row.update(status='NOT_APPLICABLE',reason='Synthetic scoring fixture')
            # New engine refuses a synthetic static-only GO; preserve legacy gate behavior separately.
            self.assertEqual(verdict(),'INCONCLUSIVE')
            inventory=run/'inventory.json';old=json.loads(inventory.read_text())
            old['engine_version']='1.1.1-rc.1';inventory.write_text(json.dumps(old))
            a['version']='1.1.1-rc.1'
            self.assertEqual(verdict(),'GO CANDIDATE')
            a['checks'][0].update(status='FAIL',severity='critical',impact='Fixture risk',recommendation='Fixture fix')
            self.assertEqual(verdict(),'NO-GO')
            a['coverage_map'][0]['evidence']=['invalid'];p.write_text(json.dumps(a))
            self.run_cli(root,'report','--run',run.name,code=2)
