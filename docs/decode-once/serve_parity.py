#!/usr/bin/env python3
"""Gate 4 of PROTOCOL.md: B's and D's `serve` results on a folder, 16 files to a request, compared as JSON.

Usage: serve_parity.py FOLDER OUT.txt B=BINARY D=BINARY [--per-request N]

--per-request (default 16) is for large files, which pass the upload limit
only a few at a time.

Uses docs/jpeg-rule/serve_client.py. Each server has its own GPU cache.
Every result object of D must equal B's for the same file. Fields that hold
timing are not in the results (they are in response headers), so the whole
object is compared; score, verdict, views, jpeg_quality and second_opinion
are also counted one by one.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'jpeg-rule'))
import serve_client  # noqa: E402
from serve_client import Server  # noqa: E402

folder, out = sys.argv[1], sys.argv[2]
args = sys.argv[3:]
if '--per-request' in args:
    k = args.index('--per-request'); serve_client.PER_REQUEST = int(args[k + 1]); del args[k:k + 2]
bins = dict(a.split('=', 1) for a in args)
ram = '/'.join(os.path.abspath(folder).split('/')[:3])
paths = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(folder) for f in fs)
res = {}
for k, (name, port) in enumerate((('B', 18431), ('D', 18432))):
    with open(out + f'.{name}.serve.log', 'w') as log:
        s = Server(bins[name], port, os.path.join(ram, 'caches', f'decode1-serve-{name}'), log)
        try:
            res[name], _ = s.score(paths)
        finally:
            s.close()
fields = ('score', 'verdict', 'views', 'jpeg_quality', 'second_opinion')
whole = sum(1 for a, b in zip(res['B'], res['D']) if a != b)
per = {f: sum(1 for a, b in zip(res['B'], res['D']) if a.get(f) != b.get(f)) for f in fields}
asked = sum(1 for a in res['B'] if a.get('second_opinion'))
errors = sum(1 for a in res['B'] if 'error' in a)
line = f'serve B vs D on {len(paths)} files, {serve_client.PER_REQUEST} to a request: {whole} differing results; by field {per}; second opinion on {asked}; errors {errors}'
verdict = 'gate 4: ' + ('PASS' if whole == 0 else 'FAIL')
print(line); print(verdict)
open(out, 'w').write(line + '\n' + verdict + '\n')
