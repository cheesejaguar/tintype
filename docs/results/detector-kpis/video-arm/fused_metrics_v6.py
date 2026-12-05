"""Bars of PROTOCOL-V6.md: fused_metrics_v5.py with V-B6 in place of V-B6 and its clip cutoff refitted (8 of the 950 old calibration clips above)."""
import collections, json, os
import numpy as np
from sklearn.metrics import average_precision_score
E = '/Volumes/veracity-data/data/varm-eval/'; V = '/Volumes/veracity-data/downloads/vcal2/'
THR, BCUT = 1.6208, 0.0
def vb(p, key=lambda c: c):
    g = collections.defaultdict(list)
    for l in open(p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
    return {c: float(np.mean(v)) - BCUT for c, v in g.items()}
def rows(p): return [r for r in map(json.loads, open(p, encoding='utf-8')) if r.get('logit') is not None]
def ship(p): return {r['path']: r['logit'] - THR for r in rows(p)}
# old calibration clips
BCUT = float(np.sort(list(vb(E + 'scores/varm_vb6_calib.tsv').values()))[-9]); print(f'BCUT {BCUT:.4f}')
cal_list = [l.split('\t')[0] for l in open(E + 'calib/list.tsv', encoding='utf-8')]
sc = ship(E + 'runtime/shipped_calib.jsonl'); bo = vb(E + 'scores/varm_vb6_calib.tsv')
A = {}; B = {}; SRC = {}
for i, src in enumerate(cal_list, 1):
    p = f'{E}calib/clips/{i:04d}_{os.path.basename(src)}'
    if p in sc and src in bo: A[src] = sc[p]; B[src] = bo[src]; SRC[src] = 'old950'
# vcal2: keyed by path relative to the vcal2 folder
bn = vb(E + 'scores/varm_vb6_vcal2.tsv', key=lambda c: c.split('/vcal2/')[1])
dropped = collections.Counter()
for s in ['lsvq', 'tiktok', 'epic', 'hmdb51', 'charades', 'ytugc', 'nextqa', 'konvid']:
    n = 0
    for l in open(f'{V}shipped_{s}.jsonl', encoding='utf-8'):
        r = json.loads(l); k = r['path'].split('/vcal2/')[1]; n += 1
        if r.get('logit') is None: dropped[s, 'shipped could not decode'] += 1; continue
        if s == 'epic' and r.get('duration_s', 0) < 2: dropped[s, 'under 2 s'] += 1; continue
        if k not in bn: dropped[s, 'no V-B6 frames'] += 1; continue
        A[k] = r['logit'] - THR; B[k] = bn[k]; SRC[k] = s
print('dropped', dict(dropped))
keys = list(A); a = np.array([A[k] for k in keys]); b = np.array([B[k] for k in keys])
sa, sb = float(a.std()), float(b.std()); fz = 0.5 * a / sa + 0.5 * b / sb
k_ship = int((a > 0).sum()); cut = float(np.sort(fz)[-1 - k_ship])
print(f'calibration clips {len(keys)}; shipped default flags {k_ship} ({100 * k_ship / len(keys):.2f}%); sa {sa:.4f} sb {sb:.4f}; cutoff {cut:.4f} ({int((fz > cut).sum())} above)')
for s in ['old950', 'lsvq', 'tiktok', 'epic', 'hmdb51', 'charades', 'ytugc', 'nextqa', 'konvid']:
    m = np.array([SRC[k] == s for k in keys]); print(f'  {s:9s} n {int(m.sum()):5d} shipped flags {int((a[m] > 0).sum()):3d} fused flags {int((fz[m] > cut).sum()):3d} V-B6 alone (>0) {int((b[m] > 0).sum()):3d}')
def fuse(x, y):
    return {k: 0.5 * x[k] / sa + 0.5 * y[k] / sb if k in x and k in y else (x[k] / sa if k in x else y[k] / sb) for k in set(x) | set(y)}
g = fuse(ship('/Volumes/veracity-data/downloads/genvideo/scores/tintype-v0.3.0-cpu.jsonl'), vb(E + 'scores/varm_vb6_genvideo.tsv'))
def sub(p):
    q = p.split('/GenVideo-Val/')[1].split('/'); return 'Real' if q[0] == 'Real' else q[1]
by = collections.defaultdict(list)
for k, v in g.items(): by[sub(k)].append(v)
real = np.array(by['Real']); rf = int((real > cut).sum()); print('GenVideo authentic', len(real), 'flagged', rf)
R = []; F = []; AP = []
for s in ['Sora', 'MorphStudio', 'Gen2', 'HotShot', 'Lavie', 'Show_1', 'MoonValley', 'Crafter', 'ModelScope', 'WildScrape']:
    f = np.array(by[s]); tp = int((f > cut).sum()); rec = tp / len(f); pr = tp / (tp + rf); f1 = 2 * pr * rec / (pr + rec)
    ap = average_precision_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real]); R.append(rec); F.append(f1); AP.append(ap)
    print(f'{s:12s} n {len(f):5d} found {tp:5d} R {rec:.4f} F1 {f1:.4f} AP {ap:.4f}')
tp_all = sum(int((np.array(by[s]) > cut).sum()) for s in by if s != 'Real'); n_all = sum(len(by[s]) for s in by if s != 'Real')
print(f'GenVideo average recall {np.mean(R):.4f} F1 {np.mean(F):.4f} AP {np.mean(AP):.4f}; overall precision {tp_all / (tp_all + rf):.4f} recall {tp_all / n_all:.4f}')
c = fuse(ship(E + 'confirm4-comgenvid/shipped.jsonl'), vb(E + 'scores/varm_vb6_confirm4-comgenvid.tsv'))
print('ComGenVid', sorted(collections.Counter((k.split('/videos/')[1].rsplit('/', 1)[0], v > cut) for k, v in c.items()).items()))
