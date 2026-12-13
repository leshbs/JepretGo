import logging
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings, data_dir: Path):
        super().__init__()
        self.settings = settings
        self.setWindowTitle("Photobooth MVP — Persiapan")
        self.resize(720, 360)
        root = QWidget()
        layout = QVBoxLayout(root)
        title = QLabel("Photobooth MVP")
        title.setStyleSheet("font-size: 22px; font-weight: bold")
        layout.addWidget(title)
        layout.addWidget(QLabel("Tahap persiapan: pengaturan folder. Pemantauan dan cetak belum aktif."))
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
        save = QPushButton("Simpan pengaturan")
        save.clicked.connect(self.save_settings)
        layout.addWidget(save)
        info = QLabel(f"Data aplikasi: {data_dir}")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()
        self.setCentralWidget(root)

    def choose_folder(self, field: QLineEdit) -> None:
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
