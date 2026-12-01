#!/usr/bin/env python3
"""PROTOCOL.md gates 2-3 from run_gates.sh's output folder."""
import gzip, json, os, sys
from pathlib import Path

SCRATCH = Path("/Users/aaron/Code/veracity-scratch")
T2 = 0.9899039268493652
V060_OPEN = Path("/Users/aaron/.codex/worktrees/afe8/veracity/docs/results/detector-kpis/tpb-strict-claim/scores/v060-open.jsonl.gz")
LABELS = SCRATCH / "wt-pr55/docs/results/batch9-gpttrace/scores.tsv.gz"


def rows(lines):
    out = {}
    for l in lines:
        if l.startswith("{"):
            j = json.loads(l)
            out[os.path.realpath(j["path"])] = j
    return out


o = Path(sys.argv[1])
a, b = (o / "sample-A.jsonl").read_bytes(), (o / "sample-B.jsonl").read_bytes()
n2 = a.count(b"\n")
print(f"gate 2: speed sample rows main {n2}, branch {b.count(chr(10).encode())}; byte-identical: {a == b}")
print("  times (one round each, reported only): " + " | ".join((o / "sample-times.txt").read_text().split("\n")).strip(" |"))
ref = rows(gzip.open(V060_OPEN, "rt"))
got = rows(open(o / "open-precise.jsonl"))
label = {}
for l in gzip.open(LABELS, "rt"):
    f = l.rstrip("\n").split("\t")
    if f[0] != "path":
        label[os.path.realpath(SCRATCH / f[0])] = f[1]
missing = [k for k in label if k not in got]
score_diff = verdict_wrong = profile_wrong = cutoff_wrong = 0
real_flagged = real_n = 0
for k, j in got.items():
    r = ref.get(k)
    if r is None or "score" not in j:
        continue
    score_diff += j["score"] != r["score"]
    want = "ai-generated" if j["score"] > T2 else "likely-real"
    verdict_wrong += j["verdict"] != want
    profile_wrong += j.get("profile") != "precise"
    cutoff_wrong += j.get("cutoff") != T2
    if label.get(k) == "0":
        real_n += 1
        real_flagged += j["verdict"] == "ai-generated"
print(f"gate 3: open split files {len(label)}, rows {len(got)}, missing {len(missing)}, unscored {sum('score' not in j for j in got.values())}")
print(f"  score differs from v0.6.0's committed open-split score: {score_diff}")
print(f"  verdict differs from (score > t2): {verdict_wrong}; profile not 'precise': {profile_wrong}; cutoff not t2: {cutoff_wrong}")
print(f"  real files flagged: {real_flagged} of {real_n} (t2.json: 45 of 11486)")
ok2 = a == b and n2 == 2000
ok3 = not missing and score_diff == 0 and verdict_wrong == 0 and profile_wrong == 0 and cutoff_wrong == 0 and real_flagged == 45 and real_n == 11486
print(f"gate 2: {'PASS' if ok2 else 'FAIL'}; gate 3: {'PASS' if ok3 else 'FAIL'}")
