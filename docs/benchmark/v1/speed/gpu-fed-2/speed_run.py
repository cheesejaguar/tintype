#!/usr/bin/env python3
"""Matched `batch` speed rounds (PROTOCOL.md, Speed (a) and (c)), after ../gpu-fed/speed_run.py.

Usage: speed_run.py OUT.tsv B_BINARY C1_BINARY C2_BINARY BSF_DIR CACHES

(a) B (main), C1 (PR #70), C2 (this branch) and BSF on the speed sample, v0.6.0's models, three rounds in rotated order
    1-2-3-4, 2-3-4-1, 3-4-1-2.
(c) B and C2 with candidate C's spec (CAND_MODELS: v0.6.0's weights, exp/default-precision's tintype.json), three rounds,
    alternating B-C2, C2-B, B-C2.
The speed sample and its warm-up are /Volumes/TPBRAM/sample and /Volumes/TPBRAM/warm. BSF_DIR holds ifold_b/{warm,sample},
env/, aigib-code/ and ckpt/BSF-main/checkpoint-best.pth (as for ../gpu-fed/). Each Tintype binary and spec has its own GPU
cache directory under CACHES. Before each timed pass the script waits until no cargo, rustc or other tintype process runs
and the GPU's utilisation is under 30%, and records the 1-minute load, the processes above 20% CPU and the GPU utilisation.
"""
import os, re, subprocess, sys, time
from pathlib import Path

out, b_bin, c1_bin, c2_bin, bsf, caches = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4], Path(sys.argv[5]), Path(sys.argv[6])
RAM = Path('/Volumes/TPBRAM')
MODELS = '/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models'
CAND_MODELS = '/Volumes/SPEEDRAM/models-candC'
BSF_TIMER = Path(__file__).resolve().parent.parent / 'photo-chunk' / 'bsf_timer.py'


def tintype(name, binary, models):
    cache = caches / f'speed2-{name}'
    cache.mkdir(parents=True, exist_ok=True)
    return (RAM, {'TINTYPE_MODEL_DIR': models, 'TINTYPE_GPU_CACHE': str(cache)}, lambda w: [binary, 'batch', '--json', str(RAM / w)])


DET = {1: ('Tintype main fac5409d (B)', *tintype('B', b_bin, MODELS)),
       2: ('Tintype PR #70 cf730210 (C1)', *tintype('C1', c1_bin, MODELS)),
       3: ('Tintype this branch (C2)', *tintype('C2', c2_bin, MODELS)),
       4: ('BSF (AIGIBench release)', bsf, {'OBJC_DISABLE_INITIALIZE_FORK_SAFETY': 'YES'},
           lambda w: [str(bsf / 'env/bin/python'), '-I', str(BSF_TIMER), str(bsf / 'aigib-code/detector_codes/BSF-main'),
                      str(bsf / 'ckpt/BSF-main/checkpoint-best.pth'), str(bsf / 'ifold_b' / w)]),
       5: ('Tintype main fac5409d, candidate C spec (B)', *tintype('B-cand', b_bin, CAND_MODELS)),
       6: ('Tintype this branch, candidate C spec (C2)', *tintype('C2-cand', c2_bin, CAND_MODELS))}
ROUNDS = [('a', 1, (1, 2, 3, 4)), ('a', 2, (2, 3, 4, 1)), ('a', 3, (3, 4, 1, 2)),
          ('c', 1, (5, 6)), ('c', 2, (6, 5)), ('c', 3, (5, 6))]


def gpu():
    o = subprocess.run(['ioreg', '-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', o)
    return int(m[1]) if m else -1


def quiet():  # runs are sequential, so any tintype process alive here is someone else's
    while any(subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0 for n in ('cargo', 'rustc', 'tintype')) or gpu() >= 30:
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
