"""Check one complete registered M6 block. Never reads per-image data.

Example: python3 -BI review.py fast leaderboard-nine/fast.tsv
Use --release DEST on a private log to produce the aggregate table. The
busy column is replaced by a count. This command refuses to overwrite it.
"""
import argparse
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import re
from statistics import median

ORDERS = {
    "memory": "tintype gpttrace commfor swinv2 bsf npr dffreq freqnet resnet50",
    "fast": "tintype detectra univfd rine fatformer clip raiw",
    "slow": "tintype smaug spai dmimage",
    "jura": "tintype jura-trace",
    "simlbr": "tintype simlbr",
}
DEVICE = {"detectra": "coreml", "raiw": "cpu", "jura-trace": "app"}
HISTORIC = {"bsf": 1984, "dffreq": 1984, "freqnet": 1984, "resnet50": 1999, "npr": 1999}
MEMORY = "round detector rows peak_mb load1 gpu_before".split()
TIMING = "round detector device seconds ms_per_image rows errors peak_mb load1 gpu_before".split()
ORIGINAL = Decimal("1.667")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def decimal(value, places, zero=False):
    require(re.fullmatch(r"(?:0|[1-9][0-9]*)\.[0-9]{%s}" % places, value), "Malformed decimal")
    x = Decimal(value)
    require(zero or x > 0, "Nonpositive measurement")
    return x


def integer(value, limit):
    require(re.fullmatch(r"0|[1-9][0-9]*", value), "Malformed count")
    x = int(value)
    require(x <= limit, "Count out of bounds")
    return x


def rotation(block):
    names = ORDERS[block].split()
    step = max(1, len(names) // 3)
    return [(r + 1, k) for r in range(3) for k in names[(step*r) % len(names):] + names[:(step*r) % len(names)]]


def table(block, raw):
    ram = block == "memory"
    source = csv.DictReader(io.StringIO(raw), delimiter="\t", strict=True)
    headers = MEMORY if ram else TIMING + ["busy_count"]
    private = not ram and source.fieldnames == TIMING + ["busy"]
    require(private or source.fieldnames == headers, "Unexpected header")
    rows = list(source)
    order = rotation(block)
    require(len(rows) == len(order), "Incomplete study or extra pass")
    for row, (r, k) in zip(rows, order):
        require(None not in row and None not in row.values(), "Irregular record")
        require((row["round"], row["detector"]) == (str(r), k), "Incorrect rotation")
        require(row["rows"] == str(HISTORIC.get(k, 2000) if ram else 2000), "Unexpected coverage")
        decimal(row["load1"], 2, True)
        integer(row["gpu_before"], 29)
        if k == "jura-trace":
            require(row["peak_mb"] == "", "Jura runs multiple services")
        else:
            decimal(row["peak_mb"], 1)
        if ram:
            continue
        require(row["device"] == DEVICE.get(k, "gpu"), "Wrong device")
        integer(row["errors"], 0 if k in ("tintype", "simlbr") else 1999)
        seconds = decimal(row["seconds"], 2)
        ms = decimal(row["ms_per_image"], 3)
        # A 0.005 second rounding error plus 2,000 times 0.0005 ms.
        require(abs(seconds - 2 * ms) <= Decimal("0.006"), "Wall time and ms disagree")
        if private:
            field = row.pop("busy")
            require(field and "\n" not in field and "\r" not in field, "Bad busy field")
            row["busy_count"] = str(0 if field == "-" else len(field.split(";")))
        integer(row["busy_count"], 1000000)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=headers, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return rows, out.getvalue()


def verdict(control, other):
    if max(control) < min(other):
        return "Tintype faster"
    if max(other) < min(control):
        return "Other faster"
    return "Overlap"


def summary(block, raw):
    rows, aggregate = table(block, raw)
    scores = {}
    for k in ORDERS[block].split():
        passes = [row for row in rows if row["detector"] == k]
        good = {int(row["rows"]) - int(row.get("errors", 0)) for row in passes}
        require(len(good) == 1, "Coverage differs between rounds")
        score = scores[k] = {"scored": good.pop()}
        if k != "jura-trace":
            score["peakMB"] = float(max(Decimal(row["peak_mb"]) for row in passes))
        if block != "memory":
            score["device"] = "gpu+cpu" if k == "dmimage" else DEVICE.get(k, "gpu")
            score["ms"] = [float(row["ms_per_image"]) for row in passes]
    result = {"scores": scores}
    if block != "memory":
        control = scores["tintype"]["ms"]
        diff = Decimal(str(median(control))) / ORIGINAL - 1
        result["control"] = {"median": median(control), "drift_pct": round(float(diff * 100), 3),
                             "note": abs(diff) > Decimal("0.10")}
        result["comparisons"] = {k: verdict(control, s["ms"]) for k, s in scores.items() if k != "tintype"}
    return result, aggregate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("block", choices=ORDERS)
    parser.add_argument("tsv", type=Path)
    parser.add_argument("--release", type=Path)
    args = parser.parse_args()
    result, aggregate = summary(args.block, args.tsv.read_text(encoding="utf-8"))
    require((result, aggregate) == summary(args.block, aggregate), "Export disagreement")
    if args.release:
        with args.release.open("x", encoding="utf-8", newline="") as handle:
            handle.write(aggregate)
    print(json.dumps(result, indent=2, allow_nan=False))
