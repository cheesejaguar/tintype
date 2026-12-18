"""Reconstruct the earlier speed routes from named archives, with the original RAM paths remapped."""
from pathlib import Path
import csv
import hashlib
import json
import os
import shutil
import sys
import tarfile

sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'leaderboard-nine')]
from assets import (RAM, DEST, ARCH, RES, MODELS, FILES, sha, members)
import speed_run as speed

PIN='c2904b3bcf5bd62a53d590948d422818d0645034b3ecf8d6e8ead0ce6f8bf478'
OLD=Path('/Volumes/TPBRAM')
ARCHPY=os.environ['M6_ARCHIVE_PYTHON']


def manifest():
    path=RES/'memory-assets.json'
    assert sha(path)==PIN
    assert RAM.is_mount() and DEST.resolve()==DEST
    return json.loads(path.read_bytes())


def verify_ram():
    wanted=set()
    for w,rows in speed.rows().items():
        root=RAM/w
        names=[r['path'] for r in rows]
        assert len(rows)=={'sample':2000,'warm':100}[w]
        assert names==(RAM/(w+'.txt')).read_text().splitlines()
        assert set(names)=={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        for r in rows:
            p=root/r['path']
            assert p.is_relative_to(root) and sha(p)==r['sha256']
            wanted.add(p)
    assert len(wanted)==2100
    return wanted


def link_for(key,link,needed):
    if key.startswith('bsf/ifold_b/'):
        p=RAM/Path(link).relative_to(OLD)
        assert p in needed and p.parts[3]==key.split('/')[2]
        return str(p)
    assert key in {'bsf/env/bin/python','bsf/env/bin/python3','bsf/env/bin/python3.12'}
    assert link==(ARCHPY if key.endswith('/python') else 'python')
    return link


def inventory_files(proof):
    for p,prefix in FILES.items():
        assert sha(p)==proof['build/'+p.name+'/'+prefix[:8]]
    for key,h in proof.items():
        if key.startswith('models/'):
            assert sha(MODELS/Path(key).name)==h


def ready(create=False):
    proof=manifest()
    inventory_files(proof)
    needed=verify_ram()
    if create:
        assert shutil.disk_usage(RAM).free>1_500_000_000
        DEST.mkdir(exist_ok=True,mode=0o700)
        for name in ['SPEEDRAM','SPEEDCACHE']:
            with tarfile.open(ARCH/(name+'.tar'),'r:') as t:
                for key,link,stream in members(t,name=='SPEEDCACHE'):
                    target=DEST/key
                    assert target.parent.resolve()==target.parent and target.is_relative_to(DEST)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    if link:
                        assert proof[key]=='link:'+link
                        dest=link_for(key,link,needed)
                        if not target.is_symlink():
                            target.symlink_to(dest)
                        assert os.readlink(target)==dest
                    else:
                        assert not target.is_symlink()
                        if not target.exists():
                            with target.open('xb') as f:
                                shutil.copyfileobj(stream,f)
                        assert sha(target)==proof[key]
    links=[]
    manager='bsf/env/lib/python3.12/site-packages/torch/bin/torch_shm_manager'
    assert proof[manager]=='54db4fda78f3e5275c381bba435a20ffce4ff1884b5c07616f0b4984a615c475'
    for key,value in proof.items():
        if not key.startswith(('bsf/','w/')):
            continue
        path=DEST/key
        if value.startswith('link:'):
            assert os.readlink(path)==link_for(key,value[5:],needed)
            if key.startswith('bsf/ifold_b/'):
                links.append(path.resolve(strict=True))
        else:
            assert sha(path)==value
            if key==manager:
                # The archive gives the Torch subprocess 0755. Restore owner execute only.
                if not os.access(path,os.X_OK):
                    assert path.stat().st_uid==os.getuid()
                    path.chmod(0o744)
                assert os.access(path,os.X_OK)
    assert len(links)==len(needed) and set(links)==needed
    for w in ('warm','sample'):
        root=DEST/'w'
        seen=set()
        fixed=[]
        for row in (root/(w+'.tsv')).read_text().splitlines():
            name,other=row.split('\t',1)
            p=RAM/Path(name).relative_to(OLD)
            assert p in needed and p not in seen and p.is_relative_to(RAM/w)
            seen.add(p)
            fixed.append(str(p)+'\t'+other+'\n')
        assert seen=={p for p in needed if p.is_relative_to(RAM/w)}
        text=''.join(fixed)
        target=root/('here-'+w+'.tsv')
        assert target.resolve()==target
        if create and not target.exists():
            with target.open('x') as f:
                f.write(text)
        assert target.read_text()==text
    assert shutil.disk_usage(RAM).free>550_000_000
    print('All model files, runners, 2100 paths, reference manifests and loader links verified',flush=True)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]==['stage']
    ready(True)
