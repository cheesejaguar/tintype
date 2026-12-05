"""DIAGNOSTIC-VIDEO-CODEC read-out: recall, real flagged, paired mean logit change, mean bit rate per variant."""
import json, os, statistics as st

R = '/Users/aaron/Code/veracity-scratch/runs/vcodec'
W = '/Volumes/veracity-data/data/vstore/wasitai'
lab = {}
for t in ('manifest.tsv', 'videos_social.tsv'):
    for l in open(f'{W}/{t}'):
        f = l.rstrip('\n').split('\t'); lab[os.path.basename(f[0])] = int(f[1])
V = ['orig', 'messenger', 's848_crf18', 'full_crf30', 'full_crf36', 's848_crf30', 's848_crf36', 's480_crf28',
     's848_hevc30', 's848_vp9_40', 's848_av1_40']


def load(n):
    out = {}
    for l in open(f'{R}/{n}.jsonl'):
        if l.strip():
            r = json.loads(l); out[os.path.basename(r['path'])] = r
    return out


def kbps(n):
    try:
        v = [int(l.rstrip('\n').split('\t')[1].strip(',').split(',')[-1]) for l in open(f'{R}/{n}.probe.tsv')]
        return st.mean(v) / 1000
    except Exception:
        return float('nan')


base = load('orig')
print('| Variant | Mean kbit/s | Recall (of AI) | Real flagged | Mean logit change, AI | Mean logit change, real | Frames median |')
print('|---|---|---|---|---|---|---|')
for n in V:
    try:
        m = load(n)
    except FileNotFoundError:
        continue
    err = [k for k in m if 'logit' not in m[k]]
    if err:
        print(f'| {n} | {kbps(n):.0f} | not scored: {len(err)} of {len(m)} inputs gave a decode error | | | | |'); continue
    ai = [k for k in m if lab.get(k) == 1]; re_ = [k for k in m if lab.get(k) == 0]
    fl = lambda k: m[k]['logit'] > m[k]['threshold_logit']
    rec = sum(map(fl, ai)) / len(ai); fpr = sum(map(fl, re_))
    dA = st.mean(m[k]['logit'] - base[k]['logit'] for k in ai if k in base)
    dR = st.mean(m[k]['logit'] - base[k]['logit'] for k in re_ if k in base)
    fr = sorted(r['frames'] for r in m.values())[len(m) // 2]
    print(f'| {n} | {kbps(n):.0f} | {100*rec:.1f} ({sum(map(fl, ai))}/{len(ai)}) | {fpr}/{len(re_)} | {dA:+.2f} | {dR:+.2f} | {fr} |')
