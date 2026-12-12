#!/usr/bin/env python3
"""Start gate for the timed blocks (ADDENDUM-2). It never waits: if anything else runs, it says what and refuses (exit 3).

  gate.py check                   the gate alone
  gate.py smoke fast|slow         each detector once on the 100 warm-up photos, rows and errors only, no times shown
  gate.py run fast|slow OUT.tsv   the gate, then speed_run.py timed
DARKROOM_DB: the job queue's database. Any other unpaused job running on this Mac is a refusal, and so are a backup, a copy, a build,
network or disk traffic above 1 MB/s, a GPU above 10% and a load above 3, measured over 20 seconds.
"""
import os, re, sqlite3, subprocess, sys, time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import speed_run as s

sh = lambda *c: subprocess.run(c, capture_output=True, text=True).stdout


def net():
    t = 0
    for l in sh('netstat', '-ibn').splitlines():
        f = l.split()
        if len(f) > 9 and f[0].startswith('en') and f[2].startswith('<Link'):
            t += int(f[-5]) + int(f[-2])
    return t


def gate():
    why = []
    db = sqlite3.connect('file:' + os.path.expanduser(os.environ['DARKROOM_DB']) + '?mode=ro', uri=True)
    for i, n, h, c in db.execute("select id, name, host, coalesce(command, '') from job where status = 'running' and paused_at is null"):
        if h == 'mac' and 'gate.py run' not in c:
            why.append(f'Darkroom job #{i} {n}')
    names = {'cargo', 'rustc', 'tintype', 'rsync', 'scp', 'tar', 'asr', 'hdiutil', 'ffmpeg', 'curl', 'cp', 'ditto', 'git', 'uv', 'clang', 'ld'}
    why += [f'process {n} ({c:.0f}% CPU)' for n, st, c in s.procs() if not st.startswith('T') and (c >= 50 or (c >= 1 and (n in names or n.startswith('tintype'))))]
    g, n0, t0 = [], net(), time.time()
    disk = sh('iostat', '-d', '-w', '10', '-c', '3').splitlines()[-1].split()
    for _ in range(3):
        g.append(s.gpu()); time.sleep(1)
    mb = (net() - n0) / 1e6 / (time.time() - t0)
    io = sum(float(x) for x in disk[2::3])
    if mb > 1: why.append(f'network {mb:.1f} MB/s')
    if io > 1: why.append(f'disks {io:.1f} MB/s')
    if max(g) > 10: why.append(f'GPU {max(g)}%')
    if os.getloadavg()[0] > 3: why.append(f'load {os.getloadavg()[0]:.1f}')
    if not os.path.exists(s.RAM + '/sample.txt'): why.append('the RAM disk is not ready')
    print(time.strftime('%H:%M:%S'), f'network {mb:.2f} MB/s, disks {io:.2f} MB/s, GPU {max(g)}%, load {os.getloadavg()[0]:.2f}')
    print('gate: ' + ('clear' if not why else 'REFUSED: ' + '; '.join(why)), flush=True)
    return not why


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'smoke':
        for d in s.BLOCK[sys.argv[2]]:
            dt, n, e, mb = s.run(d, 'warm')
            print(f'{d}: rows {n}, errors {e}, peak memory {"measured" if mb > 0 else "MISSING"}', flush=True)
        sys.exit(0)
    if not gate():
        sys.exit(3)
    if what == 'run':
        s.timed(sys.argv[2], sys.argv[3])
