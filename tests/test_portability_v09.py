import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from install import install

class PortabilityTests(unittest.TestCase):
    def test_manifest_and_links(self):
        p=root/'sentinel/SKILL.md'
        content=p.read_text(encoding='utf8')
        self.assertTrue(content.startswith('---\nname: sentinel\n'))
        front=content.split('---',2)[1]
        self.assertLessEqual(len(re.search(r'^description: (.+)$',front,re.M).group(1)),1024)
        self.assertLess(len(content.splitlines()),500)
        for target in re.findall(r'\]\(([^)]+)\)',content):
            self.assertTrue((p.parent/target).is_file(),target)
        domains=json.loads((p.parent/'assets/checks.json').read_text())['domains']
        self.assertEqual(len({c['id'] for d in domains for c in d['checks']}),32)
    def test_all_host_install_layouts(self):
        for host,directory in [('claude','.claude'),('codex','.agents'),('antigravity','.agents')]:
            with self.subTest(host=host),tempfile.TemporaryDirectory() as tmp:
                dest=install(tmp,host)
                self.assertEqual(dest,Path(tmp).resolve()/directory/'skills/sentinel')
                self.assertEqual((dest/'SKILL.md').read_bytes(),(root/'sentinel/SKILL.md').read_bytes())
                with self.assertRaises(FileExistsError): install(tmp,host)
