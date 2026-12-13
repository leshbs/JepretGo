# Photobooth MVP

Aplikasi Windows 11 untuk proyek photobooth. Tahap ini menyediakan pengaturan folder, pemantauan JPEG, antrean SQLite, salinan original, log, dan pencegahan dua aplikasi berjalan bersamaan. Editor, pemrosesan frame, dan cetak akan dikerjakan pada tahap berikutnya.

## Persiapan pengembang

Gunakan Python 3.14 64-bit. Di PowerShell pada folder proyek:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

`PySide6-Essentials` menyediakan modul Qt yang dibutuhkan tahap ini. Versi dependensi untuk lingkungan Windows pengembangan dikunci dalam `requirements.txt`; instalasi dan integrasi printer pada komputer operasional masih perlu diverifikasi. Data aplikasi dan log disimpan pada lokasi data lokal pengguna yang ditampilkan di jendela, bukan di repositori. Jangan menggunakan folder input, output, atau hot folder yang saling tumpang tindih. Kode antarmuka dan startup berada di `app/`; modul pemantauan input, pemrosesan gambar, pengiriman, dan database ditambahkan saat tahap terkait dikerjakan.

Lihat [daftar pekerjaan](TODO_Pengembangan_Photobooth_MVP.md) dan [catatan tahap 0](Tahap_0_Catatan_Persiapan.md).

## Menjalankan pemantauan

1. Pilih dan simpan folder input yang berbeda dari folder data aplikasi, output, dan hot folder. Gunakan folder JPEG lokal dengan nama file unik.
2. Pilih **Mulai / lanjutkan pemantauan**, lalu pilih apakah foto yang sudah ada perlu diproses. Tunggu status **Siap** sebelum mengambil foto.
3. Foto baru diperiksa, disalin ke folder `originals` di lokasi data aplikasi, dan muncul sebagai **Diterima**. Foto rusak atau tidak stabil ditandai **Gagal** setelah batas waktu.
4. **Pause penerimaan** menghentikan penerimaan baru; foto yang sudah tercatat tetap diperiksa selama aplikasi berjalan. Saat dilanjutkan, tentukan apakah foto selama jeda akan diproses.
5. Jika aplikasi ditutup saat pemantauan aktif, sesi dipulihkan dan folder dipindai saat aplikasi dibuka lagi. File yang sudah dihapus atau ditimpa tidak dapat ditemukan kembali.

Job menyimpan jumlah salinan awal satu dan kolom versi template; versi template masih kosong karena template baru dibuat pada tahap berikutnya. Foto yang sudah diterima belum diproses atau dicetak. Pemeriksaan kestabilan mengurangi, tetapi tidak meniadakan, risiko membaca file yang penulisannya berhenti sementara. Validasi nyata dengan aplikasi tethering dan perangkat operasional masih diperlukan.

Pengujian pengembang: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
