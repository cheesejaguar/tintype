"""PROTOCOL-I2V-WAN training data on the 5090 (amendments 2, 4, 5). Resumable. Run from A:/tintype-train.
  python i2v_prep.py check     # train + pilot clips: frames, fps, size -> X:/tintype-i2v/check.tsv
  python i2v_prep.py wani2v    # frames of the 1,000 train + 60 pilot clips -> data/varm-frames/wani2v
  python i2v_prep.py pexelsd   # frames of the 1,060 Pexels train clips -> data/varm-frames/pexelsd
  python i2v_prep.py codec     # one codec copy per wani2v/pexelsd clip (amendment 5 draws), then their frames
Frames as extract_frames.py: 4 per clip at 1/8, 3/8, 5/8, 7/8, PNG, short side <= 320 (bicubic).
Manifest rows: frames/<i>_<k>.png, label, generator, group (= the store-relative source clip).
"""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
R = 'A:/tintype-train/data'; X = 'X:/tintype-i2v'; JOBS = int(os.environ.get('JOBS', '12'))
VF = "scale='if(gt(min(iw,ih),320),if(lt(iw,ih),320,-2),iw)':'if(gt(min(iw,ih),320),if(lt(iw,ih),-2,320),ih)':flags=bicubic"
def probe(f):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                        'stream=width,height,r_frame_rate,nb_read_packets:format=duration', '-of', 'json', f],
                       capture_output=True, text=True, timeout=120)
    j = json.loads(r.stdout or '{}'); s = (j.get('streams') or [{}])[0]
    return s.get('width'), s.get('height'), s.get('r_frame_rate'), s.get('nb_read_packets'), float((j.get('format') or {}).get('duration') or 0)
def wan_rows():
    t = sorted(f for f in os.listdir(f'{X}/clips-train') if f.endswith('.mp4'))
    p = sorted(f for f in os.listdir(f'{X}/clips') if f.endswith('.mp4'))
    assert len(t) == 1000 and len(p) == 60, (len(t), len(p))
    return [(f'{X}/clips-train/{f}', f'wani2v/{f}', '1', 'wan22-ti2v-5b') for f in t] + \
           [(f'{X}/clips/{f}', f'wani2v/pilot_{f}', '1', 'wan22-ti2v-5b') for f in p]
def pex_rows():
    rows = [l.rstrip('\n').split('\t') for l in open(f'{X}/pexels/train-list.tsv', encoding='utf-8')]
    assert len(rows) == 1060, len(rows)
    return [(f'{X}/pexels/train/{r[2]}', f'pexelsd/{r[2]}', '0', 'pexels') for r in rows]
def frames(rows, out):
    os.makedirs(out + '/frames', exist_ok=True)
    def one(a):
        i, (src, grp, lab, gen) = a; got = []
        try: d = probe(src)[4]
        except Exception: d = 0
        for k in range(4):
            o = f'{out}/frames/{i}_{k}.png'
            if not os.path.exists(o):
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{d * (2 * k + 1) / 8:.3f}', '-i', src, '-frames:v', '1', '-vf', VF, o], capture_output=True, timeout=120)
            if os.path.exists(o) and os.path.getsize(o) > 0: got.append(f'frames/{i}_{k}.png')
        return [(g, lab, gen, grp) for g in got], len(got)
    short = 0
    with ThreadPoolExecutor(JOBS) as ex, open(out + '/manifest.tsv', 'w', encoding='utf-8') as m:
        for n, (res, k) in enumerate(ex.map(one, enumerate(rows)), 1):
            for t in res: m.write('\t'.join(t) + '\n')
            short += k < 4
            if n % 200 == 0: print(os.path.basename(out), n, len(rows), flush=True)
    print(os.path.basename(out), 'DONE', len(rows), 'clips,', short, 'with fewer than 4 frames', flush=True)
def draw(p):
    h = hashlib.sha256(('vcodec-v1:' + p).encode()).hexdigest()
    return 28 + int(h[0:8], 16) % 11, 480 + int(h[8:16], 16) % 801
def codec():
    out = f'{X}/codec'; os.makedirs(out, exist_ok=True)
    rows = wan_rows() + pex_rows(); log = []
    def one(r):
        src, grp, lab, gen = r; crf, L = draw(grp)
        w, h = probe(src)[:2]; L = min(L, max(w, h)); L -= L % 2   # even dimensions (amendment 5)
        dst = f'{out}/{grp}'; os.makedirs(os.path.dirname(dst), exist_ok=True)
        vf = f"scale='if(gt(iw,ih),{L},-2)':'if(gt(iw,ih),-2,{L})':flags=lanczos"
        if not os.path.exists(dst):
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', src, '-an', '-vf', vf, '-c:v', 'libx264', '-crf', str(crf),
                            '-pix_fmt', 'yuv420p', dst + '.tmp.mp4'], check=True, timeout=900)
            os.replace(dst + '.tmp.mp4', dst)
        return (dst, grp, lab, gen + '-codec', crf, L, w, h)
    with ThreadPoolExecutor(JOBS) as ex:
        for n, t in enumerate(ex.map(one, rows), 1):
            log.append(t)
            if n % 200 == 0: print('codec', n, len(rows), flush=True)
    with open(f'{out}/codec-draws.tsv', 'w', encoding='utf-8') as o:
        for t in log: o.write('\t'.join(map(str, t[1:])) + '\n')
    for store in ('wani2v', 'pexelsd'):
        frames([(t[0], t[1], t[2], t[3]) for t in log if t[1].startswith(store + '/')], f'{R}/varm-frames/{store}-codec')
def check():
    with ThreadPoolExecutor(JOBS) as ex, open(f'{X}/check.tsv', 'w', encoding='utf-8') as o:
        rows = wan_rows(); bad = 0
        for r, p in zip(rows, ex.map(lambda r: probe(r[0]), rows)):
            ok = p[3] == '121' and p[2] == '24/1' and {p[0], p[1]} == {1280, 704}
            bad += not ok; o.write('\t'.join([r[1]] + [str(x) for x in p] + ['ok' if ok else 'BAD']) + '\n')
    print('check DONE', len(rows), 'clips,', bad, 'not 121 frames at 24 fps and 1280x704', flush=True)
c = sys.argv[1]
if c == 'check': check()
elif c == 'wani2v': frames(wan_rows(), f'{R}/varm-frames/wani2v')
elif c == 'pexelsd': frames(pex_rows(), f'{R}/varm-frames/pexelsd')
elif c == 'codec': codec()
print('ALLDONE', c, flush=True)
