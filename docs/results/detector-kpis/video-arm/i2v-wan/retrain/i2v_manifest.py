"""PROTOCOL-I2V-WAN training manifests (amendment 5's codec weight rule). Run on the 5090 from A:/tintype-train.
  python i2v_manifest.py
Writes data/i2v-train.rel.tsv (V-S-I2V) and data/i2v-train-c.rel.tsv (V-S-I2V-C) and prints counts and shares."""
import collections, os
R = 'A:/tintype-train/data'
SHIPPED = ['aigvd', 'aigvd2', 'aigvd3', 'aigvd4', 'animation', 'cartoons', 'gameplay', 'genbuster', 'genvideo100k',
           'k400', 'k400b', 'k400c', 'pexels', 'pexelsb', 'rapidata', 'ucf101', 'vidguard']
def store(name):
    rows = []
    for l in open(f'{R}/varm-frames/{name}/manifest.tsv', encoding='utf-8'):
        f = l.rstrip('\n').split('\t')
        if len(f) >= 4: rows.append(f'varm-frames/{name}/{f[0]}\t{f[1]}\t{f[2]}\t{f[3]}')
    return rows
base = []; per = {}
for s in SHIPPED: r = store(s); per[s] = len(r); base += r
print('shipped stores', len(SHIPPED), 'frames', len(base), '(PROTOCOL.md: 266,605)')
new = store('wani2v') + store('pexelsd'); per['wani2v'] = sum(1 for x in new if x.startswith('varm-frames/wani2v/')); per['pexelsd'] = len(new) - per['wani2v']
main = base + new
lab = lambda x: x.split('\t')[1]
N = collections.Counter(lab(x) for x in main)
with open(f'{R}/i2v-train.rel.tsv', 'w', encoding='utf-8') as o: o.write('\n'.join(main) + '\n')
print('V-S-I2V frames', len(main), 'by label', dict(N), 'per store', per)
cod = {'1': store('wani2v-codec'), '0': store('pexelsd-codec')}
out = list(main)
for y in ('1', '0'):
    C = len(cod[y]); r = round(0.3 * N[y] / (0.7 * C)); out += cod[y] * r
    share = r * C / (N[y] + r * C)
    print(f'label {y}: other rows {N[y]}, codec rows {C}, repeat r = {r}, codec share {share:.4f}', '' if abs(share - 0.30) <= 0.02 else 'OUT OF 0.30 +- 0.02')
with open(f'{R}/i2v-train-c.rel.tsv', 'w', encoding='utf-8') as o: o.write('\n'.join(out) + '\n')
print('V-S-I2V-C frames', len(out), 'by label', dict(collections.Counter(lab(x) for x in out)))
