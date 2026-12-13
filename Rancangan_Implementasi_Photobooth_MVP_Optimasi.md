# Rancangan Implementasi Photobooth MVP — Optimasi

**Tanggal:** 13 Desember 2026  
**Status:** usulan rancangan, untuk divalidasi dengan perangkat operasional  
**Dasar:** *Photobooth Automation System — Rancangan Teknis MVP v1.0*

## 1. Ringkasan keputusan

Bangun satu aplikasi desktop Windows 11 yang memantau folder hasil tethering, membuat foto ber-frame dengan satu area foto, dan mengirim hasil ke DNP Hot Folder Print (HFP). Aplikasi bekerja offline dan menyimpan antrean secara lokal. Operator tetap dapat membuat template secara visual tanpa mengedit koordinat atau JSON.

Prioritaskan tiga hal: **alur otomatis yang andal, editor template yang sederhana, dan pemulihan yang aman**. Performa diukur pada laptop, kamera, dan printer yang akan digunakan; angka di bawah adalah target awal, bukan hasil pengukuran.

Perubahan dari rancangan awal:

| Topik | Keputusan baru | Dampak dan batasannya |
|---|---|---|
| Integrasi printer | MVP memakai satu jalur utama: folder cetak HFP 4 × 6 yang dipilih operator. | Integrasi lebih cepat dibuat. Adapter cetak langsung ke Windows ditunda; printer lain masih dapat digunakan **hanya jika** ada software hot-folder yang kompatibel dan sudah diuji. Ini mengurangi cakupan dukungan printer langsung dari rancangan awal. |
| Fondasi antrean | SQLite, identitas job, dan pencatatan pengiriman dibuat sejak prototipe awal. | Perilaku restart dan duplikasi tidak ditambahkan di akhir ketika desain sudah sulit diubah. |
| Pemantauan | Gunakan `watchdog` sebagai pemicu cepat, ditambah pemeriksaan folder berkala dan saat pemulihan. | Event berulang tidak membuat job berulang; event yang terlewat masih bisa ditemukan selama file masih ada. |
| Worker | Satu worker validasi/pemrosesan dan satu worker pengiriman; UI berjalan terpisah. | Lebih sederhana daripada worker per tahap. Pemrosesan dan pengiriman tetap dapat berjalan bersamaan. |
| Template dan aspek rasio | Editor mempertahankan ukuran cetak 4 × 6 inci sebagai default, dengan ukuran kanvas/aspek rasio yang dapat dipilih dari preset media dan opsi rasio khusus. | Fleksibel untuk berbagai desain; ukuran khusus hanya dapat dicetak jika sesuai dengan media/jalur cetak yang tersedia. |
| Status | Bedakan hasil siap, proses penyerahan, sudah diserahkan, dan perlu pemeriksaan. | File yang masuk hot folder tidak otomatis berarti sudah tercetak. |
| Penyimpanan | Simpan snapshot template dan salinan asli per job; simpan output final di luar hot folder. | Job dapat dipulihkan walaupun template diganti dan HFP memindahkan atau menghapus file yang diserahkan. Ada biaya ruang disk tambahan. |

## 2. Tujuan, cakupan, dan asumsi

### Tujuan operasional

1. Operator memilih folder kamera, template, dan folder cetak sekali pada awal sesi.
2. Operator menjalankan EOS Utility atau software tethering yang menyimpan JPEG ke folder lokal.
3. Setiap foto baru diterima, diberi frame, disimpan, dan diserahkan ke jalur cetak tanpa edit manual.
4. Operator dapat melihat antrean, mem-pause, memulihkan kegagalan, dan mencetak ulang secara sengaja.

### Masuk MVP

- Windows 11, satu komputer, satu sesi aktif, satu printer/jalur cetak aktif.
- Input JPG/JPEG; foto asli disimpan dan tidak pernah dihapus otomatis.
- Template PNG transparan, PNG opak, atau JPG; satu area foto; portrait dan landscape.
- Output JPG berdasarkan ukuran cetak/rasio yang dipilih. Default 4 × 6 inci: 1200 × 1800 atau 1800 × 1200 piksel pada 300 PPI.
- Daftar template, duplikasi, aktivasi, editor visual, dan preview dengan foto contoh.
- Dashboard, pengaturan folder dan jumlah salinan, antrean, riwayat, pause/resume, retry aman, dan reprint.
- HFP sebagai jalur cetak utama; instalasi dan konfigurasi HFP/driver dilakukan terpisah.
- Pemulihan job yang belum diserahkan dan peringatan untuk pengiriman yang hasilnya tidak pasti.

### Ditunda

Kontrol kamera/live view, multi-slot, AI/filter, cloud/QR, pembayaran, multi-printer, cetak langsung ke Windows, dan editor desain lengkap. Template tidak bisa diputar per area pada versi pertama. Bila dukungan langsung untuk printer Windows selain DNP wajib sejak peluncuran, tambahkan adapter tersebut sebagai pekerjaan tersendiri dan uji dengan driver sasaran sebelum menyebutnya didukung.

### Asumsi yang perlu divalidasi

- Kamera dan aplikasi tethering bisa menyimpan JPEG lokal dengan **nama unik** dan tidak menimpa file selama sesi. Folder input terpisah dari output, staging, dan hot folder.
- HFP, driver, firmware, media, serta folder 4 × 6 printer yang tepat telah diuji pada perangkat nyata. HFP harus dijalankan oleh operator.
- Pengaturan HFP untuk satu file menghasilkan satu salinan pada konfigurasi yang dipilih. Jika versi/perangkat tidak berperilaku demikian, mekanisme jumlah salinan di bawah harus disesuaikan sebelum digunakan.
- Input, data aplikasi, dan hot folder memakai drive lokal yang stabil; hindari folder cloud/network untuk MVP. Staging penyerahan dan hot folder harus berada pada volume yang sama untuk proses rename yang direncanakan.
- Aplikasi tidak mengetahui secara andal kapan kertas benar-benar keluar dan tidak mengklaim status printer online hanya karena folder tersedia.

## 3. Alur pengguna

### Persiapan pertama

1. Hubungkan kamera dan printer. Konfigurasikan tethering agar menyimpan JPG/JPEG dengan nama unik.
2. Jalankan HFP dan driver; tentukan ukuran 4 × 6, printer, warna, scaling, dan folder ukuran/printer yang benar. Lakukan uji cetak.
3. Pilih folder input, lokasi data aplikasi, dan folder cetak HFP di aplikasi. Pastikan ketiganya tidak saling tumpang tindih.
4. Impor desain; atur posisi dan ukuran area foto, urutan layer, serta cover/contain. Lihat preview dengan foto contoh dan simpan.
5. Pilih template aktif dan jumlah salinan. Dashboard menampilkan ringkasan dan daftar pemeriksaan HFP/printer; operator memastikan kondisi siap.

### Sesi harian

Tekan **Mulai sesi**, tunggu status **Siap**, kemudian ambil foto. Dashboard menampilkan jumlah menunggu, diproses, siap dikirim, telah diserahkan, dan perlu pemeriksaan. Operator dapat membuka hasil atau mencetak ulang satu job secara sengaja.

Pada awal sesi baru, aplikasi menampilkan pilihan untuk foto yang sudah ada: **abaikan file lama** sebagai default, atau **proses file lama** setelah operator melihat daftar. Tunggu pembacaan awal selesai sebelum mengambil foto agar batas awal sesi jelas. Jangan memproses ulang seluruh folder lama secara diam-diam.

**Pause penerimaan** menghentikan pembuatan job baru; job yang sudah diterima tetap dilanjutkan. Saat resume, aplikasi menawarkan file yang muncul selama pause untuk diproses atau diabaikan. **Pause pengiriman** menghentikan penyerahan berikutnya; file yang sudah diserahkan ke HFP tetap berada di luar kendali aplikasi. Mengganti template hanya memengaruhi job yang baru ditemukan setelah template diaktifkan.

## 4. Arsitektur minimum

```text
Kamera → Software tethering → Folder input
                                  │
                        Watcher + scan berkala
                                  │
                  SQLite: identitas job + snapshot template
                                  │
                   Worker validasi & proses foto
                                  │
                    Original tersimpan + output JPG
                                  │
                    Antrean pengiriman di SQLite
                                  │
                  Worker cetak → staging → HFP 4×6
                                                │
                                         Driver → printer

UI ↔ database / sinyal worker; UI tidak memproses foto atau menunggu printer.
```

- Satu proses aplikasi; cegah dua instance aplikasi berjalan bersamaan.
- Gunakan **PySide6** untuk UI/editor, **Pillow** untuk pemrosesan, **watchdog** untuk event, **SQLite** untuk status/riwayat, `logging` untuk log, dan **PyInstaller** untuk paket Windows. Kunci versi yang benar-benar lolos pengujian bersama.
- Satu worker memvalidasi dan memproses foto secara berurutan; satu worker lain mengirim hasil secara berurutan. Gunakan antrean persisten di SQLite sebagai sumber kebenaran, bukan antrean di memori saja. Tiap thread memiliki koneksi SQLite sendiri; transaksi singkat dan UI diperbarui melalui sinyal Qt.
- Jangan membuat event bus, sistem plugin, atau banyak kelas adapter sebelum diperlukan. Pisahkan fungsi `submit_to_hot_folder` dari pemroses agar adapter lain dapat ditambahkan kemudian.
- UI ringkas: **Sesi** (dashboard dan antrean), **Template** (daftar/editor), dan **Pengaturan** (input, output, HFP, salinan). Riwayat dapat berupa tab di Sesi.

## 5. Penerimaan file dan pencegahan duplikasi

1. Watcher menerima event create/move/change; pemindaian berkala, saat resume, dan setelah restart memeriksa file yang mungkin terlewat. Jadwalkan misalnya setiap 10 detik, dapat disesuaikan setelah pengukuran. Event hanya petunjuk, bukan bukti file selesai.
2. Untuk setiap kandidat, normalisasi path; tunggu ukuran dan waktu modifikasi tidak berubah selama dua pemeriksaan berjarak sekitar 1 detik. Pastikan bisa dibuka sebagai JPEG. File belum stabil dijadwalkan ulang tanpa memblokir foto berikutnya; tetapkan timeout awal, misalnya 60 detik, lalu tampilkan kesalahan dan opsi retry.
3. Catat satu job kandidat dan versi template aktif ketika path pertama ditemukan, sebelum antrean pemrosesan menunggu. Selama kandidat masih ditulis, gabungkan event berikutnya untuk path yang sama ke job kandidat itu, meskipun ukuran dan timestamp berubah; hanya satu kandidat aktif per path. Revisi template berikutnya digunakan untuk kandidat baru; pekerjaan lama tetap menggunakan snapshot lama. Kandidat yang baru ditemukan setelah aplikasi mati/pause memakai template aktif saat ditemukan, karena waktu perubahan template saat aplikasi tidak berjalan tidak dapat diketahui.
4. Setelah stabil, simpan salinan asli ke folder data job melalui file sementara, periksa kembali identitas sumber sebelum dan sesudah penyalinan, lalu validasi salinan. Jika sumber berubah, buang file sementara dan ulangi. File asli pada folder kamera tidak diubah.
5. Setelah stabil dan salinan tervalidasi, tetapkan identitas sumber berupa path ternormalisasi, ukuran, dan waktu modifikasi; gunakan constraint unik serta transaksi untuk mencegah job ganda akibat event berulang. Saat scan menemukan identitas yang sudah diterima atau termasuk baseline file lama yang diabaikan, jangan buat job baru. Identitas ini bukan bukti sempurna: penimpaan file dengan path, ukuran, dan timestamp identik tidak dapat dibedakan. Karena itu nama unik dari tethering adalah syarat operasional. File berbeda dengan isi sama tetap dianggap foto berbeda; reprint juga merupakan aksi terpisah, bukan job input baru.
6. Stabilitas ukuran dan JPEG yang dapat dibuka mengurangi risiko pembacaan prematur, tetapi tidak menjamin semua software tethering sudah selesai menulis. Uji dengan software dan file kamera sebenarnya; jika ada mekanisme penamaan sementara/rename dari tethering, utamakan sinyal selesainya.

Saat aplikasi mati, pada pembukaan ulang pulihkan sesi yang tercatat dan pindai folder untuk menemukan file yang belum tercatat. File yang dihapus atau ditimpa ketika aplikasi mati tidak bisa dipulihkan dari watcher. Gunakan pilihan file lama di awal sesi baru untuk mengendalikan backlog.

## 6. Template visual dan pemrosesan gambar

### Editor

- Impor desain lalu pilih orientasi dan ukuran kanvas. Sediakan preset media umum yang dikonfigurasi (default 4 × 6 inci) serta **Custom** untuk memasukkan lebar dan tinggi dalam inci atau milimeter. Tampilkan rasio hasilnya dan biarkan operator memilih output pixel/PPI melalui satu pengaturan resolusi; default 300 PPI. Custom mengatur kanvas desain dan output, tetapi tidak menjamin printer/HFP dapat mencetak ukuran itu.
- Tampilkan desain dengan skala proporsional. Jika rasio file desain berbeda dari rasio kanvas, beri pilihan yang jelas: **Fit** (seluruh desain terlihat, ruang sisa diisi latar) atau **Fill** (kanvas terisi, tepi desain mungkin terpotong). Jangan pernah meregangkan desain tanpa proporsi. Untuk desain PNG transparan, area kosong tetap transparan bila Fit dipilih.
- Satu kotak area foto: drag, resize dengan handle, dan reset ke posisi awal. Batasi kotak pada kanvas dan cegah area berukuran nol. Kunci rasio area foto secara opsional saat resize; rasio bebas menjadi pilihan default agar layout fleksibel.
- **Frame di depan:** foto digambar di bawah desain. Cocok untuk PNG transparan; beri peringatan bila gambar opak karena foto dapat tertutup.
- **Foto di depan:** desain menjadi background, foto diletakkan di atasnya. Cocok untuk JPG atau PNG opak; bagian desain yang tertutup kotak memang tidak akan terlihat.
- **Cover** sebagai default: potong dari tengah hingga area penuh. **Contain:** tampilkan seluruh foto, isi ruang kosong dengan warna latar yang dipilih/default putih. Preview menggunakan fungsi rendering yang sama dengan hasil final.
- Simpan posisi sebagai koordinat relatif 0–1 agar tidak bergantung pada ukuran tampilan editor. Simpan desain dan konfigurasi sebagai **versi yang tidak diubah**; setiap perubahan membuat versi baru. Jika template dihapus dari daftar, versi yang dipakai job masih disimpan.

### Pipeline

1. Buka salinan foto, terapkan EXIF orientation, konversi warna ke RGB; baca ukuran kanvas dan resolusi dari snapshot template.
2. Ubah koordinat relatif menjadi piksel berdasarkan ukuran output yang dipilih, lalu crop/resize sesuai mode.
3. Komposisikan foto dan frame sesuai urutan layer. Untuk PNG pertahankan alpha hingga komposisi selesai.
4. Export JPEG RGB kualitas awal 90–95, 300 PPI, melalui file sementara di folder output yang sama, lalu rename ke nama final unik. Simpan path dan status READY setelah file final valid.
5. Gunakan sRGB sebagai asumsi awal; catat kebijakan profil warna dan verifikasi cetak dengan driver/HFP. Tidak menjanjikan kecocokan warna layar dan hasil cetak.

Untuk performa, cache frame yang sudah diskalakan per versi template selama aplikasi berjalan, decode foto sekali per job bila memungkinkan, dan jangan memproses resolusi output lebih besar dari yang dibutuhkan. Mulai dengan satu worker; tambah paralelisme hanya jika pengukuran menunjukkan perlu dan memori memadai. Kualitas JPEG, metode resize, waktu, dan tampilan cetak diuji dengan foto kamera nyata.

## 7. Pengiriman, jumlah salinan, dan status

### Konfigurasi

Operator memilih **folder HFP untuk ukuran dan printer tertentu**, bukan sekadar folder induk HFP. Untuk ukuran preset, tampilkan hanya ukuran yang telah diverifikasi pada printer/media yang terpasang. Untuk ukuran custom, operator harus memilih ukuran HFP/media yang cocok atau menandai konfigurasi sebagai belum didukung; jangan kirim diam-diam ke folder ukuran yang berbeda. Tentukan secara terpisah folder staging pada volume lokal yang sama, tetapi di luar semua folder yang dipantau HFP. Pastikan folder dapat ditulis; tes cetak dengan versi HFP yang dipakai untuk memastikan rename dari staging terdeteksi.

Pengaturan jumlah salinan aplikasi default **1**. Untuk N salinan, aplikasi membuat N penyerahan terpisah, masing-masing dengan nama unik serta catatan sendiri, memakai output final yang sama. Konfigurasi HFP harus menghasilkan satu cetak per file dan tidak menambahkan border lain; uji asumsi ini terlebih dahulu. Proses tidak mengirim ulang salinan yang sudah pernah diserahkan secara otomatis. Mengubah jumlah salinan hanya berlaku untuk job yang ditemukan sesudah perubahan, karena nilainya disimpan sebagai snapshot job.

### Protokol penyerahan

Untuk setiap salinan:

1. Salin output ke nama sementara unik dalam staging; tutup file dan pastikan penulisan selesai.
2. Catat percobaan dan status `SUBMITTING` di SQLite **sebelum** membuat file terlihat oleh HFP.
3. Rename ke nama JPG unik di folder cetak pada volume yang sama, tanpa menimpa file lain. Validasi perilaku rename dan pendeteksian pada instalasi HFP nyata; bila tidak sesuai, jangan nyatakan integrasi siap produksi.
4. Setelah operasi selesai, catat `SUBMITTED`. Artinya file telah diserahkan ke folder, **bukan** bukti HFP menerima, antrean printer menerima, atau kertas tercetak.

SQLite dan HFP tidak berbagi satu transaksi. Jika aplikasi berhenti setelah `SUBMITTING` dan sebelum hasil tersimpan, statusnya **UNKNOWN** walaupun file mungkin sudah diserahkan; operator perlu memeriksa HFP, antrean printer, arsip, dan hasil fisik sebelum memilih **kirim ulang** atau **tandai sudah ditangani**. Jangan otomatis mengirim ulang `SUBMITTING`, `SUBMITTED`, atau `UNKNOWN`. Tindakan reprint selalu membuat percobaan baru dan menampilkan konsekuensi kemungkinan cetak ganda.

Kegagalan yang pasti terjadi sebelum file terlihat oleh HFP boleh dicoba ulang setelah masalah diperbaiki. Untuk kesalahan yang tidak dapat dipastikan, gunakan `UNKNOWN`. HFP dapat memindahkan atau menghapus file; output final aplikasi tetap disimpan terpisah. HFP/printer offline tidak selalu bisa dideteksi oleh aplikasi: operator memeriksa HFP dan dapat pause pengiriman. Jangan menjanjikan peringatan offline otomatis tanpa integrasi status yang teruji.

## 8. Data dan pemulihan

Contoh struktur di lokasi data yang dapat ditulis pengguna:

```text
PhotoboothData/
  templates/<template_id>/<version>/frame.png + config.json
  originals/<job_id>.jpg
  output/<job_id>.jpg
  staging/                         # di volume sama dengan hot folder
  logs/app.log
  photobooth.db
```

Jika hot folder berada di volume lain, pilih staging terpisah pada volume hot folder tersebut. Jangan menaruh staging, database, original, atau output di folder yang dipantau HFP atau kamera.

SQLite cukup memuat `settings`, `template_versions`, `jobs`, dan `print_attempts`. `jobs` menyimpan ID, identitas sumber, path salinan dan output, versi template, jumlah salinan, status, waktu, serta error. `print_attempts` menyimpan ID percobaan, job, nomor salinan, path tujuan unik, status, waktu, dan hasil tindakan operator. Simpan transisi penting secara transaksional.

| Status job/percobaan | Arti dan tindakan setelah restart |
|---|---|
| DETECTED / VALIDATING | Kandidat tercatat; lanjutkan pemeriksaan sumber jika masih tersedia. |
| PROCESSING | Jika output final valid sudah ada, gunakan; jika tidak, proses ulang dari salinan original. |
| READY / QUEUED | Output siap, belum diserahkan; lanjutkan sesuai pengaturan pause. |
| SUBMITTING | Hasil penyerahan tidak pasti → `UNKNOWN`, periksa manual. |
| SUBMITTED | Sudah diserahkan; jangan kirim ulang otomatis. Hasil fisik belum dipastikan. |
| FAILED | Tampilkan penyebab dan retry bila aman; jangan hapus original/output. |
| UNKNOWN | Butuh keputusan operator; simpan riwayat keputusan. |

Job dengan beberapa salinan merangkum status tiap percobaan; jangan tandai seluruh job diserahkan jika masih ada salinan yang belum dikirim atau berstatus tidak pasti. Urutan FIFO berlaku pada **penyerahan oleh aplikasi**, bukan jaminan urutan cetak fisik HFP/printer.

Sediakan batas ruang disk/peringatan dan log berotasi. Bila ruang tidak cukup untuk salinan original/output, hentikan penerimaan dan tampilkan instruksi; jangan menghapus foto otomatis. Retensi/pembersihan dilakukan operator setelah backup dan sesi selesai.

## 9. Target performa dan cara mengukurnya

Ukur di laptop operasional dengan JPEG asli kamera, template representatif, HFP, printer, dan beban latar seperti penggunaan sesungguhnya. Target awal berikut perlu dikalibrasi setelah baseline; target stabilisasi input adalah trade-off kecepatan dan keamanan file.

| Ukuran | Target awal | Titik ukur |
|---|---:|---|
| Deteksi | < 1 detik untuk mayoritas file | dari event file hingga job tercatat; scan cadangan bisa lebih lambat |
| Tunggu stabil | sekitar 2 detik setelah penulisan terakhir | dua pemeriksaan, bergantung pada interval |
| Proses + export | p95 ≤ 3 detik | dari salinan asli valid hingga output final |
| Serah ke hot folder | p95 ≤ 1 detik ketika antrean kosong | dari output siap hingga operasi penyerahan selesai |
| Akhir tulis → output | p95 ≤ 6 detik ketika tidak ada antrean | termasuk stabilisasi, salinan, dan proses |

Waktu fisik cetak dan antrean HFP diukur terpisah; pada burst, waktu tunggu meningkat jika laju foto melebihi kapasitas. Rekam durasi tiap tahap dan panjang antrean, bukan hanya rata-rata. Jika target gagal, periksa dahulu waktu baca/salin, decode, resize, dan export; optimalkan bottleneck yang terukur. Jangan menaikkan jumlah worker sebelum mengukur CPU, RAM, dan pengaruh pada respons UI.

## 10. Tahapan implementasi

| Tahap | Pekerjaan | Hasil yang harus lolos sebelum lanjut |
|---|---|---|
| 0 — Validasi perangkat | Pasang HFP/driver, tentukan folder 4 × 6 per printer, uji input tethering, hasil fisik, satu file satu salinan, dan rename dari staging. | Satu foto benar-benar tercetak sesuai ukuran dan orientasi. Catat versi Windows, firmware, HFP, dan driver. |
| 1 — Jalur inti | SQLite + status sejak awal; scan/watcher, stabilisasi, identitas file, snapshot template sederhana, simpan original, Pillow export, pengiriman HFP dengan catatan percobaan. | Foto baru menghasilkan satu output dan satu penyerahan otomatis; event ganda dan restart tidak memicu pengiriman ganda. |
| 2 — UI & template | Dashboard, pengaturan, daftar template, editor drag/resize dan preview, preset ukuran, ukuran custom, Fit/Fill untuk desain, cover/contain untuk foto, layer depan/belakang, pilih template aktif. | Operator membuat template PNG/JPG tanpa edit file konfigurasi; preview sama dengan output dan rasio desain tidak terdistorsi. |
| 3 — Operasional | Pause/resume, pilihan backlog, salinan, retry aman, reprint, riwayat, indikator error, penyimpanan dan pemulihan job. | Sesi tetap dapat dipulihkan dan operator memahami status serta langkah koreksinya. |
| 4 — Uji & distribusi | Uji beban dan gangguan, pengukuran, perbaikan, dokumentasi instalasi, paket PyInstaller, uji pada Windows bersih. | Seluruh kriteria penerimaan di bawah lolos pada perangkat target sebelum pilot. |

Tahap 0 penting: masalah kompatibilitas perangkat atau perilaku HFP dapat mengubah pendekatan integrasi. Mulai pengembangan dengan alur vertikal dari input sampai printer, kemudian perluas UI, bukan membangun semua modul secara terpisah dahulu.

## 11. Kriteria penerimaan dan pengujian

**Fungsional**

- Dengan input stabil bernama unik, 50 foto berurutan menghasilkan 50 job dan 50 output; untuk 1 salinan, ada 50 penyerahan, tanpa job/penyerahan duplikat. Catat kegagalan jika terjadi dan ulangi setelah perbaikan; jangan menganggap ini bukti semua kondisi aman.
- Event watcher berulang, rename file, dan event yang sengaja dilewatkan lalu ditemukan saat scan tidak membuat job ganda. Uji nama sama dengan ukuran/timestamp berbeda; uji keterbatasan jika identitas sama persis.
- File lambat ditulis, file belum lengkap, JPEG rusak, EXIF portrait/landscape, ruang disk rendah, folder tidak tersedia, dan file sumber berubah saat disalin menghasilkan perilaku sesuai rancangan; job lain tidak macet tanpa batas.
- PNG transparan dan desain opak, kedua urutan layer, cover/contain foto, Fit/Fill desain, portrait/landscape, beberapa preset dan rasio custom, area tepi, serta perubahan template menghasilkan output sesuai preview. Pastikan desain tidak meregang dan ukuran hasil piksel sesuai ukuran/PPI terpilih. Job lama tetap memakai versi semula.
- Uji 1 dan beberapa salinan; pastikan HFP mengeluarkan jumlah yang diharapkan pada konfigurasi nyata. Reprint menghasilkan percobaan terpisah.

**Gangguan dan pemulihan**

- Tutup paksa ketika validasi, pemrosesan, sebelum penyerahan, segera setelah `SUBMITTING`, dan setelah file terlihat di HFP. Job sebelum penyerahan aman dilanjutkan; pengiriman meragukan menjadi `UNKNOWN` dan tidak otomatis diulang.
- Matikan HFP, lepaskan printer, habiskan media, dan putuskan akses folder. Pastikan aplikasi tidak mengaku mengetahui cetak fisik; operator dapat pause, memeriksa HFP, dan menangani antrean sesuai status.
- Foto yang masuk saat aplikasi berhenti ditemukan saat pemulihan jika masih ada; awal sesi baru dan pause/resume memberi pilihan backlog yang jelas.
- Uji 50 foto burst serta sesi berkelanjutan; catat p50/p95 tiap tahap, panjang antrean maksimum, penggunaan RAM/disk, dan jumlah job gagal. Periksa hasil 4 × 6 secara fisik untuk crop, margin, orientasi, dan warna.

## 12. Keputusan terbuka sebelum implementasi

1. Apakah penundaan adapter Windows printer dapat diterima, atau dukungan printer non-DNP secara langsung wajib untuk rilis pertama?
2. Berapa jumlah salinan yang dibutuhkan per foto dan bagaimana kebijakan reprint operasionalnya?
3. Laptop target (CPU, RAM, SSD), ukuran JPEG kamera, volume foto per menit, serta ukuran antrean puncak?
4. Apakah foto saat pause perlu diproses setelah resume sebagai pilihan default? Bagaimana kebijakan penyimpanan dan backup foto tamu?
5. Versi persis HFP/driver/firmware dan software tethering apa yang akan digunakan? Verifikasi lisensi dan ketentuan distribusi dependensi jika aplikasi akan dijual atau dibagikan.

## 13. Referensi teknis

- [DNP Hot Folder Print User Guide 3.4](https://dnpphoto.com/Portals/0/Resources/HFP_User_Guide3.4.pdf): Windows 11, model RX1-HS dengan firmware yang disebut pada panduan, struktur folder ukuran/printer, dan pengaturan arsip. Panduan membedakan RX1-HS dari RX1 lama; periksa model dan versi sebenarnya.
- [DNP Hot Folder Print](https://new.dnpphoto.com/en-us/Software/DNPs-Hot-Folder): cara kerja folder terpantau dan fungsi HFP.
- [Pillow ImageOps](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html): EXIF orientation dan operasi penyesuaian gambar.
- [Qt for Python](https://doc.qt.io/qtforpython-6.10/index.html) dan [Qt Licensing](https://doc.qt.io/qt-6/licensing.html): API dan opsi lisensi. Pilih versi yang diuji dan periksa kewajiban distribusinya.
