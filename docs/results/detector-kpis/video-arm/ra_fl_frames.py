"""Eight uniformly spaced frames per clip, centre 224 crop, PNG (PROTOCOL-RA-FORGELENS.md).
python ra_fl_frames.py <clip root> <list of media/main/... paths> <out dir>"""
import os, sys, cv2
from concurrent.futures import ThreadPoolExecutor
root, lst, out = sys.argv[1:4]
L = [l.strip() for l in open(lst) if l.strip()]
def one(rel):
    d = os.path.join(out, rel[:-4].replace('/', '__'))
    if os.path.isdir(d) and len(os.listdir(d)) == 8: return 8
    os.makedirs(d, exist_ok=True)
    c = cv2.VideoCapture(os.path.join(root, rel.replace('/', os.sep))); fr = []
    while True:
        ok, f = c.read()
        if not ok: break
        h, w = f.shape[:2]; y, x = (h - 224) // 2, (w - 224) // 2; fr.append(f[y:y + 224, x:x + 224].copy())
    c.release(); n = len(fr)
    if n == 0: print('NOFRAMES', rel, flush=True); return 0
    for i in range(8): cv2.imwrite(os.path.join(d, f'{i}.png'), fr[round(i * (n - 1) / 7)])
    return 8
with ThreadPoolExecutor(8) as ex: k = sum(ex.map(one, L))
print('FLFRAMES', k, 'frames for', len(L), 'clips', flush=True)
