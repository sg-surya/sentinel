import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sentinel/scripts'))
from browser_probe import WebSignals, origin
class WebTests(unittest.TestCase):
    def test_static(self):
        s=WebSignals(); s.inspect('App.tsx','<img src="x"/>\n<img alt="ok"/>\n<input type="text"/>')
        self.assertEqual(s.finalize()['counts']['image_missing_alt_candidate'],1)
        self.assertEqual(s.finalize()['counts']['unlabelled_input_candidate'],1)
    def test_loopback_only(self):
        self.assertEqual(origin('http://127.0.0.1:8000/'),('http','127.0.0.1',8000))
        for url in ['https://example.com','http://localhost/?secret=x','http://user@localhost/','file:///tmp/a','http://localhost.evil/']:
            with self.assertRaises(ValueError): origin(url)

class BrowserIntegrationTests(unittest.TestCase):
    def test_browser_fixture(self):
        import os
        if os.getenv('SENTINEL_BROWSER_TEST')!='1':
            self.skipTest('Optional browser runtime not enabled')
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from browser_probe import probe
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers()
                self.wfile.write(b'<html><body><img src="/image"><div style="width:600px">test</div></body></html>')
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            result=probe('http://127.0.0.1:'+str(server.server_port)+'/',os.getenv('SENTINEL_CHROMIUM_EXECUTABLE'))
            self.assertTrue(result['measurements'][0]['horizontal_overflow'])
            self.assertEqual(result['measurements'][0]['images_missing_alt'],1)
            self.assertFalse(result['measurements'][1]['horizontal_overflow'])
        finally: server.shutdown();server.server_close()
        # Render the installed fixed dashboard in a real browser and exercise its filter.
        import tempfile
        import subprocess
        import json
        from playwright.sync_api import sync_playwright
        runner=Path(__file__).resolve().parents[1]/'sentinel/scripts/sentinel.py'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'index.html').write_text('<main>Example</main>',encoding='utf-8')
            (root/'db.js').write_text('import {getDocs} from "firebase/firestore";\ngetDocs(q);\ngetDocs(q);',encoding='utf-8')
            run=Path(subprocess.check_output([sys.executable,str(runner),'init','--root',tmp],text=True).strip())
            subprocess.check_output([sys.executable,str(runner),'inspect','--root',tmp,'--run',run.name,'--file','db.js'],text=True)
            a=json.loads((run/'assessment.json').read_text())
            a['workload_scenarios']=[{'journey':'Synthetic dashboard','basis':'ESTIMATED','assumptions':'Fixture only','daily_sessions':100,'invocations_per_session':1,'current':{'reads':5,'writes':1},'proposed':{'reads':2,'writes':1}}]
            a['detailed_findings']=[{'id':'F-demo','check_id':'DAT-02','status':'SUSPECTED','severity':'medium','title':'Repeated query candidate','observation':'Two calls','impact':'Possible extra reads','recommendation':'Measure and deduplicate if appropriate','verification':'Compare fixture queries','evidence':[{'method':'source_inspection','reference':'db.js:2-3'}]}]
            (run/'assessment.json').write_text(json.dumps(a),encoding='utf-8')
            report=Path(subprocess.check_output([sys.executable,str(runner),'report','--root',tmp,'--run',run.name],text=True).strip())
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,executable_path=os.getenv('SENTINEL_CHROMIUM_EXECUTABLE'))
                try:
                    page=browser.new_page(viewport={'width':360,'height':800})
                    page.goto((report/'dashboard.html').as_uri())
                    self.assertEqual(page.locator('#visible').inner_text(),'32 of 32 checks')
                    self.assertIn('Synthetic dashboard',page.locator('main').inner_text())
                    self.assertIn('Repeated query candidate',page.locator('#findings + .card').inner_text())
                    self.assertIn('Firestore · Read',page.locator('main').inner_text())
                    page.locator('#status').select_option('FAIL')
                    self.assertEqual(page.locator('#visible').inner_text(),'0 of 32 checks')
                    page.locator('#status').select_option('NOT_VERIFIED')
                    self.assertEqual(page.locator('#visible').inner_text(),'32 of 32 checks')
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                finally: browser.close()
