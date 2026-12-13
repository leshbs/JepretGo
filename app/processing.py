"""Rendering dan worker output yang dapat dipulihkan setelah restart."""
import json
import hashlib
import logging
import os
import tempfile
import threading
from pathlib import Path

from PIL import Image, ImageOps

from app.database import connect


def render(original: Path, config: dict) -> Image.Image:
    width, height = int(config['width']), int(config['height'])
    x, y, w, h = map(int, config['photo_area'])
    if width <= 0 or height <= 0 or w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
        raise ValueError('Ukuran kanvas atau area foto tidak valid')
    if config['fit'] not in ('cover', 'contain') or config['layer'] not in ('frame_front', 'photo_front'):
        raise ValueError('Mode template tidak valid')
    with Image.open(original) as source:
        photo = ImageOps.exif_transpose(source).convert('RGB')
    if config['fit'] == 'cover':
        fitted = ImageOps.fit(photo, (w, h), method=Image.Resampling.LANCZOS)
    else:
        fitted = Image.new('RGB', (w, h), tuple(config.get('background', [255, 255, 255])))
        contained = ImageOps.contain(photo, (w, h), method=Image.Resampling.LANCZOS)
        fitted.paste(contained, ((w - contained.width) // 2, (h - contained.height) // 2))
    with Image.open(config['frame_path']) as source_frame:
        frame = source_frame.convert('RGBA')
    if frame.size != (width, height):
        raise ValueError('Ukuran frame tidak sama dengan kanvas template')
    canvas = Image.new('RGBA', (width, height), tuple(config.get('background', [255, 255, 255])) + (255,))
    if config['layer'] == 'frame_front':
        canvas.paste(fitted, (x, y))
        canvas.alpha_composite(frame)
    else:
        canvas.alpha_composite(frame)
        canvas.paste(fitted, (x, y))
    return canvas.convert('RGB')


def valid_output(path: Path, config: dict) -> bool:
    try:
        with Image.open(path) as image:
            image.load()
            return image.format == 'JPEG' and image.size == (config['width'], config['height'])
    except (OSError, ValueError):
        return False


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


class ProcessingWorker:
    def __init__(self, db_path: Path, data_dir: Path, on_error=lambda message: None):
        self.db_path, self.data_dir, self.on_error = db_path, data_dir, on_error
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, name='photo-processing')
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join()

    def _run(self):
        db = None
        try:
            db = connect(self.db_path)
            while not self.stop_event.is_set():
                row = db.execute("SELECT j.*, t.config_json FROM jobs j LEFT JOIN template_versions t ON t.id=j.template_version WHERE j.status IN ('ACCEPTED','PROCESSING') ORDER BY j.rowid LIMIT 1").fetchone()
                if row:
                    self._process(db, row)
                else:
                    self.stop_event.wait(0.5)
        except Exception as exc:
            logging.exception('Worker pemrosesan berhenti')
            self.on_error(str(exc))
        finally:
            if db:
                db.close()

    def _process(self, db, row):
        job_id = row['id']
        temp = None
        try:
            if not row['config_json']:
                raise ValueError('Versi template tidak tersedia')
            config = json.loads(row['config_json'])
            if row['status'] == 'PROCESSING' and not row['output_path']:
                raise ValueError('Lokasi output job yang belum selesai tidak tersedia')
            output_dir = Path(row['output_dir_snapshot'] or self.data_dir / 'output')
            final = Path(row['output_path']) if row['output_path'] else output_dir / (job_id + '.jpg')
            output_dir.mkdir(parents=True, exist_ok=True)
            if row['status'] == 'ACCEPTED':
                if final.exists():
                    raise FileExistsError('Nama file output sudah ada; tidak akan ditimpa')
                with db:
                    db.execute("UPDATE jobs SET status='PROCESSING', output_path=?, error_message=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='ACCEPTED'", (str(final), job_id))
            elif final.exists():
                if not row['output_sha256'] or not valid_output(final, config) or file_hash(final) != row['output_sha256']:
                    raise ValueError('Output yang tersisa dari proses sebelumnya tidak valid')
                with db:
                    db.execute("UPDATE jobs SET status='READY',error_message=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=?", (job_id,))
                return
            image = render(Path(row['original_path']), config)
            with tempfile.NamedTemporaryFile(mode='wb', prefix='.' + job_id + '-', suffix='.tmp', dir=output_dir, delete=False) as file:
                temp = Path(file.name)
                image.save(file, format='JPEG', quality=int(config.get('quality', 95)), dpi=(config['dpi'], config['dpi']))
                file.flush()
                os.fsync(file.fileno())
            if not valid_output(temp, config):
                raise ValueError('Output sementara tidak valid')
            checksum = file_hash(temp)
            with db:
                db.execute('UPDATE jobs SET output_sha256=? WHERE id=?', (checksum, job_id))
            # Atomic publication on the same volume; hard link refuses to overwrite a file.
            os.link(temp, final)
            temp.unlink()
            with db:
                db.execute("UPDATE jobs SET status='READY',error_message=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=?", (job_id,))
        except Exception as exc:
            logging.exception('Gagal memproses job %s', job_id)
            with db:
                db.execute("UPDATE jobs SET status='PROCESSING_FAILED',error_message=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (str(exc), job_id))
        finally:
            if temp:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    logging.warning('Tidak dapat membersihkan output sementara %s', temp)
