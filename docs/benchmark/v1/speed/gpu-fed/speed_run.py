#!/usr/bin/env python3
"""Matched speed rounds for keeping the GPU fed (PROTOCOL.md), after ../photo-chunk/speed_run.py.

Usage: speed_run.py OUT.tsv B_BINARY C_BINARY BSF_DIR

The speed sample and its warm-up are /Volumes/TPBRAM/sample and /Volumes/TPBRAM/warm. BSF_DIR holds ifold_b/{warm,sample}
(the same files as 0_real/ and 1_fake/ symlinks, by open.tsv.gz's label, for BSF's loader), env/ (a PyTorch venv),
aigib-code/ (AIGIBench detector_codes at 70d5b75e) and ckpt/BSF-main/checkpoint-best.pth. Tintype runs `batch --json` with
v0.6.0's models (second opinion on), each binary with its own GPU cache directory under BSF_DIR/caches/.

Before each timed pass the script waits until no cargo, rustc or other tintype process runs and the GPU's utilisation
(ioreg's "Device Utilization %") is under 30%, and records with each pass the 1-minute load, the processes above 20% CPU
and the GPU utilisation just before it.
"""
import os, re, subprocess, sys, time
from pathlib import Path

out, b_bin, c_bin, bsf = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
RAM = Path('/Volumes/TPBRAM')
MODELS = '/Users/aaron/Code/veracity-scratch/wt-main-3509325b/models'
BSF_TIMER = Path(__file__).resolve().parent.parent / 'photo-chunk' / 'bsf_timer.py'


def tintype(name, binary):
    cache = bsf / 'caches' / f'speed-{name}'
    cache.mkdir(parents=True, exist_ok=True)
    return (RAM, {'TINTYPE_MODEL_DIR': MODELS, 'TINTYPE_GPU_CACHE': str(cache)}, lambda w: [binary, 'batch', '--json', str(RAM / w)])


DET = {1: ('Tintype main fac5409d (B)', *tintype('B', b_bin)),
       2: ('Tintype keep the GPU fed (C)', *tintype('C', c_bin)),
       3: ('BSF (AIGIBench release)', bsf, {'OBJC_DISABLE_INITIALIZE_FORK_SAFETY': 'YES'},
           lambda w: [str(bsf / 'env/bin/python'), '-I', str(BSF_TIMER), str(bsf / 'aigib-code/detector_codes/BSF-main'),
                      str(bsf / 'ckpt/BSF-main/checkpoint-best.pth'), str(bsf / 'ifold_b' / w)])}
ORDERS = [(1, 2, 3), (2, 3, 1), (3, 1, 2)]


def gpu():
    o = subprocess.run(['ioreg', '-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', o)
    return int(m[1]) if m else -1


def quiet():  # runs are sequential, so any tintype process alive here is someone else's
    while any(subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0 for n in ('cargo', 'rustc', 'tintype')) or gpu() >= 30:
        print(time.strftime('%H:%M:%S'), 'cargo, rustc or another tintype running, or the GPU busy; waiting', flush=True)
        time.sleep(15)


def busy():  # processes over 20% CPU just before a timed run (ps's decaying average), recorded with each row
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
    f.write('round\tdetector\tseconds\tms_per_image\tload1\tgpu_before\tbusy\toutput\n')
    for r, order in enumerate(ORDERS, 1):
        for k in order:
            run(k, 'warm')
            quiet(); load = os.getloadavg()[0]; hot = busy(); g = gpu()
            dt, o = run(k, 'sample')
            f.write(f'{r}\t{DET[k][0]}\t{dt:.2f}\t{1000 * dt / 2000:.3f}\t{load:.2f}\t{g}\t{hot}\t{o}\n'); f.flush()
            print(f'round {r} {DET[k][0]}: {dt:.2f} s, {1000 * dt / 2000:.3f} ms/image, load {load:.2f}, gpu {g}%, busy {hot}', flush=True)
