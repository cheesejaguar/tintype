"""Supplementary footprints only. Reject any discrepancy with historical coverage."""
from pathlib import Path
import csv
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import ready
from assets import (BASE, TT, REF, GPT, WEIGHT, DEST, ORIG, RAM, MODELS, TIMER, TAGS, CODES)
import gate

W = DEST/'w'
BSF = DEST/'bsf'
HEADER = 'round detector rows peak_mb load1 gpu_before'.split()


def configuration(tag,which):
    env={**os.environ,'HF_HUB_OFFLINE':'1','PYTORCH_ENABLE_MPS_FALLBACK':'0'}
    cache=DEST/'cache'/tag
    assert cache.resolve()==cache
    cache.mkdir(parents=True,exist_ok=True)
    if tag in TAGS[:4]:
        env['TINTYPE_GPU_CACHE']=str(cache)
    out=None
    if tag=='tintype':
        env['TINTYPE_MODEL_DIR']=str(MODELS)
        cmd=[TT,'batch','--json',RAM/which]
    elif tag=='gpttrace':
        cmd=[GPT,'batch','--json','--gpttrace',WEIGHT,RAM/which]
    elif tag in ('commfor','swinv2'):
        filename='commfor-384.safetensors' if tag=='commfor' else 'swinv2-detector.safetensors'
        out=W/f'out-{tag}.tsv'
        assert out.resolve()==out
        cmd=[REF,'score','--reference',tag,'--weights',BASE/'baselines'/filename,
             '--manifest',W/('here-'+which+'.tsv'),'--out',out]
    else:
        env['OBJC_DISABLE_INITIALIZE_FORK_SAFETY']='YES'
        code=list(CODES)[TAGS.index(tag)-4]
        cmd=[BSF/'env/bin/python','-BI',TIMER,BSF/'aigib-code/detector_codes'/code,
             BSF/'ckpt'/code/CODES[code][0],BSF/'ifold_b'/which]
    return env,cmd,out


def frozen():
    warm=[row[1] for row in csv.reader((ORIG/'check.txt').read_text().splitlines(),delimiter='\t')]
    assert len(warm)==9
    full={}
    with (ORIG/'speed.tsv').open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    assert len(rows)==27
    for row in rows:
        assert full.setdefault(row['detector'],row['output'])==row['output']
    assert len(full)==9
    return dict(zip(TAGS,warm)),dict(zip(TAGS,full.values()))


def measure(tag,which,expect):
    assert shutil.disk_usage(RAM).free>260_000_000
    env,cmd,out=configuration(tag,which)
    p=subprocess.run(['/usr/bin/time','-l',*cmd],cwd=W,env=env,capture_output=True,text=True)
    if p.returncode:
        details=re.split(r'\n[ \t]*\d*\.\d+\s+real\b',p.stderr)[0]
        raise RuntimeError(f'{tag} failed with status {p.returncode}\n'+details[-900:])
    peak=re.search(r'(\d+)\s+peak memory footprint',p.stderr)
    assert peak and int(peak[1])>0
    if tag in ('tintype','gpttrace'):
        rows=[json.loads(x) for x in p.stdout.splitlines() if x.startswith('{')]
        assert {x['path'] for x in rows} == {str(RAM/which/n) for n in (RAM/(which+'.txt')).read_text().splitlines()}
        n=len(rows)
        observed=f'rows {n}, errors '+str(sum('error' in x for x in rows))
    elif out:
        with out.open() as f:
            n=sum(1 for _ in f)
        observed=f'rows {n}'
    else:
        observed=p.stdout.strip().splitlines()[-1]
        n=int(re.search(r'scored (\d+)',observed)[1])
    assert observed==expect[tag],(tag,observed,expect[tag])
    return n,int(peak[1])/1e6


def run(target):
    warm,full=frozen()
    done=[]
    order=[(i+1,k) for i in range(3) for k in TAGS[i*3:]+TAGS[:i*3]]
    if target.exists():
        assert target.resolve()==target
        with target.open() as f:
            reader=csv.DictReader(f,delimiter='\t')
            assert reader.fieldnames==HEADER
            for row in reader:
                pair=(int(row['round']),row['detector'])
                assert pair==order[len(done)] and float(row['peak_mb'])>0
                assert int(row['rows'])==int(re.search(r'(?:scored|rows) (\d+)',full[pair[1]])[1])
                done.append(pair)
        assert len(done)<len(order)
    if not gate.gate():
        sys.exit(3)
    with target.open('a' if target.exists() else 'x') as out:
        w=csv.writer(out,delimiter='\t',lineterminator='\n')
        if not out.tell():
            w.writerow(HEADER)
        for i,k in order[len(done):]:
            assert 0<=gate.s.quiet()<30
            measure(k,'warm',warm)
            gpu=gate.s.quiet()
            assert 0<=gpu<30
            load=os.getloadavg()[0]
            n,peak=measure(k,'sample',full)
            w.writerow([i,k,n,f'{peak:.1f}',f'{load:.2f}',gpu])
            out.flush()
            os.fsync(out.fileno())
            print(i,k,n,'verified',flush=True)


if __name__=='__main__':
    assert __debug__
    ready()
    if sys.argv[1:]==['check']:
        warm,_=frozen()
        for k in TAGS:
            assert 0<=gate.s.quiet()<30
            n,_=measure(k,'warm',warm)
            print(k,'warm-up coverage matched',n,flush=True)
    else:
        assert len(sys.argv)==3 and sys.argv[1]=='run'
        run(Path(sys.argv[2]))
