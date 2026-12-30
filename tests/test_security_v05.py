import sys
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'sentinel/scripts'))
from security import Security

class SecurityTests(unittest.TestCase):
    def test_redaction_and_candidates(self):
        scanner=Security()
        scanner.inspect('app.ts', 'const apiKey = "demoSecret1234";\nel.innerHTML = data;\nrequireAuth();\nconst options = {httpOnly: false};')
        result=scanner.finalize({})
        self.assertEqual(result['counts']['secret_literal'],1)
        self.assertEqual(result['counts']['html_injection_sink'],1)
        self.assertEqual(result['counts']['auth_guard_marker'],1)
        self.assertEqual(result['counts']['insecure_cookie_candidate'],1)
        self.assertNotIn('demoSecret1234',json.dumps(result))
        self.assertEqual(result['dependency_advisories'],'NOT_VERIFIED')
    def test_limit(self):
        scanner=Security()
        scanner.inspect('app.ts', 'eval(input);\n'*1100)
        self.assertEqual(scanner.finalize({})['omitted_candidates'],100)
