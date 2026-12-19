"""Evaluation frames for an arm's clip score: 16 evenly spaced frames per clip (positions
(2k+1)/32 of the duration), short side resized to 256 (bicubic), centre 256 x 256 kept, PNG.
The scorer centre-crops 224 from it, which equals resize-256-then-centre-crop-224 of the frame.

  python extract_eval_frames.py <list.tsv: path, label, subset> <out dir>   # resumable
Writes <out>/frames/<n>_<k>.png and <out>/manifest.tsv: frame, label, subset, clip path.
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
lst, out = sys.argv[1], sys.argv[2].rstrip('/')
os.makedirs(out + '/frames', exist_ok=True)
rows = [l.rstrip('\n').split('\t') for l in open(lst) if l.strip()]
VF = "scale='if(lt(iw,ih),256,-2)':'if(lt(iw,ih),-2,256)':flags=bicubic,crop=256:256"
def one(a):
    i, r = a; f = r[0]; got = []
    try: d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
    except Exception: d = 0
    for k in range(16):
        o = f'{out}/frames/{i}_{k}.png'
        if not os.path.exists(o):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{d * (2 * k + 1) / 32:.3f}', '-i', f, '-frames:v', '1', '-vf', VF, o], capture_output=True, timeout=120)
        if os.path.exists(o) and os.path.getsize(o) > 0: got.append(f'frames/{i}_{k}.png')
    return [(g, r[1], r[2], f) for g in got]
with ThreadPoolExecutor(int(os.environ.get('JOBS', '8'))) as ex, open(out + '/manifest.tsv', 'w') as m:
    n = 0
    for res in ex.map(one, enumerate(rows)):
        for t in res: m.write('\t'.join(t) + '\n')
        n += 1
        if n % 2000 == 0: print(n, len(rows), flush=True)
print('done', len(rows), flush=True)
