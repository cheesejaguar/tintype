"""PILOT-I2V-SELFGEN read-out, once: share of the 60 clips flagged by shipped Tintype v0.4.0
(verdict from `batch --json`: logit > threshold_logit), Wilson 95% CI, plus generation time."""
import json, math, re, sys

rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
n = len(rows)
k = sum(1 for r in rows if r['logit'] > r['threshold_logit'])
z = 1.96; p = k / n
c = (p + z * z / (2 * n)) / (1 + z * z / n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
print(f'clips scored {n}; flagged {k} = {100*p:.1f}% [Wilson 95% {100*(c-h):.1f}, {100*(c+h):.1f}]')
print('verdicts:', {v: sum(1 for r in rows if r['verdict'] == v) for v in sorted({r['verdict'] for r in rows})})
print('incomplete:', sum(1 for r in rows if not r.get('complete', True)),
      '| frames analysed median:', sorted(r['frames'] for r in rows)[n // 2])
if len(sys.argv) > 2:
    t = [float(m.group(1)) for m in re.finditer(r'^\d{3} \d+x\d+ ([\d.]+)s', open(sys.argv[2]).read(), re.M)]
    if t:
        t.sort()
        print(f'generation time per clip: median {t[len(t)//2]:.0f} s, min {t[0]:.0f}, max {t[-1]:.0f} (n {len(t)})')
p_ = 100 * p
print('reading:', 'under ~50%: reproduces the gap -> register a training protocol' if p_ < 50 else
      'over ~80%: not a useful training source' if p_ > 80 else 'in between: decide with the main session')
