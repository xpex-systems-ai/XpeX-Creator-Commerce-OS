"""GENESIS 005 — offline neural launch gates. Never download, install or call APIs."""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, wave
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get("XPEX_NEURAL_ROOT",str(Path.home()/".xpex-neural"))).resolve()
MODELS={
 "wan-t2v-1.3b":{"model":"Wan-AI/Wan2.1-T2V-1.3B-Diffusers","license":"Apache-2.0","source":"https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B-Diffusers","mode":"text-to-video","vram_mib":16384,"ram_mib":32768,"disk_gb":29,"packages":["torch","diffusers","transformers","accelerate","safetensors","PIL"],"code":False},
 "wan-s2v-14b":{"model":"Wan-AI/Wan2.2-S2V-14B","license":"Apache-2.0","source":"https://huggingface.co/Wan-AI/Wan2.2-S2V-14B","mode":"image-audio-to-video","vram_mib":81920,"ram_mib":65536,"disk_gb":50,"packages":["torch","transformers","safetensors","PIL"],"code":True,"code_source":"https://github.com/Wan-Video/Wan2.2"}
}
class Blocked(RuntimeError):pass
def run_capture(args,timeout=10):
    return subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout,check=False)
def hardware():
    ram=int(os.sysconf("SC_PHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")/2**20) if hasattr(os,"sysconf") else 0
    for p in (Path("/sys/fs/cgroup/memory.max"),Path("/sys/fs/cgroup/memory/memory.limit_in_bytes")):
        try:
            limit=p.read_text().strip()
            if limit!="max":ram=min(ram,int(limit)//2**20)
        except (OSError,ValueError):pass
    gpu=[];smi=shutil.which("nvidia-smi")
    if smi:
        try:
            r=run_capture([smi,"--query-gpu=index,memory.total,memory.free","--format=csv,noheader,nounits"])
            if r.returncode==0:
                for row in r.stdout.splitlines():
                    i,t,f=map(int,row.split(","));gpu.append({"index":i,"total_mib":t,"free_mib":f})
        except (ValueError,OSError,subprocess.TimeoutExpired):pass
    isolation=False
    if sys.platform=="linux" and shutil.which("unshare"):
        try:isolation=run_capture([shutil.which("unshare"),"--net","--","true"]).returncode==0
        except (OSError,subprocess.TimeoutExpired):pass
    return {"ram_mib":ram,"cpu_count":os.cpu_count(),"cuda_devices":gpu,"network_namespace_available":isolation,"free_disk_bytes":shutil.disk_usage(ROOT if ROOT.is_dir() else Path.home()).free,"ffmpeg":bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def layout(mid):
    base=ROOT/mid
    return base,base/"weights",base/"upstream",base/"approval.json"
def validate_manifest(mid,verify_hashes=False):
    base,weights,code,approval=layout(mid);m=MODELS[mid]
    if base.is_symlink() or not approval.is_file() or approval.is_symlink():raise Blocked("approval.json ausente")
    a=json.loads(approval.read_text(encoding="utf-8"))
    if not isinstance(a,dict) or a.get("model")!=m["model"] or a.get("license")!=m["license"] or a.get("commercial_reviewed") is not True or a.get("dependency_licenses_reviewed") is not True or a.get("operator_approved") is not True:raise Blocked("Licença, origem e aprovação de dependências pendentes")
    if not re.fullmatch(r"[0-9a-f]{40,64}",str(a.get("model_revision",""))):raise Blocked("Revisão imutável dos pesos pendente")
    if m["code"] and (a.get("code_source")!=m["code_source"] or not re.fullmatch(r"[0-9a-f]{40}",str(a.get("code_revision",""))) or a.get("pickle_risk_reviewed") is not True):raise Blocked("Código upstream ou checkpoints pickle não revisados")
    files=a.get("files")
    if not isinstance(files,dict) or not files or len(files)>10000:raise Blocked("Inventário de hashes ausente/inválido")
    required={"weights/model_index.json"} if not m["code"] else {"upstream/generate.py","weights/config.json"}
    if not required<=set(files):raise Blocked("Arquivos essenciais ausentes no inventário")
    if not any(k.startswith("weights/") and k.endswith(".safetensors") for k in files):raise Blocked("Pesos safetensors não identificados")
    actual=set()
    for folder in ([weights,code] if m["code"] else [weights]):
        if not folder.is_dir() or folder.is_symlink():raise Blocked("Snapshot local ausente ou symlink")
        for p in folder.rglob("*"):
            if p.is_symlink():raise Blocked("Symlink no snapshot não permitido")
            if p.is_file():actual.add(p.relative_to(base).as_posix())
    if actual!=set(files):raise Blocked("Arquivos ausentes ou não inventariados")
    for rel,digest in files.items():
        if not re.fullmatch("[0-9a-f]{64}",str(digest)):raise Blocked("Hash SHA-256 inválido")
        p=base/rel
        if not m["code"] and p.suffix.lower() in {".bin",".pt",".pth",".pkl",".pickle",".py",".so",".dll",".exe"}:raise Blocked("Formato executável/pickle não permitido no snapshot Diffusers")
        if verify_hashes and sha(p)!=digest:raise Blocked("Hash divergente: "+rel)
    return a
def gate(mid,hw=None,verify_hashes=False):
    if mid not in MODELS:raise ValueError("Motor desconhecido")
    m=MODELS[mid];hw=hardware() if hw is None else hw;reasons=[]
    if hw["ram_mib"]<m["ram_mib"]:reasons.append("RAM abaixo do piso conservador")
    candidates=[g for g in hw["cuda_devices"] if g["total_mib"]>=m["vram_mib"] and g["free_mib"]>=m["vram_mib"]*.85]
    if not candidates:reasons.append("GPU CUDA/VRAM insuficiente")
    if not hw["network_namespace_available"]:reasons.append("Isolamento de rede Linux indisponível")
    if not hw["ffmpeg"]:reasons.append("FFmpeg/ffprobe ausentes")
    if hw["free_disk_bytes"]<2*1024**3:reasons.append("Espaço livre insuficiente para render")
    missing=[p for p in m["packages"] if importlib.util.find_spec(p) is None]
    if missing:reasons.append("Dependências ausentes: "+", ".join(missing))
    receipt=None
    try:receipt=validate_manifest(mid,verify_hashes and not reasons)
    except (Blocked,OSError,ValueError,TypeError) as e:reasons.append(str(e))
    return {"id":mid,"mode":m["mode"],"license":m["license"],"source":m["source"],"status":"blocked" if reasons else "preflight_passed_not_inference_verified","reasons":reasons,"required_vram_mib":m["vram_mib"],"required_ram_mib":m["ram_mib"],"gpu_index":candidates[0]["index"] if candidates else None,"hashes_verified":bool(receipt and verify_hashes and not reasons),"model_revision":receipt.get("model_revision") if receipt else None}
def capabilities():
    hw=hardware()
    return {"hardware":hw,"engines":[gate(mid,hw) for mid in MODELS],"paid_api":False,"downloads":False,"neural_inference_verified":False}
def validate_request(mid,req):
    if not isinstance(req,dict) or set(req)-{"prompt","seed","orientation","frames","image","audio","rights_confirmed"}:raise ValueError("Manifesto inválido")
    if req.get("rights_confirmed") is not True:raise ValueError("Confirme direitos de uso e autorização das pessoas retratadas")
    prompt=req.get("prompt");seed=req.get("seed",42);orient=req.get("orientation","vertical");frames=req.get("frames",17)
    if not isinstance(prompt,str) or not 1<=len(prompt)<=1500 or "\0" in prompt:raise ValueError("Prompt inválido")
    if type(seed) is not int or not 0<=seed<2**32 or orient not in ("vertical","horizontal") or type(frames) is not int or frames not in (17,33,81):raise ValueError("Parâmetros inválidos")
    if mid=="wan-t2v-1.3b" and ("image" in req or "audio" in req):raise ValueError("Text-to-video não aceita imagem/áudio")
    if mid=="wan-s2v-14b":
        if "frames" in req or orient!="vertical":raise ValueError("Avatar segue a proporção da imagem vertical e duração do áudio")
        for key,exts in (("image",(".png",".jpg",".jpeg")),("audio",(".wav",))):
            value=req.get(key)
            if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.[A-Za-z0-9]{3,4}",value) or Path(value).suffix.lower() not in exts:raise ValueError("Nome de entrada inválido: "+key)
    return dict(prompt=prompt,seed=seed,orientation=orient,frames=frames,**({k:req[k] for k in ("image","audio")} if mid=="wan-s2v-14b" else {}))
def input_file(name):
    p=ROOT/"inputs"/name
    if p.is_symlink() or p.parent.is_symlink() or not p.is_file() or p.stat().st_size>32*1024*1024:raise Blocked("Mídia local ausente ou maior que 32 MiB")
    return p
def prepare_avatar(spec):
    from PIL import Image
    img=input_file(spec["image"]);audio=input_file(spec["audio"])
    with Image.open(img) as im:
        if im.width*im.height>12_000_000 or im.width>=im.height:raise Blocked("Imagem vertical até 12 MP")
        im.verify()
    with wave.open(str(audio),"rb") as w:
        duration=w.getnframes()/w.getframerate()
        if not 1<=duration<=5 or w.getsampwidth()!=2 or w.getnchannels() not in (1,2):raise Blocked("WAV PCM16 mono/estéreo de 1 a 5 s")
    return img,audio,duration
def command(mid,spec,out,gpu,media=None):
    base,weights,code,_=layout(mid)
    if mid=="wan-t2v-1.3b":
        return [sys.executable,"-I",str(HERE/"wan_worker.py"),str(weights),str(out/"request.json"),str(out/"video.mp4")]
    img,audio,_=media
    return [sys.executable,"-I",str(code/"generate.py"),"--task","s2v-14B","--size","1024*704","--ckpt_dir",str(weights),"--offload_model","True","--convert_model_dtype","--prompt",spec["prompt"],"--image",str(img),"--audio",str(audio),"--base_seed",str(spec["seed"]),"--save_file",str(out/"video.mp4")]
def inspect_video(p,require_audio):
    r=subprocess.run([shutil.which("ffprobe"),"-v","error","-show_streams","-show_format","-of","json",str(p)],capture_output=True,text=True,check=True,timeout=45)
    d=json.loads(r.stdout);v=next((x for x in d["streams"] if x["codec_type"]=="video"),None);duration=float(d["format"]["duration"])
    audio=any(x["codec_type"]=="audio" for x in d["streams"])
    if not v or not .5<=duration<=15 or (require_audio and not audio):raise Blocked("Saída inválida/sem áudio esperado")
    r=subprocess.run([shutil.which("ffmpeg"),"-nostdin","-v","error","-i",str(p),"-vf","fps=4,scale=64:64,format=gray","-an","-f","rawvideo","-"],capture_output=True,check=True,timeout=90)
    raw=r.stdout;frames=[raw[i:i+4096] for i in range(0,len(raw),4096) if len(raw[i:i+4096])==4096]
    changes=[sum(abs(a-b) for a,b in zip(x,y))/4096 for x,y in zip(frames,frames[1:])]
    if not changes or max(changes)<.5:raise Blocked("Variação temporal insuficiente; não homologar vídeo estático")
    return {"seconds":duration,"width":v["width"],"height":v["height"],"codec":v["codec_name"],"audio":audio,"mean_pixel_delta":sum(changes)/len(changes),"max_pixel_delta":max(changes),"visual_review":"pending","note":"Variação de pixels não comprova atuação ou lip-sync"}
def render(mid,req,output):
    if mid not in MODELS:raise ValueError("Motor desconhecido")
    spec=validate_request(mid,req);check=gate(mid,verify_hashes=True)
    if check["status"]=="blocked":raise Blocked("; ".join(check["reasons"]))
    media=prepare_avatar(spec) if mid=="wan-s2v-14b" else None
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=False)
    (out/"request.json").write_text(json.dumps(spec,ensure_ascii=False))
    cmd=command(mid,spec,out,check["gpu_index"],media)
    # No shell, no credentials, no inherited PYTHONPATH, no network namespace fallback.
    env={k:v for k,v in os.environ.items() if k in {"PATH","HOME","LANG","LC_ALL","LD_LIBRARY_PATH","SYSTEMROOT","TMPDIR"}}
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_DATASETS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",CUDA_VISIBLE_DEVICES=str(check["gpu_index"]),CUDA_DEVICE_ORDER="PCI_BUS_ID")
    if mid=="wan-s2v-14b": 
        # -I removes script directory; audited upstream imports need it. -E -s avoids environment/user-site.
        cmd[1:2]=["-E","-s"]
    with (out/"render.log").open("wb") as f:
        subprocess.run([shutil.which("unshare"),"--net","--",*cmd],cwd=out,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=7200)
    p=out/"video.mp4";proof=inspect_video(p,mid=="wan-s2v-14b")
    proof.update(engine=mid,model_revision=check["model_revision"],sha256=sha(p),publication="not-published",external_api_calls=0,neural_inference="executed_pending_visual_review")
    (out/"evidence.json").write_text(json.dumps(proof,indent=2));return proof
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--status",action="store_true");ap.add_argument("--model",choices=MODELS);ap.add_argument("--request",type=Path);ap.add_argument("--output",type=Path);a=ap.parse_args()
    if a.status:print(json.dumps(capabilities(),indent=2))
    elif a.model and a.request and a.output:print(json.dumps(render(a.model,json.loads(a.request.read_text()),a.output),indent=2))
    else:ap.error("Use --status ou --model --request --output")
