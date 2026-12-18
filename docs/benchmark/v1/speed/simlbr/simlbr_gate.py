"""Run only after the 48-file parity check. Measures startup, batch, and process exit."""
from pathlib import Path
import csv
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'leaderboard-nine'))
import gate

s=gate.s
RAM=Path(s.RAM)


def sha(p):
    assert p.resolve(strict=True)==p
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def check():
    assert RAM.is_mount()
    assert sha(Path(s.OPEN).resolve())=='8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011'
    assert sha(Path(s.__file__))=='12442669450e6dec6456fe2eb983e201d794e8598717832b29053bb898aeeab7'
    assert sha(Path(gate.__file__))=='16cdca21c2f3e083a0b3f327be1b72c510d2ff0219d915512413fc1599915737'
    assert sha(Path(os.environ['TT_RELEASE'])/'target/release/tintype')=='7871ad82f09174aefd5749ca3a651df279abd307f9d69f3f49dac146e2f04d8d'
    for name,rows in s.rows().items():
        paths=[r['path'] for r in rows]
        assert len(paths)==len(set(paths))=={'warm':100,'sample':2000}[name]
        root=RAM/name
        assert root.resolve()==root and (RAM/(name+'.txt')).read_text().splitlines()==paths
        assert set(paths)=={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        for r in rows:
            p=root/r['path']
            assert p.is_relative_to(root) and sha(p)==r['sha256']
    # Validate the 48 checks and model files as a separate process. Free its resources before the gate.
    subprocess.run([sys.executable,'-BIu',str(HERE/'check.py'),'files'],check=True)


def identity(rows,names):
    assert len(rows)==len(names) and [x['name'] for x in rows]==names
    assert all(set(x)=={'name','score'} and type(x['score']) is float and
               math.isfinite(x['score']) and 0<=x['score']<=1 for x in rows)
    return hashlib.sha256(bytes(x['score']>.5 for x in rows)).hexdigest()


def run(name, which, decisions):
    if name=='tintype':
        result=s.run(name,which)
        data=[json.loads(line) for line in (RAM/('tintype.'+which+'.out')).read_text().splitlines()
              if line.startswith('{')]
        assert len(data)==result[1] and not result[2]
        # Compare the per-path verdict, independently of output order.
        paths=[str(r['path']) for r in data]
        assert len(set(paths))==len(paths)
        wanted=(RAM/(which+'.txt')).read_text().splitlines()
        assert sorted(os.path.relpath(p,RAM/which) if os.path.isabs(p) else p for p in paths)==sorted(wanted)
        flags=sorted((r['path'], r['verdict']) for r in data)
        signature=hashlib.sha256(json.dumps(flags).encode()).hexdigest()
    else:
        assert name=='simlbr'
        cmd=['/usr/bin/time','-l',sys.executable,'-BIu',str(HERE/'score.py'),which]
        dest=RAM/('simlbr.'+which+'.jsonl')
        assert dest.resolve()==dest
        with dest.open('wb') as out:
            start=time.monotonic_ns()
            p=subprocess.run(cmd,stdout=out,stderr=subprocess.PIPE,text=True)
            dt=(time.monotonic_ns()-start)*1e-9
        if p.returncode:
            raise RuntimeError(p.stderr[-1300:])
        mem=re.search(r'(\d+)\s+peak memory footprint',p.stderr)
        assert mem and int(mem[1])>0
        rows=list(map(json.loads,dest.read_bytes().splitlines()))
        names=(RAM/(which+'.txt')).read_text().splitlines()
        signature=identity(rows,names)
        result=dt,len(rows),0,int(mem[1])/1e6
    assert result[1]=={'warm':100,'sample':2000}[which] and result[-1]>0
    assert decisions.setdefault((name,which),signature)==signature
    return result


def timed(target):
    ids=('tintype','simlbr')
    times={k:[] for k in ids}
    decisions={}
    with target.open('x') as out:
        table=csv.writer(out,delimiter='\t',lineterminator='\n')
        table.writerow('round detector device seconds ms_per_image rows errors peak_mb load1 gpu_before busy'.split())
        for r in range(1,4):
            for name in ids if r%2 else reversed(ids):
                assert 0<=s.quiet()<30
                run(name,'warm',decisions)
                gpu,load=s.quiet(),os.getloadavg()[0]
                assert 0<=gpu<30
                hot=';'.join(f'{n}:{c:.0f}' for n,st,c in s.procs() if c>20) or '-'
                dt,n,e,peak=run(name,'sample',decisions)
                times[name].append(dt/2)
                table.writerow([r,name,'gpu',f'{dt:.2f}',f'{dt/2:.3f}',n,e,f'{peak:.1f}',
                                f'{load:.2f}',gpu,hot])
                out.flush()
                os.fsync(out.fileno())
                print(r,name,f'{dt/2:.3f}',n,e,flush=True)
    for name,values in times.items():
        print(name,'median',round(statistics.median(values),3))


if __name__=='__main__':
    assert __debug__
    check()
    if sys.argv[1:] == ['smoke']:
        for name in ('tintype','simlbr'):
            _,n,e,peak=run(name,'warm',{})
            print(name,n,'warm-up files',e,'errors, footprint measured',peak>0,flush=True)
    else:
        assert len(sys.argv)==3 and sys.argv[1]=='run'
        if not gate.gate():
            sys.exit(3)
        timed(Path(sys.argv[2]))
