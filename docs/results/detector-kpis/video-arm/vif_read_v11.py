"""Third, non-blind ViF-Bench read (PROTOCOL-V11.md): shipped + V-B6 + V-M11 in equal thirds, plus V-M11 alone at its own cutoff."""
import collections, json, os
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
V = '/Volumes/veracity-data/downloads/vifbench/'
THR, BCUT, SA, SB, CCUT, SC, CUT = 1.6208, 4.9235, 1.4165, 3.6095, 7.5547, 4.7643, -0.5154
rows = {r['path']: r for r in map(json.loads, open(V + 'shipped.jsonl', encoding='utf-8'))}
g = collections.defaultdict(list)
for l in open('/Volumes/veracity-data/data/varm-eval/scores/varm_vb6_vif.tsv', encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4]))
vb = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
vm = {f[0]: (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open('/Volumes/veracity-data/data/varm-eval/scores/varm_vm11_vif.tsv', encoding='utf-8'))}
clips = [l.split('\t')[0] for l in open(V + 'list.tsv', encoding='utf-8')]
def gen(p): d = p.split('/')[-2]; return 'Real' if d == 'Real' else d
S = {}; F = {}; C = {}; miss = collections.Counter()
for p in clips:
    r = rows.get(p); a = (r['logit'] - THR) if r and r.get('logit') is not None else None; b = vb.get(p)
    if a is None: miss['no shipped logit'] += 1
    if b is None: miss['no V-B6 frames'] += 1
    S[p] = bool(r and r.get('verdict') == 'ai-generated')
    c = vm.get(p)
    if c is None: miss['no V-M11 score'] += 1
    t = [x / s for x, s in ((a, SA), (b, SB), (c, SC)) if x is not None]; fz = float(np.mean(t)) if t else None
    F[p] = fz; C[p] = fz is not None and fz > CUT
print('clips', len(clips), 'missing', dict(miss), 'frames judged by shipped', collections.Counter(r.get('frames') for r in rows.values()).most_common(4))
real = [p for p in clips if gen(p) == 'Real']; name = lambda p: os.path.basename(p)
rname = {name(p): p for p in real}
def src(n): return 'Kinetics-400' if n.count('_') >= 2 and n.rsplit('_', 2)[-1][:-4].isdigit() and n.rsplit('_', 2)[-2].isdigit() else ('HD-VILA' if n[:-4].rsplit('.', 1)[-1].isdigit() and '.' in n[:-4] else 'Panda-70M')
print('authentic', len(real), dict(collections.Counter(src(name(p)) for p in real)))
def table(flag, score, title, keep=lambda p: True):
    print(f'\n== {title} ==')
    acc = []; rec = []; f1s = []; out = []
    for G in sorted({gen(p) for p in clips} - {'Real'}):
        fk = [p for p in clips if gen(p) == G and keep(rname.get(name(p), p))]
        rl = [rname[name(p)] for p in fk if name(p) in rname and keep(rname[name(p)])] or [p for p in real if keep(p)]
        R = np.mean([flag[p] for p in fk]); FP = np.mean([flag[p] for p in rl]); A = (R + 1 - FP) / 2; P = R / (R + FP) if R + FP else 0; F1 = 2 * P * R / (P + R) if P + R else 0
        sc = [score(p) for p in fk + rl]; y = [1] * len(fk) + [0] * len(rl)
        au = roc_auc_score(y, sc); ap = average_precision_score(y, sc)
        acc.append(A); rec.append(R); f1s.append(F1)
        print(f'{G:26s} fake {len(fk):4d} found {int(sum(flag[p] for p in fk)):4d} real {len(rl):4d} flagged {int(sum(flag[p] for p in rl)):3d} acc {100 * A:6.2f} R {100 * R:6.2f} F1 {100 * F1:6.2f} AUROC {au:.4f} AP {ap:.4f}')
    rk = [p for p in real if keep(p)]; fk = [p for p in clips if gen(p) != 'Real' and keep(rname.get(name(p), p))]
    print(f'MEAN over generators: acc {100 * np.mean(acc):.2f} R {100 * np.mean(rec):.2f} F1 {100 * np.mean(f1s):.2f} | authentic flagged {int(sum(flag[p] for p in rk))} of {len(rk)} | pooled AUROC {roc_auc_score([1] * len(fk) + [0] * len(rk), [score(p) for p in fk + rk]):.4f} AP {average_precision_score([1] * len(fk) + [0] * len(rk), [score(p) for p in fk + rk]):.4f}')
sl = lambda p: rows[p]['logit'] if rows.get(p) and rows[p].get('logit') is not None else -1e9
fl = lambda p: F[p] if F[p] is not None else -1e9
table(S, sl, 'Shipped Tintype v0.3.0, default decision')
table(C, fl, 'Candidate (shipped + V-B6 + V-M11, PROTOCOL-V11)')
table({p: vm.get(p, -1e9) > 0 for p in clips}, lambda p: vm.get(p, -1e9), 'V-M11 alone, clip score above its own cutoff')
k = lambda p: src(name(p)) != 'Kinetics-400'
table(S, sl, 'Shipped, without Kinetics-400 pairs', k)
table(C, fl, 'Candidate, without Kinetics-400 pairs', k)
