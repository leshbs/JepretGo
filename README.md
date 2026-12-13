# Photobooth MVP

Fondasi aplikasi Windows 11 untuk proyek photobooth. Tahap ini menyediakan jendela pengaturan folder, penyimpanan lokal, log, dan pencegahan dua aplikasi berjalan bersamaan. Pemantauan foto, editor dan cetak akan dikerjakan pada tahap berikutnya.

## Persiapan pengembang

Gunakan Python 3.14 64-bit. Di PowerShell pada folder proyek:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

`PySide6-Essentials` menyediakan modul Qt yang dibutuhkan tahap ini. Versi dependensi untuk lingkungan Windows pengembangan dikunci dalam `requirements.txt`; instalasi dan integrasi printer pada komputer operasional masih perlu diverifikasi. Data aplikasi dan log disimpan pada lokasi data lokal pengguna yang ditampilkan di jendela, bukan di repositori. Jangan menggunakan folder input, output, atau hot folder yang saling tumpang tindih. Kode antarmuka dan startup berada di `app/`; modul pemantauan input, pemrosesan gambar, pengiriman, dan database ditambahkan saat tahap terkait dikerjakan.

Lihat [daftar pekerjaan](TODO_Pengembangan_Photobooth_MVP.md) dan [catatan tahap 0](Tahap_0_Catatan_Persiapan.md).
