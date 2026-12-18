from pathlib import Path
from unittest.mock import Mock
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import diagnose as d


class Test(unittest.TestCase):
    def test_reject(self):
        for bad in ([1],[0],['False'],[],[False,False]):
            with self.assertRaises(AssertionError):
                d.compare([True],bad)

    def test_changes(self):
        counts,where=d.compare([True,False,None,True,None],[False,True,False,True,None])
        self.assertEqual(where,[0,1,2])
        self.assertEqual(counts['missing to clear'],1)
        self.assertEqual(counts['missing to missing'],1)

    def test_previously_missing(self):
        client=Mock()
        client.call.return_value={'B':False}
        d.diagnose(client,dict(sample=[('A','x'),('B','y')]),dict(sample=[True,None]))
        client.call.assert_called_once_with([('B','y')],client.PORT)
        client.batch.assert_not_called()

    def test_warm(self):
        client=Mock()
        client.batch.return_value=[False]
        d.diagnose(client,dict(sample=[('A','x')],warm=[('B','y')]),dict(sample=[False],warm=[True]))
        client.batch.assert_called_once()
        client.call.assert_not_called()

    def test_changes_only(self):
        client=Mock()
        client.batch.side_effect=[[True],[False]*11]
        client.call.side_effect=[{str(i):True} for i in range(1,9)]
        entries=[(str(i),'h') for i in range(11)]
        d.diagnose(client,dict(sample=entries,warm=[('W','y')]),dict(sample=[False]+[True]*10,warm=[True]))
        self.assertEqual(client.call.call_count,8)
        self.assertEqual(client.batch.call_count,2)


if __name__=='__main__':
    unittest.main()
