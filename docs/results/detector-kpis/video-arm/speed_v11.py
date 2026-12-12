"""Speed of the two added video models on the Mac's CPU (PROTOCOL-V11.md, sample of SPEED-PROTOCOL.md).
python speed_v11.py <warm dir> <clips dir> <varm_vb6.pt> <varm_vm11.pt> <out tsv>
Per clip, files to scores, one clip at a time: V-B6 on 16 evenly spaced frames (decode as extract_eval_frames.py, centre crop 224) and V-M11 on the two windows of vwin.py."""
import os, subprocess, sys, time
import numpy as np, torch, timm
from transformers import VideoMAEConfig, VideoMAEForVideoClassification
import vwin
vwin.FF = 'ffmpeg'
warm, clips, wb, wm, out = sys.argv[1:6]
B = timm.create_model('vit_base_patch14_reg4_dinov2', pretrained=False, num_classes=1, img_size=224); B.load_state_dict(torch.load(wb, map_location='cpu')); B.eval()
cfg = VideoMAEConfig.from_pretrained('MCG-NJU/videomae-base-finetuned-kinetics'); cfg.num_labels = 1
M = VideoMAEForVideoClassification(cfg); M.load_state_dict({k.replace('.q_bias', '.query.bias').replace('.v_bias', '.value.bias'): v for k, v in torch.load(wm, map_location='cpu').items()})  # key names of the newer transformers on the Mac; M.eval()
mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1); std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
VF = "scale='if(lt(iw,ih),256,-2)':'if(lt(iw,ih),-2,256)':flags=bicubic,crop=224:224"
def frame_model(f):
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0); fr = []
    for k in range(16):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{d * (2 * k + 1) / 32:.3f}', '-i', f, '-frames:v', '1', '-vf', VF, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        if len(raw) == 224 * 224 * 3: fr.append(np.frombuffer(raw, np.uint8).reshape(224, 224, 3))
    if not fr: return float('nan')
    x = (torch.from_numpy(np.stack(fr)).permute(0, 3, 1, 2).float() / 255 - mean) / std
    return float(B(x)[:, 0].mean())
def video_model(f):
    w = vwin.windows(f)
    if w is None: return float('nan')
    x = (torch.from_numpy(w).permute(0, 1, 4, 2, 3).float() / 255 - mean.view(1, 1, 3, 1, 1)) / std.view(1, 1, 3, 1, 1)
    return float(M(pixel_values=x).logits[:, 0].mean())
with torch.no_grad():
    for f in sorted(os.listdir(warm)): frame_model(os.path.join(warm, f)); video_model(os.path.join(warm, f))
    print('warm-up done; load average', os.getloadavg(), 'torch threads', torch.get_num_threads(), flush=True)
    tb = tm = 0.0; n = 0; t00 = time.time()
    with open(out, 'w') as o:
        for f in sorted(os.listdir(clips)):
            p = os.path.join(clips, f); t0 = time.time(); b = frame_model(p); t1 = time.time(); c = video_model(p); t2 = time.time()
            tb += t1 - t0; tm += t2 - t1; n += 1; o.write(f'{f}\t{b:.4f}\t{c:.4f}\t{t1 - t0:.3f}\t{t2 - t1:.3f}\n')
            if n % 100 == 0: print(n, f'V-B6 {tb / n:.3f} s/clip, V-M11 {tm / n:.3f} s/clip', flush=True)
print(f'{n} clips in {time.time() - t00:.0f} s; V-B6 {tb / n:.3f} s per clip, V-M11 {tm / n:.3f} s per clip, both {(tb + tm) / n:.3f} s per clip; load average at end', os.getloadavg(), flush=True)
