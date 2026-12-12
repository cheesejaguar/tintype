"""Copy of photo-phase7-retrain/train_vit.py with --init and --imagenet-norm (video arm V).

Fine-tune a timm ViT as a binary real/generated classifier. Portable: CUDA, MPS or CPU.

Manifests are tab-separated: path, label (0 real / 1 generated), generator, group. Relative paths
are resolved against --root. Checkpoints every --ckpt-every steps and resumes from <out>.ckpt.

  python train_vit.py --model vit_large_patch14_reg4_dinov2 --size 448 --epochs 1 \
      --train ntire-full/manifest.rel.tsv --eval ntire=ntire-dev/manifest.rel.tsv \
      --root A:/tintype-train/data --p-dist 0.7 --batch 32 --out runs/ntire_large448
"""
import argparse, io, os, random, time
import numpy as np, torch, timm
from PIL import Image, ImageFilter, ImageEnhance
from torch.utils.data import Dataset, DataLoader


def _jpeg(im): b = io.BytesIO(); im.save(b, 'JPEG', quality=random.randint(15, 85)); b.seek(0); return Image.open(b).convert('RGB')
def _webp(im): b = io.BytesIO(); im.save(b, 'WEBP', quality=random.randint(10, 80)); b.seek(0); return Image.open(b).convert('RGB')
def _blur(im): return im.filter(ImageFilter.GaussianBlur(random.uniform(0.5, 3.0)))
def _rescale(im):
    w, h = im.size; f = random.uniform(0.2, 0.7); k = random.choice([Image.BILINEAR, Image.BICUBIC, Image.NEAREST, Image.LANCZOS])
    return im.resize((max(8, int(w * f)), max(8, int(h * f))), k).resize((w, h), random.choice([Image.BILINEAR, Image.BICUBIC, Image.NEAREST]))
def _noise(im):
    a = np.asarray(im, np.float32); a = a + np.random.normal(0, random.uniform(3, 25), a.shape); return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def _color(im):
    for E in random.sample([ImageEnhance.Brightness, ImageEnhance.Contrast, ImageEnhance.Color], 2): im = E(im).enhance(random.uniform(0.5, 1.5))
    return im
def _gamma(im): g = random.uniform(0.5, 2.0); return Image.fromarray((255 * (np.asarray(im, np.float32) / 255) ** g).astype(np.uint8))
def _sharpen(im): return ImageEnhance.Sharpness(im).enhance(random.uniform(2, 6))
def _gray(im): return im.convert('L').convert('RGB')
OPS = [_jpeg, _jpeg, _webp, _blur, _rescale, _rescale, _noise, _color, _gamma, _sharpen, _gray]
def distort(im):
    for op in random.sample(OPS, random.randint(1, 4)): im = op(im)
    return im


# NTIRE-style chain: the operation families and chain lengths of the NTIRE 2026 public-test labels,
# applied to the full image before the training crop. No learned codecs and no adversarial embedding.
def _n_down(im):
    w, h = im.size; f = random.uniform(0.3, 0.8)
    return im.resize((max(16, int(w * f)), max(16, int(h * f))), random.choice([Image.BILINEAR, Image.BICUBIC, Image.LANCZOS, Image.BOX]))
def _n_watermark(im):
    from PIL import ImageDraw, ImageFont
    im = im.convert('RGBA'); w, h = im.size; ov = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    txt = ''.join(random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .@') for _ in range(random.randint(4, 16)))
    try: font = ImageFont.load_default(size=max(8, int(min(w, h) * random.uniform(0.04, 0.16))))
    except TypeError: font = ImageFont.load_default()
    col = random.choice([(255, 255, 255), (0, 0, 0), tuple(random.randint(0, 255) for _ in range(3))]) + (random.randint(60, 220),)
    if random.random() < 0.3:
        for y in range(0, h, max(24, h // random.randint(3, 6))):
            for x in range(0, w, max(48, w // random.randint(2, 4))): d.text((x, y), txt, font=font, fill=col)
    else: d.text((random.randint(0, max(1, int(w * 0.7))), random.randint(0, max(1, int(h * 0.9)))), txt, font=font, fill=col)
    if random.random() < 0.3: ov = ov.rotate(random.uniform(-45, 45))
    return Image.alpha_composite(im, ov).convert('RGB')
def _n_bright(im): return ImageEnhance.Brightness(im).enhance(random.uniform(1.1, 1.8))
def _n_lens(im):
    r = random.uniform(1, 8) * 0.7
    return im.filter(ImageFilter.BoxBlur(r)).filter(ImageFilter.BoxBlur(r * 0.5))
def _n_jpeg(im): b = io.BytesIO(); im.save(b, 'JPEG', quality=random.randint(5, 50)); b.seek(0); return Image.open(b).convert('RGB')
def _n_jp2(im):
    b = io.BytesIO(); im.save(b, 'JPEG2000', quality_mode='rates', quality_layers=[random.uniform(15, 150)]); b.seek(0); return Image.open(b).convert('RGB')
def _n_rejpeg(im):
    for _ in range(random.randint(2, 3)):
        b = io.BytesIO(); im.save(b, 'JPEG', quality=random.randint(30, 90)); b.seek(0); im = Image.open(b).convert('RGB')
    return im
def _n_crop(im):
    w, h = im.size; cw = int(w * random.uniform(0.5, 0.95)); ch = int(h * random.uniform(0.5, 0.95))
    l, t = random.randint(0, w - cw), random.randint(0, h - ch); return im.crop((l, t, l + cw, t + ch))
def _n_persp(im):
    w, h = im.size; j = lambda m: random.uniform(0, 0.15) * m
    src = [(j(w), j(h)), (w - j(w), j(h)), (w - j(w), h - j(h)), (j(w), h - j(h))]; dst = [(0, 0), (w, 0), (w, h), (0, h)]
    A = []; B = []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; B += [u, v]
    c = np.linalg.solve(np.array(A, np.float64), np.array(B, np.float64))
    return im.transform((w, h), Image.PERSPECTIVE, tuple(c), Image.BICUBIC)
def _arr(im): return np.asarray(im, np.float32)
def _img(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def _n_shot(im): a = _arr(im); k = random.uniform(0.05, 1.0); return _img(np.random.poisson(np.maximum(a, 0) * k) / k)
def _n_iso(im):
    a = _arr(im); s = random.uniform(4, 30)
    return _img(a + np.random.normal(0, s, a.shape[:2] + (1,)) + np.random.normal(0, s * 0.5, a.shape))
def _n_impulse(im):
    a = _arr(im).copy(); p = random.uniform(0.001, 0.02); m = np.random.random(a.shape[:2])
    a[m < p / 2] = 0; a[m > 1 - p / 2] = 255; return _img(a)
def _n_mult(im): a = _arr(im); return _img(a * (1 + np.random.normal(0, random.uniform(0.03, 0.2), a.shape)))
def _n_tone(im):
    x = np.linspace(0, 1, 256); g = random.uniform(0.5, 2.0); s = random.uniform(-0.25, 0.25)
    y = np.clip(x ** g + s * np.sin(2 * np.pi * x) / (2 * np.pi), 0, 1); return im.point(list((y * 255).astype(np.uint8)) * 3)
def _n_clahe(im):
    from PIL import ImageOps
    return Image.blend(im, ImageOps.equalize(im), random.uniform(0.3, 0.9))
def _n_sat(im): return ImageEnhance.Color(im).enhance(random.choice([random.uniform(0.2, 0.8), random.uniform(1.3, 2.2)]))
def _n_rgbshift(im): return _img(_arr(im) + np.array([random.uniform(-25, 25) for _ in range(3)], np.float32))
def _n_quant(im):
    from PIL import ImageOps
    return ImageOps.posterize(im, random.randint(3, 6))
# weights follow how often each family appears in the public-test distorted half (learned codecs and
# adversarial rows left out; quantization and multiplicative noise from the hard-validation list)
N_OPS = [(_n_watermark, 448), (_n_bright, 286), (_n_lens, 266), (_n_jpeg, 150), (_n_jp2, 142), (_n_rejpeg, 208), (_n_crop, 209),
         (_n_shot, 87), (_n_iso, 85), (_n_persp, 82), (_n_impulse, 80), (_n_tone, 72), (_n_clahe, 68), (_n_sat, 65), (_n_rgbshift, 58),
         (_n_quant, 60), (_n_mult, 40)]
def distort_ntire(im):
    n = random.choices([1, 2, 3, 4, 5], [61, 324, 397, 346, 122])[0]
    ops = [_n_down] if random.random() < 0.74 else []
    pool = list(N_OPS)
    while len(ops) < n:
        i = random.choices(range(len(pool)), [w for _, w in pool])[0]; ops.append(pool.pop(i)[0])
    random.shuffle(ops)
    for op in ops:
        try: im = op(im)
        except Exception: pass
    return im


def read(manifest, root):
    out = []
    for l in open(manifest, encoding='utf-8'):
        f = l.rstrip('\n').split('\t')
        if len(f) < 2 or f[0] == 'path': continue
        p = f[0] if os.path.isabs(f[0]) else os.path.join(root, f[0])
        out.append((p, int(f[1]), f[3] if len(f) > 3 else ''))
    return out


class Images(Dataset):
    def __init__(self, rows, size, mean, std, train, p_dist, style='generic', alt=None, p_alt=0.0):
        self.rows, self.size, self.mean, self.std, self.train, self.p_dist, self.style = rows, size, mean, std, train, p_dist, style
        self.alt, self.p_alt = alt or {}, p_alt
    def __len__(self): return len(self.rows)
    def __getitem__(self, i):
        p, y, _ = self.rows[i]; size = self.size
        if self.train and p in self.alt and random.random() < self.p_alt: p = self.alt[p]
        for k in range(6):
            try: im = Image.open(p).convert('RGB'); break
            except OSError:
                if k == 5: raise
                time.sleep(5 * (k + 1))
        w, h = im.size
        if self.train:
            nt = self.style == 'ntire' and random.random() < self.p_dist
            if nt: im = distort_ntire(im); w, h = im.size
            s = size / min(w, h) * random.uniform(1.0, 1.3)
            im = im.resize((max(size, round(w * s)), max(size, round(h * s))), Image.BICUBIC); w, h = im.size
            l, t = random.randint(0, w - size), random.randint(0, h - size)
            im = im.crop((l, t, l + size, t + size))
            if random.random() < 0.5: im = im.transpose(Image.FLIP_LEFT_RIGHT)
            if self.style != 'ntire' and random.random() < self.p_dist: im = distort(im)
        else:
            s = size / min(w, h); im = im.resize((max(size, round(w * s)), max(size, round(h * s))), Image.BICUBIC); w, h = im.size
            l, t = (w - size) // 2, (h - size) // 2; im = im.crop((l, t, l + size, t + size))
        x = (np.asarray(im, np.float32).transpose(2, 0, 1) / 255 - self.mean) / self.std
        return torch.from_numpy(x.astype(np.float32)), float(y)


def seed_worker(_):
    s = torch.initial_seed() % 2**32; random.seed(s); np.random.seed(s)


def auroc(y, s):
    _, inv, cnt = np.unique(s, return_inverse=True, return_counts=True)
    hi = np.cumsum(cnt); r = (hi - (cnt - 1) / 2)[inv]
    n1 = (y == 1).sum(); n0 = (y == 0).sum()
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True); ap.add_argument('--size', type=int, default=224)
    ap.add_argument('--epochs', type=int, default=1); ap.add_argument('--batch', type=int, default=32)
    ap.add_argument('--train', required=True); ap.add_argument('--eval', action='append', default=[], help='name=manifest')
    ap.add_argument('--root', default=''); ap.add_argument('--p-dist', type=float, default=0.0)
    ap.add_argument('--lr', type=float, default=2e-5); ap.add_argument('--decay', type=float, default=0.75)
    ap.add_argument('--workers', type=int, default=8); ap.add_argument('--ckpt-every', type=int, default=1000)
    ap.add_argument('--out', required=True); ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--max-steps', type=int, default=0, help='stop early (smoke tests); 0 = full run')
    ap.add_argument('--dist-style', default='generic', choices=['generic', 'ntire'])
    ap.add_argument('--alt-index', default='', help='index.tsv from codec_roundtrip.py; its directory holds the images')
    ap.add_argument('--p-alt', type=float, default=0.5)
    ap.add_argument('--teacher', default='', help='state_dict of a trained model; the student is trained on its soft scores')
    ap.add_argument('--teacher-model', default='vit_base_patch14_reg4_dinov2'); ap.add_argument('--soft', type=float, default=0.7, help='weight of the teacher term')
    ap.add_argument('--init', default='', help='safetensors state dict to start from (all names must match)'); ap.add_argument('--imagenet-norm', action='store_true')
    ap.add_argument('--grad-ckpt', action='store_true', help='gradient checkpointing to save memory')
    a = ap.parse_args()
    torch.manual_seed(a.seed); random.seed(a.seed); np.random.seed(a.seed)
    dev = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'
    m = timm.create_model(a.model, pretrained=True, num_classes=1, img_size=a.size).to(dev)
    if a.grad_ckpt: m.set_grad_checkpointing(True)
    cfg = timm.data.resolve_data_config({}, model=m)
    if a.init:
        from safetensors.torch import load_file
        print('init', m.load_state_dict(load_file(a.init), strict=True), flush=True)
    if a.imagenet_norm: cfg = dict(cfg, mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225))
    mean = np.array(cfg['mean'], np.float32)[:, None, None]; std = np.array(cfg['std'], np.float32)[:, None, None]
    tr = read(a.train, a.root); evals = [(e.split('=', 1)[0], read(e.split('=', 1)[1], a.root)) for e in a.eval]
    alt = {}
    if a.alt_index:
        d = os.path.dirname(a.alt_index)
        for l in open(a.alt_index, encoding='utf-8'):
            f = l.rstrip('\n').split('\t'); alt[f[0] if os.path.isabs(f[0]) else os.path.join(a.root, f[0])] = os.path.join(d, f[1])
        print(f'{len(alt)} codec round trips', flush=True)
    depth = len(m.blocks)
    groups = [{'params': list(m.head.parameters()) + list(m.norm.parameters()), 'lr': a.lr * 5}]
    for i, b in enumerate(m.blocks): groups.append({'params': list(b.parameters()), 'lr': a.lr * a.decay ** (depth - 1 - i)})
    groups.append({'params': [p for n, p in m.named_parameters() if not n.startswith(('head', 'norm', 'blocks'))], 'lr': a.lr * a.decay ** depth})
    opt = torch.optim.AdamW(groups, weight_decay=0.05)
    for g in opt.param_groups: g['base'] = g['lr']
    per_epoch = len(tr) // a.batch; steps = a.epochs * per_epoch; step = 0; start = 0
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True); ck = a.out + '.ckpt'
    if os.path.exists(ck):
        c = torch.load(ck, map_location=dev, weights_only=False); m.load_state_dict(c['m']); opt.load_state_dict(c['o']); start = c['step']; print(f'resumed at {start}', flush=True)
    T = None
    if a.teacher:
        T = timm.create_model(a.teacher_model, pretrained=False, num_classes=1, img_size=a.size)
        T.load_state_dict(torch.load(a.teacher, map_location='cpu', weights_only=True)); T.eval().to(dev)
        for p in T.parameters(): p.requires_grad_(False)
        print(f'teacher {a.teacher_model} from {a.teacher}, soft weight {a.soft}', flush=True)
    amp = dev == 'cuda'; scaler = torch.amp.GradScaler('cuda', enabled=amp)
    print(f'device {dev} | {len(tr)} train images | {steps} steps | batch {a.batch}', flush=True)

    def evaluate():
        m.eval()
        for name, rows in evals:
            dl = DataLoader(Images(rows, a.size, mean, std, False, 0), batch_size=a.batch * 2, num_workers=a.workers)
            s = []
            with torch.no_grad():
                for x, _ in dl:
                    with torch.autocast(dev, dtype=torch.float16, enabled=dev != 'cpu'): s.append(m(x.to(dev))[:, 0].float().cpu().numpy())
            s = np.concatenate(s); y = np.array([r[1] for r in rows]); d = np.array([r[2] for r in rows])
            for k in ['all'] + sorted(set(d)):
                q = np.ones(len(y), bool) if k == 'all' else d == k
                if (y[q] == 0).sum() < 20 or (y[q] == 1).sum() < 20: continue
                neg = np.sort(s[q & (y == 0)])[::-1]; pos = s[q & (y == 1)]
                print(f'step {step} {name}/{k}: AUROC {auroc(y[q], s[q]):.4f} R@1%FPR {(pos > neg[int(len(neg) * 0.01)]).mean() * 100:.1f} R@5%FPR {(pos > neg[int(len(neg) * 0.05)]).mean() * 100:.1f} (n {q.sum()})', flush=True)
            np.save(f'{a.out}_{name}_scores.npy', s)
        m.train()

    m.train(); t0 = time.time(); done = False
    for ep in range(a.epochs):
        if (ep + 1) * per_epoch <= start: step = (ep + 1) * per_epoch; continue
        step = max(step, start)
        g = torch.Generator(); g.manual_seed(a.seed * 1000 + ep + start)
        dl = DataLoader(Images(tr, a.size, mean, std, True, a.p_dist, a.dist_style, alt, a.p_alt), batch_size=a.batch, shuffle=True, drop_last=True,
                        num_workers=a.workers, worker_init_fn=seed_worker, generator=g, persistent_workers=False, pin_memory=amp)
        for x, y in dl:
            if step >= (ep + 1) * per_epoch: break
            f = min(1, (step + 1) / 200) * 0.5 * (1 + np.cos(np.pi * step / steps))
            for gr in opt.param_groups: gr['lr'] = float(gr['base'] * f)
            x = x.to(dev, non_blocking=True); y = y.float().to(dev)
            with torch.autocast(dev, dtype=torch.bfloat16, enabled=amp):
                z = m(x)[:, 0].float(); loss = torch.nn.functional.binary_cross_entropy_with_logits(z, y)
                if T is not None:
                    with torch.no_grad(): t = torch.sigmoid(T(x)[:, 0].float())
                    loss = (1 - a.soft) * loss + a.soft * torch.nn.functional.binary_cross_entropy_with_logits(z, t)
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); step += 1
            if step % 100 == 0: print(f'{step}/{steps} loss {loss.item():.4f} {(step - start) * a.batch / (time.time() - t0):.0f} img/s', flush=True)
            if step % a.ckpt_every == 0:
                torch.save({'m': m.state_dict(), 'o': opt.state_dict(), 'step': step}, ck + '.tmp'); os.replace(ck + '.tmp', ck)
            if a.max_steps and step - start >= a.max_steps: done = True; break
        if done: break
        evaluate(); torch.save(m.state_dict(), a.out + '.pt')
    if done: evaluate()


if __name__ == '__main__':
    main()
