"""Split for PILOT-V7.md: pairs with md5(name) % 5 == 0 are held out.  python pilot7_split.py <rel.tsv> <data root> <tag>
Writes <root>/pilot7-<tag>-train.rel.tsv and <root>/pilot7-<tag>-held/manifest.tsv (paths relative to that folder)."""
import hashlib, os, sys
rel, root, tag = sys.argv[1:4]; os.makedirs(f'{root}/pilot7-{tag}-held', exist_ok=True); n = [0, 0]
with open(f'{root}/pilot7-{tag}-train.rel.tsv', 'w', encoding='utf-8') as tr, open(f'{root}/pilot7-{tag}-held/manifest.tsv', 'w', encoding='utf-8') as he:
    for l in open(rel, encoding='utf-8'):
        f = l.rstrip('\n').split('\t'); held = int(hashlib.md5(os.path.basename(f[3]).encode()).hexdigest(), 16) % 5 == 0; n[held] += 1
        if held: he.write('\t'.join(['../' + f[0]] + f[1:]) + '\n')
        else: tr.write(l)
print(tag, 'train rows', n[0], 'held rows', n[1])
