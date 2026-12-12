"""ViF-Bench: clip duration, frame rate, frame count and size by generator, from file metadata only (no detector involved).
python vif_duration_check.py <source_videos dir> <out.tsv>"""
import collections, json, os, statistics as st, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
root, out = sys.argv[1], sys.argv[2]
FP = '/opt/homebrew/bin/ffprobe' if os.path.exists('/opt/homebrew/bin/ffprobe') else 'ffprobe'
files = sorted(os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs if f.endswith('.mp4'))
def probe(p):
    r = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=width,height,avg_frame_rate,nb_read_packets,duration', '-of', 'json', p], capture_output=True, text=True)
    try:
        s = json.loads(r.stdout)['streams'][0]; a, b = s['avg_frame_rate'].split('/')
        return p, float(s['duration']), float(a) / float(b), int(s['nb_read_packets']), int(s['width']), int(s['height'])
    except Exception: return p, None, None, None, None, None
with ThreadPoolExecutor(6) as ex: rows = list(ex.map(probe, files))
with open(out, 'w') as f:
    for r in rows: f.write('\t'.join(map(str, r)) + '\n')
R = collections.defaultdict(list); bad = 0
for p, d, fps, n, w, h in rows:
    if d is None: bad += 1; continue
    rel = os.path.relpath(p, root).split(os.sep); R['Real' if rel[0] == 'Real' else rel[1]].append((d, fps, n, w, h))
print('clips', len(rows), 'unreadable', bad)
print('group | n | duration min / median / max (s) | two commonest durations (s: count) | commonest fps | median frames | commonest size')
for g, v in sorted(R.items(), key=lambda kv: (kv[0] != 'Real', kv[0])):
    d = [x[0] for x in v]
    print(g, '|', len(v), '|', f'{min(d):.2f} / {st.median(d):.2f} / {max(d):.2f}', '|', collections.Counter(round(x, 2) for x in d).most_common(2), '|', collections.Counter(round(x[1], 2) for x in v).most_common(1)[0], '|', int(st.median([x[2] for x in v])), '|', collections.Counter((x[3], x[4]) for x in v).most_common(1)[0])
real = {round(x[0], 2) for x in R['Real']}
print('\nshare of each generator\'s clips whose duration (to 0.01 s) also occurs among the authentic clips:')
for g, v in sorted(R.items()):
    if g != 'Real': print(' ', g, f'{100 * sum(round(x[0], 2) in real for x in v) / len(v):.0f}%')
