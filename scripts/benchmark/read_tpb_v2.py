#!/usr/bin/env python3
"""TPB v2 draw A: the one read (PROTOCOL.md; Addendum 2's row). Run with envs/tpbv2/bin/python -I.

    python read_tpb_v2.py SCOREDIR OUTDIR      -> OUTDIR/read-a.json, table on stdout (tee it to read-a.txt)

SCOREDIR, from score_tpb_v2.sh, holds per condition C (fc, as-delivered):
  v060.C.jsonl      PR #66's build, `batch --json --precise`, v0.6.0's models: `precise` = score > t2, `default` = score > 0.5
  c.C.jsonl         candidate C's build 23f44029, `batch --json --precise`: `c-precise` = score > t_C, `c-default` = score > 0.5
  gpttrace.C.jsonl  the research build, `batch --json --gpttrace`: sigma(logit - 3.562) > 0.5
  commfor.C.tsv, swinv2.C.tsv   `tintype score --reference`: probability > 0.5 (reported, no bar)

Order, as the protocol fixes it: every file must have a row from every detector (else this is a failure before any
metric, exit 2); files a detector could not decode are dropped from every comparison and counted; if more than 1% of
either class is dropped in a condition, the read stops before any metric is printed (exit 3). Then the bars.
Metrics are tpb.py's metrics(), bootstrap() and interval(), unchanged.
"""
import csv
import gzip
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tpb as T  # noqa: E402

V2 = HERE.parent.parent / "docs/benchmark/v2"
ROOT = {"as-delivered": "/Volumes/veracity-data/data/tpb-v2/A", "fc": "/Volumes/veracity-data/data/tpb-v2/A-fc"}
T2 = json.loads((V2.parent / "v1/tpb-strict-claim/t2.json").read_text())["t2"]
CAND = json.loads((V2 / "candidate-c.json").read_text())
TC = CAND["t_C"]
GT_OFFSET = 3.562
DETS = ["precise", "default", "c-precise", "c-default", "gpttrace", "commfor", "swinv2"]
BINARY = {"precise", "c-precise"}  # verdicts at a cutoff other than 0.5: recall at 1% FPR is their score's, under default/c-default
PAIRS = [("P", "precise", "gpttrace"), ("D", "default", "gpttrace"), ("CP", "c-precise", "gpttrace"),
         ("CD", "c-default", "gpttrace"), ("CR precise", "c-precise", "precise"), ("CR default", "c-default", "default")]
SIDSET = {"sidset-real", "sidset-synthetic"}


def sig(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    e = math.exp(x)
    return e / (1 + e)


def manifest(name):
    return list(csv.DictReader(gzip.open(V2 / name, "rt"), delimiter="\t"))


def flagged_sets():
    """Format flags from the committed audit table: item-fold AUROC >= 0.90."""
    out = {}
    for line in (V2 / "blind-a-build.txt").read_text().splitlines():
        c = [x.strip() for x in line.split("|")]
        if len(c) > 7 and re.match(r"^\d\.\d{3} ", c[6] or ""):
            out[c[1]] = float(c[6].split()[0]) >= 0.90
    return out


def load_jsonl(p):
    rows, dup = {}, 0
    with open(p) as stream:
        for line in stream:
            if line.strip():
                j = json.loads(line)
                dup += j["path"] in rows
                rows[j["path"]] = j
    return rows, dup


def load_tsv(p, err):
    rows, dup = {}, 0
    with open(p) as stream:
        for line in stream:
            f = line.rstrip("\n").split("\t")
            dup += f[0] in rows
            rows[f[0]] = float(f[4])
    m = re.search(r"scored (\d+) images \((\d+) unreadable", Path(err).read_text())
    return rows, dup, (int(m.group(1)), int(m.group(2))) if m else None


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def valid_score(row, name):
    if "error" in row:
        return row["error"] is not None and row.get("score") is None and row.get("logit") is None
    score = row.get("score")
    if not finite(score) or not 0 <= score <= 1:
        return False
    if name == "gpttrace":
        return finite(row.get("logit"))
    return finite(row.get("cutoff")) and row.get("verdict") in ("ai-generated", "likely-real")


def condition(sdir, cond, files):
    """Per file: a score per detector, or None where that detector could not decode it. Stops on missing rows."""
    keys = [f"{ROOT[cond]}/{r['path']}" for r in files]
    out = {k: {} for k in keys}
    notes, problems = {}, []
    v, dv = load_jsonl(sdir / f"v060.{cond}.jsonl")
    c, dc = load_jsonl(sdir / f"c.{cond}.jsonl")
    g, dg = load_jsonl(sdir / f"gpttrace.{cond}.jsonl")
    checks = {"precise_verdict_not_score_above_t2": 0, "precise_cutoff_not_t2": 0,
              "c_precise_verdict_not_score_above_tC": 0, "c_precise_cutoff_not_tC": 0, "gpttrace_score_not_sigmoid": 0,
              "duplicate_rows": {"v060": dv, "c": dc, "gpttrace": dg}}
    if len(set(keys)) != len(keys):
        problems.append(f"{cond}: duplicate manifest paths")
    for k in keys:
        before = len(problems)
        for name, src in (("v060", v), ("c", c), ("gpttrace", g)):
            if k not in src:
                problems.append(f"{name} {cond}: no row for {k}")
            elif not valid_score(src[k], name):
                problems.append(f"{name} {cond}: invalid score row for {k}")
        if len(problems) != before:
            continue
        j = v.get(k, {})
        if j.get("score") is not None:
            s = j["score"]
            out[k]["default"], out[k]["precise"] = s, float(s > T2)
            checks["precise_verdict_not_score_above_t2"] += (j.get("verdict") == "ai-generated") != (s > T2)
            checks["precise_cutoff_not_t2"] += abs(j.get("cutoff", -1) - T2) > 1e-7
        else:
            out[k]["default"] = out[k]["precise"] = None
        j = c.get(k, {})
        if j.get("score") is not None:
            s = j["score"]
            out[k]["c-default"], out[k]["c-precise"] = s, float(s > TC)
            checks["c_precise_verdict_not_score_above_tC"] += (j.get("verdict") == "ai-generated") != (s > TC)
            checks["c_precise_cutoff_not_tC"] += abs(j.get("cutoff", -1) - TC) > 1e-7
        else:
            out[k]["c-default"] = out[k]["c-precise"] = None
        j = g.get(k, {})
        if j.get("logit") is not None:
            out[k]["gpttrace"] = sig(float(j["logit"]) - GT_OFFSET)
            checks["gpttrace_score_not_sigmoid"] += abs(out[k]["gpttrace"] - j.get("score", -1)) > 1e-5
        else:
            out[k]["gpttrace"] = None
    for name in ("commfor", "swinv2"):
        rows, dup, rep = load_tsv(sdir / f"{name}.{cond}.tsv", sdir / f"{name}.{cond}.err")
        checks["duplicate_rows"][name] = dup
        if set(rows) - set(keys):
            problems.append(f"{name} {cond}: reference rows outside the manifest")
        if any(not finite(s) or not 0 <= s <= 1 for s in rows.values()):
            problems.append(f"{name} {cond}: invalid reference probability")
        missing = [k for k in keys if k not in rows]
        notes[name] = {"reported": rep, "missing": len(missing)}
        # `tintype score` leaves unreadable files out; any other gap is a failed run
        if rep is None or rep[0] != len(keys) or rep[1] != len(missing):
            problems.append(f"{name} {cond}: {len(missing)} files missing, run reported {rep}")
        for k in keys:
            out[k][name] = rows.get(k)
    for name, src in (("v060", v), ("c", c), ("gpttrace", g)):
        extra = set(src) - set(keys)
        if extra:
            problems.append(f"{name} {cond}: {len(extra)} rows for files not in the manifest")
    for name, n in checks.items():
        if name != "duplicate_rows" and n:
            problems.append(f"{cond}: {name} on {n} rows")
    for name, n in checks["duplicate_rows"].items():
        if n:
            problems.append(f"{name} {cond}: {n} duplicate rows")
    return keys, out, checks, notes, problems


def bootstrap_part(y, scores):
    """One bootstrap (tpb.py's draws), all detectors per draw: intervals per detector and paired differences."""
    dets = list(scores)
    boots = T.bootstrap(y, lambda idx: (lambda yy: {d: T.metrics(yy, [scores[d][i] for i in idx]) for d in dets})(
        [y[i] for i in idx]))
    point = {d: T.metrics(y, scores[d]) for d in dets}
    res = {"metrics": {}, "paired": {}}
    for d in dets:
        m = dict(point[d])
        m["intervals"] = {k: T.interval([b[d][k] for b in boots]) for k in T.KEYS}
        if d in BINARY:
            m["recall_at_1pct_fpr"] = None
            m["intervals"]["recall_at_1pct_fpr"] = None
        res["metrics"][d] = m
    for name, x, z in PAIRS:
        keys = [k for k in T.KEYS if not (k == "recall_at_1pct_fpr" and (x in BINARY or z in BINARY))]
        res["paired"][name] = {"pair": f"{x} - {z}", **{k: {"point": point[x][k] - point[z][k],
                               "ci": T.interval([b[x][k] - b[z][k] for b in boots])} for k in keys}}
    return res


def rates(sub, det):
    """Recall and real flagged (no intervals) for a subset, by the same > 0.5 rule as metrics()."""
    m = T.metrics([int(r["label"]) for r, _ in sub], [s[det] for _, s in sub])
    return {k: m[k] for k in ("precision", "recall", "fpr", "generated", "real")}


def main(sdir, odir):
    flags = flagged_sets()
    A, FC = manifest("blind-a.tsv.gz"), manifest("blind-a-fc.tsv.gz")
    assert len(flags) == len({r["set"] for r in A}), f"audit table has {len(flags)} sets"
    bar_cond = {s: ("fc" if f else "as-delivered") for s, f in flags.items()}
    a_of_fc = {r["path"][: -len(".q90.jpg")]: r for r in FC}
    classes = {"0": sum(r["label"] == "0" for r in A), "1": sum(r["label"] == "1" for r in A)}
    out = {"protocol": "docs/benchmark/v2/PROTOCOL.md + ADDENDUM-1.md + ADDENDUM-2.md", "t2": T2, "t_C": TC,
           "gpttrace_offset": GT_OFFSET, "files": {"as-delivered": len(A), "fc": len(FC)}, "classes": classes,
           "format_flagged": sum(flags.values()), "sets": len(flags), "conditions": {}}
    data, stop = {}, False
    for cond, files in (("fc", FC), ("as-delivered", A)):
        keys, sc, checks, notes, problems = condition(sdir, cond, files)
        if problems:
            print(f"FAILURE before any metric ({cond}): {len(problems)} problems, e.g. {problems[:5]}")
            sys.exit(2)
        lab = {k: r["label"] for k, r in zip(keys, files)}
        unscored = {d: {"0": 0, "1": 0} for d in DETS}
        dropped = {"0": 0, "1": 0}
        for k in keys:
            bad = [d for d in DETS if sc[k][d] is None]
            for d in bad:
                unscored[d][lab[k]] += 1
            dropped[lab[k]] += bool(bad)
        no_copy = []
        if cond == "fc":  # draw A files with no format-controlled copy (Pillow could not decode them)
            no_copy = [r for r in A if r["path"] not in a_of_fc]
            for r in no_copy:
                dropped[r["label"]] += 1
        share = {c: 100 * dropped[c] / classes[c] for c in classes}
        out["conditions"][cond] = {"unscored_by_detector": unscored, "no_fc_copy": [r["path"] for r in no_copy],
                                   "dropped_from_every_comparison": dropped, "dropped_percent": share,
                                   "checks": checks, "score_runs": notes}
        rows = [(r, sc[k]) for k, r in zip(keys, files) if all(sc[k][d] is not None for d in DETS)]
        data[cond] = rows
        stop |= any(v > 1.0 for v in share.values())
    for cond, v in out["conditions"].items():
        print(f"{cond}: dropped from every comparison {v['dropped_from_every_comparison']} "
              f"({', '.join(f'{c}: {p:.3f}%' for c, p in v['dropped_percent'].items())}); unscored by detector "
              f"{ {d: x for d, x in v['unscored_by_detector'].items() if x['0'] or x['1']} }; no fc copy {len(v['no_fc_copy'])}")
        print(f"  checks {v['checks']}")
    if stop:
        out["stopped"] = "more than 1% of a class unscored: the read stops before any metric (PROTOCOL.md); the user decides"
        (odir / "read-a.json").write_text(json.dumps(out, indent=1))
        print(out["stopped"])
        sys.exit(3)

    def part(cond_of_set, keep):
        sub = [(r, s) for c in ("fc", "as-delivered") for r, s in data[c] if cond_of_set(r["set"]) == c and keep(r)]
        y = [int(r["label"]) for r, _ in sub]
        res = bootstrap_part(y, {d: [s[d] for _, s in sub] for d in DETS})
        return {"n": len(sub), "generated": sum(y), "real": len(y) - sum(y), **res}, sub

    other = {s: ("as-delivered" if c == "fc" else "fc") for s, c in bar_cond.items()}
    src_count = {}
    for r in A:
        src_count.setdefault(r["source"], {"0": 0, "1": 0})[r["label"]] += 1
    big = sorted(s for s, n in src_count.items() if any(n[c] > 0.25 * classes[c] for c in classes))
    out["parts"], subs = {}, {}
    specs = [
        ("pooled (bar)", bar_cond.get, lambda r: True),
        ("pooled, other condition", other.get, lambda r: True),
        ("without sources above 25% of either class", bar_cond.get, lambda r: r["source"] not in big),
        ("GPTTrace-unseen subset (AIGCGuard)", bar_cond.get, lambda r: r["source"] == "ernie-research/AIGCGuard"),
        ("without SID-Set (Addendum 2)", bar_cond.get, lambda r: r["set"] not in SIDSET),
    ]
    for name, cos, keep in specs:
        out["parts"][name], subs[name] = part(cos, keep)
        print(f"  ... {name}: {out['parts'][name]['n']} files", file=sys.stderr, flush=True)
    out["parts"]["without sources above 25% of either class"]["sources_left_out"] = big
    u = out["parts"]["GPTTrace-unseen subset (AIGCGuard)"]
    u["meets_100_file_rule"] = u["generated"] >= 100 and u["real"] >= 100

    pooled = out["parts"]["pooled (bar)"]["paired"]
    above = lambda n: pooled[n]["precision"]["ci"][0] > 0 and pooled[n]["recall"]["ci"][0] > 0
    bars = {"P": above("P"), "D": above("D"), "CP": above("CP"), "CD": above("CD"),
            "CR": (pooled["CR precise"]["precision"]["ci"][1] >= 0 and pooled["CR precise"]["recall"]["ci"][1] >= 0
                   and pooled["CR default"]["precision"]["ci"][0] > 0)}
    out["bars"] = bars
    out["supports"] = "C, for both the default and --precise" if bars["CP"] and bars["CD"] and bars["CR"] else \
        "v0.6.0 stays (CP, CD or CR failed)"

    # reported, no bar: per set (one class each), per source, per generator, per real source; both conditions
    det_rows = {}
    for cond in ("fc", "as-delivered"):
        rows = data[cond]
        by = lambda key: {v: [x for x in rows if key(x[0]) == v] for v in sorted({key(r) for r, _ in rows})}
        det_rows[cond] = {
            "per_set": {k: {d: rates(v, d) for d in DETS} for k, v in by(lambda r: r["set"]).items()},
            "per_source": {k: {d: rates(v, d) for d in DETS} for k, v in by(lambda r: r["source"]).items()},
            "per_generator": {k: {d: rates(v, d)["recall"] for d in DETS} for k, v in
                              by(lambda r: r["generator"] if r["label"] == "1" else "(real)").items() if k != "(real)"},
            "per_real_source": {k: {d: rates(v, d)["fpr"] for d in DETS} for k, v in
                                by(lambda r: r["set"] if r["label"] == "0" else "(ai)").items() if k != "(ai)"},
        }
    out["reported"] = det_rows
    (odir / "read-a.json").write_text(json.dumps(out, indent=1))

    f2 = lambda x: "  n/a " if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:6.2f}"
    print(f"\nt2 {T2}, t_C {TC}; GPTTrace flagged at sigmoid(logit - {GT_OFFSET}) > 0.5; "
          f"{out['format_flagged']} of {out['sets']} sets format-flagged")
    for name, po in out["parts"].items():
        print(f"\n{name}: {po['n']} files ({po['generated']} AI, {po['real']} real)")
        print("  detector     precision [95%]          recall [95%]             real flagged %       recall at 1% FPR")
        for d, m in po["metrics"].items():
            iv = m["intervals"]
            ci = lambda k: "" if iv[k] is None else f"[{iv[k][0]:.2f}, {iv[k][1]:.2f}]"
            print(f"  {d:11s} {f2(m['precision'])} {ci('precision'):17s} {f2(m['recall'])} {ci('recall'):17s} "
                  f"{f2(m['fpr'])} {ci('fpr'):15s} {f2(m['recall_at_1pct_fpr'])} {ci('recall_at_1pct_fpr')}")
        for n, dd in po["paired"].items():
            print(f"  {n:11s} {dd['pair']:24s} " + " | ".join(
                f"{k} {x['point']:+.2f} [{x['ci'][0]:+.2f}, {x['ci'][1]:+.2f}]" for k, x in dd.items() if k != "pair"))
    for cond in ("fc", "as-delivered"):
        print(f"\nper set, {cond} (one class each: recall for AI sets, real flagged for real sets)")
        for s, v in det_rows[cond]["per_set"].items():
            key = "recall" if v["precise"]["generated"] else "fpr"
            print(f"  {s:44s} {'recall' if key == 'recall' else 'flagged':7s} " +
                  " ".join(f"{d} {f2(v[d][key])}" for d in DETS))
        print(f"per source, {cond}")
        for s, v in det_rows[cond]["per_source"].items():
            print(f"  {s[-44:]:44s} " + " | ".join(f"{d} P {f2(v[d]['precision'])} R {f2(v[d]['recall'])} "
                                                   f"F {f2(v[d]['fpr'])}" for d in DETS))
    print("\nbars (pooled, bar condition): " + ", ".join(f"{k} {'PASS' if v else 'FAIL'}" for k, v in bars.items()))
    print(f"the read supports: {out['supports']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
