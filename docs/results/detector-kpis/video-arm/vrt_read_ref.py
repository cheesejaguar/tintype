"""Video Reality Test: one reference detector row, same arms and lines as vrt_read.py (PROTOCOL-VRT.md addendum).
python vrt_read_ref.py <vrt_cliplist.tsv> <predictions.csv> <row name>
predictions.csv has a header with path, prob_fake and pred columns. Score = prob_fake, flag = pred (1 = generated)."""
import collections, csv, sys
import numpy as np
from scipy.stats import rankdata
lst, pred, name = sys.argv[1], sys.argv[2], sys.argv[3]
def key(p):
    p = p.replace('\\', '/')
    for root in ('video-reality-test/', '/vrt/'):
        if root in p: return p.split(root)[-1]
    return p
rows = list(csv.DictReader(open(lst, encoding='utf-8'), delimiter='\t'))
P = {key(r['path']): r for r in csv.DictReader(open(pred, encoding='utf-8'))}
K = [key(r['path']) for r in rows]
miss = [k for k in K if k not in P or P[k].get('prob_fake') in (None, '')]
print('clips', len(rows), '| prediction rows', len(P), '| clips with no prediction', len(miss), '| prediction rows not in the clip list', len(set(P) - set(K)))
if miss: print('first missing:', miss[:5])
S = {k: (float(P[k]['prob_fake']) if k not in miss else -1.0) for k in K}
F = {k: (k not in miss and str(P[k]['pred']).strip() in ('1', '1.0', 'True', 'true', 'fake')) for k in K}
def auc(pos, neg):
    r = rankdata(np.r_[pos, neg]); return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
IMG = {'i2v', 'it2v', 't2i2v'}
arms = sorted({(r['difficulty'], r['generator'], r['mode'], r['sora2_watermark']) for r in rows if r['label'] == '1'})
print(f'\n== {name} ==')
reals = {d: [key(r['path']) for r in rows if r['label'] == '0' and r['difficulty'] == d] for d in ('hard', 'easy')}; allreal = reals['hard'] + reals['easy']
for d in ('hard', 'easy'): print(f'real {d}: {len(reals[d])} clips, flagged {sum(F[k] for k in reals[d])}')
groups = collections.defaultdict(list)
for d, G, m, w in arms:
    fk = [key(r['path']) for r in rows if r['label'] == '1' and (r['difficulty'], r['generator'], r['mode'], r['sora2_watermark']) == (d, G, m, w)]; rl = reals[d]
    R = np.mean([F[k] for k in fk]); FP = np.mean([F[k] for k in rl]); A = auc([S[k] for k in fk], [S[k] for k in rl]); BA = (R + 1 - FP) / 2
    grp = 'image-conditioned' if m in IMG else ('text-only' if m == 't2v' else 'unstated'); groups[d, grp].append((A, R, BA))
    print(f'{d:4s} {G:13s} {m:7s} {w:8s} n {len(fk):4d} found {int(sum(F[k] for k in fk)):4d} ({100 * R:5.1f}%) AUROC {A:.4f} balanced accuracy {100 * BA:5.1f}')
for (d, grp), v in sorted(groups.items()):
    v = np.array(v); print(f'MEAN {d} {grp}: arms {len(v)} AUROC {v[:, 0].mean():.4f} found {100 * v[:, 1].mean():.1f}% balanced accuracy {100 * v[:, 2].mean():.1f}')
v = np.array([x for vv in groups.values() for x in vv]); print(f'MEAN over all {len(v)} arms: AUROC {v[:, 0].mean():.4f} found {100 * v[:, 1].mean():.1f}% balanced accuracy {100 * v[:, 2].mean():.1f}')
fk = [key(r['path']) for r in rows if r['label'] == '1']; tp = sum(F[k] for k in fk); fp = sum(F[k] for k in allreal)
print(f'POOLED: generated {len(fk)} found {tp} ({100 * tp / len(fk):.1f}%), real {len(allreal)} flagged {fp} ({100 * fp / len(allreal):.1f}%), precision {100 * tp / max(1, tp + fp):.1f}%, AUROC {auc([S[k] for k in fk], [S[k] for k in allreal]):.4f}')
