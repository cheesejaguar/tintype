"""RA-Bench: one reference detector row, same metrics as ra_read.py (PROTOCOL-RA.md addendum).
python ra_read_ref.py <ra_bench_main.csv> <predictions.csv> <row name>
predictions.csv has a header with path, prob_fake and pred columns. Score = prob_fake, flag = pred (1 = generated)."""
import collections, csv, sys
import numpy as np
from scipy.stats import rankdata
meta, pred, name = sys.argv[1:4]
key = lambda p: 'media/main/' + p.replace('\\', '/').split('media/main/')[1]
S = {}; F = {}
for r in csv.DictReader(open(pred, encoding='utf-8')):
    if r.get('prob_fake') in (None, ''): continue
    S[key(r['path'])] = float(r['prob_fake']); F[key(r['path'])] = str(r['pred']).strip() in ('1', '1.0', 'True', 'true', 'fake')
rows = list(csv.DictReader(open(meta, encoding='utf-8-sig')))
media = [r for r in rows if r['release_mode'] == 'media']
real = {r['norm_clip_id']: r['media_path'] for r in media if r['label'] == 'real'}
print('manifest rows with media', len(media), '| prediction rows with a score', len(S))
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
SRC = ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']
rng = np.random.default_rng(20261124)
print(f'\n== {name} ==')
miss = collections.Counter(); per = {}
for s in SRC:
    q = []
    for r in media:
        if r['source_name'] != s or r['paired_real_id'] not in real: continue
        x, y = r['media_path'], real[r['paired_real_id']]
        if x not in S or y not in S: miss[s] += 1; continue
        q.append((S[x], S[y], F[x], F[y]))
    per[s] = np.array(q, dtype=float)
def stats(idx=None):
    out = []
    for s in SRC:
        q = per[s] if idx is None else per[s][idx[s]]
        fk, rl = q[:, 0], q[:, 1]; t5 = np.sort(rl)[::-1][int(np.floor(0.05 * len(rl)))]
        out.append((auc(fk, rl), float((fk > t5).mean()), q[:, 2].mean(), q[:, 3].mean()))
    return np.array(out)
st = stats()
for j, s in enumerate(SRC):
    print(f'{s:18s} pairs {len(per[s]):5d} AUC {100 * st[j, 0]:6.2f} T@5% {100 * st[j, 1]:6.2f} FakeR {100 * st[j, 2]:6.2f} anchors flagged {100 * st[j, 3]:5.2f} BAcc {100 * (st[j, 2] + 1 - st[j, 3]) / 2:6.2f}')
m = st.mean(0); print(f'NINE-SOURCE MEAN: AUC {100 * m[0]:.2f} T@5% {100 * m[1]:.2f} FakeR {100 * m[2]:.2f} BAcc {100 * np.mean((st[:, 2] + 1 - st[:, 3]) / 2):.2f}')
print('pairs without a score', dict(miss))
bs = []
for _ in range(2000):
    idx = {s: rng.integers(0, len(per[s]), len(per[s])) for s in SRC}; t = stats(idx); bs.append((t[:, 0].mean(), t[:, 1].mean(), np.mean((t[:, 2] + 1 - t[:, 3]) / 2)))
lo, hi = np.percentile(np.array(bs), [2.5, 97.5], axis=0)
print(f'95% interval (pairs resampled within source): AUC {100 * lo[0]:.2f} to {100 * hi[0]:.2f}; T@5% {100 * lo[1]:.2f} to {100 * hi[1]:.2f}; BAcc {100 * lo[2]:.2f} to {100 * hi[2]:.2f}')
