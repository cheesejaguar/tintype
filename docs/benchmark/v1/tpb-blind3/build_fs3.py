#!/usr/bin/env python3
"""Build FS-3, blind-3's face-swap supplement (PROTOCOL.md part 2). No detector runs.

    python3 -I build_fs3.py TPB_CHECKOUT --out fs3.tsv.gz --report fs3-build.txt

From data/store/ffpp-face/manifest.test.tsv (3,360 FF++ test face crops). A file is dropped if its SHA-256 is in
TPB v1's open split, openfake, blind-1, blind-2 or blind-3, or if its bytes equal a file of the photo training mix
(runs/v8/armL2/manifests.txt's photo manifests, or26store, land26store; same size, then same bytes). Reported only:
the FF++ video ids FS-3 shares with classic-deepfake's rows in the open split, blind-1 and blind-2 (CNNDetection
member names begin with the video id).
"""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import os
import re
import sys
from pathlib import Path

SHARE = "/Volumes/veracity-data"
HERE = Path(__file__).resolve().parent
FF = f"{SHARE}/data/store/ffpp-face/manifest.test.tsv"
SCRATCH = Path("/Users/aaron/Code/veracity-scratch")


def rows_of(p):
    return list(csv.DictReader(io.StringIO(gzip.decompress(Path(p).read_bytes()).decode()), delimiter="\t"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tpb_checkout")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    a = ap.parse_args()
    tc = Path(a.tpb_checkout).resolve()
    earlier = {"open": rows_of(tc / "docs/benchmark/v1/open.tsv.gz"), "openfake": rows_of(tc / "docs/benchmark/v1/openfake.tsv.gz"),
               "blind-1": rows_of(tc / "docs/benchmark/v1/blind.tsv.gz"), "blind-2": rows_of(HERE.parent / "tpb-blind2/blind2.tsv.gz"),
               "blind-3": rows_of(HERE / "blind3.tsv.gz")}
    known = {r["sha256"] for rs in earlier.values() for r in rs}
    cdf_videos = {re.split(r"[_.]", r["member"].rsplit("/", 1)[-1])[0] for k in ("open", "blind-1", "blind-2")
                  for r in earlier[k] if r["set"] == "classic-deepfake"}
    # the photo training mix, by size
    mans = [m for m in (SCRATCH / "runs/v8/armL2/manifests.txt").read_text().split() if m != "--manifest" and "/vstore/" not in m]
    mans += [f"{SHARE}/data/or26store/manifest.tsv", f"{SHARE}/data/land26store/manifest.tsv"]
    sizes = collections.defaultdict(list)
    for m in mans:
        mp = m if m.startswith("/") else str(SCRATCH / m)
        base = Path(mp).parent
        for line in open(mp, errors="replace"):
            rel = line.split("\t", 1)[0]
            if not rel or rel == "path":
                continue
            p = rel if rel.startswith("/") else str(base / rel)
            try:
                sizes[os.stat(p).st_size].append(p)
            except OSError:
                pass
    out, report, drop_known, drop_train = [], [], 0, 0
    per = collections.Counter()
    shared = set()
    for line in open(FF):
        f = line.rstrip("\n").split("\t")
        path, label, gen, method, video = f[0], f[1], f[2], f[8], f[5]
        data = open(path, "rb").read()
        h = hashlib.sha256(data).hexdigest()
        if h in known:
            drop_known += 1; continue
        if any(open(q, "rb").read() == data for q in sizes.get(len(data), [])):
            drop_train += 1; continue
        st = "ffpp-original" if label == "0" else f"ffpp-{method}"
        out.append({"path": path, "label": label, "set": st, "generator": gen, "source": "FaceForensics++ test (data/store/ffpp-face)",
                    "revision": "-", "container": "-", "member": os.path.basename(path), "sha256": h, "bytes": str(len(data))})
        per[(st, label)] += 1
        if video in cdf_videos:
            shared.add(video)
    for (st, lab), n in sorted(per.items()):
        report.append(f"{st} label {lab}: {n} files")
    fs_videos = {r["member"].split("_")[0] for r in out}
    report.append(f"dropped as earlier-evaluation duplicates: {drop_known}; as training duplicates: {drop_train}")
    report.append(f"FF++ source videos in FS-3: {len(fs_videos)}; also in classic-deepfake's rows (open, blind-1, blind-2): {len(shared)}")
    report.append(f"FS-3 manifest: {len(out)} files, {sum(1 for r in out if r['label'] == '1')} generated, {sum(1 for r in out if r['label'] == '0')} real")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(out[0]), delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(out)
    Path(a.out).write_bytes(gzip.compress(buf.getvalue().encode(), mtime=0))
    Path(a.report).write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
