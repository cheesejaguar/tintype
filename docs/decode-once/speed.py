#!/usr/bin/env python3
"""Gate 5 of PROTOCOL.md: interleaved timing of B and D.

Usage:
  speed.py RAMDISK OUT.tsv batch DIR ROUNDS B=BINARY D=BINARY
  speed.py RAMDISK OUT.tsv detect PHOTOS.txt ROUNDS B=BINARY D=BINARY
  speed.py RAMDISK OUT.tsv memory DIR 1 B=BINARY D=BINARY

batch: docs/jpeg-rule/speed_ab.py's method on RAMDISK/DIR. A round runs each
binary once, in an order rotated each round: `batch --json` on warm/, then a
timed `batch --json` on DIR, from process start to exit. Each timed run's
rows must equal that binary's first timed run's.

detect: for each `in` photo of PHOTOS.txt (parity.py's file), each round runs
`detect --json` once per binary, order rotated, timed from process start to
exit; output must equal that binary's first. Reported: per photo median
seconds, and the median over photos of D/B.

memory: one `batch --json` on DIR per binary under /usr/bin/time -l; the
maximum resident set size.

Each binary has its own GPU cache, RAMDISK/caches/decode1-NAME, warmed first.
Recorded with each run: the 1-minute load average and any other tintype,
cargo or rustc process (pgrep), as in speed_ab.py.
"""
import os, statistics, subprocess, sys, time

ram, out, mode, what, rounds = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
bins = [a.split('=', 1) for a in sys.argv[6:]]
MODELS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models'))


def env(name):
    cache = os.path.join(ram, 'caches', f'decode1-{name}')
    os.makedirs(cache, exist_ok=True)
    return {**os.environ, 'TINTYPE_MODEL_DIR': MODELS, 'TINTYPE_GPU_CACHE': cache}


def others():
    names = ','.join(n for n in ('tintype', 'cargo', 'rustc') if subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0) or '-'
    gpu = len(subprocess.run(['pgrep', '-f', 'tintype (score|batch|train)'], capture_output=True, text=True).stdout.split())
    return f'{names}; other tintype score/batch/train processes: {gpu}'


def run(name, binary, args):
    t0 = time.monotonic()
    p = subprocess.run([binary, *args], env=env(name), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    dt = time.monotonic() - t0
    if p.returncode != 0:
        sys.exit(f'{name} {args}: exit {p.returncode}\n{p.stderr[-1500:]}')
    return dt, p.stdout


ref = {}
with open(out, 'w') as f:
    if mode == 'memory':
        f.write('binary\tmax_rss_bytes\tseconds\n')
        for name, binary in bins:
            run(name, binary, ['batch', '--json', os.path.join(ram, 'warm')])
            t0 = time.monotonic()
            p = subprocess.run(['/usr/bin/time', '-l', binary, 'batch', '--json', os.path.join(ram, what)], env=env(name), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            dt = time.monotonic() - t0
            rss = next(int(l.split()[0]) for l in p.stderr.splitlines() if 'maximum resident set size' in l)
            f.write(f'{name}\t{rss}\t{dt:.3f}\n')
            print(f'{name}: max RSS {rss / 2**20:.0f} MiB ({dt:.2f} s)', flush=True)
        sys.exit(0)
    if mode == 'batch':
        d = os.path.join(ram, what)
        n = sum(len(fs) for _, _, fs in os.walk(d))
        times = {nm: [] for nm, _ in bins}
        f.write('round\tbinary\tseconds\tms_per_image\tload1\tothers\tsame_rows\n')
        for r in range(rounds):
            k = r % len(bins)
            for name, binary in bins[k:] + bins[:k]:
                run(name, binary, ['batch', '--json', os.path.join(ram, 'warm')])
                load, oth = os.getloadavg()[0], others()
                dt, rows = run(name, binary, ['batch', '--json', d])
                same = rows == ref.setdefault(name, rows)
                times[name].append(dt)
                f.write(f'{r + 1}\t{name}\t{dt:.3f}\t{1000 * dt / n:.3f}\t{load:.2f}\t{oth}\t{same}\n'); f.flush()
                print(f'round {r + 1} {name}: {dt:.3f} s, {1000 * dt / n:.3f} ms/image, load {load:.2f}, {oth}, same {same}', flush=True)
                if not same:
                    sys.exit(f'{name}: rows differ from its first timed run')
        med = {nm: statistics.median(v) for nm, v in times.items()}
        b = bins[0][0]
        for nm, _ in bins:
            line = f'{nm}: median {med[nm]:.3f} s, {1000 * med[nm] / n:.3f} ms/image, {n / med[nm]:.1f} images/s, ratio to {b} {med[nm] / med[b]:.3f}'
            print(line); f.write('# ' + line + '\n')
    if mode == 'detect':
        photos = [l.split('\t', 1)[1].strip() for l in open(what) if l.startswith('in\t')]
        for name, binary in bins:
            run(name, binary, ['batch', '--json', os.path.join(ram, 'warm')])
        f.write('round\tphoto\tbinary\tseconds\tload1\tothers\tsame\n')
        per = {}
        for r in range(rounds):
            for i, ph in enumerate(photos):
                k = (r + i) % len(bins)
                for name, binary in bins[k:] + bins[:k]:
                    load, oth = os.getloadavg()[0], others()
                    dt, o = run(name, binary, ['detect', '--json', ph])
                    same = o == ref.setdefault((name, ph), o)
                    per.setdefault((ph, name), []).append(dt)
                    f.write(f'{r + 1}\t{os.path.relpath(ph, ram)}\t{name}\t{dt:.4f}\t{load:.2f}\t{oth}\t{same}\n'); f.flush()
                    if not same:
                        sys.exit(f'{name} {ph}: output differs from its first run')
            print(f'round {r + 1} done', flush=True)
        ratios = []
        for ph in photos:
            mb, md = statistics.median(per[(ph, 'B')]), statistics.median(per[(ph, 'D')])
            ratios.append(md / mb)
            line = f'{os.path.relpath(ph, ram)}: B {mb:.4f} s, D {md:.4f} s, D/B {md / mb:.3f}'
            print(line); f.write('# ' + line + '\n')
        line = f'median over {len(photos)} photos of D/B: {statistics.median(ratios):.3f}'
        print(line); f.write('# ' + line + '\n')
