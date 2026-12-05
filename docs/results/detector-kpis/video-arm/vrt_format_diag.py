"""Post-hoc format diagnostic of V-B6 on Video Reality Test real clips. Fits nothing; not blind.
Re-encodes / rescales / remuxes / crops real clips and re-scores them with V-B6, to separate
container-or-encoder, resampling-or-size and content as reasons for the high frame scores of the
1332x720 QuickTime group (DIAGNOSTIC-VRT-FLAGS.md). No RA-Bench file is opened.

  python vrt_format_diag.py <cliplist.tsv> <shipped_v030_cpu.jsonl> <vb6 frame scores tsv> <vm11 scores tsv>
                            <mediainfo.tsv> <varm_vb6.pt> <work dir> > vrt-format-diag.txt

Clips: the 18 real clips the fused rule flags (same constants and rule as vrt_flags_diag.py) and the
first 18 unflagged Real_ASMR_easy clips in sorted (string) path order.
Variants (ffmpeg; audio stream copied so the container duration, and with it the sampled positions, stay put):
  orig   the file as released
  reenc  same size, libx264 crf 17, yuv420p, mp4 (brand isom)
  s1280  scale to 1280x720 bicubic (aspect changes unless the clip is 16:9), crf 17; skipped if already 1280x720
  s480   scale to 854x480 bicubic, crf 17
  remux  original streams, -c copy, mp4 with brand isom (container only)
  crop   centre crop to 1280x720, no scaling, crf 17: first 5 flagged 1332x720 clips in sorted path order
Frames as extract_eval_frames.py (16 positions (2k+1)/32 of the duration, short side 256 bicubic, centre
256x256, PNG); scores as score_frames.py (centre 224, timm vit_base_patch14_reg4_dinov2, one logit), on CPU
in float32 (the read used CUDA float16). b/sb = (mean frame score - 4.9235) / 3.6095.
Re-encoded clips and frames go under <work dir>; they are not deleted by this script."""
import collections, csv, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
lst, f30, fb, fm, mi, wts, work = sys.argv[1:8]; work = work.rstrip('/')
THR, BCUT, CCUT, SA, SB, SC, CUT = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643, -0.5154
MODEL = 'vit_base_patch14_reg4_dinov2'
key = lambda p: p.replace('\\', '/').split('video-reality-test/')[-1]
rows = list(csv.DictReader(open(lst, encoding='utf-8'), delimiter='\t'))
path = {key(r['path']): r['path'] for r in rows}
a = {key(r['path']): r['logit'] - THR for r in map(json.loads, open(f30, encoding='utf-8')) if r.get('logit') is not None}
old = collections.defaultdict(dict)   # clip -> frame index k -> score from the read
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); old[key(f[3])][int(f[0].rsplit('_', 1)[1].split('.')[0])] = float(f[4])
b = {k: float(np.mean(list(v.values()))) - BCUT for k, v in old.items()}
c = {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
def fused(k): t = [d[k] / s for d, s in ((a, SA), (b, SB), (c, SC)) if k in d]; return float(np.mean(t)) if t else None
media = {key(r['path']): r for r in csv.DictReader(open(mi, encoding='utf-8'), delimiter='\t')}
def fmt(k): m = media[k]; n, d = m['avg_frame_rate'].split('/'); return f"{m['width']}x{m['height']} {float(n) / float(d):.0f}fps {m['major_brand'].strip()}"
reals = [key(r['path']) for r in rows if r['label'] == '0']
FL = sorted(k for k in reals if fused(k) is not None and fused(k) > CUT)
UN = sorted(k for k in reals if k.startswith('Real_ASMR_easy/') and k not in FL)[:18]
CROP = [k for k in FL if fmt(k).startswith('1332x720')][:5]
grp = {**{k: 'flagged' for k in FL}, **{k: 'unflagged' for k in UN}}
print('flagged real clips', len(FL), '| unflagged easy picked', len(UN), '| crop clips', [k.split('/')[-1] for k in CROP])
print('formats flagged  ', dict(collections.Counter(fmt(k) for k in FL)))
print('formats unflagged', dict(collections.Counter(fmt(k) for k in UN)))
X = ['-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-map', '0:v:0', '-map', '0:a:0?', '-c:a', 'copy', '-brand', 'isom']
VAR = {'reenc': X, 's1280': ['-vf', 'scale=1280:720:flags=bicubic,setsar=1'] + X, 's480': ['-vf', 'scale=854:480:flags=bicubic,setsar=1'] + X,
       'remux': ['-map', '0:v:0', '-map', '0:a:0?', '-c', 'copy', '-brand', 'isom'], 'crop': ['-vf', 'crop=1280:720'] + X}
ORDER = ['orig', 'reenc', 's1280', 's480', 'remux', 'crop']
def wanted(k, v):
    if v == 'crop': return k in CROP
    if v == 's1280': return not fmt(k).startswith('1280x720')
    return True
jobs = [(k, v) for k in FL + UN for v in ORDER if wanted(k, v)]
def name(k, v): return k.replace('/', '__').rsplit('.', 1)[0] + '.' + v
def clip(k, v): return path[k] if v == 'orig' else f'{work}/clips/{name(k, v)}.mp4'
os.makedirs(work + '/clips', exist_ok=True); os.makedirs(work + '/frames', exist_ok=True)
VF = "scale='if(lt(iw,ih),256,-2)':'if(lt(iw,ih),-2,256)':flags=bicubic,crop=256:256"   # extract_eval_frames.py
def one(j):
    k, v = j; f = clip(k, v)
    if v != 'orig' and not (os.path.exists(f) and os.path.getsize(f) > 0):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path[k]] + VAR[v] + [f], capture_output=True, text=True, timeout=900)
        if r.returncode: print('ENCODE FAILED', k, v, r.stderr[-300:], file=sys.stderr)
    try: d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
    except Exception: d = 0
    got = []
    for i in range(16):
        o = f'{work}/frames/{name(k, v)}_{i}.png'
        if not os.path.exists(o):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{d * (2 * i + 1) / 32:.3f}', '-i', f, '-frames:v', '1', '-vf', VF, o], capture_output=True, timeout=120)
        if os.path.exists(o) and os.path.getsize(o) > 0: got.append((i, o))
    return k, v, d, got
with ThreadPoolExecutor(int(os.environ.get('JOBS', '6'))) as ex: ext = list(ex.map(one, jobs))
dur = {(k, v): d for k, v, d, _ in ext}
import torch, timm
from PIL import Image
m = timm.create_model(MODEL, pretrained=False, num_classes=1, img_size=224); m.load_state_dict(torch.load(wts, map_location='cpu')); m.eval()
cfg = timm.data.resolve_data_config({}, model=m)
mean = np.array(cfg['mean'], np.float32)[:, None, None]; std = np.array(cfg['std'], np.float32)[:, None, None]
def load(p):   # score_frames.py
    im = Image.open(p).convert('RGB'); w, h = im.size; l, t = (w - 224) // 2, (h - 224) // 2
    return torch.from_numpy(((np.asarray(im.crop((l, t, l + 224, t + 224)), np.float32).transpose(2, 0, 1) / 255 - mean) / std).astype(np.float32))
items = [(k, v, i, o) for k, v, _, got in ext for i, o in got]
cache = work + '/scores.tsv'; S = {}
if os.path.exists(cache):
    for l in open(cache):
        f = l.rstrip('\n').split('\t'); S[f[0], f[1], int(f[2])] = float(f[3])
todo = [t for t in items if t[:3] not in S]
with torch.no_grad(), open(cache, 'a') as o:
    for s in range(0, len(todo), 64):
        z = m(torch.stack([load(t[3]) for t in todo[s:s + 64]]))[:, 0].float().numpy()
        for t, y in zip(todo[s:s + 64], z): S[t[:3]] = float(y); o.write(f'{t[0]}\t{t[1]}\t{t[2]}\t{y:.5f}\n')
        o.flush()
sc = collections.defaultdict(dict)
for (k, v, i), y in S.items(): sc[k, v][i] = y
bsb = {kv: (float(np.mean(list(d.values()))) - BCUT) / SB for kv, d in sc.items()}
print('\n== pipeline check: frames re-extracted from the original files vs the scores of the read ==')
D = []; dm = []
for k in FL + UN:
    n = sc[k, 'orig']; D += [abs(n[i] - old[k][i]) for i in n if i in old[k]]; dm.append(abs(bsb[k, 'orig'] - b[k] / SB))
    if len(n) != 16 or len(old[k]) != 16: print('frame count', k, len(n), len(old[k]))
D = np.array(D); print(f'frames compared {len(D)}: abs difference in frame score max {D.max():.4f} mean {D.mean():.4f} median {np.median(D):.4f} p95 {np.percentile(D, 95):.4f}; frames over 0.05: {int((D > 0.05).sum())}, over 0.25: {int((D > 0.25).sum())}')
print(f'per clip b/sb: abs difference max {max(dm):.4f} mean {np.mean(dm):.4f}')
print('\n== per clip b/sb by variant (blank = variant not made) ==')
print('group\tclip\tformat\tb/sb_read\t' + '\t'.join(ORDER) + '\tdur_s orig/reenc/remux')
for k in FL + UN:
    print('\t'.join([grp[k], k, fmt(k), f'{b[k] / SB:+.3f}'] + [f'{bsb[k, v]:+.3f}' if (k, v) in bsb else '' for v in ORDER] + ['/'.join(f'{dur.get((k, v), 0):.3f}' for v in ('orig', 'reenc', 'remux'))]))
def summ(title, KS):
    print(f'\n-- {title}: {len(KS)} clips --'); print('variant\tclips\tmean b/sb\tclips b/sb>0\tmean change vs orig\tmin change\tmax change\tclips lower than orig')
    for v in ORDER:
        ks = [k for k in KS if (k, v) in bsb]
        if not ks: continue
        x = np.array([bsb[k, v] for k in ks]); d = x - np.array([bsb[k, 'orig'] for k in ks])
        print(f'{v}\t{len(ks)}\t{x.mean():+.3f}\t{int((x > 0).sum())}\t{d.mean():+.3f}\t{d.min():+.3f}\t{d.max():+.3f}\t{int((d < 0).sum())}')
    ks = [k for k in KS if (k, 'crop') in bsb]
    if ks: print('same clips as crop, other variants:', {v: round(float(np.mean([bsb[k, v] for k in ks])), 3) for v in ORDER if all((k, v) in bsb for k in ks)})
print('\n== summary: group x variant ==')
summ('flagged', FL); summ('unflagged', UN)
print('\n== summary by original format ==')
for g, KS in (('flagged', FL), ('unflagged', UN)):
    for f in sorted({fmt(k) for k in KS}): summ(f'{g} {f}', [k for k in KS if fmt(k) == f])
print('\n== container and stream tags (ffprobe), all Real_ASMR_easy clips, by format and flag ==')
def tags(k):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path[k]], capture_output=True, text=True, timeout=60).stdout)
    t = {'format.' + n: v for n, v in j['format'].get('tags', {}).items()}
    for s in j['streams']:
        p = s['codec_type'] + '.'
        t.update({p + n: v for n, v in s.get('tags', {}).items()})
        if s['codec_type'] == 'video': t.update({p + n: str(s.get(n)) for n in ('level', 'has_b_frames', 'time_base', 'color_range', 'color_space', 'color_transfer', 'color_primaries', 'chroma_location', 'codec_tag_string', 'refs')})
    return t
easy = sorted(k for k in reals if k.startswith('Real_ASMR_easy/')); TG = {k: tags(k) for k in easy}
for f in sorted({fmt(k) for k in easy}):
    for g in ('flagged', 'unflagged'):
        ks = [k for k in easy if fmt(k) == f and (k in FL) == (g == 'flagged')]
        if not ks: continue
        print(f'{f} | {g} | {len(ks)} clips')
        for n in sorted({n for k in ks for n in TG[k]}):
            vals = collections.Counter(TG[k].get(n, '(absent)') for k in ks)
            if 'creation_time' in n: days = collections.Counter(v[:10] for v in vals.elements()); print(f'    {n}: dates {dict(sorted(days.items()))}, {min(vals)} .. {max(vals)}')
            else: print(f'    {n}: {dict(vals.most_common(4))}')
