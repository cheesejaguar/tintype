"""One read: Skyra-RL (run here) against Tintype's stored ViF-Bench decisions (PROTOCOL-VIF-SKYRA.md).
python vif_skyra_read.py <vif list.tsv> <skyra.jsonl> <shipped.jsonl> <varm_vb6_vif.tsv> <varm_vm11_vif.tsv> <skyra repo root> [durations tsv]
Keys are paths relative to source_videos/ ('Real/x.mp4', 'Fake/<generator>/x.mp4')."""
import collections, json, os, sys
import numpy as np
lst, sk, fs, fb, fm, repo = sys.argv[1:7]; durf = sys.argv[7] if len(sys.argv) > 7 else None
THR, BCUT, CCUT, SA, SB, SC, CUT6, CUT11 = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643, -0.4176, -0.5154
rel = lambda p: p.replace('\\', '/').split('source_videos/')[1]
clips = [rel(l.split('\t')[0]) for l in open(lst, encoding='utf-8') if l.strip()]
gen = lambda k: 'Real' if k.startswith('Real/') else k.split('/')[1]
name = lambda k: k.rsplit('/', 1)[1]
ship = {rel(r['path']): r for r in map(json.loads, open(fs, encoding='utf-8'))}
g = collections.defaultdict(list)
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[rel(f[3])].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {rel(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
a = {k: r['logit'] - THR for k, r in ship.items() if r.get('logit') is not None}
def fused(k, terms):
    t = [d[k] / s for d, s in terms if k in d]; return float(np.mean(t)) if t else None
S = {}
for line in open(sk, encoding='utf-8'):
    r = json.loads(line); S[r['key']] = r
missing = [k for k in clips if k not in S]
ans = collections.Counter(S[k]['answer'] for k in clips if k in S)
print('clips', len(clips), '| Skyra answers', dict(ans), '| clips with no Skyra row', len(missing))
SYS = {
    'Skyra-RL as run here (unparsed counted as Fake, as the repo does)': {k: (k in S and S[k]['answer'] != 'Real') for k in clips},
    'Skyra-RL as run here (unparsed counted as wrong)': {k: (k in S and (S[k]['answer'] == 'Fake' if S[k]['answer'] in ('Fake', 'Real') else gen(k) == 'Real')) for k in clips},
    'Tintype shipped v0.3.0': {k: bool(k in ship and ship[k].get('verdict') == 'ai-generated') for k in clips},
    'Tintype fused V6': {k: (fused(k, [(a, SA), (b, SB)]) or -9) > CUT6 for k in clips},
    'Tintype fused V11': {k: (fused(k, [(a, SA), (b, SB), (c, SC)]) or -9) > CUT11 for k in clips},
}
real = [k for k in clips if gen(k) == 'Real']; rname = {name(k): k for k in real}; ridx = {k: i for i, k in enumerate(real)}
G = sorted({gen(k) for k in clips} - {'Real'})
fakes = {x: [k for k in clips if gen(k) == x] for x in G}
pairs = {x: [rname[name(k)] for k in fakes[x] if name(k) in rname] for x in G}
def metrics(flag, wa=None, fidx=None):
    acc, f1, rec = [], [], []
    for x in G:
        fk = fakes[x] if fidx is None else [fakes[x][i] for i in fidx[x]]
        rl = pairs[x]; w = np.ones(len(rl)) if wa is None else np.array([wa[ridx[k]] for k in rl], float)
        R = np.mean([flag[k] for k in fk]); FP = float(np.dot(w, [flag[k] for k in rl]) / w.sum()) if w.sum() else 0.0
        P = R / (R + FP) if R + FP else 0.0; F = 2 * P * R / (P + R) if P + R else 0.0
        acc.append((R + 1 - FP) / 2); f1.append(F); rec.append(R)
    return np.array(acc), np.array(f1), np.array(rec)
base = {n: metrics(f) for n, f in SYS.items()}
print('\nper generator: recall % (and authentic flagged among its pairs is common to the mean below)')
print(f"{'generator':26s} " + ' '.join(f'{n.split(" (")[0][:22]:>22s}' for n in SYS))
for j, x in enumerate(G): print(f'{x:26s} ' + ' '.join(f'{100 * base[n][2][j]:22.2f}' for n in SYS))
dur = {}
if durf and os.path.exists(durf):
    for l in open(durf, encoding='utf-8'):
        f = l.rstrip('\n').split('\t')
        if f[1] != 'None': dur[rel(f[0])] = round(float(f[1]), 2)
print('\nMEANS over the 19 generators, and authentic clips flagged of', len(real))
for n, f in SYS.items():
    A, F, Rc = base[n]; fl = sum(f[k] for k in real)
    s = f'{n}: accuracy {100 * A.mean():.2f}  recall {100 * Rc.mean():.2f}  F1 {100 * F.mean():.2f}  | authentic flagged {fl}'
    if dur: s += f'  (of the {sum(dur.get(k) == 5.06 for k in real)} at 5.06 s: {sum(f[k] for k in real if dur.get(k) == 5.06)}; of the {sum(dur.get(k) != 5.06 for k in real)} others: {sum(f[k] for k in real if dur.get(k) != 5.06)})'
    print(s)
rng = np.random.default_rng(20261125); draws = []
for _ in range(2000):
    wa = np.bincount(rng.integers(0, len(real), len(real)), minlength=len(real)); fi = {x: rng.integers(0, len(fakes[x]), len(fakes[x])) for x in G}
    draws.append({n: [m.mean() for m in metrics(f, wa, fi)[:2]] for n, f in SYS.items()})
sky = 'Skyra-RL as run here (unparsed counted as Fake, as the repo does)'
print('\nTintype minus Skyra-RL as run here, mean accuracy and mean F1, 95% paired bootstrap (2,000 draws):')
for n in [k for k in SYS if k.startswith('Tintype')]:
    out = []
    for i, m in enumerate(('accuracy', 'F1')):
        d = np.array([dr[n][i] - dr[sky][i] for dr in draws]) * 100; lo, hi = np.percentile(d, [2.5, 97.5])
        out.append((m, 100 * (base[n][i].mean() - base[sky][i].mean()), lo, hi))
    verdict = 'Tintype ahead' if all(lo > 0 for _, _, lo, _ in out) else ('Tintype behind' if all(hi < 0 for _, _, _, hi in out) else 'not separated')
    print(f'  {n}: ' + '; '.join(f'{m} {d:+.2f} ({lo:+.2f} to {hi:+.2f})' for m, d, lo, hi in out) + f'  -> {verdict}')
print('\ngenerated clips, Skyra-RL against Tintype shipped / V6: both right, only Skyra, only Tintype, both wrong')
allf = [k for x in G for k in fakes[x]]
for n in ('Tintype shipped v0.3.0', 'Tintype fused V6'):
    s, t = SYS[sky], SYS[n]; print(f'  {n}:', sum(s[k] and t[k] for k in allf), sum(s[k] and not t[k] for k in allf), sum(t[k] and not s[k] for k in allf), sum(not s[k] and not t[k] for k in allf))
sys.path.insert(0, os.path.join(repo, 'eval', 'inference_end2end'))
from eval_vifbench import compute_paired_metrics
res = [{'video_id': ('real/' if gen(k) == 'Real' else gen(k) + '/') + name(k), 'aigc_model_name': 'real' if gen(k) == 'Real' else gen(k), 'gt': 'Real' if gen(k) == 'Real' else 'Fake', 'answer': S[k]['answer']} for k in clips if k in S]
print("\nCross-check with the repo's own scorer (eval_vifbench.compute_paired_metrics):")
m = compute_paired_metrics(res); print('  repo average:', m.get('average'))
