#!/usr/bin/env python3
"""Download one file over many HTTP range requests at once, resumably.

For servers that cap each connection (figshare's S3 links run at about
0.5 MB/s per connection). Every request starts from the given URL, so a
short-lived redirect (figshare signs its S3 links for 10 seconds) is fetched
afresh each time. Finished chunks are recorded next to the output, so a rerun
fetches only what is missing. Standard library only.

    python3 -I pget.py URL OUT --size BYTES [--workers 16] [--chunk-mb 64] [--md5 HEX | --sha256 HEX]
"""
import argparse
import hashlib
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "tpb-v2-fetch/1"


def fetch(url, fd, start, end, tries=12):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                if r.status != 206:
                    raise IOError(f"status {r.status} for a range request")
                pos = start
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    os.pwrite(fd, b, pos)
                    pos += len(b)
                if pos != end + 1:
                    raise IOError(f"short read {pos - start} of {end + 1 - start}")
            return
        except Exception:  # retried, then raised
            if t == tries - 1:
                raise
            time.sleep(min(60, 5 * (t + 1)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--chunk-mb", type=int, default=64)
    ap.add_argument("--md5")
    ap.add_argument("--sha256")
    a = ap.parse_args()
    if os.path.exists(a.out + ".ok"):
        print(f"have {a.out}")
        return
    part, done_p = a.out + ".part", a.out + ".chunks"
    chunk = a.chunk_mb << 20
    n = (a.size + chunk - 1) // chunk
    done = set()
    if os.path.exists(done_p):
        done = {int(x) for x in open(done_p).read().split()}
    fd = os.open(part, os.O_RDWR | os.O_CREAT, 0o644)
    if os.fstat(fd).st_size != a.size:
        os.ftruncate(fd, a.size)
    lock, t0, got = threading.Lock(), time.time(), [0]
    todo = [i for i in range(n) if i not in done]
    print(f"{a.out}: {n} chunks, {len(todo)} to fetch", flush=True)

    def one(i):
        s = i * chunk
        e = min(a.size, s + chunk) - 1
        fetch(a.url, fd, s, e)
        with lock:
            with open(done_p, "a") as f:
                f.write(f"{i}\n")
            got[0] += e + 1 - s
            got.append(i)
            if (len(got) - 1) % 16 == 0:
                print(f"  {got[0] / 1e9:.1f} GB, {got[0] / 1e6 / (time.time() - t0):.1f} MB/s", flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, todo))
    os.fsync(fd)
    os.close(fd)
    h = hashlib.md5() if a.md5 else hashlib.sha256()
    sha = hashlib.sha256()
    with open(part, "rb") as f:
        while True:
            b = f.read(16 << 20)
            if not b:
                break
            h.update(b)
            if a.md5:
                sha.update(b)
    digest = h.hexdigest()
    want = a.md5 or a.sha256
    if want and digest != want:
        sys.exit(f"{a.out}: checksum mismatch {digest} != {want}")
    os.replace(part, a.out)
    open(a.out + ".ok", "w").close()
    os.remove(done_p)
    print(f"ok {a.out} sha256 {(sha if a.md5 else h).hexdigest()}", flush=True)


if __name__ == "__main__":
    main()
