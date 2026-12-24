"""Bars of PROTOCOL-V4.md: shipped binary logit fused with V-B4 clip score."""
import collections, json, os
import numpy as np
from sklearn.metrics import average_precision_score
E = '/Volumes/veracity-data/data/varm-eval/'
THR, BCUT = 1.6208, 4.8872
def vb(p):
    g = collections.defaultdict(list)
    for l in open(E + 'scores/' + p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4]))
    return {c: float(np.mean(v)) - BCUT for c, v in g.items()}
def ship(p):
    return {r['path']: r['logit'] - THR for r in map(json.loads, open(p, encoding='utf-8')) if r.get('logit') is not None}
# calibration: binary clip i is "<i:04d>_<basename>" of row i (1-based) of calib/list.tsv
cal_list = [l.split('\t')[0] for l in open(E + 'calib/list.tsv', encoding='utf-8')]
sc = ship(E + 'runtime/shipped_calib.jsonl'); bc = vb('varm_vb4_calib.tsv')
a_cal = {}
for i, src in enumerate(cal_list, 1):
    p = f'{E}calib/clips/{i:04d}_{os.path.basename(src)}'
    if p in sc: a_cal[src] = sc[p]
print('calibration clips', len(cal_list), 'with shipped logit', len(a_cal), 'with V-B4 score', len(bc))
sa = float(np.std(list(a_cal.values()))); sb = float(np.std(list(bc.values()))); print(f'sa {sa:.4f} sb {sb:.4f}')
def fuse(a, b):
    out = {}
    for k in set(a) | set(b):
        out[k] = 0.5 * a[k] / sa + 0.5 * b[k] / sb if k in a and k in b else (a[k] / sa if k in a else b[k] / sb)
    return out
fc = np.sort(list(fuse(a_cal, bc).values())); cut = float(fc[-9]); print(f'cutoff {cut:.4f} ({int((fc > cut).sum())} of {len(fc)} above)')
g = fuse(ship('/Volumes/veracity-data/downloads/genvideo/scores/tintype-v0.3.0-cpu.jsonl'), vb('varm_vb4_genvideo.tsv'))
def sub(p):
    q = p.split('/GenVideo-Val/')[1].split('/'); return 'Real' if q[0] == 'Real' else q[1]
by = collections.defaultdict(list)
for k, v in g.items(): by[sub(k)].append(v)
real = np.array(by['Real']); rf = int((real > cut).sum()); print('GenVideo authentic', len(real), 'flagged', rf)
R = []; F = []; A = []
for s in ['Sora', 'MorphStudio', 'Gen2', 'HotShot', 'Lavie', 'Show_1', 'MoonValley', 'Crafter', 'ModelScope', 'WildScrape']:
    f = np.array(by[s]); tp = int((f > cut).sum()); rec = tp / len(f); pr = tp / (tp + rf); f1 = 2 * pr * rec / (pr + rec)
    ap = average_precision_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real]); R.append(rec); F.append(f1); A.append(ap)
    print(f'{s:12s} n {len(f):5d} found {tp:5d} R {rec:.4f} F1 {f1:.4f} AP {ap:.4f}')
print(f'GenVideo average recall {np.mean(R):.4f} F1 {np.mean(F):.4f} AP {np.mean(A):.4f}')
c = fuse(ship(E + 'confirm4-comgenvid/shipped.jsonl'), vb('varm_vb4_confirm4-comgenvid.tsv'))
print('ComGenVid', sorted(collections.Counter((k.split('/videos/')[1].rsplit('/', 1)[0], v > cut) for k, v in c.items()).items()))
