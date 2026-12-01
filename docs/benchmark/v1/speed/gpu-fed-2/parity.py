#!/usr/bin/env python3
"""Gates 5 and 6 of PROTOCOL.md (and the speed sample's `batch` rows of gate 2): B's and C's `batch --json` and
`detect --json` output, byte for byte. Copied from ../gpu-fed/parity.py, but for this docstring and MODELS, which PARITY_MODELS overrides (for candidate C's
spec).

Usage: parity.py RAMDISK CACHES OUT.txt B=BINARY C=BINARY

RAMDISK holds sample/ (TPB v1 speed sample), warm/ (its next 100) and large/
(the large cohort of docs/decode-once). Each binary has its own GPU cache under CACHES.
The 16 detect photos are picked from B's sample rows: in the band means B's
row has second_opinion true.
"""
import json, os, subprocess, sys

ram, caches, out = sys.argv[1], sys.argv[2], sys.argv[3]
bins = dict(a.split('=', 1) for a in sys.argv[4:])
MODELS = os.environ.get('PARITY_MODELS', '/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models')


def run(name, args):
    cache = os.path.join(caches, f'parity-{name}')
    os.makedirs(cache, exist_ok=True)
    p = subprocess.run([bins[name], *args], env={**os.environ, 'TINTYPE_MODEL_DIR': MODELS, 'TINTYPE_GPU_CACHE': cache}, capture_output=True)
    if p.returncode != 0:
        sys.exit(f'{name} {args}: exit {p.returncode}\n{p.stderr.decode()[-1500:]}')
    return p.stdout


lines, fails = [], 0
def check(label, args):
    global fails
    b, d = run('B', args), run('C', args)
    nb = sum(1 for l in b.splitlines() if l.startswith(b'{'))
    same = b == d
    if not same:
        fails += 1
        bl, dl = b.splitlines(), d.splitlines()
        diff = [i for i, (x, y) in enumerate(zip(bl, dl)) if x != y][:3]
        lines.append(f'{label}: DIFFER ({len(bl)} vs {len(dl)} lines; first differing lines {diff})')
    else:
        lines.append(f'{label}: identical ({nb} rows, {len(b)} bytes)')
    print(lines[-1], flush=True)
    return b

rows = check('batch sample', ['batch', '--json', os.path.join(ram, 'sample')])
check('batch warm', ['batch', '--json', os.path.join(ram, 'warm')])
check('batch large', ['batch', '--json', os.path.join(ram, 'large')])
for flag in ('--all-views', '--fast', '--strict', '--sensitive', '--precise'):
    check(f'batch warm {flag}', ['batch', '--json', flag, os.path.join(ram, 'warm')])

r = [json.loads(l) for l in rows.splitlines() if l.startswith(b'{')]
def pick(group):
    g = sorted(group, key=lambda x: (-os.path.getsize(x['path']), x['path']))
    med = sorted(group, key=lambda x: (os.path.getsize(x['path']), x['path']))
    m = len(med) // 2
    return [x['path'] for x in g[:4]] + [x['path'] for x in med[m - 2:m + 2]]
inband = pick([x for x in r if x.get('second_opinion')])
outband = pick([x for x in r if 'score' in x and not x.get('second_opinion')])
with open(os.path.join(os.path.dirname(out), 'detect-photos.txt'), 'w') as f:
    f.write(''.join(f'in\t{p}\n' for p in inband) + ''.join(f'out\t{p}\n' for p in outband))
for kind, ps in (('in band', inband), ('out of band', outband)):
    for p in ps:
        check(f'detect {kind} {os.path.relpath(p, ram)}', ['detect', '--json', p])
lines.append(f'gates 5 and 6: {"PASS" if fails == 0 else "FAIL"} ({fails} differing outputs)')
print(lines[-1])
open(out, 'w').write('\n'.join(lines) + '\n')
