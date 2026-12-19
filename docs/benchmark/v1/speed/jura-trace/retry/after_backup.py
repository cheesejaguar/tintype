"""One manual early start on Dec 19 only, after the real nightly backup."""
from datetime import datetime
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

TZ=ZoneInfo('America/Los_Angeles')
BEGIN=datetime(2026,12,19,3,0,tzinfo=TZ).timestamp()
END=datetime(2026,12,19,5,45,tzinfo=TZ).timestamp()
HOLDER='codex-jura-early-1219'


def require(test,why):
    if not test:
        raise RuntimeError(why)


def attached():
    base=Path(os.environ['TT_BACKUP_ROOT'])
    data=Path('/Volumes/veracity-data')
    ram=Path('/Volumes/LBRAM')
    require(base.parent.is_mount() and base.resolve(strict=True)==base,'missing backup media')
    require(not os.path.lexists(base/'.backup.lock'),'backup has not released its lock')
    for volume in (ram,data):
        require(volume.is_mount() and volume.resolve(strict=True)==volume,'volume not mounted')
    require(not os.statvfs(data).f_flag & os.ST_RDONLY,'sync in progress or data read only')
    require((data/'data').is_dir() and (ram/'sample.txt').is_file(),'incomplete mount')
    ok=base/'backup.last-ok'
    require(ok.is_file() and not ok.is_symlink(),'missing backup success marker')
    return ok.read_text().strip()


def accepted(db,start,job_id):
    require(BEGIN<=start<END,'outside the one early start window')
    history=db.execute("""
        SELECT id,started,ended,status,exit_code FROM job
        WHERE imported=1 AND host='mac' AND kind='backup' AND name='nightly backup'
        AND command='vdata-tools/vdata-backup.sh --nightly' AND started>=?
        ORDER BY started DESC,id DESC LIMIT 1
    """,(BEGIN,)).fetchone()
    require(history is not None,'no overnight run')
    backup,begin,end,state,rc=history
    require(state=='succeeded' and rc==0 and end is not None and
            BEGIN<=begin<=end<=start,'nightly backup incomplete or unsuccessful')
    marker=attached()
    stamp=datetime.strptime(marker,'%Y-%m-%d %H:%M:%S').replace(tzinfo=TZ).timestamp()
    require(begin<=stamp<=end,'success marker from a different run')
    active=db.execute("""
        SELECT id,kind,resources FROM job WHERE status IN ('running','starting','recovering')
    """).fetchall()
    own=False
    for jid,kind,resource in active:
        r=json.loads(resource or '{}')
        if jid==job_id:
            require(kind=='speed' and r=={'mac-cpu':6,'mac-gpu':1,'backup':1},'missing exclusive slots')
            own=True
            continue
        require(kind!='backup' and not r.get('data-volume') and not r.get('backup'),
                'other backup or data user')
    require(own,'missing live job')
    fallback=db.execute("SELECT status,started FROM job WHERE id=5191 AND name='jura-m6-retry'").fetchone()
    require(fallback is not None and tuple(fallback)==('held',None),'ordinary copy is not held')
    blocks=db.execute("""
        SELECT id,holder,start,until FROM reservation
        WHERE resource='data-volume' AND start<=? AND until>?
    """,(start,start)).fetchall()
    require(len(blocks)==1,'no exclusive volume reservation')
    rid,holder,created,expires=blocks[0]
    require(holder==HOLDER and end<=created<=start and expires>=start+182*60,
            'unrelated, premature or short reservation')
    return dict(job=job_id,backup=backup,begin=begin,end=end,marker=marker,reservation=rid,
                booked=created,until=expires)
