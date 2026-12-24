#!/usr/bin/env python3
"""Report a live-check replay (docs/runbooks/live-check.md). Exploratory.

Reads the output of `tintype live-replay` (clips.tsv, looks.tsv.gz,
meta.json) and reports, for the prefix mean against trailing means:

- cutoffs on the maximum over a check's looks of the authentic checks, at
  1% and 0.1% false alerts per independent check (one value per group: a
  clip or its source video counted once), with one-sided 95% upper bounds;
- recall on generated checks at those cutoffs (clips too short for the
  whole check, and decode failures, count as misses), and the time to the
  first crossing;
- gaps by reason, and the measured inference time;
- the bounded-work rule (one inference in flight, one pending frame) at the
  measured latency and at slower ones;
- resets: the check after a seek or a change of source, against carrying
  the looks over;
- harness checks (causality, decode economy, agreement with the harness's
  own columns), which must pass before any number is read.

Python 3 standard library only. Nothing here picks a cutoff, window or view
budget to ship.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import random
import statistics
import sys
from collections import Counter, defaultdict

# View budgets, as indices into the video profile's views (0 the whole frame,
# 1 the centre crop, 2-5 the most textured native crops). Two views are the
# fast photo profile's pair.
BUDGETS = {"6 views": [0, 1, 2, 3, 4, 5], "2 views": [0, 2], "1 view": [0]}
TARGETS = (0.01, 0.001)
SEED = 20261214


# ---------------------------------------------------------------- statistics

def log_binom_cdf(k, n, p):
    """log P(X <= k) for X ~ Binomial(n, p)."""
    if p <= 0:
        return 0.0
    if p >= 1:
        return 0.0 if k >= n else -math.inf
    terms = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p) for i in range(k + 1)]
    m = max(terms)
    return m + math.log(sum(math.exp(t - m) for t in terms))


def cp_upper(k, n, conf=0.95):
    """One-sided Clopper-Pearson upper bound on a rate with k events in n trials."""
    if n == 0:
        return 1.0
    if k >= n:
        return 1.0
    if k == 0:
        return 1 - (1 - conf) ** (1 / n)
    lo, hi = k / n, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if log_binom_cdf(k, n, mid) > math.log(1 - conf):
            lo = mid
        else:
            hi = mid
    return hi


def cutoff_allowing(maxima_desc, k):
    """Cutoff with at most k values above it (alert = value > cutoff), from maxima sorted high to low."""
    if not maxima_desc:
        return None
    return maxima_desc[min(k, len(maxima_desc) - 1)]


def bound_held_k(n, target):
    """Largest k whose one-sided 95% upper bound is at most target, or None."""
    k = None
    for j in range(n):
        if cp_upper(j, n) <= target:
            k = j
        else:
            break
    return k


def quantile(v, q):
    if not v:
        return None
    s = sorted(v)
    return s[min(len(s) - 1, int(q * len(s)))]


def above(values, c):
    """How many values exceed the cutoff c (0 when there is no cutoff)."""
    return 0 if c is None else sum(1 for v in values if v is not None and v > c)


def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}%"


def num(x, d=2):
    return "–" if x is None else f"{x:.{d}f}"


# ---------------------------------------------------------------- signals

def trailing(values, w):
    out = []
    for k in range(len(values)):
        made = [v for v in values[max(0, k + 1 - w):k + 1] if v is not None]
        out.append(sum(made) / len(made) if made else None)
    return out


def bounded(arrivals):
    """One inference in flight, one pending frame; a newer frame replaces the pending one (as src/live.rs)."""
    done = [None] * len(arrivals)
    free_at = -math.inf
    pending = None
    for k, a in enumerate(arrivals):
        if a is None:
            continue
        t, lat = a
        if pending is not None and free_at <= t:
            free_at += arrivals[pending][1]
            done[pending] = free_at
            pending = None
        if free_at <= t:
            free_at = t + lat
            done[k] = free_at
        else:
            pending = k
    if pending is not None:
        done[pending] = free_at + arrivals[pending][1]
    return done


# ---------------------------------------------------------------- loading

class Run:
    def __init__(self, path):
        self.path = path
        with open(os.path.join(path, "meta.json")) as f:
            self.meta = json.load(f)
        self.scale, self.bias = self.meta["logit_scale"], self.meta["logit_bias"]
        self.picked = self.meta["views"]
        self.windows = self.meta["windows"]
        self.looks_per_check = self.meta["schedule"]["looks"]
        sessions = self.meta["sessions"]
        plain = [i for i, s in enumerate(sessions) if ";" not in s]
        if len(plain) != 1:
            sys.exit(f"{path}: need exactly one session without events, found {len(plain)}")
        self.plain = plain[0]
        self.clips = {}
        with open(os.path.join(path, "clips.tsv")) as f:
            for r in csv.DictReader(f, delimiter="\t"):
                self.clips[int(r["clip"])] = r
        self.checks = {}
        self.rust = []  # (check key, k, rust prefix, rust trails, done_t, live prefix, live trails) for the agreement check
        with gzip.open(os.path.join(path, "looks.tsv.gz"), "rt") as f:
            rd = csv.reader(f, delimiter="\t")
            head = next(rd)
            col = {h: i for i, h in enumerate(head)}
            trail_cols = [col[f"trail{w}"] for w in self.windows]
            live_cols = [col[f"live_trail{w}"] for w in self.windows]
            for r in rd:
                key = (int(r[col["clip"]]), int(r[col["session"]]), int(r[col["check"]]))
                c = self.checks.get(key)
                if c is None:
                    c = self.checks[key] = {"kind": r[col["kind"]], "begin": float(r[col["begin"]]), "looks": [], "sources": []}
                gap = r[col["gap"]]
                t = float(r[col["t"]])
                source = int(r[col["source"]])
                c["sources"].append(source)
                if gap:
                    c["looks"].append((t, gap))
                    continue
                views = [float(x) for x in r[col["views"]].split(",")]
                lat = (float(r[col["prep_ms"]]) + float(r[col["infer_ms"]])) / 1000
                frame_t, pos = float(r[col["frame_t"]]), float(r[col["pos"]])
                c["looks"].append((t, views, lat, frame_t, pos, float(r[col["prep_ms"]]), float(r[col["infer_ms"]])))
                f_ = lambda i: float(r[i]) if r[i] else None
                self.rust.append((key, len(c["looks"]) - 1, f_(col["logit"]), f_(col["prefix"]), [f_(i) for i in trail_cols],
                                  f_(col["done_t"]), int(r[col["dropped"]]), f_(col["live_prefix"]), [f_(i) for i in live_cols]))

    def budget_positions(self, budget):
        idx = BUDGETS[budget]
        if not all(i in self.picked for i in idx):
            return None
        return [self.picked.index(i) for i in idx]

    def label(self, key):
        return int(self.clips[key[0]]["label"])

    def group(self, key):
        return self.clips[key[0]]["group"]


def made(look):
    return len(look) > 2


def complete(check):
    return all(made(l) for l in check["looks"])


def values(run, check, positions):
    out = []
    for l in check["looks"]:
        if made(l):
            v = l[1]
            out.append(run.scale * sum(v[p] for p in positions) / len(positions) + run.bias)
        else:
            out.append(None)
    return out


def scenario_latency(lat, scenario):
    if scenario == "measured":
        return lat
    if scenario.startswith("x"):
        return lat * float(scenario[1:])
    if scenario.endswith("s"):
        return float(scenario[:-1])
    raise ValueError(scenario)


def series(run, check, positions, window, scenario="ideal"):
    """(time, signal) at every look whose result is in, in order. window None = the prefix mean."""
    vals = values(run, check, positions)
    times = [l[0] for l in check["looks"]]
    if scenario == "ideal":
        avail, when = vals, times
    else:
        arrivals = [(l[0], scenario_latency(l[2], scenario)) if made(l) else None for l in check["looks"]]
        done = bounded(arrivals)
        avail = [v if d is not None else None for v, d in zip(vals, done)]
        when = done
    sig = trailing(avail, window or len(vals))
    return [(when[k], sig[k]) for k in range(len(vals)) if avail[k] is not None]


def peak(s):
    return max((v for _, v in s), default=None)


def first_cross(s, cut):
    if cut is None:
        return None
    for t, v in s:
        if v > cut:
            return t
    return None


# ---------------------------------------------------------------- report

def signal_names(windows, every):
    return [("prefix", None)] + [(f"trailing {w} ({w * every:g} s)", w) for w in windows]


def calibrate(auth_by_group, target):
    """Cutoffs at a false-alert target from group maxima: empirical and bound-held."""
    m = sorted(auth_by_group.values(), reverse=True)
    n = len(m)
    out = {"n": n}
    k = math.floor(target * n)
    c = cutoff_allowing(m, k)
    alerts = above(m, c)
    out["empirical"] = (c, alerts, cp_upper(alerts, n))
    kb = bound_held_k(n, target)
    if kb is None:
        out["held"] = None
    else:
        c2 = cutoff_allowing(m, kb)
        a2 = above(m, c2)
        out["held"] = (c2, a2, cp_upper(a2, n))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True, help="live-replay output: the calibration pool and generated clips")
    ap.add_argument("--transfer", help="live-replay output on authentic clips the cutoffs are not set on")
    ap.add_argument("--out", required=True, help="directory for report.md and summary.json")
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--busy", default="", help="a note on how busy the machine was while the replay ran")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    lines = []
    say = lines.append
    summary = {"exploratory": True, "data": "development clips only"}

    run = Run(a.run)
    sigs = signal_names(run.windows, run.meta["schedule"]["every"])
    say("# Live-check replay: exploratory, development clips only\n")
    say(f"Run `{a.run}`: {run.meta['clips']} clips, {run.meta['checks']} checks, {run.meta['looks']} looks; "
        f"model `{run.meta['weights']}` (SHA-256 {run.meta['weights_sha256'][:12]}…), device {run.meta['device']}, "
        f"{run.meta['threads']} decode threads, {run.meta['wall_s']:.0f} s wall, {run.meta['infer_s']:.0f} s in the network.")
    if a.busy:
        say(f"Machine while it ran: {a.busy}")
    say("")

    # ------------------------------------------------ harness checks
    say("## Harness checks (must pass before any number below is read)\n")
    fails = []
    stale, future = [], 0
    for key, c in run.checks.items():
        for l in c["looks"]:
            if made(l):
                if l[3] > l[4] + 1e-6:
                    future += 1
                stale.append(l[4] - l[3])
    say(f"1. Causality: {future} looks used a frame after the player's position (must be 0); a frame is at most "
        f"{num(max(stale, default=0), 3)} s older than its look (median {num(statistics.median(stale) if stale else None, 3)} s).")
    if future:
        fails.append("causality")
    over, late = 0, 0
    for i, r in run.clips.items():
        if int(r["requested"]) and int(r["converted"]) > int(r["requested"]):
            over += 1
        # Reading stops at the first frame after the last position: at most one frame interval past it.
        if r["last_read"] and float(r["last_read"]) > float(r["max_pos"]) + float(r["step"]) + 1e-3:
            late += 1
    say(f"2. Decode economy: {over} clips converted more frames than their looks asked for, and {late} read beyond "
        f"the first frame after the last position asked for (both must be 0). Frames read in all: "
        f"{sum(int(r['read']) for r in run.clips.values())}; converted: {sum(int(r['converted']) for r in run.clips.values())}.")
    if over or late:
        fails.append("decode economy")
    all_pos = list(range(len(run.picked)))
    worst = 0.0
    dropped_disagree = 0
    by_check = defaultdict(list)
    for row in run.rust:
        by_check[row[0]].append(row)
    for key, rows in by_check.items():
        c = run.checks[key]
        vals = values(run, c, all_pos)
        pre = trailing(vals, len(vals))
        trails = [trailing(vals, w) for w in run.windows]
        arrivals = [(l[0], l[2]) if made(l) else None for l in c["looks"]]
        done = bounded(arrivals)
        live = [v if d is not None else None for v, d in zip(vals, done)]
        lpre = trailing(live, len(vals))
        ltrails = [trailing(live, w) for w in run.windows]
        for (_, k, logit, rp, rt, rdone, rdrop, rlp, rlt) in rows:
            pairs = [(vals[k], logit), (pre[k], rp)] + [(trails[i][k], rt[i]) for i in range(len(run.windows))]
            if done[k] is not None:
                pairs += [(done[k], rdone), (lpre[k], rlp)] + [(ltrails[i][k], rlt[i]) for i in range(len(run.windows))]
            if (done[k] is None) != bool(rdrop):
                dropped_disagree += 1
            for x, y in pairs:
                if (x is None) != (y is None):
                    worst = math.inf
                elif x is not None:
                    worst = max(worst, abs(x - y))
    say(f"3. Agreement with the harness's columns: largest difference {num(worst, 5)} (must be at most 0.002: the "
        f"harness writes four decimals); {dropped_disagree} looks disagree on being dropped (must be 0).")
    if worst > 0.002 or dropped_disagree:
        fails.append("agreement")
    plain_clips = {k[0] for k in run.checks if k[1] == run.plain and run.checks[k]["kind"] == "start"}
    missing = [i for i in run.clips if i not in plain_clips]
    say(f"4. Accounting: {len(run.clips)} clips, {len(missing)} without a check (must be 0).")
    if missing:
        fails.append("accounting")
    say("")
    summary["harness_checks_failed"] = fails
    if fails:
        say(f"**Harness checks failed: {', '.join(fails)}. No result below may be read.**\n")

    # ------------------------------------------------ the primary checks
    primary = {k: c for k, c in run.checks.items() if k[1] == run.plain and c["kind"] == "start"}
    auth = {k: c for k, c in primary.items() if run.label(k) == 0}
    gen = {k: c for k, c in primary.items() if run.label(k) == 1}
    auth_c = {k: c for k, c in auth.items() if complete(c)}
    gen_c = {k: c for k, c in gen.items() if complete(c)}
    groups_c = {run.group(k) for k in auth_c}
    say("## Data\n")
    say(f"- Authentic checks (the calibration pool, one check from each clip's start): {len(auth)} in "
        f"{len({run.group(k) for k in auth})} groups; complete (all {run.looks_per_check} looks): {len(auth_c)} in **{len(groups_c)} independent groups**.")
    say(f"- Generated checks: {len(gen)}; complete: {len(gen_c)}. Clips too short for the whole check and decode "
        f"failures count as misses in 'recall, all'.")
    resolvable = len(groups_c) >= 2995
    say(f"- 0.1% per check: {'resolvable' if resolvable else '**not resolvable**'} with {len(groups_c)} independent "
        f"complete authentic checks (zero false alerts needs 2,995 for a 95% upper bound under 0.1%).\n")
    summary["authentic_groups_complete"] = len(groups_c)
    summary["generated_complete"] = len(gen_c)
    summary["generated_all"] = len(gen)

    # ------------------------------------------------ gaps
    say("## Gaps\n")
    say("| Collection | Label | Checks | Complete | Looks made | Clip ended | Decode failure | Dropped at measured latency |")
    say("|---|---|---|---|---|---|---|---|")
    rows = defaultdict(lambda: Counter())
    for k, c in primary.items():
        r = rows[(run.clips[k[0]]["dataset"], run.label(k))]
        r["checks"] += 1
        r["complete"] += complete(c)
        for l in c["looks"]:
            r["looks"] += 1
            r["made" if made(l) else l[1]] += 1
        arrivals = [(l[0], l[2]) if made(l) else None for l in c["looks"]]
        done = bounded(arrivals)
        r["dropped"] += sum(1 for l, d in zip(c["looks"], done) if made(l) and d is None)
    tot = Counter()
    for (ds, lab), r in sorted(rows.items()):
        tot.update(r)
        say(f"| {ds} | {'generated' if lab else 'authentic'} | {r['checks']} | {pct(r['complete'] / r['checks'])} | "
            f"{pct(r['made'] / r['looks'])} | {pct(r['ended'] / r['looks'])} | {pct(r['decode'] / r['looks'])} | "
            f"{pct(r['dropped'] / max(1, r['made']))} |")
    say(f"| **all** | | {tot['checks']} | {pct(tot['complete'] / tot['checks'])} | {pct(tot['made'] / tot['looks'])} | "
        f"{pct(tot['ended'] / tot['looks'])} | {pct(tot['decode'] / tot['looks'])} | {pct(tot['dropped'] / max(1, tot['made']))} |")
    say("\nDropped looks are counted among looks made; a check with dropped looks is still complete.\n")
    summary["gaps"] = {"checks": tot["checks"], "complete": tot["complete"], "looks": tot["looks"], "made": tot["made"],
                       "ended": tot["ended"], "decode": tot["decode"], "dropped_measured": tot["dropped"]}

    # ------------------------------------------------ latency
    prep = [l[5] for c in primary.values() for l in c["looks"] if made(l)]
    infer = [l[6] for c in primary.values() for l in c["looks"] if made(l)]
    total = [p + i for p, i in zip(prep, infer)]
    say("## Measured inference time per look\n")
    say(f"{len(total)} looks, {len(run.picked)} views each, device {run.meta['device']}. Preparing the views (decode "
        f"thread) and the network (alone, one look at a time):\n")
    say("| | median | p90 | p99 | max |")
    say("|---|---|---|---|---|")
    for name, v in (("views", prep), ("network", infer), ("total", total)):
        say(f"| {name} (ms) | {num(quantile(v, 0.5), 1)} | {num(quantile(v, 0.9), 1)} | {num(quantile(v, 0.99), 1)} | {num(max(v, default=None), 1)} |")
    say("")
    summary["latency_ms"] = {"median": quantile(total, 0.5), "p90": quantile(total, 0.9), "p99": quantile(total, 0.99), "max": max(total, default=None)}

    # ------------------------------------------------ main comparison
    def group_maxima(checks, positions, window, scenario="ideal"):
        g = {}
        for k, c in checks.items():
            m = peak(series(run, c, positions, window, scenario))
            if m is None:
                continue
            grp = run.group(k)
            g[grp] = m if grp not in g else max(g[grp], m)
        return g

    def gen_peaks(checks, positions, window, scenario="ideal"):
        return {k: series(run, c, positions, window, scenario) for k, c in checks.items()}

    say("## Prefix mean against trailing means (no latency: every look's result at its look time)\n")
    say("Cutoffs are set on the authentic group maxima. 'Empirical' allows floor(target x groups) groups above it; "
        "'bound-held' allows the most whose one-sided 95% upper bound stays at or under the target. Recall: "
        "complete generated checks, and all generated checks with short clips and decode failures as misses.\n")
    results = {}
    for budget in BUDGETS:
        pos = run.budget_positions(budget)
        if pos is None:
            continue
        say(f"### {budget} per look\n")
        say("| Signal | Target | Cutoff | False alerts (groups) | 95% upper | Recall, complete | Recall, all | First crossing: median (s) | p90 (s) | Bound-held cutoff | its false alerts | its recall, complete |")
        say("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for name, w in sigs:
            am = group_maxima(auth_c, pos, w)
            gs = gen_peaks(gen, pos, w)
            for target in TARGETS:
                cal = calibrate(am, target)
                c, k, ub = cal["empirical"]
                hits = {key: first_cross(s, c) for key, s in gs.items() if key in gen_c}
                found = [t for t in hits.values() if t is not None]
                rc = len(found) / max(1, len(gen_c))
                ra = len(found) / max(1, len(gen))
                held = cal["held"]
                if held:
                    hc, hk, hub = held
                    hr = sum(1 for key in gen_c if first_cross(gs[key], hc) is not None) / max(1, len(gen_c))
                    htxt = (num(hc), f"{hk}/{cal['n']} ({pct(hub, 2)})", pct(hr))
                else:
                    htxt = ("not resolvable", "–", "–")
                tcell = pct(target, 1) + ("" if target >= 0.01 or resolvable else " (not resolvable)")
                say(f"| {name} | {tcell} | {num(c)} | {k}/{cal['n']} ({pct(k / max(1, cal['n']), 2)}) | {pct(ub, 2)} | "
                    f"{pct(rc)} | {pct(ra)} | {num(statistics.median(found) if found else None)} | {num(quantile(found, 0.9))} | {htxt[0]} | {htxt[1]} | {htxt[2]} |")
                results[(budget, name, target)] = {"cutoff": c, "false_alerts": k, "groups": cal["n"], "upper95": ub,
                                                   "recall_complete": rc, "recall_all": ra,
                                                   "first_cross_median": statistics.median(found) if found else None,
                                                   "held": held}
        say("")
    summary["comparison"] = {f"{b}|{s}|{t}": v for (b, s, t), v in results.items()}

    # Time to first crossing, cumulative, at 6 views and 1%.
    pos6 = run.budget_positions("6 views")
    say("### How early the signal crosses (6 views, 1% cutoff, complete generated checks)\n")
    say("| Signal | by 1 s | by 2 s | by 4 s | by 8 s | never |")
    say("|---|---|---|---|---|---|")
    for name, w in sigs:
        c = results[("6 views", name, 0.01)]["cutoff"]
        ts = [first_cross(series(run, ch, pos6, w), c) for ch in gen_c.values()]
        n = max(1, len(ts))
        by = lambda x: sum(1 for t in ts if t is not None and t <= x) / n
        say(f"| {name} | {pct(by(1))} | {pct(by(2))} | {pct(by(4))} | {pct(by(8))} | {pct(sum(t is None for t in ts) / n)} |")
    say("")

    # ------------------------------------------------ paired bootstrap
    say("### Paired bootstrap: trailing minus prefix, recall on complete generated checks (6 views, no latency)\n")
    say(f"{a.draws} draws; authentic groups and generated groups resampled together, cutoffs refitted in every draw; seed {SEED}.\n")
    say("| Target | Signal | Recall difference | 95% interval | Reading |")
    say("|---|---|---|---|---|")
    rng = random.Random(SEED)
    auth_groups = sorted({run.group(k) for k in auth_c})
    gen_groups = defaultdict(list)
    for k in gen_c:
        gen_groups[run.group(k)].append(k)
    gen_group_list = sorted(gen_groups)
    maxima = {name: group_maxima(auth_c, pos6, w) for name, w in sigs}
    gpeak = {name: {k: peak(series(run, c, pos6, w)) for k, c in gen_c.items()} for name, w in sigs}
    boot = {}
    for target in TARGETS if auth_groups and gen_group_list else ():
        if target < 0.01 and not resolvable:
            say(f"| {pct(target, 1)} | all | – | – | not resolvable on these clips |")
            continue
        diffs = defaultdict(list)
        for _ in range(a.draws):
            ag = [auth_groups[rng.randrange(len(auth_groups))] for _ in auth_groups]
            gg = [gen_group_list[rng.randrange(len(gen_group_list))] for _ in gen_group_list]
            gkeys = [k for g in gg for k in gen_groups[g]]
            rec = {}
            for name, _ in sigs:
                m = sorted((maxima[name][g] for g in ag), reverse=True)
                c = cutoff_allowing(m, math.floor(target * len(m)))
                rec[name] = above((gpeak[name][k] for k in gkeys), c) / max(1, len(gkeys))
            for name, _ in sigs[1:]:
                diffs[name].append(rec[name] - rec["prefix"])
        for name, _ in sigs[1:]:
            d = sorted(diffs[name])
            point = results[("6 views", name, target)]["recall_complete"] - results[("6 views", "prefix", target)]["recall_complete"]
            lo, hi = d[int(0.025 * len(d))], d[int(0.975 * len(d)) - 1]
            reading = "trailing higher" if lo > 0 else ("prefix higher" if hi < 0 else "not shown")
            say(f"| {pct(target, 1)} | {name} | {100 * point:+.1f} pts | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {reading} |")
            boot[f"{name}|{target}"] = {"point": point, "lo": lo, "hi": hi, "reading": reading}
    say("")
    summary["bootstrap"] = boot

    # ------------------------------------------------ latency scenarios
    say("## The bounded-work rule (6 views)\n")
    say("One inference in flight and one pending frame; a newer frame replaces the pending one. 'measured' uses each "
        "look's own measured time; 'xN' multiplies it; 'N s' is a fixed time per look. Cutoffs are refitted at 1% "
        "on the authentic checks under each scenario; 'at the no-latency cutoff' keeps the cutoff of the table above.\n")
    say("| Signal | Latency | Looks dropped | Cutoff (1%) | Recall, complete | False alerts at the no-latency cutoff | Recall at the no-latency cutoff | First alert: median (s) |")
    say("|---|---|---|---|---|---|---|---|")
    scen_rows = {}
    for name, w in sigs:
        c0 = results[("6 views", name, 0.01)]["cutoff"]
        for sc in ["ideal", "measured", "x2", "x4", "x8", "0.25s", "0.5s", "1s", "2s"]:
            am = group_maxima(auth_c, pos6, w, sc)
            cal = calibrate(am, 0.01)
            c, k, ub = cal["empirical"]
            gs = {key: series(run, ch, pos6, w, sc) for key, ch in gen_c.items()}
            found = [first_cross(s, c) for s in gs.values()]
            rc = sum(t is not None for t in found) / max(1, len(gs))
            fa0 = above(am.values(), c0)
            r0 = sum(1 for s in gs.values() if first_cross(s, c0) is not None) / max(1, len(gs))
            if sc == "ideal":
                drop = 0.0
            else:
                tot_m, tot_d = 0, 0
                for ch in list(auth_c.values()) + list(gen_c.values()):
                    arr = [(l[0], scenario_latency(l[2], sc)) if made(l) else None for l in ch["looks"]]
                    dn = bounded(arr)
                    tot_m += sum(x is not None for x in arr)
                    tot_d += sum(1 for x, d in zip(arr, dn) if x is not None and d is None)
                drop = tot_d / max(1, tot_m)
            ft = [t for t in found if t is not None]
            say(f"| {name} | {'none' if sc == 'ideal' else sc} | {pct(drop)} | {num(c)} | {pct(rc)} | {fa0}/{len(am)} ({pct(fa0 / max(1, len(am)), 2)}) | {pct(r0)} | {num(statistics.median(ft) if ft else None)} |")
            scen_rows[f"{name}|{sc}"] = {"dropped": drop, "cutoff": c, "recall_complete": rc, "false_alerts_at_ideal_cutoff": fa0, "recall_at_ideal_cutoff": r0}
    say("")
    summary["latency_scenarios"] = scen_rows

    # ------------------------------------------------ per source and generator
    say("## Where the false alerts and misses are (6 views, 1% cutoff, no latency)\n")
    say("| Collection | Complete authentic groups | " + " | ".join(f"{n}: false alerts" for n, _ in sigs) + " |")
    say("|---|---|" + "---|" * len(sigs))
    per = defaultdict(set)
    for k in auth_c:
        per[run.clips[k[0]]["dataset"]].add(run.group(k))
    for ds, grps in sorted(per.items()):
        cells = []
        for name, _ in sigs:
            c = results[("6 views", name, 0.01)]["cutoff"]
            cells.append(str(above((maxima[name][g] for g in grps), c)))
        say(f"| {ds} | {len(grps)} | " + " | ".join(cells) + " |")
    say("")
    say("| Generator | Checks | Complete | " + " | ".join(f"{n}: recall, complete" for n, _ in sigs) + " |")
    say("|---|---|---|" + "---|" * len(sigs))
    per_g = defaultdict(list)
    for k in gen:
        per_g[run.clips[k[0]]["dataset"] + "/" + run.clips[k[0]]["generator"]].append(k)
    for g, keys in sorted(per_g.items()):
        cks = [k for k in keys if k in gen_c]
        cells = []
        for name, _ in sigs:
            c = results[("6 views", name, 0.01)]["cutoff"]
            cells.append(pct(above((gpeak[name][k] for k in cks), c) / len(cks)) if cks else "–")
        say(f"| {g} | {len(keys)} | {len(cks)} | " + " | ".join(cells) + " |")
    say("")

    # ------------------------------------------------ partial checks
    say("## If partial checks could alert (secondary rule)\n")
    say("Every check alerts on any look it made, complete or not; cutoffs refitted on all authentic checks.\n")
    say("| Signal | Authentic groups | Cutoff (1%) | False alerts | Recall, all generated | Short generated clips that cross |")
    say("|---|---|---|---|---|---|")
    for name, w in sigs:
        am = group_maxima(auth, pos6, w)
        cal = calibrate(am, 0.01)
        c, k, ub = cal["empirical"]
        gs = {key: series(run, ch, pos6, w) for key, ch in gen.items()}
        hit = {key: first_cross(s, c) is not None for key, s in gs.items()}
        short = [key for key in gen if key not in gen_c]
        say(f"| {name} | {cal['n']} | {num(c)} | {k} ({pct(k / max(1, cal['n']), 2)}, upper {pct(ub, 2)}) | "
            f"{pct(sum(hit.values()) / max(1, len(hit)))} | {pct(sum(hit[x] for x in short) / max(1, len(short)))} of {len(short)} |")
    say("")

    # ------------------------------------------------ split halves
    say("## Does the cutoff hold on authentic checks it was not set on? (6 views, 1%)\n")
    half = lambda g: int(hashlib.sha256(g.encode()).hexdigest(), 16) % 2
    say("| Signal | Set on | Checked on | Cutoff | False alerts | Rate | 95% upper |")
    say("|---|---|---|---|---|---|---|")
    for name, w in sigs:
        m = maxima[name]
        for fit in (0, 1):
            a_ = {g: v for g, v in m.items() if half(g) == fit}
            b_ = {g: v for g, v in m.items() if half(g) != fit}
            c = calibrate(a_, 0.01)["empirical"][0]
            k = above(b_.values(), c)
            say(f"| {name} | half {'AB'[fit]} ({len(a_)}) | half {'BA'[fit]} ({len(b_)}) | {num(c)} | {k} | {pct(k / max(1, len(b_)), 2)} | {pct(cp_upper(k, len(b_)), 2)} |")
    if a.transfer:
        tr = Run(a.transfer)
        tprim = {k: c for k, c in tr.checks.items() if k[1] == tr.plain and c["kind"] == "start" and tr.label(k) == 0 and complete(c)}
        say("")
        say(f"GenVideo-Val authentic clips (MSR-VTT, not in the calibration pool; {len(tprim)} complete checks; MSR-VTT "
            "clips cannot be grouped by source video here, so each clip counts as independent and the bound is optimistic):\n")
        say("| Signal | Cutoff from the pool (1%) | False alerts | Rate | 95% upper | Cutoff (0.1%) | False alerts | Rate | 95% upper |")
        say("|---|---|---|---|---|---|---|---|---|")
        tpos = tr.budget_positions("6 views")
        summary["transfer"] = {}
        for name, w in sigs:
            tm = {}
            for k, c in tprim.items():
                v = peak(series(tr, c, tpos, w))
                g = tr.group(k)
                if v is not None:
                    tm[g] = v if g not in tm else max(tm[g], v)
            cells = []
            for target in TARGETS:
                c = results[("6 views", name, target)]["cutoff"]
                k = above(tm.values(), c)
                cells += [num(c), f"{k}/{len(tm)}", pct(k / max(1, len(tm)), 2), pct(cp_upper(k, len(tm)), 2)]
                summary["transfer"][f"{name}|{target}"] = {"false_alerts": k, "n": len(tm), "upper95": cp_upper(k, len(tm))}
            say(f"| {name} | " + " | ".join(cells) + " |")
    say("")

    # ------------------------------------------------ resets
    say("## Resets (6 views, 1% cutoff of the table above, no latency)\n")
    sess = run.meta["sessions"]
    for si, s in enumerate(sess):
        if si == run.plain:
            continue
        checks = {k: c for k, c in run.checks.items() if k[1] == si}
        if not checks:
            continue
        say(f"Session `{s}`:\n")
        say("| Check | Clip on screen at its start | Checks | Complete | " + " | ".join(f"{n}: alerts" for n, _ in sigs) + " |")
        say("|---|---|---|---|" + "---|" * len(sigs))
        cells_by = defaultdict(lambda: defaultdict(list))
        for k, c in checks.items():
            first_source = c["sources"][0]
            lab = int(run.clips[first_source]["label"])
            last_lab = int(run.clips[c["sources"][-1]]["label"])
            desc = ("authentic" if lab == 0 else "generated") + ("" if last_lab == lab else (" then authentic" if last_lab == 0 else " then generated"))
            cells_by[(c["kind"], desc)]["checks"].append(k)
        for (kind, desc), d in sorted(cells_by.items()):
            ks = d["checks"]
            comp = [k for k in ks if complete(checks[k])]
            cells = []
            for name, w in sigs:
                c = results[("6 views", name, 0.01)]["cutoff"]
                cells.append(pct(sum(1 for k in comp if first_cross(series(run, checks[k], pos6, w), c) is not None) / len(comp)) if comp else "–")
            say(f"| {kind} | {desc} | {len(ks)} | {len(comp)} | " + " | ".join(cells) + " |")
        say("")
        # Carry-over: alerts after the change, on the clip shown after it.
        switches = [float(e.split("@", 1)[1]) for e in s.split(";")[1:] if e.startswith("switch@")]
        if len(switches) == 1:
            at = switches[0]
            if True:
                say(f"After the change of source at {at:g} s, looks on the second clip only (complete checks):\n")
                say("| Change | Signal | Reset: alerts on the new clip | Carried over: alerts after the change | Reset: median first alert after the change (s) | Carried: median (s) |")
                say("|---|---|---|---|---|---|")
                for name, w in sigs:
                    c = results[("6 views", name, 0.01)]["cutoff"]
                    for from_lab in (0, 1):
                        reset_t, carry_t, n_r, n_c = [], [], 0, 0
                        for k, ch in checks.items():
                            if int(run.clips[k[0]]["label"]) != from_lab or not complete(ch):
                                continue
                            if ch["kind"] == "switch":
                                n_r += 1
                                t = first_cross(series(run, ch, pos6, w), c)
                                if t is not None:
                                    reset_t.append(t)
                            elif ch["kind"] == "carry":
                                n_c += 1
                                after = [(t, v) for t, v in series(run, ch, pos6, w) if t > at]
                                t = first_cross(after, c)
                                if t is not None:
                                    carry_t.append(t - at)
                        change = "authentic to generated" if from_lab == 0 else "generated to authentic"
                        say(f"| {change} | {name} | {len(reset_t)}/{n_r} | {len(carry_t)}/{n_c} | "
                            f"{num(statistics.median(reset_t) if reset_t else None)} | {num(statistics.median(carry_t) if carry_t else None)} |")
                say("\nFrom authentic to generated, alerts are wanted; from generated to authentic, every alert after the change "
                    "is a false alert on the authentic clip.\n")

    with open(os.path.join(a.out, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)
    print("\n".join(lines))
    try:
        sys.path.insert(0, os.environ["DARKROOM_LIB"])
        from darkroom import track  # noqa: E402
        r1 = results.get(("6 views", "prefix", 0.01))
        if r1:
            track.summary(**{"harness checks": "pass" if not fails else "FAIL: " + ", ".join(fails),
                             "authentic groups (complete)": len(groups_c),
                             "prefix recall at 1% (complete)": round(100 * r1["recall_complete"], 1)})
    except Exception:
        pass
    if fails:
        sys.exit(2)


if __name__ == "__main__":
    main()
