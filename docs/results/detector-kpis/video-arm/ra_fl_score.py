"""ForgeLens over the prepared frames (PROTOCOL-RA-FORGELENS.md). Run from the ForgeLens repository root.
python ra_fl_score.py <checkpoint.pth> <frames dir> <list of media/main/... paths> <out predictions.csv> [WSGM_count FAFormer_layers]
Each clip's folder holds eight 224 x 224 PNG frames. Score = mean of the eight sigmoid probabilities."""
import os, sys, time, types
import numpy as np, torch, cv2
ck, frames, lst, out = sys.argv[1:5]; wsgm, fal = (sys.argv[5:7] + ['12', '2'])[:2] if len(sys.argv) > 5 else ('12', '2')
sys.argv = sys.argv[:1] + ['--WSGM_count', wsgm, '--FAFormer_layers', fal]  # the repository parses argv on import; each checkpoint's flags are in its train script
sys.path.insert(0, os.getcwd())
from models.network.net_stage2 import net_stage2
opt = types.SimpleNamespace(FAFormer_layers=int(fal), FAFormer_head=2, FAFormer_reduction_factor=1)
m = net_stage2(opt, train=False); sd = torch.load(ck, map_location='cpu', weights_only=True)['model_state_dict']
print('load_state_dict:', m.load_state_dict(sd, strict=True), flush=True); m.cuda().eval()
mean = torch.tensor([0.48145466, 0.4578275, 0.40821073]).view(1, 3, 1, 1).cuda(); std = torch.tensor([0.26862954, 0.26130258, 0.27577711]).view(1, 3, 1, 1).cuda()
L = [l.strip() for l in open(lst) if l.strip()]; t0 = time.time(); tm = 0.0
with open(out, 'w') as o, torch.no_grad():
    o.write('path,prob_fake,pred\n')
    for i in range(0, len(L), 16):
        B = L[i:i + 16]; X = []
        for rel in B:
            d = os.path.join(frames, rel[:-4].replace('/', '__'))
            X += [cv2.cvtColor(cv2.imread(os.path.join(d, f'{k}.png')), cv2.COLOR_BGR2RGB) for k in range(8)]
        x = (torch.from_numpy(np.stack(X)).cuda().permute(0, 3, 1, 2).float() / 255 - mean) / std
        t1 = time.time()
        with torch.autocast('cuda'): p = torch.sigmoid(m(x).float())[:, 0]
        p = p.view(len(B), 8).mean(1).cpu().numpy(); tm += time.time() - t1
        for rel, v in zip(B, p): o.write(f'{rel},{v:.6f},{int(v > 0.5)}\n')
        if (i // 16) % 100 == 0: print(i, len(L), flush=True)
print(f'FLSCORED {len(L)} clips in {time.time() - t0:.0f} s; model time {tm:.0f} s, {tm / len(L):.4f} s per clip (GPU, frames already decoded)', flush=True)
