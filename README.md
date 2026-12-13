# Photobooth MVP

Aplikasi Windows 11 untuk proyek photobooth. Tahap ini menyediakan pemantauan JPEG, pemrosesan dengan satu template contoh, dan antrean penyerahan ke hot folder. Editor template akan dikerjakan pada tahap berikutnya.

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
3. Foto baru diperiksa dan disalin ke folder `originals` di lokasi data aplikasi. Setelah diproses dengan template contoh 4 × 6, status menjadi **Output siap**. Foto rusak atau tidak stabil ditandai gagal setelah batas waktu.
4. **Pause penerimaan** menghentikan penerimaan baru; foto yang sudah tercatat tetap diperiksa selama aplikasi berjalan. Saat dilanjutkan, tentukan apakah foto selama jeda akan diproses.
5. Jika aplikasi ditutup saat pemantauan aktif, sesi dipulihkan dan folder dipindai saat aplikasi dibuka lagi. File yang sudah dihapus atau ditimpa tidak dapat ditemukan kembali.

Template contoh menghasilkan foto portrait 1200 × 1800 piksel dengan bingkai sederhana. Foto yang diterima sebelum tahap ini dan belum memiliki template otomatis memakai template contoh. Hasil disimpan di folder output yang dipilih, atau `output` di lokasi data aplikasi bila belum dipilih. Gunakan drive lokal NTFS untuk output. Jika pemrosesan gagal, pilih job dan gunakan tombol coba ulang; jika file tujuan sudah ada atau hasil pemulihan berbeda, aplikasi tidak menimpanya. Pemeriksaan kestabilan mengurangi, tetapi tidak meniadakan, risiko membaca file yang penulisannya berhenti sementara.

## Menyiapkan pengiriman HFP

Pengiriman pada awal aplikasi **dijeda**, termasuk setelah restart. Implementasi sudah diuji dengan folder tiruan; **belum diuji pada komputer operasional, DNP HFP, driver, atau printer**. Lakukan validasi Tahap 0 sebelum penggunaan nyata.

1. Siapkan dan jalankan HFP serta printer. Pilih folder hot folder untuk ukuran **4 × 6 dan printer tertentu**, bukan folder induk HFP. Pastikan HFP menghasilkan satu cetakan per file dan tidak menambahkan border kedua.
2. Buat folder staging lokal terpisah di volume yang sama dengan hot folder, **di luar seluruh folder yang dipantau HFP**. Folder input, output, data aplikasi, hot folder, dan staging harus terpisah. Pastikan rename dari staging terdeteksi HFP pada instalasi nyata.
3. Pilih folder HFP dan staging di aplikasi, atur jumlah salinan 1–10, lalu simpan. Jumlah salinan dicatat saat foto ditemukan; mengubahnya berlaku untuk foto berikutnya. Foto lama memakai jumlah yang sudah tercatat.
4. Tekan **Mulai pengiriman cetak** setelah memastikan HFP siap. Foto dengan output siap masuk antrean; setiap salinan diserahkan sebagai file dan percobaan terpisah. **Pause pengiriman** tidak menarik kembali file yang sudah diserahkan.
5. Status **Diserahkan** hanya berarti file dipindahkan ke folder HFP, bukan bukti HFP memprosesnya atau hasil fisik tercetak. Pantau HFP dan printer secara langsung.
6. Jika status **Perlu pemeriksaan**, periksa HFP, antrean printer, arsip, dan cetakan fisik. Pilih **Tandai ditangani** atau **Kirim ulang percobaan** setelah pemeriksaan. Pengiriman ulang dapat mencetak ganda. Untuk salinan tambahan, pilih foto dan gunakan **Cetak ulang foto**.

Folder tujuan tiap percobaan tersimpan saat antrean dibuat. Mengganti pengaturan tidak mengalihkan percobaan yang sudah mengantre. Aplikasi tidak memantau status fisik printer, dan tidak otomatis mengirim ulang percobaan yang sudah diserahkan atau belum pasti.

Pengujian pengembang: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
