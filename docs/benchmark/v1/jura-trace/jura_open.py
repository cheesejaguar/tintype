"""Jura Trace v1.3.0, offline, Apple Silicon. See PROTOCOL.md. Use Darkroom."""
import contextlib
import csv
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parent / 'open.tsv.gz'
DIGEST = '8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011'
BASE = Path('/Volumes/veracity-data/tmp/jura-open17')
FILES = Path('/Volumes/veracity-data/data/fresh10')
APP = Path(os.environ['JURA_APP']) / 'Contents'
RULE = '(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:*") (remote unix-socket))'
VERSION = 'b2-probe-clip-pecore-commfor-2026-12'
ENV = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', TMPDIR=str(BASE)+'/', HOME=str(BASE),
           OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1')


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def roster():
    assert sha(MANIFEST) == DIGEST
    with gzip.open(MANIFEST, 'rt', newline='') as f:
        rows = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    assert len(rows) == 24961 and len({r['path'] for r in rows}) == len(rows)
    found = {}
    for r in rows:
        p = FILES/r['path']
        assert p.resolve().is_relative_to(FILES.resolve())
        name = r['sha256'] + p.suffix.lower()
        found.setdefault(name, (p, r))
    return dict(sorted(found.items()))


def quiet():
    return 238 <= int(time.strftime('%H%M')) < 545


def verify():
    assert sha(APP.parent.parent/'app.tgz') == '7a0ae8224dc06feddbe6217260b29b928c749f1cc9cf6e9a20b64850da756a24'
    subprocess.run(['codesign','--verify','--deep','--strict',str(APP.parent)], check=True)
    names = roster()
    print('unique hash + extension', len(names), flush=True)
    with gzip.open(MANIFEST, 'rt', newline='') as f:
        for i,r in enumerate(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE),1):
            if quiet():
                sys.exit(75)
            p = FILES/r['path']
            assert p.stat().st_size == int(r['bytes']) and sha(p) == r['sha256'], i
            if i%1000 == 0:
                print(i, 'verified', flush=True)
    (BASE/'verified').write_text(DIGEST)
    print(i,'verified',flush=True)


@contextlib.contextmanager
def server(port):
    # No credentials on disk, in the command line or in logs. Discard sidecar logs.
    proc = subprocess.Popen(['sandbox-exec','-p',RULE,str(APP/'MacOS/jura-trace-api'),
                             'serve','--port',str(port),'--ephemeral','--models-dir',
                             str(APP/'Resources/models'),'--wait-ready=90'],
                            env=ENV,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    keys = []
    def drain():
        for line in proc.stdout:
            if 'key' in line.lower() and len(line.split()[-1]) == 67:
                keys.append(line.split()[-1])
    output=threading.Thread(target=drain,daemon=True)
    output.start()
    try:
        for _ in range(120):
            if keys or proc.poll() is not None:
                break
            time.sleep(.5)
        assert len(keys)==1 and proc.poll() is None, 'local service unavailable'
        def ask(path, digest):
            assert proc.poll() is None
            p = subprocess.run([str(APP/'MacOS/jura'),'--api-url',f'http://127.0.0.1:{port}',
                                '--format','ndjson','verify','--mode','deep','--wait-ready=90',str(path)],
                               env=ENV|{'JURA_API_KEY':keys[0]},capture_output=True,timeout=700)
            if p.returncode == 5:
                return {'error':'unsupported'}
            if p.returncode:
                raise RuntimeError(f'local service exit {p.returncode}')
            msg = json.loads(p.stdout)
            assert msg['input']==str(path) and msg['exit']==0
            return extract(msg['response'],digest)
        yield ask
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=45)
        output.join(timeout=5)
        if not output.is_alive():
            proc.stdout.close()


def extract(msg,digest):
    d = msg['data']
    assert d['mode']=='deep', 'mode changed'
    assert d['inputSha256']==digest, 'input digest changed'
    if msg['degraded']:
        return {'error':'degraded response'}
    ai,clip = d.get('deepfakeResult'),d.get('clipResult')
    if not ai or not clip or not ai['classifierAvailable'] or not clip['univfdAvailable']:
        return {'error':'no complete AI check'}
    assert clip['verdictThresholds']['modelVersion']==VERSION
    limits = ai['verdictThresholds']
    assert limits['modelVersion']=='gbm-v4' and limits['syntheticMin']==.66
    x,level = ai['score'],ai['verdictLevel']
    assert x==d['deepfakeScore'] and 0<=x<=1 and math.isfinite(x)
    positive = level=='synthetic'
    # Gold decision is the publisher's label, even where the displayed score is rounded.
    assert (x>.66)==positive or abs(x-.66)<.000051
    s = .5+(x-.66)/2
    if positive and s<=.5:
        s = math.nextafter(.5,1.)
    if not positive and s>.5:
        s = .5
    return dict(raw=x,level=level,score=s)


def run(shard,total,minutes):
    assert 0<=shard<total and (BASE/'verified').read_text()==DIGEST
    with (BASE/f'lock-{shard}').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _resume(shard,total,minutes)


def _resume(shard,total,minutes):
    todo=list(roster().items())[shard::total]
    output = BASE/f'part-{shard}-of-{total}.jsonl'
    start = time.monotonic()
    with output.open('a+') as out:
        out.seek(0)
        done=[json.loads(line)['name'] for line in out]
        assert done==[n for n,_ in todo[:len(done)]]
        if len(done)==len(todo):
            return
        # The service retains memory between requests. Reset only the process.
        errors=0
        batch=250
        for first in range(len(done),len(todo),batch):
            if quiet() or time.monotonic()-start>minutes*60:
                sys.exit(75)
            with server(18658+shard) as ask:
                for f,positive in [('ai-generated-openai.png',True),('resaved-uncertain.jpg',False)]:
                    sample=APP/'Resources/samples'/f
                    assert (ask(sample,sha(sample))['score']>.5)==positive
                print('fixtures passed',flush=True)
                for i,(name,(p,r)) in enumerate(todo[first:first+batch],first+1):
                    if quiet() or time.monotonic()-start>minutes*60:
                        sys.exit(75)
                    assert sha(p)==r['sha256']
                    row=ask(p,r['sha256'])
                    out.write(json.dumps({'name':name,**row},allow_nan=False)+'\n')
                    out.flush()
                    errors=errors+1 if 'error' in row else 0
                    if errors>=5:
                        raise RuntimeError('five consecutive failures')
                    if i%25==0 or i==len(todo) or i==len(done)+1:
                        os.fsync(out.fileno())
                        print(f'{i}/{len(todo)} files, {time.monotonic()-start:.1f} seconds',flush=True)
                os.fsync(out.fileno())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('validation requires assertions')
    BASE.mkdir(mode=0o700,exist_ok=True)
    if sys.argv[1]=='verify':
        verify()
    elif sys.argv[1]=='score':
        run(*map(int,sys.argv[2:]))
    else:
        raise SystemExit('verify | score SHARD COUNT MINUTES')
