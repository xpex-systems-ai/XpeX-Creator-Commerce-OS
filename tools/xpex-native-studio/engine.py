"""XPeX Native Render engine — stdlib + local Blender/FFmpeg, no network."""
import argparse, array, hashlib, json, math, os, re, shutil, subprocess, sys, wave
from pathlib import Path
HERE=Path(__file__).resolve().parent
def capabilities():
    return {'avatar3d':bool(shutil.which('blender') and shutil.which('ffmpeg') and shutil.which('ffprobe')),
            'neural_video':False,'neural_avatar':False,'local_tts':False,'audio_driven_mouth':True,
            'external_api':False,'new_api_charges':0,'note':'Avatar robótico original; boca por amplitude, não fonemas. Sem modelos neurais instalados.'}
def validate(data):
    if not isinstance(data,dict):raise ValueError('Manifesto inválido')
    if set(data)-{'title','seconds','accent','framing','quality'}:raise ValueError('Campo desconhecido')
    title=data.get('title','Avatar XPeX')
    if not isinstance(title,str) or not 1<=len(title)<=100:raise ValueError('Título inválido')
    seconds=data.get('seconds',2)
    if type(seconds) is not int or not 1<=seconds<=60:raise ValueError('Duração 1–60 s')
    accent=data.get('accent','#28C8C9')
    if not isinstance(accent,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',accent):raise ValueError('Cor inválida')
    framing=data.get('framing','full');quality=data.get('quality','draft')
    if framing not in ('full','portrait') or quality not in ('draft','standard'):raise ValueError('Modo inválido')
    if quality=='draft' and seconds>5:raise ValueError('Prévia até 5 s')
    w,h,fps=(240,426,8) if quality=='draft' else (540,960,24)
    return dict(title=title,seconds=seconds,accent=accent,framing=framing,quality=quality,width=w,height=h,fps=fps)
def audio_envelope(audio,frames,fps):
    if audio is None:return [0.0]*frames
    if audio.stat().st_size>32*1024*1024:raise ValueError('WAV maior que 32 MB')
    with wave.open(str(audio),'rb') as w:
        if w.getsampwidth()!=2 or w.getnchannels() not in (1,2) or not 8000<=w.getframerate()<=48000:raise ValueError('WAV PCM 16-bit mono/estéreo 8–48 kHz')
        rate=w.getframerate();channels=w.getnchannels();result=[]
        for i in range(frames):
            start=min(w.getnframes(),int(i*rate/fps));end=min(w.getnframes(),int((i+1)*rate/fps));w.setpos(start)
            values=array.array('h',w.readframes(end-start))
            if sys.byteorder!='little':values.byteswap()
            rms=math.sqrt(sum(x*x for x in values)/max(1,len(values)))/32768
            result.append(min(1,rms*10))
        return result
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def run(args,timeout,log):
    with log.open('ab') as f:subprocess.run(args,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout,cwd=log.parent)
def render(data,out,audio=None):
    spec=validate(data);out=Path(out).resolve();audio=Path(audio).resolve() if audio else None
    if not capabilities()['avatar3d']:raise RuntimeError('Blender, FFmpeg e ffprobe locais necessários')
    spec['envelope']=audio_envelope(audio,spec['seconds']*spec['fps'],spec['fps'])
    out.mkdir(parents=True,exist_ok=False);manifest=out/'manifest.json';manifest.write_text(json.dumps(spec,ensure_ascii=False),encoding='utf-8')
    log=out/'render.log'
    run([shutil.which('blender'),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',str(HERE/'avatar.py'),'--',str(manifest)],7200,log)
    shutil.copyfile(out/'frame-0001.png',out/'cover.png')
    args=[shutil.which('ffmpeg'),'-nostdin','-v','error','-n','-framerate',str(spec['fps']),'-i',str(out/'frame-%04d.png')]
    if audio:args+=['-protocol_whitelist','file,pipe','-i',str(audio),'-map','0:v:0','-map','1:a:0','-af','apad','-c:a','aac','-b:a','128k']
    else:args+=['-map','0:v:0','-an']
    args+=['-t',str(spec['seconds']),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'avatar.mp4')]
    run(args,300,log)
    probe=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-show_streams','-show_format','-of','json',str(out/'avatar.mp4')],timeout=60))
    video=next(x for x in probe['streams'] if x['codec_type']=='video')
    assert (video['width'],video['height'])==(spec['width'],spec['height'])
    assert abs(float(probe['format']['duration'])-spec['seconds'])<.15
    assert any(x['codec_type']=='audio' for x in probe['streams'])==bool(audio)
    frames=list(out.glob('frame-*.png'));assert len(frames)==spec['seconds']*spec['fps'];assert len({sha(f) for f in frames[:min(8,len(frames))]})>1
    proof={'engine':'xpex-native-avatar-v1','mode':'rendered-3d-procedural','seconds':spec['seconds'],'width':video['width'],'height':video['height'],'fps':spec['fps'],'audio':bool(audio),'mouth':'audio-amplitude' if audio else 'closed','distinct_frames_verified':True,'publication':'not-published','external_api_calls':0,'outputs':{k:sha(out/k) for k in ('avatar.mp4','avatar.blend','cover.png')}}
    (out/'evidence.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    for f in frames:f.unlink()
    return proof
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('output',type=Path);p.add_argument('--audio',type=Path);a=p.parse_args()
    print(json.dumps(render(json.loads(a.manifest.read_text()),a.output,a.audio),indent=2))
