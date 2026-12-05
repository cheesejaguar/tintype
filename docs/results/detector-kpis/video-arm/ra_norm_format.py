"""Format-only control on the converted clips (PROTOCOL-RA-NORM.md).  python ra_norm_format.py <ra_bench_main.csv> <dir with media/main/...>"""
import csv, os, sys, cv2
import numpy as np
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier
meta, root = sys.argv[1:3]
def info(rel):
    p = os.path.join(root, rel)
    if not os.path.exists(p): return None
    c = cv2.VideoCapture(p); v = (c.get(3), c.get(4), c.get(5), c.get(7)); c.release(); return v + (os.path.getsize(p) / max(1, v[3]),)
rows = [r for r in csv.DictReader(open(meta, encoding='utf-8-sig')) if r['release_mode'] == 'media']
real = {r['norm_clip_id']: r['media_path'] for r in rows if r['label'] == 'real'}; M = {}
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return 100 * (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
res = []
for s in ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']:
    P = []
    for r in rows:
        if r['source_name'] != s or r['paired_real_id'] not in real: continue
        x, y = r['media_path'], real[r['paired_real_id']]
        for k in (x, y):
            if k not in M: M[k] = info(k)
        if M[x] and M[y]: P.append((x, y))
    out = []
    for name, cols in (('all five', [0, 1, 2, 3, 4]), ('width, height, fps, frames', [0, 1, 2, 3]), ('bytes per frame only', [4])):
        X = np.array([M[x] for x, _ in P] + [M[y] for _, y in P], dtype=float)[:, cols]; Y = np.r_[np.ones(len(P)), np.zeros(len(P))]
        grp = np.r_[np.arange(len(P)), np.arange(len(P))] % 5; pr = np.zeros(len(Y))
        for f in range(5): pr[grp == f] = HistGradientBoostingClassifier(max_iter=100, random_state=0).fit(X[grp != f], Y[grp != f]).predict_proba(X[grp == f])[:, 1]
        out.append(auc(pr[:len(P)], pr[len(P):]))
    res.append(out); print(f'{s:18s} pairs {len(P)} format-only AUC: all five {out[0]:.2f} | width, height, fps, frames {out[1]:.2f} | bytes per frame only {out[2]:.2f}')
print('MEAN', np.round(np.mean(res, 0), 2))
