#!/usr/bin/env python3
"""Copy the rebuilt files from the GPU machine to the Mac for Tintype's one scoring (ADDENDUM-2): at most 5 MB/s, one
stream, every file checked by SHA-256 as it arrives. Resumable.

  LB_SSH_HOST=... copy_to_mac.py REMOTE_FOLDER LOCAL_FOLDER        ssh options come from LB_SSH_OPTS
"""
import hashlib, os, shlex, subprocess, sys, tarfile, time

remote, local = sys.argv[1:3]
RATE = 5e6
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=4', *shlex.split(os.environ.get('LB_SSH_OPTS', '')), os.environ['LB_SSH_HOST']]
names = [l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blind-names.txt')) if l.strip()]
os.makedirs(local, exist_ok=True)
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
todo = [n for n in names if not os.path.exists(f'{local}/{n}') or sha(f'{local}/{n}') != n.split('.')[0]]
print(f'{len(names)} files, {len(todo)} to copy', flush=True)


class Paced:
    def __init__(self, f):
        self.f, self.n, self.t = f, 0, time.time()

    def read(self, k=-1):
        b = self.f.read(min(k, 1 << 18) if k > 0 else 1 << 18)
        self.n += len(b)
        time.sleep(max(0, self.n / RATE - (time.time() - self.t)))
        return b


if todo:
    # the list goes over as a file: Windows tar waits for ever on the end of a list piped through ssh
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
        f.write('\n'.join(todo) + '\n'); f.flush()
        subprocess.run(['scp', '-q', *SSH[1:-1], f.name, f'{SSH[-1]}:{remote}-todo.txt'], check=True, timeout=120)
    p = subprocess.Popen(SSH + [f'tar -cf - -C {remote} -T {remote}-todo.txt'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    r, want, got = Paced(p.stdout), set(todo), 0
    with tarfile.open(fileobj=r, mode='r|', bufsize=1 << 18) as t:
        for m in t:
            if not m.isfile():
                continue
            n, b = os.path.basename(m.name), t.extractfile(m).read()
            if n not in want or hashlib.sha256(b).hexdigest() != n.split('.')[0]:
                sys.exit('unexpected or damaged file: ' + n)
            with open(f'{local}/{n}.part', 'wb') as f:
                f.write(b)
            os.replace(f'{local}/{n}.part', f'{local}/{n}')
            got += 1
            if got % 2000 == 0:
                print(f'{got}/{len(todo)} files, {r.n / 1e9:.2f} GB, {r.n / 1e6 / (time.time() - r.t):.1f} MB/s', flush=True)
    p.wait()
for e in os.scandir(local):                     # exFAT side files, and anything else that isn't on the list
    if e.name.startswith('._') or e.name.endswith('.part'):
        os.remove(e.path)
have = {e.name for e in os.scandir(local)}
bad = [n for n in names if n not in have or sha(f'{local}/{n}') != n.split('.')[0]]
print(f'{len(names)} files checked on the Mac by SHA-256, {len(bad)} missing or wrong, {len(have - set(names))} extra', flush=True)
sys.exit(1 if bad or have - set(names) else 0)
