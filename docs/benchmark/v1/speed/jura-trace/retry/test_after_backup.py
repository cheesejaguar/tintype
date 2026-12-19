"""Offline checks of an operator-controlled, verified earlier start. No mounted volume access."""
from datetime import datetime
from pathlib import Path
import json
import os
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import after_backup as a
import retry_gate as g


class Early(unittest.TestCase):
    def setUp(self):
        db=self.db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE job(id INTEGER PRIMARY KEY, name, imported, kind, host, command, started,
                             ended, status, exit_code, resources, paused_at, checkpoint);
            CREATE TABLE reservation(id,resource,holder,start,until);
            CREATE TABLE event(t,message);
        """)
        self.start=a.BEGIN+3600
        self.mark=datetime.fromtimestamp(self.start-300,a.TZ).strftime('%Y-%m-%d %H:%M:%S')
        self.row(1,'nightly backup','backup','succeeded',{},
                 cmd='vdata-tools/vdata-backup.sh --nightly',imported=1,
                 begin=a.BEGIN+45,end=self.start-300,rc=0)
        self.row(5191,'jura-m6-retry','speed','held',{})
        self.row(6,'early','speed','running',{'mac-cpu':6,'mac-gpu':1,'backup':1},
                 cmd='/retry/retry_gate.py run dst',begin=self.start)
        self.row(7,'frozen','score','running',{'mac-cpu':0},paused=4)
        db.execute("insert into reservation values (1,'data-volume',?,?,?)",
                   (a.HOLDER,self.start-20,self.start+182*60))
        self.attach=patch.object(a,'attached',return_value=self.mark)
        self.mock=self.attach.start()
        self.addCleanup(self.attach.stop)

    def row(self,jid,name,kind,state,slots,cmd='',imported=0,begin=None,end=None,rc=None,
            paused=None,host='mac'):
        self.db.execute('insert into job values (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (jid,name,imported,kind,host,cmd,begin,end,state,rc,json.dumps(slots),paused,None))

    def check(self):
        return a.accepted(self.db,self.start,6)

    def test_completed_overnight_and_exclusive_slots(self):
        self.assertEqual(self.check()['backup'],1)
        self.assertEqual(self.check()['reservation'],1)
        self.assertTrue(g.monitor(self.db,self.start))
        self.db.execute('update reservation set until=until-1')
        with self.assertRaises(RuntimeError):
            self.check()

    def test_wrong_clock_or_stale_success(self):
        for now in (a.BEGIN-1,a.END,a.END+86400):
            with self.assertRaises(RuntimeError):
                a.accepted(self.db,now,6)
        self.mock.return_value='2026-12-18 03:51:15'
        with self.assertRaises(RuntimeError):
            self.check()

    def test_never_bypass_failed_or_missing_backup(self):
        for update in ("status='failed'","exit_code=1","imported=0","started=1",
                       "name='nightly-copy'","ended=NULL","ended=ended+500"):
            self.db.execute('savepoint change')
            self.db.execute('update job set '+update+' where id=1')
            with self.assertRaises(RuntimeError):
                self.check()
            self.db.execute('rollback to change')
            self.db.execute('release change')
        self.mock.side_effect=RuntimeError('still locked')
        with self.assertRaises(RuntimeError):
            self.check()

    def test_reservation_and_fallback(self):
        for sql in ("update reservation set holder='elsewhere'","update reservation set start=0",
                    "delete from reservation","update job set status='waiting' where id=5191",
                    "update job set resources='{}' where id=6","delete from job where id=6"):
            self.db.execute('savepoint change')
            self.db.execute(sql)
            with self.assertRaises(RuntimeError):
                self.check()
            self.db.execute('rollback to change')
            self.db.execute('release change')

    def test_refuse_new_running_sync_or_remote_volume_reader(self):
        self.row(8,'reader','other','running',{'data-volume':1},host='caseus')
        with self.assertRaises(RuntimeError):
            self.check()
        self.db.execute("update job set kind='backup',resources='{}' where id=8")
        with self.assertRaises(RuntimeError):
            self.check()

    def test_macbook_or_transfer(self):
        self.row(9,'mbp worker','other','running',{},host='mbp')
        self.assertFalse(g.monitor(self.db,self.start))
        self.db.execute("delete from job where id=9")
        self.db.execute("insert into event values (?,'checkpoint copied')",(self.start-58,))
        self.assertFalse(g.monitor(self.db,self.start))

    @patch.dict(os.environ, TT_BACKUP_ROOT='/Volumes/Example/backup')
    def test_mount_checks(self):
        self.attach.stop()
        with patch.object(Path,'is_mount',return_value=True), \
             patch.object(Path,'resolve',lambda path,strict=False:path), \
             patch.object(Path,'is_dir',return_value=True), \
             patch.object(Path,'is_file',return_value=True), \
             patch.object(Path,'is_symlink',return_value=False), \
             patch.object(Path,'read_text',return_value=self.mark), \
             patch.object(os.path,'lexists',return_value=False) as locked, \
             patch.object(os,'statvfs') as stat:
            stat.return_value.f_flag=0
            self.assertEqual(a.attached(),self.mark)
            stat.return_value.f_flag=os.ST_RDONLY
            with self.assertRaises(RuntimeError):
                a.attached()
            stat.return_value.f_flag=0
            locked.return_value=True
            with self.assertRaises(RuntimeError):
                a.attached()


if __name__=='__main__':
    unittest.main()
