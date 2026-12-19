"""Run with python3 scripts/benchmark/test_leaderboard.py using public aggregates only."""

import csv
import json
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from leaderboard import render


class Results(HTMLParser):
    """Read rendered cells by cohort and detector without relying on styling."""

    def __init__(self, html):
        super().__init__()
        self.section = self.row = self.cell = None
        self.rows = {}
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "section":
            self.section = dict(attrs).get("id")
        elif tag == "tr" and "data-id" in dict(attrs):
            key = (self.section, dict(attrs)["data-id"])
            self.rows[key] = self.row = []
        elif self.row is not None and tag in ("td", "th"):
            self.cell = []

    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tr":
            self.row = None
        elif tag == "section":
            self.section = None


class LeaderboardTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "site/leaderboard.json").read_text(encoding="utf-8"))
        self.cohorts = {entry["id"]: entry for entry in self.data["cohorts"]}
        self.open_run = self.cohorts["open"]["runs"][0]

    def test_v1_metrics(self):
        rows = Results(render(self.data)).rows
        for detector, opened, blind in (
            ("tintype", "96.08%", "95.92%"),
            ("commfor", "89.33%", "89.29%"),
            ("gpttrace", "84.79%", "85.38%"),
            ("swinv2", "61.72%", "62.98%"),
        ):
            with self.subTest(detector=detector):
                self.assertEqual(rows["open", detector][2], opened)
                self.assertEqual(rows["blind", detector][2], blind)
        self.assertEqual(rows["open", "tintype"][3:],
                         ["98.95%", "93.37%", "1.16%", "92.33%", "0.982"])
        self.assertEqual(rows["blind", "tintype"][3:],
                         ["98.96%", "93.05%", "1.22%", "92.52%", "0.981"])
        self.assertEqual(rows["blind", "commfor"][-1], "-")

    def test_simlbr_open_aggregate(self):
        # Use only the open aggregate. The speed table has a different source.
        source = "docs/benchmark/v1/simlbr-open/RESULT.md"
        folder = (ROOT / source).parent
        raw = json.loads((folder / "result.json").read_bytes())["simlbr"]
        self.assertEqual((raw["tp"], raw["fp"], raw["tn"], raw["fn"]),
                         (10946, 907, 10579, 2529))
        self.assertEqual(len(raw["per_set"]), 27)
        self.assertEqual(raw["coverage"]["answered"], self.cohorts["open"]["target"])
        self.assertEqual(raw["coverage"]["errors"], 0)
        for key in ("tp", "fp", "tn", "fn"):
            self.assertEqual(sum(v[key] for v in raw["per_set"].values()), raw[key])
        reports = [r for r in self.cohorts["open"]["runs"] if "simlbr" in r["scores"]]
        self.assertEqual(len(reports), 1)
        run = reports[0]
        self.assertEqual(run["source"], "https://github.com/cheesejaguar/tintype/blob/main/" + source)
        self.assertEqual(run["scores"]["simlbr"], {
            "tp": raw["tp"], "fp": raw["fp"], "recallAt1": round(raw["recall_at_1pct_fpr"], 2),
            "auroc": round(raw["auroc"], 3),
        })
        rows = Results(render(self.data)).rows
        self.assertEqual(rows["open", "simlbr"][2:],
                         ["86.43%", "92.35%", "81.23%", "7.90%", "60.28%", "0.926"])
        self.assertEqual(rows["blind", "simlbr"][2:], ["-"] * 6)

    def test_homepage_standings(self):
        home = (ROOT / "site/index.html").read_text(encoding="utf-8")
        rows = Results(render(self.data)).rows
        ranked = [(detector, cells[:3]) for (group, detector), cells in rows.items()
                  if group == "open" and cells[0] != "-"]
        featured = [(detector, cells) for (group, detector), cells in Results(home).rows.items()
                    if group == "reading"]
        self.assertEqual(featured, ranked[:5])
        self.assertEqual(ranked[0][0], "tintype")
        self.assertIn(f"First among {len(ranked)} detectors.", home)
        for metric in rows["open", "tintype"][3:5]:
            self.assertIn(metric, home)
        for metric in rows["blind", "tintype"][4:6]:
            self.assertIn(metric, home)
        self.assertIn(f'{rows["speed", "tintype"][3]} photos per second', home)

    def test_m6_public_passes(self):
        """Rebuild the Speed tab from the public passes, including the original timings."""
        folder = ROOT / "docs/benchmark/v1/speed"
        names = {"Tintype": "tintype", "GPTTrace": "gpttrace", "Community": "commfor",
                 "SwinV2": "swinv2", "BSF": "bsf", "NPR": "npr", "DFFreq": "dffreq",
                 "FreqNet": "freqnet", "ResNet-50": "resnet50"}

        def read(filename, original=False):
            groups = {}
            with (folder / filename).open(encoding="utf-8", newline="") as file:
                for row in csv.DictReader(file, delimiter="\t"):
                    key = row["detector"]
                    if original:
                        key = names[key.split()[0]]
                    groups.setdefault(key, []).append(row)
            for passes in groups.values():
                self.assertEqual([p["round"] for p in passes], ["1", "2", "3"])
            return groups

        times = read("more-detectors/speed.tsv", original=True)
        peaks = read("memory/memory.tsv")
        self.assertEqual(set(times), set(names.values()))
        self.assertEqual(set(peaks), set(times))
        for filename in ("leaderboard-nine/fast.tsv", "leaderboard-nine/slow.tsv",
                         "simlbr/isolated.tsv", "jura-trace/retry/matched.tsv"):
            group = read(filename)
            # The additional Tintype controls belong to the matched reports.
            self.assertEqual(set(group) & set(times), {"tintype"})
            del group["tintype"]
            peaks.update(group)
            times.update(group)
        scores = {k: score for r in self.data["speed"]["runs"] for k, score in r["scores"].items()}
        self.assertEqual(set(times), set(scores))
        self.assertEqual(len(scores), 20)
        self.assertIn("jura-trace", scores)
        self.assertEqual(set(scores), {d["id"] for d in self.data["detectors"]})
        for key, score in scores.items():
            with self.subTest(model=key):
                self.assertEqual(score["ms"], [float(p["ms_per_image"]) for p in times[key]])
                if key == "jura-trace":
                    self.assertEqual(score["device"], "app")
                    self.assertEqual({p["device"] for p in times[key]}, {"app"})
                    self.assertNotIn("peakMB", score)
                    self.assertEqual({p["peak_mb"] for p in times[key]}, {""})
                    self.assertGreaterEqual(score["scored"], 1996)
                    self.assertLessEqual(score["scored"], 2000)
                else:
                    self.assertEqual(score["peakMB"], max(float(p["peak_mb"]) for p in peaks[key]))
                self.assertEqual({int(p["rows"]) - int(p.get("errors", 0)) for p in peaks[key]},
                                 {score["scored"]})

    def test_jura_matched_series(self):
        folder = "docs/benchmark/v1/speed/jura-trace/retry"
        url = "https://github.com/cheesejaguar/tintype/blob/main/" + folder + "/RESULT.md"
        run, = (r for r in self.data["speed"]["runs"] if "jura-trace" in r["scores"])
        self.assertEqual(set(run["scores"]), {"jura-trace"})
        model, = (m for m in self.data["detectors"] if m["id"] == "jura-trace")
        self.assertIs(model.get("offline"), True)
        self.assertEqual(run["source"], url)
        with (ROOT / folder / "matched.tsv").open(encoding="utf-8", newline="") as f:
            passes = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual([(r["round"], r["detector"]) for r in passes], [
            ("1", "tintype"), ("1", "jura-trace"),
            ("2", "jura-trace"), ("2", "tintype"),
            ("3", "tintype"), ("3", "jura-trace"),
        ])
        self.assertTrue(all(int(r["rows"]) == 2000 and
                            abs(float(r["seconds"]) - 2 * float(r["ms_per_image"])) <= .00601
                            for r in passes))
        self.assertTrue(all(int(r["errors"]) == 0 and r["device"] == "gpu"
                            for r in passes if r["detector"] == "tintype"))
        jura = [r for r in passes if r["detector"] == "jura-trace"]
        times = [float(r["ms_per_image"]) for r in jura]
        median = sorted(times)[1]
        rate = 1000 / median
        scored = 2000 - int(jura[0]["errors"])
        self.assertTrue(all(2000 - int(r["errors"]) == scored for r in jura))
        row = Results(render(self.data)).rows["speed", "jura-trace"]
        self.assertEqual(row[2:], [f"{median:.3f}", f"{rate:.2f}" if rate < 10 else f"{rate:.0f}",
                                   *(f"{ms:.3f}" for ms in times), f"{scored:,}", "-", "App default"])

    def test_rounds_and_median(self):
        rows = Results(render(self.data)).rows
        self.assertEqual(rows["speed", "tintype"][2:7],
                         ["1.667", "600", "2.713", "1.667", "1.666"])
        self.assertEqual(rows["speed", "bsf"][2], "2.491")

    def test_measured_zero_and_missing(self):
        scores = self.open_run["scores"]
        scores["gpttrace"].update(tp=0, fp=0, recallAt1=0, auroc=0)
        del scores["commfor"]
        rows = Results(render(self.data)).rows
        self.assertEqual(rows["open", "gpttrace"][5:], ["0.00%", "0.00%", "0.000"])
        self.assertEqual(rows["open", "commfor"][2:], ["-"] * 6)

    def test_authentic_only_cohort(self):
        self.cohorts["camera"]["runs"] = [{
            "source": self.open_run["source"], "positive": 0, "negative": 100,
            "scores": {"tintype": {"tp": 0, "fp": 2}},
        }]
        row = Results(render(self.data)).rows["camera", "tintype"]
        self.assertEqual(row, ["-", "Tintype", "-", "-", "-", "2.00%", "-", "-"])

    def test_mismatched_cohort(self):
        self.cohorts["open"]["runs"].append({
            "source": self.open_run["source"], "positive": 20, "negative": 20,
            "scores": {"rine": {"tp": 10, "fp": 2}},
        })
        with self.assertRaisesRegex(ValueError, "Inconsistent sample counts"):
            render(self.data)

    def test_invalid_timing(self):
        score = self.data["speed"]["runs"][0]["scores"]["tintype"]
        for times in ([1.3, 1.2], [1, 0, 2], [1.2, float("nan"), 1.1]):
            with self.subTest(times=times):
                score["ms"] = times
                with self.assertRaises(ValueError):
                    render(self.data)

    def test_timing_device_and_process_peak(self):
        run = self.data["speed"]["runs"][0]
        score = run["scores"]["tintype"]
        score.update(ms=[215.001, 208.0, 200.0], device="gpu+cpu", peakMB=120.3)
        row = Results(render(self.data)).rows["speed", "tintype"]
        self.assertEqual(row[2:], ["208.000", "4.81", "215.001", "208.000", "200.000",
                                   "2,000", "120.3", "GPU + CPU"])
        score.update(device="app", peakMB=None)
        self.assertEqual(Results(render(self.data)).rows["speed", "tintype"][-2:], ["-", "App default"])
        for invalid in ({"peakMB": 0}, {"peakMB": float("inf")}, {"device": "<script>"}):
            with self.subTest(invalid=invalid):
                run["scores"]["tintype"] = dict(score, **invalid)
                with self.assertRaises(ValueError):
                    render(self.data)
        run["scores"]["tintype"] = score
        run["memorySource"] = "file:///private"
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            render(self.data)

    def test_invalid_bounds(self):
        score = self.open_run["scores"]["gpttrace"]
        for key, value in (("tp", self.open_run["positive"] + 1), ("fp", -1),
                           ("recallAt1", 101), ("auroc", 1.01)):
            with self.subTest(key=key):
                original = score[key]
                score[key] = value
                with self.assertRaises(ValueError):
                    render(self.data)
                score[key] = original

    def test_duplicate_detector(self):
        self.data["detectors"].append(dict(self.data["detectors"][0]))
        with self.assertRaises(ValueError):
            render(self.data)

    def test_unknown_detector(self):
        self.open_run["scores"]["unknown"] = {"tp": 1, "fp": 0}
        with self.assertRaises(ValueError):
            render(self.data)

    def test_overlapping_runs(self):
        duplicate = dict(self.open_run)
        duplicate["scores"] = {"gpttrace": duplicate["scores"]["gpttrace"]}
        self.cohorts["open"]["runs"].append(duplicate)
        with self.assertRaises(ValueError):
            render(self.data)

    def test_malformed_url(self):
        self.data["detectors"][0]["url"] = "missing-scheme-and-host"
        with self.assertRaises(ValueError):
            render(self.data)


if __name__ == "__main__":
    unittest.main()
