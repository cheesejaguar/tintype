#!/usr/bin/env python3
"""Matched `batch` speed rounds, Tintype main against eight published detectors (PROTOCOL.md).
After ../serve-second-early/speed_run.py and ../speed_run.py: the same speed sample, warm-up, RAM disk, quiet check and
timing from process start to exit.

Usage:
  speed_run.py check OUT.txt      each detector once on the 100-file warm-up, untimed (a function check)
  speed_run.py timed OUT.tsv      the registered run: three rounds in rotated order, each pass after a warm-up pass

The speed sample and its warm-up are /Volumes/TPBRAM/sample and /Volumes/TPBRAM/warm. The reference scorers read them
through manifests (/Volumes/SPEEDCACHE/w/{sample,warm}.tsv, absolute paths), the AIGIBench loaders through the ImageFolder
view /Volumes/SPEEDRAM/bsf/ifold_b/{sample,warm} (0_real/ and 1_fake/ symlinks to the same files). Before each timed pass
the script waits until no cargo or rustc runs, no other tintype process runs (one that is not stopped and uses at least 1%
of a processor), and the GPU's utilisation is under 30%, and records the 1-minute load, the processes above 20% CPU and the
GPU's utilisation.
"""
import os, re, subprocess, sys, time
from pathlib import Path

mode, out = sys.argv[1], Path(sys.argv[2])
HERE = Path(__file__).resolve().parent
SCRATCH = Path('/Users/aaron/Code/veracity-scratch')
RAM = Path('/Volumes/TPBRAM')
W = Path('/Volumes/SPEEDCACHE/w')
CACHES = Path('/Volumes/SPEEDCACHE/c')
BSF = Path('/Volumes/SPEEDRAM/bsf')
TINTYPE = SCRATCH / 'target-speedlead5/release/tintype'               # main at 1962dc97
MODELS = SCRATCH / 'speed-lead-5/models'                              # v0.6.0's models, as on main
RESEARCH = Path('/Users/aaron/.codex/worktrees/afe8/veracity/target/release/tintype')  # GPTTrace research build dc1cd035…
REF = SCRATCH / 'release-040/target/release/tintype'                  # v0.4.0, the reference ports
TIMER = HERE.parent / 'photo-chunk' / 'bsf_timer.py'                  # AIGIBench's own loader and network, unchanged


def cache(name):
    c = CACHES / f'more-{name}'
    c.mkdir(parents=True, exist_ok=True)
    return str(c)


def ref(kind, weights):
    return lambda w: [str(REF), 'score', '--reference', kind, '--weights', str(SCRATCH / 'baselines' / weights),
                      '--manifest', str(W / f'{w}.tsv'), '--out', str(W / f'out-{kind}.tsv')]


def aigib(d, ckpt):
    return lambda w: [str(BSF / 'env/bin/python'), '-I', str(TIMER), str(BSF / 'aigib-code/detector_codes' / d),
                      str(BSF / 'ckpt' / d / ckpt), str(BSF / 'ifold_b' / w)]


FORK = {'OBJC_DISABLE_INITIALIZE_FORK_SAFETY': 'YES'}
DET = {1: ('Tintype main (v0.6.0 default)', {'TINTYPE_MODEL_DIR': str(MODELS), 'TINTYPE_GPU_CACHE': cache('tintype')},
           lambda w: [str(TINTYPE), 'batch', '--json', str(RAM / w)]),
       2: ('GPTTrace flag-pec-v3', {'TINTYPE_GPU_CACHE': cache('gpttrace')},
           lambda w: [str(RESEARCH), 'batch', '--json', '--gpttrace', str(W / 'gpttrace.safetensors'), str(RAM / w)]),
       3: ('Community Forensics 384', {'TINTYPE_GPU_CACHE': cache('commfor')}, ref('commfor', 'commfor-384.safetensors')),
       4: ('SwinV2 detector', {'TINTYPE_GPU_CACHE': cache('swinv2')}, ref('swinv2', 'swinv2-detector.safetensors')),
       5: ('BSF', FORK, aigib('BSF-main', 'checkpoint-best.pth')),
       6: ('NPR', FORK, aigib('NPR-DeepfakeDetection-main', 'model_epoch_best.pth')),
       7: ('DFFreq', FORK, aigib('DFFreq-main', 'model_epoch_last.pth')),
       8: ('FreqNet', FORK, aigib('FreqNet-DeepfakeDetection-main', 'model_epoch_best.pth')),
       9: ('ResNet-50 baseline (AIGIBench)', FORK, aigib('Resnet50-main', 'model_epoch_best.pth'))}
K = sorted(DET)
ORDERS = [tuple(K[i:] + K[:i]) for i in (0, 3, 6)]  # 1-9, 4-9 then 1-3, 7-9 then 1-6


def gpu():
    o = subprocess.run(['ioreg', '-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', o)
    return int(m[1]) if m else -1


def others_running():
    """`tintype` processes that run: not stopped (state T, a paused job) and using at least 1% of a processor (an idle
    server of another session does not run). Passes here are sequential, so any such process is someone else's."""
    n = 0
    for l in subprocess.run(['ps', '-Ao', 'pid=,stat=,pcpu=,comm='], capture_output=True, text=True).stdout.splitlines():
        f = l.split(None, 3)
        if len(f) == 4 and os.path.basename(f[3].strip()) == 'tintype' and not f[1].startswith('T') and float(f[2]) >= 1.0:
            n += 1
    return n


def quiet():
    while any(subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0 for n in ('cargo', 'rustc')) or others_running() or gpu() >= 30:
        print(time.strftime('%H:%M:%S'), 'cargo, rustc or another tintype running, or the GPU busy; waiting', flush=True)
        time.sleep(15)


def busy():
    hot = [l.split(None, 1) for l in subprocess.run(['ps', '-Ao', 'pcpu=,comm='], capture_output=True, text=True).stdout.splitlines()
           if l.strip() and float(l.split(None, 1)[0]) > 20]
    return ';'.join(f'{os.path.basename(c.strip())}:{p}' for p, c in hot) or '-'


def run(k, which):
    """One process, timed from start to exit. Returns the seconds and what it scored: rows written for Tintype and
    GPTTrace (`batch --json`, one row per file, unreadable ones with an `error`), rows in the output file for the
    reference scorers, and the timer's own count for the AIGIBench detectors."""
    name, env, argv = DET[k]
    quiet(); t0 = time.monotonic()
    p = subprocess.run(argv(which), cwd=str(W), env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    dt = time.monotonic() - t0
    if p.returncode and 'could not be scored' not in p.stderr:
        sys.exit(f'{name} {which}: exit {p.returncode}\n{p.stderr[-1500:]}')
    rows = [l for l in p.stdout.splitlines() if l.startswith('{')]
    if rows:
        return dt, f'rows {len(rows)}, errors {sum(1 for l in rows if chr(34) + "error" + chr(34) in l)}'
    o = [a for a in argv(which) if a.startswith(str(W / 'out-'))]
    if o:
        return dt, f'rows {sum(1 for _ in open(o[0]))}'  # one row per file, no header
    return dt, (p.stdout.strip().splitlines() or [''])[-1][:100]


if mode == 'check':
    with out.open('w') as f:
        for k in K:
            dt, o = run(k, 'warm')
            f.write(f'{DET[k][0]}\t{o}\n'); f.flush()
            print(f'check {DET[k][0]}: {o}', flush=True)
    sys.exit()

with out.open('w') as f:
    f.write('round\tdetector\tseconds\tms_per_image\tload1\tgpu_before\tbusy\toutput\n')
    for r, order in enumerate(ORDERS, 1):
        for k in order:
            run(k, 'warm')
            quiet(); load = os.getloadavg()[0]; hot = busy(); g = gpu()
            dt, o = run(k, 'sample')
            f.write(f'{r}\t{DET[k][0]}\t{dt:.2f}\t{1000 * dt / 2000:.3f}\t{load:.2f}\t{g}\t{hot}\t{o}\n'); f.flush()
            print(f'round {r} {DET[k][0]}: {dt:.2f} s, {1000 * dt / 2000:.3f} ms/image, load {load:.2f}, gpu {g}%, busy {hot}', flush=True)
