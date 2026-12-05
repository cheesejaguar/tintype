"""Diagnostic, not a result: the best mean accuracy any single cutoff could give on ViF-Bench for each score (cutoff chosen on the benchmark itself, so an upper bound only)."""
import collections, json, os
import numpy as np
V = '/Volumes/veracity-data/downloads/vifbench/'; S = '/Volumes/veracity-data/data/varm-eval/scores/'
THR, BCUT, SA, SB, CCUT, SC = 1.6208, 4.9235, 1.4165, 3.6095, 7.5547, 4.7643
a = {r['path']: r['logit'] - THR for r in map(json.loads, open(V + 'shipped.jsonl', encoding='utf-8')) if r.get('logit') is not None}
g = collections.defaultdict(list)
for l in open(S + 'varm_vb6_vif.tsv', encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {f[0]: (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(S + 'varm_vm11_vif.tsv', encoding='utf-8'))}
clips = [l.split('\t')[0] for l in open(V + 'list.tsv', encoding='utf-8')]; gen = lambda p: p.split('/')[-2]
real = [p for p in clips if gen(p) == 'Real']; rname = {os.path.basename(p): p for p in real}
def mean(p, ds): t = [d[p] / s for d, s in ds if p in d]; return float(np.mean(t)) if t else -1e9
scores = {'shipped': lambda p: a.get(p, -1e9), 'V-B6': lambda p: b.get(p, -1e9), 'V-M11': lambda p: c.get(p, -1e9),
          'fused V6 (a,b)': lambda p: mean(p, [(a, SA), (b, SB)]), 'fused V11 (a,b,c)': lambda p: mean(p, [(a, SA), (b, SB), (c, SC)]), 'b,c only': lambda p: mean(p, [(b, SB), (c, SC)])}
G = sorted({gen(p) for p in clips} - {'Real'})
for name, sc in scores.items():
    s = {p: sc(p) for p in clips}; best = (0, 0, 0)
    for cut in np.unique(np.round(list(s.values()), 3)):
        acc = []; f1 = []
        for q in G:
            fk = [p for p in clips if gen(p) == q]; rl = [rname[os.path.basename(p)] for p in fk if os.path.basename(p) in rname] or real
            R = np.mean([s[p] > cut for p in fk]); FP = np.mean([s[p] > cut for p in rl]); acc.append((R + 1 - FP) / 2); P = R / (R + FP) if R + FP else 0; f1.append(2 * P * R / (P + R) if P + R else 0)
        if np.mean(acc) > best[0]: best = (float(np.mean(acc)), float(np.mean(f1)), float(cut), int(sum(s[p] > cut for p in real)))
    print(f'{name:20s} best mean accuracy {100 * best[0]:.2f} (F1 {100 * best[1]:.2f}) at cutoff {best[2]:.3f}, authentic flagged {best[3]} of {len(real)}')
