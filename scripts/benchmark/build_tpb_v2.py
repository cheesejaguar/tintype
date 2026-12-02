#!/usr/bin/env python3
"""Build TPB v2 draw A under docs/benchmark/v2/PROTOCOL.md and ADDENDUM-1.md.

This is the record of how draw A was chosen. It reads the research data
share for the earlier manifests it must avoid (paths, sizes and hashes; no
score file), so it runs only where that share is mounted. Run it with the
build venv (Pillow, numpy):

    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py refs     # rule 5's reference hashes (no v2 file)
    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py list     # pass 1: list, split, hash (needs t_C committed)
    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py select   # rules, picks, caps, minimum; report
    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py copy     # pass 2: chosen files to A/, manifest
    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py fc       # format-controlled copies, their manifest
    envs/tpbv2/bin/python scripts/benchmark/build_tpb_v2.py audit    # header-only format audit per set

Stages keep their state under $WORK (on the share), so a stage can be rerun
after a crash. No detector runs here.
"""
import argparse
import collections
import glob
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps, features

Image.MAX_IMAGE_PIXELS = None  # dataset photos, not untrusted uploads: large panoramas must still hash

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tpb  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SHARE = "/Volumes/veracity-data"
V2 = f"{SHARE}/data/tpb-v2"
SRC, OUT_A, OUT_FC = f"{V2}/src", f"{V2}/A", f"{V2}/A-fc"
WORK = Path(os.environ.get("WORK", f"{V2}/work"))
DOCS = REPO / "docs/benchmark/v2"
FIELDS = tpb.FIELDS + ["group"]

# Addendum 1
EXCLUDED = re.compile(r"opensdi|megalith|semi.?truths|pico.?banana", re.I)
IMAGE = re.compile(r"\.(png|jpe?g|webp|tiff?|bmp|gif)$", re.I)
CAP, MIN_SET, MIN_POOL, SOURCE_CAP, NEAR = 1500, 100, 8000, 0.30, 6
AIGCGUARD_GENERATORS = [
    "gpt-image-1.5", "gpt-image-2", "gemini-3.1-flash-image-preview",
    "doubao-seedream-4-0-250828", "doubao-seedream-5-0-260128",
    "flux.2-dev", "flux.2-dev-turbo", "srpo",
    "qwen-image-2.0", "qwen-image-2512", "hunyuan-image-3.0",
    "hidream-o1", "glm-image", "z-image", "z-image-turbo",
    "ernie-image", "ernie-image-turbo", "ideogram-4-fp8", "longcat-image", "fibo",
]
SOURCES = {  # name -> (source id, revision, rule 5 on the real class)
    "aigcguard": ("ernie-research/AIGCGuard", "2d57f86190a017bae3a5f495f2d7cf25d8837039", True),
    "rrdataset": ("zenodo:14963880", "ICCV2025 Accepted paper", True),
    "mllm": ("zr-zhang/MLLM-Generated-Image-Detection-Dataset", "651a325f0ece2744c21d6c68280d2aaac227177b", True),
    "csafe": ("figshare:26932084", "v1", False),
    "mediaeval": ("https://artifacts.mever.iti.gr/MediaEval2025/itw-sm-sid-val.zip", "fetched 2026-12", True),
    "sidset": ("gdrive:1_ivsEV5e14efuv93tJgXjWOondYnEC2G", "SIDA@6b1c3aa9", True),
}
ORDER = list(SOURCES)  # duplicates within v2: the earlier source keeps the file


def draw_side(group):
    return "A" if int(hashlib.sha256(("tpb-v2-draw:" + group).encode()).hexdigest()[:8], 16) / 2**32 < 0.5 else "B"


def pick(members, n):
    m = len(members)
    return [members[int((i + 0.5) * m / n)] for i in range(n)]


def slug(s):
    return re.sub(r"[^a-z0-9.]+", "-", s.lower()).strip("-")


def is_image(name, data=None):
    """PROTOCOL.md's member rule: an image file by extension. macOS's AppleDouble files (`._name.jpg`,
    `__MACOSX/`) carry an image extension but hold Finder metadata, so they are not members."""
    return bool(IMAGE.search(name)) and not Path(name).name.startswith("._") and "__MACOSX/" not in name


# ------------------------------------------------------------------ rule 5

_D = np.cos(np.pi * (2 * np.arange(32)[None, :] + 1) * np.arange(32)[:, None] / 64)


def phash(data):
    """imagehash's phash (32x32 Lanczos, DCT-II, top-left 8x8 > median), with JPEG draft decoding."""
    try:
        im = Image.open(io.BytesIO(data) if isinstance(data, bytes) else data)
        if im.format == "JPEG":
            im.draft("L", (128, 128))
        a = np.asarray(im.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
    except Exception:
        return None
    low = np.einsum("ij,jk,lk->il", _D[:8], a, _D[:8])  # no BLAS: Accelerate's matmul raises spurious FP warnings
    v = 0
    for b in (low > np.median(low)).flatten():
        v = (v << 1) | int(b)
    return v


CHUNKS = [(0, 10), (10, 19), (19, 28), (28, 37), (37, 46), (46, 55), (55, 64)]  # 7 chunks: d <= 6 leaves one equal


class NearIndex:
    def __init__(self, hashes):
        self.idx = [collections.defaultdict(list) for _ in CHUNKS]
        for h in hashes:
            for t, (a, b) in zip(self.idx, CHUNKS):
                t[(h >> (64 - b)) & ((1 << (b - a)) - 1)].append(h)

    def near(self, h):
        for t, (a, b) in zip(self.idx, CHUNKS):
            for c in t.get((h >> (64 - b)) & ((1 << (b - a)) - 1), ()):
                if bin(h ^ c).count("1") <= NEAR:
                    return c
        return None


# ------------------------------------------------------- earlier manifests

def tpb_manifests():
    """Every earlier TPB manifest: (name, rows, local roots where its files may be)."""
    v1 = REPO / "docs/benchmark/v1"
    out = [("v1-open", v1 / "open.tsv.gz", [f"{SHARE}/data/fresh10"]),
           ("v1-openfake", v1 / "openfake.tsv.gz", [f"{SHARE}/data/fresh10"]),
           ("v1-blind", v1 / "blind.tsv.gz", [f"{SHARE}/data/tpb-v1-blind", os.path.expanduser("~/tpb/v1/blind")]),
           ("blind3", v1 / "tpb-blind3/blind3.tsv.gz", [f"{SHARE}/data/tpb-blind3"]),
           ("fs3", v1 / "tpb-blind3/fs3.tsv.gz", [f"{SHARE}/data/tpb-blind3"]),
           ("blind4", v1 / "tpb-blind4/blind4.tsv.gz", [f"{SHARE}/data/tpb-blind4"])]
    b2 = WORK / "blind2.tsv.gz"  # blind-2's manifest is in the research records (7faf222a), not on main
    if not b2.exists():
        data = subprocess.run(["git", "-C", str(REPO), "show", "7faf222a:docs/results/detector-kpis/tpb-blind2/blind2.tsv.gz"],
                              check=True, capture_output=True).stdout
        b2.write_bytes(data)
    out.append(("blind2", b2, [f"{SHARE}/data/tpb-blind2"]))
    return [(n, tpb.read_manifest(p), roots) for n, p, roots in out]


def frozen_manifests():
    for m in sorted(glob.glob(str(REPO / "docs/manifests/*.frozen.tsv.gz"))):
        for line in gzip.open(m, "rt", errors="replace"):
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            yield Path(m).name, f


def store_manifests():
    """Training stores (store format: path, label, ...), excluded sources skipped by name."""
    ms = sorted(glob.glob(f"{SHARE}/data/store/*/manifest.tsv")) + [f"{SHARE}/data/land26store/manifest.tsv", f"{SHARE}/data/or26store/manifest.tsv"]
    return [m for m in ms if os.path.exists(m) and not EXCLUDED.search(m)]


def store_rows(m):
    root = Path(m).parent
    for line in open(m, errors="replace"):
        f = line.rstrip("\n").split("\t")
        if f and f[0] and "\0" not in f[0]:
            yield str(root / f[0]), (f[1] if len(f) > 1 else "")


def batch_manifests():
    # batches 7 to 9 only; fresh11 is a blind set and is never opened
    return sorted(m for b in ("fresh8", "fresh9", "fresh10") for m in glob.glob(f"{SHARE}/data/{b}/*/manifest.tsv"))


def tail3(p):
    return "/".join(p.replace("\\", "/").split("/")[-3:])


# ------------------------------------------------------------------ refs

def cmd_refs(a):
    """Rule 1 path keys, rule 3 hashes, rule 4 size table, rule 5 reference hashes. No v2 file is read."""
    WORK.mkdir(parents=True, exist_ok=True)
    rep = []
    paths, hashes, src_members = set(), set(), set()
    real_eval = []
    for name, rows, roots in tpb_manifests():
        root = next((r for r in roots if rows and os.path.exists(os.path.join(r, rows[0]["path"]))), None)
        for r in rows:
            paths.add(tail3(r["path"]))
            src_members.add((r["source"], r["member"]))
            hashes.add(r["sha256"])
            if r["label"] == "0" and root:
                real_eval.append(os.path.join(root, r["path"]))
        rep.append(f"earlier manifest {name}: {len(rows)} rows, files {'at ' + root if root else 'not on the share'}")
    nfz = collections.Counter()
    for name, f in frozen_manifests():  # sha256, bytes, label, generator, dataset, path (from the share's root)
        nfz[name] += 1
        hashes.add(f[0])
        if len(f) > 5:
            paths.add(tail3(f[5]))
            p = os.path.join(SHARE, f[5])
            if f[2] == "0" and os.path.exists(p):
                real_eval.append(p)
    rep.append(f"docs/manifests: {len(nfz)} frozen manifests, {sum(nfz.values())} rows")
    nb = 0
    for m in batch_manifests():
        root = Path(m).parent
        for line in open(m, errors="replace"):
            f = line.rstrip("\n").split("\t")
            nb += 1
            paths.add(tail3(f[0]))
            if len(f) > 1 and f[1] == "0":
                real_eval.append(str(root / f[0]))
    rep.append(f"batches 7-9: {len(batch_manifests())} manifests, {nb} rows")
    stores = store_manifests()
    train_real, all_train = [], []
    for m in stores:
        for p, lab in store_rows(m):
            paths.add(tail3(p))
            all_train.append(p)
            if lab == "0":
                train_real.append(p)
    rep.append(f"training stores: {len(stores)} manifests (excluded sources skipped by name), {len(all_train)} rows, {len(train_real)} real")
    (WORK / "rule1-paths.json").write_text(json.dumps(sorted(paths)))
    (WORK / "rule1-src-members.json").write_text(json.dumps(sorted(map(list, src_members))))
    (WORK / "rule3-hashes.json").write_text(json.dumps(sorted(hashes)))

    def size(p):
        try:
            return os.stat(p).st_size
        except (OSError, ValueError):
            return None
    sizes = collections.defaultdict(list)
    with ThreadPoolExecutor(32) as ex:
        for p, s in zip(all_train, ex.map(size, all_train, chunksize=256)):
            if s is not None:
                sizes[s].append(p)
    (WORK / "rule4-sizes.json").write_text(json.dumps(sizes))
    rep.append(f"rule 4 size table: {sum(len(v) for v in sizes.values())} training files on disk")

    # rule 5 reference hashes, cached per path (kept on the share)
    cache_p = WORK / "rule5-ref.tsv"
    have = {}
    if cache_p.exists():
        for line in open(cache_p):
            p, h = line.rstrip("\n").split("\t")
            if h != "-" or have.get(p, "-") == "-":
                have[p] = h
    retry = {p for p, h in have.items() if h == "-"}
    for p in retry:  # unreadable last time (for example over Pillow's old pixel limit): try once more
        del have[p]
    todo = sorted(set(train_real + real_eval) - set(have))
    rep.append(f"rule 5 references: {len(set(train_real))} training reals, {len(set(real_eval))} evaluation reals; {len(have)} cached, {len(todo)} to hash")
    print("\n".join(rep), flush=True)

    def hp(p):
        try:
            with open(p, "rb") as f:
                h = phash(f)
        except OSError:
            h = None
        return p, ("-" if h is None else f"{h:016x}")
    with open(cache_p, "a") as out, ThreadPoolExecutor(a.threads) as ex:
        for i, (p, h) in enumerate(ex.map(hp, todo, chunksize=64)):
            out.write(f"{p}\t{h}\n")
            if i % 20000 == 0:
                out.flush()
                print(f"  rule 5 refs {i}/{len(todo)}", flush=True)
    # a retried path is appended again: keep each path's last entry
    last = {}
    for line in open(cache_p):
        p, h = line.rstrip("\n").split("\t")
        last[p] = h
    with open(str(cache_p) + ".part", "w") as out:
        for p, h in last.items():
            out.write(f"{p}\t{h}\n")
    os.replace(str(cache_p) + ".part", cache_p)
    bad = [p for p, h in last.items() if h == "-"]
    gone = sum(1 for p in bad if not os.path.exists(p))
    video = sum(1 for p in bad if os.path.exists(p) and re.search(r"\.(mp4|mov|webm|mkv|avi)$", p, re.I))
    rep.append(f"rule 5 references hashed: {len(last) - len(bad)} with a pHash; {len(bad)} without one "
               f"({gone} listed in a manifest but not on the share, {video} videos, "
               f"{len(bad) - gone - video} undecodable). Those get rules 1-4 only.")
    (WORK / "refs-report.txt").write_text("\n".join(rep) + "\n")
    print(rep[-1])


# ------------------------------------------------------------------ list

class Joined(io.RawIOBase):
    """The AIGCGuard tar parts read as one stream."""

    def __init__(self, parts):
        self.parts, self.f = list(parts), None

    def readable(self):
        return True

    def readinto(self, b):
        while True:
            if self.f is None:
                if not self.parts:
                    return 0
                self.f = open(self.parts.pop(0), "rb", buffering=8 << 20)
            n = self.f.readinto(b)
            if n:
                return n
            self.f.close()
            self.f = None


def tar_members(path_or_parts, mode):
    if isinstance(path_or_parts, list):
        tf = tarfile.open(fileobj=io.BufferedReader(Joined(path_or_parts), 16 << 20), mode=mode)
    else:
        tf = tarfile.open(path_or_parts, mode=mode)
    for m in tf:
        if m.isfile():
            yield m, (lambda m=m: tf.extractfile(m).read())


def enumerate_source(name):
    """Yield (set, label, generator, member, container, group, read) for candidate members of a source."""
    if name == "aigcguard":
        parts = sorted(glob.glob(f"{SRC}/aigcguard/AIGCGuard.tar.part_0[0-8]"))
        gens = set(AIGCGUARD_GENERATORS)
        dirs = collections.Counter()  # every member's folder, for the build report
        for m, read in tar_members(parts, "r|"):
            p = m.name
            dirs[re.sub(r"[^/]+$", "", p)] += 1
            if sum(dirs.values()) % 50000 == 0:
                (WORK / "names-aigcguard-dirs.txt").write_text("".join(f"{v:8d} {k}\n" for k, v in sorted(dirs.items())))
            stem = Path(p).stem
            if "/real/" in p and is_image(p):
                yield "aigcguard-real", "0", "real:aigcguard-real", p, "AIGCGuard.tar", f"aigcguard:{stem}", read
            else:
                g = re.search(r"/fake_original/([^/]+)/", p)
                if g and g.group(1) in gens and is_image(p):
                    yield f"aigcguard-{g.group(1)}", "1", g.group(1), p, "AIGCGuard.tar", f"aigcguard:{stem}", read
                elif p.endswith(".jsonl") or p.endswith(".json"):
                    yield "_meta", "", "", p, "AIGCGuard.tar", "", read
        (WORK / "names-aigcguard-dirs.txt").write_text("".join(f"{v:8d} {k}\n" for k, v in sorted(dirs.items())))
    elif name == "rrdataset":
        attr = rr_attribution()
        for m, read in tar_members(f"{SRC}/rrdataset/RRDataset_test.tar.gz", "r|gz"):
            p = m.name
            if "/original/" not in "/" + p:
                continue
            if not is_image(p):
                if m.size < 64 << 20:
                    yield "_meta", "", "", p, "RRDataset_test.tar.gz", "", read
                continue
            # Addendum 1 calls these folders real_images/ and ai_images/; the archive names them
            # original/real/ and original/ai/ (the same two classes; see the build report)
            if re.search(r"/original/real(_images)?/", "/" + p):
                keep, gen = attr["real"](p)
                if keep:
                    yield "rrdataset-real", "0", "real:rrdataset-real", p, "RRDataset_test.tar.gz", f"rrdataset:{attr['group'](p)}", read
            elif re.search(r"/original/ai(_images)?/", "/" + p):
                keep, gen = attr["ai"](p)
                if keep:
                    s = f"rrdataset-{slug(gen)}" if gen else "rrdataset-ai"
                    yield s, "1", gen or "rrdataset-ai", p, "RRDataset_test.tar.gz", f"rrdataset:{attr['group'](p)}", read
    elif name == "mllm":
        root = Path(f"{SRC}/mllm")
        for f in sorted(root.glob("images/*/*/*")):
            if not f.is_file() or not is_image(f.name):
                continue
            g, cat = f.parts[-3], f.parts[-2]
            rel = str(f.relative_to(root))
            group = f"mllm:{cat}/{f.stem}"
            if g == "Real":
                yield f"mllm-real-{slug(cat)}", "0", f"real:mllm-real-{slug(cat)}", rel, "-", group, (lambda f=f: f.read_bytes())
            else:
                yield f"mllm-{slug(g)}-{slug(cat)}", "1", g, rel, "-", group, (lambda f=f: f.read_bytes())
    elif name == "csafe":
        for z in ("iPhone11", "note10", "s20", "s21"):
            zp = f"{SRC}/csafe/{z}.zip"
            zf = zipfile.ZipFile(zp)
            for i in zf.infolist():
                p = i.filename
                if i.is_dir() or "/natural/" not in "/" + p or not is_image(p):
                    continue
                dev = next((c for c in p.split("/") if re.fullmatch(rf"{z}_\d+", c, re.I)), None)
                if dev is None:
                    continue
                s = f"csafe-{z.lower()}"
                yield s, "0", f"real:{s}", p, f"{z}.zip", f"csafe:{dev}", (lambda i=i, zf=zf: zf.read(i))
    elif name == "mediaeval":
        zf = zipfile.ZipFile(f"{SRC}/mediaeval/itw-sm-sid-val.zip")
        for i in zf.infolist():
            p = i.filename
            if i.is_dir() or not is_image(p):
                continue
            if "/0_real/" in "/" + p:
                yield "mediaeval-real", "0", "real:mediaeval-real", p, "itw-sm-sid-val.zip", f"mediaeval:{p}", (lambda i=i, zf=zf: zf.read(i))
            elif "/1_fake/" in "/" + p:
                yield "mediaeval-ai", "1", "mediaeval-ai", p, "itw-sm-sid-val.zip", f"mediaeval:{p}", (lambda i=i, zf=zf: zf.read(i))
    elif name == "sidset":
        zp = f"{SRC}/sidset/test.zip"
        if not os.path.exists(zp):
            return
        cls = sid_classes()
        zf = zipfile.ZipFile(zp)
        for i in zf.infolist():
            p = i.filename
            if i.is_dir() or not is_image(p):
                continue
            c = cls(p)
            if c == "real":
                yield "sidset-real", "0", "real:sidset-real", p, "test.zip", f"sidset:{p}", (lambda i=i, zf=zf: zf.read(i))
            elif c == "synthetic":
                yield "sidset-synthetic", "1", "sidset-synthetic", p, "test.zip", f"sidset:{p}", (lambda i=i, zf=zf: zf.read(i))


def rr_attribution():
    """Addendum 1's RRDataset rule, fixed after the archive's names were read (see the build report).

    Until then: every original real photo kept (rule 5 applies) and the AI side as one set.
    """
    spec = WORK / "rr-attribution.json"
    cfg = json.loads(spec.read_text()) if spec.exists() else {}
    drop_real = [re.compile(x, re.I) for x in cfg.get("drop_real", [])]
    gen_rx = [(re.compile(x, re.I), g) for x, g in cfg.get("generators", [])]
    drop_gen = set(cfg.get("drop_generators", []))
    pair_rx = re.compile(cfg["pair"]) if cfg.get("pair") else None

    def real(p):
        return (not any(r.search(p) for r in drop_real)), None

    def ai(p):
        g = next((g for r, g in gen_rx if r.search(p)), None)
        return (g not in drop_gen), g

    def group(p):
        if pair_rx:
            mm = pair_rx.search(p)
            if mm:
                return mm.group(1)
        return p
    return {"real": real, "ai": ai, "group": group}


def sid_classes():
    spec = WORK / "sid-classes.json"
    if not spec.exists():
        sys.exit("SID-Set: write work/sid-classes.json from the archive's folder names first (Addendum 1)")
    cfg = json.loads(spec.read_text())
    real, syn = re.compile(cfg["real"]), re.compile(cfg["synthetic"])
    return lambda p: "real" if real.search(p) else "synthetic" if syn.search(p) else None


def cmd_names(a):
    """List member names only (no bytes), for the RRDataset and SID-Set attribution rules."""
    registration_check()
    if a.source == "rrdataset":
        tf = tarfile.open(f"{SRC}/rrdataset/RRDataset_test.tar.gz", "r|gz")
        names = [m.name for m in tf if m.isfile() and "/original/" in "/" + m.name]
    elif a.source == "sidset":
        names = [i.filename for i in zipfile.ZipFile(f"{SRC}/sidset/test.zip").infolist() if not i.is_dir()]
    else:
        sys.exit("names: rrdataset or sidset")
    (WORK / f"names-{a.source}.txt").write_text("\n".join(names) + "\n")
    c = collections.Counter(re.sub(r"[^/]+$", "", n) for n in names)
    for k, v in sorted(c.items()):
        print(f"{v:7d} {k}")


def registration_check():
    """The protocol: t_C (candidate C's registration) is committed before any v2 file is listed."""
    reg = DOCS / "candidate-c.json"
    rel = str(reg.relative_to(REPO))
    tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", rel], capture_output=True).returncode == 0
    clean = subprocess.run(["git", "-C", str(REPO), "diff", "--quiet", "HEAD", "--", rel]).returncode == 0
    if not (tracked and clean):
        sys.exit(f"{rel} must be committed before listing (PROTOCOL.md, Candidate C)")
    c = json.loads(reg.read_text())
    head = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%H %cI", "--", rel], capture_output=True, text=True).stdout.strip()
    line = (f"candidate C registered before listing: t_C {c['t_C_f32']} ({c['t_C']}), build {c['build_commit']}, "
            f"spec {c['spec']['sha256']}; registration commit {head}")
    hp = WORK / "build-header.txt"
    if not hp.exists():
        hp.write_text(line + "\n")
    print(line)


def cmd_list(a):
    """Pass 1: every candidate member of draw A's side, with its size, SHA-256 and (where rule 5 applies) phash."""
    registration_check()
    for s in a.sources or ORDER:
        out = WORK / f"list-{s}.jsonl"
        if out.exists() and not a.force:
            print(f"{s}: listed already")
            continue
        n = {"members": 0, "A": 0, "B": 0, "meta": 0}
        rows = []
        rule5 = SOURCES[s][2]

        def proc(item):
            st, lab, gen, mem, cont, group, read = item
            data = read()
            return {"set": st, "label": lab, "generator": gen, "member": mem, "container": cont, "group": group,
                    "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                    "magic": data[:12].hex(),
                    "phash": (lambda h: None if h is None else f"{h:016x}")(phash(data)) if (rule5 and lab == "0") else None}
        metas = []
        for item in enumerate_source(s):
            st, lab, gen, mem, cont, group, read = item
            if st == "_meta":
                n["meta"] += 1
                metas.append((mem, read()))
                continue
            n["members"] += 1
            if "\t" in mem or "\n" in mem:
                n.setdefault("bad_name", 0)
                n["bad_name"] += 1
                continue
            side = draw_side(group)
            n[side] += 1
            if side == "A":
                rows.append(proc(item))
                if len(rows) % 2000 == 0:
                    print(f"  {s}: {len(rows)} A-side hashed", flush=True)
        for mem, data in metas:
            d = WORK / "meta" / s
            d.mkdir(parents=True, exist_ok=True)
            (d / slug(mem)).write_bytes(data)
        with open(str(out) + ".part", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        os.replace(str(out) + ".part", out)
        (WORK / f"list-{s}.counts.json").write_text(json.dumps(n))
        print(f"{s}: {n}", flush=True)


# ------------------------------------------------------------------ select

def load_refs():
    paths = set(json.loads((WORK / "rule1-paths.json").read_text()))
    src_members = {tuple(x) for x in json.loads((WORK / "rule1-src-members.json").read_text())}
    hashes = set(json.loads((WORK / "rule3-hashes.json").read_text()))
    sizes = {int(k): v for k, v in json.loads((WORK / "rule4-sizes.json").read_text()).items()}
    ref = [int(h, 16) for line in open(WORK / "rule5-ref.tsv") for h in [line.rstrip("\n").split("\t")[1]] if h != "-"]
    return paths, src_members, hashes, sizes, NearIndex(set(ref)), len(ref)


def cmd_select(a):
    paths, src_members, known, sizes, near, nref = load_refs()
    memo = {}
    rep = [f"TPB v2 draw A build, select stage. Rule 5 references: {nref} hashes.",
           "MediaEval 2025's validation zip (itw-sm-sid-val.zip) is taken to be ITW-SM's data and is used under "
           "ITW-SM's terms: non-commercial research, no redistribution (TPB publishes paths and hashes only)."]
    seen_v2 = {}
    eligible = collections.defaultdict(list)  # (set, label) -> rows
    source_of, drops = {}, collections.Counter()
    for s in ORDER:
        lp = WORK / f"list-{s}.jsonl"
        if not lp.exists():
            rep.append(f"{s}: not listed (not fetched) -> dropped from draw A")
            continue
        src, rev, rule5 = SOURCES[s]
        cnt = json.loads((WORK / f"list-{s}.counts.json").read_text())
        rep.append(f"{s}: {cnt['members']} candidate members, {cnt['A']} on draw A's side, {cnt['B']} on draw B's")
        for line in open(lp):
            r = json.loads(line)
            st, lab = r["set"], r["label"]
            source_of[st] = s
            key = (st, lab)
            path = f"{st}/{r['member']}"
            if not is_image(r["member"]):  # listed before is_image skipped AppleDouble files
                drops[(key, "not an image file (macOS AppleDouble)")] += 1
                continue
            if (src, r["member"]) in src_members or tail3(r["member"]) in paths:
                drops[(key, "rule1 path")] += 1
                continue
            if r["sha256"] in known:
                drops[(key, "rule3 earlier evaluation")] += 1
                continue
            if any(_sha(p, memo) == r["sha256"] for p in sizes.get(r["bytes"], [])):
                drops[(key, "rule4 training duplicate")] += 1
                continue
            if rule5 and lab == "0" and r["phash"]:
                if near.near(int(r["phash"], 16)) is not None:
                    drops[(key, "rule5 near-duplicate")] += 1
                    continue
            if r["sha256"] in seen_v2:
                drops[(key, "duplicate within v2")] += 1
                continue
            seen_v2[r["sha256"]] = path
            r.update(path=path, source=src, revision=rev)
            eligible[key].append(r)
    # rule 2 is about members used before in the same archives; no earlier manifest names a v2 archive
    rep.append("rule 2 (CRC-32/size of earlier members of the same archives): no earlier manifest uses a v2 archive, 0 checks")
    # the 100-file rule, per set
    sets = collections.defaultdict(dict)
    for (st, lab), rows in eligible.items():
        sets[st][lab] = rows
    chosen = {}
    for st in sorted(sets):
        small = {lab: len(rows) for lab, rows in sets[st].items() if len(rows) < MIN_SET}
        for lab in sorted(sets[st]):
            key = (st, lab)
            d = ", ".join(f"{k}: {v}" for (kk, k), v in sorted(drops.items()) if kk == key) or "no drops"
            rep.append(f"  {st} class {lab}: {len(sets[st][lab])} eligible on side A ({d})")
        if small:
            rep.append(f"  {st}: dropped, fewer than {MIN_SET} eligible in class {small}")
            continue
        for lab, rows in sets[st].items():
            rows.sort(key=lambda r: r["path"])
            chosen[(st, lab)] = pick(rows, min(CAP, len(rows)))
    # the 30% source cap, per class
    for lab in ("0", "1"):
        while True:
            by_src = collections.Counter()
            for (st, l), rows in chosen.items():
                if l == lab:
                    by_src[source_of[st]] += len(rows)
            total = sum(by_src.values())
            if not total:
                break
            top, n = by_src.most_common(1)[0]
            if n <= SOURCE_CAP * total:
                break
            if len(by_src) * SOURCE_CAP < 1:
                # with 3 or fewer sources some source must hold over 30%: the cap cannot be met,
                # and repeated cutting would only shrink every set towards zero
                rep.append(f"30% cap, class {lab}: cannot be met with {len(by_src)} sources "
                           f"({dict(by_src)}); the build stops here")
                (WORK / "select-report.txt").write_text("\n".join(rep) + "\n")
                print("\n".join(rep))
                sys.exit(2)
            target = (3 * (total - n)) // 7
            keys = sorted(k for k in chosen if k[1] == lab and source_of[k[0]] == top)
            sizes_k = {k: len(chosen[k]) for k in keys}
            quota = {k: sizes_k[k] * target // n for k in keys}
            rem = sorted(keys, key=lambda k: (-(sizes_k[k] * target % n), k))
            for k in rem[:target - sum(quota.values())]:
                quota[k] += 1
            for k in keys:
                rows = sorted(eligible[k], key=lambda r: r["path"])
                chosen[k] = pick(rows, min(quota[k], len(rows))) if quota[k] else []
            rep.append(f"30% cap, class {lab}: {top} cut from {n} to {target} of {total - n + target}")
    chosen = {k: v for k, v in chosen.items() if v}
    tot = collections.Counter()
    for (st, lab), rows in chosen.items():
        tot[lab] += len(rows)
    rep.append("chosen per set and class, with file formats (by magic bytes):")
    for (st, lab) in sorted(chosen):
        fm = collections.Counter(fmt(r["magic"]) for r in chosen[(st, lab)])
        k = len(chosen[(st, lab)])
        rep.append(f"  {st} class {lab}: {k}; " + ", ".join(f"{f} {100 * v / k:.1f}%" for f, v in fm.most_common()))
    for lab, name in (("0", "real"), ("1", "generated")):
        by_src = collections.Counter()
        for (st, l), rows in chosen.items():
            if l == lab:
                by_src[source_of[st]] += len(rows)
        rep.append(f"{name}: {tot[lab]} files; by source " + ", ".join(f"{k} {v} ({100 * v / max(1, tot[lab]):.1f}%)" for k, v in by_src.most_common()))
    recent = sorted(st for (st, lab), rows in chosen.items() if lab == "1" and len(rows) >= 300)
    rep.append(f"AI sets with at least 300 files: {len(recent)}: {', '.join(recent)}")
    ok = tot["0"] >= MIN_POOL and tot["1"] >= MIN_POOL
    rep.append(f"minimum of {MIN_POOL} per class: {'met' if ok else 'NOT MET: the build stops here; no read on an underpowered split'}")
    (WORK / "chosen.json").write_text(json.dumps({f"{k[0]}\t{k[1]}": v for k, v in chosen.items()}))
    (WORK / "select-report.txt").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    if not ok:
        sys.exit(2)


def fmt(magic_hex):
    m = bytes.fromhex(magic_hex)
    return ("png" if m[:8] == b"\x89PNG\r\n\x1a\n" else "jpeg" if m[:2] == b"\xff\xd8" else
            "webp" if m[8:12] == b"WEBP" else "tiff" if m[:4] in (b"II*\0", b"MM\0*") else
            "gif" if m[:3] == b"GIF" else "bmp" if m[:2] == b"BM" else "other")


def _sha(p, memo):
    if p not in memo:
        try:
            memo[p] = tpb.sha256_file(p)
        except OSError:
            memo[p] = None
    return memo[p]


# ------------------------------------------------------------------ copy

def chosen_rows():
    c = json.loads((WORK / "chosen.json").read_text())
    return [r for v in c.values() for r in v]


def cmd_copy(a):
    rows = chosen_rows()
    want = collections.defaultdict(dict)
    for r in rows:
        want[source_name(r)][r["member"]] = r

    def put(r, data):
        assert hashlib.sha256(data).hexdigest() == r["sha256"], r["path"]
        dst = Path(OUT_A) / r["path"]
        if dst.exists() and dst.stat().st_size == r["bytes"] and tpb.sha256_file(str(dst)) == r["sha256"]:
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, dst)
    def in_place(r):
        dst = Path(OUT_A) / r["path"]
        return dst.exists() and dst.stat().st_size == int(r["bytes"]) and tpb.sha256_file(str(dst)) == r["sha256"]
    for s, w in want.items():
        with ThreadPoolExecutor(16) as ex:
            if all(ex.map(in_place, w.values())):
                print(f"{s}: {len(w)} of {len(w)} already in place (each SHA-256 checked)", flush=True)
                continue
        got = 0
        for st, lab, gen, mem, cont, group, read in enumerate_source(s):
            if st != "_meta" and mem in w:
                put(w[mem], read())
                got += 1
        print(f"{s}: {got} of {len(w)} copied", flush=True)
        assert got == len(w), s
    keep = {r["path"] for r in rows}
    stale = [p for p in Path(OUT_A).rglob("*") if p.is_file() and str(p.relative_to(OUT_A)) not in keep]
    for p in stale:  # copies an earlier run chose that this selection does not
        p.unlink()
    print(f"removed {len(stale)} stale copies from {OUT_A}")
    out = [{k: (str(r[k]) if k != "bytes" else str(r["bytes"])) for k in FIELDS} for r in sorted(rows, key=lambda r: r["path"])]
    write_manifest(DOCS / "blind-a.tsv.gz", out)
    print(f"blind-a.tsv.gz: {len(out)} rows")


def source_name(r):
    return next(k for k, v in SOURCES.items() if v[0] == r["source"])


def write_manifest(path, rows):
    import csv
    with gzip.GzipFile(path, "wb", mtime=0) as raw:
        with io.TextIOWrapper(raw, newline="") as f:
            w = csv.DictWriter(f, FIELDS, delimiter="\t", quoting=csv.QUOTE_NONE, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


# ------------------------------------------------------------------ fc

SRGB = ImageCms.createProfile("sRGB")


def fc_bytes(data):
    """Addendum 1's format-controlled copy. Returns (jpeg bytes, ICC status: none, converted or unusable)."""
    im = Image.open(io.BytesIO(data))
    im.seek(0)
    im = ImageOps.exif_transpose(im)
    icc, status = im.info.get("icc_profile"), "none"
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            mode = im.mode if im.mode in ("RGB", "CMYK", "L") else "RGB"
            im = ImageCms.profileToProfile(im.convert(mode), src, SRGB, renderingIntent=ImageCms.Intent.PERCEPTUAL, outputMode="RGB")
            status = "converted"
        except Exception:
            status = "unusable"  # the profile is ignored; the build report counts these
    im = im.convert("RGB")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=90, subsampling=2, optimize=False, progressive=False)
    return out.getvalue(), status


def cmd_fc(a):
    rows = tpb_read(DOCS / "blind-a.tsv.gz")

    def one(r):
        data = Path(OUT_A, r["path"]).read_bytes()
        try:
            out, status = fc_bytes(data)
        except Exception as e:
            return r, None, repr(e)
        dst = Path(OUT_FC) / (r["path"] + ".q90.jpg")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(out)
        return r, out, status
    out, fail, icc = [], [], collections.Counter()
    with ThreadPoolExecutor(a.threads) as ex:
        for r, data, status in ex.map(one, rows, chunksize=16):
            if data is None:
                fail.append((r["path"], status))
                continue
            icc[status] += 1
            o = dict(r)
            o.update(path=r["path"] + ".q90.jpg", sha256=hashlib.sha256(data).hexdigest(), bytes=str(len(data)))
            out.append(o)
    write_manifest(DOCS / "blind-a-fc.tsv.gz", out)
    keep = {o["path"] for o in out}
    stale = [p for p in Path(OUT_FC).rglob("*") if p.is_file() and str(p.relative_to(OUT_FC)) not in keep]
    for p in stale:  # copies of files an earlier selection chose
        p.unlink()
    lines = [f"format-controlled copies: {len(out)} made, {len(fail)} could not be decoded by Pillow",
             f"ICC profiles: {dict(icc)}",
             f"Pillow {Image.__version__}, libjpeg {features.version('jpg')}, littlecms {features.version('littlecms2')}"]
    lines += [f"  could not decode: {p} ({e})" for p, e in fail[:50]]
    (WORK / "fc-report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def tpb_read(path):
    import csv
    with gzip.open(path, "rt", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


# ------------------------------------------------------------------ audit

def cmd_audit(a):
    """Per set: AUROC of real vs generated from headers alone (metadata-probe, `encoding` columns, item folds)."""
    rows = tpb_read(DOCS / "blind-a.tsv.gz")
    by_set = collections.defaultdict(list)
    for r in rows:
        by_set[r["set"]].append(r)
    pooled = {"0": [r for r in rows if r["label"] == "0"], "1": [r for r in rows if r["label"] == "1"]}
    d = WORK / "audit"
    d.mkdir(exist_ok=True)
    mans = []
    for st, rs in sorted(by_set.items()):
        labs = {r["label"] for r in rs}
        group = rs if len(labs) == 2 else rs + pooled["1" if "0" in labs else "0"]
        m = d / f"{st}.tsv"
        with open(m, "w") as f:
            for r in group:
                f.write(f"{OUT_A}/{r['path']}\t{r['label']}\t{r['generator']}\t{st}\n")
        mans.append(str(m))
    feats = d / "features.tsv"
    py = sys.executable
    subprocess.run([py, "-I", str(REPO / "scripts/audit-manifests.py"), "features", *mans, "--out", str(feats), "--threads", "16"], check=True)
    res = subprocess.run([py, "-I", str(REPO / "scripts/metadata-probe.py"), str(feats), "--by", "dataset", "--columns", "encoding", "--bootstrap", "200"],
                         check=True, capture_output=True, text=True)
    (WORK / "audit-report.txt").write_text(res.stdout)
    print(res.stdout)


LICENCES = {
    "aigcguard": ("AIGCGuard", "https://huggingface.co/datasets/ernie-research/AIGCGuard", "Licence field \"other\"; no licence text. Used for evaluation under the user's approval of 2026-12-01; files not redistributed"),
    "rrdataset": ("RRDataset", "https://zenodo.org/records/14963880", "CC BY 4.0 (its news photos are third-party)"),
    "mllm": ("MLLM-Generated Image Detection", "https://huggingface.co/datasets/zr-zhang/MLLM-Generated-Image-Detection-Dataset", "apache-2.0 tag, plus \"solely for research on AI-generated content detection\" and related academic purposes"),
    "csafe": ("CSAFE Multi-camera Smartphone Image Database", "https://doi.org/10.25380/iastate.26932084.v1", "CC BY 4.0"),
    "mediaeval": ("MediaEval 2025 Task A validation (ITW-SM data)", "https://github.com/mever-team/mediaeval2025-sid", "Not stated. Taken to be ITW-SM's data and used under ITW-SM's terms: non-commercial research, no redistribution"),
    "sidset": ("SID-Set, test split", "https://huggingface.co/datasets/saberzl/SID_Set", "CC BY 4.0"),
}


def cmd_report(a):
    """docs/benchmark/v2/blind-a-build.txt and SOURCES.md from the stages' outputs."""
    parts = []
    for name in ("build-header.txt", "build-notes.txt", "refs-report.txt"):
        p = WORK / name
        if p.exists():
            parts.append(p.read_text().rstrip())
    for s in ORDER:
        p = WORK / f"list-{s}.counts.json"
        parts.append(f"listed {s}: " + (p.read_text().strip() if p.exists() else "not listed (not fetched)"))
    for name in ("rr-attribution.json", "sid-classes.json"):
        p = WORK / name
        if p.exists():
            parts.append(f"{name} (the Addendum 1 rule as applied to the archive's names): {p.read_text().strip()}")
    for name in ("select-report.txt", "fc-report.txt", "audit-report.txt", "build-disclosures.txt"):
        p = WORK / name
        if p.exists():
            parts.append(p.read_text().rstrip())
    (DOCS / "blind-a-build.txt").write_text("\n\n".join(parts) + "\n")
    fetched = {}
    for line in open(f"{SRC}/fetched.tsv"):
        f = line.rstrip("\n").split("\t")
        fetched[f[0]] = f
    rows = ["# TPB v2 draw A: sources", "",
            "Licences as stated at each source on 2026-12-01. Every archive is kept on the data share as fetched;",
            "TPB publishes manifests (paths and hashes) and the recipe, not the images.", "",
            "| Source | Licence | Pin | Fetched archive | Bytes | SHA-256 |", "|---|---|---|---|---|---|"]
    for s in ORDER:
        title, url, lic = LICENCES[s]
        src, rev, _ = SOURCES[s]
        arch = sorted(k for k in fetched if k.startswith(s + "/") and not k.endswith("SHA256SUMS"))
        if not arch:
            rows.append(f"| [{title}]({url}) | {lic} | `{src}` @ {rev} | not fetched: dropped from draw A | | |")
        for k in arch:
            f = fetched[k]
            tree = Path(SRC) / k / "tree.json"
            if f[1] == "-" and tree.exists():  # a Hugging Face file tree (hf_files.py), not one archive
                t = json.loads(tree.read_text())
                rows.append(f"| [{title}]({url}) | {lic} | `{src}` @ {rev} | `{k}`: {len(t)} files, the repository tree at the pin "
                            f"(saved as `{k}tree.json`); each LFS file's SHA-256 checked against its oid | {sum(x['size'] for x in t)} | "
                            f"`{hashlib.sha256(tree.read_bytes()).hexdigest()}` (of `tree.json`) |")
                continue
            rows.append(f"| [{title}]({url}) | {lic} | `{src}` @ {rev} | `{k}` | {f[1]} | `{f[2]}` |")
    (DOCS / "SOURCES.md").write_text("\n".join(rows) + "\n")
    print(f"wrote {DOCS / 'blind-a-build.txt'} and {DOCS / 'SOURCES.md'}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("refs")
    r.add_argument("--threads", type=int, default=16)
    n = sub.add_parser("names")
    n.add_argument("source")
    li = sub.add_parser("list")
    li.add_argument("sources", nargs="*")
    li.add_argument("--force", action="store_true")
    sub.add_parser("select")
    sub.add_parser("copy")
    f = sub.add_parser("fc")
    f.add_argument("--threads", type=int, default=12)
    sub.add_parser("audit")
    sub.add_parser("report")
    a = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    {"refs": cmd_refs, "names": cmd_names, "list": cmd_list, "select": cmd_select, "copy": cmd_copy, "fc": cmd_fc,
     "audit": cmd_audit, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
