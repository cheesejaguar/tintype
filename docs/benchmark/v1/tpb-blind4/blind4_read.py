#!/usr/bin/env python3
"""blind-4 read (PROTOCOL.md, addendum 1). Run with envs/bghead/bin/python -I.

  python blind4_read.py TPB_CHECKOUT SCOREDIR   -> read.json beside this file, table on stdout

SCOREDIR holds, from run_blind4.sh:
  precise.jsonl   PR #66's `batch --json --precise` (v0.6.0's scores; verdict above t2)
  gpttrace.jsonl  research `batch --json --gpttrace` (logit; flagged at sigmoid(logit - 3.562) > 0.5)
"""
import csv, gzip, io, json, math, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("/Volumes/veracity-data/data/tpb-blind4")
T2 = json.loads((HERE.parent / "tpb-strict-claim/t2.json").read_text())["t2"]


def sig(x):
    return 1 / (1 + math.exp(-x))


def jl(p, f):
    out = {}
    for l in open(p):
        if l.startswith("{"):
            j = json.loads(l)
            v = f(j)
            if v is not None:
                out[os.path.realpath(j["path"])] = v
    return out


def main(tpb, sdir):
    sys.path.insert(0, str(tpb / "scripts/benchmark"))
    import tpb as T
    rows = [(r, os.path.realpath(ROOT / r["path"])) for r in
            csv.DictReader(io.StringIO(gzip.decompress((HERE / "blind4.tsv.gz").read_bytes()).decode()), delimiter="\t")]
    pr = jl(sdir / "precise.jsonl", lambda j: (j["score"], j["verdict"], j.get("cutoff")) if "score" in j else None)
    g = jl(sdir / "gpttrace.jsonl", lambda j: None if j.get("logit") is None else sig(float(j["logit"]) - 3.562))
    keep = [(r, k) for r, k in rows if k in pr and k in g]
    # the --precise verdicts are the bar row; check they are score > t2, as PR #66's gate 3 showed
    bad = sum((pr[k][1] == "ai-generated") != (pr[k][0] > T2) or pr[k][2] != T2 for _, k in keep)
    out = {"t2": T2, "n": len(keep), "dropped": {"unscored_by_tintype": sum(k not in pr for _, k in rows),
           "unscored_by_gpttrace": sum(k not in g for _, k in rows)}, "precise_verdicts_not_score_above_t2": bad, "parts": {}}

    def block(sub):
        y = [int(r["label"]) for r, _ in sub]
        det = {"precise": [1.0 if pr[k][1] == "ai-generated" else 0.0 for _, k in sub],
               "v060": [pr[k][0] for _, k in sub], "gpttrace": [g[k] for _, k in sub]}

        def compare(x, z):
            sx, sz = det[x], det[z]
            boots = T.bootstrap(y, lambda ii: (T.metrics([y[i] for i in ii], [sx[i] for i in ii]),
                                               T.metrics([y[i] for i in ii], [sz[i] for i in ii])))
            mx, mz = T.metrics(y, sx), T.metrics(y, sz)
            return {m: {"point": mx[m] - mz[m], "ci": T.interval([p[m] - q[m] for p, q in boots])}
                    for m in ("precision", "recall", "fpr")}
        return {"n": len(sub), "generated": sum(y), "real": len(y) - sum(y),
                "metrics": {d: T.metrics(y, s) for d, s in det.items()},
                "diff": {"precise - gpttrace": compare("precise", "gpttrace"), "v060 - gpttrace": compare("v060", "gpttrace"),
                         "precise - v060": compare("precise", "v060")}}

    out["parts"]["pooled"] = block(keep)
    out["parts"]["without classic-crn"] = block([(r, k) for r, k in keep if r["set"] != "classic-crn"])
    sets = {}
    for s in sorted({r["set"] for r, _ in keep}):
        sub = [(r, k) for r, k in keep if r["set"] == s]
        y = [int(r["label"]) for r, _ in sub]
        rate = lambda flag, lab: (100 * sum(flag(k) for (r, k) in sub if r["label"] == lab) / max(1, sum(r["label"] == lab for r, _ in sub)))
        sets[s] = {"n": len(sub), "generated": sum(y), "real": len(y) - sum(y),
                   "precise": {"recall": rate(lambda k: pr[k][1] == "ai-generated", "1"), "real_flagged": rate(lambda k: pr[k][1] == "ai-generated", "0")},
                   "gpttrace": {"recall": rate(lambda k: g[k] > 0.5, "1"), "real_flagged": rate(lambda k: g[k] > 0.5, "0")}}
    out["sets"] = sets
    d = out["parts"]["pooled"]["diff"]["precise - gpttrace"]
    out["bar"] = d["precision"]["ci"][0] > 0 and d["recall"]["ci"][0] > 0
    (HERE / "read.json").write_text(json.dumps(out, indent=1))
    print(f"files {out['n']} (dropped: {out['dropped']}); --precise verdicts not score > t2: {bad}")
    for part, po in out["parts"].items():
        print(f"{part}: {po['n']} files ({po['generated']} AI, {po['real']} real)")
        for k, m in po["metrics"].items():
            print(f"  {k}: precision {m['precision']:.2f} | recall {m['recall']:.2f} | real flagged {m['fpr']:.2f}%")
        for k, dd in po["diff"].items():
            print(f"  {k}: " + " | ".join(f"{m} {x['point']:+.2f} [{x['ci'][0]:+.2f}, {x['ci'][1]:+.2f}]" for m, x in dd.items()))
    for s, v in sets.items():
        print(f"  {s}: n {v['n']} ({v['generated']} AI) | precise recall {v['precise']['recall']:.2f} real flagged {v['precise']['real_flagged']:.2f}% | "
              f"gpttrace recall {v['gpttrace']['recall']:.2f} real flagged {v['gpttrace']['real_flagged']:.2f}%")
    print(f"bar (--precise beats GPTTrace on precision and recall, blind-4): {'PASS' if out['bar'] else 'FAIL'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
