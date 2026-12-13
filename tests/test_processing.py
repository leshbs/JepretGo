import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path

from PIL import Image

from app.database import connect, initialize
from app.processing import ProcessingWorker, render
import app.intake as intake_module
from app.intake import Intake
from app.templates import DEFAULT_TEMPLATE, ensure_default


class ProcessingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / 'db.sqlite'
        initialize(self.db)
        ensure_default(self.db, self.root)
        self.original = self.root / 'original.jpg'
        Image.new('RGB', (100, 60), (200, 30, 30)).save(self.original)

    def tearDown(self):
        self.tmp.cleanup()

    def insert_job(self, job='job1', status='ACCEPTED', output_path=None, checksum=None):
        with closing(connect(self.db)) as db, db:
            db.execute('INSERT INTO jobs(id,source_path,path_key,template_version,copies,status,original_path,output_path,output_dir_snapshot,output_sha256) VALUES(?,?,?,?,?,?,?,?,?,?)',
                       (job, str(self.original), job, DEFAULT_TEMPLATE, 1, status, str(self.original), output_path, str(self.root / 'output'), checksum))

    def read_job(self, db, job='job1'):
        return db.execute('SELECT j.*,t.config_json FROM jobs j LEFT JOIN template_versions t ON j.template_version=t.id WHERE j.id=?', (job,)).fetchone()

    def test_worker_creates_output_and_recovers_published_file(self):
        self.insert_job()
        worker = ProcessingWorker(self.db, self.root)
        with closing(connect(self.db)) as db:
            worker._process(db, self.read_job(db))
            row = self.read_job(db)
            self.assertEqual(row['status'], 'READY')
            output = Path(row['output_path'])
            with Image.open(output) as image:
                self.assertEqual(image.size, (1200, 1800))
                self.assertEqual(image.format, 'JPEG')
                self.assertEqual(image.info['dpi'], (300, 300))
            original_output = output.read_bytes()
            with db:
                db.execute("UPDATE jobs SET status='PROCESSING' WHERE id='job1'")
            worker._process(db, self.read_job(db))
            self.assertEqual(self.read_job(db)['status'], 'READY')
            self.assertEqual(output.read_bytes(), original_output)

    def test_existing_file_is_never_overwritten_or_adopted_without_checksum(self):
        out = self.root / 'output'
        out.mkdir()
        final = out / 'job1.jpg'
        final.write_bytes(b'other file')
        self.insert_job()
        worker = ProcessingWorker(self.db, self.root)
        with closing(connect(self.db)) as db:
            worker._process(db, self.read_job(db))
            self.assertEqual(self.read_job(db)['status'], 'PROCESSING_FAILED')
            self.assertEqual(final.read_bytes(), b'other file')
            with db:
                db.execute("UPDATE jobs SET status='PROCESSING',output_path=? WHERE id='job1'", (str(final),))
            worker._process(db, self.read_job(db))
            self.assertEqual(self.read_job(db)['status'], 'PROCESSING_FAILED')
            self.assertEqual(final.read_bytes(), b'other file')

    def test_render_cover_contain_layers_and_exif(self):
        frame_path = self.root / 'frame.png'
        Image.new('RGBA', (120, 180), (0, 0, 255, 255)).save(frame_path)
        config = {'width': 120, 'height': 180, 'photo_area': [10, 10, 100, 160], 'frame_path': str(frame_path), 'fit': 'contain', 'layer': 'photo_front', 'background': [255, 255, 255]}
        image = render(self.original, config)
        self.assertEqual(image.getpixel((0, 0)), (0, 0, 255))
        self.assertEqual(image.getpixel((60, 15)), (255, 255, 255))
        self.assertGreater(image.getpixel((60, 90))[0], 180)
        config['fit'] = 'cover'
        self.assertGreater(render(self.original, config).getpixel((60, 15))[0], 180)
        config['layer'] = 'frame_front'
        self.assertEqual(render(self.original, config).getpixel((60, 90)), (0, 0, 255))
        exif = Image.Exif()
        exif[274] = 6
        portrait = self.root / 'rotated.jpg'
        photo = Image.new('RGB', (40, 20), 'red')
        for x in range(20, 40):
            for y in range(20):
                photo.putpixel((x, y), (0, 0, 255))
        photo.save(portrait, exif=exif, quality=100, subsampling=0)
        config.update({'fit': 'cover', 'layer': 'photo_front'})
        result = render(portrait, config)
        self.assertGreater(result.getpixel((60, 25))[0], result.getpixel((60, 25))[2])
        self.assertGreater(result.getpixel((60, 155))[2], result.getpixel((60, 155))[0])

    def test_photo_moves_from_input_to_ready(self):
        input_dir = self.root / 'input'
        input_dir.mkdir()
        errors = []
        ready = threading.Event()
        intake_module.STABILITY_SECONDS = 0.3
        intake_module.SCAN_SECONDS = 0.5
        intake = Intake(self.db, self.root, errors.append, ready.set)
        worker = ProcessingWorker(self.db, self.root, errors.append)
        try:
            intake.start(input_dir, 'process')
            worker.start()
            self.assertTrue(ready.wait(3))
            Image.new('RGB', (100, 60), 'red').save(input_dir / 'capture.jpg')
            deadline = time.monotonic() + 10
            job = None
            while time.monotonic() < deadline:
                with closing(connect(self.db)) as db:
                    job = db.execute('SELECT * FROM jobs').fetchone()
                if job and job['status'] in ('READY', 'PROCESSING_FAILED', 'FAILED'):
                    break
                time.sleep(0.1)
            self.assertIsNotNone(job)
            self.assertEqual(job['status'], 'READY', job['error_message'])
            self.assertEqual(job['template_version'], DEFAULT_TEMPLATE)
            self.assertTrue(Path(job['original_path']).is_file())
            self.assertTrue(Path(job['output_path']).is_file())
            self.assertEqual(errors, [])
        finally:
            intake.stop()
            worker.stop()


if __name__ == '__main__':
    unittest.main()
