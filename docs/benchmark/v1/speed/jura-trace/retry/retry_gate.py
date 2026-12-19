"""Full M6 comparison. Keep the response states private, including on a failed check."""
from __future__ import annotations

import csv
from datetime import datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ORDER = ('tintype', 'jura-trace')
COLUMNS = 'round detector device seconds ms_per_image rows errors peak_mb load1 gpu_before busy'
MODELS = {
    'tintype.safetensors': '1187032f067cba5543743109bf3cb0f0f6c10666d5f715715bfff5aec16c62d3',
    'tintype.json': 'd9eab690fc19204811e65db8e6de55902c05bd2d98ffc64b731263d4fd78fe04',
    'commfor-384.safetensors': 'b89f36275f3bf5e2b040eee36597a8f19db051bff9a473a9cf7b2466284fb387',
}
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise RuntimeError('Run with -IB and assertions')


def order():
    return [(n, d) for n in (1, 2, 3) for d in (ORDER if n % 2 else ORDER[::-1])]


def validate(original, current, which, first=None):
    n = {'sample': 2000, 'warm': 100}[which]
    assert type(current) is list and len(current) == len(original) == n
    assert all(x is None or type(x) is bool for a in (original, current) for x in a)
    assert original.count(None) == (4 if which == 'sample' else 0)
    assert all((b is None or b is False) if a is None else a is b
               for a, b in zip(original, current, strict=True)), 'decision or availability changed'
    if first is not None:
        assert len(first) == n and all(x is y for x, y in zip(first, current, strict=True)), 'unstable responses'
    return current.count(None)


def safe_window(now):
    dt = datetime.fromtimestamp(now, ZoneInfo('America/Los_Angeles'))
    minutes = dt.hour * 60 + dt.minute
    return 345 <= minutes < 1440 + 158 - 182


def monitor(db, since):
    jobs = db.execute("""
        SELECT count(*) FROM job WHERE status IN ('running','starting','recovering')
        AND paused_at IS NULL AND (host='mbp' OR checkpoint IS NOT NULL OR
        (host='mac' AND command NOT LIKE '%/retry/retry_gate.py run %'))
    """).fetchone()[0]
    copies = db.execute("""
        SELECT count(*) FROM event WHERE t>=? AND (message LIKE '%checkpoint%cop%'
        OR message LIKE '%could not copy%')
    """, (since - 60,)).fetchone()[0]
    return jobs == copies == 0


def write_once(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, separators=(',', ':'), allow_nan=False)
        f.flush()
        os.fsync(f.fileno())


def check_installation():
    code = HERE.parent / 'consistency/diagnose.py'
    assert sha256(code.read_bytes()).hexdigest() == '34223abbbed5020f1c04ffb7129f6e9044601df07087466fac2a7b2c78b135ff'
    assert sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest() == 'f5e9d0211a332621d7c223e19961c72538cd3cbe2a25fe44d52e45ef53a6e007'
    assert subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string']).strip() == b'Apple M6'
    assert not any(k.startswith('TINTYPE_') for k in os.environ)
    sys.path.insert(0, str(code.parent))
    import diagnose
    old, roster, archive = diagnose.initialize()
    root = Path(os.environ['TT_RELEASE']) / 'models'
    assert all(old.app.sha(root/f) == h for f, h in MODELS.items())
    for which in ('sample', 'warm'):
        validate(archive[which], archive[which], which)
    return old, roster, archive


def measure(old, roster, archive, out, guard):
    previous = {}
    records = []
    s = old.s
    with (out/'timing.tsv').open('x') as table:
        writer = csv.writer(table, delimiter='\t', lineterminator='\n')
        writer.writerow(COLUMNS.split())
        for rnd, name in order():
            for which in ('warm', 'sample'):
                assert guard()
                gpu, load = s.quiet(), os.getloadavg()[0]
                assert 0 <= gpu < 30 and math.isfinite(load) and guard()
                if name == 'tintype':
                    dt, n, errors, peak = old.run(name, which, roster, archive)
                    assert n == old.j.SIZE[which] and errors == 0 and peak > 0
                else:
                    cmd = [sys.executable, '-BIu', str(HERE.parent/'jura_batch.py'), which]
                    wire = json.dumps(roster[which]).encode()
                    t0 = time.monotonic_ns()
                    response = subprocess.run(cmd, input=wire, stdout=subprocess.PIPE, check=True)
                    dt = (time.monotonic_ns()-t0) * 1e-9
                    state = json.loads(response.stdout)
                    path = out/f'{rnd}-{which}.json'
                    write_once(path, state)
                    errors = validate(archive[which], state, which, previous.get(which))
                    previous.setdefault(which, state)
                    n, peak = len(state), ''
                assert math.isfinite(dt) and dt > 0 and guard()
                if which == 'sample':
                    device = 'gpu' if name == 'tintype' else 'app'
                    # No process names are included in an export.
                    writer.writerow([rnd,name,device,f'{dt:.2f}',f'{dt/2:.3f}',n,errors,peak,
                                     f'{load:.2f}',gpu,'-'])
                    table.flush()
                    os.fsync(table.fileno())
                    records.append(dict(round=rnd, detector=name, duration=dt, errors=errors,
                                        n=n, peak=peak, load=load, gpu=gpu))
                    print('Completed', rnd, name, n-errors, 'answers', flush=True)
    return records


def audit(out, archive, records):
    assert [(r['round'], r['detector']) for r in records] == order()
    prior = {}
    for i in (1, 2, 3):
        for which in ('warm', 'sample'):
            values = json.loads((out/f'{i}-{which}.json').read_bytes())
            errors = validate(archive[which], values, which, prior.get(which))
            prior.setdefault(which, values)
            if which == 'sample':
                assert errors == next(r['errors'] for r in records
                                      if r['round'] == i and r['detector'] == ORDER[1])
    times = {d: [r['duration']/2 for r in records if r['detector']==d] for d in ORDER}
    return dict(median_ms={d:median(v) for d,v in times.items()},
                recovered=4-prior['sample'].count(None), missing=prior['sample'].count(None),
                control_drift=median(times[ORDER[0]])/1.667-1,
                control_won=max(times[ORDER[0]]) < min(times[ORDER[1]]))


def main(op, path):
    assert op == 'run'
    os.umask(0o077)
    out = Path(path).absolute()
    assert out.parent == out.parent.resolve(strict=True) and not out.exists()
    start = time.time()
    assert sha256((HERE/'AFTER-BACKUP.md').read_bytes()).hexdigest() == '5a94b3ca57a7a2269f78c0f9c25dfe94ea77407ddc9eb7b9f186b14b9e3a899c'
    assert sha256((HERE/'after_backup.py').read_bytes()).hexdigest() == '8c8c5f6f7c63021804f4657b7796a496cafb4b0f018ed0f4f409483b9b60cf1f'
    sys.path.insert(0,str(HERE))
    from after_backup import accepted
    job_id = int(os.environ['DARKROOM_JOB_ID'])
    db = sqlite3.connect('file:'+os.environ['DARKROOM_DB']+'?mode=ro', uri=True)
    try:
        proof = accepted(db,start,job_id)
        guard = lambda: monitor(db, start) and accepted(db,start,job_id)==proof
        assert guard()
        old, roster, archive = check_installation()
        if not old.gate.gate() or not guard():
            sys.exit(3)
        out.mkdir()
        write_once(out/'started.json', {'epoch':start, 'release': 'v0.6.0', 'backup':proof,
                                       'runner':sha256(Path(__file__).read_bytes()).hexdigest()})
        old.j.examples()
        records = measure(old, roster, archive, out, guard)
        assert guard()
        review = audit(out, archive, records)
        write_once(out/'checked.json', dict(start=start, end=time.time(), records=records, **review))
        print('Series complete, pending independent review.', review)
    finally:
        db.close()


if __name__ == '__main__':
    main(*sys.argv[1:])
