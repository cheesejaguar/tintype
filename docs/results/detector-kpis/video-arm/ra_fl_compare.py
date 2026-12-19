"""Shipped Tintype against ForgeLens as run here, same pairs (PROTOCOL-RA-FORGELENS.md).
python ra_fl_compare.py <ra_bench_main.csv> <shipped.jsonl> <forgelens predictions.csv>
Per source and nine-source mean: paired AUC and T@5% for both, 95% intervals and the interval of the difference
(the same resampled pairs for both detectors, 2,000 draws)."""
import csv, json, sys
import numpy as np
from scipy.stats import rankdata
meta, fs, fp = sys.argv[1:4]
key = lambda p: 'media/main/' + p.replace('\\', '/').split('media/main/')[1]
a = {key(r['path']): r['logit'] for r in map(json.loads, open(fs, encoding='utf-8')) if r.get('logit') is not None}
f = {key(r['path']): float(r['prob_fake']) for r in csv.DictReader(open(fp, encoding='utf-8'))}
rows = [r for r in csv.DictReader(open(meta, encoding='utf-8-sig')) if r['release_mode'] == 'media']
real = {r['norm_clip_id']: r['media_path'] for r in rows if r['label'] == 'real'}
SRC = ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return 100 * (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
def t5(pos, neg): return 100 * float((pos > np.sort(neg)[::-1][int(np.floor(0.05 * len(neg)))]).mean())
per = {}
for s in SRC:
    q = [(a[x], a[y], f[x], f[y]) for x, y in ((r['media_path'], real[r['paired_real_id']]) for r in rows if r['source_name'] == s and r['paired_real_id'] in real) if x in a and y in a and x in f and y in f]
    per[s] = np.array(q)
def stats(idx=None):
    o = []
    for s in SRC:
        q = per[s] if idx is None else per[s][idx[s]]
        o.append((auc(q[:, 0], q[:, 1]), t5(q[:, 0], q[:, 1]), auc(q[:, 2], q[:, 3]), t5(q[:, 2], q[:, 3])))
    return np.array(o)
st = stats(); print('clips scored: shipped', len(a), 'ForgeLens', len(f))
for j, s in enumerate(SRC): print(f'{s:18s} pairs {len(per[s]):5d} | shipped AUC {st[j, 0]:6.2f} T@5% {st[j, 1]:6.2f} | ForgeLens AUC {st[j, 2]:6.2f} T@5% {st[j, 3]:6.2f} | ForgeLens flags {100 * (per[s][:, 2] > 0.5).mean():5.1f}% generated, {100 * (per[s][:, 3] > 0.5).mean():5.1f}% anchors')
rng = np.random.default_rng(20261124); bs = []
for _ in range(2000): bs.append(stats({s: rng.integers(0, len(per[s]), len(per[s])) for s in SRC}).mean(0))
bs = np.array(bs); m = st.mean(0); lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
for k, n in enumerate(['shipped AUC', 'shipped T@5%', 'ForgeLens AUC', 'ForgeLens T@5%']): print(f'NINE-SOURCE MEAN {n}: {m[k]:.2f} (95% {lo[k]:.2f} to {hi[k]:.2f})')
for n, i, j in (('AUC', 0, 2), ('T@5%', 1, 3)):
    d = bs[:, i] - bs[:, j]; print(f'shipped minus ForgeLens, {n}: {m[i] - m[j]:+.2f} (95% {np.percentile(d, 2.5):+.2f} to {np.percentile(d, 97.5):+.2f})')
