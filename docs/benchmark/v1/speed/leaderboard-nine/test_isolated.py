"""Prove isolation and a complete order on synthetic passes, with no detector running."""
import csv
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
    raise RuntimeError('run with -BI')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import isolated_gate as m


class Tests(unittest.TestCase):
    def test_no_implicit_copy(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE job(host,checkpoint,status,paused_at);
            CREATE TABLE event(t,message);
            INSERT INTO job VALUES('mbp','file','paused',1), ('mac','x','running',3),
                                  ('mac',NULL,'running',NULL), ('gpu',NULL,'running',NULL);
            INSERT INTO event VALUES(0,'checkpoint of step 4000 copied here and checked (2.8 s)');
        """)
        self.assertTrue(m.idle(db,1))
        self.assertFalse(m.idle(db,0))
        db.execute("UPDATE job SET checkpoint='file' WHERE host='gpu'")
        self.assertFalse(m.idle(db,1))
        db.execute("UPDATE job SET checkpoint=NULL")
        db.execute("UPDATE job SET status='starting',paused_at=NULL WHERE host='mbp'")
        self.assertFalse(m.idle(db,1))
        db.execute("DELETE FROM job WHERE host='mbp'")
        db.execute("INSERT INTO event VALUES (3,'could not copy its checkpoint')")
        self.assertFalse(m.idle(db,1))

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target=Path(temp.name)/'timing.tsv'
        self.home=Path(temp.name)/'outputs'

    def measure(self,guard=lambda:True,errors=0):
        calls=[]
        previous=[]
        def run(det,which):
            calls.append((det,which))
            return 51.2,2000 if which=='sample' else 100,errors,415.5
        def spai(which,home,sets,refs,last=None):
            if which=='sample':
                previous.append(last)
            return run('spai',which),len(previous)
        with patch.object(m.s,'quiet',return_value=0),patch.object(m.s,'procs',return_value=[]),\
             patch.object(m.s,'run',side_effect=run),patch.object(m.r,'spai',side_effect=spai):
            m.measure(self.target,self.home,{}, {},guard)
        return calls,previous

    def read(self):
        with self.target.open() as f:
            self.assertEqual(f.readline(),m.HEADER)
            f.seek(0)
            return [(int(r['round']),r['detector']) for r in csv.DictReader(f,delimiter='\t')]

    def test_all_passes(self):
        calls,previous=self.measure()
        self.assertEqual(previous,[None,1,2])
        k=['tintype','smaug','spai','dmimage']
        order=[(i+1,d) for i in range(3) for d in k[i:]+k[:i]]
        self.assertEqual(self.read(),order)
        self.assertEqual(calls,[(d,w) for i,d in order for w in ('warm','sample')])
        with self.assertRaises(AssertionError):
            self.measure()
        self.assertEqual(self.read(),order)

    def test_stop_and_keep(self):
        states=iter([True,True,True,False])
        with self.assertRaises(AssertionError):
            self.measure(lambda:next(states))
        self.assertEqual(self.read(),[(1,'tintype'),(1,'smaug')])

    def test_errors_retained(self):
        with self.assertRaises(AssertionError):
            self.measure(errors=1)
        self.assertEqual(self.read(),[(1,'tintype')])


if __name__=='__main__':
    unittest.main()
