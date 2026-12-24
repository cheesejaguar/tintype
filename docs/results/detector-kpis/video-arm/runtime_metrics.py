"""Bars of PROTOCOL-RUNTIME.md from `tintype batch --json` output.

  python runtime_metrics.py <shipped_calib.jsonl> <vs_calib.jsonl> <vs_genvideo.jsonl> <vs_comgenvid.jsonl>
Cutoff: the V-S logit that as many calibration clips exceed as the shipped
binary's default decision flags among them.
"""
import collections, json, sys
import numpy as np
from sklearn.metrics import average_precision_score
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8')]
sc, vc, gv, cg = (L(p) for p in sys.argv[1:5])
k = sum(r['verdict'] == 'ai-generated' for r in sc)
v = np.sort([r['logit'] for r in vc]); cut = float(v[-1 - k]) if k else float(v[-1])
print(f'calibration {len(sc)} clips, shipped default flags {k}; V-S cutoff {cut:.4f} ({int((v > cut).sum())} above)')
for name, rows in (('calib', vc), ('genvideo', gv), ('comgenvid', cg)):
    bad = sum((r['verdict'] == 'ai-generated') != (r['logit'] > r['threshold_logit']) for r in rows)
    print(name, 'rows', len(rows), 'verdict not following logit', bad, 'kinds', dict(collections.Counter(r['kind'] for r in rows)),
          'second opinion', sum(bool(r.get('second_opinion')) for r in rows))
def sub(p):
    q = p.split('/GenVideo-Val/')[1].split('/'); return 'Real' if q[0] == 'Real' else q[1]
g = collections.defaultdict(list)
for r in gv: g[sub(r['path'])].append(r['logit'])
real = np.array(g['Real']); rf = int((real > cut).sum()); print('GenVideo authentic', len(real), 'flagged', rf)
R = []; F = []; A = []
for s in ['Sora', 'MorphStudio', 'Gen2', 'HotShot', 'Lavie', 'Show_1', 'MoonValley', 'Crafter', 'ModelScope', 'WildScrape']:
    f = np.array(g[s]); tp = int((f > cut).sum()); rec = tp / len(f); pr = tp / (tp + rf) if tp + rf else 0
    f1 = 2 * pr * rec / (pr + rec) if pr + rec else 0
    ap = average_precision_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real]); R.append(rec); F.append(f1); A.append(ap)
    print(f'{s:12s} n {len(f):5d} found {tp:5d} R {rec:.4f} F1 {f1:.4f} AP {ap:.4f}')
print(f'GenVideo average recall {np.mean(R):.4f} F1 {np.mean(F):.4f} AP {np.mean(A):.4f}')
c = collections.Counter((r['path'].split('/videos/')[1].rsplit('/', 1)[0], r['logit'] > cut) for r in cg)
print('ComGenVid', sorted(c.items()))
