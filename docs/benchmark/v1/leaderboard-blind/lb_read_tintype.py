#!/usr/bin/env python3
"""Leaderboard: Tintype v0.6.0's rows (ADDENDUM-2), with the open read's own code.

  lb_read_tintype.py open     the open row, from the committed v060-open.jsonl.gz; scores nothing
  lb_read_tintype.py check    the published v0.4.0 blind row, from its archived scores
  lb_read_tintype.py blind    the one blind read: tintype-v060.jsonl of the run, against v0.4.0's archived scores
"""
import collections, csv, gzip, importlib.util, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def mod(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def measure(R, s, D):
    m, b = R.point(s[R.pos], s[R.neg]), [R.point(s[R.pos][i], s[R.neg][j]) for i, j in D]
    for k in R.KEYS:
        v = sorted(x[k] for x in b)
        m[k + '_ci'] = [v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]]
    sets = np.array([r['set'] for r in R.rows])
    y = R.y
    m['per_set'] = {t: dict(generated=int(((sets == t) & (y == 1)).sum()), real=int(((sets == t) & (y == 0)).sum()),
                            tp=int(((sets == t) & (y == 1) & (s > 0.5)).sum()), fp=int(((sets == t) & (y == 0) & (s > 0.5)).sum())) for t in sorted(set(sets))}
    return m, b


def line(name, m):
    c = lambda k, q=2: f"{m[k]:.{q}f} [{m[k + '_ci'][0]:.{q}f}, {m[k + '_ci'][1]:.{q}f}]"
    return (f"{name:16} F1 {c('f1')}  P {c('precision')}  R {c('recall')}  real flagged {c('fpr')}  R@1% {c('recall_at_1pct_fpr')}  "
            f"AUROC {c('auroc', 4)}  TP {m['tp']} FP {m['fp']} FN {m['fn']} TN {m['tn']}")


def rows_of(f):
    return [json.loads(l) for l in f if l.startswith('{')]


what = sys.argv[1]
if what == 'open':
    R = mod('lb_read', HERE + '/../leaderboard-open/lb_read.py')
    got = rows_of(gzip.open(HERE + '/../tpb-strict-claim/scores/v060-open.jsonl.gz', 'rt'))
    by = {r['path'].split('data/fresh10/', 1)[1]: r for r in got}
    assert len(by) == len(got) == len(R.rows) and set(by) == {r['path'] for r in R.rows}
    s = np.array([by[r['path']].get('score', 0.0) for r in R.rows])
    m, _ = measure(R, s, R.draws())
    print('errors', sum('score' not in r for r in got)); print(line('v0.6.0 open', m))
    json.dump(m, open(HERE + '/tintype-v060-open.json', 'w'), indent=1)
else:
    B = mod('lb_read_blind', HERE + '/lb_read_blind.py')
    R = B.R
    if not R.check():
        sys.exit('the published blind rows do not reproduce: stopped')
    if what == 'check':
        sys.exit(0)
    got = rows_of(open(R.RUNS + 'tintype-v060.jsonl', encoding='utf-8'))
    by = {os.path.basename(r['path']): r for r in got}
    names = [r['sha256'] + '.' + r['path'].rsplit('.', 1)[-1].lower() for r in R.rows]
    if len(by) != len(got) or set(by) != set(names):
        sys.exit(f'{len(got)} rows, {len(by)} names, {len(set(names) - set(by))} missing: stopped before reading')
    assert all(('score' in r) != ('error' in r) and r.get('profile', 'default') == 'default' for r in got)
    s = np.array([by[n].get('score', 0.0) for n in names])
    old = {r['path']: r for r in B.tsv(HERE + '/../blind-scores.tsv.gz')}
    o = np.array([float(old[r['path']]['Tintype v0.4.0']) for r in R.rows])
    D = R.draws()
    (m, b), (n, c) = measure(R, s, D), measure(R, o, D)
    d = {}
    for k in R.KEYS:
        v = sorted(x[k] - z[k] for x, z in zip(b, c))
        d[k] = dict(diff=m[k] - n[k], ci=[v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]])
    bad = [names.index(os.path.basename(r['path'])) for r in got if 'error' in r]
    out = [f'TPB v1 blind: {len(R.rows)} files, {len(R.pos)} generated, {len(R.neg)} real; {R.DRAWS} draws, seed {R.SEED}',
           f"v0.6.0 errors: {len(bad)} {[(R.rows[i]['path'], by[names[i]]['error'][:120]) for i in bad]}",
           line('v0.6.0 blind', m), line('v0.4.0 blind', n), 'v0.6.0 - v0.4.0, paired: ' +
           '  '.join(f"{k} {v['diff']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}]" for k, v in d.items())]
    print('\n'.join(out))
    open(HERE + '/RESULT-tintype-raw.txt', 'w').write('\n'.join(out) + '\n')
    json.dump(dict(v060=m, v040=n, paired=d, errors=len(bad)), open(HERE + '/tintype-v060-blind.json', 'w'), indent=1)
