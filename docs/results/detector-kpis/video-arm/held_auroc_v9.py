"""Gate 1 of PROTOCOL-V9.md: held-out ViF-CoT pairs, clip mean of frame logits, AUROC of each generator against the held-out authentic clips."""
import collections, sys
import numpy as np
from sklearn.metrics import roc_auc_score
g = collections.defaultdict(list); lab = {}; gen = {}
for l in open(sys.argv[1], encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4])); lab[f[3]] = int(f[1]); gen[f[3]] = f[2]
s = {c: float(np.mean(v)) for c, v in g.items()}
real = np.array([s[c] for c in s if lab[c] == 0]); thr = np.sort(real)[-max(1, len(real) // 100) - 1]
print('held-out authentic clips', len(real)); i2v = []
for G in sorted({gen[c] for c in s if lab[c] == 1}):
    f = np.array([s[c] for c in s if gen[c] == G and lab[c] == 1])
    a = roc_auc_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real])
    if G.endswith('I2V') or G.endswith('-I'): i2v.append(a)
    print(f'{G:24s} n {len(f):4d} AUROC {a:.4f} recall at 1% {100 * (f > thr).mean():.1f}%')
print(f'image-to-video generators {len(i2v)}; mean AUROC {np.mean(i2v):.4f} (bar 0.948)')
