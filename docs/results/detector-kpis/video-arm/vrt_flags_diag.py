"""Post-hoc diagnostic of the V11 candidate's flags on Video Reality Test real clips. Fits nothing.
python vrt_flags_diag.py <cliplist.tsv> <shipped_v030_cpu.jsonl> <vb6 frame scores tsv> <vm11 scores tsv> <mediainfo.tsv>
Same constants and fused rule as vrt_read.py."""
import collections, csv, json, sys
import numpy as np
lst, f30, fb, fm, mi = sys.argv[1:6]
THR, BCUT, CCUT, SA, SB, SC, CUT = 1.6208, 4.9235, 7.5547, 1.4165, 3.6095, 4.7643, -0.5154
key = lambda p: p.replace('\\', '/').split('video-reality-test/')[-1]
rows = list(csv.DictReader(open(lst, encoding='utf-8'), delimiter='\t'))
j30 = {key(r['path']): r for r in map(json.loads, open(f30, encoding='utf-8'))}
a = {k: r['logit'] - THR for k, r in j30.items() if r.get('logit') is not None}
g = collections.defaultdict(list)
for l in open(fb, encoding='utf-8'):
    f = l.rstrip('\n').split('\t'); g[key(f[3])].append(float(f[4]))
b = {k: float(np.mean(v)) - BCUT for k, v in g.items()}
c = {key(f[0]): (float(f[1]) + float(f[2])) / 2 - CCUT for f in (l.rstrip('\n').split('\t') for l in open(fm, encoding='utf-8'))}
media = {key(r['path']): r for r in csv.DictReader(open(mi, encoding='utf-8'), delimiter='\t')}
T = {'a': (a, SA), 'b': (b, SB), 'c': (c, SC)}
def terms(k): return {n: d[k] / s for n, (d, s) in T.items() if k in d}
def fused(k, drop=None):
    t = [v for n, v in terms(k).items() if n != drop]; return float(np.mean(t)) if t else None
def flag(k, drop=None): v = fused(k, drop); return v is not None and v > CUT
K = [key(r['path']) for r in rows]; lab = {key(r['path']): r['label'] for r in rows}; dif = {key(r['path']): r['difficulty'] for r in rows}
reals = [k for k in K if lab[k] == '0']; fakes = [k for k in K if lab[k] == '1']
fl = [k for k in reals if flag(k)]; un = [k for k in reals if not flag(k)]
print('real clips', len(reals), 'flagged', len(fl), '| by difficulty', dict(collections.Counter(dif[k] for k in fl)))
def fps(m): n, d = m['avg_frame_rate'].split('/'); return float(n) / float(d) if float(d) else 0.0
def props(k):
    m = media[k]; pk = int(m['video_packets']); dur = float(m['duration_s'])
    return dict(w=int(m['width']), h=int(m['height']), fps=fps(m), dur=dur, packets=pk, kbps=int(m['bytes']) * 8 / 1000 / max(dur, 1e-9),
                vcodec=m['vcodec'], profile=m['profile'], pix=m['pix_fmt'], brand=m['major_brand'], acodec=m['acodec'] or 'none',
                lt16=pk < 16, lt96=pk < 96, sh_frames=j30[k].get('frames'), sh_expected=j30[k].get('frames_expected'), nb=len(g.get(k, [])))
print('\n== flagged real clips: terms, fused value, leave-one-out fused values ==')
print('clip\tdifficulty\ta/sa\tb/sb\tc/sc\tfused\tlargest\twithout_a\twithout_b\twithout_c\tWxH\tfps\tdur_s\tpackets\tkbps\tvcodec/profile\tbrand\taudio')
for k in sorted(fl, key=lambda k: -fused(k)):
    t = terms(k); p = props(k); big = max(t, key=t.get)
    print('\t'.join([k, dif[k]] + [f'{t.get(n, float("nan")):+.3f}' for n in 'abc'] + [f'{fused(k):+.3f}', big] +
                    [f'{fused(k, n):+.3f}' + ('*' if not flag(k, n) else '') for n in 'abc'] +
                    [f'{p["w"]}x{p["h"]}', f'{p["fps"]:.2f}', f'{p["dur"]:.1f}', str(p['packets']), f'{p["kbps"]:.0f}', f'{p["vcodec"]}/{p["profile"]}', p['brand'], p['acodec']]))
print('(* = that leave-one-out value is at or under the cutoff, so the clip is no longer flagged)')
print('\nterms positive (own cutoff exceeded) among flagged reals:', {n: sum(terms(k).get(n, -9) > 0 for k in fl) for n in 'abc'})
print('largest term among flagged reals:', dict(collections.Counter(max(terms(k), key=terms(k).get) for k in fl)))
print('\n== term means: flagged vs unflagged reals, by difficulty ==')
for d in ('hard', 'easy'):
    for name, S in (('flagged', fl), ('unflagged', un)):
        S = [k for k in S if dif[k] == d]
        if S: print(d, name, 'n', len(S), {n: round(float(np.mean([terms(k)[n] for k in S if n in terms(k)])), 3) for n in 'abc'})
print('\n== properties: flagged vs unflagged reals ==')
for d in ('hard', 'easy', 'all'):
    for name, S in (('flagged', fl), ('unflagged', un)):
        S = [k for k in S if d == 'all' or dif[k] == d]
        if not S: continue
        P = [props(k) for k in S]; med = lambda f: float(np.median([p[f] for p in P]))
        print(f'{d} {name} n {len(S)}: median long side {np.median([max(p["w"], p["h"]) for p in P]):.0f} short side {np.median([min(p["w"], p["h"]) for p in P]):.0f} fps {med("fps"):.1f} dur {med("dur"):.1f}s packets {med("packets"):.0f} kbps {med("kbps"):.0f} | <16 frames {sum(p["lt16"] for p in P)} <96 frames {sum(p["lt96"] for p in P)} | shipped frames<expected {sum((p["sh_frames"] or 0) < (p["sh_expected"] or 0) for p in P)}')
        for f in ('vcodec', 'profile', 'pix', 'brand', 'acodec'): print('   ', f, dict(collections.Counter(p[f] for p in P)))
        print('    size', dict(collections.Counter(f'{p["w"]}x{p["h"]}' for p in P).most_common(6)), 'fps', dict(collections.Counter(round(p['fps'], 2) for p in P).most_common(5)))
print('\n== dropping one term (same cutoff, mean of the remaining two; not a registered rule) ==')
def tally(drop):
    fr = {d: sum(flag(k, drop) for k in reals if dif[k] == d) for d in ('hard', 'easy')}; tp = sum(flag(k, drop) for k in fakes)
    return fr, tp
for drop in (None, 'a', 'b', 'c'):
    fr, tp = tally(drop); print(f'drop {drop}: real flagged hard {fr["hard"]}/100 easy {fr["easy"]}/48, generated found {tp}/{len(fakes)} ({100 * tp / len(fakes):.1f}%)')
print('single terms at their own cutoffs (term > 0):')
for n in 'abc':
    d0 = T[n][0]; print(f'  {n} alone: real flagged hard {sum(d0.get(k, -9) > 0 for k in reals if dif[k] == "hard")}/100 easy {sum(d0.get(k, -9) > 0 for k in reals if dif[k] == "easy")}/48, generated found {sum(d0.get(k, -9) > 0 for k in fakes)}/{len(fakes)}')
