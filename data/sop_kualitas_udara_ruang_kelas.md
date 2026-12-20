# SOP Kualitas Udara dan Kenyamanan Ruang Kelas AIoT Kampus

## 1. Tujuan dan Ruang Lingkup
Dokumen ini menjadi pedoman operasional bagi pengelola fasilitas, dosen, asisten laboratorium, dan mahasiswa dalam memantau kualitas udara dalam ruang (Indoor Air Quality / IAQ) di lingkungan Gedung FIK Lantai 3 (Ruang R-301, R-302, dan R-303). Standar baku mutu pada panduan ini merujuk pada Permenkes RI Nomor 2 Tahun 2023 tentang Kesehatan Lingkungan, Permenkes RI Nomor 48 Tahun 2016 tentang K3 Perkantoran, serta panduan ventilasi ANSI/ASHRAE Standard 62.1.

## 2. Baku Mutu Suhu, Kelembapan, dan Partikulat (PM2.5)
Berdasarkan Permenkes Nomor 48 Tahun 2016, rentang suhu nyaman ruang belajar/kerja ber-AC adalah 23 hingga 26 derajat Celsius, sedangkan rentang batas fisik umum udara dalam ruang menurut Permenkes Nomor 2 Tahun 2023 adalah 18 hingga 30 derajat Celsius. Kelembapan relatif (RH) ideal berada pada rentang 40% hingga 60%. Apabila kelembapan turun di bawah 40% (udara terlalu kering), ruangan berisiko menyebabkan iritasi mata dan tenggorokan; naikkan suhu setelan AC ke 24-25 derajat Celsius atau gunakan humidifier. Apabila kelembapan melebihi 60%, aktifkan mode Dry pada AC atau gunakan dehumidifier untuk mencegah pertumbuhan jamur. Untuk partikulat halus PM2.5, baku mutu 24 jam Permenkes Nomor 2 Tahun 2023 adalah maksimal 25 ug/m3; jika PM2.5 melebihi 25 ug/m3, nyalakan air purifier berfilter HEPA dan tutup celah debu dari koridor luar.

## 3. Ambang Batas CO2 dan Kategori Kenyamanan Ruang
Konsentrasi karbon dioksida (CO2) berfungsi sebagai indikator kecukupan pertukaran udara segar dibandingkan jumlah penghuni. Merujuk Permenkes Nomor 48 Tahun 2016 (batas maksimal 1.000 ppm) dan pedoman operasional laju ventilasi ASHRAE 62.1 (selisih sekitar 700 ppm di atas udara luar ~420 ppm), kategori kualitas udara kelas dibagi menjadi empat tingkat:

- **Baik (< 800 ppm):** Sirkulasi udara segar sangat memadai; kegiatan kuliah dapat berlangsung normal tanpa intervensi.
- **Waspada (800 - 1.000 ppm):** Mendekati batas atas standar; pantau tren kenaikan tiap 15 menit dan siapkan pengaktifan ventilasi tambahan bila kelas masih padat.
- **Buruk / Pengap (1.001 - 1.500 ppm):** Melewati batas aman Permenkes (1.000 ppm) dan mulai menurunkan konsentrasi serta memicu rasa kantuk; wajib segera melakukan intervensi ventilasi.
- **Kritis (> 1.500 ppm):** Ventilasi sangat tidak memadai; hentikan sementara sesi kelas selama 10-15 menit untuk pengurasan udara (flushing) penuh.

## 4. Prosedur Tindakan Ventilasi Darurat dan Harian
Jika pembacaan sensor menunjukkan CO2 di atas 1.000 ppm atau suhu di atas 26 derajat Celsius saat kelas berlangsung, petugas atau ketua kelas wajib menjalankan langkah berikut secara berurutan:

1. Nyalakan exhaust fan atau fresh air fan pada kecepatan maksimal (jangan hanya menurunkan suhu AC, karena AC split standar hanya mensirkulasi ulang udara dalam ruang tanpa memasukkan oksigen baru).
2. Buka pintu dan jendela ventilasi silang minimal selama 10 hingga 15 menit pada jeda antar-sesi kuliah, atau segera buka sebagian bila ruang tidak memiliki exhaust fan (seperti pada R-302).
3. Batasi kepadatan penghuni agar tidak melampaui kapasitas desain ruangan serta pastikan pasokan udara segar memenuhi acuan ruang pertemuan (1,05 m3 per orang per menit menurut Permenkes 48/2016).
4. Lakukan pengecekan ulang pembacaan CO2 setelah 15 menit; pastikan angka turun kembali di bawah 800 ppm.

## 5. Penempatan dan Perawatan Sensor AIoT (SCD40 dan DHT22)
Setiap node sensor (ESP32-SCD40) wajib dipasang pada dinding bagian dalam setinggi area pernapasan (1,0 hingga 1,5 meter dari lantai), jauh dari pintu, jendela, hembusan langsung AC, maupun meja napas langsung mahasiswa agar pembacaan mewakili udara rata-rata ruangan. Interval pencatatan data sensor minimal setiap 1 hingga 5 menit pada mode operasional aktif (atau agregasi per jam untuk penyimpanan historis). Perawatan rutin meliputi pembersihan debu casing sensor setiap 1 bulan sekali menggunakan kuas kering dan verifikasi kalibrasi otomatis (Automatic Self-Calibration / ASC) terhadap baseline udara luar (~420 ppm) setiap 6 bulan sekali.