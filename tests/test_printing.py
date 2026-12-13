import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app.database import connect, initialize, set_setting
from app.printing import PrintWorker, queue_ready, recover_attempts, reprint, retry_or_resolve, validate_folders


class PrintingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data, self.hot, self.stage, self.output = (self.root / p for p in ('data', 'hot', 'stage', 'output'))
        for folder in (self.data, self.hot, self.stage, self.output):
            folder.mkdir()
        self.db_path = self.data / 'jobs.db'
        initialize(self.db_path)
        self.image = self.output / 'original.jpg'
        self.image.write_bytes(b'jpeg bytes for handoff')
        with closing(connect(self.db_path)) as db, db:
            db.execute("INSERT INTO jobs(id,source_path,path_key,copies,status,output_path) VALUES('job','src','key',2,'READY',?)", (str(self.image),))
        self.worker = PrintWorker(self.db_path, self.data)
        self.worker.resume()

    def tearDown(self):
        self.worker.stop()
        self.tmp.cleanup()

    def row(self, db, index=0):
        return db.execute('SELECT a.*, j.output_path FROM print_attempts a JOIN jobs j ON j.id=a.job_id ORDER BY a.rowid').fetchall()[index]

    def test_two_copies_are_queued_once_and_submitted_separately(self):
        with closing(connect(self.db_path)) as db:
            queue_ready(db, self.hot, self.stage)
            queue_ready(db, self.hot, self.stage)
            self.assertEqual(db.execute('SELECT count(*) FROM print_attempts').fetchone()[0], 2)
            self.worker._submit(db, self.row(db, 0))
            self.worker._submit(db, self.row(db, 1))
            attempts = db.execute('SELECT * FROM print_attempts ORDER BY rowid').fetchall()
            self.assertEqual([r['status'] for r in attempts], ['SUBMITTED', 'SUBMITTED'])
            self.assertNotEqual(attempts[0]['destination'], attempts[1]['destination'])
            for attempt in attempts:
                self.assertEqual(Path(attempt['destination']).read_bytes(), self.image.read_bytes())
            self.assertTrue(self.image.exists())
            reprint(db, 'job', self.hot, self.stage)
            self.assertEqual(db.execute('SELECT count(*) FROM print_attempts').fetchone()[0], 3)

    def test_recovery_never_repeats_uncertain_submission(self):
        with closing(connect(self.db_path)) as db:
            queue_ready(db, self.hot, self.stage)
            attempt = self.row(db)
            import os
            rename = os.rename
            def crash_after_rename(source, target):
                rename(source, target)
                raise SystemExit('simulated crash')
            with patch('app.printing.os.rename', side_effect=crash_after_rename):
                with self.assertRaises(SystemExit):
                    self.worker._submit(db, attempt)
            self.assertEqual(self.row(db)['status'], 'SUBMITTING')
            self.assertTrue(Path(attempt['destination']).exists())
            recover_attempts(db)
            self.assertEqual(self.row(db)['status'], 'UNKNOWN')
            self.assertEqual(len(list(self.hot.iterdir())), 1)
            retry_or_resolve(db, attempt['id'], 'retry', self.hot, self.stage)
            self.assertEqual(self.row(db)['status'], 'RESOLVED')
            self.assertEqual(db.execute('SELECT count(*) FROM print_attempts').fetchone()[0], 3)

    def test_failure_before_submission_can_be_retried_and_pause_stops_handoff(self):
        with closing(connect(self.db_path)) as db:
            queue_ready(db, self.hot, self.stage)
            self.worker.pause()
            self.worker._submit(db, self.row(db))
            self.assertEqual(self.row(db)['status'], 'QUEUED')
            self.assertEqual(list(self.hot.iterdir()), [])
            self.worker.resume()
            self.image.unlink()
            attempt = self.row(db)
            self.worker._submit(db, attempt)
            self.assertEqual(self.row(db)['status'], 'FAILED')
            retry_or_resolve(db, attempt['id'], 'retry', self.hot, self.stage)
            self.assertEqual(self.row(db)['status'], 'RESOLVED')
            self.assertEqual(db.execute("SELECT count(*) FROM print_attempts WHERE status='QUEUED'").fetchone()[0], 2)

    def test_reject_overlapping_folders(self):
        with self.assertRaises(ValueError):
            validate_folders(str(self.hot), str(self.hot))
        with self.assertRaises(ValueError):
            validate_folders(str(self.hot), str(self.stage), [self.root])

    def test_background_worker_starts_paused_and_sends_only_after_resume(self):
        self.worker.pause()
        with closing(connect(self.db_path)) as db, db:
            set_setting(db, 'hot_folder', str(self.hot))
            set_setting(db, 'staging_folder', str(self.stage))
        self.worker.start()
        time.sleep(0.7)
        self.assertEqual(list(self.hot.iterdir()), [])
        self.worker.resume()
        deadline = time.monotonic() + 8
        count = 0
        while time.monotonic() < deadline:
            with closing(connect(self.db_path)) as db:
                count = db.execute("SELECT count(*) FROM print_attempts WHERE status='SUBMITTED'").fetchone()[0]
            if count == 2:
                break
            time.sleep(0.1)
        self.assertEqual(count, 2)
        self.assertEqual(len(list(self.hot.iterdir())), 2)


if __name__ == '__main__':
    unittest.main()
