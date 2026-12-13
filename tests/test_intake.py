import tempfile
from contextlib import closing
import io
import threading
import time
import unittest
from pathlib import Path

from PIL import Image

import app.intake as intake_module
from app.database import connect, get_setting, initialize
from app.intake import Intake


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.input = self.root / 'input'
        self.input.mkdir()
        self.data = self.root / 'data'
        self.data.mkdir()
        self.db = self.data / 'db.sqlite'
        initialize(self.db)
        intake_module.STABILITY_SECONDS = 0.3
        intake_module.TIMEOUT_SECONDS = 1.5
        intake_module.SCAN_SECONDS = 0.5
        self.errors = []
        self.ready = threading.Event()
        self.service = Intake(self.db, self.data, self.errors.append, self.ready.set)

    def tearDown(self):
        self.service.stop()
        self.tmp.cleanup()

    def photo(self, name):
        Image.new('RGB', (24, 24), 'blue').save(self.input / name, 'JPEG')

    def wait_for(self, predicate, timeout=8):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(0.05)
        self.fail(f'Kondisi tidak tercapai; errors={self.errors}')

    def jobs(self):
        with closing(connect(self.db)) as db:
            return [dict(x) for x in db.execute('SELECT * FROM jobs ORDER BY rowid')]

    def test_ignore_existing_duplicate_events_and_bad_file(self):
        self.photo('old.jpg')
        self.service.start(self.input, 'ignore')
        self.assertTrue(self.ready.wait(3))
        self.photo('new.jpg')
        for _ in range(4):
            self.service.events.put(str(self.input / 'new.jpg'))
        (self.input / 'broken.jpg').write_bytes(b'not jpeg')
        self.wait_for(lambda: len(self.jobs()) == 2 and {j['status'] for j in self.jobs()} == {'ACCEPTED', 'FAILED'})
        jobs = self.jobs()
        good = next(j for j in jobs if j['status'] == 'ACCEPTED')
        self.assertEqual(Path(good['original_path']).read_bytes(), (self.input / 'new.jpg').read_bytes())
        self.assertEqual(good['copies'], 1)
        self.assertIsNone(good['template_version'])
        time.sleep(0.7)
        self.assertEqual(len(self.jobs()), 2)
        self.assertFalse(self.errors)

    def test_pause_resume_and_recovery_scan(self):
        self.service.start(self.input, 'process')
        self.assertTrue(self.ready.wait(3))
        self.service.pause()
        self.photo('during_pause.jpg')
        time.sleep(0.8)
        self.assertEqual(self.jobs(), [])
        self.ready.clear()
        self.service.resume('process')
        self.assertTrue(self.ready.wait(3))
        self.wait_for(lambda: len(self.jobs()) == 1 and self.jobs()[0]['status'] == 'ACCEPTED')
        self.service.stop()
        self.photo('while_closed.jpg')
        self.ready.clear()
        self.service.start(self.input, 'recover')
        self.assertTrue(self.ready.wait(3))
        self.wait_for(lambda: len(self.jobs()) == 2 and all(j['status'] == 'ACCEPTED' for j in self.jobs()))
        with closing(connect(self.db)) as db:
            self.assertEqual(get_setting(db, 'session_active'), '1')
        self.assertFalse(self.errors)

    def test_incomplete_file_and_pending_job_survive_restart(self):
        self.service.start(self.input, 'process')
        self.assertTrue(self.ready.wait(3))
        buffer = io.BytesIO()
        Image.new('RGB', (50, 50), 'red').save(buffer, 'JPEG')
        data = buffer.getvalue()
        path = self.input / 'slow.jpg'
        path.write_bytes(data[:len(data)//2])
        self.wait_for(lambda: len(self.jobs()) == 1)
        self.service.stop()
        with path.open('ab') as file:
            file.write(data[len(data)//2:])
        self.ready.clear()
        self.service.start(self.input, 'recover')
        self.assertTrue(self.ready.wait(3))
        self.wait_for(lambda: len(self.jobs()) == 1 and self.jobs()[0]['status'] == 'ACCEPTED')
        self.assertEqual(Path(self.jobs()[0]['original_path']).read_bytes(), data)
        self.assertFalse(self.errors)


if __name__ == '__main__':
    unittest.main()
