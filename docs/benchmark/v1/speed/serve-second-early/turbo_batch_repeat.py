#!/usr/bin/env python3
"""Investigation of gate 4 (PROTOCOL.md, amendment), second part: is `batch --turbo` deterministic run to run? B's and C's
`batch --json --turbo` on the speed sample, twice each (B, C, B, C), with v0.6.0's models; rows compared pass against pass
by path. Output in turbo_batch_repeat.txt."""
import itertools, json, os, subprocess
B = '/Users/aaron/Code/veracity-scratch/target-speedlead3/release/tintype'
C = '/Users/aaron/Code/veracity-scratch/target-speedlead4/release/tintype'
MODELS = '/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models'
runs = {}
for p in (1, 2):
    for name, binary in (('B', B), ('C', C)):
        cache = f'/Volumes/SPEEDCACHE/c/tbrep-{name}'
        os.makedirs(cache, exist_ok=True)
        out = subprocess.run([binary, 'batch', '--json', '--turbo', '/Volumes/TPBRAM/sample'], env={**os.environ, 'TINTYPE_MODEL_DIR': MODELS, 'TINTYPE_GPU_CACHE': cache}, capture_output=True, check=True).stdout
        runs[f'{name}/{p}'] = {r['path']: r for r in map(json.loads, out.splitlines()) if r}
for a, b in itertools.combinations(runs, 2):
    diff = sorted(k for k in runs[a] if runs[a][k] != runs[b].get(k))
    print(f'{a} vs {b}: {len(diff)} rows differ', [d.split('sample/')[1] for d in diff[:4]], flush=True)
