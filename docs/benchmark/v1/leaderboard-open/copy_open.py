#!/usr/bin/env python3
"""Copy TPB v1 open to the GPU machine as <sha256>.<ext>, one reader, at most 8 MB/s, each file hashed as it is read.

  copy_open.py        resumable: files already there with the right size are skipped (hash-open checks them all afterwards)
It stops by itself at 02:43 (exit 75): the data volume takes no new work from 02:45 to 05:45.
"""
import csv, gzip, hashlib, io, os, subprocess, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/Volumes/veracity-data/data/fresh10/'
SSH = ['ssh', '-o', 'ConnectTimeout=20', '-o', 'BatchMode=yes', os.environ['LB_SSH_HOST']]
DEST, RATE = 'A:/tintype-train/lb/open', 8e6

rows = list(csv.DictReader(gzip.open(HERE + '/../open.tsv.gz', 'rt', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE))
want = {}
for r in rows:
    want[r['sha256'] + '.' + r['path'].rsplit('.', 1)[-1].lower()] = r
subprocess.run(SSH + [f'if not exist "{DEST}" mkdir "{DEST}"'.replace('/', '\\')], check=True)
ls = subprocess.run(SSH + [f'C:\\Python313\\python.exe -c "import os;[print(e.name,e.stat().st_size) for e in os.scandir(r\'{DEST}\')]"'],
                    capture_output=True, text=True, check=True).stdout.split('\n')
have = dict(l.split() for l in ls if l.strip())
todo = [(n, r) for n, r in want.items() if have.get(n) != r['bytes']]
print(f'{len(rows)} rows, {len(want)} distinct files, {len(todo)} to copy, {sum(int(r["bytes"]) for _, r in todo) / 1e9:.2f} GB', flush=True)
if not todo:
    sys.exit(0)
p = subprocess.Popen(SSH + [f'tar -xf - -C {DEST}'], stdin=subprocess.PIPE)
tar, sent, t0, stop = tarfile.open(fileobj=p.stdin, mode='w|', format=tarfile.USTAR_FORMAT), 0, time.time(), False
for i, (n, r) in enumerate(todo, 1):
    hm = int(time.strftime('%H%M'))
    if 243 <= hm < 545:
        stop = True
        break
    b = open(ROOT + r['path'], 'rb').read()
    if hashlib.sha256(b).hexdigest() != r['sha256']:
        sys.exit('hash mismatch on the Mac: ' + r['path'])
    ti = tarfile.TarInfo(n); ti.size = len(b)
    tar.addfile(ti, io.BytesIO(b)); sent += len(b)
    time.sleep(max(0, sent / RATE - (time.time() - t0)))
    if i % 2000 == 0:
        print(f'{i}/{len(todo)} files, {sent / 1e9:.2f} GB, {sent / 1e6 / (time.time() - t0):.1f} MB/s', flush=True)
tar.close(); p.stdin.close()
rc = p.wait()
print(f'sent {sent / 1e9:.2f} GB, ssh exit {rc}' + (', stopped for the backup window' if stop else ''), flush=True)
sys.exit(75 if stop else rc)
