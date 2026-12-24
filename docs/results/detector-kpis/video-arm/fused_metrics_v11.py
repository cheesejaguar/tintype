"""Bars of PROTOCOL-V11.md: shipped + V-B6 + V-M11, equal thirds of standardised terms; cutoffs refitted mechanically on the calibration clips."""
import collections, json, os
import numpy as np
from sklearn.metrics import average_precision_score
E = '/Volumes/veracity-data/data/varm-eval/'; V = '/Volumes/veracity-data/downloads/vcal2/'
THR, BCUT = 1.6208, 4.9235
def vb(p, key=lambda c: c):
    g = collections.defaultdict(list)
    for l in open(p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
    return {c: float(np.mean(v)) - BCUT for c, v in g.items()}
def vm(p, key=lambda c: c): return {key(f[0]): (float(f[1]) + float(f[2])) / 2 for f in (l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8'))}
def ship(p): return {r['path']: r['logit'] - THR for r in map(json.loads, open(p, encoding='utf-8')) if r.get('logit') is not None}
mc = vm(E + 'scores/varm_vm11_calib.tsv'); CCUT = float(np.sort(list(mc.values()))[-9]); print(f'CCUT {CCUT:.4f} ({sum(v > CCUT for v in mc.values())} of {len(mc)} old calibration clips above)')
cal_list = [l.split('\t')[0] for l in open(E + 'calib/list.tsv', encoding='utf-8')]
sc = ship(E + 'runtime/shipped_calib.jsonl'); bo = vb(E + 'scores/varm_vb6_calib.tsv')
A = {}; B = {}; C = {}; SRC = {}
for i, src in enumerate(cal_list, 1):
    p = f'{E}calib/clips/{i:04d}_{os.path.basename(src)}'
    if p in sc and src in bo and src in mc: A[src] = sc[p]; B[src] = bo[src]; C[src] = mc[src] - CCUT; SRC[src] = 'old950'
k2 = lambda c: c.split('/vcal2/')[1]
bn = vb(E + 'scores/varm_vb6_vcal2.tsv', key=k2); mn = vm(E + 'scores/varm_vm11_vcal2.tsv', key=k2); dropped = collections.Counter()
for s in ['lsvq', 'tiktok', 'epic', 'hmdb51', 'charades', 'ytugc', 'nextqa', 'konvid']:
    for l in open(f'{V}shipped_{s}.jsonl', encoding='utf-8'):
        r = json.loads(l); k = k2(r['path'])
        if r.get('logit') is None: dropped[s, 'shipped could not decode'] += 1; continue
        if s == 'epic' and r.get('duration_s', 0) < 2: dropped[s, 'under 2 s'] += 1; continue
        if k not in bn or k not in mn: dropped[s, 'no V-B6 or V-M11 score'] += 1; continue
        A[k] = r['logit'] - THR; B[k] = bn[k]; C[k] = mn[k] - CCUT; SRC[k] = s
print('dropped', dict(dropped))
keys = list(A); a = np.array([A[k] for k in keys]); b = np.array([B[k] for k in keys]); c = np.array([C[k] for k in keys])
sa, sb, sc_ = float(a.std()), float(b.std()), float(c.std()); fz = (a / sa + b / sb + c / sc_) / 3
k_ship = int((a > 0).sum()); cut = float(np.sort(fz)[-1 - k_ship])
print(f'calibration clips {len(keys)}; shipped default flags {k_ship}; sa {sa:.4f} sb {sb:.4f} sc {sc_:.4f}; cutoff {cut:.4f} ({int((fz > cut).sum())} above)')
for s in ['old950', 'lsvq', 'tiktok', 'epic', 'hmdb51', 'charades', 'ytugc', 'nextqa', 'konvid']:
    m = np.array([SRC[k] == s for k in keys]); print(f'  {s:9s} n {int(m.sum()):5d} shipped flags {int((a[m] > 0).sum()):3d} fused flags {int((fz[m] > cut).sum()):3d} V-M11 alone (>0) {int((c[m] > 0).sum()):3d}')
def fuse(x, y, z):
    out = {}
    for k in set(x) | set(y) | set(z):
        t = [d[k] / s for d, s in ((x, sa), (y, sb), (z, sc_)) if k in d]; out[k] = float(np.mean(t))
    return out
sub = lambda d: {k: v - CCUT for k, v in d.items()}
def genvideo(g, title):
    def gs(p):
        q = p.split('/GenVideo-Val/')[1].split('/'); return 'Real' if q[0] == 'Real' else q[1]
    by = collections.defaultdict(list)
    for k, v in g.items(): by[gs(k)].append(v)
    return by
g = fuse(ship('/Volumes/veracity-data/downloads/genvideo/scores/tintype-v0.3.0-cpu.jsonl'), vb(E + 'scores/varm_vb6_genvideo.tsv'), sub(vm(E + 'scores/varm_vm11_genvideo.tsv')))
by = genvideo(g, 'fused'); real = np.array(by['Real']); rf = int((real > cut).sum()); print('GenVideo authentic', len(real), 'flagged', rf)
R = []; F = []; AP = []
for s in ['Sora', 'MorphStudio', 'Gen2', 'HotShot', 'Lavie', 'Show_1', 'MoonValley', 'Crafter', 'ModelScope', 'WildScrape']:
    f = np.array(by[s]); tp = int((f > cut).sum()); rec = tp / len(f); pr = tp / (tp + rf) if tp + rf else 0; f1 = 2 * pr * rec / (pr + rec) if pr + rec else 0
    ap = average_precision_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real]); R.append(rec); F.append(f1); AP.append(ap)
    print(f'{s:12s} n {len(f):5d} found {tp:5d} R {rec:.4f} F1 {f1:.4f} AP {ap:.4f}')
tp_all = sum(int((np.array(by[s]) > cut).sum()) for s in by if s != 'Real'); n_all = sum(len(by[s]) for s in by if s != 'Real')
print(f'GenVideo average recall {np.mean(R):.4f} F1 {np.mean(F):.4f} AP {np.mean(AP):.4f}; overall precision {tp_all / (tp_all + rf):.4f} recall {tp_all / n_all:.4f}')
cg = fuse(ship(E + 'confirm4-comgenvid/shipped.jsonl'), vb(E + 'scores/varm_vb6_confirm4-comgenvid.tsv'), sub(vm(E + 'scores/varm_vm11_comgenvid.tsv')))
print('ComGenVid', sorted(collections.Counter((k.split('/videos/')[1].rsplit('/', 1)[0], v > cut) for k, v in cg.items()).items()))
# V-M11 alone, for the record
m1 = sub(vm(E + 'scores/varm_vm11_genvideo.tsv')); by1 = genvideo(m1, 'alone'); r1 = np.array(by1['Real'])
print('V-M11 alone on GenVideo: authentic flagged', int((r1 > 0).sum()), 'of', len(r1), '; average AP', round(float(np.mean([average_precision_score(np.r_[np.ones(len(by1[s])), np.zeros(len(r1))], np.r_[by1[s], r1]) for s in by1 if s != 'Real'])), 4))
