"""RA-Bench format shortcut check (DIAGNOSTIC-RA-FORMAT.md).
python ra_format_diag.py <ra_bench_main.csv> <ra_mediainfo.tsv> <shipped.jsonl> <vb6 tsv> <vm11 tsv>"""
import collections, csv, json, sys
import numpy as np
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold
meta, info, fs, fb, fm = sys.argv[1:6]
THR, BCUT, CCUT, SA, SB, SC = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643
key = lambda p: 'media/main/' + p.replace('\\', '/').split('media/main/')[1]
a = {key(r['path']): r['logit'] - THR for r in map(json.loads, open(fs, encoding='utf-8')) if r.get('logit') is not None}
g = collections.defaultdict(list)
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
M = {}
for l in open(info, encoding='utf-8'):
    p, w, h, fps, k, sz = l.rstrip('\n').split('\t'); M[key(p)] = (int(w), int(h), float(fps), int(k), int(sz) / max(1, int(k)))
SYS = {'shipped': lambda k: a[k], 'V6': lambda k: (a[k] / SA + b[k] / SB) / 2, 'V11': lambda k: (a[k] / SA + b[k] / SB + c[k] / SC) / 3}
def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg); r = rankdata(np.r_[pos, neg]); return 100 * (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
rows = [r for r in csv.DictReader(open(meta, encoding='utf-8-sig')) if r['release_mode'] == 'media']
real = {r['norm_clip_id']: r['media_path'] for r in rows if r['label'] == 'real'}
print('clips with format info', len(M), 'of', len(rows))
fmt = lambda k: f'{M[k][0]}x{M[k][1]}@{round(M[k][2])}'
print('anchor formats:', collections.Counter(fmt(k) for k in real.values()).most_common(8))
print('anchor frames: median', int(np.median([M[k][3] for k in real.values()])), '| anchors at or above 720 lines', sum(min(M[k][:2]) >= 720 for k in real.values()))
SRC = ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']
tot = collections.defaultdict(list)
for s in SRC:
    P = [(r['media_path'], real[r['paired_real_id']]) for r in rows if r['source_name'] == s and r['paired_real_id'] in real]
    print(f'\n== {s}: {len(P)} pairs; generated formats {collections.Counter(fmt(x) for x, _ in P).most_common(4)}; generated frames median {int(np.median([M[x][3] for x, _ in P]))}')
    X = np.array([M[x] for x, _ in P] + [M[y] for _, y in P], dtype=float); Y = np.r_[np.ones(len(P)), np.zeros(len(P))]
    grp = np.r_[np.arange(len(P)), np.arange(len(P))] % 5; pr = np.zeros(len(Y))
    for f in range(5):
        m = HistGradientBoostingClassifier(max_iter=100, random_state=0).fit(X[grp != f], Y[grp != f]); pr[grp == f] = m.predict_proba(X[grp == f])[:, 1]
    fa = auc(pr[:len(P)], pr[len(P):]); tot['format-only'].append(fa)
    print(f'1. format-only AUC {fa:.2f} | all-pairs AUC: ' + ', '.join(f'{n} {auc([f(x) for x, _ in P], [f(y) for _, y in P]):.2f}' for n, f in SYS.items()))
    same = [(x, y) for x, y in P if (M[x][0], M[x][1], round(M[x][2])) == (M[y][0], M[y][1], round(M[y][2]))]
    asp = [(x, y) for x, y in P if abs(M[x][0] / M[x][1] / (M[y][0] / M[y][1]) - 1) <= 0.02 and abs(M[x][2] - M[y][2]) <= 1]
    for tag, Q in (('2. same-format', same), ('3. aspect-matched', asp)):
        if len(Q) >= 50:
            v = {n: auc([f(x) for x, _ in Q], [f(y) for _, y in Q]) for n, f in SYS.items()}; print(f'{tag} pairs {len(Q)}: ' + ', '.join(f'{n} {u:.2f}' for n, u in v.items())); tot[tag].append(v['shipped'])
        else: print(f'{tag} pairs {len(Q)}: too few')
    for tag, Q in (('4. anchor >=720', [(x, y) for x, y in P if min(M[y][:2]) >= 720]), ('4. anchor <720', [(x, y) for x, y in P if min(M[y][:2]) < 720])):
        if len(Q) >= 50: print(f'{tag} pairs {len(Q)}: shipped {auc([a[x] for x, _ in Q], [a[y] for _, y in Q]):.2f}')
        else: print(f'{tag} pairs {len(Q)}: too few')
print('\nMEANS over sources with a figure:', {k: (round(float(np.mean(v)), 2), len(v)) for k, v in tot.items()})
