import logging
import sqlite3
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox

from app.ui import MainWindow
from app.database import initialize


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("Photobooth")
    app.setApplicationName("Photobooth MVP")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(data_dir / "app.lock"))
        if not lock.tryLock(100):
            QMessageBox.warning(None, "Aplikasi sudah berjalan", "Tutup aplikasi Photobooth yang sedang berjalan sebelum membuka lagi.")
            return 1
        handler = RotatingFileHandler(data_dir / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        initialize(data_dir / "photobooth.db")
    except (OSError, sqlite3.Error) as exc:
        QMessageBox.critical(None, "Penyimpanan tidak tersedia", f"Tidak dapat menyiapkan data aplikasi: {exc}")
        return 1
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    logging.info("Aplikasi dimulai")
    settings = QSettings(str(data_dir / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, data_dir)
    window.show()
    try:
        return app.exec()
    finally:
        logging.info("Aplikasi ditutup")
        logging.shutdown()
        lock.unlock()
