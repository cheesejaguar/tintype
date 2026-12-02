#!/usr/bin/env python3
"""Matched `batch` speed rounds (PROTOCOL.md, Speed (c)), copied from ../serve-threads/ but for this line, the detectors,
the cache names and what counts as another `tintype` running (see quiet()).

Usage: speed_run.py OUT.tsv B_BINARY C_BINARY BSF_DIR CACHES

(c) B (main), C (this branch) and BSF on the speed sample, v0.6.0's models, three rounds in rotated order 1-2-3, 2-3-1,
    3-1-2.
The speed sample and its warm-up are /Volumes/TPBRAM/sample and /Volumes/TPBRAM/warm. BSF_DIR holds ifold_b/{warm,sample},
env/, aigib-code/ and ckpt/BSF-main/checkpoint-best.pth (as for ../gpu-fed/). Each Tintype binary has its own GPU cache
directory under CACHES. Before each timed pass the script waits until no cargo or rustc runs, no tintype process runs (one
that is not stopped and uses at least 1% of a processor; idle servers of other sessions do not count) and the GPU's
utilisation is under 30%, and records the 1-minute load, the processes above 20% CPU and the GPU utilisation.
"""
import os, re, subprocess, sys, time
from pathlib import Path

out, b_bin, c_bin, bsf, caches = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5])
RAM = Path('/Volumes/TPBRAM')
MODELS = '/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models'
BSF_TIMER = Path(__file__).resolve().parent.parent / 'photo-chunk' / 'bsf_timer.py'


def tintype(name, binary, models):
    cache = caches / f'speed4-{name}'
    cache.mkdir(parents=True, exist_ok=True)
    return (RAM, {'TINTYPE_MODEL_DIR': models, 'TINTYPE_GPU_CACHE': str(cache)}, lambda w: [binary, 'batch', '--json', str(RAM / w)])


DET = {1: ('Tintype main 3efdfec6 (B)', *tintype('B', b_bin, MODELS)),
       2: ('Tintype this branch (C)', *tintype('C', c_bin, MODELS)),
       3: ('BSF (AIGIBench release)', bsf, {'OBJC_DISABLE_INITIALIZE_FORK_SAFETY': 'YES'},
           lambda w: [str(bsf / 'env/bin/python'), '-I', str(BSF_TIMER), str(bsf / 'aigib-code/detector_codes/BSF-main'),
                      str(bsf / 'ckpt/BSF-main/checkpoint-best.pth'), str(bsf / 'ifold_b' / w)])}
ROUNDS = [('c', 1, (1, 2, 3)), ('c', 2, (2, 3, 1)), ('c', 3, (3, 1, 2))]


def gpu():
    o = subprocess.run(['ioreg', '-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', o)
    return int(m[1]) if m else -1


def others_running():
    """`tintype` processes that run: not stopped (state T, a paused job) and using at least 1% of a processor (an idle
    server of another session does not run). Runs here are sequential, so any such process is someone else's."""
    ps = subprocess.run(['ps', '-Ao', 'pid=,stat=,pcpu=,comm='], capture_output=True, text=True).stdout.splitlines()
    n = 0
    for l in ps:
        f = l.split(None, 3)
        if len(f) == 4 and os.path.basename(f[3].strip()) == 'tintype' and not f[1].startswith('T') and float(f[2]) >= 1.0:
            n += 1
    return n


def quiet():
    while any(subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0 for n in ('cargo', 'rustc')) or others_running() or gpu() >= 30:
        print(time.strftime('%H:%M:%S'), 'cargo, rustc or another tintype running, or the GPU busy; waiting', flush=True)
        time.sleep(15)


def busy():
    ps = subprocess.run(['ps', '-Ao', 'pcpu=,comm='], capture_output=True, text=True).stdout.splitlines()
    hot = [l.split(None, 1) for l in ps if l.strip() and float(l.split(None, 1)[0]) > 20]
    return ';'.join(f'{os.path.basename(c.strip())}:{p}' for p, c in hot) or '-'


def run(k, which):
    name, cwd, env, argv = DET[k]
    quiet(); t0 = time.monotonic()
    p = subprocess.run(argv(which), cwd=cwd, env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    dt = time.monotonic() - t0
    if p.returncode and 'could not be scored' not in p.stderr:
        sys.exit(f'{name} {which}: exit {p.returncode}\n{p.stderr[-1500:]}')
    rows = sum(1 for l in p.stdout.splitlines() if l.startswith('{'))
    return dt, rows or (p.stdout.strip().splitlines() or [''])[-1][:80]


with out.open('w') as f:
    f.write('part\tround\tdetector\tseconds\tms_per_image\tload1\tgpu_before\tbusy\toutput\n')
    for part, r, order in ROUNDS:
        for k in order:
            run(k, 'warm')
            quiet(); load = os.getloadavg()[0]; hot = busy(); g = gpu()
            dt, o = run(k, 'sample')
            f.write(f'{part}\t{r}\t{DET[k][0]}\t{dt:.2f}\t{1000 * dt / 2000:.3f}\t{load:.2f}\t{g}\t{hot}\t{o}\n'); f.flush()
            print(f'({part}) round {r} {DET[k][0]}: {dt:.2f} s, {1000 * dt / 2000:.3f} ms/image, load {load:.2f}, gpu {g}%, busy {hot}', flush=True)
