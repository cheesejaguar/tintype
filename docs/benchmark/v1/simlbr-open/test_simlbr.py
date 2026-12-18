"""Synthetic scores, known manifests and the original four controls. No new accuracy read."""
from pathlib import Path
import json
import math
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import open_read as reader
from open_read import a


def response(k,z):
    return dict(name=k,logit=float(z),score=1/(1+math.exp(-z)),backend='cuda')


class Fixture(unittest.TestCase):
    def setUp(self):
        self.keys=['a','b','c']
        self.records=[response(k,z) for k,z in zip(self.keys,(0,-1,2),strict=True)]

    def test_exact_manifest(self):
        keys,check,y=a.sources(a.HERE.parent/'open.tsv.gz',a.HERE.parent/'leaderboard-open/check.tsv')
        self.assertEqual([len(keys),len(check),sum(y)],[24957,100,50])
        self.assertTrue(all(len(h)==64 and n>0 for h,n in a.FILES.values()))

    def test_wrong_record(self):
        for fields in [dict(score=1.),dict(logit=math.nan),dict(score=float('inf')),
                       dict(name='unknown'),dict(backend='mps'),dict(offset=0.1),dict(logit=False)]:
            with self.subTest(**fields), self.assertRaises(AssertionError):
                a.valid(dict(response('a',0),**fields),'a')
        self.assertEqual(a.valid(dict(name='x',error='decode'),'x'),0.)
        with self.assertRaises(AssertionError):
            a.valid(dict(name='x',error='timeout'),'x')

    def test_atomic_parts(self):
        blob=a.pack(self.keys,'constant',self.records)
        self.assertEqual(a.decode(a.unpack(self.keys,'constant',blob),self.keys),self.records)
        for bad in [blob[:-1],blob.replace(b'cuda',b'cpu'),blob+blob,blob.replace(b'constant',b'other')]:
            with self.assertRaises(AssertionError):
                a.unpack(self.keys,'constant',bad)
        with self.assertRaises(AssertionError):
            a.unpack(self.keys[::-1],'constant',blob)
        with self.assertRaises(AssertionError):
            a.pack(self.keys,'constant',self.records[:2])
        with self.assertRaises(AssertionError):
            a.pack(['a']*3,'constant',[self.records[0]]*3)

    def test_no_repeated_calls(self):
        class Detector:
            calls=0
            def score(net,pool,root,keys):
                net.calls+=1
                return [response(k,0) for k in keys]
        class Stub:
            def batches(root,keys,model,pool):
                return model.score(pool,root,keys)
        Stub.Detector=lambda: model
        model=Detector()
        with tempfile.TemporaryDirectory() as tmp, patch.object(a,'HERE',Path(tmp).resolve()), \
             patch.object(a,'BLOCK',2), patch.object(a,'guard'):
            out,proof=a.score(self.keys,'one',Stub)
            self.assertEqual(model.calls,2)
            self.assertEqual(a.score(self.keys,'one',Stub),(out,proof))
            self.assertEqual(model.calls,2)
            with self.assertRaises(AssertionError):
                a.score(self.keys,'two',Stub)
            self.assertEqual(model.calls,2)

    def test_exact_repeats_and_errors(self):
        rows=[dict(sha256=k,path=f'{i}.jpg',label=str(y),set='all')
              for i,(k,y) in enumerate([('a',1),('b',0),('c',1),('a',1),('d',0)])]
        mapped=[dict(x,name=x['name']+'.jpg') for x in self.records]+[dict(name='d.jpg',error='decode')]
        values=reader.materialize(rows,mapped)
        self.assertEqual(values[0],values[3])
        self.assertEqual(values[-1],(0.,'decode'))
        self.assertEqual([score>.5 for score,_ in values],[False,False,True,False,False])
        with self.assertRaises(AssertionError):
            reader.materialize(rows,mapped+[mapped[-1]])
        with self.assertRaises(AssertionError):
            reader.materialize(rows,mapped[:-1])

    def test_reader(self):
        rows=[dict(label=i%2,set='mixed') for i in range(100)]
        values=[(.8 if i%2 else .2,None) for i in range(100)]
        values[1]=(.5,None)
        values[2]=(0.,'decode')
        result=reader.ref.stats(rows,values,draws=50)
        self.assertEqual((result['tp'],result['fp'],result['tn'],result['fn']),(49,0,50,1))
        self.assertEqual(result['coverage']['errors'],1)
        self.assertEqual(result['per_set']['mixed']['errors'],1)
        self.assertEqual(result['auroc'],1.)
        json.dumps(result,allow_nan=False)


if __name__=='__main__':
    unittest.main()
