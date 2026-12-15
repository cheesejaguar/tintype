#!/usr/bin/env python3
"""Build the manifests of the live-check replay (docs/runbooks/live-check.md).

Development clips only. Writes, under --out:

- pool.tsv: authentic calibration clips. The 950 video calibration clips
  (Kinetics-400, MSR-VTT, MSVD, Frontier), the 11,611 `vcal2` clips and the
  296 MSVD clips of ComGenVid batch 3 (confirmation 4).
- generated.tsv: ComGenVid batch 3's 298 Sora and Veo 3 clips and
  GenVideo-Val's generated .mp4/.mov clips.
- transfer.tsv: GenVideo-Val's authentic clips (MSR-VTT), less those already
  in the calibration clips: a second authentic set the cutoffs are not set on.
- partners.tsv: pairs of one authentic and one generated clip, both at least
  7.9 s long, for the change-of-source sessions.

Manifest columns: path, label, generator, dataset, parent_id, scene_id,
source_id. parent_id is the independence group: clips cut from one source
video share it (Kinetics and MSVD by YouTube ID, EPIC-KITCHENS by recording,
HMDB51 by source video, YT-UGC by video); every other clip is its own group.
source_id is the collection.

Durations (for the pairs only) come from `batch --json` outputs given with
--durations (the VP1 scoring of the same clips by the shipped binary).
Python 3 standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import sys

# Never let these into a manifest, whatever a listing returns (AGENTS.md and the Darkroom guard).
REFUSED = ("opensdi", "megalith", "semi-truths", "semitruths", "pico-banana", "picobanana", "fresh11", "confirm16",
           "confirm17", "blind.frozen", "/blind", "clips-blind", "mintvid", "openvid", "hdtf", "vfhq", "rapidata",
           "dfdc", "swapdiag", "quarantine-excluded-footage", "excluded-footage")
VIDEO = (".mp4", ".mov")


def refused(path):
    p = path.lower()
    return any(r in p for r in REFUSED)


def files_under(root):
    out = []
    for d, _, names in os.walk(root):
        out.extend(os.path.join(d, n) for n in names if n.lower().endswith(VIDEO) and not n.startswith("._"))
    return sorted(out)


def yt_group(name):
    """YouTube ID of a Kinetics (`ID_000017_000027`) or MSVD (`ID_49_55`) clip name."""
    m = re.match(r"^(.{11})_\d+_\d+$", name)
    return "yt:" + m.group(1) if m else None


def calib_row(path):
    stem = os.path.splitext(os.path.basename(path))[0].split("_", 1)[1]  # drop the 4-digit index
    if stem.startswith("msrvtt_"):
        return "calib-msrvtt", "msrvtt:" + stem.split("_", 1)[1]
    g = yt_group(stem)
    if g:
        # Kinetics names carry six-digit times; MSVD names carry plain seconds.
        return ("calib-k400" if re.search(r"_\d{6}_\d{6}$", stem) else "calib-msvd"), g
    return "calib-frontier", "frontier:" + stem


def vcal2_group(source, path):
    name = os.path.splitext(os.path.basename(path))[0]
    if source == "epic":
        m = re.match(r"^(P\d+_\d+)_\d+$", name)
        return "epic:" + (m.group(1) if m else name)
    if source == "hmdb51":
        return "hmdb51:" + re.sub(r"_\d+$", "", name)
    if source == "ytugc":
        return "ytugc:" + name.split("_crf_")[0]
    return f"{source}:{name}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--calib", default="/Volumes/veracity-data/data/varm-eval/calib/clips")
    ap.add_argument("--vcal2", default="/Volumes/veracity-data/downloads/vcal2/list.tsv")
    ap.add_argument("--comgenvid", default="/Volumes/veracity-data/data/varm-eval/confirm4-comgenvid/videos")
    ap.add_argument("--genvideo", default="/Volumes/veracity-data/downloads/genvideo/val/GenVideo-Val")
    ap.add_argument("--durations", nargs="*", default=[], help="batch --json outputs with duration_s per path")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pilot", type=int, default=400, help="also write pilot/: every Nth clip and the first three pairs")
    a = ap.parse_args()

    pool, generated, transfer = [], [], []
    for p in files_under(a.calib):
        dataset, group = calib_row(p)
        pool.append((p, 0, "real", dataset, group, "calib"))
    with open(a.vcal2) as f:
        for line in f:
            p, label, source = line.rstrip("\n").split("\t")
            assert label == "0", line
            pool.append((p, 0, "real", "vcal2-" + source, vcal2_group(source, p), "vcal2"))
    for p in files_under(os.path.join(a.comgenvid, "real")):
        name = os.path.splitext(os.path.basename(p))[0]
        pool.append((p, 0, "real", "comgenvid-msvd", yt_group(name) or "msvd:" + name, "comgenvid"))
    for p in files_under(os.path.join(a.comgenvid, "fake")):
        gen = os.path.basename(os.path.dirname(p))
        name = os.path.basename(p)
        # Sora clips are posts named user_postid: one user's posts form one group.
        group = "sora-user:" + name.rsplit("_", 1)[0] if gen == "Sora" else "comgenvid:" + name
        generated.append((p, 1, gen, "comgenvid", group, "comgenvid"))
    for p in files_under(os.path.join(a.genvideo, "Fake")):
        gen = os.path.relpath(p, os.path.join(a.genvideo, "Fake")).split(os.sep)[0]
        generated.append((p, 1, gen, "genvideo-val", "genvideo:" + os.path.relpath(p, a.genvideo), "genvideo-val"))
    calib_msrvtt = {r[4] for r in pool if r[3] == "calib-msrvtt"}
    for p in files_under(os.path.join(a.genvideo, "Real")):
        group = "msrvtt:" + os.path.splitext(os.path.basename(p))[0].split("_", 1)[1]
        if group not in calib_msrvtt:
            transfer.append((p, 0, "real", "genvideo-val-msrvtt", group, "genvideo-val"))

    rows = pool + generated + transfer
    bad = [r[0] for r in rows if refused(r[0])]
    if bad:
        sys.exit(f"refused paths in the listing ({len(bad)}), e.g. {bad[0]}")
    paths = [r[0] for r in rows]
    if len(set(paths)) != len(paths):
        sys.exit("a clip is listed twice")

    os.makedirs(a.out, exist_ok=True)
    for name, part in (("pool.tsv", pool), ("generated.tsv", generated), ("transfer.tsv", transfer)):
        with open(os.path.join(a.out, name), "w") as f:
            for p, label, gen, ds, group, coll in part:
                f.write(f"{p}\t{label}\t{gen}\t{ds}\t{group}\t-\t{coll}\n")

    # Pairs for the change-of-source sessions: long generated clips with long authentic ones.
    dur = {}
    for d in a.durations:
        with open(d) as f:
            for line in f:
                r = json.loads(line)
                if "duration_s" in r:
                    dur[r["path"]] = r["duration_s"]
    long_gen = sorted(p for p, *_ in generated if dur.get(p, 0) >= 7.9)
    long_real = sorted((p for p, *_ in pool if dur.get(p, 0) >= 7.9), key=lambda p: hashlib.sha256(p.encode()).hexdigest())
    pairs = list(zip(long_real, long_gen))
    with open(os.path.join(a.out, "partners.tsv"), "w") as f:
        for r, g in pairs:
            f.write(f"{r}\t{g}\n")

    # A pipeline check: every Nth clip of each manifest, plus the clips of the first three pairs.
    pilot_pairs = pairs[:3]
    in_pairs = {p for pair in pilot_pairs for p in pair}
    os.makedirs(os.path.join(a.out, "pilot"), exist_ok=True)
    for name, part in (("pool.tsv", pool), ("generated.tsv", generated), ("transfer.tsv", transfer)):
        with open(os.path.join(a.out, "pilot", name), "w") as f:
            for i, (p, label, gen, ds, group, coll) in enumerate(part):
                if i % a.pilot == 0 or p in in_pairs:
                    f.write(f"{p}\t{label}\t{gen}\t{ds}\t{group}\t-\t{coll}\n")
    with open(os.path.join(a.out, "pilot", "partners.tsv"), "w") as f:
        for r, g in pilot_pairs:
            f.write(f"{r}\t{g}\n")

    def count(part):
        c = {}
        for r in part:
            c[r[3]] = c.get(r[3], 0) + 1
        return ", ".join(f"{k} {v}" for k, v in sorted(c.items()))

    print(f"pool.tsv: {len(pool)} clips in {len({r[4] for r in pool})} groups ({count(pool)})")
    print(f"generated.tsv: {len(generated)} clips ({count(generated)})")
    print(f"transfer.tsv: {len(transfer)} clips ({len(calib_msrvtt)} MSR-VTT clips left out as calibration clips)")
    print(f"partners.tsv: {len(pairs)} pairs ({len(long_gen)} generated and {len(long_real)} authentic clips of 7.9 s or more; {len(dur)} durations known)")


if __name__ == "__main__":
    main()
