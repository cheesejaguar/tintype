"""Diagnostic: what the benchmark-optimal cutoff of oracle_v11.py for the two video models (b, c) would flag on the calibration clips and GenVideo."""
import collections, json, os
import numpy as np
E = '/Volumes/veracity-data/data/varm-eval/'
BCUT, SB, CCUT, SC = 4.9235, 3.6095, 7.5547, 4.7643
def vb(p, key=lambda c: c):
    g = collections.defaultdict(list)
    for l in open(p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
    return {c: float(np.mean(v)) - BCUT for c, v in g.items()}
def vm(p, key=lambda c: c): return {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8'))}
def bc(b, c): return {k: (b[k] / SB + c[k] / SC) / 2 for k in b if k in c}
sets = {'old calibration 950': bc(vb(E + 'scores/varm_vb6_calib.tsv'), vm(E + 'scores/varm_vm11_calib.tsv')),
        'new calibration (all 11,611 scored)': bc(vb(E + 'scores/varm_vb6_vcal2.tsv'), vm(E + 'scores/varm_vm11_vcal2.tsv'))}
g = bc(vb(E + 'scores/varm_vb6_genvideo.tsv'), vm(E + 'scores/varm_vm11_genvideo.tsv'))
sets['GenVideo authentic'] = {k: v for k, v in g.items() if '/GenVideo-Val/Real/' in k}; sets['GenVideo generated'] = {k: v for k, v in g.items() if '/GenVideo-Val/Fake/' in k}
for cut in (-1.443, -1.0, -0.5):
    print(f'cutoff {cut}')
    for n, d in sets.items(): v = np.array(list(d.values())); print(f'  {n:38s} n {len(v):6d} above {int((v > cut).sum()):6d} ({100 * (v > cut).mean():.2f}%)')
