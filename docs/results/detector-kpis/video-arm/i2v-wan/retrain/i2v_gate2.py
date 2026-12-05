"""PROTOCOL-I2V-WAN gates 2 and 3 (compression), read once. Clip score = mean frame logit (score_frames.py);
arm cutoff from its calibration scores exactly as arm_metrics.py; shipped v0.4.0 = `batch --json` verdict
(logit > threshold_logit), as in the pilot read.
  python i2v_gate2.py <arm name> <arm calib.tsv> <set>=<arm frames.tsv>,<shipped.jsonl> ...
Sets named wan* are Wan blind (label 1, clustered bootstrap by source photo); pex* are Pexels blind (label 0).
"""
import collections, json, os, sys
import numpy as np
def clips(p):
    g = collections.defaultdict(list)
    for l in open(p, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); g[os.path.basename(f[3].replace('\\', '/'))].append(float(f[4]))
    return {c: float(np.mean(v)) for c, v in g.items()}
def cutoff(p):
    cal = np.sort(list(clips(p).values())); k = int(np.floor(len(cal) * 0.005)); return float(cal[len(cal) - 1 - k]), len(cal)
def shipped(p):
    out = {}
    for l in open(p):
        if l.strip():
            r = json.loads(l); out[os.path.basename(r['path'])] = r['logit'] > r['threshold_logit']
    return out
name, cal = sys.argv[1], sys.argv[2]
cut, ncal = cutoff(cal); print(f'{name}: calibration clips {ncal}, cutoff {cut:.4f}')
rng = np.random.default_rng(20261205)
for a in sys.argv[3:]:
    s, files = a.split('=', 1); fr, sj = files.split(',')
    A = clips(fr); S = shipped(sj); keys = sorted(set(A) & set(S))
    miss_a, miss_s = len(set(S) - set(A)), len(set(A) - set(S))
    xa = np.array([A[k] > cut for k in keys], float); xs = np.array([S[k] for k in keys], float)
    if s.startswith('wan'):
        photo = np.array([k.split('_')[1].split('.')[0] for k in keys]); ph = np.unique(photo); idx = {p: np.where(photo == p)[0] for p in ph}
        d = []
        for _ in range(2000):
            b = np.concatenate([idx[p] for p in rng.choice(ph, len(ph))]); d.append((xa[b].mean() - xs[b].mean()) * 100)
        lo, hi = np.percentile(d, [2.5, 97.5]); diff = (xa.mean() - xs.mean()) * 100
        print(f'{s}: n {len(keys)} clips of {len(ph)} photos (missing: arm {miss_a}, shipped {miss_s}) | recall arm {xa.mean()*100:.2f} shipped {xs.mean()*100:.2f} '
              f'| difference {diff:+.2f} points [95% photo-clustered bootstrap {lo:+.2f}, {hi:+.2f}] | bar >= +15: {"PASS" if diff >= 15 else "FAIL"}')
    else:
        fa, fs = xa.mean() * 100, xs.mean() * 100
        print(f'{s}: n {len(keys)} real clips (missing: arm {miss_a}, shipped {miss_s}) | real flagged arm {fa:.2f}% ({int(xa.sum())}) shipped {fs:.2f}% ({int(xs.sum())}) '
              f'| bar arm <= shipped + 0.5: {"PASS" if fa <= fs + 0.5 else "FAIL"}')
