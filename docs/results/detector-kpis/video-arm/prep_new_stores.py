"""On the 5090: manifests and training frames for the new stores, then the joined training manifest.

  python prep_new_stores.py            # run from A:/tintype-train; needs extract_frames.py beside it
"""
import glob, os, subprocess, sys, zipfile
R = 'A:/tintype-train/data'; VID = ('.mp4', '.mov', '.webm', '.mkv'); here = os.path.dirname(os.path.abspath(__file__))
def vids(d): return sorted(os.path.relpath(os.path.join(a, f), d).replace('\\', '/') for a, _, fs in os.walk(d) for f in fs if f.lower().endswith(VID) and not f.startswith('._') and '.cache' not in a)
def store(name, label, gen):
    d = f'{R}/video-arm/{name}'
    if not os.path.isdir(d): print('missing', name, flush=True); return
    fs = vids(d)
    with open(d + '/manifest.tsv', 'w', encoding='utf-8') as m:
        for f in fs: m.write(f'{f}\t{label}\t{gen(f)}\t{name}\n')
    print(name, len(fs), 'clips', flush=True)
    subprocess.run([sys.executable, here + '/extract_frames.py', d, f'{R}/varm-frames/{name}'], env=dict(os.environ, JOBS='12'), check=True)
k = f'{R}/video-arm/kling'
for z in sorted(glob.glob(k + '/resource_*.zip')):
    if not os.path.exists(z + '.done'):
        zipfile.ZipFile(z).extractall(k + '/' + os.path.basename(z)[:-4]); open(z + '.done', 'w').close()
store('graftset', 1, lambda f: 'graftset-' + f.split('/')[-2])
store('veo3', 1, lambda f: 'veo3')
store('seedance2', 1, lambda f: 'seedance2')
store('kling', 1, lambda f: 'kling')
store('pexelsc', 0, lambda f: 'pexels')
n = 0
with open(f'{R}/varm-train.rel.tsv', 'w', encoding='utf-8') as o:
    for d in sorted(os.listdir(f'{R}/varm-frames')):
        m = f'{R}/varm-frames/{d}/manifest.tsv'
        if d.startswith('._') or not os.path.exists(m): continue
        c = 0
        for l in open(m, encoding='utf-8'):
            f = l.rstrip('\n').split('\t')
            if len(f) < 4: continue
            o.write(f'varm-frames/{d}/{f[0]}\t{f[1]}\t{f[2]}\t{f[3]}\n'); c += 1
        print(d, c, 'frames', flush=True); n += c
print('train manifest', n, flush=True)
