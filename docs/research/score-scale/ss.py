"""One continuous photo score (PROTOCOL.md): fit (open split) | read (blind-3). Reads committed scores only."""
import gzip, json, math, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); V = H + "/../../benchmark/v1"
A, B, W, T, SH, T2 = 0.76889694, -0.8412322, 4.3, 0.94, math.log((1 - 0.388389) / 0.388389), 0.9899039268493652


def labels(p):
    L = [l.rstrip("\n").split("\t") for l in gzip.open(p, "rt")]; h = L[0]
    return {r[h.index("path")]: r[h.index("label")] == "1" for r in L[1:]}


def load(man, scores, cut):
    lab = labels(man); y, old, new, n = [], [], [], 0
    for l in gzip.open(scores, "rt"):
        r = json.loads(l)
        if r.get("score") is None:
            n += 1; continue
        k = r["path"]; k = k if k in lab else next((k[i:] for i in [k.find(c) + len(c) for c in cut if c in k] if k[i:] in lab), None)
        if k is None:
            n += 1; continue
        z = A * r["logit"] + B; sh = SH if r.get("jpeg_quality") is not None and r["jpeg_quality"] <= 95 else 0.0
        s = min(max(r["score"], 1e-12), 1 - 1e-9); o = math.log(s / (1 - s))
        if not r["second_opinion"] and abs(o) < 12:
            assert abs(o - (z + sh)) < 2e-2, (k, o, z + sh)          # the formula reproduces the shipped score
        y.append(lab[k]); old.append(o if r["second_opinion"] else z + sh); new.append(o if r["second_opinion"] else (W * z - T) / 2 + sh)
    return np.array(y), np.array(old), np.array(new), n


def auc(v, y):
    q = np.sort(v[~y]); return float(((np.searchsorted(q, v[y]) + np.searchsorted(q, v[y], "right")) / 2).mean() / len(q))


def rec(v, y, k): return float((v[y] > np.sort(v[~y])[::-1][k]).mean() * 100)


def common(y, o, n):
    k1 = int(0.01 * (~y).sum())
    return {"files": len(y), "ai": int(y.sum()), "real": int((~y).sum()), "default_verdicts_changed": int(((o > 0) != (n > 0)).sum()),
            "auroc": [round(auc(o, y), 4), round(auc(n, y), 4)], "recall_at_1pct": [round(rec(o, y, k1), 2), round(rec(n, y, k1), 2)]}


def fit():
    y, o, n, miss = load(V + "/open.tsv.gz", V + "/tpb-strict-claim/scores/v060-open.jsonl.gz", ["fresh10/"])
    cut = float(np.sort(n[~y])[::-1][45]); t = 1 / (1 + math.exp(-cut)); old = math.log(T2 / (1 - T2))
    out = dict(common(y, o, n), unmatched=miss, t2_new_logit=cut, t2_new=t, precise_recall=[round(100 * (o[y] > old).mean(), 2), round(100 * (n[y] > cut).mean(), 2)],
               precise_real=[int((o[~y] > old).sum()), int((n[~y] > cut).sum())])
    json.dump(out, open(H + "/fit.json", "w"), indent=1); print(json.dumps(out, indent=1))


def read():
    f = json.load(open(H + "/fit.json")); cut, old = f["t2_new_logit"], math.log(T2 / (1 - T2))
    y, o, n, miss = load(V + "/tpb-blind3/blind3.tsv.gz", V + "/tpb-blind3/scores/v060.jsonl.gz", ["blind3/", "tpb-blind3/", "files/"])
    a, b = o > old, n > cut; rng = np.random.default_rng(20261212); P, R = np.flatnonzero(y), np.flatnonzero(~y)
    d = lambda I: 100 * (b[I].astype(float) - a[I].astype(float))
    ci = lambda I: [round(float(x), 2) for x in np.percentile([d(I)[rng.integers(0, len(I), len(I))].mean() for _ in range(2000)], [2.5, 97.5])]
    r, u = ci(P), ci(R); k = int(a[R].sum())
    out = dict(common(y, o, n), unmatched=miss, precise_recall=[round(100 * a[P].mean(), 2), round(100 * b[P].mean(), 2)], precise_real_pct=[round(100 * a[R].mean(), 3), round(100 * b[R].mean(), 3)],
               recall_diff=[round(float(d(P).mean()), 2), r], real_diff=[round(float(d(R).mean()), 3), u], recall_at_old_flags=[round(rec(o, y, k), 2), round(rec(n, y, k), 2), k])
    out["passes"] = bool(r[0] > 0 and u[1] <= 0.10 and out["default_verdicts_changed"] == 0 and f["default_verdicts_changed"] == 0)
    json.dump(out, open(H + "/result.json", "w"), indent=1); print(json.dumps(out, indent=1))


{"fit": fit, "read": read}[sys.argv[1]]()
