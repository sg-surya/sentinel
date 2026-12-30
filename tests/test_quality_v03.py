import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'

class QualityTests(unittest.TestCase):
    def test_metrics_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);(root/'src').mkdir()
            (root/'package.json').write_text(json.dumps({'dependencies':{'react':'1','axios':'1','unused-example':'1'},'devDependencies':{'vite':'1'}}))
            duplicate='\n'.join(f'const value{i} = {i};' for i in range(10))
            (root/'src/a.ts').write_text("import { b } from './b';\nimport axios from 'axios';\n"+duplicate+'\nexport const a=1;')
            (root/'src/b.ts').write_text("import { a } from './a';\n"+duplicate+'\nexport const b=2;')
            (root/'src/c.ts').write_text("import { z } from './missing';\n// import x from 'unused-example';\nconst msg='DO_NOT_LEAK';")
            (root/'src/big.ts').write_text('\n'.join(f'const n{i} = {i};' for i in range(420)))
            def run(*args):
                x=subprocess.run([sys.executable,str(RUNNER),*args,'--root',str(root)],capture_output=True,text=True)
                self.assertEqual(x.returncode,0,x.stderr)
                return pathlib.Path(x.stdout.strip())
            folder=run('init')
            inv=json.loads((folder/'inventory.json').read_text())
            q=inv['quality_candidates'];m=q['metrics']
            self.assertEqual(m['analyzed_files'],4)
            self.assertGreaterEqual(m['duplicate_candidate_lines_lower_bound'],20)
            self.assertLessEqual(m['duplicate_candidate_percent_lower_bound'],100)
            self.assertEqual(q['circular_import_groups'],[['src/a.ts','src/b.ts']])
            self.assertEqual(m['large_file_candidates'],1)
            self.assertEqual(m['unresolved_relative_imports'],1)
            self.assertIn('unused-example',q['dependencies_without_observed_static_import'])
            self.assertNotIn('axios',q['dependencies_without_observed_static_import'])
            self.assertNotIn('vite',q['dependencies_without_observed_static_import'])
            self.assertNotIn('DO_NOT_LEAK',json.dumps(q))
            self.assertNotIn('const value0',json.dumps(q))
            out=run('report','--run',folder.name)
            self.assertIn('Static quality metrics',(out/'reports/01-code-quality.md').read_text())
            self.assertIn('Code quality signals',(out/'dashboard.html').read_text())
            self.assertIsNone(json.loads((out/'scores.json').read_text())['overall'])
    def test_cycle_algorithm_deep_graph(self):
        sys.path.insert(0,str(RUNNER.parent))
        from quality import strongly_connected
        nodes={str(i) for i in range(3000)}
        edges=[(str(i),str(i+1)) for i in range(2999)]+[('2999','2998')]
        self.assertEqual(strongly_connected(nodes,edges),[['2998','2999']])
    def test_window_cap_disclosed(self):
        sys.path.insert(0,str(RUNNER.parent))
        import quality
        old=quality.MAX_WINDOWS
        try:
            quality.MAX_WINDOWS=2
            q=quality.Quality()
            q.inspect('x.ts','\n'.join(f'const x{i} = {i};' for i in range(30)))
            result=q.finalize({},[])
            self.assertTrue(result['analysis_incomplete'])
            self.assertEqual(result['partially_scanned_files'],['x.ts'])
            self.assertEqual(result['metrics']['duplicate_windows_evaluated'],2)
        finally: quality.MAX_WINDOWS=old
if __name__=='__main__': unittest.main(verbosity=2)
