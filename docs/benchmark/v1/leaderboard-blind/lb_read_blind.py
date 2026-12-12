#!/usr/bin/env python3
"""Leaderboard runs: the registered read of TPB v1 blind (PROTOCOL.md, ADDENDUM-1), with the open read's own code.

  lb_read_blind.py check      the four published blind rows from their archived scores; nothing new is read
  lb_read_blind.py            the check, coverage, RESULT-raw.txt and result.json, then blind minus open in RESULT-diff.txt
"""
import csv, gzip, importlib.util, json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('lb_read', HERE + '/../leaderboard-open/lb_read.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
OPEN = dict(rows=R.rows, pos=R.pos, neg=R.neg, runs=R.RUNS)
tsv = lambda p: list(csv.DictReader(gzip.open(p, 'rt', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))
R.rows = tsv(HERE + '/../blind.tsv.gz')
R.y = np.array([int(r['label']) for r in R.rows])
R.pos, R.neg = np.flatnonzero(R.y == 1), np.flatnonzero(R.y == 0)
R.RUNS, R.HERE = os.path.expanduser('~/Code/veracity-scratch/runs/leaderboard-blind/'), HERE
COL = dict(tintype='Tintype v0.4.0', commfor='Community Forensics', gpttrace='GPTTrace', swinv2='SwinV2')


def check():
    S = {r['path']: r for r in tsv(HERE + '/../blind-scores.tsv.gz')}
    want = next(c for c in R.PUBLISHED['cohorts'] if c['id'] == 'blind')['runs'][0]
    ok = len(R.pos) == want['positive'] and len(R.neg) == want['negative'] and set(S) == {r['path'] for r in R.rows}
    for d, c in COL.items():
        s = np.array([float(S[r['path']][c]) if S[r['path']][c] not in ('', 'nan') else 0.0 for r in R.rows])
        m, w = R.point(s[R.pos], s[R.neg]), want['scores'][d]
        same = m['tp'] == w['tp'] and m['fp'] == w['fp'] and abs(m['recall_at_1pct_fpr'] - w['recallAt1']) < 0.006
        print(f"published blind row {d:9} tp {m['tp']} fp {m['fp']} R@1% {m['recall_at_1pct_fpr']:.2f}: {'reproduced' if same else 'DIFFERS ' + str(w)}")
        ok &= same
    return ok


def scores(rows, runs, d):
    by = {r['name']: r.get('score', 0.0) for r in map(json.loads, open(runs + d + '.jsonl', encoding='utf-8'))}
    return np.array([by[r['sha256'] + '.' + r['path'].rsplit('.', 1)[-1].lower()] for r in rows])


def counts_draws(pos, neg, seed):
    rng, P, N = random.Random(seed), list(range(len(pos))), list(range(len(neg)))
    return [(np.array([rng.choice(P) for _ in P]), np.array([rng.choice(N) for _ in N])) for _ in range(R.DRAWS)]


def diff():
    """tpb.py diff's method: independent draws of each split, seeds SEED and SEED + 1, for the three registered measures."""
    Db, Do = counts_draws(R.pos, R.neg, R.SEED), counts_draws(OPEN['pos'], OPEN['neg'], R.SEED + 1)
    out, lines = {}, ['Blind minus open, percentage points, 95% interval (unpaired bootstrap); a description, no pass mark']

    def m(p, n):
        tp, fp = int(p.sum()), int(n.sum())
        return dict(precision=100 * tp / (tp + fp) if tp + fp else math.nan, recall=100 * tp / len(p), fpr=100 * fp / len(n))
    for d in R.ALL:
        b, o = scores(R.rows, R.RUNS, d) > 0.5, scores(OPEN['rows'], OPEN['runs'], d) > 0.5
        bp, bn, op, on = b[R.pos], b[R.neg], o[OPEN['pos']], o[OPEN['neg']]
        x, y = m(bp, bn), m(op, on)
        B = [m(bp[i], bn[j]) for i, j in Db]; O = [m(op[i], on[j]) for i, j in Do]
        out[d] = {}
        for k in x:
            v = sorted(p[k] - q[k] for p, q in zip(B, O) if not math.isnan(p[k] - q[k]))
            out[d][k] = dict(blind=x[k], open=y[k], diff=x[k] - y[k], ci=[v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]])
        lines.append(f'{d:10} ' + '  '.join(f"{k} {v['diff']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}]" for k, v in out[d].items()))
    print('\n'.join(lines))
    open(HERE + '/RESULT-diff.txt', 'w').write('\n'.join(lines) + '\n')
    json.dump(out, open(HERE + '/diff.json', 'w'), indent=1)


R.check = check
if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        sys.exit(0 if check() else 1)
    R.main(R.ALL)
    p = HERE + '/RESULT-raw.txt'
    t = open(p).read()
    open(p, 'w').write(t.replace('TPB v1 open:', 'TPB v1 blind:', 1))
    diff()
