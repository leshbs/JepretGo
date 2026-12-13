"""Penerimaan JPEG yang dapat dipulihkan tanpa mengubah file sumber."""
import logging
from contextlib import closing
import os
import queue
import shutil
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.database import connect, get_setting, set_setting

STABILITY_SECONDS = 2.0
TIMEOUT_SECONDS = 60.0
SCAN_SECONDS = 10.0


def path_key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


def fingerprint(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def jpeg_files(folder: Path):
    return [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ('.jpg', '.jpeg')]


class _Events(FileSystemEventHandler):
    def __init__(self, events: queue.Queue):
        self.events = events

    def on_created(self, event):
        if not event.is_directory:
            self.events.put(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.events.put(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            self.events.put(event.dest_path)


class Intake:
    def __init__(self, db_path: Path, data_dir: Path, on_error, on_ready=lambda: None):
        self.db_path, self.data_dir, self.on_error, self.on_ready = db_path, data_dir, on_error, on_ready
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.thread = None
        self.observer = None
        self.folder = None

    def start(self, folder: Path, existing: str = 'recover') -> None:
        if self.thread and self.thread.is_alive():
            raise RuntimeError('Pemantauan sudah berjalan')
        if not folder.is_dir():
            raise ValueError('Folder input tidak tersedia')
        self.stop_event.clear()
        self.folder = folder
        self.events = queue.Queue()
        self.observer = Observer()
        self.observer.schedule(_Events(self.events), str(folder), recursive=False)
        self.observer.start()
        self.thread = threading.Thread(target=self._run, args=(folder, existing), name='photo-intake')
        try:
            self.thread.start()
        except Exception:
            self.observer.stop()
            self.observer.join()
            raise

    def pause(self) -> None:
        with closing(connect(self.db_path)) as db, db:
            set_setting(db, 'session_active', '0')
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None
        self.events.put(('pause', None))

    def resume(self, existing: str) -> None:
        if not self.folder or not self.folder.is_dir():
            raise ValueError('Folder input tidak tersedia')
        self.observer = Observer()
        self.observer.schedule(_Events(self.events), str(self.folder), recursive=False)
        self.observer.start()
        self.events.put(('resume', existing))

    def stop(self) -> None:
        if self.thread and self.thread.is_alive():
            self.stop_event.set()
            self.thread.join()
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

    def _run(self, folder: Path, existing: str) -> None:
        db = None
        pending = {}
        paused = False
        try:
            db = connect(self.db_path)
            originals = self.data_dir / 'originals'
            originals.mkdir(parents=True, exist_ok=True)
            with db:
                set_setting(db, 'session_active', '1')
                set_setting(db, 'input_folder', str(folder))
            for row in db.execute("SELECT id,source_path FROM jobs WHERE status IN ('DETECTED','VALIDATING')"):
                pending[row['id']] = {'path': Path(row['source_path']), 'first': time.monotonic(), 'last': None, 'changed': time.monotonic()}
            self._scan(db, folder, pending, existing)
            self.on_ready()
            last_scan = time.monotonic()
            while not self.stop_event.is_set():
                for _ in range(200):
                    try:
                        event = self.events.get_nowait()
                    except queue.Empty:
                        break
                    if isinstance(event, tuple):
                        if event[0] == 'pause':
                            paused = True
                            with db:
                                set_setting(db, 'session_active', '0')
                        elif event[0] == 'resume':
                            self._scan(db, folder, pending, event[1])
                            with db:
                                set_setting(db, 'session_active', '1')
                            paused = False
                            self.on_ready()
                        continue
                    if paused:
                        continue
                    path = Path(event)
                    if path.suffix.lower() in ('.jpg', '.jpeg') and path.parent == folder:
                        self._discover(db, path, pending)
                now = time.monotonic()
                if not paused and not folder.is_dir():
                    raise OSError('Folder input tidak tersedia; pemantauan dihentikan.')
                if not paused and now - last_scan >= SCAN_SECONDS:
                    self._scan(db, folder, pending, 'recover')
                    last_scan = now
                for job_id, state in list(pending.items()):
                    self._validate(db, job_id, state, pending, originals, now)
                self.stop_event.wait(0.25)
        except Exception as exc:
            logging.exception('Pemantauan input gagal')
            self.on_error(str(exc))
        finally:
            if db:
                db.close()

    def _scan(self, db, folder, pending, mode):
        for path in jpeg_files(folder):
            if mode != 'ignore':
                self._discover(db, path, pending)
                continue
            try:
                size, mtime = fingerprint(path)
                if not db.execute("SELECT 1 FROM jobs WHERE path_key=? AND status IN ('DETECTED','VALIDATING')", (path_key(path),)).fetchone():
                    with db:
                        db.execute('INSERT OR IGNORE INTO ignored_files VALUES(?,?,?)', (path_key(path), size, mtime))
            except OSError:
                logging.exception('Tidak dapat membaca file awal: %s', path)

    def _discover(self, db, path, pending):
        try:
            size, mtime = fingerprint(path)
        except OSError:
            return
        key = path_key(path)
        if db.execute("SELECT 1 FROM jobs WHERE path_key=? AND status IN ('DETECTED','VALIDATING')", (key,)).fetchone():
            return
        if db.execute('SELECT 1 FROM jobs WHERE path_key=? AND source_size=? AND source_mtime_ns=?', (key, size, mtime)).fetchone():
            return
        if db.execute('SELECT 1 FROM ignored_files WHERE path_key=? AND source_size=? AND source_mtime_ns=?', (key, size, mtime)).fetchone():
            return
        job_id = uuid.uuid4().hex
        with db:
            db.execute("INSERT OR IGNORE INTO jobs(id,source_path,path_key,template_version,copies,status,output_dir_snapshot) VALUES(?,?,?,?,?,?,?)",
                       (job_id, str(path), key, get_setting(db, 'active_template') or None, int(get_setting(db, 'copies', '1')), 'DETECTED', get_setting(db, 'output_folder') or str(self.data_dir / 'output')))
        if db.execute('SELECT 1 FROM jobs WHERE id=?', (job_id,)).fetchone():
            pending[job_id] = {'path': path, 'first': time.monotonic(), 'last': None, 'changed': time.monotonic()}

    def _validate(self, db, job_id, state, pending, originals, now):
        path = state['path']
        try:
            current = fingerprint(path)
            if state['last'] != current:
                state['last'], state['changed'] = current, now
            if now - state['changed'] < STABILITY_SECONDS:
                if now - state['first'] >= TIMEOUT_SECONDS:
                    raise TimeoutError('File tidak stabil dalam batas waktu')
                return
            with db:
                db.execute("UPDATE jobs SET status='VALIDATING',updated_at=CURRENT_TIMESTAMP WHERE id=?", (job_id,))
            temp = originals / (job_id + '.tmp')
            final = originals / (job_id + '.jpg')
            try:
                with path.open('rb') as source, temp.open('wb') as dest:
                    shutil.copyfileobj(source, dest)
                if fingerprint(path) != current:
                    state['last'], state['changed'] = None, now
                    return
                with Image.open(temp) as image:
                    if image.format != 'JPEG':
                        raise ValueError('File bukan JPEG')
                    image.load()
                if fingerprint(path) != current:
                    state['last'], state['changed'] = None, now
                    return
                # Another scan may have already accepted the same identity.
                if db.execute('SELECT 1 FROM jobs WHERE path_key=? AND source_size=? AND source_mtime_ns=? AND id<>?', (path_key(path), *current, job_id)).fetchone():
                    with db:
                        db.execute('DELETE FROM jobs WHERE id=?', (job_id,))
                    pending.pop(job_id, None)
                    return
                os.replace(temp, final)
                with db:
                    db.execute("UPDATE jobs SET source_size=?,source_mtime_ns=?,original_path=?,status='ACCEPTED',error_message=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=?", (*current, str(final), job_id))
                pending.pop(job_id, None)
            finally:
                temp.unlink(missing_ok=True)
        except (OSError, ValueError, UnidentifiedImageError, TimeoutError) as exc:
            if now - state['first'] < TIMEOUT_SECONDS:
                return
            logging.warning('File gagal divalidasi %s: %s', path, exc)
            identity = state['last']
            with db:
                db.execute("UPDATE jobs SET status='FAILED',source_size=?,source_mtime_ns=?,error_message=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (identity[0] if identity else None, identity[1] if identity else None, str(exc), job_id))
            pending.pop(job_id, None)
