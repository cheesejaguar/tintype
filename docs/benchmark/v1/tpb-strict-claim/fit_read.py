#!/usr/bin/env python3
"""t₂ for the precision claim (PROTOCOL.md). Run with envs/bghead/bin/python -I.

  python fit_read.py fit  TPB_CHECKOUT V060_OPEN_JSONL   -> t2.json   (open split only)
  python fit_read.py read TPB_CHECKOUT                   -> read.json (blind-3's second read; only with the user's yes)
"""
import csv
import gzip
import io
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
B3 = HERE.parent / "tpb-blind3"
ROOT = Path("/Volumes/veracity-data/data/tpb-blind3")
SCRATCH = Path("/Users/aaron/Code/veracity-scratch")


def sig(x):
    return 1 / (1 + math.exp(-x))


def rows_of(p):
    return list(csv.DictReader(io.StringIO(gzip.decompress(Path(p).read_bytes()).decode()), delimiter="\t"))


def jl(lines, f):
    out = {}
    for l in lines:
        if not l.startswith("{"):
            continue
        j = json.loads(l)
        v = f(j)
        if v is not None:
            out[os.path.realpath(j["path"])] = v
    return out


def fit(tpb, v060_open):
    sys.path.insert(0, str(tpb / "scripts/benchmark"))
    import tpb as T
    r = rows_of(tpb / "docs/results/batch9-gpttrace/scores.tsv.gz")
    v6 = jl(open(v060_open), lambda j: j.get("score"))
    keep = [(x, v6.get(os.path.realpath(SCRATCH / x["path"]))) for x in r]
    missing = sum(1 for _, s in keep if s is None)
    keep = [(x, s) for x, s in keep if s is not None]
    real = [(x, s) for x, s in keep if x["label"] == "0"]
    g_flag = sum(float(x["gpttrace"]) > 0.5 for x, _ in real)
    target = g_flag // 2
    vals = sorted((s for _, s in real), reverse=True)
    t2 = vals[target] if target < len(vals) else 0.0
    y = [int(x["label"]) for x, _ in keep]
    m6 = T.metrics(y, [s - t2 + 0.5 for _, s in keep])
    m6d = T.metrics(y, [s for _, s in keep])
    mg = T.metrics(y, [float(x["gpttrace"]) for x, _ in keep])
    out = {"t2": t2, "gpttrace_open_real_flagged": g_flag, "target_real_flagged": target,
           "v060_open_real_flagged_at_t2": sum(v > t2 for v in vals), "n_open_real": len(real), "n_open": len(keep),
           "open_unscored_by_v060": missing,
           "open": {"v060_at_t2": m6, "v060_at_0.5": m6d, "gpttrace": mg}}
    (HERE / "t2.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def read(tpb):
    sys.path.insert(0, str(tpb / "scripts/benchmark"))
    import tpb as T
    t2 = json.loads((HERE / "t2.json").read_text())["t2"]
    rows = [(r, os.path.realpath(ROOT / r["path"])) for r in rows_of(B3 / "blind3.tsv.gz")]
    v6 = jl(gzip.open(B3 / "scores/v060.jsonl.gz", "rt"), lambda j: j.get("score"))
    g = jl(gzip.open(B3 / "scores/gpttrace.jsonl.gz", "rt"),
           lambda j: None if j.get("logit") is None else sig(float(j["logit"]) - 3.562))
    keep = [(r, k) for r, k in rows if k in v6 and k in g]
    out = {"t2": t2, "n": len(keep), "dropped_unscored": len(rows) - len(keep), "parts": {}}

    def block(sub):
        y = [int(r["label"]) for r, _ in sub]
        det = {"v060_t2": [v6[k] - t2 + 0.5 for _, k in sub], "v060": [v6[k] for _, k in sub],
               "gpttrace": [g[k] for _, k in sub]}

        def compare(x, z):
            sx, sz = det[x], det[z]
            boots = T.bootstrap(y, lambda ii: (T.metrics([y[i] for i in ii], [sx[i] for i in ii]),
                                               T.metrics([y[i] for i in ii], [sz[i] for i in ii])))
            mx, mz = T.metrics(y, sx), T.metrics(y, sz)
            return {m: {"point": mx[m] - mz[m], "ci": T.interval([p[m] - q[m] for p, q in boots])}
                    for m in ("precision", "recall", "fpr")}
        return {"n": len(sub), "metrics": {d: T.metrics(y, s) for d, s in det.items()},
                "diff": {"v060_t2 - gpttrace": compare("v060_t2", "gpttrace"), "v060_t2 - v060": compare("v060_t2", "v060")}}

    out["parts"]["pooled"] = block(keep)
    out["parts"]["without classic-crn (post hoc)"] = block([(r, k) for r, k in keep if r["set"] != "classic-crn"])
    sets = {}
    for s in sorted({r["set"] for r, _ in keep}):
        sub = [(r, k) for r, k in keep if r["set"] == s]
        y = [int(r["label"]) for r, _ in sub]
        sets[s] = {"n": len(sub), "v060_t2": T.metrics(y, [v6[k] - t2 + 0.5 for _, k in sub]) if len(set(y)) > 1 else None,
                   "gpttrace": T.metrics(y, [g[k] for _, k in sub]) if len(set(y)) > 1 else None}
    out["sets"] = sets
    d = out["parts"]["pooled"]["diff"]["v060_t2 - gpttrace"]
    out["bar"] = d["precision"]["ci"][0] > 0 and d["recall"]["ci"][0] > 0
    (HERE / "read.json").write_text(json.dumps(out, indent=1))
    for part, po in out["parts"].items():
        print(f"{part}: {po['n']} files")
        for k, m in po["metrics"].items():
            print(f"  {k}: precision {m['precision']:.2f} | recall {m['recall']:.2f} | real flagged {m['fpr']:.2f}%")
        for k, dd in po["diff"].items():
            print(f"  {k}: " + " | ".join(f"{m} {x['point']:+.2f} [{x['ci'][0]:+.2f}, {x['ci'][1]:+.2f}]" for m, x in dd.items()))
    print(f"bar (v0.6.0 at t2 beats GPTTrace on precision and recall, blind-3): {'PASS' if out['bar'] else 'FAIL'}")


if __name__ == "__main__":
    if sys.argv[1] == "fit":
        fit(Path(sys.argv[2]), Path(sys.argv[3]))
    elif sys.argv[1] == "read":
        read(Path(sys.argv[2]))
