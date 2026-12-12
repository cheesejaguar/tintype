#!/usr/bin/env python3
"""Matched Mac speed rounds for nine published detectors beside Tintype v0.6.0 (PROTOCOL.md, ADDENDUM-1).

  speed_run.py ram TPBRAM.tar           make the RAM disk and fill it with the speed sample and its warm-up, hashes checked
  speed_run.py timed fast|slow OUT.tsv  the registered run of one block: three rotated rounds, each pass after a warm-up pass
Environment: LB_MAC (src/, weights/, envs/), TT_RELEASE (the v0.6.0 checkout with target/release/tintype and models/).
Before every pass the script waits until no cargo, rustc, other tintype, backup or copy runs and the GPU is under 30% busy.
"""
import csv, gzip, hashlib, os, re, statistics, subprocess, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
RAM = '/Volumes/LBRAM'
OPEN = HERE + '/../../open.tsv.gz'


def rows():
    u = sorted(csv.DictReader(gzip.open(OPEN, 'rt', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE), key=lambda x: (x['sha256'], x['path']))
    return {'sample': u[:2000], 'warm': u[2000:2100]}


def ram(tar):
    if not os.path.ismount(RAM):
        dev = subprocess.run(['hdiutil', 'attach', '-nomount', f'ram://{4 * 2**30 // 512}'], capture_output=True, text=True, check=True).stdout.split()[0]
        subprocess.run(['diskutil', 'quiet', 'eraseVolume', 'APFS', 'LBRAM', dev], check=True)
    want = {f'{w}/{x["path"]}': x['sha256'] for w, L in rows().items() for x in L}
    n = 0
    with tarfile.open(tar) as t:
        for m in t:
            p = m.name.removeprefix('./')
            if m.isfile() and p in want:
                b = t.extractfile(m).read()
                assert hashlib.sha256(b).hexdigest() == want[p], p
                os.makedirs(os.path.dirname(f'{RAM}/{p}'), exist_ok=True)
                open(f'{RAM}/{p}', 'wb').write(b); n += 1
    assert n == len(want) == 2100, (n, len(want))
    for w, L in rows().items():
        open(f'{RAM}/{w}.txt', 'w').write(''.join(x['path'] + '\n' for x in L))
    print(n, 'files on the RAM disk, every SHA-256 matches')


DEV = dict(detectra='coreml', raiw='cpu')
BLOCK = dict(fast=['tintype', 'detectra', 'univfd', 'rine', 'fatformer', 'clip', 'raiw'], slow=['tintype', 'smaug', 'spai', 'dmimage'])


def argv(d, w):
    if d == 'tintype':
        return [os.environ['TT_RELEASE'] + '/target/release/tintype', 'batch', '--json', f'{RAM}/{w}']
    L = os.environ['LB_MAC']
    return [f'{L}/envs/{"spai" if d == "spai" else "main"}/bin/python', HERE + '/mac_score.py', d, f'{RAM}/{w}', f'{RAM}/{w}.txt', f'{RAM}/{d}.{w}.jsonl',
            '--device', DEV.get(d, 'gpu')]


def gpu():
    o = subprocess.run(['ioreg', '-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', o)
    return int(m[1]) if m else -1


def procs():
    L = []
    for l in subprocess.run(['ps', '-Ao', 'pid=,stat=,pcpu=,comm='], capture_output=True, text=True).stdout.splitlines():
        f = l.split(None, 3)
        if len(f) == 4 and int(f[0]) != os.getpid():
            L.append((os.path.basename(f[3].strip()), f[1], float(f[2])))
    return L


def quiet():
    while True:
        bad = [n for n, st, c in procs() if not st.startswith('T') and (n in ('cargo', 'rustc') or (n in ('tintype', 'rsync', 'scp', 'tar', 'asr', 'hdiutil') and c >= 1))]
        g = gpu()
        if not bad and g < 30:
            return g
        print(time.strftime('%H:%M:%S'), 'waiting:', bad[:4], f'GPU {g}%', flush=True); time.sleep(15)


def run(d, w):
    env = {**os.environ, 'TINTYPE_MODEL_DIR': os.environ['TT_RELEASE'] + '/models', 'TINTYPE_GPU_CACHE': f'{RAM}/cache-tintype'}
    os.makedirs(f'{RAM}/cache-tintype', exist_ok=True)
    with open(f'{RAM}/{d}.{w}.out', 'w') as f:
        t0 = time.monotonic()
        p = subprocess.run(['/usr/bin/time', '-l', *argv(d, w)], env=env, stdout=f, stderr=subprocess.PIPE, text=True)
        dt = time.monotonic() - t0
    if p.returncode and 'could not be scored' not in p.stderr:
        sys.exit(f'{d} {w}: exit {p.returncode}\n{p.stderr[-1500:]}')
    out = [l for l in open(f'{RAM}/{d}.{w}.out' if d == 'tintype' else f'{RAM}/{d}.{w}.jsonl') if l.startswith('{')]
    m = re.search(r'(\d+)\s+peak memory footprint', p.stderr)
    return dt, len(out), sum('"error"' in l for l in out), int(m[1]) / 1e6 if m else -1


def timed(block, out):
    K = BLOCK[block]
    s = len(K) // 3 or 1
    ms = {d: [] for d in K}
    with open(out, 'w') as f:
        f.write('round\tdetector\tdevice\tseconds\tms_per_image\trows\terrors\tpeak_mb\tload1\tgpu_before\tbusy\n')
        for r in range(3):
            for d in K[r * s:] + K[:r * s]:
                quiet(); run(d, 'warm')
                g, load = quiet(), os.getloadavg()[0]
                hot = ';'.join(f'{n}:{c:.0f}' for n, st, c in procs() if c > 20) or '-'
                dt, n, e, mb = run(d, 'sample')
                if n != 2000:
                    sys.exit(f'{d}: {n} rows')
                ms[d].append(dt / 2)
                f.write(f'{r + 1}\t{d}\t{DEV.get(d, "gpu")}\t{dt:.2f}\t{dt / 2:.3f}\t{n}\t{e}\t{mb:.1f}\t{load:.2f}\t{g}\t{hot}\n'); f.flush()
                print(f'{time.strftime("%H:%M:%S")} round {r + 1} {d}: {dt / 2:.3f} ms per image, {e} errors, peak {mb:.0f} MB, load {load:.2f}', flush=True)
    for d in K:
        print(f'{d}: median {statistics.median(ms[d]):.3f} ms')


if __name__ == '__main__':
    ram(sys.argv[2]) if sys.argv[1] == 'ram' else timed(sys.argv[2], sys.argv[3])
