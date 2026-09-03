# RAB SiTa di Google Cloud Platform

Rencana anggaran biaya untuk **satu tahun operasional**, seluruhnya di GCP.

Disusun 12 Agustus 2026. Ditujukan untuk pengajuan proposal, jadi tiap angka menyebut
dari mana asalnya dan mana yang terukur, mana yang asumsi.

**Sejak 13 Agustus tidak ada kurs yang dipakai.** Harga rupiah diambil langsung dari
katalog billing Google untuk region Jakarta, jadi tidak ada konversi yang bisa meleset.
Angka yang masih memakai kurs Rp 16.500 per USD tinggal yang bertanda **[HARGA]**.

> **Dokumen ini hanya menghitung uang.** Tidak ada satu baris kode pun yang diubah
> karenanya. Sistem yang berjalan sekarang tetap memakai OpenRouter supaya demo bisa
> diteruskan; pemindahan ke Vertex AI dikerjakan sekalian saat migrasi ke GCP, dan
> pekerjaannya dicatat di bagian 9.

---

## 1. Ringkasan

| Skema | Basis data | Model bahasa | Setahun |
|---|---|---|---:|
| **A. Hemat** | Postgres di VM sendiri | Vertex AI, Singapura | **Rp 3.858.000** **[HARGA]** |
| **B. Dianjurkan** | Cloud SQL terkelola | Vertex AI, Singapura | **Rp 4.189.721** |
| **B-hemat** | Cloud SQL dan VM dimatikan saat sepi | Vertex AI, Singapura | **Rp 2.320.000** |
| **C. Model sendiri** | Cloud SQL | GPU sendiri di Jakarta | **Rp 35.683.000** **[HARGA]** |

Ditambah pos opsional di bagian 6, paling besar perawatan tahunan yang angkanya menunggu
keputusan fakultas.

**Tiga hal yang paling menentukan, dan sebaiknya dibaca sebelum angkanya:**

1. **Biaya modelnya nyaris nol, Rp 25.312 setahun.** Bukan salah ketik. Bot ini memanggil
   model hanya untuk kalimat dosen yang tidak terurai aturan, dan itu 18,2% dari jawaban.
   Yang mahal bukan modelnya melainkan **menjalankan model sendiri**, dan bedanya
   1.400 kali lipat
2. **Komputasinya masuk kuota gratis Cloud Run**, memakai 0,23% dari kuota setahun.
   Syaratnya satu: bot harus memakai webhook, bukan polling. Kalau tidak, biayanya naik
   ke sekitar Rp 30 juta setahun, dan itu satu keputusan teknis, bukan soal harga
3. **Dua pos berjalan terus: basis data dan mesin bot admin.** Basis data Rp 2,9 juta
   setahun, mesin bot admin sekitar Rp 1,1 juta, dan keduanya bisa dimatikan di luar musim
   sidang. Bot admin butuh mesinnya sendiri karena Hermes menyimpan percakapan di SQLite
   lokal, jadi ia tidak bisa ikut tidur di Cloud Run seperti bot dosen

**Satu hal yang harus dibaca sebelum bagian residensi data.** Diperiksa langsung ke API
13 Agustus: **Jakarta tidak melayani Gemini.** Datanya tetap tersimpan di Indonesia, tapi
pemrosesan modelnya di Singapura. Yang menyeberang cuma kalimat ketersediaan tanpa nama,
NIM, maupun kode dosen. Rinciannya di bagian 8b, dan itu bagian yang paling mungkin
ditanyakan di sidang proposal.

---

## 2. Cara membaca dokumen ini

**Yang terukur dan yang asumsi dibedakan**, karena reviewer berhak tahu mana yang bisa
dibantah:

| Tanda | Artinya |
|---|---|
| **[UKUR]** | Diukur sendiri di proyek ini, perintahnya disebutkan, bisa diulang |
| **[HITUNG]** | Diturunkan dari angka [UKUR] lewat perkalian yang ditulis terbuka |
| **[ASUMSI]** | Perkiraan pemakaian. Dasarnya disebut, tapi tetap perkiraan |
| **[HARGA]** | Harga yang **belum** diambil dari katalog Google. Sejak 13 Agustus tinggal dua pos |

Sifat tiap pos:

| Tanda | Artinya |
|---|---|
| **WAJIB** | Tanpa ini sistem tidak jalan |
| **OPSIONAL** | Bisa dicoret, dan akibatnya disebutkan |

**Region yang diasumsikan `asia-southeast2` (Jakarta)**, karena ada kewajiban menyimpan
data di Indonesia dan itu pertanyaan Pak Rifki di meet 30 Juli. Harga Jakarta lebih mahal
daripada region Amerika; di sini dipakai **asumsi +30%** dari harga daftar `us-central1`.
Angka pastinya perlu dicek di GCP Pricing Calculator.

---

## 3. Dasar perhitungan

### 3.1 Ukuran masalahnya

| Besaran | Angka | Sumber |
|---|---:|---|
| Dosen aktif | 183 | data FIF, satukan_dosen |
| Mahasiswa per periode | 437 | data sungguhan 2526-1 |
| Periode sidang setahun | 2 | akademik |
| Lama satu periode aktif | ~6 minggu | pengamatan |
| Jawaban ketersediaan per periode | ~200 | **[ASUMSI]** dari korpus 951 jawaban yang mencakup 4 sampai 5 periode |
| Jawaban yang butuh model | **18,2%** | **[UKUR]** `python -m scripts.ukur_korpus` |

### 3.2 Volume setahun

| Besaran | Angka | Cara |
|---|---:|---|
| Permintaan ke bot dosen | 3.660 | **[HITUNG]** 183 dosen x 10 pesan x 2 periode |
| Panggilan model NLU | 72 | **[HITUNG]** 200 jawaban x 18,2% x 2 periode |
| Giliran bot admin | 600 | **[ASUMSI]** 300 per periode |
| Penyusunan jadwal | 20 | **[ASUMSI]** 10 per periode, termasuk penyusunan ulang |

**10 pesan per dosen per periode** itu perkiraan yang wajar dan sengaja dibuat longgar:
membuka tautan, mengisi ketersediaan, melihat jadwal, menerima sidang, dan sesekali
menyampaikan kendala. Kalau kenyataannya dua kali lipat, kesimpulan bagian 4 tidak
berubah sama sekali, karena pemakaiannya masih di bawah 0,5% kuota gratis.

### 3.3 Kebutuhan mesin penyusun jadwal

Diukur ulang 12 Agustus, **dan hasilnya mengoreksi angka yang tercatat sebelumnya.**

| Mahasiswa | Worker | Puncak memori | Waktu |
|---:|---:|---:|---:|
| 100 | 2 | 412 MB | 3,7 sampai 5,7 dtk |
| 437 | 1 | 996 MB | 96,5 dtk |
| **437** | **2** | **1.515 sampai 1.520 MB** | **22 sampai 53 dtk** |
| 437 | 4 | 2.280 MB | 25,5 dtk |
| 437 | 8 | 3.510 sampai 3.741 MB | 20,5 sampai 49,9 dtk |
| 600 | 2 | 2.050 sampai 2.067 MB | 31,2 sampai 74,5 dtk |
| 600 | 8 | 3.316 sampai 3.505 MB | 22,6 sampai 54,4 dtk |

**[UKUR]** Tiap baris dijalankan di proses terpisah, dan memorinya diambil dengan
mencuplik selama solver bekerja. Diukur dua kali, 12 Agustus, dan **rentangnya ditulis
apa adanya alih-alih diambil yang terbaik**.

**Kenapa waktunya berentang selebar itu, dan kenapa memorinya tidak.** Pengukuran kedua
berjalan sementara mesin ini mengerjakan hal lain, dan waktu solver mengikuti beban
mesin. Memorinya tidak: 1.515 lawan 1.520 MB, selisih tiga per seribu.

Jadi **angka memori di tabel ini bisa dipakai memesan mesin, sementara angka waktunya
harus dibaca sebagai batas atas kasar**, bukan janji. Yang tidak berubah oleh beban:
semuanya OPTIMAL, dan **semuanya di bawah batas produksi 120 detik**, termasuk yang
paling lambat (74,5 detik).

> **Koreksi terhadap angka lama.** Dokumen sebelumnya mencatat 437 mahasiswa memakai
> **398 MB** dan menyimpulkan **"1 GB cukup"**. Angka itu salah, dan sebabnya jelas
> begitu diperiksa: memorinya diambil **sesudah** solver selesai, saat struktur
> pencarian sudah dilepas. Diukur ulang, sisa memori sesudah selesai memang 413 MB,
> hampir persis angka lama, sementara **puncaknya 3.510 MB**.
>
> Akibatnya nyata: kontainer 1 GB akan **dibunuh di tengah penyusunan**, bukan melambat.
> Kalau angka lama dipakai untuk memesan mesin, penjadwalan tidak akan pernah selesai di
> produksi dan sebabnya sulit ditebak.

**Yang dipilih untuk RAB ini: 2 vCPU, 4 GiB, 2 worker.** Alasannya ada di tabel:
2 worker sama cepatnya dengan 8 worker, tapi memakai **1,5 GB alih-alih
3,5 GB**. Memberi 4 GiB berarti margin lebih dari dua kali lipat puncaknya, cukup untuk
600 mahasiswa sekalipun.

---

## 4. Komputasi: Cloud Run

**WAJIB.** Dua layanan, bot dosen dan bot admin, plus penyusunan jadwal yang jalan di
layanan yang sama.

### 4.1 Pemakaian dibandingkan kuota gratis

| Bagian | Detik-vCPU setahun | Cara |
|---|---:|---|
| Bot dosen, pesan biasa | 179 | **[HITUNG]** 3.588 x 0,05 dtk **[UKUR]** penanganan 3 sampai 11 milidetik |
| Bot dosen, pesan yang lewat model | 180 | **[HITUNG]** 72 x 2,5 dtk **[UKUR]** panggilan model 2,1 sampai 2,7 dtk |
| Bot admin | 3.600 | **[HITUNG]** 600 giliran x 3 dtk x 2 vCPU |
| Penyusunan jadwal | 1.000 | **[HITUNG]** 20 x 25 dtk x 2 vCPU |
| **Jumlah** | **4.959** | |

| | Angka |
|---|---:|
| Kuota gratis Cloud Run **[HARGA]** | 180.000 detik-vCPU per bulan |
| Kuota setahun | 2.160.000 detik-vCPU |
| Pemakaian kita | **0,23%** |

**Biaya komputasi: Rp 0.** Pemakaiannya 435 kali lebih kecil daripada kuotanya. Bahkan
bila perkiraan volumenya meleset sepuluh kali lipat, masih di dalam kuota.

### 4.2 Dan inilah syaratnya

Angka nol di atas **hanya berlaku bila kontainer boleh tidur saat tidak ada pesan**
(scale to zero). Itu menuntut Telegram yang menghubungi kita, bukan sebaliknya:

```
Polling  : bot bertanya terus ke Telegram  -> kontainer hidup 24 jam
Webhook  : Telegram menghubungi bot        -> kontainer hidup saat dipakai
```

Sekarang **kedua bot memakai polling**, karena laptop tidak punya alamat HTTPS publik dan
di laptop itu pilihan yang benar. Di Cloud Run yang justru punya HTTPS, polling membuang
keunggulan utamanya.

| Keadaan | Biaya setahun |
|---|---:|
| Webhook, kontainer tidur saat sepi | **Rp 0**, di dalam kuota gratis |
| Polling, satu kontainer hidup terus | Rp 15.046.000 |

Dihitung dari harga katalog Jakarta: Rp 0,390366 per vCPU-detik dan Rp 0,043374 per
GiB-detik, satu kontainer 1 vCPU dan 2 GiB hidup 31.536.000 detik setahun.

**Yang dihitung di sini cuma bot dosen.** Versi sebelumnya dokumen ini mengalikan dua,
karena menganggap bot admin juga jadi layanan Cloud Run. **Itu keliru**, dan sebabnya
ditemukan 14 Agustus: bot admin berjalan di atas Hermes, dan Hermes menyimpan seluruh
percakapannya di SQLite lokal, jadi Cloud Run memang bukan rumahnya sama sekali. Lihat
bagian 8f.

Jadi selisih antara Rp 0 dan Rp 15 juta bukan soal harga, melainkan **satu keputusan
teknis**, dan untuk bot dosen keputusan itu sudah dikerjakan: `app/webhook.py`, 13
Agustus.

---

## 5. Pos wajib lainnya

### 5.1 Basis data

**WAJIB.** Satu-satunya pos yang berjalan terus menerus, dan karena itu yang terbesar.

Datanya sendiri kecil sekali: **[UKUR]** basis data sekarang 280 KB untuk 13 mahasiswa.
Pada 437 mahasiswa, 183 dosen, dan jejak audit satu periode, perkiraannya **di bawah
20 MB per periode**. Ukuran penyimpanan yang dibayar ditentukan **minimum layanan**, bukan
oleh data kita.

Harga di tabel ini dari katalog billing Google untuk Jakarta, diambil 13 Agustus 2026.

| Pilihan | Per bulan | Setahun | Catatan |
|---|---:|---:|---|
| Cloud SQL `db-f1-micro`, 0,6 GB | Rp 180.743 | Rp 2.168.917 | Rp 247,59 per jam |
| Penyimpanan standard 10 GB | Rp 39.940 | Rp 479.283 | Rp 3.994,02 per GiB-bulan |
| Cadangan 10 GB | Rp 21.145 | Rp 253.738 | penyimpanan murah, Rp 2.114,48 per GiB-bulan |
| **Cloud SQL, jumlah** | **Rp 241.828** | **Rp 2.901.938** | |
| Cloud SQL `db-g1-small`, 1,7 GB | Rp 600.278 | Rp 7.203.337 | kalau 0,6 GB terbukti tidak cukup |
| VM `e2-small` + disk 20 GB **[HARGA]** | Rp 305.000 | Rp 3.663.000 | Postgres pasang sendiri |
| VM `e2-micro` + disk 20 GB **[HARGA]** | Rp 174.000 | Rp 2.088.000 | 1 GB RAM, ketat untuk Postgres |

**Satu risiko baru yang muncul justru dari harga sungguhan.** Naik satu kelas dari
`db-f1-micro` ke `db-g1-small` bukan naik sedikit, melainkan **3,3 kali lipat**, dari
Rp 2,9 juta jadi Rp 7,2 juta setahun. Sementara 614 MB RAM memang tipis untuk Postgres.
Datanya sendiri di bawah 20 MB, jadi kemungkinan besar cukup, tapi ini yang harus diukur
paling awal sesudah periode pertama jalan, bukan diasumsikan.

**Cloud SQL lebih murah daripada VM `e2-small`**, dan itu mungkin di luar dugaan. Sebabnya
kelas terkecil Cloud SQL memakai CPU berbagi, sementara `e2-small` memberi 2 vCPU yang
tidak kita butuhkan. Ditambah cadangan otomatis dan penambalan keamanan yang di jalur VM
harus dikerjakan orang, **Cloud SQL yang dianjurkan**.

**Bisa dimatikan di luar musim sidang.** Cloud SQL boleh dihentikan, dan saat berhenti
yang dibayar cuma penyimpanannya:

| | Setahun |
|---|---:|
| Hidup 12 bulan | Rp 2.901.938 |
| **Hidup 3 bulan, berhenti 9 bulan** | **Rp 1.021.512** |

Akibatnya harus disebut: selama berhenti, **kedua bot tidak dapat menjawab apa pun.**
Sesudah jadwal diekspor ke SIPETA memang tidak ada lagi yang perlu dijawab, tapi ini
keputusan yang perlu disepakati, bukan diambil diam-diam demi hemat Rp 1,9 juta.

### 5.2 Model bahasa, Vertex AI

**WAJIB**, dan menggantikan OpenRouter sepenuhnya sesuai keputusan Iqbal 12 Agustus.

**Modelnya berganti, karena flash-lite tidak ada di Asia Tenggara.** Diperiksa langsung ke
API 13 Agustus: ketiga versi flash-lite menjawab 404 di Singapura, dan Jakarta tidak
melayani Gemini sama sekali. Yang tersedia paling dekat `gemini-2.5-flash`, dipanggil ke
`asia-southeast1`.

| Pemakaian | Token masuk | Token keluar | Jumlah setahun | Biaya |
|---|---:|---:|---:|---:|
| NLU ketersediaan **[UKUR]** | 321 | 93 | 72 panggilan | Rp 427 |
| Bot admin **[UKUR]** | 6.425 | 150 | 600 giliran | Rp 24.885 |
| **Jumlah** | | | | **Rp 25.312** |

Harga katalog Google, 13 Agustus 2026: `gemini-2.5-flash` Rp 0,0054 per token masuk dan
Rp 0,0452 per token keluar.

Kalau nanti terpaksa naik ke `gemini-3.5-flash`, tarif regionalnya Rp 0,0298 masuk dan
Rp 0,1789 keluar, dan totalnya jadi **Rp 132.867 setahun**. Masih kecil, jadi mutu boleh
jadi alasan memilih, bukan harga.

Angka ini kecil sekali dan itu memang benar, bukan salah hitung. Sebabnya dua:

1. **82% jawaban dosen tidak pernah menyentuh model.** **[UKUR]** Parser aturan menangani
   68,8% ditambah 13% jawaban "bebas". Model hanya dipanggil untuk sisanya
2. **Yang dikirim cuma kalimatnya**, tanpa tambahan apa pun dari sistem, jadi promptnya
   pendek. **Tapi kalimat itu apa adanya:** diukur 14 Agustus dari 3.905 jawaban
   sungguhan, **168 yaitu 4,3% memuat NIM 10 digit** dan 3,8% menyebut nama mahasiswa,
   karena dosennya sendiri menuliskan. Versi dokumen sebelumnya menulis "tanpa nama,
   kode, maupun NIM" tanpa syarat, dan itu SALAH

**Soal residensi data, jawabannya harus dipisah dua bagian, dan itu bukan pilihan
melainkan keadaan.** Diperiksa 13 Agustus: Jakarta tidak melayani Gemini, jadi tidak ada
cara memroses model di dalam Indonesia lewat layanan terkelola.

| | Di mana |
|---|---|
| Seluruh data mahasiswa, dosen, jadwal, jejak audit | **Indonesia**, Cloud SQL Jakarta |
| Pemrosesan model bahasa | **Singapura**, `asia-southeast1` |

Yang menyeberang cuma kalimat ketersediaan yang diketik dosen, dan kalimat itu **tidak
memuat nama, NIM, maupun kode dosen**, karena promptnya memang hanya berisi kalimatnya.
Contohnya "saya tidak bisa Selasa pagi". Itu yang membuat pemisahan ini bisa dipertahankan,
bukan sekadar disebutkan.

Yang tidak boleh diklaim: bahwa seluruh pemrosesan terjadi di Indonesia. Lihat bagian 8b.

### 5.3 Pendukung

Semuanya **WAJIB**, dan semuanya kecil.

| Pos | Setahun | Dasar |
|---|---:|---|
| Secret Manager, 6 rahasia | Rp 78.073 | Rp 1.084,35 per versi per bulan, harga katalog |
| Artifact Registry, ~2 GB image **[HARGA]** | Rp 39.000 | 0,5 GB pertama gratis |
| Cloud Storage, cadangan dan ekspor | Rp 24.940 | 5 GB x Rp 415,67 per GiB-bulan, harga katalog |
| Jaringan keluar **[HARGA]** | Rp 31.000 | **[ASUMSI]** ~1 GB per bulan |
| Cloud Logging | Rp 0 | 50 GiB per bulan gratis, pemakaian kita jauh di bawah |
| **Jumlah** | **Rp 173.013** | |

Satu rahasia lebih sedikit daripada yang dikira: **tidak ada kunci Vertex AI**. Model
dipanggil memakai identitas mesinnya sendiri, jadi tidak ada kunci untuk disimpan,
dirotasi, atau bocor. Terbukti 14 Agustus: bot admin memanggil Vertex tanpa satu pun kunci
di VM-nya, dan hal yang sama berlaku untuk Google Sheets.

Yang dihitung tujuh: dua token bot, dua secret webhook, sandi basis data, sandi SMTP, dan
kredensial Google Sheets.

**Yang perlu diketahui pengambil keputusan**, karena ini yang menahan deploy bot dosen per
14 Agustus: memakai Secret Manager menuntut **satu pemberian peran** dari pemilik project,
sekali, kurang dari satu menit. Sebabnya peran `Editor` sengaja tidak diberi hak membaca
rahasia oleh Google, supaya orang yang bisa deploy tidak otomatis bisa mengintip seluruh
sandi. Penjelasan lengkapnya, ditulis untuk dibaca orang non-teknis, ada di
`PENJELASAN-secret-manager.md`.

Bot admin tidak butuh ini sama sekali, karena ia di VM yang punya disk, jadi rahasianya
cukup di berkas `.env` seperti di laptop.

### 5.4 Mesin bot admin

**WAJIB**, dan ini pos yang baru muncul 14 Agustus. Sebelumnya bot admin dikira ikut
menumpang Cloud Run tanpa biaya tambahan.

Hermes menyimpan seluruh percakapannya di SQLite lokal, jadi ia butuh disk yang bertahan
dan hanya boleh dijalankan satu proses. Keduanya bertentangan dengan cara Cloud Run
bekerja. Rinciannya di bagian 8f.

| Pilihan | Setahun | Catatan |
|---|---:|---|
| Cloud Run `min-instances=1` | ~Rp 15.046.000 | Tetap tidak aman, instans bisa diganti sewaktu-waktu dan state ikut hilang |
| Cloud Run dihangatkan saat musim sidang | ~Rp 750.000 | State hilang tiap malam dan akhir pekan |
| VM `e2-small` 2 GiB, 3 bulan | Rp 1.117.117 | **TIDAK CUKUP** untuk solver, lihat di bawah |
| **VM `e2-medium` 4 GiB, 3 bulan** | **Rp 2.008.687** | **Dianjurkan.** SQLite di disk sungguhan, dan solver muat |
| IP eksternal, 3 bulan | Rp 197.888 | wajib, tanpa ini VM tidak punya akses internet keluar |
| VM `e2-standard-2` 8 GiB, 3 bulan | Rp 3.791.834 | muat 8 worker tanpa ubah kode, tapi 64% di atas seluruh anggaran |

**Kenapa naik dari `e2-small`, dan ini ketahuan 14 Agustus sesudah VM-nya jadi.**
Penyusunan jadwal berjalan di mesin ini, bukan di Cloud Run, karena `susun_jadwal` itu
alat MCP dan MCP hidup bersama Hermes. Angkanya tidak cocok:

| | |
|---|---:|
| RAM `e2-small` | 1.971 MB |
| Terpakai Hermes | 765 MB |
| Sisa | ~1.205 MB |
| Puncak solver, 2 worker | **1.520 MB** |
| Puncak solver, 8 worker, bawaan solver | **3.510 MB** |

Solver akan **dibunuh di tengah penyusunan**, dan gejalanya bukan pesan kesalahan
melainkan bot yang diam.

Dua perubahan menyelesaikannya: `e2-medium` dengan 4 GiB, dan `SOLVER_WORKER=2` yang
sudah terukur **sama cepatnya dengan 8**, 23,5 detik lawan 20,5, dengan kurang dari
separuh memori. Dibuktikan pada 437 mahasiswa: OPTIMAL, nol pelanggaran.

**Diukur di VM 14 Agustus, bukan lagi diperkirakan.** 437 mahasiswa, 2 worker:
puncak **1.656 MB**, OPTIMAL, nol pelanggaran, **58,8 detik**. Muat di `e2-medium` dengan
sisa sekitar 1,7 GB sesudah Hermes.

**Bentuk ketersediaan sungguhan sudah diukur juga, 14 Agustus, dan hasilnya
melegakan.** Bentuknya diambil dari 951 jawaban dosen yang benar-benar ada, bukan
dikarang: porsi hari kerja yang diblokir bertengah 14,3% tapi berata 31,7%, dan 83 dari
512 dosen memblokir hampir seluruh bulan.

| 437 mahasiswa, 2 worker | Puncak | Waktu |
|---|---:|---:|
| Bentuk acak merata, cara lama | 1.774 MB | 43,3 detik |
| **Bentuk sungguhan** | **1.714 MB** | **41,9 detik** |

Keduanya OPTIMAL dengan nol pelanggaran. Bentuk sungguhan sedikit **lebih ringan**, dan
sebabnya masuk akal: dosen yang nyaris tidak bisa sama sekali memangkas ruang cari, bukan
memperbesarnya.

Jadi `e2-medium` 4 GiB cukup, dan itu sekarang berdasarkan pengukuran pada bentuk yang
menyerupai kenyataan. Yang tetap perlu diingat: waktu di VM 2,5 kali lebih lambat daripada
di laptop, jadi 42 detik di sini berarti sekitar 100 detik di sana, dari anggaran 120.

Harga katalog Jakarta: Rp 407 per jam saat hidup, ditambah disk 20 GB
Rp 627 per hari yang tetap ditagih walau VM dimatikan. Ditagih per detik, jadi
mematikannya di luar jam kerja benar-benar memangkas tagihan.

`e2-small` itu mesin **berbagi inti**: 0,5 vCPU dan 2 GiB, bukan 2 vCPU seperti yang
namanya sugestikan. Salah membaca ini membuat perkiraan meleset tiga kali lipat.
`e2-micro` lebih murah tapi RAM-nya 1 GB, dan itu ketat untuk Hermes. Selisihnya kecil
dibandingkan risiko proses dibunuh kehabisan memori di tengah percakapan admin.

**Akibat yang harus disepakati, bukan diambil diam-diam:** VM yang dimatikan berarti bot
admin tidak menjawab apa pun di luar musim sidang. Sama seperti keputusan mematikan Cloud
SQL di bagian 5.1.

Di VM, **polling tidak apa-apa**. Proses yang memang hidup terus tidak rugi apa pun dengan
bertanya ke Telegram. Webhook cuma perlu di tempat yang menagih per detik.

---

## 6. Pos opsional

Semua di bawah ini bisa dicoret, dan akibat mencoretnya disebutkan.

| Pos | Setahun | Kalau dicoret |
|---|---:|---|
| **Domain sendiri** `.id` | Rp 250.000 | Tetap jalan memakai `run.app` bawaan Cloud Run, HTTPS-nya sudah gratis dan otomatis. Domain hanya soal nama yang enak dibaca. Domain `ac.id` biasanya disediakan kampus tanpa biaya |
| **Cadangan risiko 15%** | Rp 488.000 | Tidak ada bantalan bila harga berubah, kurs bergerak, atau pemakaian lebih besar daripada perkiraan |
| **GPU model sendiri** | Rp 32.432.000 | Model tetap jalan lewat Vertex AI dengan biaya Rp 25.312. Lihat bagian 7, dan catatan R2 di bagian 8d: angka ini dihitung untuk L4 dan perlu diperiksa ulang untuk RTX PRO 6000 yang ternyata ada di Jakarta |
| **Perawatan tahunan** | menunggu keputusan | Tidak ada yang bertanggung jawab saat sistem rusak. Lihat catatan di bawah |

### Perawatan, satu-satunya pos yang angkanya belum bisa saya isi

Bu Lathifah menanyakannya dua kali dan agak keras: *"jangan membuat aplikasi yang tidak
ada operasionalnya, itu malah bikin ribet"*. Yang beliau maksud bukan nama di dokumen,
tapi orang yang benar-benar siap dihubungi, seperti Pak Isman untuk SIPETA.

Ini **bukan biaya cloud**, jadi angkanya bukan wewenang saya. Yang bisa saya sebutkan
bentuk pekerjaannya, supaya siapa pun yang mengisi angkanya punya dasar:

| Pekerjaan | Perkiraan beban |
|---|---|
| Menjalankan sistem tiap periode sidang | 2 hari kerja per periode, 4 hari setahun |
| Memperbaiki bila ada yang rusak | tidak terjadwal, perlu orang yang siap dihubungi |
| Memperbarui data dosen tiap semester | setengah hari per periode |
| Menambal keamanan dan memperbarui pustaka | 1 hari per tahun |

**Total sekitar 6 sampai 7 hari kerja setahun**, di luar penanganan kerusakan. Kalau
fakultas menugaskan staf yang sudah ada, biayanya nol dan yang dibutuhkan penunjukan
namanya. Kalau perlu honor, angkanya mengikuti standar fakultas.

---

## 7. Skema C: menjalankan model sendiri

**OPSIONAL**, dan ditulis lengkap karena berhubungan dengan **prinsip 1 proyek ini**:
seluruh komponen AI berjalan di mesin sendiri, tidak ada data dosen atau mahasiswa yang
dikirim ke API model pihak lain.

**Alasan skema ini berubah sejak 13 Agustus.** Sebelumnya ini dianggap jalan tambahan
untuk yang ingin prinsip 1 dipenuhi harfiah. Sekarang ia satu-satunya cara memroses
kalimat dosen **di dalam Indonesia**, karena Jakarta terbukti tidak melayani Gemini sama
sekali. Jadi bila residensi penuh jadi syarat, ini bukan pilihan mewah melainkan
satu-satunya jalan.

Angka di bawah dihitung untuk L4 dan **perlu diperiksa ulang**: daftar akselerator Jakarta
13 Agustus menunjukkan yang tersedia di sana bukan L4, melainkan T4 dan RTX PRO 6000.
Lihat bagian 8d.

| Pilihan **[HARGA]** | Per jam | 3 bulan nonstop | Setahun nonstop |
|---|---:|---:|---:|
| GPU L4 24 GB, on-demand | Rp 15.000 | **Rp 32.432.000** | Rp 131.531.000 |
| GPU L4 24 GB, spot | Rp 6.000 | Rp 12.973.000 | Rp 52.613.000 |
| GPU T4 16 GB, on-demand | Rp 7.400 | Rp 16.216.000 | Rp 65.766.000 |

Yang perlu dilihat pengambil keputusan, dan sebaiknya disebut apa adanya:

**Menjalankan model sendiri sekitar 1.300 kali lebih mahal daripada memanggil Vertex AI**,
untuk pekerjaan yang sama persis: menguraikan 72 kalimat dosen setahun. Rp 32 juta
berbanding Rp 25 ribu.

Sebabnya bukan modelnya mahal, melainkan **GPU dibayar per jam menyala, bukan per
pemakaian**. 72 panggilan setahun berarti GPU-nya menganggur lebih dari 99,99% waktunya.

Kalau prinsip 1 tetap harus dipenuhi, dua jalan yang jauh lebih murah:

1. **`NLU_OFFLINE=1`, biaya Rp 0.** **[UKUR]** 81,8% jawaban tetap terurai penuh oleh
   parser aturan; 18,2% sisanya dosen diminta menulis ulang dengan tanggal yang jelas.
   Tidak ada satu kalimat pun yang keluar dari mesin
2. **Model kecil di CPU.** Belum diukur di proyek ini, dan jangan dimasukkan RAB sebelum
   diukur

---

## 8. Risiko, dan apa yang harus dicek sebelum diajukan

| # | Risiko | Akibat bila benar | Cara memastikan |
|---|---|---|---|
| ~~**R1**~~ | ~~Gemini belum tentu ada di Jakarta~~ **TERJAWAB 13 Agustus: TIDAK ADA.** Jakarta tidak melayani Gemini sama sekali | Sudah terjadi, dan sudah ditangani: aplikasi tetap Jakarta, model dipanggil ke Singapura, batas klaim residensi ditulis apa adanya | Sudah diperiksa langsung ke API, lihat bagian 8b |
| **R2** | **GPU di Jakarta.** DIKOREKSI 13 Agustus: bukan cuma T4, ada RTX PRO 6000 | Skema C belum tentu semahal yang tertulis di bagian 7, dan perlu dihitung ulang | Sudah didaftar dari API, lihat bagian 8d |
| ~~**R3**~~ | ~~Harga daftar ditambah asumsi +30%~~ **TERJAWAB 13 Agustus.** Harga rupiah diambil dari katalog billing Google | Total turun sekitar 5%. Tidak ada lagi asumsi kurs maupun uplift | Sudah diambil, lihat bagian 8e |
| **R4** | Kuota gratis Cloud Run bisa berubah sewaktu-waktu | Pos yang sekarang Rp 0 jadi berbiaya | Halaman harga Cloud Run |
| **R5** | **Bot admin tidak bisa di Cloud Run.** DIKOREKSI 14 Agustus: Hermes menyimpan seluruh percakapannya di SQLite lokal | Sudah terjadi. Pos baru Rp 1,1 juta setahun untuk VM, lihat bagian 5.4 | Sudah diperiksa langsung ke pemasangan Hermes, lihat bagian 8f |
| **R6** | Instans uji solver **sintetis**, ketersediaan dosen acak merata padahal aslinya bergerombol | Waktu dan memori sungguhan bisa lebih berat | Ukur ulang sesudah data dosen sungguhan masuk |
| **R7** | Volume pemakaian **[ASUMSI]**, belum ada satu periode pun yang berjalan di produksi | Angka komputasi bergeser, tapi marginnya 435 kali | Catat pemakaian periode pertama |

### 8a. Hermes memang mendukung webhook, tapi itu ternyata bukan pertanyaannya

Diperiksa 12 Agustus langsung ke sumber Hermes,
`plugins/platforms/telegram/adapter.py` baris 3576: `TELEGRAM_WEBHOOK_URL`,
`TELEGRAM_WEBHOOK_PORT`, dan `TELEGRAM_WEBHOOK_SECRET` semuanya ada.

Kesimpulan yang ditarik waktu itu, bahwa berarti bot admin bisa ikut tidur di Cloud Run
dengan biaya Rp 0, **ternyata salah**, dan salahnya bukan di bagian webhooknya. Lihat
bagian 8f.

Dicatat apa adanya karena ini pelajaran yang berulang: satu kemampuan yang terbukti ada
tidak berarti seluruh rencana yang bergantung padanya ikut terbukti. Yang diperiksa 12
Agustus cara Hermes MENERIMA pesan; yang tidak diperiksa di mana Hermes MENYIMPAN
percakapannya, dan justru itu yang menentukan.

### 8b. R1 TERJAWAB 13 Agustus, dan jawabannya tidak seperti yang diharapkan

Iqbal menjalankan sendiri pemeriksaannya di project `government-and-bussiness-fif`.
Perintahnya ada di `CEK-GCP.md`.

**Jakarta tidak melayani Gemini.** Model yang sama, project yang sama, token yang sama,
badan permintaan yang sama, dalam menit yang sama:

| Region | `gemini-2.5-flash` |
|---|---|
| `us-central1` | **200** |
| `asia-northeast1` | **200** |
| `asia-southeast1` Singapura | **200** |
| `asia-southeast2` **Jakarta** | **400** `FAILED_PRECONDITION` |

Tiga region menjawab dan satu menolak, jadi yang membedakan region-nya: bukan billing,
bukan izin, bukan bentuk permintaannya. Pesan `FAILED_PRECONDITION` biasanya berarti
billing belum aktif, dan justru perbandingan inilah yang menutup tafsir itu, karena
billing tidak bisa hidup di tiga region dan mati di satu.

Kalau ditanya di sidang proposal, **perbandingan terkendali ini buktinya**, bukan pesan
kesalahannya. Pesannya sendiri tidak menyebut region sama sekali.

Yang juga terpastikan, dan ini menutup sisa pertanyaan dari 12 Agustus:

| Model | Jakarta | Singapura |
|---|---|---|
| `gemini-2.5-flash-lite` | 400 | **404** |
| `gemini-3.1-flash-lite` | 400 | **404** |
| `gemini-3.5-flash-lite` | 400 | **404** |
| `gemini-2.5-flash` | 400 | **200** |
| `gemini-3.5-flash` | 400 | **200** |

Jadi **flash-lite tidak ada di Asia Tenggara sama sekali**, dan model NLU yang dipakai
sekarang tidak punya padanan langsung di sini. Yang tersedia paling dekat
`gemini-2.5-flash`.

**Akibatnya untuk keputusan region**, dan ini yang diputuskan Iqbal 13 Agustus: aplikasi
tetap di Jakarta, model dipanggil ke Singapura. Yang keluar Indonesia cuma kalimat
ketersediaan dosen, tanpa nama, tanpa NIM, tanpa kode dosen, karena memang cuma itu yang
dikirim ke model. Batas klaim residensinya harus ditulis apa adanya di proposal: **data
tersimpan di Indonesia, pemrosesan model di Singapura.** Mengklaim lebih dari itu tidak
akan bertahan kalau ada yang memeriksa.

### 8c. Yang tidak terbukti, dan sengaja dicatat

Sempat disimpulkan bahwa katalog billing jadi bukti ketiga, karena tidak memuat satu pun
SKU Gemini untuk Jakarta. **Itu keliru dan dicabut.** Seluruh SKU Gemini ditandai `global`
di kolom region, termasuk yang melayani Singapura, jadi ketidakhadiran Jakarta di kolom itu
tidak berarti apa-apa. Buktinya tetap dua, yaitu probe API dan dokumentasi Google, dan
keduanya sudah cukup.

Dicatat karena ini pola yang berulang di proyek ini: artefak pengukuran hampir dilaporkan
sebagai temuan. Sebelumnya kunci API yang habis terbaca 51/52, dan Kimi K2 terbaca 0/36
padahal cuma tidak mendukung JSON mode.

### 8d. R2 DIKOREKSI: Jakarta bukan cuma T4

```
nvidia-tesla-t4          asia-southeast2-a, -b
nvidia-rtx-pro-6000      asia-southeast2-b, -c
```

Dokumentasi yang dibaca 13 Agustus menyebut Jakarta hanya punya T4, dan atas dasar itu
jalur "jalankan model sendiri di Jakarta" sempat dianggap tertutup. **Daftar dari API
membantahnya.** RTX PRO 6000 jauh di atas T4, dan skema C perlu dihitung ulang dengan
kartu itu sebelum disebut mahal atau mustahil.

Angka VRAM dan harga per jamnya belum diambil, jadi bagian 7 belum diperbarui. Yang
berubah sekarang satu hal: **R2 tidak boleh ditutup dengan alasan "cuma T4"**, karena itu
tidak benar.

### 8e. R3 TERJAWAB: harga dari katalog Google, bukan dikira-kira

Seluruh angka di bawah rupiah langsung dari Cloud Billing Catalog API, region
`asia-southeast2`, diambil 13 Agustus 2026. **Tidak ada konversi kurs dan tidak ada asumsi
+30% lagi**, karena katalognya memang menerbitkan harga dalam rupiah.

| Pos | Harga katalog |
|---|---:|
| Cloud Run, CPU | Rp 0,390366 per vCPU-detik |
| Cloud Run, memori | Rp 0,043374 per GiB-detik |
| Cloud SQL Postgres, instans mikro | Rp 247,59 per jam |
| Cloud SQL Postgres, instans kecil | Rp 822,30 per jam |
| Cloud SQL, penyimpanan standard | Rp 3.994,02 per GiB-bulan |
| Cloud SQL, penyimpanan murah untuk cadangan | Rp 2.114,48 per GiB-bulan |
| Cloud Storage standard Jakarta | Rp 415,67 per GiB-bulan |
| Secret Manager, per versi rahasia | Rp 1.084,35 per bulan |
| Gemini 2.5 Flash, token masuk | Rp 0,0054 per token |
| Gemini 2.5 Flash, token keluar | Rp 0,0452 per token |
| Gemini 3.5 Flash regional, token masuk | Rp 0,0298 per token |
| Gemini 3.5 Flash regional, token keluar | Rp 0,1789 per token |

Perubahannya kecil dan dua arah: Cloud SQL sedikit lebih murah daripada perkiraan, model
jadi lebih mahal karena flash-lite tidak tersedia. Totalnya turun sekitar 5%.

Satu catatan cara mengambilnya, supaya tidak terulang. Percobaan pertama hanya mengambil
500 layanan dari 1.777 lalu berhenti tanpa pesan apa pun, sehingga **Cloud SQL, pos
terbesar di dokumen ini, tidak ikut terambil sama sekali** dan nyaris tidak ketahuan.
Skrip yang benar ada di `.gcp-cek/ambil_harga.py`, mengikuti `nextPageToken` sampai habis.

### 8f. Bot admin tidak bisa di Cloud Run, diperiksa 14 Agustus

Diperiksa langsung ke pemasangan Hermes di mesin Iqbal, bukan disimpulkan dari dokumen.

| Bukti | Isinya |
|---|---|
| `%LOCALAPPDATA%\hermes\state.db` | **26 MB**, 4.131 pesan, 1.014 sesi, plus indeks pencarian FTS5 |
| Tabel lain di sana | `delivery_obligations`, `async_delegations`, `gateway_routing` |
| `Dockerfile` Hermes | Mengompilasi SQLite sendiri untuk menghindari bug korupsi WAL |
| Seluruh kode `agent/` | **Nol** dukungan Postgres. Satu-satunya sebutan `postgres` regex penyensor sandi di log |

Tiga akibatnya, dan ketiganya menabrak cara Cloud Run bekerja:

1. **Kontainer Cloud Run tidak punya disk yang bertahan**, jadi `state.db` dibuat ulang
   kosong tiap kontainer dingin dan bot lupa seluruh percakapan tiap kali tidur
2. **Dua instans berarti dua `state.db` berbeda**, jadi percakapan yang sama bisa dilayani
   dua otak yang tidak saling tahu
3. **SQLite di volume jaringan** seperti GCS FUSE mengundang persis korupsi yang
   `Dockerfile` Hermes susah payah hindari

Yang hilang **bukan data sidang**, karena itu ada di Postgres kita. Yang hilang benang
percakapannya, ditambah pekerjaan tertunda di `delivery_obligations`, yaitu janji balasan
yang tidak pernah sampai.

Karena itu bot admin pindah ke VM kecil, dan biayanya masuk sebagai pos baru di bagian 5.4.
Mengemasnya sendiri bukan pekerjaan kita: Hermes sudah punya `Dockerfile`.

**Kenapa ini baru ketahuan sekarang**: yang diperiksa 12 Agustus cara Hermes menerima
pesan, dan itu memang terbukti. Di mana ia menyimpan percakapannya tidak pernah ditanyakan,
padahal justru itu yang menentukan di mana ia boleh dijalankan.

---

## 9. Yang berubah di kode karena OpenRouter tidak boleh dipakai

**Belum dikerjakan, dan memang belum waktunya.** Keputusan Iqbal 12 Agustus: kode tetap
memakai OpenRouter untuk sekarang karena demo masih berjalan, dan pemindahan ke Vertex AI
dikerjakan sekalian saat migrasi ke GCP. Bagian ini ada supaya pekerjaannya masuk hitungan
sejak awal, bukan muncul sebagai kejutan di tengah migrasi.

Bukan pos biaya, tapi harus ada di dokumen supaya tidak dikira gratis dalam arti tidak
perlu dikerjakan.

| Yang tersentuh | Pekerjaan | Besar |
|---|---|---|
| `app/nlu/model.py` | Ganti pemanggilan OpenRouter jadi Vertex AI | kecil, satu tempat |
| Bot admin lewat Hermes | Penyedianya `openrouter` di konfigurasi Hermes, harus diarahkan ke Vertex AI | **belum diselidiki, ini yang paling berisiko** |
| `scripts/bakeoff_admin.py` | Alat ukurnya memanggil OpenRouter | sedang |
| Patokan pilihan alat **52/52** | Diukur pada `gemini-3.1-flash-lite` lewat OpenRouter | **harus diukur ulang** pada model Vertex AI |

Yang terakhir perlu ditegaskan: **patokan 52/52 tidak otomatis berlaku** untuk model lain.
Angka itu hasil pengukuran pada satu model tertentu, dan mengutipnya untuk model yang
belum diukur persis kesalahan yang dokumen proyek ini berkali-kali peringatkan.

---

## 10. Rincian lengkap, skema B yang dianjurkan

Kolom terakhir menyebut asal angkanya. **Katalog** berarti diambil langsung dari Cloud
Billing Catalog API untuk `asia-southeast2` pada 13 Agustus 2026, tanpa konversi kurs.

| Pos | Sifat | Setahun | Asal angka |
|---|---|---:|---|
| Cloud Run, komputasi | WAJIB | Rp 0 | katalog, di dalam kuota gratis |
| Cloud SQL, instans `db-f1-micro` | WAJIB | Rp 2.168.917 | katalog |
| Cloud SQL, penyimpanan 10 GB | WAJIB | Rp 479.283 | katalog |
| Cloud SQL, cadangan 10 GB | WAJIB | Rp 253.738 | katalog |
| Vertex AI, `gemini-2.5-flash` Singapura | WAJIB | Rp 25.312 | katalog x pemakaian terukur |
| Secret Manager, 6 rahasia | WAJIB | Rp 78.073 | katalog |
| Artifact Registry | WAJIB | Rp 39.000 | **[HARGA]** belum diverifikasi |
| Cloud Storage, 5 GB | WAJIB | Rp 24.940 | katalog |
| Jaringan keluar | WAJIB | Rp 31.000 | **[HARGA]** dan **[ASUMSI]** |
| VM bot admin `e2-medium`, 3 bulan | WAJIB | Rp 2.008.687 | katalog, lihat 5.4 |
| IP eksternal VM, 3 bulan | WAJIB | Rp 197.888 | katalog. Terlewat di versi sebelumnya |
| **Jumlah wajib** | | **Rp 4.189.721** | |
| Domain `.id` | OPSIONAL | Rp 250.000 | |
| Cadangan risiko 15% | OPSIONAL | Rp 465.000 | |
| Perawatan tahunan | OPSIONAL | menunggu keputusan | |
| **Jumlah dengan opsional** | | **Rp 4.904.721** | |

**Rp 349.143 per bulan** untuk versi wajibnya, atau **Rp 408.727 per bulan**
dengan domain dan cadangan risiko.

Tiga pos masih bertanda **[HARGA]**, jumlahnya Rp 1.170.000, dan yang terbesar VM bot
admin. Harga VM belum diambil dari katalog karena ukurannya belum dipastikan; itu diukur
saat VM-nya dibuat, bukan diperkirakan. Artifact
Registry tidak menerbitkan SKU penyimpanan untuk Jakarta di katalog, dan jaringan keluar
butuh angka pemakaian yang baru ada sesudah periode pertama berjalan.

> **Kredit percobaan GCP $300** berlaku 90 hari untuk akun baru. Nilainya sekitar
> Rp 4,95 juta, jadi **seluruh tahun pertama skema B masuk di dalamnya** bila dipakai
> dalam masa berlakunya. Disebutkan sebagai fakta, bukan sebagai dasar anggaran: kredit
> itu habis waktunya dalam 90 hari, bukan setelah nilainya terpakai.

---

## 11. Cara mengulang angka di dokumen ini

Setiap tanda **[UKUR]** dapat dijalankan ulang:

```bash
cd C:\KPINTERNAL\paket\repo\sita\apps\api

python -m scripts.ukur_korpus            # 18,2% jawaban butuh model
python -m scripts.periksa_solver --skala 437   # 0 pelanggaran, waktu penyusunan

cd ..\solver
python -m penjadwal.bench                # waktu per jumlah worker
```

Pengukuran memori puncak **tidak memakai `bench.py`**, karena berkas itu mengambil RSS
sesudah solver selesai sehingga puncaknya terlewat. Yang dipakai pencuplikan selama
solver bekerja, dan caranya dicatat di changelog `docs/DEVELOPMENT_PLAN.md`.

Harga diambil dari Cloud Billing Catalog API pada 13 Agustus 2026, region
`asia-southeast2`, langsung dalam rupiah. Cara mengulangnya:

```bash
cd /c/KPINTERNAL/paket/repo/.gcp-cek
T=$(gcloud auth print-access-token) python ambil_harga.py
```

Yang masih bertanda **[HARGA]** tinggal Artifact Registry dan jaringan keluar, jumlahnya
2,3% dari total.
