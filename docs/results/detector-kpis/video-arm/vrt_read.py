"""Blind Video Reality Test read (PROTOCOL-VRT.md, with the rules added from the release).
python vrt_read.py <vrt_cliplist.tsv> <shipped_v040.jsonl> <shipped_v030_cpu.jsonl> <vb6 frame scores tsv> <vm11 scores tsv>
Each hard arm against the 100 hard real clips, each easy arm against the 48 easy ones, pooled against all 148."""
import collections, csv, json, os, sys
import numpy as np
from scipy.stats import rankdata
lst, f40, f30, fb, fm = sys.argv[1:6]
THR, BCUT, CCUT, SA, SB, SC, CUT = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643, -0.5154
key = lambda p: p.replace('\\', '/').split('video-reality-test/')[-1]
rows = list(csv.DictReader(open(lst, encoding='utf-8'), delimiter='\t'))
s40 = {key(r['path']): r for r in map(json.loads, open(f40, encoding='utf-8'))}
a = {key(r['path']): r['logit'] - THR for r in map(json.loads, open(f30, encoding='utf-8')) if r.get('logit') is not None}
g = collections.defaultdict(list)
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
def fused(k): t = [d[k] / s for d, s in ((a, SA), (b, SB), (c, SC)) if k in d]; return float(np.mean(t)) if t else None
K = [key(r['path']) for r in rows]
print('clips', len(rows), '| missing: shipped v0.4.0 logit', sum(s40.get(k, {}).get('logit') is None for k in K), 'v0.3.0 logit', sum(k not in a for k in K), 'V-B6', sum(k not in b for k in K), 'V-M11', sum(k not in c for k in K))
systems = {'Shipped v0.4.0, built-in decision': (lambda k: s40[k]['logit'] if s40.get(k, {}).get('logit') is not None else None, lambda k: s40.get(k, {}).get('verdict') == 'ai-generated'),
           'V11 candidate (shipped v0.3.0 logit + V-B6 + V-M11), registered cutoff': (fused, lambda k: fused(k) is not None and fused(k) > CUT)}
print('shipped v0.4.0 verdicts:', dict(collections.Counter(r.get('verdict') for r in s40.values())))
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
IMG = {'i2v', 'it2v', 't2i2v'}
arms = sorted({(r['difficulty'], r['generator'], r['mode'], r['sora2_watermark']) for r in rows if r['label'] == '1'})
for name, (score, flag) in systems.items():
    print(f'\n== {name} ==')
    S = {k: (score(k) if score(k) is not None else -1e9) for k in K}; F = {k: bool(flag(k)) for k in K}
    reals = {d: [key(r['path']) for r in rows if r['label'] == '0' and r['difficulty'] == d] for d in ('hard', 'easy')}; allreal = reals['hard'] + reals['easy']
    for d in ('hard', 'easy'): print(f'real {d}: {len(reals[d])} clips, flagged {sum(F[k] for k in reals[d])}')
    groups = collections.defaultdict(list)
    for d, G, m, w in arms:
        fk = [key(r['path']) for r in rows if r['label'] == '1' and (r['difficulty'], r['generator'], r['mode'], r['sora2_watermark']) == (d, G, m, w)]; rl = reals[d]
        R = np.mean([F[k] for k in fk]); FP = np.mean([F[k] for k in rl]); A = auc([S[k] for k in fk], [S[k] for k in rl]); BA = (R + 1 - FP) / 2
        grp = 'image-conditioned' if m in IMG else ('text-only' if m == 't2v' else 'unstated'); groups[d, grp].append((A, R, BA))
        print(f'{d:4s} {G:13s} {m:7s} {w:8s} n {len(fk):4d} found {int(sum(F[k] for k in fk)):4d} ({100 * R:5.1f}%) AUROC {A:.4f} balanced accuracy {100 * BA:5.1f}')
    for (d, grp), v in sorted(groups.items()): v = np.array(v); print(f'MEAN {d} {grp}: arms {len(v)} AUROC {v[:, 0].mean():.4f} found {100 * v[:, 1].mean():.1f}% balanced accuracy {100 * v[:, 2].mean():.1f}')
    v = np.array([x for vv in groups.values() for x in vv]); print(f'MEAN over all {len(v)} arms: AUROC {v[:, 0].mean():.4f} found {100 * v[:, 1].mean():.1f}% balanced accuracy {100 * v[:, 2].mean():.1f}')
    fk = [key(r['path']) for r in rows if r['label'] == '1']; tp = sum(F[k] for k in fk); fp = sum(F[k] for k in allreal)
    print(f'POOLED: generated {len(fk)} found {tp} ({100 * tp / len(fk):.1f}%), real {len(allreal)} flagged {fp} ({100 * fp / len(allreal):.1f}%), precision {100 * tp / max(1, tp + fp):.1f}%, AUROC {auc([S[k] for k in fk], [S[k] for k in allreal]):.4f}')
