"""Regenerate and compare the aggregate open report without reading image data."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import open_report


def verify():
    raw = (HERE/'result.json').read_bytes()
    assert sha256(raw).hexdigest() == '83104e28dea543d6d5d4be4d2491692a02070e929ce6ea5c8d992e4a10a1dc69'
    bundle = json.loads(raw)
    assert set(bundle) == {'simlbr'}
    data = bundle['simlbr']
    seal = data['receipt']
    assert seal['adapter'] == sha256((HERE/'adapter.py').read_bytes()).hexdigest()
    assert sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest() == '76f47cdf1d162de88fb20304d42dbf332423c575e54e46a4825c7c66ccf1343e'
    assert seal['control']['changed'] == 0 and seal['control']['repeats'] == 2
    assert seal['control']['files'] == 100 and seal['control']['direction'] is True
    assert seal['inputs'] == 24957 and seal['paths'] == 24961 and seal['blocks'] == 49
    assert seal['cpu'] == seal['errors'] == data['coverage']['errors'] == 0
    assert (HERE/'RESULT.md').read_bytes() == open_report.report(data).encode()
    print('SimLBR open report matches the pinned 27-set aggregate')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions')
    verify()
