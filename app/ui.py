import logging
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QTimer, Signal, Qt
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPushButton,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from app.database import connect, get_setting, set_setting
from app.intake import Intake
from app.processing import ProcessingWorker
from app.printing import PrintWorker, reprint, retry_or_resolve, validate_folders


class IntakeSignals(QObject):
    error = Signal(str)
    ready = Signal()
    processing_error = Signal(str)
    print_error = Signal(str)


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings, data_dir: Path):
        super().__init__()
        self.settings = settings
        self.data_dir = data_dir
        self.db_path = data_dir / 'photobooth.db'
        self.signals = IntakeSignals()
        self.signals.error.connect(self.intake_error)
        self.signals.ready.connect(self.intake_ready)
        self.signals.processing_error.connect(self.processing_error)
        self.signals.print_error.connect(self.print_error)
        self.intake = Intake(self.db_path, data_dir, self.signals.error.emit, self.signals.ready.emit)
        self.processor = ProcessingWorker(self.db_path, data_dir, self.signals.processing_error.emit)
        self.printer = PrintWorker(self.db_path, data_dir, self.signals.print_error.emit)
        self.monitoring = False
        self.setWindowTitle("Photobooth MVP — Pemrosesan Foto")
        self.resize(1000, 800)
        root = QWidget()
        layout = QVBoxLayout(root)
        title = QLabel("Photobooth MVP")
        title.setStyleSheet("font-size: 22px; font-weight: bold")
        layout.addWidget(title)
        layout.addWidget(QLabel("Template contoh 4 × 6. Jalankan dan periksa HFP serta printer secara terpisah."))
        form = QFormLayout()
        self.fields = {}
        for key, label in (("input", "Folder input kamera"), ("output", "Folder output"), ("hot_folder", "Folder HFP 4 × 6 / printer"), ("staging_folder", "Folder staging")):
            row = QHBoxLayout()
            field = QLineEdit(str(settings.value(key, "")))
            field.setReadOnly(True)
            button = QPushButton("Pilih folder")
            button.clicked.connect(lambda checked=False, f=field: self.choose_folder(f))
            row.addWidget(field)
            row.addWidget(button)
            form.addRow(label, row)
            self.fields[key] = field
        layout.addLayout(form)
        self.copies = QSpinBox()
        self.copies.setRange(1, 10)
        self.copies.setValue(int(settings.value('copies', 1)))
        form.addRow('Salinan per foto', self.copies)
        self.save_button = QPushButton("Simpan pengaturan")
        self.save_button.clicked.connect(self.save_settings)
        layout.addWidget(self.save_button)
        actions = QHBoxLayout()
        self.start_button = QPushButton("Mulai / lanjutkan pemantauan")
        self.start_button.clicked.connect(self.start_monitoring)
        self.pause_button = QPushButton("Pause penerimaan")
        self.pause_button.clicked.connect(self.pause_monitoring)
        self.pause_button.setEnabled(False)
        actions.addWidget(self.start_button)
        actions.addWidget(self.pause_button)
        layout.addLayout(actions)
        print_actions = QHBoxLayout()
        self.print_start = QPushButton('Mulai pengiriman cetak')
        self.print_start.clicked.connect(self.start_printing)
        self.print_pause = QPushButton('Pause pengiriman')
        self.print_pause.clicked.connect(self.pause_printing)
        self.print_pause.setEnabled(False)
        print_actions.addWidget(self.print_start)
        print_actions.addWidget(self.print_pause)
        layout.addLayout(print_actions)
        self.print_status = QLabel('Pengiriman dijeda; HFP dan printer diperiksa terpisah.')
        layout.addWidget(self.print_status)
        self.status_label = QLabel('Pemantauan berhenti')
        layout.addWidget(self.status_label)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Foto', 'Status', 'Keterangan', 'Output', 'Waktu'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        retry = QPushButton('Coba ulang pemrosesan foto yang dipilih')
        retry.clicked.connect(self.retry_processing)
        layout.addWidget(retry)
        layout.addWidget(QLabel('Percobaan pengiriman — diserahkan tidak berarti sudah tercetak'))
        self.attempts = QTableWidget(0, 5)
        self.attempts.setHorizontalHeaderLabels(['Foto', 'Salinan', 'Status', 'Tujuan', 'Keterangan'])
        self.attempts.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.attempts.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.attempts.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.attempts)
        attempt_actions = QHBoxLayout()
        for label, callback in (('Tandai ditangani', self.resolve_attempt), ('Kirim ulang percobaan', self.retry_attempt), ('Cetak ulang foto', self.reprint_job)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            attempt_actions.addWidget(button)
        layout.addLayout(attempt_actions)
        info = QLabel(f"Data aplikasi: {data_dir}")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()
        self.setCentralWidget(root)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_jobs)
        self.timer.start(1000)
        self.processor.start()
        self.printer.start()
        self.refresh_jobs()
        with closing(connect(self.db_path)) as db:
            active = get_setting(db, 'session_active') == '1'
            folder = get_setting(db, 'input_folder')
        if active and folder:
            QTimer.singleShot(0, lambda: self.recover_monitoring(folder))

    def choose_folder(self, field: QLineEdit) -> None:
        if (self.intake.thread and self.intake.thread.is_alive()) or self.printer.enabled.is_set():
            QMessageBox.information(self, 'Sesi masih terbuka', 'Tutup aplikasi untuk mengganti folder setelah sesi dijeda.')
            return
        folder = QFileDialog.getExistingDirectory(self, "Pilih folder", field.text())
        if folder:
            field.setText(folder)

    def save_settings(self) -> None:
        paths = [Path(f.text()).resolve() for f in self.fields.values() if f.text()]
        for index, first in enumerate(paths):
            for second in paths[index + 1:]:
                if first == second or first in second.parents or second in first.parents:
                    QMessageBox.warning(self, "Folder tumpang tindih", "Pilih folder yang terpisah untuk input, output, dan cetak.")
                    return
        for key, field in self.fields.items():
            self.settings.setValue(key, field.text())
        self.settings.setValue('copies', self.copies.value())
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            logging.error("Gagal menyimpan pengaturan")
            QMessageBox.critical(self, "Gagal menyimpan", "Pengaturan tidak dapat disimpan. Periksa akses folder data aplikasi.")
            return
        try:
            with closing(connect(self.db_path)) as db, db:
                set_setting(db, 'output_folder', self.fields['output'].text())
                set_setting(db, 'input_folder', self.fields['input'].text())
                set_setting(db, 'hot_folder', self.fields['hot_folder'].text())
                set_setting(db, 'staging_folder', self.fields['staging_folder'].text())
                set_setting(db, 'copies', str(self.copies.value()))
        except Exception as exc:
            logging.exception('Gagal menyimpan folder output')
            QMessageBox.critical(self, 'Gagal menyimpan', f'Folder output tidak dapat disimpan: {exc}')
            return
        logging.info("Pengaturan disimpan")
        QMessageBox.information(self, "Tersimpan", "Pengaturan folder telah disimpan.")

    def _start(self, folder: Path, mode: str) -> None:
        try:
            resolved = folder.resolve()
            data = self.data_dir.resolve()
            if resolved == data or resolved in data.parents or data in resolved.parents:
                raise ValueError('Folder input harus terpisah dari data aplikasi.')
            if self.intake.thread and self.intake.thread.is_alive():
                self.intake.resume(mode)
            else:
                self.intake.start(resolved, mode)
            self.monitoring = True
            self.start_button.setEnabled(False)
            self.pause_button.setEnabled(False)
            self.status_label.setText('Pemantauan aktif — tunggu pembacaan awal selesai sebelum mengambil foto')
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, 'Tidak dapat memulai', str(exc))

    def start_monitoring(self) -> None:
        folder = self.fields['input'].text()
        if not folder:
            QMessageBox.warning(self, 'Folder input', 'Pilih dan simpan folder input terlebih dahulu.')
            return
        if folder != str(self.settings.value('input', '')):
            QMessageBox.warning(self, 'Pengaturan belum disimpan', 'Simpan pengaturan folder terlebih dahulu.')
            return
        answer = QMessageBox.question(self, 'Foto yang sudah ada',
            'Proses foto yang sudah ada atau masuk saat pause?\n\nYa: proses. Tidak: abaikan. Batal: kembali.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Cancel:
            return
        self._start(Path(folder), 'process' if answer == QMessageBox.StandardButton.Yes else 'ignore')

    def recover_monitoring(self, folder: str) -> None:
        self._start(Path(folder), 'recover')

    def pause_monitoring(self) -> None:
        try:
            self.intake.pause()
        except OSError as exc:
            QMessageBox.warning(self, 'Gagal pause', str(exc))
            return
        self.monitoring = False
        self.start_button.setEnabled(True)
        self.pause_button.setEnabled(False)
        self.status_label.setText('Penerimaan dijeda; foto yang sudah diterima tetap diperiksa.')

    def intake_error(self, message: str) -> None:
        self.intake.stop()
        self.monitoring = False
        self.start_button.setEnabled(True)
        self.pause_button.setEnabled(False)
        self.status_label.setText('Pemantauan berhenti karena kesalahan.')
        QMessageBox.warning(self, 'Kesalahan pemantauan', message)

    def intake_ready(self) -> None:
        self.pause_button.setEnabled(True)
        self.status_label.setText('Siap — pemantauan aktif')

    def processing_error(self, message: str) -> None:
        QMessageBox.warning(self, 'Pemrosesan berhenti', message)

    def print_error(self, message: str) -> None:
        self.print_start.setEnabled(True)
        self.print_pause.setEnabled(False)
        self.print_status.setText('Pengiriman dijeda karena kesalahan; periksa daftar percobaan.')
        QMessageBox.warning(self, 'Pengiriman berhenti', message)

    def print_folders(self):
        with closing(connect(self.db_path)) as db:
            hot, stage = get_setting(db, 'hot_folder'), get_setting(db, 'staging_folder')
            excluded = [self.data_dir, get_setting(db, 'input_folder'), get_setting(db, 'output_folder')]
        return validate_folders(hot, stage, excluded)

    def start_printing(self) -> None:
        try:
            for key, field in self.fields.items():
                if field.text() != str(self.settings.value(key, '')):
                    raise ValueError('Simpan pengaturan folder sebelum memulai pengiriman.')
            if self.copies.value() != int(self.settings.value('copies', 1)):
                raise ValueError('Simpan jumlah salinan sebelum memulai pengiriman.')
            hot, _ = self.print_folders()
            if QMessageBox.question(self, 'Mulai pengiriman', f'Pastikan HFP berjalan dan {hot} adalah folder printer 4 × 6 yang menghasilkan satu cetakan per file. Lanjutkan?', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            if not self.printer.thread or not self.printer.thread.is_alive():
                self.printer.start()
            self.printer.resume()
            self.print_start.setEnabled(False)
            self.print_pause.setEnabled(True)
            self.print_status.setText('Pengiriman aktif. Status fisik printer tidak diketahui aplikasi.')
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Pengiriman belum siap', str(exc))

    def pause_printing(self) -> None:
        self.printer.pause()
        self.print_start.setEnabled(True)
        self.print_pause.setEnabled(False)
        self.print_status.setText('Pengiriman dijeda; file yang sudah diserahkan tetap di HFP.')

    def selected_id(self, table):
        rows = table.selectionModel().selectedRows()
        row = rows[0].row() if rows else -1
        return table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 and table.item(row, 0) else None

    def resolve_attempt(self) -> None:
        self.decide_attempt('resolve')

    def retry_attempt(self) -> None:
        self.decide_attempt('retry')

    def decide_attempt(self, action: str) -> None:
        attempt_id = self.selected_id(self.attempts)
        if not attempt_id:
            QMessageBox.information(self, 'Pilih percobaan', 'Pilih percobaan yang gagal atau perlu pemeriksaan.')
            return
        text = ('Periksa HFP, antrean printer, dan hasil fisik. Mengirim ulang dapat menyebabkan cetak ganda. Lanjutkan?' if action == 'retry' else 'Pastikan percobaan sudah diperiksa dan ditangani. Tandai ditangani?')
        if QMessageBox.question(self, 'Konfirmasi tindakan', text, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            with closing(connect(self.db_path)) as db:
                if action == 'retry':
                    hot, stage = self.print_folders()
                else:
                    hot, stage = Path('.'), Path('.')
                retry_or_resolve(db, attempt_id, action, hot, stage)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, 'Tindakan gagal', str(exc))

    def reprint_job(self) -> None:
        job_id = self.selected_id(self.table)
        if not job_id:
            QMessageBox.information(self, 'Pilih foto', 'Pilih foto yang ingin dicetak ulang.')
            return
        if QMessageBox.question(self, 'Cetak ulang', 'Buat satu pengiriman tambahan? Tindakan ini dapat menghasilkan cetakan ganda.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            hot, stage = self.print_folders()
            with closing(connect(self.db_path)) as db:
                reprint(db, job_id, hot, stage)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, 'Cetak ulang gagal', str(exc))

    def retry_processing(self) -> None:
        job_id = self.selected_id(self.table)
        if not job_id:
            QMessageBox.information(self, 'Pilih foto', 'Pilih foto yang gagal diproses terlebih dahulu.')
            return
        try:
            with closing(connect(self.db_path)) as db, db:
                cursor = db.execute("UPDATE jobs SET status=CASE WHEN output_path IS NULL THEN 'ACCEPTED' ELSE 'PROCESSING' END,error_message=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='PROCESSING_FAILED'", (job_id,))
                if not cursor.rowcount:
                    QMessageBox.information(self, 'Tidak perlu dicoba ulang', 'Pilih foto dengan status proses gagal.')
        except Exception as exc:
            QMessageBox.warning(self, 'Gagal mencoba ulang', str(exc))

    def refresh_jobs(self) -> None:
        try:
            selected_job, selected_attempt = self.selected_id(self.table), self.selected_id(self.attempts)
            with closing(connect(self.db_path)) as db:
                rows = db.execute('SELECT id,source_path,status,error_message,output_path,created_at FROM jobs ORDER BY rowid DESC LIMIT 100').fetchall()
                attempts = db.execute('SELECT a.*,j.source_path FROM print_attempts a JOIN jobs j ON j.id=a.job_id ORDER BY a.rowid DESC LIMIT 100').fetchall()
            self.table.clearSelection()
            self.table.setRowCount(len(rows))
            labels = {'DETECTED': 'Terdeteksi', 'VALIDATING': 'Diperiksa', 'ACCEPTED': 'Menunggu proses', 'PROCESSING': 'Diproses', 'READY': 'Output siap', 'QUEUED': 'Lihat pengiriman', 'FAILED': 'Input gagal', 'PROCESSING_FAILED': 'Proses gagal'}
            for i, row in enumerate(rows):
                values = (Path(row['source_path']).name, labels.get(row['status'], row['status']), row['error_message'] or '', row['output_path'] or '', row['created_at'])
                for j, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if j == 0:
                        item.setData(Qt.ItemDataRole.UserRole, row['id'])
                    self.table.setItem(i, j, item)
                if row['id'] == selected_job:
                    self.table.selectRow(i)
            self.attempts.clearSelection()
            self.attempts.setRowCount(len(attempts))
            status_labels = {'QUEUED': 'Menunggu', 'PREPARING': 'Disiapkan', 'SUBMITTING': 'Mengirim', 'SUBMITTED': 'Diserahkan', 'FAILED': 'Gagal sebelum kirim', 'UNKNOWN': 'Perlu pemeriksaan', 'RESOLVED': 'Ditangani'}
            for i, row in enumerate(attempts):
                values = (Path(row['source_path']).name, str(row['copy_number']), status_labels.get(row['status'], row['status']), row['destination'] or '', row['details'] or '')
                for j, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if j == 0:
                        item.setData(Qt.ItemDataRole.UserRole, row['id'])
                    self.attempts.setItem(i, j, item)
                if row['id'] == selected_attempt:
                    self.attempts.selectRow(i)
        except Exception:
            logging.exception('Gagal membaca antrean')

    def closeEvent(self, event) -> None:
        self.timer.stop()
        self.intake.stop()
        self.processor.stop()
        self.printer.stop()
        super().closeEvent(event)
