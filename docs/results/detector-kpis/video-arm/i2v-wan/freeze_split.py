"""PROTOCOL-I2V-WAN (d89d0fde): video blind assignment by source photo, near-duplicate grouping,
TPB v1 SHA-256 overlap, and the frozen lists. Reads pool.jsonl (artist, date) and wiki.jsonl (fetched files).
Writes blind-photos.frozen.tsv.gz (pageid, sha256) and train-photos.tsv / blind-photos-gen.tsv in generation order."""
import datetime as dt, gzip, hashlib, json, subprocess, sys
from pathlib import Path

VER = '/Users/aaron/.codex/worktrees/afe8/veracity'
pool = {r['pageid']: r for r in map(json.loads, open(sys.argv[1], encoding='utf-8'))}
got = {r['pageid']: r for r in map(json.loads, open(sys.argv[2], encoding='utf-8'))}
out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)


def tpb(split):
    b = subprocess.run(['git', '-C', VER, 'show', f'bench/tpb-v1:docs/benchmark/v1/{split}.tsv.gz'],
                       capture_output=True, check=True).stdout
    return {l.split('\t')[8] for l in gzip.decompress(b).decode().splitlines()[1:]}


tp = tpb('blind') | tpb('open')
hit = [p for p, r in got.items() if r['sha256'] in tp]
print(f'fetched {len(got)}; in TPB v1 (blind or open) by SHA-256: {len(hit)}')
for p in hit:
    got.pop(p)
dup_sha = {}
for p, r in got.items():
    dup_sha.setdefault(r['sha256'], []).append(p)

assigned = {p: int(hashlib.sha256(f'i2v-wan-blind-v1:{p}'.encode()).hexdigest()[:8], 16) / 2**32 < 0.2 for p in got}

# union-find groups: same artist with dates within one day, or dHash distance <= 6, or identical SHA-256
par = {p: p for p in got}


def f(x):
    while par[x] != x:
        par[x] = par[par[x]]; x = par[x]
    return x


def date(p):
    try:
        return dt.datetime.fromisoformat(pool[p]['date'][:19])
    except Exception:
        return None


ids = sorted(got)
for i, a in enumerate(ids):
    for b in ids[i + 1:]:
        close = bin(int(got[a]['dhash'], 16) ^ int(got[b]['dhash'], 16)).count('1') <= 6
        if not close and pool[a].get('artist') and pool[a].get('artist') == pool[b].get('artist'):
            da, db = date(a), date(b)
            close = da is not None and db is not None and abs((da - db).total_seconds()) <= 86400
        if close or got[a]['sha256'] == got[b]['sha256']:
            par[f(a)] = f(b)
groups = {}
for p in ids:
    groups.setdefault(f(p), []).append(p)
blind = {p for g in groups.values() if all(assigned[q] for q in g) for p in g}
moved = sum(assigned[p] for p in ids) - len(blind)
print(f'blind-assigned {sum(assigned.values())}; groups {len(groups)}; moved to training by grouping {moved}; '
      f'blind photos {len(blind)}; training photos {len(ids) - len(blind)}')


def order(ps):
    return sorted(ps, key=lambda p: hashlib.sha256(str(p).encode()).hexdigest())


bl = order(blind); tr = order(set(ids) - blind)
with gzip.open(out / 'blind-photos.frozen.tsv.gz', 'wt') as fo:
    fo.write('pageid\tsha256\n')
    for p in sorted(blind):
        fo.write(f'{p}\t{got[p]["sha256"]}\n')
for name, ps in (('train-photos.tsv', tr), ('blind-photos-gen.tsv', bl)):
    with open(out / name, 'w') as fo:
        fo.write('pageid\tsha256\twidth\theight\tlicence\tartist\n')
        for p in ps:
            r = got[p]; q = pool[p]
            fo.write(f'{p}\t{r["sha256"]}\t{r["width"]}\t{r["height"]}\t{q.get("licence")}\t{q.get("artist")}\n')
print('frozen; first train', tr[:3], 'generation sizes: train', min(1000, len(tr)), 'blind', min(300, len(bl)))
