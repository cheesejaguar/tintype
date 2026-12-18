"""Matched release control and full Jura application. See PROTOCOL.md."""
from pathlib import Path
import csv
import json
import os
import statistics
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'leaderboard-nine')]
import gate
import jura_batch as j
from jura_batch import RAM, app

s = gate.s
REFERENCE = ['36d32643989672f7dee8a0d900ea994389d63c2bfe61f3c0499ad0d5508eb571',
             'dd3dc3b01a839a3a189181c24a90e55ebf8696125b474473d47c0f98eea7ac46']


def check_files():
    assert RAM.is_mount() and RAM == Path(s.RAM)
    assert app.sha(Path(s.OPEN)) == app.DIGEST
    assert app.sha(Path(app.__file__)) == '0729bb21b1998b4c3e285a85c6495a5d19e0ae41724d364112e4b6381954e780'
    assert app.sha(Path(gate.__file__)) == '16cdca21c2f3e083a0b3f327be1b72c510d2ff0219d915512413fc1599915737'
    assert app.sha(Path(s.__file__)) == '12442669450e6dec6456fe2eb983e201d794e8598717832b29053bb898aeeab7'
    binary = Path(os.environ['TT_RELEASE'])/'target/release/tintype'
    assert app.sha(binary) == '7871ad82f09174aefd5749ca3a651df279abd307f9d69f3f49dac146e2f04d8d'
    assert app.sha(app.APP.parent.parent/'app.tgz') == '7a0ae8224dc06feddbe6217260b29b928c749f1cc9cf6e9a20b64850da756a24'
    subprocess.run(['codesign', '--verify', '--deep', '--strict', app.APP.parent], check=True)
    inputs = {}
    for which, rows in s.rows().items():
        paths = [r['path'] for r in rows]
        root = RAM / which
        assert root.resolve() == root and len(paths) == len(set(paths)) == j.SIZE[which]
        assert paths == (RAM/(which+'.txt')).read_text().splitlines()
        assert {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()} == set(paths)
        entries = []
        for row in rows:
            path = root/row['path']
            assert path.resolve(strict=True)==path and path.is_relative_to(root)
            assert app.sha(path) == row['sha256']
            entries.append((str(path), row['sha256']))
        inputs[which] = entries
    return inputs


def reference(inputs):
    records = {}
    for i, digest in enumerate(REFERENCE):
        p = app.BASE / f'part-{i}-of-2.jsonl'
        assert app.sha(p) == digest
        with p.open() as f:
            for row in map(json.loads, f):
                assert row['name'] not in records
                records[row['name']] = j.verdict(row)
    assert len(records) == 24957
    return {which: [records[d + Path(p).suffix.lower()] for p, d in entries]
            for which, entries in inputs.items()}


def checked(observed, expected):
    assert len(observed) == len(expected)
    assert all(a is b and type(a) in (type(None), bool) for a,b in zip(observed, expected))
    return len(observed), observed.count(None)


def run(detector, which, inputs, refs):
    if detector == 'tintype':
        dt, n, errors, peak = s.run(detector, which)
        assert n == j.SIZE[which] and not errors and peak > 0
        return dt, n, errors, round(peak, 1)
    assert detector == 'jura-trace'
    cmd = [sys.executable, '-BIu', str(HERE/'jura_batch.py'), which]
    wire = json.dumps(inputs[which]).encode()
    start = time.monotonic_ns()
    response = subprocess.run(cmd, input=wire, stdout=subprocess.PIPE, check=True)
    elapsed = (time.monotonic_ns()-start) * 1e-9
    count, errors = checked(json.loads(response.stdout), refs[which])
    return elapsed, count, errors, ''  # No comparable single-process memory number.


def timed(target, inputs, refs):
    order = ('tintype', 'jura-trace')
    times = {d: [] for d in order}
    with target.open('x') as out:
        log = csv.writer(out, delimiter='\t', lineterminator='\n')
        log.writerow('round detector device seconds ms_per_image rows errors peak_mb load1 gpu_before busy'.split())
        for r in range(1, 4):
            for name in order if r % 2 else reversed(order):
                assert 0 <= s.quiet() < 30
                run(name, 'warm', inputs, refs)
                gpu, load = s.quiet(), os.getloadavg()[0]
                assert 0 <= gpu < 30
                hot = ';'.join(f'{n}:{c:.0f}' for n, st, c in s.procs() if c > 20) or '-'
                dt, n, errors, peak = run(name, 'sample', inputs, refs)
                assert n == 2000 and dt > 0
                times[name].append(dt/2)
                device = 'gpu' if name == 'tintype' else 'app'
                log.writerow([r, name, device, f'{dt:.2f}', f'{dt/2:.3f}', n, errors, peak,
                              f'{load:.2f}', gpu, hot])
                out.flush()
                os.fsync(out.fileno())
                print(f'Round {r} {name} {dt/2:.3f} ms per photo, {n-errors} complete', flush=True)
    for name, values in times.items():
        print(name, 'median', round(statistics.median(values), 3))


if __name__ == '__main__':
    assert __debug__
    action, *extra = sys.argv[1:]
    inputs = check_files()
    refs = reference(inputs)
    if action == 'check':
        assert not extra
        j.examples()
        for name in ('tintype', 'jura-trace'):
            _, n, errors, _ = run(name, 'warm', inputs, refs)
            print(name, n, 'warm-up paths checked,', errors, 'errors', flush=True)
    else:
        assert action == 'run' and len(extra) == 1
        if not gate.gate():
            sys.exit(3)
        timed(Path(extra[0]), inputs, refs)
