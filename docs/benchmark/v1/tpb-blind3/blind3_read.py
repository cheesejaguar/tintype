#!/usr/bin/env python3
"""blind-3 read (PROTOCOL.md). Run with envs/bghead/bin/python -I.

  python blind3_read.py read TPB_CHECKOUT SCOREDIR   -> SCOREDIR/read.json, table on stdout

SCOREDIR holds, from run_blind3.sh:
  v050.jsonl      Tintype v0.5.0 release `batch --json`
  v060.jsonl      Tintype v0.6.0 release `batch --json` (its JPEG rule is inside the score)
  gpttrace.jsonl  research `batch --json --gpttrace` (logit; score = sigmoid(logit - 3.562))
  a25.tsv         research `score` of RETRAIN-7's A25 with the commfor-384 second opinion (column 5 is its score)
blind-3 (part 1) and FS-3 (part 2) are read apart: pooled and per set.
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
T_STAR = json.loads((HERE.parent / "tpb-operating-point/t.json").read_text())["t_star"]
T_A25 = 0.976620  # RETRAIN-7's joint clean cutoff for A25
ROOT = Path("/Volumes/veracity-data/data/tpb-blind3")


def sig(x):
    return 1 / (1 + math.exp(-x))


def key(p):
    return os.path.realpath(p)


def rows_of(p):
    return list(csv.DictReader(io.StringIO(gzip.decompress(Path(p).read_bytes()).decode()), delimiter="\t"))


def jl(p, f):
    out = {}
    for l in open(p):
        if not l.startswith("{"):
            continue
        j = json.loads(l)
        v = f(j)
        if v is not None:
            out[key(j["path"])] = v
    return out


def read(tpb, sdir):
    sys.path.insert(0, str(tpb / "scripts/benchmark"))
    import tpb as T
    parts = {"blind-3": [(r, key(ROOT / r["path"])) for r in rows_of(HERE / "blind3.tsv.gz")],
             "FS-3": [(r, key(r["path"])) for r in rows_of(HERE / "fs3.tsv.gz")]}
    v5 = jl(sdir / "v050.jsonl", lambda j: j.get("score"))
    v6 = jl(sdir / "v060.jsonl", lambda j: j.get("score"))
    g = jl(sdir / "gpttrace.jsonl", lambda j: None if j.get("logit") is None else sig(float(j["logit"]) - 3.562))
    a = {}
    for l in open(sdir / "a25.tsv"):
        f = l.rstrip("\n").split("\t")
        if len(f) > 4 and f[4] not in ("", "nan", "score"):
            a[key(f[0])] = float(f[4])
    pairs = [("A25", "v050"), ("v050_t*", "gpttrace"), ("v060", "gpttrace"), ("A25", "gpttrace"), ("A25", "v060"), ("v060", "v050")]
    out = {"t_star": T_STAR, "t_A25": T_A25, "parts": {}}
    for part, rows in parts.items():
        keep = [(r, k) for r, k in rows if k in v5 and k in v6 and k in g and k in a]
        y = [int(r["label"]) for r, _ in keep]
        det = {"v050": [v5[k] for _, k in keep], "v050_t*": [v5[k] - T_STAR + 0.5 for _, k in keep],
               "v060": [v6[k] for _, k in keep], "gpttrace": [g[k] for _, k in keep],
               "A25": [a[k] - T_A25 + 0.5 for _, k in keep]}

        def compare(idx, x, z):
            yy = [y[i] for i in idx]
            sx, sz = [det[x][i] for i in idx], [det[z][i] for i in idx]
            mx, mz = T.metrics(yy, sx), T.metrics(yy, sz)
            boots = T.bootstrap(yy, lambda ii: (T.metrics([yy[i] for i in ii], [sx[i] for i in ii]),
                                               T.metrics([yy[i] for i in ii], [sz[i] for i in ii])))
            return {m: {"point": mx[m] - mz[m], "ci": T.interval([p[m] - q[m] for p, q in boots])} for m in ("precision", "recall", "fpr")}

        allidx = list(range(len(keep)))
        po = {"n": len(keep), "dropped_unscored": len(rows) - len(keep),
              "metrics": {d: T.metrics(y, s) for d, s in det.items()},
              "diff": {f"{x} - {z}": compare(allidx, x, z) for x, z in pairs}, "sets": {}}
        if part == "FS-3":
            reals = [i for i, (r, _) in enumerate(keep) if r["label"] == "0"]
            groups = {s: reals + [i for i, (r, _) in enumerate(keep) if r["set"] == s] for s in sorted({r["set"] for r, _ in keep if r["label"] == "1"})}
        else:
            groups = {s: [i for i, (r, _) in enumerate(keep) if r["set"] == s] for s in sorted({r["set"] for r, _ in keep})}
        for s, idx in groups.items():
            yy = [y[i] for i in idx]
            if len(set(yy)) < 2:
                po["sets"][s] = {"n": len(idx), "one_class": True}
                continue
            po["sets"][s] = {"n": len(idx), "metrics": {d: T.metrics(yy, [det[d][i] for i in idx]) for d in det},
                             "diff": {f"{x} - {z}": compare(idx, x, z) for x, z in pairs if z in ("v050", "v060")}}
        out["parts"][part] = po

    def sets_ok(po, c):
        return all(x.get("one_class") or not (x["diff"][c]["recall"]["point"] < -2 and x["diff"][c]["recall"]["ci"][1] < 0)
                   for x in po["sets"].values())

    b3, f3 = out["parts"]["blind-3"], out["parts"]["FS-3"]
    pa = b3["diff"]["A25 - v050"]
    out["bar_A"] = not pa["recall"]["ci"][1] < 0 and not pa["precision"]["ci"][1] < 0 and sets_ok(b3, "A25 - v050")
    out["bar_B"] = sets_ok(f3, "A25 - v050") and not f3["diff"]["A25 - v050"]["precision"]["ci"][1] < 0
    pc = b3["diff"]["v050_t* - gpttrace"]
    out["bar_C"] = pc["precision"]["ci"][0] > 0 and pc["recall"]["ci"][0] > 0
    (sdir / "read.json").write_text(json.dumps(out, indent=1))
    for part, po in out["parts"].items():
        print(f"{part}: {po['n']} files scored by every detector; {po['dropped_unscored']} dropped as unscored")
        for d, m in po["metrics"].items():
            print(f"  {d}: precision {m['precision']:.2f} | recall {m['recall']:.2f} | real flagged {m['fpr']:.2f}% | recall at 1% FPR {m['recall_at_1pct_fpr']:.2f}")
        for name, dd in po["diff"].items():
            print(f"  {name}: " + " | ".join(f"{k} {x['point']:+.2f} [{x['ci'][0]:+.2f}, {x['ci'][1]:+.2f}]" for k, x in dd.items()))
        worst = sorted(((x["diff"]["A25 - v050"]["recall"]["point"], s, x["diff"]["A25 - v050"]["recall"]["ci"]) for s, x in po["sets"].items() if not x.get("one_class")))[:5]
        print("  A25 - v050, lowest set recall changes: " + "; ".join(f"{s} {p:+.2f} [{c[0]:+.2f}, {c[1]:+.2f}]" for p, s, c in worst))
    print(f"bar A (A25 on blind-3 against v0.5.0): {'PASS' if out['bar_A'] else 'FAIL'}")
    print(f"bar B (A25 on FS-3 against v0.5.0): {'PASS' if out['bar_B'] else 'FAIL'}")
    print(f"bar C (t* beats GPTTrace on precision and recall, blind-3): {'PASS' if out['bar_C'] else 'FAIL'}")


if __name__ == "__main__":
    if sys.argv[1] == "read":
        read(Path(sys.argv[2]), Path(sys.argv[3]))
