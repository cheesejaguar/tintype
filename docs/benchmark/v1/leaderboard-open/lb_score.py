#!/usr/bin/env python3
"""Leaderboard runs: score a list of files with one published detector, through its own network and transform (PROTOCOL.md).

  lb_score.py DETECTOR FOLDER LIST OUT.jsonl [MINUTES]
LIST holds one file name per line, OUT gets one row per file: {"name", "score", "raw"} or {"name", "error"}. `score` is on
TPB's scale (0.5 = the publisher's cutoff), `raw` is the detector's own number. Rows already in OUT are not scored again.
Exit 75 when MINUTES run out (Darkroom queues the rest). LB_DEVICE=cpu is for the function check. Run with the detector's own environment under A:/tintype-train/lb/envs.
"""
import json, math, os, sys, time, types
from concurrent.futures import ThreadPoolExecutor

LB = 'A:/tintype-train/lb/'
SRC, W = LB + 'src/', LB + 'weights/'
sig = lambda x: 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def logit(p, eps=1e-12):
    p = min(1 - eps, max(eps, p))
    return math.log(p / (1 - p))


def tensors_only(path, allow=()):
    """torch.load restricted to tensors, plus inert classes named by the caller. Anything else in the pickle stops the load."""
    import torch
    with torch.serialization.safe_globals(list(allow)):
        return torch.load(path, map_location='cpu', weights_only=True)


def shim_pkg_resources():
    """pkg_resources left setuptools: CLIP copies take `packaging` from it, pytorch_wavelets opens its filter files with it."""
    try:
        import pkg_resources  # noqa: F401
    except ImportError:
        import importlib.util
        import packaging.version
        m = types.ModuleType('pkg_resources'); m.packaging = packaging
        m.resource_stream = lambda pkg, name: open(os.path.join(os.path.dirname(importlib.util.find_spec(pkg).origin), name), 'rb')
        sys.modules['pkg_resources'] = m


def commit_gb():
    """(this process's private commit, the machine's free commit) in GB, from Windows itself."""
    import ctypes
    from ctypes import wintypes as w

    class PMC(ctypes.Structure):
        _fields_ = [('cb', w.DWORD), ('faults', w.DWORD)] + [(n, ctypes.c_size_t) for n in
                    ('peak_ws', 'ws', 'qpp', 'qp', 'qpnp', 'qnp', 'pagefile', 'peak_pagefile', 'private')]

    class MS(ctypes.Structure):
        _fields_ = [('len', w.DWORD), ('load', w.DWORD)] + [(n, ctypes.c_uint64) for n in
                    ('phys', 'avail_phys', 'page', 'avail_page', 'virt', 'avail_virt', 'ext')]

    k, c, m = ctypes.windll.kernel32, PMC(), MS()
    k.GetCurrentProcess.restype = w.HANDLE
    k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
    c.cb, m.len = ctypes.sizeof(c), ctypes.sizeof(m)
    k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    k.GlobalMemoryStatusEx(ctypes.byref(m))
    return c.private / 2**30, m.avail_page / 2**30


def guard_memory():
    """Detectra and RAIW run on the CPU beside other GPU jobs: at most 4 GB of commit, and never with under 20 GB free.
    Over the first limit the job ends for good (exit 4); under the second it yields and is queued again (exit 75)."""
    import threading
    peak = [0.0]

    def watch():
        while True:
            mine, free = commit_gb()
            peak[0] = max(peak[0], mine)
            if mine > 4 or free < 20:
                print(f'memory guard: this job {mine:.1f} GB, free commit {free:.1f} GB: stopping', flush=True)
                os._exit(4 if mine > 4 else 75)
            time.sleep(0.5)

    threading.Thread(target=watch, daemon=True).start()
    return peak


class Torch:
    """Batched CUDA inference; out of memory on a single image falls back to the CPU once (PROTOCOL.md, Failures)."""
    batch = 32

    def rgb(self, p):
        from PIL import Image
        return Image.open(p).convert('RGB')

    def prep(self, p):
        return self.tf(self.rgb(p))

    def run(self, xs):
        import torch
        with torch.inference_mode():
            try:
                return self.net(torch.stack(xs).cuda())
            except torch.cuda.OutOfMemoryError:
                if len(xs) > 1:
                    torch.cuda.empty_cache()
                    return [r for x in xs for r in self.run([x])]
                torch.cuda.empty_cache()
                self.model.cpu()
                try:
                    return self.net(xs[0][None])
                finally:
                    self.model.cuda()

    def logits(self, x):
        return self.model(x).float().flatten().cpu().tolist()

    def net(self, x):
        return [(sig(v), v) for v in self.logits(x)]


class Aigib(Torch):
    """AIGIBench's released Setting-II detectors: its network and the transform its own test loader builds."""
    NET = {'npr': ('NPR-DeepfakeDetection-main', 'networks.resnet', 'resnet50', 'model_epoch_best.pth', 224),
           'freqnet': ('FreqNet-DeepfakeDetection-main', 'networks.freqnet', 'freqnet', 'model_epoch_best.pth', 224),
           'dffreq': ('DFFreq-main', 'networks.resnet', 'resnet50', 'model_epoch_last.pth', 256),
           'bsf': ('BSF-main', 'networks.resnet', 'resnet50', 'checkpoint-best.pth', 128),
           'resnet50': ('Resnet50-main', 'networks.resnet', 'resnet50', 'model_epoch_best.pth', 224)}

    def __init__(self, name):
        import importlib, scipy.ndimage, torch
        from PIL import Image
        if 'scipy.ndimage.filters' not in sys.modules:      # the old import path of gaussian_filter, unused at test time
            m = types.ModuleType('scipy.ndimage.filters'); m.gaussian_filter = scipy.ndimage.gaussian_filter
            sys.modules['scipy.ndimage.filters'] = m
        shim_pkg_resources()
        d, mod, fn, ck, crop = self.NET[name]
        repo = SRC + 'aigib/' + d
        os.chdir(repo); sys.path.insert(0, repo)
        dummy = LB + 'dummy'
        for c in ('0_real', '1_fake'):
            os.makedirs(f'{dummy}/{c}', exist_ok=True)
            if not os.path.exists(f'{dummy}/{c}/x.png'):
                Image.new('RGB', (300, 300)).save(f'{dummy}/{c}/x.png')
        opt = types.SimpleNamespace(isTrain=False, no_resize=False, no_crop=True, no_flip=True, loadSize=256, cropSize=crop, classes='',
                                    dataroot=dummy, mode='binary', rz_interp=['bilinear'], blur_prob=0, jpg_prob=0)
        self.tf = importlib.import_module('data.datasets').dataset_folder(opt, dummy).transform
        print('transform:', ' | '.join(str(t).replace('\n', ' ') for t in self.tf.transforms), flush=True)
        self.model = getattr(importlib.import_module(mod), fn)(num_classes=1)
        self.model.load_state_dict(tensors_only(W + 'aigib/' + d + '/' + ck), strict=True)
        self.model = self.model.cuda().eval()
        from PIL import ImageFile
        assert ImageFile.LOAD_TRUNCATED_IMAGES              # the released loaders set it

    def logits(self, x):
        o = self.model(x)
        return (o[0] if isinstance(o, (tuple, list)) else o).float().flatten().cpu().tolist()


CLIP_NORM = ((0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711))


def clip224():
    import torchvision.transforms as T
    return T.Compose([T.CenterCrop(224), T.ToTensor(), T.Normalize(*CLIP_NORM)])


class UnivFD(Torch):
    def __init__(self, _):
        shim_pkg_resources()
        sys.path.insert(0, SRC + 'univfd')
        from models.clip import clip
        clip._download = lambda *a, **k: W + 'clip/ViT-L-14.pt'
        from models.clip_models import CLIPModel
        self.model = CLIPModel('ViT-L/14')
        self.model.fc.load_state_dict(tensors_only(SRC + 'univfd/pretrained_weights/fc_weights.pth'))
        self.model, self.tf = self.model.float().cuda().eval(), clip224()


class Rine(Torch):
    def __init__(self, _):
        import torch
        shim_pkg_resources()
        sys.path[:0] = [SRC + 'rine', SRC + 'openai-clip']
        import clip
        clip.clip._download = lambda *a, **k: W + 'clip/ViT-L-14.pt'
        from src.models import Model
        self.model = Model(backbone=('ViT-L/14', 1024), nproj=2, proj_dim=1024, device='cpu')
        sd = tensors_only(SRC + 'rine/ckpt/model_4class_trainable.pth')
        miss = self.model.load_state_dict(sd, strict=False)
        assert not miss.unexpected_keys and all(k.startswith('clip.') for k in miss.missing_keys), miss
        self.model, self.tf = self.model.float().cuda().eval(), clip224()

    def logits(self, x):
        return self.model(x)[0].float().flatten().cpu().tolist()


class FatFormer(Torch):
    def __init__(self, _):
        import argparse
        import torchvision.transforms as T
        shim_pkg_resources()
        os.chdir(SRC + 'FatFormer'); sys.path.insert(0, SRC + 'FatFormer')
        from main import get_args_parser
        args = get_args_parser().parse_args(['--test_selected_subsets', 'x', '--eval', '--num_vit_adapter', '3', '--num_context_embedding', '8'])
        os.makedirs('pretrained', exist_ok=True)            # where its README puts OpenAI's ViT-L/14
        if not os.path.exists('pretrained/ViT-L-14.pt'):
            import shutil
            shutil.copyfile(W + 'clip/ViT-L-14.pt', 'pretrained/ViT-L-14.pt')
        from models import build_model
        self.model = build_model(args)
        self.model.load_state_dict(tensors_only(W + 'fatformer/fatformer.pth', [argparse.Namespace])['model'])
        self.model = self.model.float().cuda().eval()
        self.tf = T.Compose([T.Resize((256, 256)), T.CenterCrop(224), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])

    def net(self, x):
        o = self.model(x).float()
        return [(sig(v), v) for v in (o[:, 1] - o[:, 0]).cpu().tolist()]    # softmax fake > 0.5 is this difference > 0


def mean_features(feats, x, core=1024, whole=1.5e6):
    """Mean over positions of GRIP's no-downsampling ResNet-50 features, for one image of any size (ADDENDUM-1).

    The features have stride 8 and a 113 px receptive field (7 + 2 + 6 + 2 + 12 + 4 + 40 + 8 + 32), so a cell depends on
    the 56 px around it. Tiles start on multiples of 8 and overlap by 64 px on every inner side, and the cells in that
    overlap are dropped. Every kept cell is the one the whole image would give, with padding only at real borders."""
    import torch
    H, W_ = x.shape[-2:]
    if H * W_ <= whole:
        return feats(x).double().mean((2, 3))
    tot, n, m = 0, 0, 64
    for t in range(0, H, core):
        for l in range(0, W_, core):
            t0, l0, b1, r1 = max(0, t - m), max(0, l - m), min(H, t + core + m), min(W_, l + core + m)
            f = feats(x[..., t0:b1, l0:r1])
            a, c = (t - t0) // 8, (l - l0) // 8
            f = f[..., a:a + core // 8 if t + core < H else None, c:c + core // 8 if l + core < W_ else None]
            tot, n = tot + f.double().sum((2, 3)), n + f.shape[2] * f.shape[3]
    assert n == -(-H // 8) * -(-W_ // 8), (n, H, W_)
    return tot / n


def tile_test(feats, fc, folder, names, tf):
    """Whole image against small tiles on images that fit: prints the largest difference in the logit."""
    import torch
    from PIL import Image
    d = []
    with torch.inference_mode():
        for n in names:
            im = Image.open(folder + '/' + n).convert('RGB')
            if not 250_000 <= im.size[0] * im.size[1] <= 1_500_000 or len(d) == 12:
                continue
            x = tf(im)[None].cuda()
            a, b = (float(fc(mean_features(feats, x, 256, w).float()[..., None, None]).mean()) for w in (1e12, 0))
            d.append((abs(a - b), im.size, a, b))
    print('tile test, whole image vs 256 px tiles:', len(d), 'images, largest |difference in logit|', max(d), flush=True)


class ClipBased(Torch):
    """clipdet_latent10k_plus. The repository's default command also runs Corvi2023, whose weights are dmimage's, tensor for
    tensor, so the default fusion is computed from that run when both are read (ADDENDUM-1)."""

    def __init__(self, _):
        sys.path.insert(0, SRC + 'clipbased')
        import networks.openclipnet as ocn
        ocn.dict_pretrain['clipL14commonpool'] = ('ViT-L-14', W + 'clip/commonpool-xl-l14.safetensors')
        from networks import create_architecture
        from utils.processing import make_normalize
        from torchvision.transforms import CenterCrop, Compose, InterpolationMode, Resize
        self.model, sd = create_architecture('opencliplinearnext_clipL14commonpool'), tensors_only(W + 'clipbased/clipdet_latent10k_plus.pth')
        self.model.load_state_dict(sd.get('model', sd.get('state_dict', sd.get('net', sd))))
        self.model = self.model.to('cuda' if os.environ.get('LB_DEVICE') != 'cpu' else 'cpu').eval()    # its .to() also moves the backbone
        self.tf = Compose([Resize(224, interpolation=InterpolationMode.BICUBIC), CenterCrop((224, 224)), make_normalize('clip')])


class DMImage(Torch):
    batch = 1

    def __init__(self, _):
        import importlib.util, zipfile
        import torchvision.transforms as T
        d = W + 'dmimage/'
        with zipfile.ZipFile(d + 'weights.zip') as z:
            n = [m for m in z.namelist() if m.endswith('Grag2021_latent/model_epoch_best.pth')]
            assert len(n) == 1, z.namelist()
            if not os.path.exists(d + 'latent.pth'):
                open(d + 'latent.pth', 'wb').write(z.read(n[0]))
        s = importlib.util.spec_from_file_location('resnet_mod', SRC + 'dmimage/test_code/networks/resnet_mod.py')
        m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
        self.model = m.resnet50(num_classes=1, gap_size=1, stride0=1)
        sd = tensors_only(d + 'latent.pth')
        self.model.load_state_dict(sd.get('model', sd.get('state_dict', sd)))
        self.model = self.model.cuda().eval()
        self.tf = self.test_tf = T.Compose([T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
        self.feats, self.fc = self.model.feature, self.model.fc

    def logits(self, x):                                    # upstream averages the logit over positions; its head is linear
        return [float(self.fc(mean_features(self.feats, x).float()[..., None, None]).mean())]


class Smaug:
    batch = 8

    def __init__(self, _):
        sys.path.insert(0, W + 'smaug')
        from smaug_image_detect import SmaugImageDetect
        self.d = SmaugImageDetect.from_pretrained(W + 'smaug', device=os.environ.get('LB_DEVICE'))

    def prep(self, p):
        from PIL import Image
        im = Image.open(p); im.load()
        return im

    def run(self, xs):
        return [(p, p) for p in self.d(list(xs))]


class Spai:
    """SPAI's `infer` path one image at a time: its config, data set, transform and network, batch 1 as its default."""
    batch = 1

    def __init__(self, _):
        import pathlib, torch
        shim_pkg_resources()
        os.chdir(SRC + 'spai'); sys.path[:0] = [SRC + 'spai', SRC + 'openai-clip']     # its CLIP backbone is imported, not used here
        from spai.config import get_config
        from spai.data.data_finetune import build_transform
        from spai.data.readers import FileSystemReader
        from spai.models import build_cls_model
        from collections import OrderedDict
        self.cfg = get_config({'cfg': 'configs/spai.yaml', 'batch_size': 1, 'test_csv': [], 'test_csv_root': [], 'lmdb_path': None,
                               'output': LB + 'out', 'tag': 'spai', 'pretrained': W + 'spai/spai.pth', 'resize_to': None, 'opts': ()})
        self.read, self.tf = FileSystemReader(pathlib.Path('/')), build_transform(False, self.cfg)
        self.model = build_cls_model(self.cfg)
        sd = tensors_only(W + 'spai/spai.pth', [(OrderedDict, 'yacs.config.CfgNode')])['model']   # its saved config, read as a plain dict
        assert not any('encoder.' in k for k in sd)         # load_pretrained's other branch, for pre-trained backbones
        print('load:', self.model.load_state_dict(sd, strict=False), flush=True)
        self.model = self.model.cuda().eval()

    def prep(self, p):
        import numpy as np
        return self.tf(image=np.array(self.read.load_image(os.path.abspath(p), 3)))['image']

    def value(self, x, group):
        import torch
        with torch.inference_mode():
            return float(self.model([x[None].cuda()], group).float().flatten()[0])

    def run(self, xs):
        """The config's 400 patches at a time; a photo that does not fit is done again 50 at a time (ADDENDUM-2). The network
        treats each patch by itself at that stage, so the group size changes memory use and nothing else."""
        import torch
        try:
            v = self.value(xs[0], self.cfg.MODEL.FEATURE_EXTRACTION_BATCH)
        except torch.cuda.OutOfMemoryError:
            v = None
        if v is None:
            torch.cuda.empty_cache()
            v = self.value(xs[0], 50)
        return [(sig(v), v)]

    def group_test(self, folder, names):
        from PIL import Image
        big = sorted(names, key=lambda n: -Image.open(folder + '/' + n).size[0] * Image.open(folder + '/' + n).size[1])[:12]
        d = []
        for n in big:
            x = self.prep(folder + '/' + n)
            a, b = self.value(x, self.cfg.MODEL.FEATURE_EXTRACTION_BATCH), self.value(x, 50)
            d.append((abs(a - b), tuple(x.shape[1:]), a, b))
        print('group test, 400 patches at a time vs 50:', len(d), 'images, largest |difference in logit|', max(d), flush=True)


class Detectra:
    """The published ONNX file, preprocessed as its card says; cutoff 0.65."""
    batch = 1

    def __init__(self, _):
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = 12
        self.s = ort.InferenceSession(W + 'detectra/model.onnx', o, providers=['CPUExecutionProvider'])

    def prep(self, p):
        import numpy as np
        from PIL import Image
        im = Image.open(p).convert('RGB')
        w, h = im.size
        w, h = (440, int(440 * h / w)) if w <= h else (int(440 * w / h), 440)
        im = im.resize((w, h), Image.BILINEAR)
        x, y = int(round((w - 384) / 2)), int(round((h - 384) / 2))
        a = np.asarray(im.crop((x, y, x + 384, y + 384)), dtype=np.float32) / 255
        return ((a - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])).transpose(2, 0, 1)

    def run(self, xs):
        v = float(self.s.run(None, {'pixel_values': xs[0][None]})[0].reshape(-1)[0])
        return [(sig(v - logit(0.65)), v)]


class Raiw:
    """The publisher's package on each file; `synthetic_detected` decides, and its probability already puts the threshold at 0.5."""
    batch = 1

    def __init__(self, _):
        os.environ['OMP_NUM_THREADS'] = '2'
        from raiw_source_classify import SourceClassifier
        self.c = SourceClassifier.from_pretrained(W + 'raiw')

    def prep(self, p):
        r = self.c.classify(p)
        p, d = float(r.synthetic_probability), bool(r.synthetic_detected)
        s = p if (p > 0.5) == d else 0.5 + 1e-9 if d else 0.5
        return s, dict(p=p, detected=d, label=r.label, reason=getattr(r, 'reason', None))

    def run(self, xs):
        return list(xs)


DET = dict(univfd=UnivFD, rine=Rine, fatformer=FatFormer, clip=ClipBased, dmimage=DMImage, smaug=Smaug, spai=Spai, detectra=Detectra, raiw=Raiw,
           **{k: Aigib for k in Aigib.NET})


def main():
    name, folder, lst, out = sys.argv[1:5]
    limit = time.time() + 60 * float(sys.argv[5]) if len(sys.argv) > 5 else math.inf
    names = list(dict.fromkeys(l.strip() for l in open(lst) if l.strip()))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    out = os.path.abspath(out)
    done = {json.loads(l)['name'] for l in open(out)} if os.path.exists(out) else set()
    todo = [n for n in names if n not in done]
    print(f'{name}: {len(names)} files, {len(done)} done, {len(todo)} to score', flush=True)
    if not todo:
        return 0
    folder = os.path.abspath(folder)
    peak = guard_memory() if name in ('detectra', 'raiw') else None
    t0 = time.time()
    if os.environ.get('LB_DEVICE') == 'cpu' and name not in ('detectra', 'raiw'):       # the function check, while the GPU is busy
        import torch
        torch.Tensor.cuda = lambda self, *a, **k: self
        torch.nn.Module.cuda = lambda self, *a, **k: self
    if name not in ('detectra', 'raiw'):
        import torch
        if torch.cuda.is_available() and os.environ.get('LB_DEVICE') != 'cpu':
            torch.cuda.set_per_process_memory_fraction(0.88)    # fail instead of spilling into the PC's memory
    d = DET[name](name)
    if os.environ.get('LB_TILETEST') and hasattr(d, 'feats'):
        tile_test(d.feats, d.fc, folder, names, d.test_tf)
    if os.environ.get('LB_TILETEST') and hasattr(d, 'group_test'):
        d.group_test(folder, names)
    print(f'loaded in {time.time() - t0:.0f} s', flush=True)

    def prep(n):
        try:
            return n, d.prep(folder + '/' + n), None
        except Exception as e:
            return n, None, f'{type(e).__name__}: {e}'[:300]

    n = err = 0
    t0 = time.time()
    threads = 8 if name == 'raiw' else 12
    with ThreadPoolExecutor(threads) as ex, open(out, 'a', encoding='utf-8') as f:
        step = max(d.batch * 4, threads * 2)
        for i in range(0, len(todo), step):
            got = list(ex.map(prep, todo[i:i + step]))
            good = [(a, x) for a, x, e in got if e is None]
            rows = {a: dict(name=a, error=e) for a, _, e in got if e is not None}
            for j in range(0, len(good), d.batch):
                part = good[j:j + d.batch]
                try:
                    res = d.run([x for _, x in part])
                except Exception as e:
                    if len(part) == 1:
                        rows[part[0][0]] = dict(name=part[0][0], error=f'{type(e).__name__}: {e}'[:300])
                        continue
                    res = []
                    for a, x in part:                       # find the file that fails
                        try:
                            res += d.run([x])
                        except Exception as e1:
                            res.append(None); rows[a] = dict(name=a, error=f'{type(e1).__name__}: {e1}'[:300])
                for (a, _), r in zip(part, res):
                    if r is not None:
                        ok = math.isfinite(r[0])
                        rows[a] = dict(name=a, score=r[0], raw=r[1]) if ok else dict(name=a, error='score not finite')
            for a, *_ in got:
                f.write(json.dumps(rows[a]) + '\n')
            f.flush()
            n += len(got); err += sum('error' in rows[a] for a, *_ in got)
            if n % (step * 10) == 0:
                print(f'{n}/{len(todo)} files, {n / (time.time() - t0):.1f}/s, {err} errors', flush=True)
            if err >= 200 and err > n / 2:
                sys.exit('more than half the files fail: stopped')
            if time.time() > limit and n < len(todo):
                print(f'time limit: {n} of {len(todo)} scored, the rest is queued again', flush=True)
                return 75
    print(f'{name}: {n} scored in {time.time() - t0:.0f} s, {err} errors' + (f', peak commit {peak[0]:.1f} GB' if peak else ''), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
