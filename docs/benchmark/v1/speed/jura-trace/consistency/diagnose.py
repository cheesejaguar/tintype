"""Check coverage before making any new call. Print aggregate transitions only."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
    raise RuntimeError('requires -IB and assertions')


def compare(before, after):
    assert len(before)==len(after) and len(before)>0
    def label(v):
        assert v is None or type(v) is bool
        return 'missing' if v is None else ('flag' if v else 'clear')
    changed=[]
    counts=Counter()
    for i,(a,b) in enumerate(zip(before,after,strict=True)):
        counts[label(a)+' to '+label(b)]+=1
        if a is not b:
            changed.append(i)
    return dict(sorted(counts.items())),changed


def initialize():
    for name,pin in [('jura_batch.py','8a86c1fb5a542dfb53bd5a24499cf7c11e5bf37f43b9b55da51fb7c1736a2072'),
                     ('jura_gate.py','324daf4889d09471843f03d635fdcff3114180f7168c596502d10d4a35cf2d29')]:
        path=HERE.parent/name
        assert path.resolve(strict=True)==path
        assert hashlib.sha256(path.read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(HERE.parent))
    import jura_gate as gate
    roster=gate.check_files()
    known=gate.reference(roster)
    rows={}
    for i,digest in enumerate(gate.REFERENCE):
        p=gate.app.BASE/f'part-{i}-of-2.jsonl'
        raw=p.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==digest
        for line in raw.splitlines():
            item=json.loads(line)
            assert item['name'] not in rows
            rows[item['name']]=item
    assert len(rows)==24957
    for k,group in roster.items():
        errors=Counter()
        expected=[]
        for name,h in group:
            item=rows[h+Path(name).suffix.lower()]
            if 'error' in item:
                errors[item['error']]+=1
                expected.append(None)
            else:
                expected.append(item['level']=='synthetic')
        assert len(expected)==gate.j.SIZE[k] and expected==known[k]
        assert sum(errors.values())==expected.count(None)
        print(k,len(group),'verified paths, archived errors',dict(sorted(errors.items())),flush=True)
    return gate,roster,known


def inspect_missing(client,entries,before):
    missing=[p for p,a in zip(entries,before,strict=True) if a is None]
    if not missing:
        print('No missing responses to probe')
        return False
    assert len(missing)<=11 and len(dict(missing))==len(missing)
    observed=client.call(missing,client.PORT)
    assert len(observed)==len(missing)
    transitions,changed=compare([None]*len(missing),[observed[p] for p,_ in missing])
    print('Previous failures only',transitions,flush=True)
    return bool(changed)


def diagnose(client,roster,known):
    entries=roster['sample']
    old=known['sample']
    if inspect_missing(client,entries,old):
        print('Coverage changed. Withhold speed. No further inference.',flush=True)
        return
    warm,lost=compare(known['warm'],client.batch(roster['warm']))
    if lost:
        print('Warm-up mismatch',warm,'stop',flush=True)
        return
    print('Warm-up verified',flush=True)
    now=client.batch(entries)
    counts,changed=compare(old,now)
    print('Sample transitions',counts,'changed',len(changed),flush=True)
    individual=[]
    for i in changed[:8]:
        pair=entries[i]
        answer=client.call([pair],client.PORT)
        assert len(answer)==1
        individual.append(answer[pair[0]])
    if individual:
        print('Individual vs archive',compare([old[i] for i in changed[:8]],individual)[0])
        print('Individual vs diagnostic',compare([now[i] for i in changed[:8]],individual)[0])
    else:
        print('Mismatch could not be reproduced')
    print('No ranking from diagnostic calls')


if __name__=='__main__':
    action,=sys.argv[1:]
    assert action in ('archive','diagnose')
    gate,roster,known=initialize()
    if action=='diagnose':
        diagnose(gate.j,roster,known)
