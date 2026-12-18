"""Exercise interrupted-pass recovery with fake rows and a fake scorer only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import recovery_gate as r

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import review


class Recovery(unittest.TestCase):
    def test_order_and_chunks(self):
        self.assertEqual(r.order(), review.rotation('slow'))
        self.assertEqual(r.order()[2],(1,'spai'))
        items = list(range(2000))
        blocks = r.parts(items)
        self.assertEqual([len(x) for x in blocks],[100]*20)
        self.assertEqual(sum(blocks,[]),items)
        self.assertEqual(r.parts(items[:48]),[items[:48]])

    def test_scores(self):
        self.assertGreater(r.verify([.3,.5,1],[.4,.5,.9]),0)
        self.assertGreater(r.verify([.51,.7],[1.,.6]),0)
        for y in ([],[.5,.50001],[.5],[1,.5],[1.1,.7],[float('nan'),.7]):
            self.assertRaises(AssertionError,r.verify,[.51,.7],y)

    def test_files(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/'scores'
            x = dict(name='a',score=.34,raw=-.6)
            p.write_text(json.dumps(x)+'\n')
            self.assertEqual(r.rows([p],['a']),[.34])
            self.assertRaises(AssertionError,r.rows,[p],['b'])
            for data in (dict(error='missing'),dict(raw=float('nan')),dict(score=1.1)):
                p.write_text(json.dumps({**x,**data})+'\n')
                self.assertRaises(AssertionError,r.rows,[p],['a'])
            for names in ('a\na\n','a\n../b\n','a\n/b\n','a\n'):
                p.write_text(names)
                self.assertRaises(AssertionError,r.names,p,2)

    def test_original_prefix_and_order(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            prefix, target, folder = (root/k for k in ('previous','next','groups'))
            prefix.write_text('header\nfirst\nsecond\n')
            ids, refs = [], []
            def fake(d,which):
                ids.append((d,which))
                return (2.,2000,0,100.)
            def spai(which, path, sets, checks, previous=None):
                if which=='sample':
                    refs.append(previous)
                return fake('spai',which),[.3]*2000
            with (patch.object(r,'PREFIX',r.digest(prefix)),patch.object(r.gate,'gate',return_value=True),
                  patch.object(r.s,'quiet',return_value=0), patch.object(r.s,'run',side_effect=fake),
                  patch.object(r.s,'procs',return_value=[]),patch.object(r,'spai',side_effect=spai)):
                r.timed(prefix,target,folder,{}, {})
                self.assertRaises(AssertionError,r.timed,prefix,target,folder,{}, {})
            self.assertTrue(target.read_bytes().startswith(prefix.read_bytes()))
            self.assertEqual(len(target.read_text().splitlines()),13)
            self.assertEqual(ids,[(d,w) for _,d in r.order()[2:] for w in ('warm','sample')])
            self.assertEqual(refs,[None,[.3]*2000,[.3]*2000])

    def test_gate_refusal(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            prefix, target, folder = (root/k for k in ('previous','next','groups'))
            prefix.write_text('header\nfirst\nsecond\n')
            with patch.object(r,'PREFIX',r.digest(prefix)), patch.object(r.gate,'gate',return_value=False):
                with self.assertRaises(SystemExit) as out:
                    r.timed(prefix,target,folder,{}, {})
                self.assertEqual(out.exception.code,3)
            self.assertFalse(target.exists())
            self.assertFalse(folder.exists())

    def test_pressure(self):
        with patch.object(r.subprocess,'check_output',return_value=b'4\n'):
            self.assertRaises(RuntimeError,r.pressure)
        proc = MagicMock(pid=12345)
        proc.poll.return_value = None
        proc.communicate.side_effect = [subprocess.TimeoutExpired(['test'],10)]*6+[(None,b'')]
        with (patch.object(r.subprocess,'Popen') as start,patch.object(r,'pressure',return_value=2),
              patch.object(r.os,'killpg') as stop):
            start.return_value.__enter__.return_value = proc
            self.assertRaises(RuntimeError,r.bounded,[],{})
            stop.assert_called_once_with(proc.pid,r.signal.SIGTERM)
            self.assertTrue(start.call_args.kwargs['start_new_session'])

    def test_restart(self):
        items = [str(i) for i in range(2000)]
        values = [.25]*2000
        def score(cmd, env):
            self.assertEqual(env['PYTORCH_MPS_HIGH_WATERMARK_RATIO'],'0.50')
            self.assertEqual(env['PYTORCH_MPS_LOW_WATERMARK_RATIO'],'0.40')
            self.assertEqual(env['PYTORCH_ENABLE_MPS_FALLBACK'],'0')
            block = cmd[4].read_text().splitlines()
            self.assertEqual(len(block),100)
            cmd[5].write_text(''.join(json.dumps(dict(name=x,score=.25,raw=-1.1))+'\n' for x in block))
            return 1_000_000 + int(block[-1])
        with (tempfile.TemporaryDirectory() as t, patch.dict(r.os.environ,{'LB_MAC':t}),
              patch.object(r,'bounded',side_effect=score) as b,patch.object(r,'pressure',return_value=1)):
            (dt,n,e,peak),got = r.spai('sample',Path(t)/'new',{'sample':items},{'sample':values[:494]},values)
        self.assertEqual(b.call_count,20)
        self.assertEqual(got,values)
        self.assertEqual((n,e,peak),(2000,0,1.001999))
        self.assertGreater(dt,0)


if __name__=='__main__':
    unittest.main()
