"""K evenly spaced frames per clip (K=4 by default: 1/8, 3/8, 5/8, 7/8 of the duration; env K sets another count), PNG, short side at most 320.

  python extract_frames.py <store dir with manifest.tsv> <out dir>   # resumable
Writes <out>/frames/<n>_<k>.png and <out>/manifest.tsv: path, label, generator, group (the clip).
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
src, out = sys.argv[1].rstrip('/'), sys.argv[2].rstrip('/')
os.makedirs(out + '/frames', exist_ok=True)
K = int(os.environ.get('K', '4'))
rows = [l.rstrip('\n').split('\t') for l in open(src + '/manifest.tsv') if l.strip()]
VF = "scale='if(gt(min(iw,ih),320),if(lt(iw,ih),320,-2),iw)':'if(gt(min(iw,ih),320),if(lt(iw,ih),-2,320),ih)':flags=bicubic"
def one(a):
    i, r = a; f = src + '/' + r[0]; got = []
    try: d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
    except Exception: d = 0
    for k in range(K):
        o = f'{out}/frames/{i}_{k}.png'
        if not os.path.exists(o):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{d * (2 * k + 1) / (2 * K):.3f}', '-i', f, '-frames:v', '1', '-vf', VF, o], capture_output=True, timeout=120)
        if os.path.exists(o) and os.path.getsize(o) > 0: got.append(f'frames/{i}_{k}.png')
    return [(g, r[1], r[2] if len(r) > 2 else '', f'{os.path.basename(src)}/{r[0]}') for g in got]
with ThreadPoolExecutor(int(os.environ.get('JOBS', '6'))) as ex, open(out + '/manifest.tsv', 'w') as m:
    n = 0
    for res in ex.map(one, enumerate(rows)):
        for t in res: m.write('\t'.join(t) + '\n')
        n += 1
        if n % 1000 == 0: print(os.path.basename(src), n, len(rows), flush=True)
print(os.path.basename(src), 'done', len(rows), flush=True)
