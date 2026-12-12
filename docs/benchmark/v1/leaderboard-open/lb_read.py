#!/usr/bin/env python3
"""Leaderboard runs: the registered read of TPB v1 open (PROTOCOL.md). Needs numpy (envs/tpbv2).

  lb_read.py check            the published rows from their archived scores, through this code; nothing new is read
  lb_read.py [DETECTOR ...]   the check, coverage, then RESULT-raw.txt and result.json for the detectors named (default: all run)
"""
import collections, csv, gzip, json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(HERE + '/../../../..')
RUNS = os.path.expanduser('~/Code/veracity-scratch/runs/leaderboard-open/')
ALL = ['smaug', 'spai', 'detectra', 'bsf', 'resnet50', 'npr', 'dffreq', 'freqnet', 'fatformer', 'rine', 'univfd', 'clip', 'dmimage', 'raiw']
SEED, DRAWS = 20261125, 2000                # scripts/benchmark/tpb.py's
PUBLISHED = json.load(open(ROOT + '/site/leaderboard.json'))

rows = list(csv.DictReader(gzip.open(HERE + '/../open.tsv.gz', 'rt', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))
y = np.array([int(r['label']) for r in rows])
pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)


def point(p, n):
    """Counts and ranking measures for generated scores p and real scores n, by tpb.py's definitions."""
    tp, fp = int((p > 0.5).sum()), int((n > 0.5).sum())
    s = np.sort(n)
    t = s[::-1][int(0.01 * len(s))]
    auc = (np.searchsorted(s, p, 'left') + np.searchsorted(s, p, 'right')).sum() / (2 * len(p) * len(n))
    return dict(tp=tp, fp=fp, fn=len(p) - tp, tn=len(n) - fp, precision=100 * tp / (tp + fp) if tp + fp else math.nan, recall=100 * tp / len(p),
                fpr=100 * fp / len(n), recall_at_1pct_fpr=100 * int((p > t).sum()) / len(p), f1=200 * tp / (len(p) + tp + fp), auroc=float(auc))


KEYS = ['precision', 'recall', 'fpr', 'recall_at_1pct_fpr', 'f1', 'auroc']


def draws():
    """tpb.py's bootstrap: the same generator, seed and order, so its intervals come out the same."""
    rng, P, N = random.Random(SEED), list(range(len(pos))), list(range(len(neg)))
    return [(np.array([rng.choice(P) for _ in P]), np.array([rng.choice(N) for _ in N])) for _ in range(DRAWS)]


def check():
    col = {'tintype': 'tintype', 'commfor': 'commfor', 'gpttrace': 'gpttrace', 'swinv2': 'swinv2'}
    S = {r['path'].split('data/fresh10/', 1)[1]: r for r in
         csv.DictReader(gzip.open(ROOT + '/docs/results/batch9-gpttrace/scores.tsv.gz', 'rt', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE)}
    want = next(c for c in PUBLISHED['cohorts'] if c['id'] == 'open')['runs'][0]
    ok = len(pos) == want['positive'] and len(neg) == want['negative']
    for d, c in col.items():
        s = np.array([float(S[r['path']][c]) if S[r['path']][c] not in ('', 'nan') else 0.0 for r in rows])
        m, w = point(s[pos], s[neg]), want['scores'][d]
        same = m['tp'] == w['tp'] and m['fp'] == w['fp'] and abs(m['recall_at_1pct_fpr'] - w['recallAt1']) < 0.006 and abs(m['auroc'] - w['auroc']) < 0.0006
        print(f"published row {d:9} tp {m['tp']} fp {m['fp']} R@1% {m['recall_at_1pct_fpr']:.2f} AUROC {m['auroc']:.4f}: {'reproduced' if same else 'DIFFERS ' + str(w)}")
        ok &= same
    return ok


def main(dets):
    if not check():
        sys.exit('the published rows do not reproduce: stopped before reading')
    S, cov = {}, {}
    for d in dets:
        got = [json.loads(l) for l in open(RUNS + d + '.jsonl', encoding='utf-8')]
        by = {r['name']: r for r in got}
        names = [r['sha256'] + '.' + r['path'].rsplit('.', 1)[-1].lower() for r in rows]
        if len(by) != len(got) or set(by) != set(names):
            sys.exit(f'{d}: {len(got)} rows, {len(by)} names, {len(set(names) - set(by))} missing: stopped before reading')
        assert all(('error' in r) != ('score' in r) and (r.get('score') is None or 0 <= r['score'] <= 1) for r in got), d
        S[d] = np.array([by[n].get('score', 0.0) if 'score' in by[n] else 0.0 for n in names])
        e = [(r['label'], by[n]['error'].split(':')[0]) for r, n in zip(rows, names) if 'error' in by[n]]
        cov[d] = dict(errors=len(e), generated=sum(l == '1' for l, _ in e), kinds=dict(collections.Counter(k for _, k in e)))
        if d == 'raiw':
            cov[d]['decision_overrides'] = sum('raw' in r and (r['raw']['p'] > 0.5) != r['raw']['detected'] for r in got)
        if d == 'clip':
            f = [by[n].get('raw', {}).get('fusion') for n in names]
            cov[d]['fusion_missing'] = sum(v is None for v in f)
            f = np.array([0.0 if v is None else 1 / (1 + math.exp(-max(-700, min(700, v)))) for v in f])
            cov[d]['fusion'] = point(f[pos], f[neg])
    D, res, out = draws(), {}, []
    for d in dets:
        p, n = S[d][pos], S[d][neg]
        m = point(p, n)
        b = [point(p[i], n[j]) for i, j in D]
        for k in KEYS:
            v = sorted(x[k] for x in b if not math.isnan(x[k]))
            m[k + '_ci'] = [v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]] if v else None
        sets = np.array([r['set'] for r in rows])
        m['per_set'] = {s: dict(generated=int(((sets == s) & (y == 1)).sum()), real=int(((sets == s) & (y == 0)).sum()),
                                tp=int(((sets == s) & (y == 1) & (S[d] > 0.5)).sum()), fp=int(((sets == s) & (y == 0) & (S[d] > 0.5)).sum())) for s in sorted(set(sets))}
        res[d] = {**m, 'coverage': cov[d]}
        out.append(d)
    lines = [f'TPB v1 open: {len(rows)} files, {len(pos)} generated, {len(neg)} real; {DRAWS} bootstrap draws, seed {SEED}', '']
    for d in sorted(out, key=lambda d: -res[d]['f1']):
        m = res[d]
        c = lambda k, q=2: f"{m[k]:.{q}f} [{m[k + '_ci'][0]:.{q}f}, {m[k + '_ci'][1]:.{q}f}]" if m[k + '_ci'] else 'n/a'
        lines.append(f"{d:10} F1 {c('f1')}  P {c('precision')}  R {c('recall')}  real flagged {c('fpr')}  R@1% {c('recall_at_1pct_fpr')}  "
                     f"AUROC {c('auroc', 4)}  TP {m['tp']} FP {m['fp']} FN {m['fn']} TN {m['tn']}  {cov[d]}")
    print('\n'.join(lines))
    open(HERE + '/RESULT-raw.txt', 'w').write('\n'.join(lines) + '\n')
    json.dump(res, open(HERE + '/result.json', 'w'), indent=1)


if __name__ == '__main__':
    a = sys.argv[1:]
    sys.exit(0 if check() else 1) if a == ['check'] else main(a or ALL)
