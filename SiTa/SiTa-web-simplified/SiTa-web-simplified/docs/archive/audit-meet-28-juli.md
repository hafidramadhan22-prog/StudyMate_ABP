# Audit Meet KP Internal, 28 Juli 2026

Peserta: Pak Rifki, Iqbal, Ridwan, Galuh, Arya. Durasi 1 jam 10 menit.
Dua puluh menit awal terpotong sebagian. Inti pertemuan mulai menit 22 saat Iqbal share screen `alur-jadwal.md`.

Transkrip auto dan banyak salah dengar. Bagian yang kutandai **[dugaan]** perlu kamu konfirmasi sendiri karena aku menebak dari konteks.

Rapat berikutnya: lusa dari tanggal rapat, jadi **30 Juli**.

---

## 1. Keputusan besar Pak Rifki

### 1.1 `alur-jadwal.md` jadi dokumen panduan resmi

Menit 55:02, ini kalimat terpenting di seluruh rapat:

> "Ini kita jadikan panduan aja ya, ini di-fix-kan sampai detail semua orang di sini. Tolong ini baca dibagi bagi tugasnya. Kemudian validasi ulang, baca ulang, validasi ulang. Kalau ini udah selesai, kita bisa mulai ke tahap berikutnya untuk development."

Artinya **gerbang menuju development adalah validasi dokumen ini oleh seluruh tim**, bukan kesiapan kode. Selama Galuh dan Arya belum membaca dan mengoreksi, secara resmi kita belum boleh masuk tahap berikutnya.

Menit 43:58 dan 53:43 dia juga memerintahkan dokumen ini masuk git supaya semua orang bisa baca. **Sudah dikerjakan**, commit `ab687f9`, ada di branch `main`.

### 1.2 Solver harus jadi tool di dalam Hermes

Menit 7:01, Pak Rifki:

> "Kita mau buat satu agent yang banyak gitu ya. Jadi si solver ini harus bagian dari dimasukin ke Hermes gitu bisa enggak ya?"

Kamu jawab itu tool calling, dia minta dicek. Lalu menit 9:57 dia memperjelas visinya: **CP-SAT itu agent 1, penjadwalan struktural agent 2, notifikasi dan kalender agent 3**, semuanya nempel ke satu Hermes.

Ini bukan sekadar rasa penasaran. Ini menentukan bentuk arsitektur untuk tiga kelompok sekaligus, karena berarti pekerjaan Arya, Fajri, dan Galuh harus bisa didaftarkan sebagai tool di Hermes yang sama.

### 1.3 Hermes bukan cuma gateway

Menit 27:05 kamu bilang Hermes cuma jadi penghubung, dan Pak Rifki menyahut "cuma gateway Telegram doang". Tapi menit 33:55 dia mengoreksi arah itu:

> "Nanti ke depannya gini bal, sebenarnya dia bukan gateway aja tapi dia bisa diajak ngobrol makanya. Si qwen-nya tetap harus di-install walaupun kecil kecilan enggak apa apa."

Jadi posisi Pak Rifki: modelnya tetap dipasang, dan ke depan bot harus bisa diajak ngobrol. Ini persis pertanyaan yang kamu ajukan ke aku kemarin, dan sekarang ada jawabannya dari supervisor.

### 1.4 Tapi menolak pesan di luar topik itu justru bagus

Menit 36:49 kamu bilang kalau ada chat random seperti "hari ini panas banget", bot akan bilang belum bisa merespon. Pak Rifki:

> "Ya bagus malahan. Pokoknya kalau di luar penjadwalan terus harus bilang gitu kan?"

Dua hal ini tidak bertentangan, dan kebetulan persis seperti yang sudah kita tulis: bot ramah dan bisa diajak ngobrol untuk urusan jadwal, tegas menolak untuk urusan di luar itu. Bagian 8.4 di `MESSAGE_CORPUS.md` sudah benar dan sekarang punya restu supervisor.

### 1.5 Penjadwalan struktural MASUK scope

Menit 19:56, saat Arya bertanya soal scheduling rapat struktural:

> "Iya betul. Kayaknya Arya sama Fajri deh ini yang ngerjain. Jadi itu agent berikutnya ya agen 2."

**Ini membatalkan asumsi kita.** Di `docs/SPEC.md` bagian Out of scope kita tulis penjadwalan rapat struktural tidak dibangun dan menunggu konfirmasi Pak Rifki. Konfirmasinya sudah keluar: dibangun, oleh Arya dan Fajri, sebagai agent 2. Baris itu di SPEC harus dicabut.

### 1.6 Model lokal versus API cloud dibuka lagi

Menit 1:03:23 Ridwan mengusulkan pakai API berbayar saja daripada model lokal, karena hardware lokal mahal. Diskusinya panjang dan **belum selesai**. Posisi masing-masing:

- Ridwan: cuma data jadwal, lagipula murah
- Kamu: datanya keluar, tidak on-premise lagi
- Pak Rifki: "ini data dosen", lalu "nanti dosen dosen tuh pada kritis biasanya, padahal peduli amat, saya juga sebenarnya peduli amat sih"

Penutupnya:

> "Saya pikirin lagi deh. Coba drop pertanyaan deh di grup ya. Siapa tahu Miss Flow bisa jawab. Dengan skema ini jadi bikin skema ini sama skema ini. Nah ini gimana bikin pakai cloud aja? Di-PDF-kan, Miss Flow sama Miss Sabrina minta pendapatnya."

**Ini bisa membatalkan prinsip nomor 1 di CLAUDE.md** (semua AI on-premise, tidak ada data ke cloud LLM). Perlu diselesaikan cepat karena mempengaruhi hampir semua keputusan teknis lain.

**[dugaan]** "Miss Flow" kemungkinan Bu Florita, tapi tidak yakin. Tanyakan ke Pak Rifki siapa persisnya sebelum bikin dokumennya.

---

## 2. Kebutuhan baru yang belum ada di dokumen kita

Ini bagian terpenting untuk kamu baca pelan pelan. Ada tujuh hal yang disebut Pak Rifki dan belum tercatat di mana pun.

### 2.1 Cek kecukupan slot saat blast ketersediaan (PALING BESAR)

Disebut dua kali, menit 2:44 dan diulang menit 42:15. Skenarionya:

> "Pembimbingnya ngasih slotnya 2 hari. Hari itu cuma dapat 8 slot, padahal dia harus ada pembimbingnya 10. Nah jadi ketika dia nginput cuma 2 hari: maaf anda kurang nih, plotnya harus ada 2 lagi."

Kuncinya ada di kalimat ini:

> "Pas inisial ini kan sudah terdefine bahwa mahasiswanya ada berapa dosen tersebut. Jadi nanti si dosen ini harus nge-plot sebanyak berapa slot itu."

Artinya: **saat blast, sistem sudah tahu dosen X membimbing berapa mahasiswa.** Kalau dia hanya memberi ketersediaan yang menghasilkan slot lebih sedikit dari jumlah bimbingannya, bot harus balik bertanya minta tambahan, bukan menerima begitu saja.

Ini mengubah Tahap 2 dari pengumpulan pasif jadi negosiasi. Dan nilainya besar: kegagalan penjadwalan dicegah di hulu, bukan dilaporkan sebagai infeasible di hilir setelah admin menunggu.

Satu catatan teknis yang perlu kamu sadari: jumlah slot yang cukup untuk si pembimbing itu **batas bawah, bukan jaminan**. Slotnya juga harus cocok dengan penguji dan ruang. Jadi cek ini menolak yang pasti gagal, bukan menjamin yang lolos pasti berhasil.

### 2.2 Dosen bisa menempatkan mahasiswa tertentu di tanggal tertentu

Menit 42:30:

> "Kadang kadang kita sebagai dosen menempatkan mahasiswa tertentu di tanggal tertentu, karena dia belum siap sidangnya."

Lalu dia menunjukkan buktinya di form ketersediaan yang sudah ada: ada kolom konfirmasi sebagai pembimbing, dan salah satu dosen menulis nama mahasiswa lengkap dengan "di-plot di hari Selasa jam sekian".

Aturan kita sekarang cuma mengenal "dosen tidak bisa di waktu T". Ini jenis batasan baru: **"mahasiswa S di waktu T"**. Perlu ditambah ke daftar aturan.

Perlu diklarifikasi ke Bu Mita: karena alasannya "belum siap", kemungkinan yang dimaksud sebenarnya "jangan sebelum tanggal X", bukan "harus tepat tanggal X". Dua hal ini beda jauh di solver.

### 2.3 RPL itu tiga mahasiswa dalam satu blok dua sesi

Menit 45:11, akhirnya jelas setelah Galuh bilang tidak ada info spesifik:

> "Jam 1 sampai setengah 3, terus setengah 3 sampai jam 4. Nah itu dipakai 2 sesi itu tapi 3 orang langsung. Jadi 3 orang langsung di situ untuk RPL saja."

Jadi RPL bukan sekadar "durasinya lebih panjang". Itu **sidang kelompok**: tiga mahasiswa sekaligus dalam satu blok dua sesi.

Ini menabrak asumsi paling dasar di solver kita. Baris 32 `solver_ortools.py` menyatakan tiap mahasiswa menempati tepat satu slot dan tiap slot satu mahasiswa. Untuk RPL, tiga mahasiswa berbagi satu blok. Perlu konsep kelompok, bukan cuma durasi.

Pak Rifki minta ini diupdate di dokumen.

Catatan: di menit 1:47 ada juga sebutan "sesi khusus RPL slot 3 beda durasi, 2 jam 40 menit" dan Pak Rifki sendiri ragu apakah itu typo. Perlu dikonfirmasi, karena tidak cocok dengan hitungan 13:00 sampai 16:00 di atas.

### 2.4 Cara mendeteksi satu kelompok belum diketahui

Menit 46:02, kamu bilang topiknya sama, Pak Rifki menolak asumsi itu:

> "Tapi topik sama juga belum tentu satu kelompok."

Lalu:

> "Tolong ditanyain ke Bu Difa atau Bu Mita. Ini cara deteksinya untuk satu kelompok gimana caranya."

Ini pertanyaan terbuka baru. Tanpa jawabannya, aturan RPL di 2.3 tidak bisa diimplementasikan sama sekali, karena sistem tidak tahu siapa satu kelompok dengan siapa. Ditugaskan ke Arya.

Usulanku: catat sebagai **TANYA-23**.

### 2.5 Status dosen, termasuk yang sedang studi lanjut

Menit 39:38 sampai 39:51. Kamu usul menambah kolom status, Pak Rifki setuju ("Yes good"). Isinya: sedang sekolah atau tidak, aktif atau tidak, bisa menguji atau tidak.

Ini nyambung ke poin yang dia bacakan di menit 1:10, bahwa beban dosen nol harus dicek ke daftar dosen yang sedang sekolah, dan belum ada tautannya ke sumber DBSDM. Dia menyebut ada daftar dosen S3 Telkom University yang bisa dicari lewat IG S3 Informatika, tapi yang studi di ITB perlu didata ulang.

Artinya `dosen.status_kepegawaian` di skema kita belum cukup. Perlu field terpisah yang menyatakan **layak menguji atau tidak pada periode ini**.

### 2.6 Batas waktu konfirmasi

Menit 26:09:

> "Kayaknya perlu tanggal terakhir konfirmasi ya kan, sama tanggal terakhir apalagi ya. Apa sebenarnya? Kayaknya jangan dulu deh, udah lanjut dulu."

Dia menunda pembahasannya, tapi dia benar dan ini lubang nyata. Dokumen kita tidak punya konsep tenggat sama sekali. State machine kita tidak punya jalur "waktu habis". Padahal ini menentukan kapan admin boleh menutup pengumpulan dan lanjut menjadwalkan.

Minimal ada tiga tenggat: batas isi ketersediaan, batas Accept/Dispute, dan batas final sebelum ekspor.

### 2.7 ICS bisa lewat Telegram, tidak harus email

Menit 49:50:

> "Mengirim ICS-nya kan sebenarnya bisa lewat Telegram kan, diklik terus kemudian masuk. Jadi bisa 2 cara, via email atau via Telegram. Nanti tolong cek."

Desain kita sekarang email saja (B-03). Kalau lewat Telegram bisa, ini menghapus satu ketergantungan sekaligus menghilangkan kebutuhan data email yang akurat untuk semua dosen.

---

## 3. Yang sudah disetujui dan tidak perlu dibahas lagi

Supaya kamu tidak membuka ulang hal yang sudah beres:

| Hal | Menit | Status |
|---|---|---|
| Hermes tidak bisa menjadwalkan, pakai CP-SAT | 6:16, 47:29 | Diterima Pak Rifki |
| Solver 11 detik untuk 273 mahasiswa dengan data asli | 57:00 | Diterima, dia terkesan |
| Semua dosen wajib tekan Start dulu (TANYA-4) | 41:04 | Dikonfirmasi |
| Urutan: solve, tulis sheet, approve admin, baru blast | 48:51 | Dikonfirmasi |
| Alur dispute: bot tanya balik alasan dan kapan bisa | 50:40 | Dikonfirmasi, "betul betul" |
| Blast ulang hanya ke dosen terdampak | 52:12 | Dikonfirmasi |
| Bot menolak pesan di luar penjadwalan | 36:57 | Dikonfirmasi, "bagus malahan" |
| Tombol Approve All untuk dosen dengan banyak sidang | 25:42 | Diusulkan Pak Rifki sendiri |

Yang terakhir menjawab sebagian **TANYA-10**. Kekhawatiran spam yang kamu angkat (dosen dapat 10 pesan) direspons Pak Rifki dengan usul approve all, dan dia minta Galuh mencatat bagian itu sebagai hal yang perlu dipikirkan lebih lanjut.

---

## 4. Pembagian kerja

### 4.1 Iqbal

| # | Kerjaan | Sumber | Prioritas |
|---|---|---|---|
| 1 | Upload `alur-jadwal.md` ke git supaya semua bisa baca | 43:58, 53:43 | **SELESAI** (`ab687f9`, di `main`) |
| 2 | Cek apakah CP-SAT bisa didaftarkan sebagai tool Hermes dan dipanggil dari sana | 7:27, 9:57 | Tinggi |
| 3 | Satu loop utuh bareng Ridwan: Telegram, Hermes, Sheet, balik ke Hermes, balik ke Telegram. Ukur waktunya | 9:03 | Tinggi |
| 4 | Siapkan file data JFA yang bertentangan dan yang kosong, untuk diteruskan Pak Rifki ke SDM | 38:47, 39:12 | Tinggi |
| 5 | Update dokumen: RPL 3 orang 2 sesi, cek kecukupan slot, pin mahasiswa ke tanggal, status dosen | 45:27 | Tinggi |
| 6 | Bagi 22 pertanyaan terbuka ke anggota tim, laporkan pembagiannya di grup | 56:15 | Tinggi |
| 7 | Uji model, mana yang muat dan seberapa cepat | 58:30 | Sedang |
| 8 | Cek apakah file ICS bisa dikirim lewat Telegram dan langsung masuk kalender | 50:12 | Sedang |
| 9 | Tes apakah Hermes bisa jalan di RAM 4 GB | 1:02:50 | Sedang |
| 10 | Kirim ke Pak Rifki link library OR-Tools yang sebenarnya, bedakan dari buku primer yang dia kirim | 48:18 | Rendah, cepat |
| 11 | Susun dokumen perbandingan skema lokal versus cloud untuk dimintakan pendapat | 1:06:30 | Tunggu kejelasan |

Nomor 4 itu yang paling menguntungkan per satuan usaha. Pak Rifki menawarkan diri memfasilitasi akses langsung ke SDM. Selama ini kita menunggu Bu Mita untuk data JFA lengkap. Sekarang ada jalur yang lebih otoritatif dan lebih cepat, dan yang menghambat cuma satu: file permintaannya belum kamu buat. Buat besok, jangan minggu depan.

### 4.2 Ridwan

| # | Kerjaan | Sumber |
|---|---|---|
| 1 | Buat bot Telegram lewat BotFather, dia mengaku belum | 14:19 |
| 2 | Satu loop utuh bareng Iqbal | 9:03 |
| 3 | Uji pakai contoh chat asli dari form ketersediaan yang sudah ada | 1:00:30 |
| 4 | Bikin Hermes lebih stabil, sekarang 16 GB RAM terpakai 97 persen | 1:00:50 |

### 4.3 Galuh

| # | Kerjaan | Sumber |
|---|---|---|
| 1 | Buat satu akun Google khusus untuk menyimpan kredensial Sheet, setting sesuai arahan Pak Rifki, kirim linknya ke Iqbal dan Ridwan | 9:33, 10:00 |
| 2 | Buat proposal untuk skema kita, template sudah ada | 10:20 |
| 3 | Jawab poin poin gap yang dibacakan Pak Rifki di awal, dalam bentuk teks | 4:00 |
| 4 | Buat ulang gambar arsitektur yang hilang, untuk proposal | 3:50 |
| 5 | Catat dan tandai masalah dosen dapat banyak pesan sekaligus | 24:27 |
| 6 | Baca `alur-jadwal.md` detail satu per satu, cari kesalahannya | 53:16 |
| 7 | Cari grant dan pendanaan internal bareng Arya | 33:36 |
| 8 | Laporkan di grup kebutuhan spek dan biayanya dalam bahasa sederhana | 1:02:03 |

### 4.4 Arya

| # | Kerjaan | Sumber |
|---|---|---|
| 1 | Periksa bagian aturan penjadwalan di `alur-jadwal.md`, apakah 15 aturan itu sudah lengkap | 43:58 |
| 2 | Tanya Bu Mita atau Bu Difa cara mendeteksi satu kelompok untuk capstone RPL | 46:26 |
| 3 | Baca `alur-jadwal.md` detail satu per satu, cari kesalahannya | 53:16 |
| 4 | Cari grant dan pendanaan internal bareng Galuh | 33:36 |
| 5 | Penjadwalan rapat struktural sebagai agent 2, bareng Fajri | 19:56 |

### 4.5 Fajri

Penjadwalan rapat struktural sebagai agent 2, bareng Arya (19:56). Fajri tidak hadir di rapat, jadi dia perlu diberi tahu.

### 4.6 Pak Rifki sendiri

Dua hal yang perlu kamu tagih:

1. **Script Python untuk menulis ke Google Sheet.** Menit 9:33 dia bilang "sebenarnya ada Python, saya udah pernah buat kok Python untuk nge-write ke Sheet". Minta, jangan tulis ulang dari nol.
2. **Fasilitasi ke SDM** untuk data dosen yang otoritatif (39:12).

Satu lagi yang menurutku layak ditanya: menit 52:39 dia menyinggung ada satu skema yang mempermudah kerja kita, lalu menundanya ke "level berikutnya". Dia tidak menjelaskan apa itu. Kalau skema itu mengubah bentuk sistem, lebih baik tahu sekarang daripada setelah kita bangun.

---

## 5. Usulan perbaikan sistem, belum kuterapkan

Kutulis sebagai usulan supaya kamu baca dulu. Tidak ada file yang kuubah.

### 5.1 Ubah Tahap 2 dari pengumpulan jadi negosiasi

Konsekuensi dari poin 2.1. Rancangan sekarang: bot tanya kapan tidak bisa, dosen jawab, disimpan, selesai. Rancangan baru:

1. Sebelum blast, sistem hitung berapa slot minimum yang dibutuhkan tiap dosen dari jumlah bimbingannya
2. Blast menyebutkan angka itu, jadi dosen tahu sejak awal ("Bapak membimbing 10 mahasiswa, mohon sediakan minimal 10 slot")
3. Setelah jawaban diurai, sistem hitung slot tersisa. Kalau kurang, bot balik bertanya minta tambahan
4. Baru disimpan

Ini menambah satu state di alur ketersediaan, dan menambah satu perhitungan sebelum blast. Nilainya besar karena memindahkan kegagalan dari akhir proses ke awal proses.

### 5.2 Pakai form ketersediaan lama sebagai korpus uji NLU

Menit 54:10, Pak Rifki:

> "Termasuk semua yang sudah jadi contoh chat. Yang ada di Excel tadi itu nanti buat testingnya."

Ini usul paling murah dan paling bernilai dari seluruh rapat, dan datang dari Pak Rifki sendiri. Kita punya form ketersediaan periode lalu berisi **jawaban asli dosen dalam kalimat bebas**. Itu data uji sungguhan, bukan contoh karangan.

Usulanku: ekstrak semua isian teks bebas dari form itu jadi fixture eval di `apps/api/eval/`, lalu jadikan gerbang regresi untuk parser. Ini juga langsung mengukur klaim N-03 (akurasi parsing 90 persen) dengan data nyata, bukan dengan contoh yang kita bikin sendiri sehingga otomatis lulus.

Perhatikan juga: kolom "konfirmasi sebagai pembimbing" di form itu ternyata dipakai dosen untuk menulis permintaan pin mahasiswa ke tanggal (poin 2.2). Jadi satu file ini menyelesaikan dua hal sekaligus.

### 5.3 Definisikan kontrak tool Hermes untuk semua kelompok

Konsekuensi dari poin 1.2. Kalau visinya CP-SAT agent 1, struktural agent 2, notifikasi agent 3, maka harus ada satu definisi baku bagaimana sebuah kelompok mendaftarkan tool ke Hermes yang sama.

Tanpa itu, tiga kelompok akan bikin tiga cara berbeda dan penggabungannya jadi mimpi buruk di M6. Ini juga menjawab pertanyaan Arya dan Fajri soal mereka harus mulai dari mana.

Yang perlu didefinisikan: nama tool, bentuk input dan output JSON, siapa yang menulis ke database, dan siapa yang boleh memanggil siapa.

Peringatan yang penting: aturan tipis Hermes (P-07) mengatakan daftarkan toolset seminimal mungkin. Uji TANYA-1 sudah membuktikan 25 tool membuat Hermes mengabaikan tugasnya. Visi banyak agent ini berpotensi menabrak aturan itu. Solusinya bukan menolak visinya, tapi memisahkan per skill: tiap alur kerja mendaftarkan hanya tool yang dia butuh, bukan semua tool yang ada di sistem.

### 5.4 Tambahkan konsep tenggat ke state machine

Konsekuensi poin 2.6. Tiga tenggat, dan tiap tenggat butuh jawaban "kalau lewat, lalu apa":

- Batas isi ketersediaan lewat, dosen belum jawab. Dianggap bisa kapan saja, atau dianggap tidak bisa sama sekali, atau admin diberi tahu untuk mengejar manual
- Batas Accept/Dispute lewat. Dianggap terima, atau ditahan
- Batas final sebelum ekspor

Yang pertama paling berbahaya kalau salah pilih. Menganggap dosen yang diam sebagai "bisa kapan saja" akan menghasilkan jadwal yang ditolak massal.

Ini pertanyaan untuk Bu Mita, bukan keputusan teknis kita.

### 5.5 Perbesar model data untuk RPL

Konsekuensi poin 2.3. Sekarang tabel `mahasiswa` menganggap satu mahasiswa satu sidang. RPL butuh entitas kelompok: beberapa mahasiswa, satu blok waktu, satu ruang, satu tim penguji.

Jangan dikerjakan dulu sebelum TANYA-23 (cara deteksi kelompok) dijawab, karena tanpa itu datanya tidak bisa diisi.

### 5.6 Yang perlu dicabut dari dokumen

Dua hal di dokumen kita sekarang bertentangan dengan hasil rapat:

1. `docs/SPEC.md` bagian Out of scope, baris "Structural meeting scheduling, not building". Sudah dibatalkan, sekarang masuk scope sebagai agent 2 milik Arya dan Fajri
2. `CLAUDE.md` prinsip nomor 1 soal semua AI on-premise. Statusnya sedang dipertimbangkan ulang oleh Pak Rifki, belum dibatalkan. Jangan diubah dulu, tapi jangan juga dianggap final

---

## 6. Risiko yang kulihat

**Loop cepat bisa jadi arsitektur permanen tanpa sengaja.** Pak Rifki bilang untuk loop pertama "pokoknya pakai yang cepat aja yang gampang aja". Kalau di loop itu Hermes menulis langsung ke Sheet, itu menabrak P-01 (hanya API yang menulis). Tidak apa apa untuk pembuktian dan pengukuran, tapi tulis di kodenya bahwa ini spike, supaya tidak diam diam jadi pondasi.

**Dua puluh dua pertanyaan dibagi ke orang yang belum baca dokumennya.** Membagi tugas ke Galuh dan Arya sebelum mereka membaca `alur-jadwal.md` akan menghasilkan pembagian di atas kertas tanpa jawaban. Urutan yang benar: mereka baca dulu, baru dibagi.

**Keputusan cloud versus lokal menggantung terlalu lama.** Selama belum diputuskan, pekerjaan uji model, sizing hardware, dan pencarian grant semuanya berjalan di atas asumsi yang bisa runtuh. Kalau ternyata boleh pakai API, urusan cari duit 100 juta untuk GPU jadi tidak relevan sama sekali.

**Beban Galuh menumpuk.** Dari daftar di atas dia dapat delapan item, beberapa di antaranya besar (proposal, jawab semua poin gap, bikin ulang diagram). Pak Rifki sendiri sempat menyadari ini di menit 46:26, "jangan Galuh terus, Arya deh Arya". Layak diangkat saat pembagian tugas besok.

---

## 7. Susulan: hitungan biaya DigitalOcean dari Pak Rifki

Dikirim Pak Rifki pukul 20:56 setelah dia membaca dokumen ini.

| Komponen | Layanan DO | Estimasi |
|---|---|---|
| Hermes gateway (webhook, cron, Sheets writer) | App Platform, 512MB shared CPU | $5,00 |
| CP-SAT solver | DO Functions | $0 (dalam free tier 90.000 GiB-detik/bulan) |
| NLU ekstraksi (Qwen3 32B) | Serverless Inference | ~$0,20 sampai $2,00 |
| Reminder cron | App Platform Scheduled Job | <$1,00 |
| Database | SQLite (volume App Platform) | $0 tambahan |
| **Total** | | **~$6 sampai $8 per bulan** |

Catatan Pak Rifki: sekitar 150 ribu per bulan, 1,8 juta setahun, dan **proposal internal bisa masuk**.

### 7.1 Yang dibatalkan oleh hitungan ini

**Perburuan dana 100 juta selesai.** Kemarin Galuh dan Arya ditugaskan mencari grant untuk Mac Studio M4 (sekitar $7.000 SGD) atau RTX 4090 (sekitar 33 juta), dan Pak Rifki bilang "tolong cari duit 100 juta". Dengan angka 2 juta setahun yang bisa masuk proposal internal, tugas itu tidak relevan lagi.

**Tugas 4.3 nomor 7 dan 4.4 nomor 4 di atas sudah kedaluwarsa.** Konfirmasi dulu ke Pak Rifki sebelum menyuruh mereka berhenti, tapi jangan biarkan mereka menghabiskan waktu mencari grant untuk barang yang tidak jadi dibeli.

### 7.2 Status sebenarnya: BELUM diputuskan

Baris NLU memakai **Serverless Inference**, artinya teks pesan dosen dikirim ke endpoint DigitalOcean, bukan diproses model yang kita jalankan sendiri. Itu berbeda dari menyewa VM lalu memasang Ollama di dalamnya, karena di kasus kedua datanya tetap di dalam proses milik kita.

Tapi tabel biaya ini **hitungan, bukan keputusan.** Transkrip menit 1:06:01 jelas:

> "Cuma nanti dosen dosen tuh pada kritis biasanya, jadi wah ini gini gini kamu ini gitu, padahal peduli amat. Saya juga sebenarnya yang peduli amat sih. **Saya pikirin lagi deh gimana ya? Coba drop pertanyaan deh di grup ya.** Siapa tahu Bu Florita bisa jawab. Nah ini gimana bikin pakai cloud aja? Di-PDF-kan, Bu Florita sama Bu Sabrina minta pendapatnya."

Jadi posisinya begini, dan bedanya penting:

- **Pak Rifki secara pribadi:** tidak mempermasalahkan
- **Pak Rifki secara kelembagaan:** menunda, minta dokumen tertulis, minta pendapat dua orang lain
- **Prinsip nomor 1 `CLAUDE.md`:** masih berlaku sampai ada keputusan tertulis. Jangan diubah dulu.

### 7.2b Kenapa restu lisan tidak cukup

Kekhawatiran yang tepat di sini bukan teknis, tapi kelembagaan: **kalau nanti digoreng dosen lain yang tidak setuju datanya keluar.**

Dan di situlah letak masalahnya. Kalau enam bulan lagi ada dosen mempersoalkan, kalimat "Pak Rifki bilang tidak apa apa waktu rapat" itu pembelaan yang lemah. Yang melindungi proyek bukan restu lisan, tapi keputusan tertulis dengan nama nama yang menyetujui.

Jadi permintaan Pak Rifki bikin PDF dan minta pendapat Bu Florita dan Bu Sabrina itu **bukan birokrasi, itu perlindungan buat kamu.** Dia sedang menyebar tanggung jawab ke tempat yang benar. Kerjakan dokumen itu sebagai prioritas, jangan diperlakukan sebagai formalitas.

### 7.2c Cara mengecilkan bahan gorengannya

Sebelum dokumennya ditulis, ada empat langkah teknis yang membuat pertanyaannya jauh lebih sulit dipersoalkan. Ini yang menurutku paling berguna kamu kerjakan.

**1. Jangan kirim identitas sama sekali.** Parser hanya butuh kalimatnya, tidak butuh nama, kode, email, atau nomor telepon dosen. Kirim "Senin sampai Kamis saya tidak bisa, Jumat cuma pagi", terima kembali tanggal terstruktur, lalu tempelkan identitasnya di sisi kita. Yang keluar jadi kalimat anonim tentang hari dalam seminggu.

Kalimat "yang dikirim keluar adalah teks tanpa identitas apa pun" itu jauh lebih sulit dibantah daripada "kami pakai AI cloud". Ini langkah paling murah dan paling besar dampaknya.

Catatannya: sebagian pesan bisa memuat nama mahasiswa (misalnya permintaan pin mahasiswa ke tanggal, poin 2.2). Jadi penyaringan tidak sempurna, dan itu harus disebut apa adanya di dokumen, bukan disembunyikan.

**2. Ukur berapa persen pesan yang benar benar keluar.** Rancangan kita sudah aturan dulu, model belakangan. Kalau `rules.py` menangkap 70 sampai 80 persen pesan, artinya mayoritas pesan tidak pernah meninggalkan mesin sama sekali.

Angka itu bisa diukur sekarang juga pakai korpus Excel yang diberikan Pak Rifki di menit 54:10. "Delapan dari sepuluh pesan tidak pernah keluar dari server kami" itu kalimat yang menyelesaikan perdebatan sebelum dimulai. Dan pengukurannya gratis, datanya sudah ada.

**3. Pastikan pilihannya bisa dibalik.** Prinsip P-06 sudah menetapkan nama model hanya ada di `.env`. Selama endpoint juga diperlakukan begitu, pindah dari DigitalOcean ke Ollama lokal itu ganti konfigurasi, bukan tulis ulang kode.

Artinya ini bukan pintu satu arah. Kalau nanti secara politik tidak bisa dipertahankan, kita balik tanpa membuang pekerjaan. Menyebut sifat ini di dokumen menurunkan taruhan keputusannya, dan orang jauh lebih mudah menyetujui sesuatu yang bisa dibatalkan.

**4. Cari tahu aturan resminya, jangan mengumpulkan pendapat.** Kemungkinan besar Telkom University punya kebijakan klasifikasi data. Kalau ada, pertanyaannya berubah dari "menurut Ibu bagaimana" jadi "apakah ini melanggar aturan nomor sekian". Yang kedua jauh lebih cepat selesai dan tidak bisa digoreng. Bu Florita atau Bu Sabrina kemungkinan tahu ada tidaknya.

### 7.2d Isi dokumen perbandingan yang diminta

Bingkai yang paling jujur:

> Pilihannya bukan murah lawan mahal. Pilihannya **model kecil yang kita kendalikan lawan model besar yang tidak kita kendalikan.**

Yang perlu ada di dalamnya, dan ditulis konkret bukan umum:

- Field apa persis yang keluar, dan field apa yang tidak. Sebutkan satu per satu
- Berapa persen pesan yang tidak pernah keluar karena ditangani aturan
- Bahwa penjadwalan, basis data, dan seluruh identitas dosen tetap di sisi kita. Yang keluar hanya potongan kalimat ketersediaan
- Ketentuan DigitalOcean soal apakah masukan dipakai untuk melatih model. **Perlu dicek dulu, jangan diklaim.** Kalau ternyata tidak dipakai melatih, itu mematikan sebagian besar keberatan, tapi harus dikutip dari halaman resminya
- Biaya kedua opsi berdampingan: sekitar 2 juta setahun lawan sekitar 100 juta sekali beli
- Bahwa keputusannya bisa dibalik lewat konfigurasi

Satu kalimat yang jangan dilupakan: **yang paling mahal bukan uangnya, tapi model kecil yang membuat botnya tidak berguna.** Itu argumen sebenarnya untuk cloud, dan lebih kuat daripada argumen hemat biaya.

### 7.3 Keuntungan yang mungkin terlewat

Baris itu menulis **Qwen3 32B**, delapan kali lebih besar dari qwen3:4b yang kita pakai sekarang.

Ini menjawab dua keluhan sekaligus. Pak Rifki bertanya di menit 27:22 idealnya model seberapa besar untuk bisa diajak ngobrol dengan baik, dan kamu sendiri menjawab kelas 27B sampai 31B. Kamu juga berkali kali bilang botnya tidak akan terasa seperti agent karena modelnya kecil.

Dengan skema ini kita dapat kelas 32B tanpa membeli GPU 24 GB. **Ini nilai terbesar dari tabel tersebut, lebih besar daripada penghematan biayanya.**

### 7.4 Tiga baris yang harus diverifikasi sebelum angka 2 juta dipercaya

Aku tidak bisa memastikan detail DigitalOcean tanpa mengeceknya langsung, jadi tiga hal ini kutandai sebagai yang paling mungkin meleset. Bukan berarti salah, berarti perlu dibuktikan.

**1. SQLite di volume App Platform, apakah benar benar tahan restart.** Ini yang paling berbahaya. App Platform dirancang untuk aplikasi stateless, dan kalau penyimpanan lokalnya tidak persisten, seluruh basis data hilang setiap kali aplikasi di-deploy ulang atau restart. Kerugiannya bukan biaya, tapi kehilangan data. **Cek ini paling pertama.** Kalau ternyata perlu Managed Database, biayanya naik sekitar $15 per bulan, jadi total sekitar 400 ribu per bulan. Masih tidak ada apa apanya dibanding 100 juta.

Catatan yang menenangkan: SQLite sendiri sebenarnya cocok untuk kita, karena aturan P-01 menetapkan hanya API yang boleh menulis ke database, jadi tidak ada masalah banyak penulis bersamaan. Persoalannya murni soal persistensi, bukan soal SQLite-nya.

**2. Hermes muat di 512MB.** Di laptopmu sekarang Hermes memakai 16 GB dan terpakai 97 persen. Pak Rifki sendiri di menit 1:02:50 masih ragu apakah bisa jalan di 4 GB, dan tabel ini mengasumsikan seperdelapan dari angka yang dia ragukan. Kalau ternyata butuh 1 atau 2 GB, tingkat layanannya naik dan baris $5 itu bisa jadi $25 sampai $50.

Ini kebetulan sudah ada di daftar tugasmu (4.1 nomor 9). Naikkan prioritasnya, karena sekarang dia menentukan apakah angka 2 juta itu nyata.

**3. Ukuran paket OR-Tools di DO Functions.** Library `ortools` itu besar, di atas 100 MB, sedangkan platform serverless biasanya membatasi ukuran paket deploy. Perlu dicek muat atau tidak. Kalau tidak muat, solver pindah ke App Platform saja, dan konsekuensinya kecil.

Waktu eksekusi tidak masalah, 11,5 detik jauh di bawah batas platform mana pun.

### 7.5 Yang belum masuk hitungan

Kecil kecil, tapi supaya tidak kaget nanti:

- **Cadangan basis data.** Tidak ada di tabel. Kalau jadi pakai SQLite, ini justru lebih penting, bukan kurang penting.
- **Pengiriman email untuk ICS.** Kalau lewat SMTP pihak ketiga ada biayanya walau kecil. Tapi Pak Rifki sendiri di menit 49:50 mau ICS lewat Telegram, dan kalau itu berhasil baris ini hilang sama sekali.
- **Ollama lokal untuk pengembangan.** Tetap di laptopmu, tidak ada biaya, tapi berarti model saat develop dan saat produksi berbeda. Itu perlu disadari saat menguji, karena hasil di laptopmu tidak otomatis mewakili hasil di produksi.
