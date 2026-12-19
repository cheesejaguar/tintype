"""ForgeLens seconds per clip on the Mac's CPU, files to scores, one clip at a time (same-machine speed beside shipped Tintype).
python speed_fl.py <ForgeLens repo root> <checkpoint.pth> <dir holding ViT-L-14.pt> <warm dir> <clips dir> <out tsv> [torch threads]
Per clip: eight uniformly spaced frames by seeking (OpenCV), centre crop 224, CLIP normalisation, one batch of 8, fp32, mean probability."""
import os, sys, time, types, functools
repo, ck, clipdir, warm, clips, out = sys.argv[1:7]; threads = int(sys.argv[7]) if len(sys.argv) > 7 else 0
sys.argv = sys.argv[:1] + ['--WSGM_count', '12', '--FAFormer_layers', '2']
for name in ('ftfy', 'pkg_resources'):  # only the text tokenizer and a version check use these; not installed on the Mac
    if name not in sys.modules:
        try: __import__(name)
        except ImportError:
            m = types.ModuleType(name)
            if name == 'pkg_resources': import packaging, packaging.version; m.packaging = packaging
            sys.modules[name] = m
sys.path.insert(0, repo); os.chdir(repo)
import numpy as np, torch, cv2
if threads: torch.set_num_threads(threads)
from models.network.clip import clip
clip.load = functools.partial(clip.load, download_root=clipdir)
from models.network.net_stage2 import net_stage2
m = net_stage2(types.SimpleNamespace(FAFormer_layers=2, FAFormer_head=2, FAFormer_reduction_factor=1), train=False)
print('load_state_dict:', m.load_state_dict(torch.load(ck, map_location='cpu', weights_only=True)['model_state_dict'], strict=True)); m.float().eval()
mean = torch.tensor([0.48145466, 0.4578275, 0.40821073]).view(1, 3, 1, 1); std = torch.tensor([0.26862954, 0.26130258, 0.27577711]).view(1, 3, 1, 1)
def one(p):
    c = cv2.VideoCapture(p); n = int(c.get(7)); fr = []
    for i in range(8):
        c.set(cv2.CAP_PROP_POS_FRAMES, round(i * (n - 1) / 7)); ok, f = c.read()
        if ok: h, w = f.shape[:2]; y, x = (h - 224) // 2, (w - 224) // 2; fr.append(cv2.cvtColor(f[y:y + 224, x:x + 224], cv2.COLOR_BGR2RGB))
    c.release()
    if not fr: return float('nan')
    x = (torch.from_numpy(np.stack(fr)).permute(0, 3, 1, 2).float() / 255 - mean) / std
    return float(torch.sigmoid(m(x))[:, 0].mean())
with torch.no_grad():
    for f in sorted(os.listdir(warm)): one(os.path.join(warm, f))
    print('warm-up done; load average', os.getloadavg(), 'torch threads', torch.get_num_threads(), flush=True)
    t0 = time.time(); n = 0
    with open(out, 'w') as o:
        for f in sorted(os.listdir(clips)):
            t1 = time.time(); v = one(os.path.join(clips, f)); o.write(f'{f}\t{v:.6f}\t{time.time() - t1:.3f}\n'); n += 1
print(f'ForgeLens: {n} clips in {time.time() - t0:.1f} s = {(time.time() - t0) / n:.3f} s per clip; load average at end', os.getloadavg(), flush=True)
