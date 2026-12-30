import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
RUNNER=pathlib.Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'
class ReportingTests(unittest.TestCase):
    def test_dashboard_and_structured_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/'app.js').write_text('const a=1;',encoding='utf8')
            def run(*args):
                return pathlib.Path(subprocess.check_output([sys.executable,str(RUNNER),*args,'--root',tmp],text=True).strip())
            folder=run('init')
            run('inspect','--run',folder.name,'--file','app.js')
            a=json.loads((folder/'assessment.json').read_text())
            a['checks'][0].update(status='PARTIAL',severity='high',observation='<script>alert(1)</script>',evidence=[{'method':'static','reference':'app.js:1'}],impact='risk',recommendation='fix')
            (folder/'assessment.json').write_text(json.dumps(a))
            out=run('report','--run',folder.name)
            h=(out/'dashboard.html').read_text(encoding='utf8')
            self.assertNotIn('<script>alert(1)</script>',h)
            self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',h)
            self.assertIn('All engineering checks',h)
            self.assertEqual(len(json.loads((out/'findings.json').read_text())['checks']),32)
            self.assertEqual(json.loads((out/'scores.json').read_text())['verdict'],'INCONCLUSIVE')
