"""Synthetic aggregate checks only. Run with python3 -BI test_review.py."""
import csv
import io
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
