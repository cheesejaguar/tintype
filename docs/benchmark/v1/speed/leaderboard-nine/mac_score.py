#!/usr/bin/env python3
"""The nine detectors on an Apple Silicon Mac, through the open run's own adapters (../../leaderboard-open/lb_score.py).

  mac_score.py DETECTOR FOLDER LIST OUT.jsonl [--device gpu|cpu|coreml]
LIST holds paths relative to FOLDER. One process scores them once: start, load, decode, score, write, exit. LB_MAC is the folder
with src/ and weights/. What differs from the 5090 PC:
- CUDA calls go to the Apple GPU (Metal, through PyTorch's MPS backend), 32-bit; `--device cpu` runs the same code on the CPU;
- images are decoded by background threads while the network runs;
- DMImageDetection's position mean is taken in 32-bit per tile and summed in 64-bit on the CPU, since Metal has no 64-bit floats.
"""
import argparse, collections, importlib.util, itertools, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
a = argparse.ArgumentParser()
a.add_argument('detector'); a.add_argument('folder'); a.add_argument('list'); a.add_argument('out')
a.add_argument('--device', default='gpu'); a.add_argument('--batch', type=int); a.add_argument('--threads', type=int, default=8)
a = a.parse_args()
t0 = time.time()
ROOT = os.path.abspath(os.environ['LB_MAC']) + '/'
os.environ.update(LB_DEVICE='mps' if a.device == 'gpu' else 'cpu', TQDM_DISABLE='1', NO_ALBUMENTATIONS_UPDATE='1', HF_HUB_OFFLINE='1')
spec = importlib.util.spec_from_file_location('lb_score', HERE + '/../../leaderboard-open/lb_score.py')
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
M.LB, M.SRC, M.W = ROOT, ROOT + 'src/', ROOT + 'weights/'
TORCH = a.detector not in ('detectra', 'raiw')

if TORCH:
    import torch
    dev = os.environ['LB_DEVICE']
    to = torch.nn.Module.to
    torch.Tensor.cuda = lambda self, *_, **__: self.to(dev)
    torch.nn.Module.cuda = lambda self, *_, **__: to(self, dev)
    torch.nn.Module.to = lambda self, *x, **k: to(self, *[dev if v == 'cuda' else v for v in x], **k)

    def mean_features(feats, x, core=1024, whole=1.5e6):
        """lb_score.mean_features, tile for tile; only the summing differs (see above)."""
        H, W_ = x.shape[-2:]
        if H * W_ <= whole:
            return feats(x).mean((2, 3))
        tot, n, m = 0, 0, 64
        for t in range(0, H, core):
            for l in range(0, W_, core):
                y0, x0, y1, x1 = max(0, t - m), max(0, l - m), min(H, t + core + m), min(W_, l + core + m)
                f = feats(x[..., y0:y1, x0:x1])
                i, j = (t - y0) // 8, (l - x0) // 8
                f = f[..., i:i + core // 8 if t + core < H else None, j:j + core // 8 if l + core < W_ else None]
                k = f.shape[2] * f.shape[3]
                tot, n = tot + f.mean((2, 3)).cpu().double() * k, n + k
        assert n == -(-H // 8) * -(-W_ // 8), (n, H, W_)
        return (tot / n).float().to(x.device)

    M.mean_features = mean_features


class DMImage(M.DMImage):
    """The same network, weights and transform, from the already extracted checkpoint."""
    def __init__(self, _):
        import torchvision.transforms as T
        s = importlib.util.spec_from_file_location('resnet_mod', M.SRC + 'dmimage/test_code/networks/resnet_mod.py')
        m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
        self.model = m.resnet50(num_classes=1, gap_size=1, stride0=1)
        sd = M.tensors_only(M.W + 'dmimage/latent.pth')
        self.model.load_state_dict(sd.get('model', sd.get('state_dict', sd)))
        self.model = self.model.cuda().eval()
        self.tf = T.Compose([T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
        self.feats, self.fc = self.model.feature, self.model.fc


class Spai(M.Spai):
    """Metal reports no memory as a RuntimeError; the second try is ADDENDUM-2's, 50 patches at a time."""
    def run(self, xs):
        try:
            v = self.value(xs[0], self.cfg.MODEL.FEATURE_EXTRACTION_BATCH)
        except RuntimeError as e:
            if 'out of memory' not in str(e).lower():
                raise
            v = None
        if v is None:
            torch.mps.empty_cache(); print('second try:', tuple(xs[0].shape), flush=True)
            v = self.value(xs[0], 50)
        return [(M.sig(v), v)]


class Detectra(M.Detectra):
    """The published ONNX file through ONNX Runtime, on its CoreML provider (GPU) or the CPU."""
    def __init__(self, _):
        import onnxruntime as ort
        o = ort.SessionOptions()
        p = ['CPUExecutionProvider']
        if a.device == 'coreml':
            p = [('CoreMLExecutionProvider', {'ModelFormat': 'MLProgram', 'MLComputeUnits': 'CPUAndGPU', 'RequireStaticInputShapes': '1'})] + p
        self.s = ort.InferenceSession(M.W + 'detectra/model.onnx', o, providers=p)
        print('providers:', self.s.get_providers(), flush=True)


DET = {**M.DET, 'dmimage': DMImage, 'spai': Spai, 'detectra': Detectra}


def main():
    folder, names = os.path.abspath(a.folder), [l.strip() for l in open(a.list) if l.strip()]
    out = os.path.abspath(a.out)
    d = DET[a.detector](a.detector)
    if a.batch:
        d.batch = a.batch
    print(f'{a.detector}: loaded in {time.time() - t0:.1f} s, device {a.device}, batch {d.batch}, {a.threads} loader threads', flush=True)

    def prep(n):
        try:
            return n, d.prep(folder + '/' + n), None
        except Exception as e:
            return n, None, f'{type(e).__name__}: {e}'[:300]

    n = err = flagged = 0
    ahead = max(2 * d.batch, 2 * a.threads)
    with ThreadPoolExecutor(a.threads) as ex, open(out, 'w', encoding='utf-8') as f:
        it, q, part = iter(names), collections.deque(), []
        for x in itertools.islice(it, ahead):
            q.append(ex.submit(prep, x))

        def flush(part):
            nonlocal n, err, flagged
            try:
                res = d.run([x for _, x in part])
            except Exception as e:
                if len(part) > 1:
                    for p in part:
                        flush([p])
                    return
                res = [None]
                f.write(json.dumps(dict(name=part[0][0], error=f'{type(e).__name__}: {e}'[:300])) + '\n'); err += 1; n += 1
                return
            for (name, _), r in zip(part, res):
                f.write(json.dumps(dict(name=name, score=r[0], raw=r[1])) + '\n')
                n += 1; flagged += r[0] > 0.5

        while q:
            name, x, e = q.popleft().result()
            nxt = next(it, None)
            if nxt is not None:
                q.append(ex.submit(prep, nxt))
            if e is not None:
                f.write(json.dumps(dict(name=name, error=e)) + '\n'); err += 1; n += 1
            else:
                part.append((name, x))
            if len(part) == d.batch or (not q and part):
                flush(part); part = []
    print(f'{a.detector}: scored {n - err}, errors {err}, flagged {flagged}, {time.time() - t0:.1f} s from import', flush=True)


if __name__ == '__main__':
    main()
