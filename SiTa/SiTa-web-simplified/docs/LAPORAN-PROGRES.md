# SiTa, laporan progres

**Sistem Sidang Akademik**, Fakultas Informatika Telkom University
19 Agustus 2026, mencakup pekerjaan 5 sampai 19 Agustus.

---

## Progres

**Kedua bot sudah berjalan di Google Cloud, 19 Agustus.** Bot admin dan bot dosen keduanya
hidup di satu mesin di Jakarta, dengan basis data Cloud SQL dan model bahasa dipanggil ke
Vertex AI Singapura. Ini yang paling menentukan: sampai kemarin sistem masih setengah di
laptop, dan uji oleh orang lain berarti menunggu laptop itu menyala.

Buktinya bukan "tidak ada galat", melainkan diperiksa satu per satu:

| Yang dibuktikan | Hasilnya |
|---|---|
| Basis datanya sungguhan Postgres, bukan berkas lokal | `postgresql`, 20 tabel |
| Model dipanggil ke Vertex, bukan penyedia luar | dua kalimat dosen terurai benar, 0,9 dan 0,5 detik |
| Tidak ada kunci penyedia luar tersimpan di mesin | diperiksa, memang tidak ada |
| Email verifikasi benar-benar terkirim | terkirim dalam 3,5 detik |
| Bot bertahan kalau mesin dinyalakan ulang | keduanya menyala sendiri saat boot |

Biayanya sekitar **Rp 547 ribu per bulan** saat hidup, dan turun jadi sekitar Rp 40 ribu
saat dimatikan di luar musim sidang. Mematikan dan menyalakannya kembali tidak memerlukan
pemasangan ulang apa pun.

**Seluruh alur sidang jalan dari ujung ke ujung.** Impor data, kumpulkan ketersediaan dosen
lewat Telegram, susun jadwal otomatis, kirim ke dosen untuk disetujui, tangani keberatan dan
pemindahan, ekspor ke berkas SIPETA.

- **20 temuan dari demo ditutup semua**, termasuk empat kesalahan yang merusak data dan
  ditemukan sendiri sebelum dipakai sungguhan
- **Alur keberatan dibangun ulang.** Dosen bisa menyebut alasan dan mengusulkan waktu
  pengganti, dan sistem mencari slot yang tidak melanggar satu pun aturan
- **Nama sistem jadi SiTa**, dikerjakan sekarang karena kalau ditunda, 183 dosen akan
  punya acara ganda di kalender mereka
- **Anggaran cloud selesai dihitung**, harganya diambil langsung dari katalog resmi Google
  untuk Jakarta, bukan diperkirakan

Angka yang terukur, bukan diperkirakan:

| | |
|---|---|
| Jawaban dosen yang dipahami tanpa AI | **81,8%** dari 951 jawaban nyata |
| Menyusun jadwal satu periode sungguhan | **2,1 detik, 422 MB** |
| Biaya AI setahun | **Rp 25.312** |

### Tiga kesalahan kami sendiri yang ditemukan sebelum merusak apa pun

Ini bagian yang paling layak dilaporkan, karena ketiganya akan merusak musim sidang
sungguhan dan tidak satu pun menimbulkan pesan galat.

**Jadwal ditempatkan di akhir pekan dan tanggal merah.** Ditemukan 16 Agustus dengan
menjalankan penyusun jadwal pada periode sungguhan: hasilnya menempatkan **16 sidang pada
25 Desember, 19 pada Sabtu, dan 17 pada Minggu**. Penyebabnya sederhana, seluruh hari
kalender diserahkan ke penyusun tanpa disaring. Akhir pekan sekarang dibuang otomatis, dan
tanggal merah ditanyakan ke admin lewat bot karena tidak bisa dihitung dari kalender.

**Tanggal Januari hilang pada periode yang menyeberang tahun.** Pengurai jawaban dosen
menganggap semua tanggal ada di tahun yang sama dengan awal periode, jadi untuk periode
Desember sampai Januari, seluruh jawaban bulan Januari terbuang diam-diam.

**Basis data dibuat rentan bug korupsi.** Ditemukan 19 Agustus. Sehari sebelumnya kami
menyalakan satu mode SQLite untuk mengatasi dua bot yang saling mengunci berkas; ternyata
versi SQLite yang terpasang punya bug yang **merusak basis data** di mode itu. Sekarang mode
tersebut hanya dinyalakan kalau versinya sudah ditambal.

### Ukuran mesin: angka lama salah, dan itu penting

Selama beberapa minggu kami melaporkan solver diuji pada **437 mahasiswa** dan makan puluhan
detik. Diperiksa ulang 16 Agustus, **bentuk uji itu tidak pernah terjadi di FIF**: ia memakai
satu dosen untuk 2,2 mahasiswa, sementara satu periode sungguhan berisi sekitar **201 sampai
227 mahasiswa dengan 184 dosen**, hampir satu banding satu, dalam 12 sampai 15 hari kerja.

Diukur ulang pada bentuk yang benar: **2,1 detik dan 422 MB**, bukan 41,9 detik dan 1.714 MB.
Mesin yang dibutuhkan jauh lebih kecil daripada yang dianggarkan.

Angka yang salah ini sempat memblokir satu keputusan selama sebelas hari. Pelajarannya
bukan tentang solver, melainkan tentang alat ukur: **sebuah angka bisa terlihat meyakinkan
sambil mengukur sesuatu yang tidak pernah ada.**

### Satu temuan keamanan

Kerangka yang menjalankan bot admin, secara bawaan, memberi bot itu **akses terminal, berkas,
dan eksekusi kode** pada mesin tempatnya berjalan. Diperiksa langsung 19 Agustus di mesin
produksi dan memang begitu sejak dipasang: bot yang menghadapi admin prodi punya akses penuh
ke mesin yang memegang kredensial basis data. Sudah dimatikan, tersisa satu alat bertanya.

### Kedua supervisor sudah memberi arah

**Bu Lathifah, 19 Agustus.** Enam pertanyaan tertutup, dan satu aturan berubah arah: **daftar
calon penguji ternyata usulan, bukan ikatan.** Kalau kedua calon tidak bisa, sistem boleh
mengambil dari riwayat penjadwalan, dengan dua syarat yang tetap keras, yaitu tetap di
kelompok keahlian yang berdekatan dan beban menguji tetap diratakan. Itu **menghapus kendala
nomor 4 yang dilaporkan pekan lalu**, dan yang perlu diubah ternyata sistemnya, bukan datanya.

**Pak Rifki.** Delapan perintah konkret, dari data uji yang harus mendekati data asli sampai
cara mengambil jabatan fungsional dosen dari PDDIKTI. Seluruhnya sudah dipecah jadi daftar
kerja dengan penanggung jawab.

---

## Kendala

**1. Belum ada yang ditunjuk merawat sistem** setelah KP selesai. Ini menjawab yang Bu
Lathifah tekankan dua kali, *"jangan membuat aplikasi yang tidak ada operasionalnya"*.
Bebannya sudah dihitung, sekitar **6 sampai 7 hari kerja setahun**. Yang belum ada namanya,
bukan angkanya.

Kendala ini naik ke nomor satu karena yang lain sudah selesai, bukan karena ia memburuk.

**2. Layanan AI Google tidak tersedia di region Jakarta.** Diuji langsung ke empat region:
tiga menjawab, Jakarta menolak. Jadi jawaban untuk pertanyaan Pak Rifki soal lokasi server
harus dipisah dua, dan ditulis apa adanya: **data tersimpan di Indonesia, pemrosesan AI di
Singapura.** Yang menyeberang kalimat dosen apa adanya. Sistem tidak menambahkan identitas
apa pun, tapi **4,3% dari 3.905 jawaban sungguhan memuat NIM dan nama mahasiswa** karena
sebagian dosen memang menuliskannya. Angka itu diukur, bukan diperkirakan, dan disebut
supaya keberatan muncul sekarang.

**3. Sistem belum pernah dipakai orang lain.** Semua yang terbukti sejauh ini dibuktikan oleh
program, atau oleh orang yang menulis programnya. Uji oleh Ridwan dan Fajri dijadwalkan
20 Agustus, dan itu jenis bukti yang berbeda.

**4. Data uji masih terlalu kecil.** Basis data berisi 13 mahasiswa. Pak Rifki meminta data
dummy yang mendekati aslinya, dengan kode dosen yang benar dan jumlah mahasiswa ratusan.
Generatornya sudah ada dan bentuk sungguhannya sudah terukur, jadi ini pekerjaan menyiapkan,
bukan pekerjaan meneliti.

**5. Akun untuk sistem belum dibuat.** Sekarang verifikasi dosen dikirim dari akun Gmail
pribadi mahasiswa, dan itu akan terlihat aneh di kotak masuk dosen serta sebagian masuk
spam. Pak Rifki sudah meminta akun tersendiri dibuat.

**Yang sudah tidak lagi jadi kendala:** izin akses cloud (diberikan Pak Rifki 16 Agustus),
mesin tersendiri untuk bot admin (sudah berjalan), data plotting calon penguji (dijawab Bu
Lathifah, aturannya yang berubah), budget alert (dibuat Pak Rifki di meet), dan konfirmasi
daftar 24 pilihan jam (dijawab Bu Lathifah: cukup empat sesi).

**Satu yang masih menunggu:** apakah kredit percobaan cloud masih ada, dari Pak Rifki.

---

## Rencana berikutnya

Tenggat 10 September, tiga minggu dari sekarang. Diurutkan dari yang paling menentukan.

1. **Uji oleh Ridwan dan Fajri**, 20 Agustus. Daftar ujinya sudah disiapkan dan akan dikirim
   ke Bu Lathifah lebih dulu, karena beliau meminta melihat skema pengujian, bukan hasilnya
2. **Longgarkan aturan calon penguji** sesuai jawaban Bu Lathifah. Ini yang menahan periode
   sungguhan: sekarang satu mahasiswa yang buntu membuat seluruh periode ditolak
3. **Siapkan data uji berukuran sungguhan**, sesuai permintaan Pak Rifki
4. **Buat akun sistem tersendiri**, lalu pindahkan pengiriman email ke sana
5. **Ambil jabatan fungsional dosen dari PDDIKTI**, yang menyelesaikan 75 baris data dosen
   yang tidak lengkap
6. **Bagi admin per prodi**, disepakati kedua supervisor. Lebih murah dari dugaan: di bot
   pemisahannya datang dari ID admin yang sudah berbeda-beda, jadi super admin cuma admin yang
   tidak dibatasi satu prodi, satu kolom dan bukan sistem peran. Tetap sesudah pengujian
7. **Uji pemulihan cadangan.** Basis data dicadangkan tiap malam, tapi cadangan yang belum
   pernah dipulihkan belum diketahui bisa dipulihkan
8. Gabungkan web rapat struktural yang sedang dibangun Hafid dan Fairuz, sehingga satu bot
   melayani sidang dan rapat struktural
9. Jalankan satu periode sungguhan dengan pengawasan penuh
