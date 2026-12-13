"""Antrean serah-terima hot folder. Status cetak fisik tidak diketahui."""
import logging
import os
import shutil
import threading
import uuid
from pathlib import Path

from app.database import connect, get_setting


def validate_folders(hot_folder: str, staging: str, excluded=()):
    if not hot_folder or not staging:
        raise ValueError('Pilih folder cetak HFP dan folder staging.')
    hot, stage = Path(hot_folder).resolve(), Path(staging).resolve()
    if str(hot).startswith('\\\\') or str(stage).startswith('\\\\'):
        raise ValueError('Gunakan folder lokal, bukan folder jaringan.')
    if not hot.is_dir() or not stage.is_dir():
        raise ValueError('Folder HFP dan staging harus tersedia.')
    if os.stat(hot).st_dev != os.stat(stage).st_dev:
        raise ValueError('Folder HFP dan staging harus berada pada volume yang sama.')
    for first in (hot, stage):
        for second in ([stage] if first == hot else []) + [Path(p).resolve() for p in excluded if p]:
            if first == second or first in second.parents or second in first.parents:
                raise ValueError('Folder input, output, data aplikasi, HFP, dan staging harus terpisah.')
    return hot, stage


def create_attempt(db, job_id: str, copy_number: int, hot: Path, stage: Path, details=''):
    attempt_id = uuid.uuid4().hex
    destination = hot / (job_id + '_' + attempt_id + '.jpg')
    staging_path = stage / (attempt_id + '.tmp')
    db.execute("INSERT INTO print_attempts(id,job_id,copy_number,status,destination,staging_path,details) VALUES(?,?,?,'QUEUED',?,?,?)",
               (attempt_id, job_id, copy_number, str(destination), str(staging_path), details))
    return attempt_id


def queue_ready(db, hot: Path, stage: Path):
    """Membuat satu percobaan per salinan sekali saja, secara transaksional."""
    with db:
        rows = db.execute("SELECT id,copies FROM jobs WHERE status='READY' ORDER BY rowid").fetchall()
        for row in rows:
            if row['copies'] < 1 or row['copies'] > 10:
                raise ValueError('Jumlah salinan job harus antara 1 dan 10.')
            for number in range(1, row['copies'] + 1):
                create_attempt(db, row['id'], number, hot, stage)
            db.execute("UPDATE jobs SET status='QUEUED',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='READY'", (row['id'],))


def recover_attempts(db):
    with db:
        db.execute("UPDATE print_attempts SET status='QUEUED', details='Dipulihkan sebelum pengiriman', updated_at=CURRENT_TIMESTAMP WHERE status='PREPARING'")
        db.execute("UPDATE print_attempts SET status='UNKNOWN', details='Pengiriman terputus; periksa HFP dan hasil fisik', updated_at=CURRENT_TIMESTAMP WHERE status='SUBMITTING'")


def retry_or_resolve(db, attempt_id: str, action: str, hot: Path, stage: Path):
    if action not in ('resolve', 'retry'):
        raise ValueError('Tindakan tidak dikenal')
    with db:
        row = db.execute("SELECT * FROM print_attempts WHERE id=? AND status IN ('FAILED','UNKNOWN')", (attempt_id,)).fetchone()
        if not row:
            raise ValueError('Percobaan sudah berubah atau tidak memerlukan keputusan.')
        detail = 'Ditandai sudah ditangani oleh operator' if action == 'resolve' else 'Operator memilih mengirim ulang setelah pemeriksaan'
        db.execute("UPDATE print_attempts SET status='RESOLVED', details=COALESCE(details,'') || ' | ' || ?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (detail, attempt_id))
        if action == 'retry':
            create_attempt(db, row['job_id'], row['copy_number'], hot, stage, 'Pengiriman ulang dari ' + attempt_id)


def reprint(db, job_id: str, hot: Path, stage: Path):
    with db:
        row = db.execute("SELECT output_path FROM jobs WHERE id=? AND output_path IS NOT NULL AND status='QUEUED'", (job_id,)).fetchone()
        if not row or not Path(row['output_path']).is_file():
            raise ValueError('Output job tidak tersedia untuk cetak ulang.')
        if db.execute("SELECT 1 FROM print_attempts WHERE job_id=? AND status IN ('UNKNOWN','FAILED','SUBMITTING','PREPARING','QUEUED')", (job_id,)).fetchone():
            raise ValueError('Selesaikan atau periksa seluruh percobaan yang belum pasti terlebih dahulu.')
        number = db.execute('SELECT COALESCE(MAX(copy_number),0)+1 FROM print_attempts WHERE job_id=?', (job_id,)).fetchone()[0]
        create_attempt(db, job_id, number, hot, stage, 'Cetak ulang oleh operator')


class PrintWorker:
    def __init__(self, db_path: Path, data_dir: Path, on_error=lambda message: None):
        self.db_path, self.data_dir, self.on_error = db_path, data_dir, on_error
        self.enabled = threading.Event()
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, name='print-worker')
        self.thread.start()

    def resume(self):
        self.enabled.set()

    def pause(self):
        with self.lock:
            self.enabled.clear()

    def stop(self):
        self.pause()
        self.stop_event.set()
        if self.thread:
            self.thread.join()

    def _run(self):
        db = None
        try:
            db = connect(self.db_path)
            recover_attempts(db)
            while not self.stop_event.is_set():
                if not self.enabled.is_set():
                    self.stop_event.wait(0.25)
                    continue
                hot = get_setting(db, 'hot_folder')
                stage = get_setting(db, 'staging_folder')
                if not hot or not stage:
                    raise ValueError('Folder HFP atau staging belum diatur.')
                validate_folders(hot, stage, [self.data_dir, get_setting(db, 'input_folder'), get_setting(db, 'output_folder')])
                queue_ready(db, Path(hot).resolve(), Path(stage).resolve())
                row = db.execute("""SELECT a.*,j.output_path FROM print_attempts a JOIN jobs j ON j.id=a.job_id
                    WHERE a.status='QUEUED' AND NOT EXISTS (SELECT 1 FROM print_attempts b WHERE b.job_id=a.job_id AND b.status IN ('UNKNOWN','FAILED'))
                    ORDER BY a.rowid LIMIT 1""").fetchone()
                if row:
                    self._submit(db, row)
                else:
                    self.stop_event.wait(0.5)
        except Exception as exc:
            logging.exception('Antrean cetak berhenti')
            self.enabled.clear()
            self.on_error(str(exc))
        finally:
            if db:
                db.close()

    def _submit(self, db, row):
        phase = 'PREPARING'
        temp = Path(row['staging_path'])
        final = Path(row['destination'])
        try:
            with db:
                db.execute("UPDATE print_attempts SET status='PREPARING',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='QUEUED'", (row['id'],))
            validate_folders(str(final.parent), str(temp.parent), [self.data_dir, get_setting(db, 'input_folder'), Path(row['output_path']).parent])
            if temp.exists():
                temp.unlink()  # Named exclusively for this attempt and never monitored by HFP.
            with open(row['output_path'], 'rb') as source, temp.open('xb') as dest:
                shutil.copyfileobj(source, dest)
                dest.flush()
                os.fsync(dest.fileno())
            with self.lock:
                if not self.enabled.is_set():
                    with db:
                        db.execute("UPDATE print_attempts SET status='QUEUED',updated_at=CURRENT_TIMESTAMP WHERE id=?", (row['id'],))
                    return
                if final.exists():
                    raise FileExistsError('Nama tujuan sudah ada; file tidak ditimpa.')
                with db:
                    db.execute("UPDATE print_attempts SET status='SUBMITTING',updated_at=CURRENT_TIMESTAMP WHERE id=?", (row['id'],))
                phase = 'SUBMITTING'
                # Windows rename on the same volume is atomic and refuses to overwrite.
                os.rename(temp, final)
                with db:
                    db.execute("UPDATE print_attempts SET status='SUBMITTED',details='Diserahkan ke folder HFP; hasil fisik belum diketahui',updated_at=CURRENT_TIMESTAMP WHERE id=?", (row['id'],))
        except Exception as exc:
            logging.exception('Pengiriman cetak gagal %s', row['id'])
            with db:
                db.execute('UPDATE print_attempts SET status=?,details=?,updated_at=CURRENT_TIMESTAMP WHERE id=?', ('UNKNOWN' if phase == 'SUBMITTING' else 'FAILED', str(exc), row['id']))
            self.enabled.clear()
            self.on_error('Pengiriman dihentikan: ' + str(exc))
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                logging.warning('Tidak dapat membersihkan staging %s', temp)
