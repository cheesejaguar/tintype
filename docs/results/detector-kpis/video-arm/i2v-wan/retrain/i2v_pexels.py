"""PROTOCOL-I2V-WAN amendment 5: Pexels training (1,060) and blind (300) clips from open-sora-pexels-subset series 5000_0.
Training: shards 9.. (never past 39); blind: shards 40..; shard order then tar order; .mp4 only.
Drops a clip whose name is in pexels/pexelsb/pexelsc or whose SHA-256 matches a pexelsc source. Resumable.
  python i2v_pexels.py   (on the 5090, A:/tintype-train venv)
"""
import hashlib, os, tarfile, json
from huggingface_hub import hf_hub_download
OUT = 'X:/tintype-i2v/pexels'; FR = 'A:/tintype-train/data/varm-frames'; PC = 'A:/tintype-train/data/video-arm/pexelsc'
os.makedirs(OUT, exist_ok=True)
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
names = set()
for s in ('pexels', 'pexelsb', 'pexelsc'):
    for l in open(f'{FR}/{s}/manifest.tsv', encoding='utf-8'):
        f = l.rstrip('\n').split('\t')
        if len(f) >= 4: names.add(os.path.basename(f[3]))
hp = f'{OUT}/pexelsc-sha.json'
if os.path.exists(hp): shas = set(json.load(open(hp)))
else:
    shas = set(sha(os.path.join(a, f)) for a, _, fs in os.walk(PC) for f in fs if f.endswith('.mp4'))
    json.dump(sorted(shas), open(hp, 'w'))
print('exclusion:', len(names), 'names,', len(shas), 'pexelsc hashes', flush=True)
def take(split, first, last, want):
    d = f'{OUT}/{split}'; os.makedirs(d, exist_ok=True); lst = f'{OUT}/{split}-list.tsv'
    rows = [l.rstrip('\n').split('\t') for l in open(lst, encoding='utf-8')] if os.path.exists(lst) else []
    done_shards = set(int(r[1]) for r in rows); drops = 0
    for i in range(first, last + 1):
        if len(rows) >= want: break
        if i in done_shards and os.path.exists(f'{d}/{i}.done'): continue
        rows = [r for r in rows if int(r[1]) != i]
        fn = f'videos/5000_0_shard_{i:04d}.tar'
        for attempt in range(8):
            try: p = hf_hub_download('zengxianyu/open-sora-pexels-subset', fn, repo_type='dataset', local_dir=OUT + '/_tar'); break
            except Exception as e: print('retry', i, repr(e)[:120], flush=True)
        else: raise SystemExit(f'shard {i} failed')
        with tarfile.open(p) as t:
            for m in t.getmembers():
                if len(rows) >= want: break
                if not m.isfile() or not m.name.lower().endswith('.mp4'): continue
                b = os.path.basename(m.name)
                if b in names: drops += 1; print('drop name', i, b, flush=True); continue
                dst = f'{d}/{b}'
                with t.extractfile(m) as src, open(dst, 'wb') as o: o.write(src.read())
                h = sha(dst)
                if h in shas: os.remove(dst); drops += 1; print('drop sha', i, b, flush=True); continue
                rows.append([str(len(rows)), str(i), b, h])
        os.remove(p); open(f'{d}/{i}.done', 'w').close()
        with open(lst, 'w', encoding='utf-8') as o:
            for r in rows: o.write('\t'.join(r) + '\n')
        print(split, 'shard', i, 'total', len(rows), flush=True)
    print(split, 'DONE', len(rows), 'clips, drops', drops, flush=True)
take('train', 9, 39, 1060)
take('blind', 40, 63, 300)
print('ALLDONE', flush=True)
