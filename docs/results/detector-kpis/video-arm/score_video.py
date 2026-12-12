"""Score clips with V-M11.  python score_video.py <weights .pt> <list tsv: key, local path> <out tsv: key, logit window 0, logit window 1>"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
import torch
from transformers import VideoMAEConfig, VideoMAEForVideoClassification
from vwin import windows
wt, lst, out = sys.argv[1:4]
cfg = VideoMAEConfig.from_pretrained('MCG-NJU/videomae-base-finetuned-kinetics'); cfg.num_labels = 1
m = VideoMAEForVideoClassification(cfg); m.load_state_dict(torch.load(wt)); m = m.cuda().eval()
mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 1, 3, 1, 1).cuda(); std = torch.tensor([0.229, 0.224, 0.225]).view(1, 1, 3, 1, 1).cuda()
rows = [l.rstrip('\n').split('\t') for l in open(lst, encoding='utf-8')]; t0 = time.time(); bad = 0
with ThreadPoolExecutor(12) as ex, open(out, 'w', encoding='utf-8') as f, torch.no_grad():
    for i, (r, w) in enumerate(zip(rows, ex.map(lambda r: windows(r[1]), rows)), 1):
        if w is None: bad += 1
        else:
            with torch.autocast('cuda', dtype=torch.float16): lo = m(pixel_values=(torch.from_numpy(w).cuda().permute(0, 1, 4, 2, 3).float() / 255 - mean) / std).logits[:, 0].float().cpu().numpy()
            f.write(f'{r[0]}\t{lo[0]:.5f}\t{lo[1]:.5f}\n')
        if i % 2000 == 0: print(i, 'of', len(rows), bad, 'undecodable', f'{i / (time.time() - t0):.1f} clips/s', flush=True)
print('scored', len(rows) - bad, 'undecodable', bad, f'{len(rows) / (time.time() - t0):.1f} clips/s incl. decode', flush=True)
