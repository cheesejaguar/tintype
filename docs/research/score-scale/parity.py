"""Open split, new binary: every default verdict unchanged and every score equal to ss.py's formula. run | check"""
import gzip, json, math, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); O = "runs/score-scale"
A, B, W, T, SH = 0.76889694, -0.8412322, 4.3, 0.94, math.log((1 - 0.388389) / 0.388389)
OLD = H + "/../../benchmark/v1/tpb-strict-claim/scores/v060-open.jsonl.gz"
old = {}
for l in gzip.open(OLD, "rt"):
    r = json.loads(l); old[r["path"].split("fresh10/")[-1]] = r
if sys.argv[1] == "run":
    ps = ["/Volumes/veracity-data/data/fresh10/" + k for k in sorted(old)]
    env = dict({k: v for k, v in os.environ.items() if not k.startswith("TINTYPE_")}, TINTYPE_MODEL_DIR=os.path.abspath("wt-release/models"))
    for mode, extra in (("default", []), ("precise", ["--precise"])):
        with open(f"{O}/open.{mode}.part", "w") as f:
            for i in range(0, len(ps), 1500):
                subprocess.run([os.path.abspath(O + "/tintype-new"), "batch", "--json", *extra, *ps[i:i + 1500]], env=env, stdout=f, stderr=subprocess.DEVNULL)
        os.replace(f"{O}/open.{mode}.part", f"{O}/open.{mode}.jsonl")
res, cut = {}, json.load(open(H + "/fit.json"))["t2_new"]
for mode in ("default", "precise"):
    n = {json.loads(l)["path"].split("fresh10/")[-1]: json.loads(l) for l in open(f"{O}/open.{mode}.jsonl")}
    bad = dict(missing=len(set(old) - set(n)), verdict=0, score=0, other_fields=0); worst = 0.0; flagged = 0
    for k, o in old.items():
        r = n.get(k)
        if r is None: continue
        sh = SH if r.get("jpeg_quality") is not None and r["jpeg_quality"] <= 95 else 0.0
        want = o["score"] if o["second_opinion"] else 1 / (1 + math.exp(-((W * (A * o["logit"] + B) - T) / 2 + sh)))
        d = abs(r["score"] - want); worst = max(worst, d); bad["score"] += d > 1e-5
        flagged += r["verdict"] == "ai-generated"
        assert mode == "default" or abs(r["cutoff"] - cut) < 1e-7     # the program holds the cutoff as a 32-bit number
        bad["verdict"] += r["verdict"] != (o["verdict"] if mode == "default" else ("ai-generated" if r["score"] > r["cutoff"] else "likely-real"))
        bad["other_fields"] += any(r.get(f) != o.get(f) for f in ("logit", "views", "second_opinion", "jpeg_quality", "threshold_logit"))
    res[mode] = dict(bad, rows=len(n), flagged=flagged, largest_score_difference=worst)
res["passes"] = all(not any(res[m][k] for k in ("missing", "verdict", "score", "other_fields")) for m in ("default", "precise"))
json.dump(res, open(H + "/parity.json", "w"), indent=1); print(json.dumps(res, indent=1)); sys.exit(not res["passes"])
