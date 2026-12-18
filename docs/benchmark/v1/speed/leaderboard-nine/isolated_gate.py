"""Full three-round series with bounded SPAI. See ../IDLE-REPLICATION.md."""
from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import recovery_gate as r

s = r.s
REGISTRATION = 'eeb356f14ec363cd2e483d4dc91826b6ed17ae61ccb0b00069e5c58b579e58ef'
RECOVERY = '542dac666ebd71ef725cd5cf511c3876cf61c0e3c7a3c3ff7d2046a05c638841'
HEADER = 'round\tdetector\tdevice\tseconds\tms_per_image\trows\terrors\tpeak_mb\tload1\tgpu_before\tbusy\n'


def idle(db, since):
    """Checkpoint copies use a separate event stream from job outputs."""
    live = db.execute("""
        SELECT count(*) FROM job
        WHERE (host='mbp' OR checkpoint IS NOT NULL)
        AND status IN ('running','starting','recovering') AND paused_at IS NULL
    """).fetchone()[0]
    events = db.execute("""
        SELECT count(*) FROM event
        WHERE t>=? AND (message LIKE '%checkpoint%cop%' OR message LIKE '%could not copy%')
    """, (since,)).fetchone()[0]
    return not live and not events


def checked(prefix, pc, proof):
    assert r.digest(HERE.parent/'IDLE-REPLICATION.md') == REGISTRATION
    assert r.digest(Path(r.__file__)) == RECOVERY
    assert r.digest(proof) == os.environ['SPAI_CHECK_SHA256']
    assert json.loads(proof.read_text()) == r.identities()
    assert prefix.read_text().splitlines(keepends=True)[0] == HEADER
    return r.references(prefix,pc)


def measure(target, home, sets, refs, guard):
    assert not target.exists() and not target.is_symlink()
    assert not home.exists() and not home.is_symlink()
    home.mkdir()
    previous = None
    with target.open('x', encoding='utf8', newline='') as f:
        f.write(HEADER)
        f.flush()
        os.fsync(f.fileno())
        for rnd, detector in r.order():
            assert guard(), 'concurrent checkpoint activity'
            assert 0 <= s.quiet() < 30
            if detector == 'spai':
                r.spai('warm',home/f'warm-{rnd}',sets,refs)
            else:
                s.run(detector,'warm')
            gpu, load = s.quiet(), os.getloadavg()[0]
            assert 0 <= gpu < 30
            hot = ';'.join(f'{n}:{c:.0f}' for n,st,c in s.procs() if c > 20) or '-'
            if detector == 'spai':
                (dt,n,e,mb),previous = r.spai('sample',home/f'sample-{rnd}',sets,refs,previous)
            else:
                dt,n,e,mb = s.run(detector,'sample')
            assert n == 2000 and mb > 0
            f.write(f'{rnd}\t{detector}\t{s.DEV.get(detector,"gpu")}\t{dt:.2f}\t{dt/2:.3f}\t{n}\t{e}\t{mb:.1f}\t{load:.2f}\t{gpu}\t{hot}\n')
            f.flush()
            os.fsync(f.fileno())
            print(time.strftime('%H:%M:%S'),f'round {rnd} {detector}: {dt/2:.3f} ms per image, {e} errors, peak {mb:.0f} MB, load {load:.2f}',flush=True)
            assert not e and guard(), 'coverage or checkpoint check failed'


def main(op,prefix,pc,proof,*rest):
    started = time.time()
    sets, refs = checked(prefix,pc,proof)
    if op == 'verify':
        assert not rest
        print('Verified the original records, the recovery smoke test and the replication plan.')
        return
    assert op == 'run' and len(rest)==1
    db = sqlite3.connect('file:'+os.path.expanduser(os.environ['DARKROOM_DB'])+'?mode=ro',uri=True)
    try:
        def guard():
            return idle(db,started-60)
        assert guard()
        if not r.gate.gate():
            sys.exit(3)
        assert guard()
        measure(rest[0],r.RAM/'spai-isolated-rounds',sets,refs,guard)
    finally:
        db.close()


if __name__ == '__main__':
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError('run isolated with assertions, without bytecode')
    signal.signal(signal.SIGTERM,r.interrupted)
    main(sys.argv[1], *map(Path,sys.argv[2:]))
