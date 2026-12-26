const fs=require('node:fs'),http=require('node:http'),assert=require('node:assert/strict'),crypto=require('node:crypto'),path=require('node:path'),{spawnSync}=require('node:child_process'),{chromium}=require('playwright');
(async()=>{
const src=fs.readFileSync(process.env.XPEX_FACTORY_ROUTE||path.resolve(__dirname,'../../apps/frontend/src/app/xpex-commerce/factory/route.ts'),'utf8');
const html=src.match(/const html = String.raw`([\s\S]*?)`;\nconst csp/)[1], csp=JSON.parse(src.match(/^const csp = (.*);$/m)[1]);
assert.ok(csp.includes("connect-src 'none'"));const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];assert.ok(csp.includes(crypto.createHash('sha256').update(script).digest('base64')));
const server=http.createServer((req,res)=>{res.writeHead(200,{'content-type':'text/html; charset=utf-8','content-security-policy':csp});res.end(html)});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
let browser;
try{
browser=await chromium.launch({headless:true,args:['--no-sandbox']});const page=await browser.newPage({acceptDownloads:true,viewport:{width:1280,height:900}}),errors=[],external=[];
page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:')&&!r.url().startsWith('blob:'))external.push(r.url())});
const el=id=>page.locator('#'+id),wait=s=>page.waitForFunction(s=>document.querySelector('#status').textContent.includes(s),s),dl=async id=>{const [d]=await Promise.all([page.waitForEvent('download'),el(id).click()]);const file=await d.path();return {file,bytes:fs.readFileSync(file)}};
await page.goto('http://127.0.0.1:'+server.address().port);assert.equal(await page.title(),'XPeX AI Creative Factory');await page.waitForTimeout(300);await el('animate').click();
const original=await el('scene').evaluate(c=>c.toDataURL());await el('shape').selectOption('diamond');assert.notEqual(await el('scene').evaluate(c=>c.toDataURL()),original);
const png=await dl('png');assert.equal(png.bytes.subarray(1,4).toString(),'PNG');assert.equal(png.bytes.readUInt32BE(16),720);assert.equal(png.bytes.readUInt32BE(20),1280);console.log('PASS PNG + geometry');
await el('duration').fill('0');await el('manifest').click();await wait('Duração inválida');await el('duration').fill('1');const manifest=JSON.parse((await dl('manifest')).bytes);assert.equal(manifest.shape,'diamond');assert.equal(manifest.publication,'not-published');assert.equal(manifest.duration,1);console.log('PASS manifest + validation');
await el('speak').click();await wait('Digite a narração');await el('narration').fill('Teste de voz local');await el('speak').click();await page.waitForFunction(()=>/local|falhou/.test(document.querySelector('#status').textContent));await el('stopSpeech').click();
const wav=Buffer.alloc(16044);wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(8000,24);wav.writeUInt32LE(16000,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(16000,40);
await el('audio').setInputFiles({name:'test.wav',mimeType:'audio/wav',buffer:wav});assert.match(await el('audioStatus').textContent(),/test.wav/);
const video=await dl('video');assert.equal(video.bytes.subarray(0,4).toString('hex'),'1a45dfa3');assert.ok(video.bytes.length>1000);const probe=spawnSync('ffprobe',['-v','error','-show_entries','stream=codec_type','-of','json',video.file],{encoding:'utf8'});assert.equal(probe.status,0,probe.stderr);assert.deepEqual(JSON.parse(probe.stdout).streams.map(s=>s.codec_type).sort(),['audio','video']);console.log('PASS WebM audio + video');
await el('duration').fill('4');await el('video').click();await page.waitForTimeout(300);await el('cancel').click();await wait('cancelada');await page.waitForFunction(()=>document.querySelector('#cancel').disabled);console.log('PASS cancel');
await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);console.log('PASS mobile + no external requests + no JS errors');
}finally{if(browser)await browser.close();server.close()}
})().catch(e=>{console.error(e);process.exit(1)});
