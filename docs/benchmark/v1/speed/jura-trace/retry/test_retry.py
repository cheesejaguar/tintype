"""No benchmark inputs, detector calls or graphics work."""
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retry_gate as g


class Tests(unittest.TestCase):
    def setUp(self):
        self.original = [None]*4 + [True, False]*998
        self.after = [False]*3 + self.original[3:]
        self.warm = [False]*100

    def test_recovered_coverage(self):
        self.assertEqual(g.validate(self.original, self.original, 'sample'), 4)
        self.assertEqual(g.validate(self.original, self.after, 'sample', self.after), 1)
        self.assertEqual(g.validate(self.original, [False]*4+self.after[4:], 'sample'), 0)

    def test_changed_or_lost(self):
        for key,v in ((0,True), (4,False), (4,None), (5,True), (5,None), (3,0), (4,1)):
            bad = self.after.copy()
            bad[key] = v
            with self.assertRaises(AssertionError):
                g.validate(self.original, bad, 'sample')

    def test_order_and_size(self):
        for v in (self.after[:-1], self.after+[None], self.after[::-1]):
            with self.assertRaises(AssertionError):
                g.validate(self.original, v, 'sample')
        with self.assertRaises(AssertionError):
            g.validate(self.after, self.after, 'sample')

    def test_new_coverage_must_repeat(self):
        for v in (self.original, self.after[1:4]+self.after[:1]+self.after[4:]):
            with self.assertRaises(AssertionError):
                g.validate(self.original, v, 'sample', self.after)

    def test_warm(self):
        self.assertEqual(g.validate(self.warm, self.warm, 'warm'), 0)
        for v in (True, None):
            with self.assertRaises(AssertionError):
                g.validate(self.warm, [v]+self.warm[1:], 'warm')

    def test_window(self):
        for t,ok in [('23:35',True), ('23:36',False), ('00:01',False), ('05:44',False), ('05:45',True)]:
            dt = datetime.fromisoformat('2026-12-19T'+t).replace(tzinfo=ZoneInfo('America/Los_Angeles'))
            self.assertEqual(g.safe_window(dt.timestamp()), ok)

    def test_guard(self):
        d = sqlite3.connect(':memory:')
        self.addCleanup(d.close)
        d.executescript("""
            CREATE TABLE job(host, command, status, paused_at, checkpoint);
            CREATE TABLE event(t, message);
            INSERT INTO job VALUES('mac','python /retry/retry_gate.py run x','running',NULL,NULL);
            INSERT INTO job VALUES('mac','other','running',0,NULL);
        """)
        self.assertTrue(g.monitor(d, 100))
        d.execute("UPDATE job SET paused_at=NULL WHERE command='other'")
        self.assertFalse(g.monitor(d, 100))
        d.execute("UPDATE job SET host='mbp' WHERE command='other'")
        self.assertFalse(g.monitor(d, 100))
        d.execute("DELETE FROM job")
        d.execute("INSERT INTO event VALUES(41,'checkpoint copy started')")
        self.assertFalse(g.monitor(d, 100))
        self.assertTrue(g.monitor(d, 102))

    def test_full_and_stopped(self):
        refs = {'warm':self.warm,'sample':self.original}
        driver = SimpleNamespace(s=SimpleNamespace(quiet=lambda:0),j=SimpleNamespace(SIZE={'warm':100,'sample':2000}),
                                 run=lambda name,k,*args:(2.0,len(refs[k]),0,144.0))
        for fail in (True, False):
            calls = []
            def stub(cmd, **kwargs):
                k = cmd[-1]
                calls.append(k)
                v = self.warm if k=='warm' else self.original if fail and len(calls)==4 else self.after
                return SimpleNamespace(stdout=json.dumps(v).encode())
            with tempfile.TemporaryDirectory() as td, patch.object(g.subprocess, 'run', stub), redirect_stdout(StringIO()):
                out = Path(td)
                if fail:
                    with self.assertRaises(AssertionError):
                        g.measure(driver,refs,refs,out,lambda:True)
                    self.assertEqual(len(calls),4)
                    self.assertEqual(json.loads((out/'2-sample.json').read_bytes()),self.original)
                else:
                    records = g.measure(driver,refs,refs,out,lambda:True)
                    self.assertEqual([r['detector'][0] for r in records],list('tjjttj'))
                    self.assertEqual(g.audit(out,refs,records)['recovered'],3)
                    (out/'2-sample.json').write_text(json.dumps(self.original))
                    with self.assertRaises(AssertionError):
                        g.audit(out,refs,records)
                with self.assertRaises(FileExistsError):
                    g.measure(driver,refs,refs,out,lambda:True)


if __name__ == '__main__':
    unittest.main()
