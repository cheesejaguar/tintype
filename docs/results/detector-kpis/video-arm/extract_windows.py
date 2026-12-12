"""Windows for PILOT-V10.md.  python extract_windows.py <clip list tsv: path, label, generator> <video root> <out dir>
For each clip: two windows of 16 consecutive frames starting at 25% and 60% of its length, centre crop 224x224, saved as uint8 .npy of shape (2,16,224,224,3)."""
import hashlib, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
FF = r'C:\ffmpeg\bin'
lst, root, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
def one(l):
    rel, lab, gen = l.rstrip('\n').split('\t'); src = os.path.join(root, rel); dst = os.path.join(out, hashlib.md5(rel.encode()).hexdigest() + '.npy')
    if os.path.exists(dst): return rel, 'ok'
    try:
        d = float(subprocess.run([FF + r'\ffprobe.exe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.strip())
        w = []
        for frac in (0.25, 0.60):
            raw = subprocess.run([FF + r'\ffmpeg.exe', '-v', 'error', '-ss', f'{d * frac:.3f}', '-i', src, '-frames:v', '16', '-vf', 'crop=224:224', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
            if len(raw) != 16 * 224 * 224 * 3: return rel, f'short window at {frac}: {len(raw) // (224 * 224 * 3)} frames'
            w.append(np.frombuffer(raw, np.uint8).reshape(16, 224, 224, 3))
        np.save(dst, np.stack(w)); return rel, 'ok'
    except Exception as e: return rel, repr(e)
bad = 0
with ThreadPoolExecutor(12) as ex:
    for i, (rel, st) in enumerate(ex.map(one, open(lst, encoding='utf-8')), 1):
        if st != 'ok': bad += 1; print('FAIL', rel, st, flush=True)
        if i % 500 == 0: print(i, 'done', bad, 'failed', flush=True)
print('windows done;', bad, 'failed', flush=True)
