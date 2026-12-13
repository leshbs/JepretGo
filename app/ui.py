import logging
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QTimer, Signal
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from app.database import connect, get_setting
from app.intake import Intake


class IntakeSignals(QObject):
    error = Signal(str)
    ready = Signal()


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings, data_dir: Path):
        super().__init__()
        self.settings = settings
        self.data_dir = data_dir
        self.db_path = data_dir / 'photobooth.db'
        self.signals = IntakeSignals()
        self.signals.error.connect(self.intake_error)
        self.signals.ready.connect(self.intake_ready)
        self.intake = Intake(self.db_path, data_dir, self.signals.error.emit, self.signals.ready.emit)
        self.monitoring = False
        self.setWindowTitle("Photobooth MVP — Input Foto")
        self.resize(850, 600)
        root = QWidget()
        layout = QVBoxLayout(root)
        title = QLabel("Photobooth MVP")
        title.setStyleSheet("font-size: 22px; font-weight: bold")
        layout.addWidget(title)
        layout.addWidget(QLabel("Foto diterima dan disimpan. Pemrosesan frame dan cetak tersedia pada tahap berikutnya."))
        form = QFormLayout()
        self.fields = {}
        for key, label in (("input", "Folder input kamera"), ("output", "Folder output"), ("hot_folder", "Folder cetak HFP")):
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
        self.status_label = QLabel('Pemantauan berhenti')
        layout.addWidget(self.status_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['Foto', 'Status', 'Keterangan', 'Waktu'])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        info = QLabel(f"Data aplikasi: {data_dir}")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()
        self.setCentralWidget(root)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_jobs)
        self.timer.start(1000)
        self.refresh_jobs()
        with closing(connect(self.db_path)) as db:
            active = get_setting(db, 'session_active') == '1'
            folder = get_setting(db, 'input_folder')
        if active and folder:
            QTimer.singleShot(0, lambda: self.recover_monitoring(folder))

    def choose_folder(self, field: QLineEdit) -> None:
        if self.intake.thread and self.intake.thread.is_alive():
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
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            logging.error("Gagal menyimpan pengaturan")
            QMessageBox.critical(self, "Gagal menyimpan", "Pengaturan tidak dapat disimpan. Periksa akses folder data aplikasi.")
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

    def refresh_jobs(self) -> None:
        try:
            with closing(connect(self.db_path)) as db:
                rows = db.execute('SELECT source_path,status,error_message,created_at FROM jobs ORDER BY rowid DESC LIMIT 100').fetchall()
            self.table.setRowCount(len(rows))
            labels = {'DETECTED': 'Terdeteksi', 'VALIDATING': 'Diperiksa', 'ACCEPTED': 'Diterima', 'FAILED': 'Gagal'}
            for i, row in enumerate(rows):
                values = (Path(row['source_path']).name, labels.get(row['status'], row['status']), row['error_message'] or '', row['created_at'])
                for j, value in enumerate(values):
                    self.table.setItem(i, j, QTableWidgetItem(value))
        except Exception:
            logging.exception('Gagal membaca antrean')

    def closeEvent(self, event) -> None:
        self.timer.stop()
        self.intake.stop()
        super().closeEvent(event)
