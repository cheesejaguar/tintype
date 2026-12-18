"""One RTX 5090 SimLBR pass. Only hashed training fixtures and TPB v1 open."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
END = 1797656400
FILES = {
    'dinov3.safetensors': ('dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179',1212559808),
    'aigc.safetensors': ('0fc5cf6d30cb324ef651bdea4461ddd567569a16a89fca038b8ec839d8f21494',2625988),
    'dinov3.json': ('135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5',745),
    'aigc.json': ('d96ffbe471b1934b331735c07182d4aa1b8f93b3d1f3d2a55d5b0e076c44cbba',142),
}
LOCK = {'open.tsv.gz':'8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011',
        'check.tsv':'e1bda4faf2dc08f76a74a18756ffc1626c2825f08b1c77a4103d623b0c3e0527',
        'adapter.py':'f6508b9bfb524b126cf94a8cd67d33cda834b45d8d823791af0ee3dc76b4ce0e',
        'PROTOCOL.md':'76f47cdf1d162de88fb20304d42dbf332423c575e54e46a4825c7c66ccf1343e'}
LST = {'open':'1305d027c227e5ea62b06627b39914b11bbfb4d398f43c499e5c4ddec47cbfb3',
       'check':'a76e804ec94f3a93f6d9ae4ea341b01682d9bf27c6e1f68b4b71eb6f57f44859'}
ENV = dict(torch='2.14.1+cu130', torchvision='0.29.1+cu130', pillow='13.0.0',
           transformers='5.27.1', safetensors='0.8.0')
BLOCK = 512


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    assert p.resolve(strict=True)==p and p.is_file() and not p.is_symlink()
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def encode(doc):
    return json.dumps(doc, sort_keys=True, separators=(',',':'),allow_nan=False).encode()


def commit(p,data):
    assert p.resolve()==p and p.is_relative_to(HERE) and not p.is_symlink()
    if not p.exists():
        tmp = p.with_suffix(p.suffix+'.pending')
        assert tmp.resolve()==tmp and not tmp.is_symlink()
        with tmp.open('wb') as f:
            assert f.write(data)==len(data)
            f.flush()
            os.fsync(f.fileno())
        assert tmp.read_bytes()==data and not p.exists()
        tmp.rename(p)
    assert p.read_bytes()==data


def guard(extra=0):
    assert HERE==BASE/'simlbr-open-1217' and HERE==Path.cwd().resolve()
    assert not (BASE/'scores/simlbr.jsonl').exists()
    assert time.time()<END-300
    assert shutil.disk_usage(HERE).free > 205_100_000_000+extra


def sources(manifest,fixtures):
    assert sha(manifest)==LOCK['open.tsv.gz'] and sha(fixtures)==LOCK['check.tsv']
    with gzip.open(manifest,'rt',encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))
    assert len(rows)==len({r['path'] for r in rows})==24961
    assert sum(int(r['label']) for r in rows)==13475 and len({r['set'] for r in rows})==27
    keys=list(dict.fromkeys(r['sha256']+Path(r['path']).suffix.lower() for r in rows))
    names,labels,_=zip(*(r.split('\t') for r in fixtures.read_text().splitlines()),strict=True)
    checks=list(names)
    labels=list(map(int,labels))
    assert len(keys)==24957 and len(checks)==len(set(checks))==100
    assert set(labels)=={0,1} and sum(labels)==50
    assert not ({k[:64] for k in keys} & {k[:64] for k in checks})
    for kind,order in (('open',keys),('check',checks)):
        assert all(re.fullmatch(r'[a-f0-9]{64}\.(?:jpg|png|webp|gif)',k) for k in order)
        assert digest(('\n'.join(order)+'\n').encode())==LST[kind]
    return keys,checks,labels


def verified(p):
    assert sha(p)==p.name[:64]
    return bytes.fromhex(p.name[:64])


def scan(kind,keys):
    root=BASE/kind
    assert root.resolve(strict=True)==root and kind in ('check','open')
    assert sha(BASE/'lists'/(kind+'.txt'))==LST[kind]
    assert set(keys)=={p.name for p in root.iterdir()}
    with ThreadPoolExecutor(4) as threads:
        raw=b''.join(threads.map(verified,[root/k for k in keys]))
    return digest(raw)


def weights():
    for key,(h,size) in FILES.items():
        assert (HERE/key).stat().st_size==size and sha(HERE/key)==h


def code():
    assert all(sha(HERE/file)==h for file,h in LOCK.items())
    assert {k:version(k) for k in ENV}==ENV
    return dict(code=sha(Path(__file__).resolve()),sources=LOCK,lists=LST,env=ENV,device='RTX 5090',
                weights={k:v[0] for k,v in FILES.items()},batch=32,precision='float32',cutoff=.5)


def valid(row,key):
    assert row['name']==key
    if 'error' in row:
        assert set(row)=={'name','error'} and row['error'] in ('decode','out of memory')
        return 0.0
    assert set(row)=={'name','logit','score','backend'} and row['backend'] in ('cuda','cpu')
    z,score=row['logit'],row['score']
    assert type(z) is float and math.isfinite(z) and type(score) is float and 0<=score<=1
    assert abs(score-1/(1+math.exp(-max(-100.,min(100.,z)))))<2e-7
    return score


def decode(raw,keys):
    assert raw.endswith(b'\n')
    rows=[json.loads(line) for line in raw.splitlines()]
    assert len(rows)==len(keys) and len(set(keys))==len(keys)
    for row,k in zip(rows,keys,strict=True):
        valid(row,k)
    assert b''.join(encode(r)+b'\n' for r in rows)==raw
    return rows


def pack(keys,stamp,records):
    raw=b''.join(encode(r)+b'\n' for r in records)
    decode(raw,keys)
    note=encode(dict(inputs=digest(encode(keys)),stamp=stamp,result=digest(raw)))
    return note+b'\n'+raw


def unpack(keys,stamp,blob):
    note,raw=blob.split(b'\n',1)
    assert note==encode(dict(inputs=digest(encode(keys)),stamp=stamp,result=digest(raw)))
    decode(raw,keys)
    return raw


def score(keys,stamp,adapter):
    blocks=HERE/'blocks'
    assert blocks.resolve()==blocks
    blocks.mkdir(exist_ok=True)
    model=adapter.Detector()
    records,proof=[],{}
    with ThreadPoolExecutor(4) as pool:
        for i in range(0,len(keys),BLOCK):
            guard()
            group=keys[i:i+BLOCK]
            path=blocks/f'{i:05d}.log'
            assert path.resolve()==path and not path.is_symlink()
            if not path.exists():
                result=list(adapter.batches(BASE/'open',group,model,pool))
                commit(path,pack(group,stamp,result))
            blob=path.read_bytes()
            records.append(unpack(group,stamp,blob))
            proof[path.name]=digest(blob)
            print('Complete',i+len(group),'of',len(keys),flush=True)
    assert set(proof)=={p.name for p in blocks.glob('*.log')}
    return b''.join(records),proof


def main(action):
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError('Run in isolated mode with assertions')
    assert action in ('inventory','smoke','score')
    guard(sum(f[1] for f in FILES.values()) if action=='inventory' else 0)
    inv,smoke,proof=(HERE/f for f in ('inventory.json','checked.json','complete.json'))
    assert not proof.exists()
    keys,checks,labels=sources(HERE/'open.tsv.gz',HERE/'check.tsv')
    info=code()
    if action=='inventory':
        assert not inv.exists() and not smoke.exists()
        assert all(not (HERE/f).exists() for f in FILES)
        info['check']=scan('check',checks)
        info['open']=scan('open',keys)
        commit(inv,encode(info))
        print('Verified 24,957 open inputs, 100 distinct fixtures and software',sha(inv))
        return
    note=json.loads(inv.read_bytes())
    assert note==dict(info,check=digest(b''.join(bytes.fromhex(k[:64]) for k in checks)),
                      open=digest(b''.join(bytes.fromhex(k[:64]) for k in keys)))
    weights()
    os.environ.update(CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
    sys.path.insert(0,str(HERE))
    import adapter
    adapter.setup()
    assert adapter.BATCH==32
    if action=='smoke':
        assert not smoke.exists() and not (HERE/'blocks').exists()
        assert scan('check',checks)==note['check']
        result=adapter.check(BASE/'check',checks,labels)
        commit(smoke,encode(dict(result,inventory=sha(inv))))
        print('Training fixtures passed',result,sha(smoke))
        return
    checked=json.loads(smoke.read_bytes())
    assert checked['inventory']==sha(inv) and checked['files']==100 and checked['direction'] is True
    assert checked['repeats']==2 and checked['changed']==0 and 0<=checked['largest_delta']<.0001
    assert scan('open',keys)==note['open']
    stamp=sha(smoke)
    raw,blocks=score(keys,stamp,adapter)
    weights()
    assert code()==info and sha(smoke)==stamp
    decode(raw,keys)
    out=HERE/'scores.jsonl'
    commit(out,raw)
    commit(proof,encode(dict(check=stamp,scores=sha(out),blocks=blocks,files=len(keys))))
    print('Sealed',len(keys),'inputs',sha(proof),flush=True)


if __name__=='__main__':
    main(*sys.argv[1:])
