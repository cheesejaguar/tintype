#!/usr/bin/env python3
"""Fetch every file of a Hugging Face dataset repository at a pinned revision, gently.

For repositories of many small files, where huggingface_hub's snapshot_download makes
one API call per file and trips Hugging Face's per-IP limit for anonymous use (429).
This lists the tree once (a few paginated API calls, cached in OUT/tree.json), then
fetches each file from its resolve URL at a fixed rate, checking each LFS file's
SHA-256 as it streams. Files already present with the right hash are kept, so a rerun
resumes. Writes OUT/verified.ok when every file is present and checked. Standard
library only.

    python3 -I hf_files.py REPO REV OUT [--rate 6] [--workers 8]
"""
import argparse
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "tpb-v2-fetch/1"


def get(url, tries=40):
    for t in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or t == tries - 1:
                raise
            wait = 300 if e.code == 429 else 30
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if t == tries - 1:
                raise
            wait = 30
        print(f"  retry in {wait}s: {url[:120]}", flush=True)
        time.sleep(wait)


def tree(repo, rev, out):
    cache = os.path.join(out, "tree.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    files, url = [], f"https://huggingface.co/api/datasets/{repo}/tree/{rev}?recursive=true"
    while url:
        with get(url) as r:
            files += [f for f in json.loads(r.read()) if f["type"] == "file"]
            nxt = [p.split(";")[0].strip("<> ") for p in r.headers.get("Link", "").split(",") if 'rel="next"' in p]
            url = nxt[0] if nxt else None
        time.sleep(2)
    os.makedirs(out, exist_ok=True)
    json.dump(files, open(cache + ".tmp", "w"))
    os.replace(cache + ".tmp", cache)
    return files


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("rev")
    ap.add_argument("out")
    ap.add_argument("--rate", type=float, default=6.0, help="file requests per second, at most")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "verified.ok")):
        print(f"have {a.out}")
        return
    files = tree(a.repo, a.rev, a.out)
    print(f"{a.repo}@{a.rev}: {len(files)} files, {sum(f['size'] for f in files) / 1e9:.1f} GB", flush=True)
    lock, nxt, done, bad = threading.Lock(), [time.time()], [0, 0], []

    def slot():
        with lock:
            t = max(nxt[0], time.time())
            nxt[0] = t + 1.0 / a.rate
        time.sleep(max(0.0, t - time.time()))

    def one(f):
        p = os.path.join(a.out, f["path"])
        want = (f.get("lfs") or {}).get("oid")
        if os.path.exists(p) and os.path.getsize(p) == f["size"] and (not want or sha256_file(p) == want):
            ok = True
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            url = (f"https://huggingface.co/datasets/{a.repo}/resolve/{a.rev}/"
                   + urllib.parse.quote(f["path"]))
            ok = False
            for t in range(6):
                slot()
                h, n = hashlib.sha256(), 0
                with get(url) as r, open(p + ".part", "wb") as w:
                    for b in iter(lambda: r.read(1 << 20), b""):
                        h.update(b)
                        w.write(b)
                        n += len(b)
                if n == f["size"] and (not want or h.hexdigest() == want):
                    os.replace(p + ".part", p)
                    ok = True
                    break
                time.sleep(10)
        with lock:
            done[0] += 1
            if not ok:
                bad.append(f["path"])
            if done[0] % 2000 == 0:
                print(f"  {done[0]}/{len(files)} files, {len(bad)} bad", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, files))
    print(f"{a.out}: {len(files)} files, {len(bad)} failed or mismatched {bad[:5]}", flush=True)
    if bad:
        sys.exit(1)
    open(os.path.join(a.out, "verified.ok"), "w").close()


if __name__ == "__main__":
    main()
