"""Replay the one-view gate on the committed historical WS3 scores."""
import json
from pathlib import Path
import runpy
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/results/policy-comparison-frozen"
policy = runpy.run_path(str(ROOT / "scripts/compare-policies.py"))


def summary(rows):
    tp = sum(label and flagged for label, flagged, _ in rows)
    fp = sum(not label and flagged for label, flagged, _ in rows)
    fn = sum(label and not flagged for label, flagged, _ in rows)
    tn = len(rows) - tp - fp - fn
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=tp / (tp + fp),
                recall=tp / (tp + fn), calls=sum(routed for _, _, routed in rows))


def main():
    # This exact calibration belongs to the scores at 864ce982.
    # The current sidecar belongs to a later model.
    with tempfile.TemporaryDirectory() as folder:
        spec = Path(folder) / "historical.json"
        spec.write_text(json.dumps(dict(logit_scale=0.66400504, logit_bias=-1.1236415)))
        items, missing = policy["load_score_files"]([
            f"first={ARCHIVE}/test.tintype.tsv.gz@spec={spec}",
            f"second={ARCHIVE}/test.commfor.tsv.gz@logits",
            f"recorded={ARCHIVE}/two-stage.test.tintype-second.tsv.gz@prob",
        ])
    if missing or len(items) != 19326:
        raise ValueError(f"Unexpected cohort: {len(items)} shared rows, unmatched {missing}")
    blend = policy["Policy"]("historical", "first", "second", gate=(-7., 0.5, False), weight=0.5)
    base, candidate = [], []
    flips = {"ai_to_real": 0, "real_to_ai": 0}
    for item in items:
        routed = blend.routed(item)
        flag = blend.score(item) > 0
        if flag != (item["z"]["recorded"] > 0):
            raise ValueError(f"Historical control failed at {item['key']}")
        skip = routed and len(item["views"]["first"]) == 1
        new_flag = item["z"]["first"] > 0 if skip else flag
        base.append((item["label"], flag, routed))
        candidate.append((item["label"], new_flag, routed and not skip))
        if flag != new_flag:
            flips["ai_to_real" if flag else "real_to_ai"] += 1
    a, b = summary(base), summary(candidate)
    savings = 1 - b["calls"] / a["calls"]
    advance = (savings >= 0.10 and b["recall"] >= a["recall"] - 0.0025
               and b["precision"] >= a["precision"] - 0.001)
    print(json.dumps(dict(control=a, candidate=b, verdict_flips=flips,
                          fraction_of_calls_saved=savings, advance=advance), indent=2))


if __name__ == "__main__":
    main()
