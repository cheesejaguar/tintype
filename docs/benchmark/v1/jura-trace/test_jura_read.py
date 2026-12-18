"""Small artificial score and join checks. Never opens the active shards."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jura_read as jr


def row(name, x):
    return dict(name=name, raw=x, level='synthetic' if x>.66 else 'authentic', score=.5+(x-.66)/2)


class Check(unittest.TestCase):
    def test_strict(self):
        boundary = row("a", .66)
        self.assertEqual(jr.validate(boundary, "a"), .5)
        yes = dict(boundary, level="synthetic", score=math.nextafter(.5, 1.))
        self.assertGreater(jr.validate(yes, "a"), .5)
        for bad in (dict(boundary, score=.52), dict(boundary, raw=math.inf),
                    dict(boundary, raw=.8), dict(boundary, error="unsupported")):
            with self.assertRaises(ValueError):
                jr.validate(bad, "a")

    def test_join(self):
        with tempfile.TemporaryDirectory() as base:
            parts = [Path(base, name) for name in ("p0","p1")]
            a, b, c = row("a",.9), dict(name="b", error="unsupported"), row("c",.2)
            keys = ["b","a","c","a"]
            parts[0].write_text(json.dumps(a) + "\n")
            parts[1].write_text(json.dumps(b) + "\n")
            with self.assertRaises(ValueError):
                jr.collect(keys, parts)
            parts[0].write_text(json.dumps(a) + "\n" + json.dumps(a) + "\n")
            with self.assertRaises(ValueError):
                jr.collect(keys, parts)
            parts[0].write_text(json.dumps(a) + "\n" + json.dumps(c) + "\n")
            vs = jr.collect(keys, parts)
            self.assertEqual(vs, [(0.,"unsupported"),(a["score"],None),(c["score"],None),(a["score"],None)])

    def test_counts_and_ties(self):
        rows = [{"label": str(i), "set": str(i)} for i in [1,1,1,0,0,0]]
        scores = [(.9,None),(.5,None),(0.,"no complete AI check"),(.7,None),(.5,None),(0.,"unsupported")]
        out = jr.stats(rows, scores, draws=100)
        self.assertEqual([out[k] for k in ("tp","fp","tn","fn")], [1,1,2,2])
        self.assertEqual(out["coverage"]["generated"], 1)
        self.assertEqual(out["coverage"]["real"], 1)
        self.assertAlmostEqual(out["auroc"], 5/9)
        self.assertAlmostEqual(out["recall_at_1pct_fpr"], 100/3)
        self.assertIsNone(out["per_set"]["0"]["recall"])
        self.assertIsNone(out["per_set"]["1"]["fpr"])


if __name__ == "__main__":
    unittest.main()
