#!/usr/bin/env python3
"""Write a training manifest for a synced copy of the contributions store
(docs/CONTRIBUTIONS.md): one row per contributed crop whose contributor said
what it is and how they know.

    scripts/contributions-manifest.py /Volumes/veracity-data/contributions

writes `manifest.tsv` in that directory with the usual four columns
(`path  label  generator  dataset`, label 1 = AI-generated; docs/DATA.md).

Which crops get a row:

  label ai      -> 1, generator `contributed:<tool>` (`contributed:unknown`
                   when the contributor named none)
  label real    -> 0, generator `real:contributed`
  edited, unsure, or no answer -> no row. A partly edited photo is not a
                   training item of either class (docs/DATA.md, partial-edit
                   stores); --edited lists them in `edited.tsv` instead.

Only answers the contributor could know count: basis `own` (they made or
took it) or `source` (its source says so). `--basis own` keeps only the
first; a guess never gets a row. The detector's own verdict is never used
as a label.

Run it on a fresh sync (see docs/CONTRIBUTIONS.md): a crop its contributor
removed, or one past its 24 months, must be gone from the copy before
anything is trained on it.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ID = re.compile(r"^\d{8}-[0-9a-f]{32}$")
SLUG = re.compile(r"[^a-z0-9.+-]+")


def rows(store: Path, bases: set):
    for record_path in sorted(store.glob("[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]/*.json")):
        if record_path.name.endswith(".feedback.json") or not ID.match(record_path.stem):
            continue
        crop = record_path.with_suffix(".png")
        feedback_path = record_path.with_name(record_path.stem + ".feedback.json")
        if not crop.exists() or not feedback_path.exists():
            continue
        feedback = json.loads(feedback_path.read_text())
        label, basis = feedback.get("label"), feedback.get("basis")
        if basis not in bases:
            continue
        tool = feedback.get("generator") or "unknown"
        if tool == "other":
            tool = SLUG.sub("-", (feedback.get("generator_name") or "").lower()).strip("-") or "other"
        yield crop.relative_to(store).as_posix(), label, tool


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("store", type=Path, help="a synced copy of the contributions directory")
    parser.add_argument("--basis", default="own,source", help="answers to accept, by how the contributor knows (default: own,source)")
    parser.add_argument("--edited", action="store_true", help="also write edited.tsv, the crops said to be real photos edited with AI")
    args = parser.parse_args()
    bases = set(args.basis.split(",")) - {"guess", ""}
    if not bases <= {"own", "source"}:
        parser.error("--basis takes own, source, or both; a guess is never a label")
    manifest, edited, counts = [], [], {"ai": 0, "real": 0, "edited": 0}
    for path, label, tool in rows(args.store, bases):
        if label == "ai":
            manifest.append(f"{path}\t1\tcontributed:{tool}\tcontributed")
        elif label == "real":
            manifest.append(f"{path}\t0\treal:contributed\tcontributed")
        elif label == "edited":
            edited.append(f"{path}\tcontributed:{tool}")
        else:
            continue
        counts[label] += 1
    (args.store / "manifest.tsv").write_text("".join(row + "\n" for row in manifest))
    if args.edited:
        (args.store / "edited.tsv").write_text("".join(row + "\n" for row in edited))
    print(f"{counts['ai']} AI-generated, {counts['real']} real, {counts['edited']} edited (not in the manifest)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
