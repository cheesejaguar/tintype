"""PROTOCOL-V11.md: train V-M11 on every clip of the list.  python train_video_v11.py <clip list tsv> <window dir> <out prefix>"""
import hashlib, os, sys, time
import numpy as np, torch
from transformers import VideoMAEForVideoClassification
lst, wdir, out = sys.argv[1:4]; torch.manual_seed(1); rng = np.random.default_rng(1)
tr = []
for l in open(lst, encoding='utf-8'):
    rel, lab, gen = l.rstrip('\n').split('\t'); p = os.path.join(wdir, hashlib.md5(rel.encode()).hexdigest() + '.npy')
    if os.path.exists(p): tr.append((int(lab), p))
print('train clips', len(tr), flush=True)
m = VideoMAEForVideoClassification.from_pretrained('MCG-NJU/videomae-base-finetuned-kinetics', num_labels=1, ignore_mismatched_sizes=True).cuda()
mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 1, 3, 1, 1).cuda(); std = torch.tensor([0.229, 0.224, 0.225]).view(1, 1, 3, 1, 1).cuda()
def prep(x): return (torch.from_numpy(x).cuda().permute(0, 1, 4, 2, 3).float() / 255 - mean) / std
E, B = 8, 8; steps = E * (len(tr) // B)
opt = torch.optim.AdamW(m.parameters(), lr=2e-5, weight_decay=0.05); sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-5, total_steps=steps, pct_start=0.05, anneal_strategy='cos')
scaler = torch.amp.GradScaler(); s = 0; t0 = time.time()
for e in range(E):
    order = rng.permutation(len(tr)); m.train()
    for i in range(0, len(order) - B + 1, B):
        b = [tr[j] for j in order[i:i + B]]
        x = np.stack([np.load(r[1], mmap_mode='r')[rng.integers(2)] for r in b])
        if rng.random() < 0.5: x = x[:, :, :, ::-1]
        y = torch.tensor([float(r[0]) for r in b]).cuda()
        with torch.autocast('cuda', dtype=torch.float16): lo = m(pixel_values=prep(np.ascontiguousarray(x))).logits[:, 0]
        loss = torch.nn.functional.binary_cross_entropy_with_logits(lo.float(), y)
        opt.zero_grad(); scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sch.step(); s += 1
        if s % 200 == 0: print(f'{s}/{steps} loss {loss.item():.4f} {s * B / (time.time() - t0):.1f} clips/s', flush=True)
torch.save(m.state_dict(), out + '.pt'); print('trained', flush=True)
