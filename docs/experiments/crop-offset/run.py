"""Compare two CPU servers on identical, in-memory JPEGs from the frozen development manifest."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from PIL import Image, __version__ as pillow_version

ROOT = Path(__file__).resolve().parents[3]
API = runpy.run_path(str(ROOT / "scripts/bench-api.py"))
MANIFEST = ROOT / "docs/manifests/frozen-eval-calibrate.frozen.tsv.gz"


def sample(root):
    by_set = defaultdict(list)
    with gzip.open(MANIFEST, "rt") as stream:
        for line in stream:
            if line.startswith("#"):
                continue
            digest, _, label, _, dataset, path, parent, _, _, _, transform = line.rstrip("\n").split("\t")
            if not transform:
                by_set[dataset].append((digest, path, parent, int(label)))
    if set(by_set) != {"arforensics", "genimagepp", "hdrplus", "floreview"}:
        raise ValueError("Unexpected calibration manifest")
    seen_digests, seen_parents = set(), set()
    for dataset, group in sorted(by_set.items()):
        original, count = 0, 0
        for digest, path, parent, label in sorted(group):
            if digest in seen_digests or parent in seen_parents:
                continue
            if original < 100:
                original += 1
                seen_digests.add(digest)
                seen_parents.add(parent)
                continue
            if not (root / path).is_file():
                continue
            seen_digests.add(digest)
            seen_parents.add(parent)
            yield dataset, digest, path, label
            count += 1
            if count == 100:
                break
        if count != 100:
            raise ValueError(f"{dataset} has only {count} unique parents")


@contextmanager
def serve(binary):
    with tempfile.TemporaryDirectory() as folder:
        log = Path(folder) / "server.log"
        env = dict(os.environ, TINTYPE_MODEL_DIR=str(ROOT / "models"),
                   TINTYPE_API_TOKEN=API["TOKEN"], RAYON_NUM_THREADS="4")
        cmd = [binary.resolve(), "serve", "--bind", "127.0.0.1:0", "--device", "cpu",
               "--weights", ROOT / "models/tintype.safetensors"]
        with log.open("w") as stream, subprocess.Popen(cmd, env=env, cwd=ROOT, stderr=stream) as proc:
            try:
                yield API["wait_ready"](proc, log)
            finally:
                proc.terminate()
                proc.wait(timeout=20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("control", "candidate", "data_root"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if pillow_version != "13.0.0":
        raise ValueError(f"Protocol requires Pillow 13.0.0, found {pillow_version}")
    stats = defaultdict(lambda: defaultdict(Counter))
    flips, refused = Counter(), Counter()
    selected = list(sample(args.data_root))
    expected = Path(__file__).with_name("sample-sha256.txt").read_text().splitlines()
    if [digest for _, digest, _, _ in selected] != expected:
        raise ValueError("Available files select a different cohort from the recorded run")
    for _, digest, path, _ in selected:
        if hashlib.sha256((args.data_root / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Hash mismatch for {path}")
    with serve(args.control) as a, serve(args.candidate) as b:
        for dataset, digest, path, label in selected:
            raw = (args.data_root / path).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"Hash mismatch for {path}")
            jpeg = io.BytesIO()
            with Image.open(io.BytesIO(raw)) as image:
                image.convert("RGB").save(jpeg, "JPEG", quality=90, subsampling=2)
            body = API["multipart"]([("photo.jpg", jpeg.getvalue())])
            pair = [API["request"](port, "POST", "/v1/detect", body) for port in (a, b)]
            statuses = [s for s, _ in pair]
            if statuses == [422, 422]:
                refused[f"{dataset}/{label}"] += 1
                continue
            if statuses != [200, 200]:
                raise RuntimeError(f"{path} returned {statuses}")
            decisions = []
            for arm, (_, row) in zip(("control", "offset"), pair):
                flag = row["score"] > 0.5
                if row["verdict"] != ("ai-generated" if flag else "likely-real"):
                    raise ValueError(f"Unexpected verdict from {arm}")
                calls = int(row["second_opinion"])
                key = ("tp" if label else "fp") if flag else ("fn" if label else "tn")
                for scope in (dataset, "pooled"):
                    stats[scope][arm][key] += 1
                    stats[scope][arm]["calls"] += calls
                decisions.append(int(flag))
            if decisions[0] != decisions[1]:
                flips[f"label={label} {decisions[0]}->{decisions[1]}"] += 1
    for arms in stats.values():
        for v in arms.values():
            for field, n, denom in (("precision", v["tp"], v["tp"] + v["fp"]),
                                    ("recall", v["tp"], v["tp"] + v["fn"]),
                                    ("fpr", v["fp"], v["fp"] + v["tn"])):
                v[field] = n / denom if denom else None
    print(json.dumps(dict(results=stats, flips=flips, refused=refused), indent=2))


if __name__ == "__main__":
    main()
