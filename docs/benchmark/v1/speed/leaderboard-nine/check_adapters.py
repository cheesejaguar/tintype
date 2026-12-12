#!/usr/bin/env python3
"""The adapter check (PROTOCOL.md): each Mac adapter on the 48 check photos, against the same detector's saved PC scores.

  check_adapters.py run DETECTOR[:DEVICE[:BATCH]] ...     one process each, untimed, into $LB_MAC/out/
  check_adapters.py compare                               largest logit difference and changed verdicts per output file
"""
import glob, json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
L = os.path.abspath(os.environ['LB_MAC'])
PC = os.path.expanduser('~/Code/veracity-scratch/runs/leaderboard-open/')
lg = lambda s: math.log(max(1e-12, s) / max(1e-12, 1 - s))
if sys.argv[1] == 'run':
    bad = []
    for x in sys.argv[2:]:
        d, dev, b = (x.split(':') + ['', ''])[:3]
        dev = dev or 'gpu'
        out = f'{L}/out/{d}.{dev}{("." + b) if b else ""}.jsonl'
        c = [f'{L}/envs/{"spai" if d == "spai" else "main"}/bin/python', '-u', HERE + '/mac_score.py', d, L + '/check48', L + '/check48.txt', out, '--device', dev]
        p = subprocess.run(c + (['--batch', b] if b else []), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(f'=== {x}: exit {p.returncode}\n' + '\n'.join(l for l in p.stdout.splitlines() if 'Loading weights' not in l)[-1800:], flush=True)
        if p.returncode:
            bad.append(x)
    print('failed:', bad or 'none')
    sys.exit(0)
for f in sorted(glob.glob(L + '/out/*.jsonl')):
    R = [json.loads(l) for l in open(f)]
    d = os.path.basename(f).split('.')[0]
    P = {r['name']: r for r in map(json.loads, open(PC + d + '.jsonl'))}
    ok = [r for r in R if 'score' in r and 'score' in P[r['name']]]
    v = sorted(((abs(lg(r['score']) - lg(P[r['name']]['score'])), lg(r['score']), lg(P[r['name']]['score'])) for r in ok), reverse=True)
    ch = sum((r['score'] > .5) != (P[r['name']]['score'] > .5) for r in ok)
    print(f'{os.path.basename(f):26} files {len(R)} errors {len(R) - len(ok)}  changed verdicts {ch}  logit difference: median {v[len(v) // 2][0]:.4f}, largest {v[0][0]:.4f} (Mac {v[0][1]:.3f}, PC {v[0][2]:.3f})' if v else f'{f}: no scores')
