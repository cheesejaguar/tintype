#!/usr/bin/env python3
"""Investigation of gate 4 (PROTOCOL.md, amendment), run from 02:49 to 02:52 on 2026-12-02; output in turbo_repeat.txt: is turbo serving deterministic run to run? Main's binary as two servers and this branch's as a
third, each scoring the speed sample in turbo twice; served results compared pass against pass."""
import os, sys, itertools
os.environ['PARITY_QUERY'] = 'mode=turbo'
sys.path.insert(0, '/Users/aaron/Code/veracity-scratch/speed-lead-4/docs/benchmark/v1/speed/serve-second-early')
from serve_client import Server
def walk(d):
    out = []
    for r, ds, fs in os.walk(d):
        ds.sort(); out += sorted(os.path.join(r, f) for f in fs)
    return out
sample = walk('/Volumes/TPBRAM/sample')
B = '/Users/aaron/Code/veracity-scratch/target-speedlead3/release/tintype'
C = '/Users/aaron/Code/veracity-scratch/target-speedlead4/release/tintype'
log = open('/Volumes/SPEEDCACHE/turbo_repeat.serve.log', 'w')
servers = {'B1': Server(B, 18950, '/Volumes/SPEEDCACHE/c/trep-B1', log), 'B2': Server(B, 18951, '/Volumes/SPEEDCACHE/c/trep-B2', log), 'C': Server(C, 18952, '/Volumes/SPEEDCACHE/c/trep-C', log)}
try:
    passes = {}
    for p in range(2):
        for n, s in servers.items():
            passes[f'{n}/{p+1}'], _ = s.score(sample)
    for a, b in itertools.combinations(passes, 2):
        diff = [sample[k].split('sample/')[1] for k, (x, y) in enumerate(zip(passes[a], passes[b])) if x != y]
        print(f'{a} vs {b}: {len(diff)} differ', diff[:4], flush=True)
finally:
    for s in servers.values(): s.close()
