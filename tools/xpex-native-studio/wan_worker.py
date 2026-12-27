"""Pinned local Diffusers WanPipeline adapter. Executed only after gate."""
import json, sys
from pathlib import Path
import torch
from diffusers import AutoencoderKLWan, WanPipeline
from diffusers.utils import export_to_video
model,request,output=map(Path,sys.argv[1:4])
spec=json.loads(request.read_text())
if not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
vae=AutoencoderKLWan.from_pretrained(str(model),subfolder="vae",torch_dtype=torch.float32,local_files_only=True,use_safetensors=True)
pipe=WanPipeline.from_pretrained(str(model),vae=vae,torch_dtype=torch.bfloat16,local_files_only=True,use_safetensors=True)
pipe.enable_model_cpu_offload()
height,width=(832,480) if spec["orientation"]=="vertical" else (480,832)
frames=pipe(prompt=spec["prompt"],negative_prompt="static image, still frame, distorted anatomy, flicker",height=height,width=width,num_frames=spec["frames"],num_inference_steps=30,guidance_scale=5.0,generator=torch.Generator(device="cuda").manual_seed(spec["seed"])).frames[0]
export_to_video(frames,str(output),fps=15)
