import http from 'node:http';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout as sleep } from 'node:timers/promises';
import { isAuthorized, pathAllowed } from './xpex-preview-gate.mjs';

const user = 'xpex-preview';
const password = process.env.XPEX_PREVIEW_PASSWORD;
const outerPort = Number(process.env.PORT || '10000');
const innerPort = 4217;
if (process.env.RENDER !== 'true' || !password || password.length < 32 ||
    process.env.NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED !== 'false' ||
    process.env.XPEX_COMMERCE_REQUIRE_AUTH === 'true' ||
    !Number.isInteger(outerPort) || outerPort === innerPort) {
  console.error('Protected preview prerequisites missing; refusing to start.');
  process.exit(1);
}
// Only the authenticated reverse proxy is externally bound. Never send its password to Next.
const childEnv = {...process.env, NODE_ENV:'production', XPEX_RENDER_PROTECTED_PREVIEW:'true',
  XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED:'true', NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED:'false'};
delete childEnv.XPEX_PREVIEW_PASSWORD;
delete childEnv.BACKEND_INTERNAL_URL;
delete childEnv.BACKEND_URL;
delete childEnv.NEXT_PUBLIC_BACKEND_URL;
const child = spawn(process.execPath, ['../../node_modules/next/dist/bin/next','start','-H','127.0.0.1','-p',String(innerPort)], {
  cwd: new URL('../apps/frontend/',import.meta.url), env:childEnv, stdio:'inherit',
});
let ready = false;
let stopping = false;
const responseHeaders = {'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow','X-Content-Type-Options':'nosniff'};
const server = http.createServer((req,res)=>{
  const reply=(code, body, extra={})=>{res.writeHead(code,{...responseHeaders,'Content-Type':'text/plain; charset=utf-8',...extra});res.end(body);};
  if (req.url === '/_xpex_health' && req.method === 'GET') {reply(ready?200:503,ready?'ok':'starting');return;}
  if (!isAuthorized(req.headers.authorization,user,password)) {reply(401,'Protected XPeX preview',{'WWW-Authenticate':'Basic realm="XPeX Preview", charset="UTF-8"'});return;}
  if (!['GET','HEAD'].includes(req.method || '') || !pathAllowed(req.url)) {reply(404,'Not found');return;}
  const headers={host:req.headers.host || 'localhost','x-forwarded-proto':'https'};
  for (const key of ['accept','accept-language','user-agent','rsc','next-router-state-tree','next-router-prefetch','next-url','purpose']) {
    if (req.headers[key] !== undefined) headers[key] = req.headers[key];
  }
  const upstream=http.request({hostname:'127.0.0.1',port:innerPort,path:req.url,method:req.method,headers,timeout:30000},r=>{
    const clean={...r.headers};
    for(const k of ['connection','keep-alive','transfer-encoding','set-cookie','cache-control','x-robots-tag']) delete clean[k];
    res.writeHead(r.statusCode || 502,{...clean,...responseHeaders});r.pipe(res);
  });
  upstream.on('timeout',()=>upstream.destroy());
  upstream.on('error',()=>{if(!res.headersSent)reply(502,'Preview unavailable');else res.destroy();});
  upstream.end();
});
function stop(code=0){ if(stopping)return; stopping=true;ready=false;server.close();child.kill('SIGTERM');setTimeout(()=>process.exit(code),1000).unref(); }
process.on('SIGTERM',()=>stop());process.on('SIGINT',()=>stop());
child.on('exit',()=>stop(1));child.on('error',()=>stop(1));
server.listen(outerPort,'0.0.0.0');await once(server,'listening');
const auth = 'Basic '+Buffer.from(user+':'+password).toString('base64');
for(let i=0;i<60;i++) {
  try {
    const url='http://127.0.0.1:'+outerPort+'/xpex-commerce';
    const deny=await fetch(url,{redirect:'manual',signal:AbortSignal.timeout(5000)});
    const allow=await fetch(url,{headers:{Authorization:auth},redirect:'manual',signal:AbortSignal.timeout(5000)});
    if(deny.status===401 && allow.status===200 && allow.headers.get('x-xpex-preview-gate')==='enabled'){
      const diagnostics=await Promise.all(['/xpex-commerce/preview-status','/xpex-commerce/deploy-readiness'].map(path=>fetch('http://127.0.0.1:'+outerPort+path,{headers:{Authorization:auth},redirect:'manual',signal:AbortSignal.timeout(10000)})));
      const blocked=await fetch('http://127.0.0.1:'+outerPort+'/api/xpex-commerce/diagnostics',{headers:{Authorization:auth},signal:AbortSignal.timeout(5000)});
      if(diagnostics.every(r=>r.status===200) && blocked.status===404){ready=true;console.log('XPEX_RENDER_PREVIEW_READY: anon=401 authenticated dashboard=200 diagnostics=200 backend API=404');break;}
    }
  }catch{}
  await sleep(2000);
}
if(!ready){console.error('Preview authentication/readiness check failed.');stop(1);}
