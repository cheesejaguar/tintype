"""Local inventory of the archived versions. Never traverse outside named assets."""
from pathlib import Path, PurePosixPath
from collections import Counter
import hashlib
import json
import os
import tarfile
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[5]
DRIVE = Path(os.environ['M6_ARCHIVE_ROOT'])
ARCH = DRIVE/'ramdisks-20261212'
RAM = Path('/Volumes/LBRAM')
DEST = RAM/'memory'
RES = BASE/'runs/leaderboard-speed'
ORIG = HERE.parent/'more-detectors'
TT = DRIVE/'kept-programs-20261215/target-speedlead5/tintype'
REF = BASE/'release-040/target/release/tintype'
GPT = Path(os.environ['M6_GPTTRACE_RUNNER'])
WEIGHT = Path(os.environ['M6_GPTTRACE_WEIGHTS'])
MODELS = BASE/'speed-lead-5/models'
TIMER = HERE.parent/'photo-chunk/bsf_timer.py'
TAGS = ('tintype','gpttrace','commfor','swinv2','bsf','npr','dffreq','freqnet','resnet50')
CODES = {
    'BSF-main':('checkpoint-best.pth','ce8ce061'),
    'NPR-DeepfakeDetection-main':('model_epoch_best.pth','c580a34c'),
    'DFFreq-main':('model_epoch_last.pth','39ab7eeb'),
    'FreqNet-DeepfakeDetection-main':('model_epoch_best.pth','ab2277a9'),
    'Resnet50-main':('model_epoch_best.pth','e00d0388')
}
FILES = {
    TT:'3b5638f8eba68630dd7a23a44f46678aa84d1375c4f4b20e47eec01ed214334c',
    REF:'d5322de2d03c98f8cde3fba87175ba8fdb39e56b1893ad3b08ee335a0e26e2b8',
    GPT:'dc1cd035fe916108cd19bb27758c5a5639ce31e7e8a0760755058ded3e8baf9e',
    WEIGHT:'a0adec67',
    BASE/'baselines/commfor-384.safetensors':'b89f3627',
    BASE/'baselines/swinv2-detector.safetensors':'3a4439d4',
    TIMER:'5895eaf0b69df05d1e97d2c1ec92a73e9d33029bd2c5babe6b4d4f0f9d28879e',
    ORIG/'speed.tsv':'d9f6e4c24d8f57e4d6f16ebb707cfa98a2e8f57da6224a215d797322e8a7b1a3',
    ORIG/'check.txt':'3ebbc865089d991c004283aa54732ee9fba8d053c87cac29e06b427105309f35',
    HERE.parents[1]/'open.tsv.gz':'8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011'
}


def digest(src):
    return hashlib.file_digest(src,'sha256').hexdigest()


def sha(p):
    assert p.resolve(strict=True)==p
    with p.open('rb') as f:
        return digest(f)


def members(tar,cache):
    seen=set()
    for m in tar:
        key=m.name.removeprefix('./')
        f=PurePosixPath(key)
        if m.isdir() or f.name.startswith('._') or '__pycache__' in f.parts or f.suffix=='.pyc':
            continue
        if cache:
            if key not in {'w/warm.tsv','w/sample.tsv'}:
                continue
        else:
            if key.startswith('bsf/aigib-code/detector_codes/'):
                if len(f.parts)<5 or f.parts[3] not in CODES:
                    continue
            elif key.startswith('bsf/ckpt/'):
                if len(f.parts)!=4 or f.parts[2] not in CODES or f.name!=CODES[f.parts[2]][0]:
                    continue
            elif not key.startswith(('bsf/env/','bsf/ifold_b/')):
                continue
        assert str(f)==key and not f.is_absolute() and '..' not in f.parts
        assert key not in seen and (m.isfile() or m.issym())
        seen.add(key)
        if m.issym():
            assert key.startswith(('bsf/env/bin/','bsf/ifold_b/'))
            yield key,m.linkname,None
        else:
            yield key,None,tar.extractfile(m)


def inventory():
    assert BASE==Path.cwd().resolve() and ARCH.resolve(strict=True)==ARCH
    proof={}
    for f,token in FILES.items():
        h=sha(f)
        assert h.startswith(token), (f.name,h)
        proof['build/'+f.name+'/'+token[:8]]=h
    for f in sorted(MODELS.glob('*')):
        if f.suffix in ('.safetensors','.json') and f.is_file():
            proof['models/'+f.name]=sha(f)
    assert proof['models/tintype.safetensors'].startswith('1187032f')
    sizes=Counter()
    for stem in ['SPEEDRAM','SPEEDCACHE']:
        with tarfile.open(ARCH/(stem+'.tar'),'r:') as tar:
            for key,link,stream in members(tar,stem=='SPEEDCACHE'):
                if key.startswith('bsf/ifold_b/'):
                    assert link and link.startswith('/Volumes/TPBRAM/')
                proof[key]='link:'+link if link else digest(stream)
                sizes[key.split('/')[1]]+=1
                if key.startswith('bsf/ckpt/'):
                    assert proof[key].startswith(CODES[key.split('/')[2]][1]),(key,proof[key])
        print(stem,'verified',flush=True)
    assert sizes['ckpt']==5 and sizes['ifold_b']==2100 and sizes['warm.tsv']==sizes['sample.tsv']==1
    return proof


def packed(proof):
    return json.dumps(proof,sort_keys=True,separators=(',',':')).encode()


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]==['inventory']
    data=packed(inventory())
    dest=RES/'memory-assets.json'
    assert dest.resolve()==dest
    if not dest.exists():
        with dest.open('xb') as f:
            f.write(data)
    assert dest.read_bytes()==data
    print(len(json.loads(data)), 'inventory records',hashlib.sha256(data).hexdigest())
