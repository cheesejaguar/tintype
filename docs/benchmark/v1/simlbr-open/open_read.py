"""Reproduce four published controls and then read one complete SimLBR aggregate."""
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE),str(HERE.parent/'jura-trace')]
import open_run as a
import jura_read as ref

READERS = {
    HERE.parent/'jura-trace/jura_read.py':'e5a48f8cd1242bb2817957ac56a096d4fba0ffd232c32e75dc785bd88d2b9ada',
    HERE.parent/'leaderboard-open/lb_read.py':'8c1ba061dcba2876dc7b5b5e3d5b290632288fee93b394ad3f3d10af780f8db7',
    ROOT/'scripts/benchmark/tpb.py':'2306279088a491efafe8eca6d754424599972bf0ee3ff367ba7087bc3a2aadad',
    ROOT/'docs/results/batch9-gpttrace/scores.tsv.gz':'cb19a550fb82bfc5a0cb17ad264c76324bef0b3912d508c7ec552face7438e6d',
}


def inputs():
    assert all(a.sha(k)==h for k,h in READERS.items())
    for k in ('adapter.py','PROTOCOL.md'):
        assert a.sha(HERE/k)==a.LOCK[k]
    keys,_,_=a.sources(ref.MANIFEST,HERE.parent/'leaderboard-open/check.tsv')
    ref.controls()
    rows=ref.tpb.read_manifest(ref.MANIFEST)
    assert list(dict.fromkeys(ref.key(r) for r in rows))==keys
    return rows,keys


def materialize(rows,records):
    values={x['name']:(a.valid(x,x['name']),x.get('error')) for x in records}
    assert len(values)==len(records)
    keys=[ref.key(r) for r in rows]
    assert set(values)==set(keys)
    return [values[k] for k in keys]


def evidence(directory,hashes,rows,keys):
    known=['inventory.json','checked.json','complete.json','scores.jsonl']
    assert len(hashes)==len(known) and directory.resolve(strict=True)==directory
    for file,sha in zip(known,hashes,strict=True):
        assert a.sha(directory/file)==sha
    info,check,proof=[json.loads((directory/k).read_bytes()) for k in known[:3]]
    assert info['code']==a.sha(HERE/'open_run.py')
    assert info['sources']==a.LOCK and info['lists']==a.LST and info['env']==a.ENV
    assert info['weights']=={k:v[0] for k,v in a.FILES.items()}
    assert info['cutoff']==.5 and info['precision']=='float32' and info['device']=='RTX 5090' and info['batch']==32
    assert info['open']==a.digest(b''.join(bytes.fromhex(k[:64]) for k in keys))
    _,checks,_=a.sources(ref.MANIFEST,HERE.parent/'leaderboard-open/check.tsv')
    assert info['check']==a.digest(b''.join(bytes.fromhex(k[:64]) for k in checks))
    assert check['inventory']==hashes[0] and check['files']==100 and check['direction'] is True
    assert check['changed']==0 and check['repeats']==2 and 0<=check['largest_delta']<.0001
    assert proof['check']==hashes[1] and proof['scores']==hashes[3] and proof['files']==len(keys)
    records=a.decode((directory/known[-1]).read_bytes(),keys)
    blocks={f'{i:05d}.log':a.digest(a.pack(keys[i:i+a.BLOCK],hashes[1],records[i:i+a.BLOCK]))
            for i in range(0,len(keys),a.BLOCK)}
    assert proof['blocks']==blocks
    values=materialize(rows,records)
    meta=dict(inputs=len(keys), paths=len(rows), files=info['open'], control=check,
              cpu=sum(x.get('backend')=='cpu' for x in records),
              errors=sum('error' in x for x in records), blocks=len(blocks),
              adapter=a.LOCK['adapter.py'], program=info['code'],
              evidence=dict(zip(known,hashes,strict=True)))
    return values,meta


def read(directory,*hashes):
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError('Run in isolated mode with assertions')
    path=directory/'result.json'
    assert not path.exists() and not (HERE/'result.json').exists()
    rows,keys=inputs()
    values,meta=evidence(directory,hashes,rows,keys)
    result=ref.stats(rows,values,draws=2000,seed=20261125)
    assert len(result['per_set'])==27 and result['coverage']['files']==24961
    assert result['tp']+result['fn']==13475 and result['tn']+result['fp']==11486
    assert all(math.isfinite(result[k]) for k in ref.lb.KEYS)
    result['receipt']=meta
    raw=(json.dumps({'simlbr':result},allow_nan=False,indent=2)+'\n').encode()
    tmp=path.with_suffix('.json.pending')
    assert tmp.resolve()==tmp and not tmp.is_symlink()
    with tmp.open('wb') as f:
        assert f.write(raw)==len(raw)
        f.flush()
        os.fsync(f.fileno())
    assert tmp.read_bytes()==raw and not path.exists()
    tmp.rename(path)
    print('SimLBR aggregate',a.sha(path),result['coverage'],flush=True)
    if 'DARKROOM_METRICS' in os.environ:
        event=dict(_type='eval', model='SimLBR AIGC', set='TPB v1 open', role='competitor',
                   precision=result['precision'], recall=result['recall'], real_flags=result['fp'])
        with open(os.environ['DARKROOM_METRICS'],'ab') as f:
            f.write(a.encode(event)+b'\n')


if __name__=='__main__':
    assert __debug__ and len(sys.argv)>=2
    if sys.argv[1:]==['controls']:
        inputs()
    else:
        assert sys.argv[1]=='read' and len(sys.argv)==7
        read(Path(sys.argv[2]),*sys.argv[3:])
