#!/usr/bin/env python3
"""Build the blind-4 manifest under PROTOCOL.md (TPB v1's last unused files).

build_blind3.py (../tpb-blind3/build_blind3.py) with: blind-3 also excluded (members, their CRC-32/size, hashes)
beside blind-1 and blind-2, and every So-Fake-OOD shard unread by any plans.rs, the open split or blind-1/2/3.
The training-duplicate table is as blind-3's. No detector runs.

    python3 build_blind4.py TPB_CHECKOUT --out blind4.tsv.gz --report blind4-build.txt --root /Volumes/veracity-data/data/tpb-blind4
"""
import argparse
import collections
import glob
import gzip
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SHARE = "/Volumes/veracity-data"
AIGIB = ("HorizonTEL/AIGIBench", "e44ec40efe5117a5ccdaa6ff0e89ed934d03d310")
CNND = ("sywang/CNNDetection", "f287cf3c3e92ca2e5451ce200bab8b6f5e0175b2")
SOFAKE = ("saberzl/So-Fake-OOD", "b4b34d16fda2020c2923a21d431d1ab3acbdbaff")
PLANS = ["/Users/aaron/Code/veracity-scratch/perf-e2e/src/plans.rs", "/Users/aaron/Code/veracity-scratch/wt-pr55/src/plans.rs",
         "/Users/aaron/.codex/worktrees/afe8/veracity/src/plans.rs"]
BLIND2 = Path(__file__).resolve().parent.parent / "tpb-blind2/blind2.tsv.gz"
BLIND3 = Path(__file__).resolve().parent.parent / "tpb-blind3/blind3.tsv.gz"
EXTRA_STORES = [f"{SHARE}/data/land26store/manifest.tsv", f"{SHARE}/data/or26store/manifest.tsv"]
MULT = 3
IMAGE = re.compile(r"\.(png|jpe?g|webp|tiff?|bmp|gif)$", re.I)
FOLDER = re.compile(r"(?:^|/)data/fresh\d*/(aigibench-[^/]+|classic-[^/]+)/(.+)$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tpb_checkout")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--size-cache", default=f"{SHARE}/data/tpb-store-sizes-blind4.json")
    a = ap.parse_args()
    tc = Path(a.tpb_checkout).resolve()
    report = []
    sys.path.insert(0, str(tc / "scripts/benchmark"))
    import tpb
    import build_blind_v1 as v1  # reuse its helpers; its docs/manifests path resolves inside the checkout

    root = Path(a.root)
    root.mkdir(parents=True, exist_ok=True)
    open_rows = tpb.read_manifest(tc / "docs/benchmark/v1/open.tsv.gz")
    openfake_rows = tpb.read_manifest(tc / "docs/benchmark/v1/openfake.tsv.gz")
    blind1 = tpb.read_manifest(tc / "docs/benchmark/v1/blind.tsv.gz")
    blind2 = tpb.read_manifest(BLIND2)
    blind3 = tpb.read_manifest(BLIND3)
    earlier = blind1 + blind2 + blind3
    want = collections.Counter((r["set"], r["label"]) for r in open_rows)
    gen_of = {(r["set"], r["label"]): r["generator"] for r in open_rows}
    folder_of = {}
    for r in open_rows:
        if r["source"] in (AIGIB[0], CNND[0]):
            folder_of[r["set"]] = (r["path"].split("/", 1)[0], r["container"], r["member"].split("/", 1)[0] + "/")
    used = v1.used_members()
    hashes = v1.known_hashes(open_rows, openfake_rows) | {r["sha256"] for r in earlier}
    b1_members = collections.defaultdict(set)  # blind-1, blind-2 and blind-3 members
    for r in earlier:
        if r["source"] in (AIGIB[0], CNND[0]):
            b1_members[r["container"]].add(r["member"])
    sizes = v1.store_sizes(Path(a.size_cache))
    for m in EXTRA_STORES:  # stores outside data/store/ that trained the land26 candidates
        root_m = Path(m).parent
        for line in open(m, errors="replace"):
            rel = line.split("\t", 1)[0]
            p = rel if rel.startswith("/") else str(root_m / rel)
            try:
                sizes.setdefault(os.stat(p).st_size, []).append(p)
            except OSError:
                pass
    # So-Fake-OOD shards read before: plans, the open split, blind-1, blind-2, blind-3
    read_shards = set()
    for p in PLANS:
        txt = Path(p).read_text()
        for call in re.findall(r"sofake_ood\(&\[([^\]]*)\]", txt) + re.findall(r"SOFAKE_SHARDS: \[&str; \d+\] = \[([^\]]*)\]", txt):
            read_shards |= set(re.findall(r'"(\d{5})"', call))
    for r in open_rows + earlier:
        mm = re.search(r"test_image-(\d{5})-of-00046", r.get("container", ""))
        if mm:
            read_shards.add(mm.group(1))
    unread = [f"{i:05d}" for i in range(46) if f"{i:05d}" not in read_shards]
    SOFAKE_SHARDS = unread  # blind-4 takes every unread shard
    report.append(f"So-Fake-OOD shards read before: {len(read_shards)} {sorted(read_shards)}; unread {unread}; chosen {SOFAKE_SHARDS}")
    print(report[-1], flush=True)
    memo, out = {}, []

    archives = collections.defaultdict(list)
    for st, (folder, container, prefix) in folder_of.items():
        archives[container].append((st, folder, prefix))
    zips, used_crc = {}, set()
    for container, sets in archives.items():
        src = AIGIB if container.startswith("test/") else CNND
        z = tpb.RemoteZip(src[0], src[1], container)
        zips[container] = (src, z, z.info)
        for st, folder, prefix in sets:
            for mem in used.get(folder, ()):
                i = z.info.get(mem)
                if i:
                    used_crc.add((i.CRC, i.file_size))
        for mem in b1_members.get(container, ()):
            i = z.info.get(mem)
            if i:
                used_crc.add((i.CRC, i.file_size))
    ckpt = Path(str(a.out) + ".partial.jsonl")
    done = {}
    if ckpt.exists():
        for line in ckpt.read_text().splitlines():
            d = json.loads(line)
            done[(d["set"], d["label"])] = d
    for container, sets in archives.items():
        src, z, info = zips[container]
        b1 = b1_members.get(container, set())
        for st, folder, prefix in sets:
            u = used.get(folder, set())
            for label, cls in (("0", "/0_real/"), ("1", "/1_fake/")):
                n = MULT * want.get((st, label), 0)
                if not n:
                    continue
                if (st, label) in done:
                    d = done[(st, label)]
                    out.extend(d["rows"]); hashes.update(r["sha256"] for r in d["rows"]); report.append(d["line"])
                    if d.get("dropped_set"):
                        out = [r for r in out if r["set"] != st]
                        break
                    continue
                cand = sorted(m for m, i in info.items()
                              if m.startswith(prefix) and cls in m and IMAGE.search(m)
                              and m not in u and m not in b1 and (i.CRC, i.file_size) not in used_crc)
                line = f"{st} {cls.strip('/')}: {len(cand)} unused, open split has {n // MULT}, cap {n}"
                if len(cand) < 100:
                    report.append(line + " -> set dropped (fewer than 100 unused)")
                    with ckpt.open("a") as f:
                        f.write(json.dumps({"set": st, "label": label, "rows": [], "line": report[-1], "dropped_set": True}) + "\n")
                    out = [r for r in out if r["set"] != st]
                    print(report[-1], flush=True)
                    break
                chosen = v1.pick(cand, min(n, len(cand)))
                drop_known = drop_train = 0
                start = len(out)
                for mem, data in z.read_many(chosen, workers=32):
                    h = hashlib.sha256(data).hexdigest()
                    if h in hashes:
                        drop_known += 1; continue
                    if v1.in_training(data, sizes, memo):
                        drop_train += 1; continue
                    hashes.add(h)
                    r = {"path": f"{st}/{mem}", "label": label, "set": st, "generator": gen_of[(st, label)],
                         "source": src[0], "revision": src[1], "container": container, "member": mem,
                         "sha256": h, "bytes": str(len(data))}
                    tpb.put(root, r, data)
                    out.append(r)
                report.append(line + f" -> {len(chosen)} chosen, {drop_known} dropped as earlier-evaluation duplicates, "
                              f"{drop_train} as training duplicates")
                with ckpt.open("a") as f:
                    f.write(json.dumps({"set": st, "label": label, "rows": out[start:], "line": report[-1]}) + "\n")
                print(report[-1], flush=True)
    for x in SOFAKE_SHARDS:
        if ("sofake-ood", x) in done:
            d = done[("sofake-ood", x)]
            out.extend(d["rows"]); hashes.update(r["sha256"] for r in d["rows"]); report.append(d["line"])
            continue
        container = f"data/test_image-{x}-of-00046.parquet"
        start = len(out)
        pf, i, kept, drop_known, drop_train, skipped = tpb.open_remote_parquet(SOFAKE[0], SOFAKE[1], container), 0, 0, 0, 0, 0
        for batch in pf.iter_batches(columns=["image", "label", "generator", "source_platform"], batch_size=64):
            for img, lab, gen, plat in zip(*(batch.column(c).to_pylist() for c in range(4))):
                lab = (lab or "").upper()
                data = (img or {}).get("bytes") if isinstance(img, dict) else img
                if lab not in ("FULL_SYNTHETIC", "REAL") or not data:
                    skipped += 1; i += 1; continue
                h = hashlib.sha256(data).hexdigest()
                if h in hashes:
                    drop_known += 1
                elif v1.in_training(data, sizes, memo):
                    drop_train += 1
                else:
                    hashes.add(h)
                    ext = ("png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "jpg" if data[:2] == b"\xff\xd8" else
                           "webp" if data[8:12] == b"WEBP" else "tif" if data[:4] in (b"II*\0", b"MM\0*") else
                           "gif" if data[:3] == b"GIF" else "bmp" if data[:2] == b"BM" else "bin")
                    label = "1" if lab == "FULL_SYNTHETIC" else "0"
                    r = {"path": f"sofake-ood/test_image-{x}-of-00046/{i:07d}.{ext}", "label": label,
                         "set": "sofake-ood", "generator": (gen or "unknown") if label == "1" else f"real:{plat or 'sofake-ood'}",
                         "source": SOFAKE[0], "revision": SOFAKE[1], "container": container, "member": str(i),
                         "sha256": h, "bytes": str(len(data))}
                    tpb.put(root, r, data)
                    out.append(r)
                    kept += 1
                i += 1
        report.append(f"sofake-ood shard {x}: {i} rows, {kept} kept, {skipped} not REAL/FULL_SYNTHETIC, "
                      f"{drop_known} earlier-evaluation duplicates, {drop_train} training duplicates")
        with ckpt.open("a") as f:
            f.write(json.dumps({"set": "sofake-ood", "label": x, "rows": out[start:], "line": report[-1]}) + "\n")
        print(report[-1], flush=True)
    tpb.write_manifest(a.out, out)
    c = collections.Counter((r["set"], r["label"]) for r in out)
    report.append(f"blind-4 manifest: {len(out)} files, {sum(v for (s, l), v in c.items() if l == '1')} generated, "
                  f"{sum(v for (s, l), v in c.items() if l == '0')} real, {len({s for s, _ in c})} sets")
    Path(a.report).write_text("\n".join(report) + "\n")
    print(report[-1])


if __name__ == "__main__":
    main()
