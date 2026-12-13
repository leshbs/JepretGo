# To-do List Pengembangan Photobooth MVP

**Dasar:** [Rancangan Implementasi Photobooth MVP — Optimasi](Rancangan_Implementasi_Photobooth_MVP_Optimasi.md)  
**Tujuan:** aplikasi Windows offline yang menerima JPEG dari tethering, membuat foto ber-frame, lalu menyerahkannya ke DNP Hot Folder Print (HFP).

## Cara menggunakan daftar ini

- Kerjakan tahap secara berurutan; beberapa pekerjaan UI dan dokumentasi dapat berjalan bersamaan setelah fondasinya tersedia.
- Centang pekerjaan setelah selesai dan catat versi perangkat lunak serta hasil pemeriksaannya.
- Mulai dari jalur lengkap satu foto hingga tercetak, lalu lengkapi editor dan ketahanan aplikasi.
- Ukuran default 4 × 6 inci; ukuran lain atau custom hanya dikirim ke jalur cetak yang sudah terbukti cocok dengan media dan printer.

## Tahap 0 — Keputusan dan persiapan perangkat

- [ ] Catat spesifikasi laptop, kamera, printer, firmware, driver, HFP, dan aplikasi tethering yang digunakan.
- [ ] Tentukan lokasi folder input, data aplikasi, staging, dan folder HFP; pastikan tidak saling tumpang tindih.
- [ ] Atur tethering agar menyimpan JPEG dengan nama unik dan tidak menimpa foto sebelumnya.
- [ ] Hubungkan printer, pasang driver dan HFP, lalu pilih folder sesuai ukuran media dan printer.
- [ ] Cetak satu foto langsung melalui HFP; periksa ukuran, orientasi, crop, warna, dan jumlah salinan.
- [ ] Uji penyerahan dari staging di volume yang sama melalui rename ke hot folder; pastikan HFP mendeteksinya.
- [ ] Pastikan pengaturan HFP menghasilkan satu salinan per file untuk strategi jumlah salinan aplikasi.
- [ ] Tentukan ukuran media selain 4 × 6 yang benar-benar tersedia, volume sesi, kebutuhan salinan, dan kebijakan backup foto.
- [ ] Catat hasil dan kendala; selesaikan masalah integrasi perangkat sebelum mengandalkan jalur HFP.

**Selesai jika:** satu JPEG dari alur tethering dapat dicetak melalui HFP dengan konfigurasi perangkat yang terdokumentasi. Jika perangkat belum tersedia, pekerjaan perangkat tetap terbuka; pengembangan dapat memakai folder tiruan tanpa mengklaim integrasi cetak sudah tervalidasi.

## Tahap 1 — Menyiapkan proyek

- [x] Buat repositori proyek, README, dan aturan agar foto, database, output, serta konfigurasi lokal tidak ikut masuk repositori.
- [x] Siapkan Python, virtual environment, PySide6, Pillow, watchdog, dan PyInstaller.
- [ ] Verifikasi versi dependensi pada Windows komputer operasional; versi untuk komputer pengembangan sudah dikunci.
- [x] Siapkan struktur awal UI; modul input, pemrosesan, pengiriman, dan database ditambahkan sesuai tahapnya.
- [x] Buat jendela aplikasi dasar, penyimpanan konfigurasi lokal, dan log berotasi.
- [x] Cegah dua instance aplikasi mengelola data dan antrean yang sama secara bersamaan.
- [x] Catat cara menjalankan aplikasi dan menyiapkan lingkungan pengembangan.

**Selesai jika:** aplikasi dasar dapat dibuka dan ditutup, konfigurasi tersimpan, dan petunjuk setup dapat diikuti.

## Tahap 2 — Antrean dan input foto

- [x] Buat database SQLite beserta tabel pengaturan, versi template, job, dan percobaan cetak.
- [x] Simpan status job dan transisi penting dalam transaksi; gunakan koneksi database yang sesuai untuk masing-masing thread.
- [x] Tambahkan pengaturan folder input dan tombol mulai/hentikan pemantauan.
- [x] Pantau event create, move, dan change untuk JPG/JPEG; tambahkan scan berkala dan scan pemulihan.
- [x] Gabungkan event berulang untuk satu kandidat path yang masih ditulis.
- [x] Tunggu ukuran dan waktu modifikasi stabil, validasi JPEG, serta jadwalkan ulang file yang belum siap tanpa memblokir file lain.
- [x] Tetapkan timeout dan tampilkan kesalahan bila file tidak stabil atau rusak.
- [x] Hubungkan snapshot versi template contoh dan jumlah salinan saat job ditemukan; job lama tanpa template memakai versi contoh saat pembaruan.
- [x] Salin original ke penyimpanan aplikasi melalui file sementara; periksa perubahan sumber sebelum dan sesudah penyalinan.
- [x] Tetapkan identitas file setelah stabil dan gunakan constraint unik untuk mencegah job ganda.
- [x] Buat pilihan file lama saat memulai sesi dan pilihan menangani file yang masuk selama pause.
- [x] Pulihkan sesi dan pindai file yang masih tersedia setelah aplikasi dibuka kembali.

**Selesai jika:** foto baru tercatat sekali, file lambat/rusak ditangani, dan job yang belum selesai dapat dilanjutkan setelah restart. Identitas file mengandalkan asumsi nama unik dari tethering.

## Tahap 3 — Pemrosesan gambar awal

- [x] Buat format konfigurasi template internal dan versi template yang tidak diubah setelah dipakai job.
- [x] Buat satu template contoh 4 × 6 sebagai bekal prototipe.
- [x] Baca foto original, terapkan orientasi EXIF, dan konversi warna sesuai kebutuhan output.
- [x] Implementasikan crop/resize foto dengan mode cover dan contain.
- [x] Gabungkan foto dan desain dengan pilihan frame di depan atau foto di depan.
- [x] Export JPEG melalui file sementara lalu simpan sebagai output unik di luar folder HFP.
- [x] Catat path output dan status job di SQLite; simpan original.
- [x] Jalankan pemrosesan di worker agar UI tetap responsif; cache frame dipertimbangkan setelah pengukuran performa.

**Selesai jika:** satu foto yang masuk otomatis menghasilkan JPEG ber-frame yang sesuai template contoh tanpa intervensi operator.

## Tahap 4 — Penyerahan cetak dan pemulihan

- [x] Tambahkan pengaturan folder HFP untuk ukuran dan printer yang dipilih.
- [x] Buat worker pengiriman terpisah dengan antrean FIFO berdasarkan urutan penyerahan aplikasi.
- [x] Untuk setiap salinan, salin output ke staging dengan nama unik, lalu catat percobaan `SUBMITTING` sebelum file terlihat oleh HFP.
- [x] Rename file ke folder tujuan tanpa menimpa file lain; setelah berhasil catat `SUBMITTED`. Perilaku deteksi HFP nyata masih perlu diuji.
- [x] Simpan setiap salinan sebagai percobaan terpisah; verifikasi konfigurasi HFP satu cetak per file masih tertunda pada komputer operasional.
- [x] Tangani kesalahan sebelum penyerahan dengan retry yang aman; pertahankan original dan output.
- [x] Setelah restart, tandai `SUBMITTING` yang tidak pasti sebagai `UNKNOWN` dan jangan kirim ulang otomatis.
- [x] Tampilkan bahwa `SUBMITTED` berarti file diserahkan, bukan konfirmasi hasil cetak fisik.
- [x] Sediakan tindakan operator untuk menandai kasus sudah ditangani atau mengirim ulang setelah pemeriksaan.
- [x] Tambahkan pause/resume pengiriman dan reprint sebagai percobaan baru dengan peringatan kemungkinan cetak ganda.
- [ ] Validasi keseluruhan jalur dengan HFP, media, dan printer pada komputer operasional.

**Selesai jika:** satu foto berjalan dari folder input hingga HFP, dan gangguan pada saat penyerahan tidak menyebabkan pengiriman ulang otomatis yang meragukan.

## Tahap 5 — Editor template dan ukuran fleksibel

- [ ] Buat daftar template: impor, ubah nama, duplikasi, simpan, dan aktifkan template.
- [ ] Dukung desain PNG transparan, PNG opak, dan JPG.
- [ ] Sediakan preset ukuran cetak, orientasi portrait/landscape, dan ukuran custom dalam inci atau milimeter.
- [ ] Gunakan 4 × 6 inci dan 300 PPI sebagai default; hitung dimensi output pixel dari ukuran dan resolusi yang dipilih.
- [ ] Tampilkan pilihan **Fit** dan **Fill** bila rasio desain berbeda dari kanvas; jangan meregangkan desain.
- [ ] Buat satu area foto yang dapat digeser, di-resize, dan di-reset; sediakan pilihan mengunci rasio area.
- [ ] Batasi area foto ke dalam kanvas dan cegah ukuran nol.
- [ ] Sediakan cover/contain untuk foto serta pilihan urutan layer sesuai jenis desain.
- [ ] Tampilkan preview menggunakan foto contoh dan mesin rendering yang sama dengan hasil akhir.
- [ ] Simpan koordinat relatif, ukuran kanvas, resolusi, mode gambar, desain, dan orientasi sebagai versi template.
- [ ] Pastikan perubahan template hanya berlaku untuk job yang baru ditemukan; pertahankan versi yang masih digunakan job lama.
- [ ] Cegah pengiriman ukuran yang belum dipetakan ke folder HFP/media yang cocok; tampilkan tindakan yang perlu dilakukan operator.

**Selesai jika:** operator dapat membuat template dari desain sendiri tanpa mengedit konfigurasi, hasil sesuai preview, dan ukuran khusus tidak otomatis dianggap didukung printer.

## Tahap 6 — Dashboard dan operasional

- [ ] Buat halaman Sesi berisi status monitoring, template, folder cetak, jumlah antrean, dan daftar pekerjaan.
- [ ] Buat halaman Template serta halaman Pengaturan untuk folder, ukuran, dan jumlah salinan.
- [ ] Tambahkan riwayat job, lokasi original/output, status tiap salinan, dan detail kesalahan.
- [ ] Sediakan tombol mulai sesi, pause penerimaan, pause pengiriman, resume, buka folder, retry aman, dan reprint.
- [ ] Bedakan status siap, diproses, menunggu, diserahkan, gagal, dan perlu pemeriksaan.
- [ ] Tampilkan daftar pemeriksaan HFP dan printer; jangan menyimpulkan printer siap hanya karena folder tersedia.
- [ ] Deteksi folder tidak tersedia dan ruang disk rendah; hentikan penerimaan bila penyimpanan tidak cukup.
- [ ] Pastikan aplikasi tidak menghapus original secara otomatis dan output final tidak berada di hot folder.
- [ ] Tulis petunjuk operator untuk setup, membuka sesi, menangani error, backup, dan menutup sesi.

**Selesai jika:** operator dapat menjalankan sesi dan memahami tindakan yang diperlukan tanpa membuka database atau mengedit file konfigurasi.

## Tahap 7 — Pengujian dan optimasi

- [ ] Uji event watcher berulang, scan cadangan, file yang ditulis lambat, JPEG rusak, dan perubahan sumber saat disalin.
- [ ] Uji EXIF, portrait/landscape, PNG transparan dan opak, kedua layer, cover/contain, Fit/Fill, ukuran preset dan custom.
- [ ] Uji perubahan template saat antrean berjalan dan pastikan job lama menggunakan versi yang tersimpan.
- [ ] Uji pause/resume penerimaan dan pengiriman, pilihan backlog, beberapa salinan, retry, dan reprint.
- [ ] Tutup paksa aplikasi pada tahap validasi, proses, sebelum pengiriman, `SUBMITTING`, dan setelah file terlihat di HFP; periksa pemulihan dan tidak adanya kirim ulang otomatis untuk kasus tidak pasti.
- [ ] Uji folder hilang, disk rendah, HFP berhenti, printer terputus, dan media habis; catat apa yang dapat dan tidak dapat dideteksi aplikasi.
- [ ] Jalankan setidaknya 50 foto berurutan dan simulasi burst; hitung job/output/penyerahan, kegagalan, serta panjang antrean.
- [ ] Ukur p50/p95 dari file stabil ke output dan dari output siap ke penyerahan, pada laptop dan JPEG kamera sebenarnya.
- [ ] Bandingkan hasil dengan sasaran dalam rancangan; optimalkan tahap paling lambat berdasarkan pengukuran, lalu ulangi pemeriksaan yang terdampak.
- [ ] Lakukan uji cetak fisik untuk setiap ukuran/media yang akan didukung; periksa crop, orientasi, margin, warna, dan jumlah salinan.

**Selesai jika:** hasil pengujian dicatat, masalah yang menghalangi sesi diselesaikan, dan batas kemampuan yang tersisa diketahui operator.

## Tahap 8 — Distribusi dan pilot

- [ ] Buat paket Windows menggunakan PyInstaller dan siapkan dependensi serta petunjuk instalasi HFP/driver secara terpisah.
- [ ] Tinjau lisensi dependensi dan kewajiban distribusi sesuai cara aplikasi akan dibagikan.
- [ ] Uji instalasi dan operasional di Windows target yang bersih, termasuk izin folder dan pemulihan setelah restart.
- [ ] Siapkan panduan singkat operator, panduan troubleshooting, dan prosedur backup serta pemulihan data.
- [ ] Jalankan sesi pilot dengan operator, kamera, printer, dan media sebenarnya; catat durasi, kesalahan, serta masukan operator.
- [ ] Perbaiki masalah penghalang dan ulangi pemeriksaan pada bagian yang berubah.
- [ ] Catat versi aplikasi, dependensi, HFP, driver, firmware, dan daftar perangkat/ukuran yang sudah divalidasi.
- [ ] Tetapkan versi rilis pertama dan simpan paket instalasi serta catatan rilis.

**Selesai jika:** operator berhasil menjalankan sesi pilot, pemulihan telah dicoba, dan paket rilis beserta panduan tersedia.

## Di luar cakupan rilis pertama

Cetak langsung ke printer Windows, kontrol shutter/live view, banyak slot foto, cloud/QR, pembayaran, dan multi-printer. Prioritaskan kembali setelah hasil pilot dan kebutuhan perangkat diketahui.
