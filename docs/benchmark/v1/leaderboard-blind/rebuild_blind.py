#!/usr/bin/env python3
"""Rebuild TPB v1 blind on the GPU machine with tpb.py's own rebuild code, as <sha256>.<ext>, within the download limits.

  rebuild_blind.py TPB.py blind.tsv.gz FOLDER      resumable: files already there with the right hash are kept
Rate: 20 MB/s from 01:00 to 07:00, 9 MB/s otherwise. Ends with a SHA-256 check of every file (tpb.py's, per container, then here).
"""
import hashlib, http.client, importlib.util, os, sys, time, types

tpb_py, manifest, root = sys.argv[1:4]
spec = importlib.util.spec_from_file_location('tpb', tpb_py)
tpb = importlib.util.module_from_spec(spec); spec.loader.exec_module(tpb)
state = dict(t=time.time(), credit=0.0, total=0)


def pace(n):
    rate = 20e6 if 1 <= time.localtime().tm_hour < 7 else 9e6
    now = time.time()
    state['credit'] = min(rate, state['credit'] + (now - state['t']) * rate) - n
    state['t'] = now
    state['total'] += n
    if state['credit'] < 0:
        time.sleep(-state['credit'] / rate)


read, readinto = http.client.HTTPResponse.read, http.client.HTTPResponse.readinto


def paced_read(self, amt=None):
    if amt is not None:
        b = read(self, amt); pace(len(b)); return b
    out = []
    while True:
        b = read(self, 1 << 20)
        if not b:
            return b''.join(out)
        pace(len(b)); out.append(b)


http.client.HTTPResponse.read = paced_read

plain = tpb.read_manifest


def renamed(path):
    rows = plain(path)
    for r in rows:
        r['path'] = r['sha256'] + '.' + r['path'].rsplit('.', 1)[-1].lower()
    return rows


tpb.read_manifest = renamed
code = 0
try:
    tpb.cmd_rebuild(types.SimpleNamespace(manifest=manifest, root=root, image_column='image'))
except SystemExit as e:
    code = e.code or 0
rows = renamed(manifest)
bad = []
for r in rows:
    p = os.path.join(root, r['path'])
    if not os.path.exists(p) or hashlib.sha256(open(p, 'rb').read()).hexdigest() != r['sha256']:
        bad.append(r['path'])
print(f'{len(rows)} files in the manifest, {len(bad)} missing or wrong, {state["total"] / 1e9:.2f} GB downloaded, rebuild exit {code}', bad[:5], flush=True)
sys.exit(1 if bad or code else 0)
