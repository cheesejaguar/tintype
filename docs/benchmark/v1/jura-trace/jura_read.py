"""Single aggregate read of the complete open split. No model or private data access."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE.parent / "leaderboard-open"), str(ROOT / "scripts/benchmark")]
import lb_read as lb
import tpb

BASE = Path("/Volumes/veracity-data/tmp/jura-open17")
MANIFEST = HERE.parent / "open.tsv.gz"
HASH = "8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011"
CONTROL = "b7226c525b2ed70c0b948de15b91834b7b5f28b8"
ERRORS = {"no complete AI check", "degraded response", "unsupported"}


def key(row):
    return row["sha256"] + Path(row["path"]).suffix.lower()


def validate(row, name):
    if row["name"] != name:
        raise ValueError("unexpected input, duplicate, or incorrect shard order")
    if "error" in row:
        if set(row) != {"name", "error"} or row["error"] not in ERRORS:
            raise ValueError("invalid error record")
        return 0.0
    if set(row) != {"name", "raw", "score", "level"}:
        raise ValueError("incomplete response")
    x = row["raw"]
    if type(x) not in (int, float) or not 0 <= x <= 1 or not isinstance(row["level"], str):
        raise ValueError("invalid source score or verdict")
    positive = row["level"] == "synthetic"
    if (x > .66) != positive and abs(x - .66) >= .000051:
        raise ValueError("verdict and score disagree")
    expected = .5 + (x - .66) / 2
    if positive and expected <= .5:
        expected = math.nextafter(.5, 1.)
    elif not positive and expected > .5:
        expected = .5
    if row["score"] != expected or (expected > .5) != positive:
        raise ValueError("application decision changed")
    return expected


def collect(names, parts):
    wanted = sorted(set(names))
    # An interrupted shard cannot contribute even a partial result.
    for i, p in enumerate(parts):
        with p.open("rb") as f:
            if sum(1 for _ in f) != len(wanted[i::len(parts)]):
                raise ValueError("incomplete shards")
    found = {}
    for i, p in enumerate(parts):
        with p.open() as f:
            for line, name in zip(f, wanted[i::len(parts)], strict=True):
                r = json.loads(line)
                value = validate(r, name)
                found[name] = value, r.get("error")
    if set(found) != set(names):
        raise ValueError("coverage mismatch")
    return [found[n] for n in names]


def stats(rows, values, draws=2000, seed=20261125):
    labels = [int(r["label"]) for r in rows]
    scores = [v for v, _ in values]
    y, s = np.array(labels), np.array(scores)
    # Use the TPB resampler and classifications. The open reader adds
    # positive-class F1 and AUROC with half credit for tied scores.
    n = sum(labels)
    result = lb.point(s[y == 1], s[y == 0])
    reference = tpb.metrics(labels, scores)
    for k in tpb.KEYS:
        assert math.isclose(result[k], reference[k], abs_tol=1e-10)
    def both(idx):
        v = s[idx]
        return lb.point(v[:n], v[n:])
    boot = tpb.bootstrap(labels, both, draws=draws, seed=seed)
    for k in lb.KEYS:
        ci = list(tpb.interval([b[k] for b in boot]))
        result[k + "_ci"] = ci if all(map(math.isfinite, ci)) else None
    groups, kinds = defaultdict(list), Counter()
    missed = 0
    for i, (row, (_, err)) in enumerate(zip(rows, values, strict=True)):
        groups[row["set"]].append(i)
        if err:
            kinds[err] += 1
            missed += labels[i]
    result["coverage"] = dict(files=len(values), answered=len(values) - sum(kinds.values()),
                              errors=sum(kinds.values()), generated=missed, real=sum(kinds.values()) - missed,
                              kinds=dict(kinds))
    per = {}
    for name, idx in sorted(groups.items()):
        yt, st = y[idx], s[idx]
        tp = int(((yt == 1) & (st > .5)).sum())
        fp = int(((yt == 0) & (st > .5)).sum())
        pos, neg = int(yt.sum()), int((yt == 0).sum())
        per[name] = dict(generated=pos, real=neg, tp=tp, fp=fp, tn=neg - fp, fn=pos - tp,
                         errors=sum(values[j][1] is not None for j in idx),
                         recall=100*tp/pos if pos else None, fpr=100*fp/neg if neg else None)
        if pos and neg:
            pm = lb.point(st[yt == 1], st[yt == 0])
            for k in lb.KEYS:
                per[name][k] = pm[k] if math.isfinite(pm[k]) else None
    for k in ("tp", "fp", "tn", "fn"):
        assert sum(row[k] for row in per.values()) == result[k]
    result["per_set"] = per
    return result


def controls(archive=None):
    # The website later revised the Tintype row. Check all four archived
    # systems against the matching historical aggregate before the new read.
    historical = archive.read_bytes() if archive is not None else subprocess.check_output(
        ["git", "-C", ROOT, "show", CONTROL + ":site/leaderboard.json"])
    assert hashlib.sha256(historical).hexdigest() == "d432fe8d6649ff8733e56bb89e9eccdf5eb9570865a7be49200e8a9be560bf13"
    lb.PUBLISHED = json.loads(historical)
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == HASH
    assert (tpb.DRAWS, tpb.SEED) == (lb.DRAWS, lb.SEED) == (2000, 20261125)
    assert lb.check()


def read(base=BASE, archive=None):
    out = HERE / "result.json"
    if out.exists():
        raise FileExistsError("already read")
    controls(archive)
    rows = tpb.read_manifest(MANIFEST)
    assert len(rows) == 24961 and len({r["path"] for r in rows}) == 24961
    assert sum(int(r["label"]) for r in rows) == 13475 and len({r["set"] for r in rows}) == 27
    names = [key(r) for r in rows]
    assert len(set(names)) == 24957 and (base / "verified").read_text() == HASH
    parts = [base / f"part-{i}-of-2.jsonl" for i in range(2)]
    values = collect(names, parts)
    result = stats(rows, values)
    result["manifest_sha256"] = HASH
    result["unique_files"] = len(set(names))
    result["draws"] = 2000
    result["seed"] = 20261125
    text = json.dumps({"jura-trace": result}, indent=2, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile("w", dir=HERE, delete=False) as f:
        f.write(text)
    os.replace(f.name, out)
    print({k: result[k] for k in (*lb.KEYS, "tp", "tn", "fp", "fn", "coverage")})
    if "DARKROOM_LIB" in os.environ:
        sys.path.insert(0, os.environ["DARKROOM_LIB"])
        from darkroom import track
        track.eval("Jura Trace 1.3.0", "TPB v1 open", precision=result["precision"],
                   recall=result["recall"], real_flags=result["fp"], role="competitor")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("validation requires assertions")
    archive = ROOT / "site/leaderboard.json"
    {"controls": controls, "read": read,
     "worker-controls": lambda: controls(archive),
     "worker-read": lambda: read(HERE / "inputs", archive)}[sys.argv[1]]()
