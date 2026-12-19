"""Blind RA-Bench read (PROTOCOL-RA.md).  python ra_read.py <ra_bench_main.csv> <shipped.jsonl> <vb6 frame scores tsv> <vm11 scores tsv>
Every score file is keyed by a path that contains 'media/main/...'."""
import collections, csv, json, sys
import numpy as np
from scipy.stats import rankdata
meta, fs, fb, fm = sys.argv[1:5]
THR, BCUT, CCUT, SA, SB, SC = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643
CUT6, CUT11 = -0.4176, -0.5154
key = lambda p: 'media/main/' + p.replace('\\', '/').split('media/main/')[1]
a = {}; verdict = {}
for r in map(json.loads, open(fs, encoding='utf-8')):
    if r.get('logit') is not None: a[key(r['path'])] = r['logit'] - THR; verdict[key(r['path'])] = r.get('verdict') == 'ai-generated'
g = collections.defaultdict(list)
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
def mean(k, ds): t = [d[k] / s for d, s in ds if k in d]; return float(np.mean(t)) if t else None
rows = [r for r in csv.DictReader(open(meta, encoding='utf-8-sig'))]
media = [r for r in rows if r['release_mode'] == 'media']
print('manifest rows', len(rows), 'with media', len(media), '| anchors with media', sum(r['label'] == 'real' for r in media), 'of', sum(r['label'] == 'real' for r in rows))
real = {r['norm_clip_id']: r['media_path'] for r in media if r['label'] == 'real'}
systems = {
    'Candidate: fused V11': (lambda k: mean(k, [(a, SA), (b, SB), (c, SC)]), CUT11),
    'Fused V6 (reference)': (lambda k: mean(k, [(a, SA), (b, SB)]), CUT6),
    'Shipped v0.3.0 (reference)': (lambda k: a.get(k), None),
}
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
SRC = ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']
rng = np.random.default_rng(20261124)
for name, (score, cut) in systems.items():
    print(f'\n== {name} ==')
    miss = collections.Counter(); per = {}; unpaired = collections.Counter()
    for s in SRC:
        fk = []; rl = []
        for r in media:
            if r['source_name'] != s: continue
            if r['paired_real_id'] not in real: unpaired[s] += 1; continue
            x = score(r['media_path']); y = score(real[r['paired_real_id']])
            if x is None or y is None: miss[s] += 1; continue
            fk.append(x); rl.append(y)
        per[s] = (np.array(fk), np.array(rl))
    def stats(idx=None):
        out = []
        for s in SRC:
            fk, rl = per[s]
            if idx is not None: i = idx[s]; fk, rl = fk[i], rl[i]
            t5 = np.sort(rl)[::-1][int(np.floor(0.05 * len(rl)))]; A = auc(fk, rl); T = float((fk > t5).mean())
            if cut is None: dec_f = dec_r = None
            out.append((A, T, float((fk > cut).mean()) if cut is not None else np.nan, float((rl > cut).mean()) if cut is not None else np.nan))
        return np.array(out)
    st = stats()
    if cut is None:  # shipped: its own verdicts
        for j, s in enumerate(SRC):
            fkv = [verdict[r['media_path']] for r in media if r['source_name'] == s and r['paired_real_id'] in real and r['media_path'] in verdict and real[r['paired_real_id']] in verdict]
            rlv = [verdict[real[r['paired_real_id']]] for r in media if r['source_name'] == s and r['paired_real_id'] in real and r['media_path'] in verdict and real[r['paired_real_id']] in verdict]
            st[j, 2] = np.mean(fkv); st[j, 3] = np.mean(rlv)
    for j, s in enumerate(SRC):
        print(f'{s:18s} pairs {len(per[s][0]):5d} AUC {100 * st[j, 0]:6.2f} T@5% {100 * st[j, 1]:6.2f} FakeR {100 * st[j, 2]:6.2f} anchors flagged {100 * st[j, 3]:5.2f} BAcc {100 * (st[j, 2] + 1 - st[j, 3]) / 2:6.2f}')
    m = st.mean(0); print(f'NINE-SOURCE MEAN: AUC {100 * m[0]:.2f} T@5% {100 * m[1]:.2f} FakeR {100 * m[2]:.2f} BAcc {100 * np.mean((st[:, 2] + 1 - st[:, 3]) / 2):.2f}')
    print('pairs without a score', dict(miss), '| generated clips whose anchor is links-only (not in headline)', dict(unpaired))
    if cut is not None:
        bs = []
        for _ in range(2000):
            idx = {s: rng.integers(0, len(per[s][0]), len(per[s][0])) for s in SRC}; t = stats(idx); bs.append((t[:, 0].mean(), t[:, 1].mean(), np.mean((t[:, 2] + 1 - t[:, 3]) / 2)))
        lo, hi = np.percentile(np.array(bs), [2.5, 97.5], axis=0)
        print(f'95% interval (pairs resampled within source): AUC {100 * lo[0]:.2f} to {100 * hi[0]:.2f}; T@5% {100 * lo[1]:.2f} to {100 * hi[1]:.2f}; BAcc {100 * lo[2]:.2f} to {100 * hi[2]:.2f}')
        print('published to beat: AUC 61.1 (ForgeLens), T@5% 13.5 (ForgeLens), BAcc 69.5 (Skyra-RL)')
