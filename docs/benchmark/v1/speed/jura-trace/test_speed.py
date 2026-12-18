"""No model or media needed."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault('JURA_APP','/unavailable/Jura Trace.app')
import jura_gate as g
import jura_batch as j


class Batch(unittest.TestCase):
    def test_partition(self):
        entries = [(str(i), str(i)) for i in range(2000)]
        def fake(part, port):
            self.assertTrue(0 < len(part) <= 250)
            self.assertTrue(all(int(k)%2 == port-j.PORT for k, _ in part))
            return {p: i for p,i in part}
        with patch.object(j, 'call', side_effect=fake) as call:
            self.assertEqual(j.batch(entries), [v for _,v in entries])
            self.assertEqual(call.call_count, 8)
            self.assertEqual(j.batch(entries[:100]), [v for _,v in entries[:100]])
            self.assertEqual(call.call_count, 10)

    def test_missing_duplicates_and_order(self):
        entries = [('one','x'),('two','y')]
        ok = dict(input='two', exit=0, response={})
        other = dict(input='one', exit=5, error={})
        with patch.object(j.app,'extract',return_value={'level':'synthetic','score':.999}) as extract:
            self.assertEqual(j.validate(entries,[ok,other],5),{'one':None,'two':True})
            extract.assert_called_with({},'y')
            for msgs in ([ok], [ok,ok], [other,other], [ok,dict(other,input='z')]):
                with self.assertRaises(AssertionError):
                    j.validate(entries,msgs,5)
        self.assertEqual(g.checked([True,None],[True,None]),(2,1))
        for bad in ([False,None],[1,None],[True],[True,False]):
            with self.assertRaises(AssertionError):
                g.checked(bad,[True,None])

    def test_order(self):
        def fake(name, which, *_):
            return 1.0, j.SIZE[which], 0, '' if name=='jura-trace' else 12.3
        with tempfile.TemporaryDirectory() as d, patch.object(g, 'run', side_effect=fake) as runner, \
                patch.object(g.s, 'quiet', return_value=0), patch.object(g.s, 'procs', return_value=[]):
            out=Path(d)/'timing.tsv'
            g.timed(out, {}, {})
            pairs = [('tintype','jura-trace'),('jura-trace','tintype'),('tintype','jura-trace')]
            self.assertEqual([a.args[:2] for a in runner.call_args_list],
                             [(n,w) for pair in pairs for n in pair for w in ('warm','sample')])
            self.assertEqual(len(out.read_text().splitlines()), 7)
            with self.assertRaises(FileExistsError):
                g.timed(out, {}, {})


if __name__ == '__main__':
    unittest.main()
