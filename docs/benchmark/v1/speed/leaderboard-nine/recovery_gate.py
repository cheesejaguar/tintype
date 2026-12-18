"""Resume the interrupted slow group. See ADDENDUM-3. Keep all inputs and per-file outputs private.

Run from the lab with LB_MAC, TT_RELEASE and DARKROOM_DB as for gate.py.
Use the original slow.tsv as PREFIX, and the archived open spai.jsonl as PC.
  recovery_gate.py check PREFIX PC CHECK.json
  recovery_gate.py run PREFIX PC CHECK.json RESUMED.tsv
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gate

s = gate.s
RAM = Path(s.RAM)
PREFIX = '679031e4fc1d2ec5a5d70bb2b1f3bc0f28050acf3586978e28faecc700f89fac'
HISTORY = {
    'spai.sample.jsonl': '56a112ce00a89564dcfe0b8dc0f559065f9240982f3beeec04e4ae969f0b968b',
    'spai.warm.jsonl': '238aba4cbcb3f7bcfe6bc22541ad0854693499cd121fbfee6165e095b6ebdc9b',
    'sample.txt': 'de2bd076252b9bbe10ab0fa871744072e7680efa28da7363884e8ff6d711878d',
    'warm.txt': '25e2f0505e71f18fe63c45313ba674afb317537cba614ba9d11bc867e0aa7fc0',
}
SCRIPTS = {
    'gate.py': '16cdca21c2f3e083a0b3f327be1b72c510d2ff0219d915512413fc1599915737',
    'speed_run.py': '12442669450e6dec6456fe2eb983e201d794e8598717832b29053bb898aeeab7',
    'mac_score.py': '0a3f02b2b09ec69bfacb1ef67fef504d3f24ba5f9d4a2f9723d971f29965c7ca',
    '../../leaderboard-open/lb_score.py': 'c5f9d8217008ab813532ed09e061e6af52b3e58da48dc80908bdb8d7a53de65a',
}
PC = '14238c569e7786a6120b9fe1f2ea33fda6127954436ccca0bc0ea84787daed2f'
CHECK = '2c3710f91aca8f085de8aff6c945b8788f7acebe9c7996a9601b479ce28d17aa'
MAC = '11201d69cdf326c87b7f081a81e17d4f1e6dc34c1b633ced7045b587d68188c4'
COUNTS = {'sample': 2000, 'warm': 100, 'check48': 48}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def order():
    k = s.BLOCK['slow']
    assert k == ['tintype', 'smaug', 'spai', 'dmimage']
    return [(i+1, d) for i in range(3) for d in k[i:]+k[:i]]


def names(path, n):
    a = path.read_text().splitlines()
    assert len(a) == len(set(a)) == n
    assert all(x and x == x.strip() and not Path(x).is_absolute() and '..' not in Path(x).parts for x in a)
    return a


def rows(paths, expected):
    all_rows = [json.loads(line) for path in paths for line in path.read_text().splitlines()]
    assert [x['name'] for x in all_rows] == expected, 'wrong order or coverage'
    for x in all_rows:
        assert 'error' not in x and type(x['score']) in (float, int) and 0 <= x['score'] <= 1
        assert math.isfinite(x['raw'])
    return [x['score'] for x in all_rows]


def verify(got, ref):
    assert len(got) == len(ref) > 0
    assert all(0 <= x <= 1 and 0 <= y <= 1 and (x > .5) == (y > .5) for x,y in zip(got,ref))
    def logit(x):
        return math.log(max(1e-12, x) / max(1e-12, 1-x))
    return max(abs(logit(x)-logit(y)) for x,y in zip(got, ref))


def references(prefix, pc):
    lab = Path(os.environ['LB_MAC'])
    assert digest(prefix) == PREFIX and digest(pc) == PC
    assert all(digest(HERE/k) == h for k,h in SCRIPTS.items())
    assert all(digest(RAM/k) == h for k,h in HISTORY.items())
    assert digest(lab/'check48.txt') == CHECK and digest(lab/'out/spai.gpu.jsonl') == MAC
    sets = {k:names((lab if k=='check48' else RAM)/(k+'.txt'),v) for k,v in COUNTS.items()}
    assert len(set().union(*sets.values())) == sum(COUNTS.values())
    refs = {'check48':rows([lab/'out/spai.gpu.jsonl'],sets['check48']),
            'warm':rows([RAM/'spai.warm.jsonl'],sets['warm']),
            'sample':rows([RAM/'spai.sample.jsonl'],sets['sample'][:494])}
    lookup = {x['name']:x for x in map(json.loads,pc.read_text().splitlines())}
    assert len(lookup) == 24957
    refs['pc'] = [lookup[x]['score'] for x in sets['check48']]
    verify(refs['check48'],refs['pc'])
    return sets, refs


def pressure():
    level = int(subprocess.check_output(['sysctl','-n','kern.memorystatus_vm_pressure_level']))
    if level not in (1,2):
        raise RuntimeError('memory pressure')
    return level


def interrupted(number, _frame):
    raise SystemExit(128+number)


def bounded(cmd, env):
    # A child is our own scorer plus /usr/bin/time. Stop only this process
    # group if pressure is critical or six consecutive checks warn.
    with subprocess.Popen(['/usr/bin/time','-l',*cmd], stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, env=env, start_new_session=True) as proc:
        warnings = 0
        try:
            while True:
                try:
                    _, err = proc.communicate(timeout=10)
                    break
                except subprocess.TimeoutExpired:
                    warnings = (warnings+1) if pressure() == 2 else 0
                    if warnings >= 6:
                        raise RuntimeError('sustained memory pressure')
        except BaseException:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            raise
        if proc.returncode:
            raise RuntimeError('SPAI scorer failed with status %d' % proc.returncode)
    match = re.search(rb'(\d+)\s+peak memory footprint',err)
    assert match and int(match[1]) > 0
    return int(match[1])


def parts(inputs):
    return [inputs[i:i+100] for i in range(0,len(inputs),100)]


def spai(which, folder, sets, refs, previous=None):
    start = time.monotonic()
    env = {**os.environ,'PYTORCH_MPS_HIGH_WATERMARK_RATIO':'0.50',
           'PYTORCH_MPS_LOW_WATERMARK_RATIO':'0.40','PYTORCH_ENABLE_MPS_FALLBACK':'0'}
    lab = Path(env['LB_MAC'])
    src = (lab if which=='check48' else RAM)/which
    opened, peaks = [], []
    folder.mkdir()
    for i,block in enumerate(parts(sets[which])):
        if pressure() != 1:
            raise RuntimeError('memory pressure before SPAI scorer')
        listing, out = folder/f'{i}.txt', folder/f'{i}.jsonl'
        with listing.open('x') as f:
            f.write(''.join(name+'\n' for name in block))
        cmd = [lab/'envs/spai/bin/python',HERE/'mac_score.py','spai',src,listing,out,'--device','gpu']
        peaks.append(bounded(cmd,env))
        opened.append(out)
        if which=='sample':
            print('SPAI completed groups',i+1,flush=True)
    elapsed = time.monotonic()-start
    scores = rows(opened,sets[which])
    ref = refs[which]
    change = verify(scores[:len(ref)],ref)
    if previous is not None:
        verify(scores,previous)
    if which == 'check48':
        change = verify(scores,refs['pc'])
    print('SPAI',which,'decisions matched',len(ref),'max logit difference',round(change,5),flush=True)
    return (elapsed,len(scores),0,max(peaks)/1e6),scores


def identities():
    return dict(runner=digest(Path(__file__)), prefix=PREFIX, scripts=SCRIPTS, history=HISTORY,
                pc=PC,check=CHECK,mac=MAC,adapter=48,warm=100)


def timed(prefix, target, home, sets, refs):
    assert not target.exists() and not target.is_symlink() and digest(prefix)==PREFIX
    assert len(prefix.read_text().splitlines()) == 3
    if not gate.gate():
        sys.exit(3)
    home.mkdir()
    previous = None
    with target.open('x', encoding='utf8', newline='') as f:
        f.write(prefix.read_text())
        f.flush()
        os.fsync(f.fileno())
        for r,d in order()[2:]:
            assert 0 <= s.quiet() < 30
            if d=='spai':
                spai('warm',home/f'warm-{r}',sets,refs)
            else:
                s.run(d,'warm')
            gpu, load = s.quiet(), os.getloadavg()[0]
            assert 0 <= gpu < 30
            hot = ';'.join(f'{n}:{c:.0f}' for n,st,c in s.procs() if c > 20) or '-'
            if d=='spai':
                (dt,n,e,mb),previous = spai('sample',home/f'sample-{r}',sets,refs,previous)
            else:
                dt,n,e,mb = s.run(d,'sample')
            assert n == 2000 and mb > 0
            f.write(f'{r}\t{d}\t{s.DEV.get(d,"gpu")}\t{dt:.2f}\t{dt/2:.3f}\t{n}\t{e}\t{mb:.1f}\t{load:.2f}\t{gpu}\t{hot}\n')
            f.flush()
            os.fsync(f.fileno())
            print(time.strftime('%H:%M:%S'),f'round {r} {d}: {dt/2:.3f} ms per image, {e} errors, peak {mb:.0f} MB, load {load:.2f}',flush=True)


def main(op, prefix, pc, proof, *rest):
    assert sys.flags.dont_write_bytecode
    sets, refs = references(prefix,pc)
    if op=='verify':
        assert not rest
        print('Input checks passed. All 48, 100 and 494 reference records verified.')
    elif op=='check':
        assert not rest and not proof.exists()
        home = RAM/'spai-recovery-check'
        home.mkdir()
        for case in ('check48','warm'):
            assert 0 <= s.quiet() < 30
            spai(case,home/case,sets,refs)
        with proof.open('x') as f:
            json.dump(identities(),f,sort_keys=True)
        print('Recovery checks',digest(proof),flush=True)
    else:
        assert op=='run' and len(rest)==1
        assert digest(proof)==os.environ['SPAI_CHECK_SHA256']
        assert json.loads(proof.read_text())==identities()
        timed(prefix,rest[0],RAM/'spai-recovery-rounds',sets,refs)


if __name__=='__main__':
    if not __debug__:
        sys.exit('assertions required')
    signal.signal(signal.SIGTERM, interrupted)
    main(sys.argv[1], *map(Path,sys.argv[2:]))
