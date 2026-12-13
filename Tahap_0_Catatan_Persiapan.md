# Tahap 0 — Catatan Persiapan

## Status

**Sedang berjalan.** Komputer operasional berbeda dari komputer yang digunakan untuk pengembangan. Validasi perangkat dan cetak harus dilakukan pada komputer operasional.

## Hasil pemeriksaan komputer pengembangan

Pemeriksaan dilakukan 13 Desember 2026. Ini bukan spesifikasi komputer operasional.

- Lenovo 83K6, AMD Ryzen 5 7535HS, RAM terdeteksi sekitar 13,7 GiB.
- Windows 11 Home Single Language, 64-bit, versi sistem 10.0.26300.
- Drive C: tersedia sekitar 254 GiB saat diperiksa.
- Perintah `python` dan `py` terdeteksi; versi Python yang benar-benar dapat dijalankan belum diverifikasi.
- Daftar printer Windows tidak menunjukkan printer DNP. Kamera terdeteksi sebagai Integrated Camera dan Camera DFU Device; identitas kamera photobooth tidak dapat dipastikan.
- Daftar software terpasang yang diperiksa tidak menunjukkan DNP Hot Folder Print atau Canon EOS Utility. Ini bukan bukti mutlak bahwa software tersebut tidak ada di lokasi lain.

## Konfigurasi yang perlu dicatat pada komputer operasional

- [ ] Model komputer, CPU, RAM, ruang disk, dan versi Windows.
- [ ] Model kamera, aplikasi tethering dan versinya, serta folder tujuan JPEG.
- [ ] Model printer yang tepat, firmware, driver, versi HFP, dan media yang tersedia.
- [ ] Tentukan lokasi input, data aplikasi, staging dan folder HFP; staging dan folder HFP harus berada pada volume yang sama. Folder tidak boleh saling tumpang tindih.
- [ ] Pastikan tethering menyimpan JPEG dengan nama unik dan tidak menimpa file.
- [ ] Tentukan ukuran yang benar-benar dibutuhkan, jumlah salinan, volume sesi, dan lokasi backup.

## Validasi yang belum dilakukan pada komputer operasional

- [ ] Hubungkan kamera dan printer; pastikan tethering membuat JPEG di folder input.
- [ ] Jalankan HFP, pilih folder untuk ukuran dan printer yang benar, lalu cetak satu JPEG.
- [ ] Periksa ukuran, orientasi, crop, warna, dan hasil fisik.
- [ ] Pastikan satu file menghasilkan satu salinan pada pengaturan HFP yang dipilih.
- [ ] Uji rename dari staging ke folder HFP pada volume yang sama, dan pastikan HFP memproses file.
- [ ] Uji setiap ukuran media yang akan didukung dan catat folder HFP yang sesuai.
- [ ] Catat kendala dan hasil sebelum menyatakan integrasi perangkat siap.

## Catatan pengembangan

Tanpa akses ke komputer operasional, pekerjaan software dapat dilanjutkan dengan folder input dan folder cetak tiruan. Cara ini belum membuktikan kompatibilitas kamera, HFP, driver, atau hasil cetak fisik. Daftar utama berada di [TODO Pengembangan Photobooth MVP](TODO_Pengembangan_Photobooth_MVP.md).
