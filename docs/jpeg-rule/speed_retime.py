#!/usr/bin/env python3
"""Interleaved timing rounds of `tintype batch --json` (PROTOCOL-RETIME.md).

speed_ab.py with a models directory per binary: NAME=BINARY or NAME=BINARY@MODELS_DIR.

The script of docs/benchmark/v1/speed/e2e-overlap/ (branch perf/e2e-speed), with this branch's models,
which hold the rule, and the research session's `pgrep -fl "tintype (score|batch|train)"` recorded before
every timed run.

Usage: speed_retime.py RAMDISK OUT.tsv ROUNDS NAME=BINARY[@MODELS] [...]

RAMDISK holds sample/ (the TPB v1 speed sample, 2,000 files) and warm/ (the
next 100). A round runs every binary once, in an order rotated each round:
one run on warm/, then one timed run on sample/, from process start to exit.
Every binary has its own GPU cache directory, RAMDISK/caches/speed-NAME, so
its warm-up leaves the timed run a cache hit and no binary evicts another's
entries. Recorded with each timed run: the 1-minute load average, the
processes above 20% CPU (ps's decaying average) and whether any other
`tintype`, `cargo` or `rustc` process was running. Each timed run's rows must
equal the first timed run's, or the script stops. Prints the median per
binary and its ratio to the first binary's.
"""
import os
import statistics
import subprocess
import sys
import time

ram, out, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3])
MODELS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models'))
bins, models = [], {}
for a in sys.argv[4:]:
    name, rest = a.split('=', 1)
    binary, _, mdir = rest.partition('@')
    bins.append((name, binary))
    models[name] = mdir or MODELS


def busy():
    ps = subprocess.run(['ps', '-Ao', 'pcpu=,comm='], capture_output=True, text=True).stdout.splitlines()
    hot = [l.split(None, 1) for l in ps if l.strip() and float(l.split(None, 1)[0]) > 20]
    return ';'.join(f'{os.path.basename(c.strip())}:{p}' for p, c in hot) or '-'


def others():
    names = ','.join(n for n in ('tintype', 'cargo', 'rustc') if subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0) or '-'
    gpu = subprocess.run(['pgrep', '-fl', 'tintype (score|batch|train)'], capture_output=True, text=True).stdout.strip().replace('\n', ' | ').replace('\t', ' ')
    return f'{names}; pgrep: {gpu or "none"}'


def run(name, binary, which):
    cache = os.path.join(ram, 'caches', f'speed-{name}')
    os.makedirs(cache, exist_ok=True)
    env = {**os.environ, 'TINTYPE_MODEL_DIR': models[name], 'TINTYPE_GPU_CACHE': cache}
    t0 = time.monotonic()
    p = subprocess.run([binary, 'batch', '--json', os.path.join(ram, which)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    dt = time.monotonic() - t0
    if p.returncode != 0:
        sys.exit(f'{name} {which}: exit {p.returncode}\n{p.stderr[-1500:]}')
    return dt, [l for l in p.stdout.decode().splitlines() if l.startswith('{')]


# The two binaries' rows differ by design (the rule): each binary's rows
# must equal its own first timed run's.
ref = {}
times = {n: [] for n, _ in bins}
with open(out, 'w') as f:
    f.write('round\tbinary\tseconds\tms_per_image\tload1\tbusy\tother_processes\trows\tsame_rows\n')
    for r in range(rounds):
        k = r % len(bins)
        for name, binary in bins[k:] + bins[:k]:
            run(name, binary, 'warm')
            load, hot, oth = os.getloadavg()[0], busy(), others()
            dt, rows = run(name, binary, 'sample')
            ref.setdefault(name, rows)
            same = rows == ref[name]
            times[name].append(dt)
            f.write(f'{r + 1}\t{name}\t{dt:.3f}\t{1000 * dt / 2000:.3f}\t{load:.2f}\t{hot}\t{oth}\t{len(rows)}\t{same}\n')
            f.flush()
            print(f'round {r + 1} {name}: {dt:.3f} s, {1000 * dt / 2000:.3f} ms/image, load {load:.2f}, busy {hot}, others {oth}, rows {len(rows)}, same {same}', flush=True)
            if not same:
                sys.exit(f'{name}: rows differ from its first timed run')
base = bins[0][0]
med = {n: statistics.median(v) for n, v in times.items()}
for n, _ in bins:
    print(f'{n}: median {med[n]:.3f} s, {1000 * med[n] / 2000:.3f} ms/image, {2000 / med[n]:.0f} images/s, ratio to {base} {med[n] / med[base]:.3f}')
