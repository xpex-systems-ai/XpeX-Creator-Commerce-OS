"""Local-only studio API. No outbound API calls, no auth secrets in repo."""
import base64, binascii, json, os, re, tempfile, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from engine import HERE, capabilities, validate, render
HOST='127.0.0.1';PORT=int(os.environ.get('XPEX_STUDIO_PORT','8765'))
ROOT=Path(os.environ.get('XPEX_STUDIO_DATA',str(Path.home()/'.xpex-native-studio'))).resolve()
MAX_BODY=45*1024*1024
ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
lock=threading.Lock();jobs={}
def worker(job,spec,audio):
    try:
        with lock:jobs[job]['status']='rendering'
        with tempfile.TemporaryDirectory() as tmp:
            source=None
            if audio:
                source=Path(tmp)/'voice.wav';source.write_bytes(audio)
            evidence=render(spec,ROOT/job,source)
        with lock:jobs[job].update(status='complete',evidence=evidence)
    except Exception as e:
        with lock:jobs[job].update(status='failed',error=type(e).__name__+': '+str(e)[:240])
def submit(payload):
    if not isinstance(payload,dict) or set(payload)-{'manifest','audio_wav_base64'}:raise ValueError('Pedido inválido')
    spec=payload.get('manifest');validate(spec);encoded=payload.get('audio_wav_base64')
    audio=None
    if encoded is not None:
        if not isinstance(encoded,str):raise ValueError('Áudio inválido')
        audio=base64.b64decode(encoded,validate=True)
        if len(audio)>32*1024*1024:raise ValueError('Áudio > 32 MB')
    if not capabilities()['avatar3d']:raise ValueError('Motor local indisponível')
    with lock:
        if any(v['status'] in ('queued','rendering') for v in jobs.values()):raise ValueError('Uma renderização por vez')
        job=uuid.uuid4().hex;jobs[job]={'id':job,'status':'queued','title':spec.get('title','Avatar XPeX')}
    threading.Thread(target=worker,args=(job,spec,audio),daemon=True).start()
    return jobs[job].copy()
class Handler(BaseHTTPRequestHandler):
    def respond(self,status,content,ctype='application/json'):
        if ctype=='application/json':content=json.dumps(content,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; media-src 'self'; img-src 'self' data:; frame-ancestors 'none'");self.end_headers();self.wfile.write(content)
    def local(self):
        return self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}') and self.headers.get('Origin') in (None,f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}')
    def do_GET(self):
        if not self.local():return self.respond(403,{'error':'Local only'})
        path=urlsplit(self.path).path
        if path=='/':return self.respond(200,(HERE/'index.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/api/capabilities':return self.respond(200,capabilities())
        if path=='/api/neural/capabilities':
            from neural import capabilities as neural_capabilities
            return self.respond(200,neural_capabilities())
        if path=='/api/jobs':
            with lock:result=[dict(x) for x in jobs.values()]
            for p in ROOT.iterdir():
                if re.fullmatch('[0-9a-f]{32}',p.name) and not any(v['id']==p.name for v in result) and (p/'evidence.json').is_file():
                    try:result.append({'id':p.name,'status':'complete','title':json.loads((p/'manifest.json').read_text())['title'],'evidence':json.loads((p/'evidence.json').read_text())})
                    except (OSError,ValueError,KeyError):pass
            return self.respond(200,result)
        match=re.fullmatch(r'/media/([0-9a-f]{32})/(avatar\.mp4|cover\.png|evidence\.json|avatar\.blend)',path)
        if match:
            job,name=match.groups();base=ROOT/job;file=base/name
            if base.is_symlink() or file.is_symlink() or not (base/'evidence.json').is_file() or not file.is_file():return self.respond(404,{'error':'Não encontrado'})
            mime={'avatar.mp4':'video/mp4','cover.png':'image/png','evidence.json':'application/json','avatar.blend':'application/octet-stream'}[name]
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(file.stat().st_size));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.end_headers()
            with file.open('rb') as f:
                import shutil;shutil.copyfileobj(f,self.wfile)
            return
        self.respond(404,{'error':'Não encontrado'})
    def do_POST(self):
        if not self.local() or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.respond(403,{'error':'Somente JSON local'})
        if self.path!='/api/jobs':return self.respond(404,{'error':'Não encontrado'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=MAX_BODY:raise ValueError('Tamanho inválido')
            payload=json.loads(self.rfile.read(n));self.respond(202,submit(payload))
        except (ValueError,TypeError,binascii.Error) as e:self.respond(400,{'error':str(e)})
if __name__=='__main__':
    print(f'XPeX Native Studio: http://{HOST}:{PORT}',flush=True);ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
