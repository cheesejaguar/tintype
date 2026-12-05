"""Development bars for a video arm from frame scores (score_frames.py output).

  python arm_metrics.py <calib.tsv> <genvideo.tsv> <comgenvid.tsv>
Clip score = mean frame logit. Cutoff = the value 0.5% of the calibration authentic clips exceed.
"""
import collections, sys
import numpy as np
from sklearn.metrics import average_precision_score
def clips(p):
    g = collections.defaultdict(list); meta = {}
    for l in open(p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[f[3]].append(float(f[4])); meta[f[3]] = (int(f[1]), f[2])
    return [(c, meta[c][0], meta[c][1], float(np.mean(v))) for c, v in g.items()]
cal = np.sort([s for _, _, _, s in clips(sys.argv[1])])
cut = float(cal[min(len(cal) - 1, int(np.ceil(len(cal) * 0.995)))]) if len(cal) else 0.0
k = int(np.floor(len(cal) * 0.005)); cut = float(cal[len(cal) - 1 - k]) if k < len(cal) else cut   # exactly k clips above
print(f'calibration clips {len(cal)}, cutoff {cut:.4f} ({int((cal > cut).sum())} above)')
gv = clips(sys.argv[2]); real = np.array([s for _, y, _, s in gv if y == 0]); print('GenVideo authentic clips', len(real), 'flagged', int((real > cut).sum()))
subs = ['Sora', 'MorphStudio', 'Gen2', 'HotShot', 'Lavie', 'Show_1', 'MoonValley', 'Crafter', 'ModelScope', 'WildScrape']; R = []; A = []
for sname in subs:
    f = np.array([s for _, y, sub, s in gv if sub == sname])
    ap = average_precision_score(np.r_[np.ones(len(f)), np.zeros(len(real))], np.r_[f, real]); R.append((f > cut).mean()); A.append(ap)
    print(f'{sname:12s} n {len(f):5d} found {int((f > cut).sum()):5d} R {R[-1]:.4f} AP {ap:.4f}')
print(f'GenVideo average recall {np.mean(R):.4f} average AP {np.mean(A):.4f}')
cg = clips(sys.argv[3]); c = collections.Counter((sub, s > cut) for _, _, sub, s in cg)
print('ComGenVid', sorted(c.items()))
