"""Frame differences for PILOT-V7.md: at K positions per clip, frame minus the previous frame plus 128 (ffmpeg tblend grainextract), PNG.
  python extract_diffs.py <rel.tsv of the frame arm> <clip root> <out dir> <rel prefix>
Clips are the distinct 4th column of the rel.tsv. Writes <out>/frames/<i>_<k>.png and <out>/rel.tsv."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
rel, root, out, prefix = sys.argv[1:5]; K = int(os.environ.get('K', '8'))
os.makedirs(out + '/frames', exist_ok=True)
clips = {}
for l in open(rel, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); clips.setdefault(f[3], (f[1], f[2]))
clips = sorted(clips.items())
def one(a):
    i, (c, (lab, gen)) = a; f = root + '/' + c; got = []
    try: d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
    except Exception: d = 0
    for k in range(K):
        o = f'{out}/frames/{i}_{k}.png'
        if not os.path.exists(o):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{d * (2 * k + 1) / (2 * K):.3f}', '-i', f, '-vf', 'tblend=all_mode=grainextract', '-frames:v', '1', o], capture_output=True, timeout=120)
        if os.path.exists(o) and os.path.getsize(o) > 0: got.append((f'{prefix}/frames/{i}_{k}.png', lab, gen, c))
    return got
with ThreadPoolExecutor(int(os.environ.get('JOBS', '12'))) as ex, open(out + '/rel.tsv', 'w', encoding='utf-8') as m:
    for n, res in enumerate(ex.map(one, enumerate(clips)), 1):
        for t in res: m.write('\t'.join(t) + '\n')
        if n % 1000 == 0: print(n, len(clips), flush=True)
print('done', len(clips), flush=True)
