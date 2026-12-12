"""Descriptive breakdown after the read: by source family, and ranking measures on raw scores. No decision. Run from veracity-scratch."""
import json,csv,gzip,numpy as np,math
R='runs/leaderboard-open/'; H='leaderboard-open/docs/benchmark/v1/'
rows=list(csv.DictReader(gzip.open(H+'open.tsv.gz','rt',newline=''),delimiter='\t',quoting=csv.QUOTE_NONE))
nm=[r['sha256']+'.'+r['path'].rsplit('.',1)[-1].lower() for r in rows]; y=np.array([int(r['label']) for r in rows]); st=np.array([r['set'] for r in rows])
grp=np.array(['classic' if s.startswith('classic') else 'sofake' if s.startswith('sofake') else 'aigibench' for s in st])
def rk(v):
    p,n=v[y==1],np.sort(v[y==0]); t=n[::-1][int(.01*len(n))]
    return 100*(p>t).mean(), (np.searchsorted(n,p,'left')+np.searchsorted(n,p,'right')).sum()/(2*len(p)*len(n)), (n>=1).sum(), t
D='raiw smaug bsf dffreq detectra freqnet fatformer spai rine npr clip resnet50 dmimage univfd'.split()
print('detector   R@1 score/raw   AUROC score/raw   reals at exactly 1.0 | real flagged % / recall % : aigibench, classic, sofake')
for d in D:
    by={r['name']:r for r in map(json.loads,open(R+d+'.jsonl',encoding='utf-8'))}
    s=np.array([by[n]['score'] for n in nm]); w=[by[n]['raw'] for n in nm]
    w=np.array([x if not isinstance(x,dict) else x['p'] for x in w]) if d!='smaug' else s
    a,b=rk(s),rk(w)
    g='  '.join(f"{100*(s[(grp==k)&(y==0)]>.5).mean():5.1f}/{100*(s[(grp==k)&(y==1)]>.5).mean():5.1f}" for k in ('aigibench','classic','sofake'))
    print(f'{d:9} {a[0]:6.2f}/{b[0]:6.2f}  {a[1]:.4f}/{b[1]:.4f}  {a[2]:5d} | {g}')
print({k:(int(((grp==k)&(y==0)).sum()),int(((grp==k)&(y==1)).sum())) for k in ('aigibench','classic','sofake')})
for d in ('spai','clip','fatformer'):
    by={r['name']:r['score'] for r in map(json.loads,open(R+d+'.jsonl',encoding='utf-8'))}; s=np.array([by[n] for n in nm])
    print(d,' '.join(f"{k.replace('aigibench-','a:').replace('classic-','c:')} {100*(s[(st==k)&(y==0)]>.5).mean() if ((st==k)&(y==0)).any() else float('nan'):.0f}/{100*(s[(st==k)&(y==1)]>.5).mean() if ((st==k)&(y==1)).any() else float('nan'):.0f}" for k in sorted(set(st))))
