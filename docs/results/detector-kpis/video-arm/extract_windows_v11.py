"""Training windows for PROTOCOL-V11.md.  python extract_windows_v11.py <clip list tsv: rel path, label, generator> <video root> <out dir>"""
import hashlib, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from vwin import windows
lst, root, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
def one(l):
    rel = l.split('\t')[0]; dst = os.path.join(out, hashlib.md5(rel.encode()).hexdigest() + '.npy')
    if os.path.exists(dst): return rel, True
    w = windows(os.path.join(root, rel))
    if w is None: return rel, False
    np.save(dst, w); return rel, True
bad = 0
with ThreadPoolExecutor(12) as ex:
    for i, (rel, ok) in enumerate(ex.map(one, open(lst, encoding='utf-8')), 1):
        if not ok: bad += 1; print('FAIL', rel, flush=True)
        if i % 1000 == 0: print(i, 'done', bad, 'failed', flush=True)
print('windows done;', bad, 'failed', flush=True)
