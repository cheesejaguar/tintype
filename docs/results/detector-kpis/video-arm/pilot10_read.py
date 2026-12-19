"""Read of PILOT-V10.md.  python pilot10_read.py <pilot10_V_held.tsv> <arm F held frame scores tsv>"""
import collections, sys
import numpy as np
from sklearn.metrics import roc_auc_score
V = {}; lab = {}; gen = {}
for l in open(sys.argv[1], encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); V[f[0]] = (float(f[3]) + float(f[4])) / 2; lab[f[0]] = int(f[1]); gen[f[0]] = f[2]
g = collections.defaultdict(list)
for l in open(sys.argv[2], encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4]))
F = {c: float(np.mean(v)) for c, v in g.items()}
keys = [c for c in V if c in F]; print('held clips with windows', len(V), 'also in arm F', len(keys), 'arm F held clips', len(F))
v = np.array([V[c] for c in keys]); f = np.array([F[c] for c in keys]); y = np.array([lab[c] for c in keys]); G = np.array([gen[c] for c in keys])
arms = {'16-frame': v, 'arm F (same clips)': f, 'sum': v / v[y == 0].std() + f / f[y == 0].std()}
for name, s in arms.items():
    real = s[y == 0]; thr = np.sort(real)[-max(1, len(real) // 100) - 1]; i2v = []; print(name, 'authentic', len(real))
    for q in sorted(set(G[y == 1])):
        x = s[(y == 1) & (G == q)]; a = roc_auc_score(np.r_[np.ones(len(x)), np.zeros(len(real))], np.r_[x, real])
        if q.endswith('I2V') or q.endswith('-I'): i2v.append(a)
        print(f'  {q:22s} n {len(x):4d} AUROC {a:.4f} recall at 1% {100 * (x > thr).mean():.1f}%')
    print(f'  image-to-video mean AUROC {np.mean(i2v):.4f} (bar 0.948)')
