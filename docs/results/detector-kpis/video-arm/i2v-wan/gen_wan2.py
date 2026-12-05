"""PROTOCOL-I2V-WAN (d89d0fde): Wan 2.2 TI2V-5B image-to-video from a frozen photo list, pilot settings.
usage: gen_wan2.py <list.tsv> <outdir> <steps> <start> <stop>
Rows [start, stop) of the list (pageid first column); seed = row index; clip <outdir>/<row>_<pageid>.mp4.
Appends '<row> <pageid> <w>x<h> <secs>s' to <outdir>/gen.log. Resumable."""
import os, sys, time, subprocess, shutil
import torch
import numpy as np
from PIL import Image
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan

ROOT = r'X:\tintype-i2v'
M = os.path.join(ROOT, 'wan22-ti2v-5b')
PROMPT = 'a realistic video continuing this photo, natural camera and subject motion'
NEG = 'static, still image, blurry, low quality, watermark, text, distorted'
lst, OUT, steps, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
os.makedirs(OUT, exist_ok=True)
rows = [l.split('\t')[0] for l in open(lst, encoding='utf-8').read().splitlines()[1:]]

vae = AutoencoderKLWan.from_pretrained(M, subfolder='vae', torch_dtype=torch.float32)
pipe = WanImageToVideoPipeline.from_pretrained(M, vae=vae, torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()

for i in range(a, min(b, len(rows))):
    pid = rows[i]
    mp4 = os.path.join(OUT, f'{i:04d}_{pid}.mp4')
    if os.path.exists(mp4):
        continue
    img = Image.open(os.path.join(ROOT, 'wiki', f'{pid}.jpg')).convert('RGB')
    w, h = (1280, 704) if img.width >= img.height else (704, 1280)
    img = img.resize((w, h), Image.LANCZOS)
    t = time.time()
    vid = pipe(image=img, prompt=PROMPT, negative_prompt=NEG, height=h, width=w, num_frames=121,
               num_inference_steps=steps, guidance_scale=5.0,
               generator=torch.Generator('cpu').manual_seed(i), output_type='np').frames[0]
    tmp = os.path.join(OUT, f'_{i:04d}'); os.makedirs(tmp, exist_ok=True)
    for k, fr in enumerate(vid):
        Image.fromarray((np.clip(fr, 0, 1) * 255).round().astype(np.uint8)).save(os.path.join(tmp, f'{k:04d}.png'))
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', '24', '-i', os.path.join(tmp, '%04d.png'),
                    '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', mp4 + '.tmp.mp4'], check=True)
    os.replace(mp4 + '.tmp.mp4', mp4)
    shutil.rmtree(tmp)
    with open(os.path.join(OUT, 'gen.log'), 'a') as f:
        f.write(f'{i:04d} {pid} {w}x{h} {time.time()-t:.1f}s\n')
print('all done', flush=True)
