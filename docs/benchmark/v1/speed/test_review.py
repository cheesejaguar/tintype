"""Public evidence and synthetic aggregate checks. Run with python3 -BI test_review.py."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review


def synthetic(block):
    out = io.StringIO()
    tsv = csv.writer(out, delimiter="\t", lineterminator="\n")
    ram = block == "memory"
    tsv.writerow(review.MEMORY if ram else review.TIMING + ["busy"])
    for r, k in review.rotation(block):
        peak = "" if k == "jura-trace" else f"{200+r}.5"
        if ram:
            tsv.writerow([r, k, review.HISTORIC.get(k, 2000), peak, "0.40", 0])
        else:
            device = review.DEVICE.get(k, "gpu")
            sec = 2 * (r if k == "tintype" else r+3)
            tsv.writerow([r, k, device, f"{sec}.00", f"{sec/2:.3f}", 2000,
                          int(k == "jura-trace"), peak, "1.22", 8, "private:21;private:22"])
    return out.getvalue()


class Check(unittest.TestCase):
    def test_fixed_orders(self):
        self.assertEqual([k for r, k in review.rotation("fast") if r == 3],
                         ["fatformer", "clip", "raiw", "tintype", "detectra", "univfd", "rine"])
        self.assertEqual([k for r, k in review.rotation("slow") if r == 2],
                         ["smaug", "spai", "dmimage", "tintype"])
        self.assertEqual([k for _, k in review.rotation("jura")],
                         ["tintype", "jura-trace", "jura-trace", "tintype", "tintype", "jura-trace"])

    def test_roundtrip_and_redaction(self):
        for block in review.ORDERS:
            with self.subTest(block=block):
                result, public = review.summary(block, synthetic(block))
                self.assertEqual((result, public), review.summary(block, public))
                self.assertNotIn("private", public)
                self.assertEqual(result["scores"]["tintype"]["peakMB"], 203.5)
                if block != "memory":
                    self.assertTrue(result["control"]["note"])
                    self.assertEqual(set(result["comparisons"].values()), {"Tintype faster"})
                    self.assertEqual(result["scores"]["tintype"]["ms"], [1., 2., 3.])
                    self.assertTrue(public.endswith("\t2\n"))

    def test_missing_and_coverage(self):
        result, _ = review.summary("memory", synthetic("memory"))
        self.assertEqual(result["scores"]["freqnet"], {"peakMB": 203.5, "scored": 1984})
        result, _ = review.summary("jura", synthetic("jura"))
        self.assertEqual(result["scores"]["jura-trace"],
                         {"device": "app", "ms": [4., 5., 6.], "scored": 1999})
        result, _ = review.summary("slow", synthetic("slow"))
        self.assertEqual(result["scores"]["dmimage"]["device"], "gpu+cpu")

    def test_strength(self):
        self.assertEqual(review.verdict([1, 2, 3], [3, 4, 5]), "Overlap")
        self.assertEqual(review.verdict([1, 2, 5], [3, 4, 6]), "Overlap")
        self.assertEqual(review.verdict([4, 5, 6], [1, 2, 3]), "Other faster")

    def test_rejects_bad_records(self):
        raw = synthetic("fast")
        for a, b in [("1\ttintype", "2\ttintype"), ("1.000", "1.023"),
                     ("2000", "1999"), ("2000\t0", "2000\t1"), ("coreml", "gpu"),
                     ("201.5", "NaN"), ("201.5", "0.0"), ("1.22", "-1.23"),
                     ("\t8\t", "\t30\t"), ("1.000", "1.000\nx"), ("201.5", "201.5\tsecret")]:
            with self.subTest(case=(a, b)), self.assertRaises(ValueError):
                review.summary("fast", raw.replace(a, b, 1))
        for bad in (raw.splitlines(keepends=True)[:-1], raw.splitlines(keepends=True)*2):
            with self.assertRaises(ValueError):
                review.summary("fast", "".join(bad))
        with self.assertRaises(ValueError):
            review.summary("memory", synthetic("memory").replace("1984", "2000", 1))
        with self.assertRaises(ValueError):
            review.summary("jura", synthetic("jura").replace("\t1\t\t", "\t1\t3.4\t", 1))
        with self.assertRaises(ValueError):
            review.summary("jura", synthetic("jura").replace("2000\t1", "2000\t0", 1))


class Published(unittest.TestCase):
    """Only the canonical public exports can back a speed table row."""

    def test_speed_sources(self):
        here = Path(__file__).resolve().parent
        root = here.parents[3]
        data = json.loads((root / "site/leaderboard.json").read_text(encoding="utf-8"))
        speed = data["speed"]
        url = "https://github.com/cheesejaguar/tintype/blob/main/docs/benchmark/v1/speed/"
        self.assertEqual(speed["sample"], 2000)
        originals, *new = speed["runs"]
        legacy = {
            "Tintype main (v0.6.0 default)": "tintype", "GPTTrace flag-pec-v3": "gpttrace",
            "Community Forensics 384": "commfor", "SwinV2 detector": "swinv2",
            "BSF": "bsf", "NPR": "npr", "DFFreq": "dffreq", "FreqNet": "freqnet",
            "ResNet-50 baseline (AIGIBench)": "resnet50",
        }
        self.assertEqual(originals["source"], url + "more-detectors/RESULT.md")
        with (here / "more-detectors/speed.tsv").open(encoding="utf-8", newline="") as handle:
            records = list(csv.DictReader(handle, delimiter="\t"))
        initial = {}
        for row, (r, k) in zip(records, review.rotation("memory"), strict=True):
            self.assertEqual((int(row["round"]), legacy[row["detector"]]), (r, k))
            count = int(re.search(r"(?:rows|scored) (\d+)", row["output"])[1])
            values = initial.setdefault(k, {"ms": [], "scored": count, "device": "gpu"})
            self.assertEqual(count, values["scored"])
            values["ms"].append(float(row["ms_per_image"]))
        sources = {}
        other = {}
        for block, folder in (("memory", "memory"), ("fast", "leaderboard-nine"),
                              ("slow", "leaderboard-nine"), ("jura", "jura-trace"),
                              ("simlbr", "simlbr")):
            table = here / folder / (block + ".tsv")
            if block == "jura":
                self.assertFalse(table.exists(), "The interrupted comparison has no complete table")
                folder += "/retry"
                table = here / folder / "matched.tsv"
                self.assertTrue(table.is_file())
            if block == "simlbr" and (table.parent / "isolated.tsv").exists():
                self.assertEqual(hashlib.sha256(table.read_bytes()).hexdigest(),
                                 "dcfecab5fd3a38ec33984f13ac8dd00d7d9bbddbe0da329d2a1af138196c61c8")
                self.assertIn(table.name, (table.parent / "RESULT.md").read_text(encoding="utf-8"))
                table = table.parent / "isolated.tsv"
            if not table.exists():
                continue
            raw = table.read_bytes().decode("utf-8")
            result, canonical = review.summary(block, raw)
            self.assertEqual(raw, canonical)
            report = here / folder / "RESULT.md"
            self.assertIn(table.name, report.read_text(encoding="utf-8"))
            link = url + folder + "/RESULT.md"
            scores = result["scores"]
            if block == "memory":
                self.assertEqual(originals["memorySource"], link)
                self.assertEqual(set(scores), set(initial))
                for k, v in scores.items():
                    self.assertEqual(v["scored"], initial[k]["scored"])
                    initial[k]["peakMB"] = v["peakMB"]
                continue
            if result["control"]["note"]:
                self.assertIn(f'{result["control"]["median"]:.3f}', speed["note"])
            for k, v in scores.items():
                if k != "tintype":
                    self.assertNotIn(k, other)
                    other[k], sources[k] = v, link
        self.assertEqual("memorySource" in originals, "peakMB" in initial["tintype"])
        self.assertEqual(initial, originals["scores"])
        published = {}
        for run in new:
            self.assertTrue(run["scores"])
            for k, v in run["scores"].items():
                self.assertNotIn(k, published)
                self.assertEqual(sources[k], run["source"])
                published[k] = v
        self.assertEqual(other, published)


if __name__ == "__main__":
    unittest.main()
