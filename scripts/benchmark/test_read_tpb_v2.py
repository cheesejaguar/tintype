"""Synthetic fixtures for the input gate. Run with unittest discovery."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import read_tpb_v2 as read


class ConditionTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = read.ROOT["fc"] + "/sample"
        for name, cutoff in (("v060", read.T2), ("c", read.TC)):
            self.row(name, score=0.75, cutoff=cutoff,
                     verdict="ai-generated" if 0.75 > cutoff else "likely-real")
        self.row("gpttrace", score=0.5, logit=read.GT_OFFSET)
        for name in ("commfor", "swinv2"):
            (self.root / (name + ".fc.tsv")).write_text(self.path + "\t0\tx\tx\t0.5\n")
            (self.root / (name + ".fc.err")).write_text("scored 1 images (0 unreadable)")

    def row(self, name, **fields):
        (self.root / (name + ".fc.jsonl")).write_text(json.dumps(dict(path=self.path, **fields)) + "\n")

    def problems(self):
        return read.condition(self.root, "fc", [{"path": "sample"}])[-1]

    def test_valid_and_unreadable(self):
        self.assertEqual(self.problems(), [])
        self.row("v060", error="unreadable")
        self.assertEqual(self.problems(), [])

    def test_invalid_rows_stop_the_read(self):
        for row in ({}, dict(score=None), dict(score=float("nan")), dict(score=0.1, logit=read.GT_OFFSET)):
            with self.subTest(row=row):
                self.row("gpttrace", **row)
                self.assertTrue(self.problems())

    def test_wrong_verdict_and_cutoff(self):
        self.row("v060", score=1, verdict="likely-real", cutoff=0.5)
        self.assertEqual(len(self.problems()), 2)

    def test_duplicate_and_foreign_reference_rows(self):
        for suffix in ("v060.fc.jsonl", "commfor.fc.tsv"):
            f = self.root / suffix
            original = f.read_text()
            f.write_text(original * 2)
            self.assertTrue(self.problems(), suffix)
            f.write_text(original)
        f.write_text(original + original.replace(self.path, "other"))
        self.assertTrue(self.problems())


if __name__ == "__main__":
    unittest.main()
