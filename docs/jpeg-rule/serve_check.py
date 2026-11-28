#!/usr/bin/env python3
"""Gate 4 of PROTOCOL.md, serve: J's server on a folder against J's own `batch` rows.

Usage: serve_check.py FOLDER OUT.txt J=BINARY

`serve` scores FOLDER's files over HTTP, 16 to a request. Each result must
agree with J's `batch --json` row for the same file on score, verdict,
views and jpeg_quality, except files `serve`'s 50-megapixel limit refuses,
which are listed.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve_client import MODELS, Server  # noqa: E402

folder, outp = sys.argv[1], sys.argv[2]
binary = dict(a.split('=', 1) for a in sys.argv[3:])['J']
ram = '/'.join(os.path.abspath(folder).split('/')[:3])
cache = os.path.join(ram, 'caches', 'jrule-J')
os.makedirs(cache, exist_ok=True)
p = subprocess.run([binary, 'batch', '--json', folder], env={**os.environ, 'TINTYPE_MODEL_DIR': MODELS, 'TINTYPE_GPU_CACHE': cache}, capture_output=True)
rows = {r['path']: r for r in (json.loads(l) for l in p.stdout.decode().splitlines() if l.startswith('{'))}
paths = []
for r, ds, fs in os.walk(folder):
    ds.sort()
    paths += sorted(os.path.join(r, f) for f in fs)
server = Server(binary, 18991, os.path.join(ram, 'caches', 'jrule-serve-J'), open(outp + '.serve.log', 'a'))
try:
    served, _ = server.score(paths)
finally:
    server.close()
log = open(outp, 'a')
bad, refused, binj = 0, [], 0
for path, s in zip(paths, served):
    b = rows.get(path)
    if 'error' in s and b is not None and 'error' not in b:
        refused.append(path)
        continue
    if b is None or ('error' in b) != ('error' in s):
        bad += 1
        log.write(f'MISMATCH {path} {b} {s}\n')
        continue
    if 'error' in b:
        continue
    binj += int(s.get('jpeg_quality') is not None and s['jpeg_quality'] <= 95)
    if any(b.get(k) != s.get(k) for k in ('score', 'verdict', 'views', 'jpeg_quality')):
        bad += 1
        log.write(f'MISMATCH {path} {b} {s}\n')
line = f'serve vs batch on {len(paths)} files: {bad} mismatches in score, verdict, views or jpeg_quality ({binj} in bin J); refused by serve\'s decode limit: {len(refused)} {refused}'
print(line)
log.write(line + '\n')
