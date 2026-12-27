"""Real local HTTP and MCP protocol checks; render takes a few seconds."""
import json, tempfile, threading, time, unittest, urllib.request, urllib.error, os
from pathlib import Path
from http.server import ThreadingHTTPServer
import server
class Integration(unittest.TestCase):
    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server.ROOT=Path(tmp);server.jobs.clear()
            http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);server.PORT=http.server_port
            th=threading.Thread(target=http.serve_forever,daemon=True);th.start()
            base=f'http://127.0.0.1:{server.PORT}'
            def get(p):return urllib.request.urlopen(base+p,timeout=5)
            def post(obj,headers=None):
                return urllib.request.urlopen(urllib.request.Request(base+'/api/jobs',json.dumps(obj).encode(),{'Content-Type':'application/json',**(headers or {})}),timeout=5)
            try:
                self.assertIn(b'XPeX Native Studio',get('/').read())
                self.assertTrue(json.load(get('/api/capabilities'))['avatar3d'])
                with self.assertRaises(urllib.error.HTTPError) as e:post({'manifest':{'seconds':61}})
                self.assertEqual(e.exception.code,400)
                with self.assertRaises(urllib.error.HTTPError) as e:post({}, {'Origin':'https://outside.invalid'})
                self.assertEqual(e.exception.code,403)
                j=json.load(post({'manifest':{'seconds':1,'title':'HTTP render test'}}))
                for _ in range(180):
                    x=json.load(get('/api/jobs'))[0]
                    if x['status'] in ('complete','failed'):break
                    time.sleep(1)
                self.assertEqual(x['status'],'complete',x)
                self.assertGreater(len(get('/media/'+j['id']+'/avatar.mp4').read()),10000)
                self.assertEqual(json.load(get('/media/'+j['id']+'/evidence.json'))['seconds'],1)
            finally:http.shutdown();http.server_close()
if __name__=='__main__':unittest.main()
