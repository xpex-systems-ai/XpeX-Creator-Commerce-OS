#!/usr/bin/env python3
"""Offline renderer. No downloads, HTTP, provider SDKs, publishing, or shell execution."""
import argparse, json, os, re, shutil, subprocess, sys, wave, hashlib
from pathlib import Path

SHAPES={'cube','diamond','prism'}
def validate(p):
    if not isinstance(p,dict) or p.get('schema')!='xpex-factory-v1' or p.get('publication')!='not-published':raise ValueError('Unsupported manifest')
    if p.get('shape') not in SHAPES:raise ValueError('Invalid shape')
    for k in ('color','background'):
        if not isinstance(p.get(k),str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',p[k]):raise ValueError('Invalid color')
    if type(p.get('duration')) is not int or not 1<=p['duration']<=60:raise ValueError('Invalid duration')
    for k,n in [('title',80),('narration',1500)]:
        if not isinstance(p.get(k),str) or len(p[k])>n:raise ValueError('Invalid text')
    return {k:p[k] for k in ('schema','publication','shape','color','background','duration','title','narration')}

def run(args,timeout):
    subprocess.run(args,check=True,timeout=timeout,stdin=subprocess.DEVNULL)

def file_hash(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def voice(model,text,out,confirmed):
    if not confirmed:raise ValueError('Review model and dataset licence before enabling Piper')
    if not model.is_file() or model.suffix!='.onnx' or not Path(str(model)+'.json').is_file():raise ValueError('Local .onnx and .onnx.json required; no downloads')
    if not text.strip():raise ValueError('Narration is empty')
    from piper_tts import PiperVoice
    v=PiperVoice.load(str(model),use_cuda=False)
    with wave.open(str(out),'wb') as wav:v.synthesize_wav(text,wav)
    with wave.open(str(out),'rb') as wav:
        if wav.getnframes()==0:raise ValueError('Empty speech output')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--draft',action='store_true',help='180x320 / 6fps, at most 4 seconds')
    ap.add_argument('--audio',type=Path,help='Existing audio with rights to use')
    ap.add_argument('--piper-model',type=Path,help='Already installed local ONNX model')
    ap.add_argument('--confirm-voice-license',action='store_true')
    a=ap.parse_args();p=validate(json.loads(a.manifest.read_text(encoding='utf-8')))
    if a.draft and p['duration']>4:raise ValueError('Draft maximum 4 seconds')
    if a.audio and a.piper_model:raise ValueError('Choose a single audio source')
    if a.audio and (not a.audio.is_file() or a.audio.stat().st_size>100*1024*1024):raise ValueError('Audio unavailable or too large')
    if a.piper_model and (not a.confirm_voice_license or not a.piper_model.is_file() or a.piper_model.suffix!='.onnx' or not Path(str(a.piper_model)+'.json').is_file()):raise ValueError('Review license and provide installed model files')
    blender=shutil.which('blender');ffmpeg=shutil.which('ffmpeg')
    if not blender or not ffmpeg:raise RuntimeError('Install Blender and FFmpeg locally before running; automatic installation is disabled')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False) # refuse overwriting any existing directory
    manifest=out/'manifest.json';manifest.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
    audio=a.audio.resolve() if a.audio else None
    if a.piper_model:
        audio=out/'narration.wav';voice(a.piper_model.resolve(),p['narration'],audio,a.confirm_voice_license)
    renderer=Path(__file__).resolve().with_name('blender_scene.py')
    run([blender,'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',str(renderer),'--',str(manifest),str(out),'draft' if a.draft else 'final'],timeout=7200)
    frame=out/'frame-0001.png'
    if not frame.is_file():raise RuntimeError('Blender did not render a frame')
    shutil.copyfile(frame,out/'cover.png')
    fps='6' if a.draft else '24';cmd=[ffmpeg,'-nostdin','-hide_banner','-loglevel','error','-n','-framerate',fps,'-i',str(out/'frame-%04d.png')]
    if audio:cmd+=['-protocol_whitelist','file,pipe','-i',str(audio),'-map','0:v:0','-map','1:a:0','-af','apad','-c:a','aac','-b:a','128k']
    else:cmd+=['-map','0:v:0','-an']
    cmd+=['-t',str(p['duration']),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'animation.mp4')]
    run(cmd,300)
    proof={'schema':'xpex-local-evidence-v1','publication':'not-published','mode':'draft' if a.draft else 'final','audio':'piper-local' if a.piper_model else 'user-local' if a.audio else 'silent','outputs':[{ 'name':f.name,'bytes':f.stat().st_size,'sha256':file_hash(f)} for f in [out/'scene.blend',out/'cover.png',out/'animation.mp4']]}
    if a.piper_model:proof['outputs'].append({'name':audio.name,'bytes':audio.stat().st_size,'sha256':file_hash(audio)})
    (out/'evidence.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps(proof,indent=2))
if __name__=='__main__':main()
