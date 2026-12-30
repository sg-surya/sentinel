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
            result=probe('http://127.0.0.1:'+str(server.server_port)+'/')
            self.assertTrue(result['measurements'][0]['horizontal_overflow'])
            self.assertEqual(result['measurements'][0]['images_missing_alt'],1)
            self.assertFalse(result['measurements'][1]['horizontal_overflow'])
        finally: server.shutdown();server.server_close()
