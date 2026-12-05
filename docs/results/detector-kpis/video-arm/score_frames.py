"""Score evaluation frames (256 x 256 PNG from extract_eval_frames.py) with an arm: centre crop 224,
one logit per frame.  python score_frames.py <model> <weights .pt|.safetensors> <eval dir> <out.tsv> [--imagenet-norm]
Output: frame, label, subset, clip, logit. Prints frames per second."""
import sys, time, numpy as np, torch, timm
from PIL import Image
from torch.utils.data import Dataset, DataLoader
class F(Dataset):
    def __init__(s, d, rows, mean, std): s.d, s.rows, s.mean, s.std = d, rows, mean, std
    def __len__(s): return len(s.rows)
    def __getitem__(s, i):
        im = Image.open(s.d + '/' + s.rows[i][0]).convert('RGB'); w, h = im.size; l, t = (w - 224) // 2, (h - 224) // 2
        return torch.from_numpy(((np.asarray(im.crop((l, t, l + 224, t + 224)), np.float32).transpose(2, 0, 1) / 255 - s.mean) / s.std).astype(np.float32))
if __name__ == '__main__':
    model, w, d, out = sys.argv[1:5]
    m = timm.create_model(model, pretrained=False, num_classes=1, img_size=224)
    if w.endswith('.safetensors'):
        from safetensors.torch import load_file; m.load_state_dict(load_file(w))
    else: m.load_state_dict(torch.load(w, map_location='cpu'))
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'; m = m.to(dev).eval()
    cfg = timm.data.resolve_data_config({}, model=m)
    if '--imagenet-norm' in sys.argv: cfg = dict(cfg, mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225))
    mean = np.array(cfg['mean'], np.float32)[:, None, None]; std = np.array(cfg['std'], np.float32)[:, None, None]
    rows = [l.rstrip('\n').split('\t') for l in open(d + '/manifest.tsv', encoding='utf-8') if l.strip()]
    s = []; t0 = time.time()
    with torch.no_grad():
        for x in DataLoader(F(d, rows, mean, std), batch_size=256, num_workers=12):
            with torch.autocast(dev, dtype=torch.float16, enabled=dev == 'cuda'): s.append(m(x.to(dev))[:, 0].float().cpu().numpy())
    s = np.concatenate(s); print('scored', len(rows), f'{len(rows) / (time.time() - t0):.0f} frames/s incl. decode', flush=True)
    with open(out, 'w', encoding='utf-8') as o:
        for r, z in zip(rows, s): o.write('\t'.join(r) + f'\t{z:.5f}\n')
