"""Local MCP stdio bridge; optional already-installed Python mcp SDK."""
import base64, json, os, tempfile, uuid
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from engine import capabilities, validate, render
from server import ROOT
mcp=FastMCP('XPeX Native Studio')
@mcp.tool()
def studio_capabilities()->dict:
    """Report actual local engines; does not generate or call providers."""
    return capabilities()
@mcp.tool()
def create_avatar_video(title:str='XPeX Nova',seconds:int=2,accent:str='#28C8C9',framing:str='portrait',quality:str='draft',audio_wav_base64:str|None=None)->dict:
    """Render a local procedural robot avatar; optional original/licensed PCM16 voice. No neural video, publishing or external requests."""
    spec=dict(title=title,seconds=seconds,accent=accent,framing=framing,quality=quality);validate(spec)
    if audio_wav_base64 is not None and len(audio_wav_base64)>45*1024*1024:raise ValueError('Audio limit')
    job=uuid.uuid4().hex
    # Separate CLI process/HTTP/MCP output folders; one job per stdio connection.
    with tempfile.TemporaryDirectory() as tmp:
        audio=None
        if audio_wav_base64 is not None:
            raw=base64.b64decode(audio_wav_base64,validate=True)
            if len(raw)>32*1024*1024:raise ValueError('Audio limit')
            audio=Path(tmp)/'voice.wav';audio.write_bytes(raw)
        result=render(spec,ROOT/job,audio)
    return {'id':job,'evidence':result,'local_output':str(ROOT/job)}
@mcp.tool()
def neural_capabilities()->dict:
    """Read actual local hardware, licenses and model preflight gates. No external calls."""
    from neural import capabilities as check
    return check()
@mcp.tool()
def create_neural_video(model:str,prompt:str,rights_confirmed:bool=False,seed:int=42,orientation:str="vertical",frames:int|None=None,image:str|None=None,audio:str|None=None)->dict:
    """Local-only neural rendering, blocked until hardware, reviewed weights and network isolation are present. Avatar inputs are names in private inputs directory. No fallback."""
    from neural import render, Blocked
    spec=dict(prompt=prompt,rights_confirmed=rights_confirmed,seed=seed,orientation=orientation)
    if frames is not None:spec["frames"]=frames
    if image is not None:spec["image"]=image
    if audio is not None:spec["audio"]=audio
    job=uuid.uuid4().hex
    try:result=render(model,spec,ROOT/job)
    except Blocked as e:return {"status":"blocked_or_failed","reason":str(e),"neural_inference_verified":False}
    return {"status":"rendered_pending_visual_review","id":job,"evidence":result,"local_output":str(ROOT/job)}
if __name__=='__main__':mcp.run(transport='stdio')
