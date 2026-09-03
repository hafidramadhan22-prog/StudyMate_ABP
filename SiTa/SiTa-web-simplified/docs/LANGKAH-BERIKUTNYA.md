# Langkah berikutnya

Daftar kerja Iqbal. **Diperbarui 23 Agustus 2026**, sesudah L4, L5, dan L6 selesai.

> **Tenggat 10 September.** Kurang dari tiga minggu. Itu yang menentukan urutan di bawah.

---

# 1. SEKARANG

## Empat pekerjaan kode selesai 22 dan 23 Agustus

| | Apa | Catatan |
|---|---|---|
| **L4** | `.ics` menunggu jadwal final | alat `kirim_kalender`, tarikan dosen tetap terbuka |
| **L5** | Bot memberi tahu admin prodi yang benar | menutup janji yang dilanggar sepuluh kali |
| **L6** | C20 terpasang, kolom SDM terbaca | kolam penguji menyusut 27 dosen |
| Login web | Web Hafid memakai identitas Telegram kita | cabang `web-login-sita`, belum di-push |

Rinciannya di changelog v4.62 sampai v4.66.

## Dua hal yang harus dikerjakan sebelum L5 berguna

**Tabel `admin` berisi empat orang, semuanya tanpa prodi**, jadi semua kendala jatuh ke
mereka berempat. Tiap admin prodi perlu didaftarkan dengan prodinya:

```bash
python -m scripts.admin tambah <id telegram> "Nama" --prodi IF
```

Kuncinya `IF`, `DS`, `TI`, `RPL`, atau `PJJ`. Kosong berarti menerima prodi mana pun yang
belum punya admin sendiri.

**`TELEGRAM_ADMIN_BOT_TOKEN` belum diisi di mesin mana pun.** Tanpa itu pemberitahuan ke
admin mati dengan tenang, bukan galat, dan dosen tetap dibalas seperti biasa.

## Yang menahan periode sungguhan sekarang: L3

C20 membuat mahasiswa yang calon pengujinya kurang dari dua **naik dari 0 jadi 25**,
seluruhnya karena calonnya tugas belajar. Itu bukan kemunduran, itu kesalahan senyap yang
kini terlihat: sebelumnya kedua puluh lima sidang itu akan dijadwalkan dengan penguji yang
sedang sekolah.

**L3 yang menyelesaikannya**, dan sekarang ia punya angka konkret, bukan sekadar
"sebaiknya dilonggarkan".

## Satu uji sudah merah sebelum pekerjaan ini, dan perlu diputuskan

`python -m app.penjadwalan` gagal di `assert "tidak bisa disusun" in pesan`. Dipastikan
dengan menjalankan versi di commit terakhir: gagal sama persis, jadi bukan akibat pekerjaan
22 dan 23 Agustus.

Sebabnya jadwal sebagian. Skenario enam permintaan khusus yang dulu berakhir gagal total
sekarang menghasilkan jadwal sebagian, dan **diagnosis "tanpa 6 permintaan khusus jadwal
bisa disusun" ikut hilang** karena ia cuma dipancarkan di jalur gagal total. Admin menerima
jadwal sebagian tanpa pernah diberi tahu penyebabnya.

Akibat keduanya: uji C20 di berkas yang sama belum ikut jalan, dan sudah diverifikasi
terpisah. **Kerjakan ini sebelum L3**, karena L3 mengubah persis jalur infeasibility yang
diagnosisnya sedang hilang.

## Mesin GCP MATI

Ridwan dan Fajri belum menguji. Mesin mati sejak 22 Agustus sore, dan cara menyalakannya di
`sita/README.md` bagian **2, Menyalakan dan mematikan**.

Tautan masuk sudah terkirim ke email mereka 20 Agustus, dan deep link sudah terbukti jalan
sampai ujung di produksi. Tidak ada yang menahan selain mesinnya dinyalakan.

**Yang berubah sejak deploy dan belum sampai ke produksi:** C20, L4, L5, `admin.prodi`, dan
pelebaran `tautan.dipakai_oleh` jadi BIGINT. Kolomnya ditambahkan sendiri saat start, karena
`_tambal_kolom` sudah diperluas ke PostgreSQL, jadi tidak ada `ALTER TABLE` manual.

### Dua hal yang perlu diingat waktu mereka menguji

**Persona tidak sampai ke percakapan yang sedang berjalan.** System prompt dibekukan per sesi
di `state.db` Hermes. Kalau persona diubah di tengah uji, sesi orang yang sedang menguji harus
dihapus, dan **sisakan minimal satu sesi lain** atau bot malah memperkenalkan diri. Lihat
changelog v4.55 dan v4.57.

**Bot bisa mengulang galat yang sudah diperbaiki**, karena ia menjawab dari ingatan
percakapan tanpa memanggil alat. Tandanya kata "masih" atau "yang sama", dan jawaban yang
lebih cepat dari biasanya.

---

# 2. PERMINTAAN PAK RIFKI, dari meeting yang panjang itu

Diurutkan dari yang paling cepat dikerjakan.

## R1 · Buat akun SiTa sendiri, lalu kirim kredensialnya ke Pak Rifki

> *"Tolong bikin akun satu akun aja untuk ngurusin ini semua, admin SiTa kek apa kek gitu,
> kasih tahu saya username passwordnya."* (44:49)

Ini **bukan lagi permintaan kita ke beliau**, melainkan tugas beliau ke kita. Sekalian
menyelesaikan masalah SMTP yang sekarang memakai `smtpiqbal@gmail.com`: verifikasi dosen
yang datang dari Gmail pribadi mahasiswa akan terlihat aneh dan sebagian masuk spam.

Sesudah akunnya ada: buat app password baru, ganti secret `sita-smtp-password`, ubah
`SMTP_AKUN` di `deploy/env-bot-dosen.sh`, jalankan ulang, restart.

## R2 · Commit `SKEMA-DEMO.md` ke repo

> *"Iya itu diupload aja, karena nanti mungkin Ridwan bisa bantu."* (19:27)

Kamu menjawab *"itu buat saya sendiri"*, dan beliau menolak jawaban itu. Ridwan dan Fajri
tidak bisa membantu menyusun test case kalau bahannya cuma ada di laptopmu.

Sekalian `DAFTAR-UJI.md`, karena Bu Lathifah juga memintanya.

## R3 · Data dummy harus MENDEKATI DATA ASLI

> *"Tolong bikin dummy-nya sesuai dengan jumlah yang [asli]. Dosen walinya siapa, prodinya
> siapa. Kode dosennya kan kita punya list, itu yang benar dibuat jadi benar. Mahasiswanya
> yang diplot biasanya berapa ratus, 400. Jadi beneran ngetesnya tuh dengan data yang
> mendekati data aslinya."* (35:30 sampai 36:17)

Basis data sekarang berisi **13 mahasiswa**. Itu bukan uji, itu demo.

Bentuk periode sungguhan sudah diukur dan tertulis di `bentuk-periode-sidang.md`:
**201 sampai 227 mahasiswa, 12 sampai 15 hari kerja, 184 dosen, 25 ruang**. Pakai angka itu,
bukan 400, dan sebutkan alasannya kalau ditanya.

Dikerjakan Ridwan dan Fajri, tapi **generatornya sudah ada**: `penjadwal/bench.py` fungsi
`instans()`. Yang perlu kamu berikan ke mereka cuma cara menjalankannya.

## R4 · Ambil JFA dari PDDIKTI: BATAL 19 Agustus, datanya sudah datang

> *"Di situ ada jabatan fungsionalnya. Mau bikin agent untuk ini?"* (50:09 sampai 51:26)

Ini menyelesaikan TANYA-40 yang sudah menggantung dua minggu: **75 dosen bolong** di kolom
JFA, KK, atau email, dan JFA yang kosong membuat C3 tidak bisa dievaluasi.

Pak Rifki mengusulkan agent yang mencari satu per satu di PDDIKTI. Beliau menawarkan Arya
mengerjakannya.

**Tidak perlu lagi.** `Data Pegawai FIF per 19 Agustus 2026.xlsx` datang malam itu juga dan
**JFA-nya nol bolong** untuk 190 dosen: 70 Lektor, 50 NJAD, 45 Asisten Ahli, 21 Lektor Kepala,
4 Guru Besar. Seluruh alasan R4 ada hilang.

**Kabari Arya sebelum dia mulai**, karena beliau menawarkan ini ke Arya dan membangun agent
yang tidak dibutuhkan lagi adalah kerugian yang bisa dicegah dengan satu pesan.

Kekhawatiran lama juga ikut hilang dengan sendirinya: hasil PDDIKTI belum tentu sama dengan
sheet Bu Lathifah, dan kalau berbeda tidak ada yang tahu mana yang benar. Sekarang sumbernya
satu, dan datang dari SDM lewat Pak Rifki sendiri.

## R5 · Kolom email kedua

> *"Tolong nanti ditambah satu kolom lagi. Pentingnya ada 2, email Telkom University sama
> email Google."* (36:58)

Diperlukan Fairuz untuk menyambungkan login Google ke `telegram_id` dan kode dosen.
Perubahan skema kecil: satu kolom di `Dosen`, satu migrasi Alembic, satu kolom di sheet.

## R6 · Apps Script untuk memberi tahu perubahan sheet

> *"Ada coding yang jalan di atas Google ini, coba ke Extension, Apps Script. Bikin ke cloud,
> kalau misalnya ada perubahan kirim langsung ke situ."* (40:06 sampai 40:45)

Menyelesaikan keberatanmu sendiri di meet itu: *"berarti botnya harus ngecek terus dong,
itu mahal enggak?"* Jawabannya bukan polling, melainkan sheet yang melapor sendiri saat
berubah.

Kecil, dan menghilangkan satu kelas masalah.

## R7 · Perbaikan bot yang beliau temukan langsung

Semuanya beliau minta masuk test case Ridwan dan Fajri, dan **itu sudah dikerjakan 19 Agustus
malam**: keempat yang belum punya baris uji sekarang ada di `docs/DAFTAR-UJI.md` bagian K.

Satu hal yang hampir lolos. Baris **I21 di daftar uji dulu mengharapkan "satu berkas per
sidang"**, yang justru perilaku yang beliau keberatan di (c). Jadi daftar ujinya bukan sekadar
melewatkan bug itu, ia **mengesahkannya sebagai benar**, dan penguji akan menandainya lulus.
Sudah diperbaiki dan sekarang menunjuk ke K3.

| | Apa | Bukti di transkrip |
|---|---|---|
| a | **Dosen yang sudah Terima tidak bisa dispute.** Tidak ada menunya, tidak ada jalan lain | 01:10:25 sampai 01:11:07 |
| b | **Blast ke satu orang belum jalan** | 01:16:37 |
| c | **Berkas `.ics` dikirim satu per satu**, harusnya digabung jadi satu | 01:09:20 |
| d | **Panduan dan menu bot dosen** perlu dirapikan supaya efisien dan jelas | 43:30 |
| e | **"susun jadwal dan tulis ke sheet"** dalam satu perintah | 01:04:35 |
| f | Sabtu, Minggu, dan hari libur jangan diplot | 01:02:23, **sudah diperbaiki 16 Agu**, tinggal test case |

Untuk (c): fungsinya sudah ada, `kalender.untuk_banyak()`, tinggal dipakai di jalur
"terima semua". Untuk (f): sudah beres, yang kurang cuma uji yang membuktikannya.

## R8 · Dispute yang menanyakan dosen lain sendiri

> *"Saya enggak bisa nih di tanggal ini, tolong tanyakan ke dosen yang lain yang sebagai
> penguji, apakah bisa di tanggal ini? Kalau semuanya setuju maka langsung diubah di jadwal.
> Otomatis. Sesuai dengan ketersediaan ruangan juga."* (01:15:06 sampai 01:15:36)

**Yang paling besar dari seluruh daftar ini**, dan yang paling mudah diremehkan: ia menyentuh
solver, notifikasi ke banyak dosen sekaligus, dan status sidang yang menggantung menunggu
jawaban. **Jangan mulai sebelum tenggat 10 September aman.**

---

# 3. PERMINTAAN BU LATHIFAH

## L1 · Kirim `DAFTAR-UJI.md` ke beliau

Satu-satunya hal yang beliau minta dari kita, dan yang diminta **skemanya, bukan hasilnya**,
jadi jangan tunggu ujinya selesai. *"Enggak usah presentasi. Cuma saya ngelihat skema
testing yang kalian bikin, barulah saya kasih feedback."*

## L2 · Ralat soal `.ics` yang kamu sampaikan

Kamu menjawab acara kalender lama **tidak** terhapus saat sidang dipindah. Itu keliru:
`kalender.py` memakai UID stabil dan menaikkan `SEQUENCE`, dan `_uji()` membuktikan keduanya.
Kalender **memindahkan** acaranya. Beliau mencatatnya sebagai masalah yang belum selesai,
padahal sudah.

## L3 · Longgarkan C2 di solver

Jawaban beliau membalik arah aturan ini, dan inilah pekerjaan kode terbesar yang benar-benar
menahan periode sungguhan.

Sekarang cadangan riwayat hanya jalan kalau kolom calon **kosong**. Harus juga jalan kalau
kolomnya **terisi tapi tidak ada yang bisa**. Itu persis yang membuat 17 dari 240 mahasiswa
menjatuhkan seluruh periode ke `TIDAK_LAYAK`.

Dua pagar yang tidak boleh hilang, keduanya beliau sebut: **tetap di KK/topik berdekatan**,
dan **beban menguji diratakan**. Keduanya sudah ada di solver, jadi yang ditambahkan cuma
pemicunya.

## L4 · `.ics` keluar setelah final, bukan saat Terima: SELESAI 23 Agustus

Jawaban TANYA-12. Setengahnya ternyata sudah ada: bundel satu berkas untuk seluruh sidang
seorang dosen sudah jalan lewat `kalender.untuk_banyak()`.

**Yang berubah cuma dorongannya.** Jalur Terima berhenti melampirkan `.ics`, dan
pengirimannya pindah ke alat `kirim_kalender` yang **menolak jalan sampai sidangnya
`final`**, yaitu keadaan yang sudah ditulis `ekspor.sipeta()` sendiri. Tidak ada bendera
baru, jadi tidak ada keadaan kedua yang bisa berselisih, dan ekspor sebagian tertangani
tanpa aturan tambahan.

**Tarikan tetap terbuka.** Tombol "Kirim berkas kalender" milik dosen bisa ditekan kapan
saja, keputusan Iqbal 23 Agustus. Dosen yang sengaja meminta tahu apa yang dia minta, dan
UID tetap plus `SEQUENCE` naik membuat perubahan jam menimpa acara lama, bukan
menggandakannya (uji G9).

`_kirim_ics` untuk satu sidang **dihapus**, bukan disimpan: satu-satunya pemanggilnya
jalur Terima.

Yang masih terbuka dan tidak menahan apa pun: siapa yang menekan tombolnya (TANYA-50).

## L5 · Bot memberi tahu admin prodi yang benar: SELESAI 23 Agustus

Jawaban TANYA-41. **Ini bukan menambah fitur, ini menutup janji yang selama ini
dilanggar.**

Bot sudah mengatakan kepada dosen *"sudah saya catat dan teruskan ke admin prodi"*, di
sepuluh tempat di `dosen_bot.py`. **Tidak ada apa pun yang diteruskan.**
`ADMIN_TELEGRAM_IDS` di `config.py` dibaca nol berkas di seluruh repo, dan satu-satunya
cara admin melihat kendala adalah kalau dia kebetulan bertanya.

### Yang dipasang

- Kolom `Admin.prodi`, kosong berarti tidak dibatasi. Itulah super admin-nya
- `TELEGRAM_ADMIN_BOT_TOKEN` dan `blast._kirim_admin()`, karena admin ada di bot yang
  berbeda dengan bot dosen
- `app/lapor_admin.py`: pemetaan prodi dan peruteannya
- **Lima kaitan** di `dosen_bot.py`, bukan dua seperti rencana awal

### Kenapa lima, bukan dua

Rencananya kendala dan usulan pindah. Waktu kodenya dibaca, ada dua cabang lagi yang
menandai sidang jadi kendala: **sidang mahasiswa LAIN yang ikut terdampak** karena dosen
menutup seluruh harinya (TANYA-18). Mahasiswa itu sangat mungkin prodi lain, dan tanpa
kaitan ini admin prodinya melihat sidang mahasiswanya berubah jadi kendala tanpa satu pun
kabar tentang kenapa.

### Temuan yang mengubah rancangannya

**Kosakata prodi mahasiswa dan dosen TIDAK sama**, diukur pada data sungguhan:

| Mahasiswa | Dosen |
|---|---|
| `S1 RPL` 19 | `S1 Rekayasa Perangkat Lunak` 25 |

Mencocokkan teks mentah gagal untuk 19 mahasiswa, dan gagalnya senyap: kendalanya jatuh
ke admin cadangan dan tidak ada yang tahu ia salah alamat. Jadi peruteannya lewat kunci
pendek `IF DS TI RPL PJJ`, dan uji perutean memakai kelima ejaan **sungguhan**, bukan
ejaan karangan.

### Dua hal yang perlu ditanyakan, dan tidak menahan apa pun

**`S1 Teknologi Informasi` punya 55 mahasiswa dan tidak ada di daftar empat prodi Bu
Lathifah** (RPL, DS, IF, PJJ). Sementara ini mereka jatuh ke admin tak-terbatas, dan
prodinya disebut di dalam pesan supaya salah alamat terlihat, bukan tersamar.

**Satu mahasiswa berprodi `AJG`**, kemungkinan salah ketik di sheet.

### Yang harus dikerjakan sebelum ini berguna

Tabel `admin` berisi empat orang, **semuanya tanpa prodi**, jadi semua kendala jatuh ke
mereka berempat. Tiap admin prodi perlu didaftarkan dengan prodinya:

```bash
python -m scripts.admin tambah <id> "Nama" --prodi IF
```

Dan `TELEGRAM_ADMIN_BOT_TOKEN` perlu diisi di mesin yang menjalankan bot dosen. Tanpa
itu pemberitahuan mati dengan tenang, bukan galat.

## L6 · Pasang C20, dan buat kolom SDM benar-benar terbaca: SELESAI 23 Agustus

**Judul lama bagian ini, "Impor data SDM", keliru dan sempat membingungkan.** Data dosen
datang lewat sheet yang admin berikan ke bot, dan itu satu-satunya jalan masuk. Tidak ada
impor data asli yang perlu dikerjakan siapa pun, dan tidak ada yang dilakukan.

Yang benar-benar kurang: **kodenya belum sanggup memakai data itu waktu ia datang.**

### Yang ditemukan, dengan menjalankan pengurai kita ke berkas aslinya

`F.extract()` pada header sungguhan `Data Pegawai FIF per 19 Agustus 2026.xlsx`
mengembalikan `nama = None` dan `status = None`. `F.pick()` mencocokkan judul kolom
secara persis, dan berkas menulis `NAMA FULL GELAR DOSEN` serta `STATUS SAAT INI`
sementara aliasnya mengenal `nama pegawai full gelar` dan `status kepegawaian`.

Akibatnya, kalau kolom SDM ditempel ke sheet admin sebelum ini diperbaiki: seluruh dosen
tersimpan **bernama kode tiga hurufnya sendiri**, dan C20 tidak punya apa pun untuk
disaring. Tanpa satu pun galat.

Dan **C20 belum ada sama sekali.** `status_kepegawaian` dibaca, disimpan, lalu cuma
ditampilkan di enam tempat. Ia tidak pernah menyaring apa pun.

### Yang dipasang

- **Dua alias** di `app/sheet_format.py`, plus uji yang memakai header berkas SDM apa
  adanya, bukan header karangan
- **`boleh_menguji()`** di `app/penjadwalan.py`, satu predikat dipakai dua tempat
- Dipotong dari **daftar calon penguji**, bukan dari kolam dosen. Lihat di bawah
- Laporan beban nol C8 berhenti menyebut dosen tugas belajar
- Ringkasan penjadwalan menyebut berapa yang dikecualikan, supaya kolam yang menyusut
  tidak pernah senyap

### Rancangan pertama salah, dan ujinya yang menangkap

Percobaan pertama mengeluarkan mereka dari kolam `dosen`. Dua kerusakan sekaligus:

1. **Mereka tetap terjadwal.** Solver membaca `calon_penguji` apa adanya dan tidak pernah
   memeriksa apakah calonnya ada di kolam. Uji langsung menunjukkan TB1 dan TB2 menguji
2. **Lebih berbahaya:** dosen tugas belajar yang menjadi **pembimbing** hilang dari kolam,
   jadi bentrok jam dan beban C7-nya berhenti dihitung. Aturan yang dimaksudkan menjaga
   malah membuka jalan melanggar prinsip 4

Yang benar: semuanya tetap di kolam, yang dipotong cuma kelayakan menguji.

### Angka terukur, dan tiga di antaranya mengoreksi yang tertulis di sini sebelumnya

| | Tertulis sebelumnya | Terukur |
|---|---|---|
| Baris berkas SDM | 190 | **191** |
| Status kosong | 7 | **8**, dan kedelapannya juga tanpa KODE |
| Dosen aktif sesudah impor | 163 | **184** |
| Kolam penguji sesudah C20 | tidak disebut | **157** |
| JFA bolong | nol | **1**, dan bukan dari SDM |

Angka 163 lahir dari mengurangi baris, bukan menghitung kode dosen unik. SDM punya 183
kode; berkas kontak menyumbang satu lagi, jadi 184 aktif, dikurangi 27 tugas belajar
menyisakan **157 yang boleh menguji**.

Satu JFA yang masih bolong milik `MUI`, yang datang dari berkas kontak dan tidak ada di
data pegawai. Satu lagi, `MIU`, punya JFA tapi barisnya di SDM tidak punya nama. Kedua
kode itu mirip dan mudah tertukar.

### Harganya nyata, dan ini yang harus dibawa ke Bu Lathifah

Pada data sungguhan, mahasiswa yang calon pengujinya kurang dari dua naik dari **0 menjadi
25**, seluruhnya karena calonnya tugas belajar.

Itu bukan kemunduran. Sebelum ini kedua puluh lima sidang itu **akan dijadwalkan dengan
penguji yang sedang sekolah**, dan tidak ada yang tahu sampai hari H. Sekarang ia ditolak
dengan sebab yang disebut.

Yang menyelesaikannya **L3**, longgarkan C2: solver boleh keluar dari daftar calon lewat
riwayat plotting, dengan pagar KK berdekatan dan beban merata. Jadi L6 memberi L3 angka
yang konkret, 25 mahasiswa, bukan sekadar "sebaiknya dilonggarkan".

### Yang TIDAK dikerjakan, dan sengaja

- **Sheet Bu Lathifah tidak disentuh.** Menempelkan kolom SDM ke sana permintaan ke
  beliau, bukan pekerjaan kita. Sebelum itu terjadi, C20 punya kode tapi belum punya data
- **Basis data produksi tidak diimpor apa-apa.** Datanya masuk lewat sheet seperti biasa
- **`apps/solver/` tidak disentuh sama sekali**, keduanya. C20 selesai sebelum data sampai
  ke solver
- **C3 tidak butuh kode baru.** Ia sudah berjalan lewat `dosen[kode]["jfa"]`; yang
  menghalanginya cuma data

## L7 · Pasang C19, ambang 30 menit

Sudah pasti sejak 19 Agustus: selisih **30 menit atau kurang** tidak mengubah jam mulai, **lebih
dari 30 menit** membuat sidangnya memakai plot 1 dan 2 sekaligus.

Mekanismenya **sudah ada**, karena itu persis yang dilakukan C13 untuk Capstone: satu sidang
menempati dua slot berurutan, ruang dan seluruh panelnya terpakai di keduanya. Jadi ini menyambung
ke jalur yang sudah terbukti, bukan menulis yang baru.

Kecil dan jarang terpakai: dari 951 jawaban dosen, jam non-baku cuma muncul 4 kali sebagai jam
mulai. Kerjakan sesudah yang di atasnya.

---

# 4. UNTUK ORANG LAIN, dan apa yang kamu harus siapkan

## Ridwan dan Fajri: test case

Dipasangkan Pak Rifki dengan kamu, disebut **tiga kali** di meet itu. Yang mereka butuh
darimu: `SKEMA-DEMO.md` dan `DAFTAR-UJI.md` di repo (R2), dan cara menjalankan generator
data dummy (R3).

Isi test case-nya sudah beliau diktekan sendiri di R7.

## Arya: dua paper

**Paper 1** arsitektur menyeluruh. **Paper 2** detail MCP dan CP-SAT.

Yang dia butuh darimu: akses repo, dan **pengukuran solver pada 100 sampai 600 mahasiswa,
akurasi dan waktu** (01:30:56).

**Satu angka yang harus kamu ralat ke dia.** Di meet kamu menyebut solver makan **22 detik**
untuk ratusan mahasiswa. Itu angka lama dari instans uji yang bentuknya terbukti salah.
Bentuk periode sungguhan terukur **2,1 detik dan 422 MB**. Kalau Arya menulis 22 detik di
paper, itu angka yang tidak pernah terjadi.

Dan: **paper tidak boleh menyebut merek.** Bukan "Hermes", bukan "GCP", bukan "OR-Tools"
sebagai nama produk. Tulis generik.

## Fairuz dan Hafid: crab.fit digabung

**Ditulis ulang 22 Agustus sesudah cabang `website-sita` diperiksa langsung.** Yang tertulis
di sini sebelumnya, yaitu Hafid mempelajari kode NLU kita dan memakai kata kunci yang berbeda
di satu NLU bersama, **sudah tidak menggambarkan apa pun yang ada.** Cabang itu punya backend
FastAPI penuh sendiri dan tidak menyentuh NLU kita sama sekali. TANYA-45 karena itu **belum
terjawab**, dan dipertajam oleh TANYA-59.

Telaah lengkapnya di [WEB-TELEGRAM-SINKRON.md](WEB-TELEGRAM-SINKRON.md). Dua hal dari sana
yang perlu diingat tanpa membuka dokumennya:

- **Kedua cabang tidak punya satu pun leluhur bersama.** `git merge` bukan pilihan yang akan
  konflik, ia pilihan yang tidak punya arti
- **Kedua `.env.example` di cabang itu menunjuk `sita_chatbot`, bot produksi kita.**
  Menjalankan `telegram_polling.py` miliknya dengan token itu membuat dua proses membaca satu
  bot, dan pesan dosen dicuri bergantian

**Keputusan final Pak Rifki 28 Agustus:** pindahkan Web Scheduling ke repo baru
`TelU-FKI/SiTa-Web-Scheduling`. Dua aplikasi tetap memakai database jadwal berbeda.
Yang dibagikan hanya login/identitas dan snapshot direktori `code`, `name`, `active`.
Admin Web Scheduling dibuat lengkap untuk data web, bukan untuk data sidang.

Yang sudah dieksekusi lokal:

- [x] login lewat bot SiTa Sidang ke session web
- [x] endpoint snapshot direktori idempotent dengan service token dan tanpa auto-provision
- [x] adaptor push direktori di `apps/api/app/direktori_web.py`
- [x] CRUD admin akun, event web, availability, integrasi, dan audit log
- [x] test backend, frontend, serta uji adaptor sumber
- [ ] buat/push repo GitHub dan PR sesudah `gh auth login` valid serta hak organisasi tersedia

**Tidak perlu OTP baru.** `dosen.telegram_id` sudah terisi begitu dosen lulus verifikasi email,
jadi challenge cukup mencari `Dosen` dari `telegram_id` pengirim: sekali ketuk untuk yang sudah
tertaut, dan alur verifikasi lama dipakai hanya kalau belum.

**Peluncur dua pilihan belum dibuat**, karena sisi sidang belum punya antarmuka web yang bisa
dituju tombolnya.

**Dampak yang sudah diterima Pak Rifki:** selama jadwal tetap terpisah, seorang dosen bisa
punya rapat dan sidang di jam yang sama dan tidak ada pencegahan lintas-sistem. TANYA-55
ditutup dengan keputusan tersebut, bukan dengan shared database.

---

# 5. YANG DITUNDA ATAS KEPUTUSANMU

Rotasi sandi basis data. Tersimpan terbaca di `~/.hermes/config.yaml` di VM.

---

# ARSIP

**Di bawah ini riwayat keputusan sejak 3 Agustus, dibiarkan apa adanya.** Berguna untuk
menjawab "kenapa dulu diputuskan begitu", dan itu satu-satunya kegunaannya. Tidak perlu
dibaca untuk tahu apa yang harus dikerjakan.

Banyak tahap di bawah sudah selesai; penandanya ada di judul masing-masing.

---

## Apa yang berubah sejak versi pertama

Meet 4 Agustus menutup **22 pertanyaan sekaligus**, jadi Tahap 1 yang tadinya berbunyi
"kejar jawaban" hampir habis. Sisa 8 pertanyaan, dan **tidak satu pun memblokir kode
yang bisa dikerjakan sekarang**.

Yang menggantikannya: pekerjaan membangun yang jawabannya baru saja tersedia. Itu
Tahap 1 dan 2 yang baru di bawah.

Satu hal yang tidak berubah dan tetap paling menahan: **belum ada satu tombol pun yang
ditekan manusia di Telegram sungguhan.**

---

## Tahap 0 — Tes di Telegram (SEKARANG, belum dikerjakan)

Semua yang dibangun dibuktikan lewat uji otomatis. Itu tidak sama dengan bekerja.

```bash
cd C:/KPINTERNAL/paket/repo/sita/apps/api
python -u -m app.bot_dosen      # terminal 1
hermes -p admin gateway run     # terminal 2
```

Lintasan sekali jalan yang mencakup semuanya ada di [JALAN-UJI.md](JALAN-UJI.md), dan
daftar kasus per perilaku di [DAFTAR-UJI.md](DAFTAR-UJI.md).

Yang paling belum teruji sekarang **bagian I**, yaitu seluruh perbaikan 11 dan 12
Agustus: tahap kendala yang dirombak, tautan masuk lewat email, dan periode baru yang
mengarsipkan yang lama.

---

## Tahap 1 — Perbaiki yang sudah ketahuan salah — **SELESAI** (commit `f316efd`)

Urut dari yang paling merugikan. Semuanya kecil, dan semuanya sudah terbukti salah
lewat pengukuran, bukan dugaan.

| | Apa | Kenapa mendesak | Besar |
|---|---|---|---|
| 1.1 ✅ | **`pemb2_wajib_hadir` jadi False** | Memaksa KEDUA pembimbing hadir, padahal Bu Lathifah bilang Pembimbing 2 tidak wajib. Terukur: 10 mahasiswa sudah gagal padahal tanpa paksaan itu berhasil sampai 16. **Jadwal yang sebenarnya bisa disusun ditolak.** | satu baris |
| 1.2 → 2.17 | **C4: minimal satu pembimbing hadir** | Dipindah ke Tahap 2. Alasannya di bawah | — |
| 1.3 ✅ | **Blast kembali jadi satu pesan rekap** | Permintaan Bu Lathifah (meet 46:53), membalik keputusan 31 Juli. Tampilannya sudah ada di `/jadwal`, tinggal dipakai untuk blast | kecil |
| 1.4 ✅ | **Mahasiswa "pengganti sidang" jangan dijadwalkan** | TANYA-16 dijawab: mereka TIDAK sidang, memakai paper, HKI, atau produk lain. Sekarang `status_khusus` disimpan tapi tidak pernah dipakai, jadi mereka tetap masuk jadwal. Di data asli ada 36 orang di satu KK saja | kecil |

**Kenapa 1.2 pindah.** Waktu dikerjakan baru kelihatan bahwa ini bukan pelonggaran
solver. Kalau Pembimbing 1 diganti Pembimbing 2, yang berubah bukan siapa yang duduk di
ruangan, tapi **siapa yang tercatat sebagai Pembimbing 1 di sidang itu** — dan itu
menggeser peran resmi orang di berita acara. Solver tidak boleh memutuskan itu sendiri
tanpa ada yang tahu. Jadi bentuknya tindakan admin, bukan aturan solver, dan tempatnya
Tahap 2 bersama tindakan admin lain.

## Tahap 2 — Bangun yang jawabannya baru tersedia

Ini isi utama pekerjaan sekarang. Urut dari yang paling banyak mengubah hasil jadwal.

| | Apa | Dasar | Catatan |
|---|---|---|---|
| 2.1 ✅ | **C16: permintaan khusus WAJIB dipatuhi** | TANYA-33 | Selesai. Hard constraint di solver, bukan bobot. Yang mustahil disebut sebabnya sebelum solver jalan, dan admin bisa menolak satu permintaan lewat `permintaan_dosen` supaya tidak lagi mengikat. Permintaan **penguji tertentu** belum, itu menunggu TANYA-39 |
| 2.2 ✅ | **C13: sambungkan kolom Capstone** | TANYA-26 | Selesai, commit `85508ee`. Kolomnya dicari lewat potongan kata "capstone" karena header aslinya panjang, dan isinya dibaca sebagai ada-atau-tidak karena isi aslinya teks bebas (`WRAP Entrepreneurship (Topik: LivinHome)`). 6 dari 70 baris di sheet SEAL |
| 2.3 ✅ | **Impor riwayat plotting** | TANYA-23 | Selesai. `scripts/impor_riwayat.py`, 456 sidang asli masuk. **C2 cadangan jalan: 240 → 454 mahasiswa siap dijadwalkan.** Periode yang selesai jadi riwayat sendiri, tanpa mekanisme kedua |
| 2.4 ✅ | **C6: riwayat pasangan sebagai preferensi** | TANYA-24 | Selesai, sebagai pemecah seri yang tidak pernah bisa mengalahkan C7. Bobot kebaruan dibangun tapi belum punya data pembanding: seluruh riwayat kita satu semester dan tanpa tanggal |
| 2.5 ✅ | **Tahap 7: ekspor SIPETA** | TANYA-2 | Selesai. Menolak jalan kalau masih ada sidang yang belum diterima dosennya. `final` sekarang ada yang menyetel, artinya sempit: **berkasnya jadi**, bukan SIPETA sudah menerimanya. `uji_alur` menutup Tahap 1–7. **Sisa satu pertanyaan: arti kolom Skema** |
| 2.6 ✅ | **Deadline pengisian jadi masukan periode** | TANYA-28 | Selesai. Mulai periode kini minta **tiga** hal, dan bisa dilewati dengan menjawab "tanpa batas". Batasnya dipakai di pesan ketersediaan dan pengingat. Sekalian: `init_db` sekarang bisa menambah kolom baru ke basis data yang sudah berisi, tanpa menghapus jawaban dosen |
| 2.7 ✅ | **Ekspor daftar dosen yang belum mengisi** | TANYA-28 | Selesai. Excel berisi email dan HP, diurut dari yang paling banyak membimbing, **termasuk dosen yang belum terhubung bot** (justru mereka yang paling terlewat). Dua kolom kerja dikosongkan untuk diisi sambil menghubungi |
| 2.8 ✅ | **Reminder tiga kali** | TANYA-5 | Selesai. Tiga titik diturunkan dari batas pengisian, bukan jarak tetap. Menekan lebih awal atau yang keempat kalinya tidak mengirim apa-apa. Usulan lama H-14/H-7/H-3/H-1 dibatalkan, itu empat kali |
| 2.9 ✅ | **Tandai perubahan jadwal** | TANYA-21 | Selesai. Sidang yang sudah terkirim lalu berubah menyimpan keadaan lamanya; admin dapat daftar dari-dan-ke, dosen melihat "BERUBAH dari ...". Yang sama persis dan draf yang bergeser tidak ditandai. **Sekalian menutup cacat lama: sanggahan yang tidak bisa dipindah solver dulu diam-diam kembali jadi draft dan hilang** |
| 2.10 ✅ | **C5: peringatan ketersediaan kurang** | Iqbal 4 Agu | Selesai. Angkanya diambil dari perhitungan solver yang sama, bukan disalin. Pesannya menyebut berapa bimbingan, berapa sesi terbuka, dan **nama mahasiswa yang tertahan**. Tidak mengusulkan sesi mana yang harus dibuka, itu kalender dosennya |
| 2.11 ✅ | **C17: dosen menunjuk penggantinya sendiri** | meet 39:30 | Selesai. Bot membaca namanya lalu mencocokkan ke data dosen, tapi **tidak menerapkannya**. `ganti_penguji` memeriksa C11, C10, C1, C3 lalu menukar SATU kursi tanpa menyusun ulang jadwal. Pengganti di luar daftar calon KK boleh, tapi disebut sebagai penyimpangan |
| 2.12 ✅ | **Mahasiswa batal atau mundur setelah blast** | TANYA-32 | Selesai, per mahasiswa. Sidangnya dibatalkan, **dosennya diberi tahu** (bawaan, tidak memberi tahu harus disengaja), alasannya wajib. Slot dibiarkan kosong supaya sidang orang lain tidak bergeser. Barisnya dihapus, bukan diberi status batal, karena hampir semua pembacaan tidak menanyakan status |
| 2.13 ✅ | **Bot mengingatkan admin sendiri** | TANYA-22 | Selesai. Hanya hal yang bisa ditindaklanjuti hari ini, terurut kemendesakan. Tidak pernah mengirim apa pun ke dosen. **Pemicunya masih manual**: belum ada penjadwal, dan membuatnya di laptop yang ditutup tiap malam berarti pengingat yang diam-diam berhenti. Satu baris infrastruktur saat migrasi GCP |
| 2.14 ✅ | **Coba ganti hari atau sesi sebelum menyerah** | TANYA-25 opsi 1 | Selesai. Solver memang sudah bebas memilih hari dan sesi; yang mengunci cuma C16. Jadi saat buntu bot **mengukur**: satu penyusunan lagi tanpa patokan, lalu memberi tahu apakah permintaan khusus penyebabnya. Hasil ukur tidak disimpan, karena mengesampingkan janji ke dosen keputusan admin |
| 2.15 ✅ | **Satukan data dosen yang tersebar** | Bu Lathifah, meet 36:37 | Selesai, `scripts/satukan_dosen.py`. 5 sumber jadi **235 kode unik** vs 183 resmi. Temuan: **52 kode dipakai di sheet kerja tapi tidak ada di daftar resmi**, **9 kode JFA-nya bertentangan** (menentukan siapa boleh jadi Penguji 1), 1 kode KK bertentangan. Sekalian: **nomor HP 183 dosen** ternyata tidak pernah terbaca |
| 2.16 ✅ | **Uji NLU dengan berkas ketersediaan asli** | meet 2:01 | **Selesai, dan catatan lama kita SALAH.** `Form Pendataan Kesediaan...xlsx` memang berisi periode sekarang: jawaban sampai **12 Juli 2026**, dari **177 dosen**, termasuk periode Ganjil dan Genap 2526. Diukur per periode dengan jendela masing-masing: **~92% terurai aturan saja**. Temuan yang jauh lebih penting: **45 jawaban terurai tapi diam-diam kehilangan 2 tanggal atau lebih**. Sudah diperbaiki, sisa 24 (sebagiannya artefak pengukuran) |
| 2.17 ✅ | **C4: Pembimbing 2 naik jadi Pembimbing 1** | pindahan dari 1.2 | Selesai. **Ditukar, bukan ditimpa**, jadi pembimbing lama tetap tercatat sebagai Pembimbing 2. Menolak bila Pembimbing 2 juga tidak bisa hadir di slot itu, karena menaikkannya cuma memindahkan masalah. Sidangnya tidak dipindahkan |

## Tahap 2b — SATU HAL YANG HARUS DIBAWA KE BU LATHIFAH LEBIH DULU

Ditemukan 5 Agustus saat instans sungguhan diuji utuh untuk pertama kali, sesudah C2
menolong 214 mahasiswa. 437 mahasiswa, 184 dosen, ketersediaan dosen belum terisi sama
sekali.

| Rentang periode | Hasil solver |
|---|---|
| **19 hari** (76 sesi) | **UNKNOWN**, menyerah setelah 90 detik |
| **30 hari** (120 sesi) | **OPTIMAL** dalam 30 detik |

Bukan soal ruangan: 19 hari sudah menyediakan 1.900 kursi untuk 437 sidang. Yang mengikat
dosennya, satu orang membimbing 36 mahasiswa dan wajib hadir di semuanya. Dan angka ini
akan **memburuk** begitu ketersediaan dosen yang sebenarnya masuk, karena tiap sesi yang
ditutup dosen memperketatnya lagi.

Jadi ini bukan "solvernya kurang cepat", tapi **berapa hari periode sidangnya**, dan itu
keputusan beliau.

**Cara Iqbal menanyakannya (5 Agu):** apakah rentang sidang boleh melebar sendiri kalau
jadwalnya tidak ketemu. Itu pertanyaan yang lebih baik daripada "berapa hari", karena
jawabannya menentukan perilaku bot, bukan cuma satu angka:

- **Boleh melebar** → bot mencari sendiri rentang terkecil yang muat, lalu meminta
  persetujuan admin sebelum memakainya. Tidak ada jalan buntu yang perlu ditangani manusia.
- **Tidak boleh** → rentangnya keras, dan yang harus dibangun justru sebaliknya: bot
  memberi tahu berapa hari yang kurang, lalu admin memutuskan siapa yang tidak jadi sidang
  periode ini.

Keduanya kecil kalau jawabannya sudah ada, dan keduanya salah kalau ditebak.

## Tahap 3 — Yang masih menunggu jawaban

Jangan dikerjakan dulu. Ditulis di sini supaya tidak terlupa.

| | Menunggu | Sementara ini |
|---|---|---|
| Impor data dosen sungguhan | TANYA-40, kode dosen berbeda antar berkas, sedang diminta ke SDM lewat Pak Rifki | Tetap pakai data dummy |
| Daftar 24 jam: sidang atau slot ruangan | TANYA-37 | Keluaran selalu empat blok baku; jam di luar blok jadi keputusan admin |
| Rentang periode boleh melebar sendiri? | Bu Lathifah, lihat Tahap 2b | Rentangnya keras, bot menyerah kalau tidak muat |

**Dicoret dari daftar ini 10 Agustus:** pemilihan pengganti se-topik. Alasannya bukan
karena sudah selesai, tapi karena datanya ternyata ada — lihat Tahap 3b di bawah.

---

## Tahap 3b — Pencocokan topik: DITUTUP 10 Agustus, tidak dikerjakan di proyek ini

**Keputusan Iqbal, 10 Agustus:** pencocokan topik otomatis **tidak masuk lingkup KP ini**.
Penguji pengganti dicari admin, bot yang memvalidasi dan menukarnya. Pencocokan otomatis
jadi bahan pengembangan berikutnya.

**Yang membuat keputusan ini murah: jalurnya sudah jadi.** `ganti_penguji` (item 2.11)
sudah menerima nama pengganti dari admin atau dosen, memeriksa C11/C10/C1/C3 sendiri, dan
menolak dengan sebabnya kalau dilanggar. Waktu dan ruangnya tidak berubah, hanya orangnya
— lebih baik daripada menjadwalkan ulang, yang akan menggeser sidang orang lain.

**Empat alasan yang mendukung, urut dari yang paling menentukan:**

1. **Sasarannya tidak bisa diukur.** Lihat hasil langkah 0 di bawah: bahkan daftar calon
   buatan admin sendiri hanya menentukan 23% pasangan. Metode apa pun akan gagal pada
   ujian itu tanpa kegagalannya berarti apa-apa.
2. **Riwayat bukan pengganti data topik.** 86% judul yang seorang dosen uji tidak berbagi
   satu kata pun dengan topik yang dia nyatakan sendiri.
3. **Langit-langitnya 60%.** 73 dari 183 dosen tidak punya topik sama sekali.
4. **Kasusnya jarang**, dan justru di kasus jarang penilaian manusia mengalahkan sinyal
   otomatis yang lemah.

**Tabel `topik_dosen` sengaja dibiarkan terisi tapi tidak tersambung ke apa pun.** Datanya
sudah masuk (110 dosen) dan tidak merugikan siapa-siapa; ia masukan yang dibutuhkan
pengembangan berikutnya. Jangan disambungkan tanpa membaca dulu dua syarat di bawah.

**Apa yang harus benar dulu sebelum ini layak dibangun:**

- **Satu semester penugasan lagi.** Sekarang kita cuma punya satu, jadi pergeseran topik
  antar semester tidak terukur.
- **Ukurannya diganti.** Bukan "menebak penguji yang benar", melainkan berapa banyak
  usulan yang admin terima — dan itu baru bisa dihitung setelah dipakai sungguhan.

Selebihnya di bawah ini disimpan sebagai catatan pengukuran, bukan rencana kerja.

---

## Catatan pengukuran — dasar keputusan di atas

Datanya masuk 10 Agustus (`scripts/impor_topik.py`, tabel `topik_dosen`, **110 dosen**).
Yang belum ada adalah pemakaiannya, dan itu memang sengaja ditunda.

**Kenapa ini tidak semudah kelihatannya.** Mahasiswa tidak punya kolom topik, hanya
`judul` teks bebas. Dosen punya `topik` teks bebas. Jadi mencocokkan berarti membandingkan
teks bebas dengan teks bebas — pekerjaan pencocokan teks, bukan penjadwalan. **Solver
tidak bisa dan tidak boleh mengerjakannya:** CP-SAT hanya menerima boolean, jadi
kecocokan topik harus sudah jadi daftar calon SEBELUM model dibangun, persis seperti C2
dan C3 sekarang.

**Kunci jawabannya sudah kita punya**, dan ini yang membuat rencananya bisa diuji bukan
diperdebatkan:

| Sumber | Isi |
|---|---|
| `2526-1...xlsx` tab `publish-s1if` | **195 baris** judul TA + kedua penguji sungguhan |
| `Data Plotting ... 2425.xlsx` | ~347 baris judul + calon penguji 1–6 |

Ukurannya: apakah metode menempatkan penguji yang sebenarnya di peringkat atas.

### Langkah 0 SUDAH DIJALANKAN 10 Agustus, dan hasilnya membatalkan rencana di atas

`python -m scripts.ukur_cadangan`, leave-one-out atas 176 sidang berpenguji lengkap:

| top-N | ≥1 penguji benar | kedua benar | tebakan acak (≥1) |
|---:|---:|---:|---:|
| 2 | 2% | 0% | 10% |
| 4 | 18% | 0% | 19% |
| 6 | 25% | 0% | 27% |
| 10 | 45% | 6% | 35% |

**Peringkat frekuensi riwayat tidak lebih baik daripada menebak acak**, dan di top-2 dan
top-6 justru lebih buruk. Sebabnya masuk akal begitu dilihat: peringkat frekuensi
menawarkan **nama yang sama untuk semua mahasiswa** di satu KK, sedangkan tebakan acak
menyebar.

**Tapi jangan berhenti di situ, karena pembandingnya mengubah artinya:**

```
daftar calon yang ADMIN isi sendiri (94% terisi)
  >=1 penguji dari daftar : 65%
  KEDUA penguji dari daftar : 23%
```

Manusia yang tahu topik, beban, dan kesediaan tiap orang pun **hanya menentukan 23%
pasangan**, dan 35% sidang pengujinya tidak ada di daftar calon mahasiswanya sendiri.

**Kesimpulan, dan ini yang penting:** "menebak penguji yang tepat" bukan sasaran yang
gagal dicapai riwayat — itu sasaran yang **tidak ditentukan oleh data mana pun yang kita
punya**. Penugasan sungguhan diputuskan admin karena alasan yang tidak pernah tercatat:
siapa yang kebetulan luang, siapa yang bebannya masih ringan, kesepakatan antar dosen.

**Akibatnya untuk langkah 1 dan 2:** jangan dibangun dengan janji akurasi, dan jangan
diukur dengan tolok ukur ini — pencocokan topik akan gagal pada ujian yang sama, dan
kegagalan itu tidak akan berarti apa-apa. Kalau nanti dibangun, nilainya ada pada
**alasan yang bisa dibaca admin** ("dosen ini bekerja di IoT, judulnya IoT"), bukan pada
menebak orang yang benar. Ukurannya jadi berapa banyak usulan yang admin terima, dan itu
baru bisa diukur setelah dipakai sungguhan.

**Sisa rencana, kalau tetap dikerjakan nanti:**

1. ~~Ukur apakah riwayat sudah cukup~~ — selesai, hasilnya di atas.
2. **Leksikal (BM25/TF-IDF).** Topik dosen memang sudah berupa daftar kata kunci
   (`"IoT, Jaringan, IDS, Edge Computing"`), dan kosakata teknisnya sama-sama Inggris di
   kedua sisi sementara kata Indonesianya cuma perekat. Deterministik, bisa dijelaskan ke
   admin, tanpa ketergantungan baru, jalan tanpa internet. **Dibangun untuk alasannya,
   bukan akurasinya.**
3. **Embedding** — sekarang sulit dibenarkan. Ia menukar satu-satunya kelebihan yang
   masih berarti (bisa dijelaskan) demi akurasi yang tidak bisa diukur.

**Yang TIDAK boleh: LLM sebagai pemutus.** Tidak deterministik, tidak bisa diuji regresi,
dan menggeser "siapa menguji siapa" ke model — wilayah yang Prinsip 3 tutup rapat.

**Dua batas keras yang harus ikut ditulis apa pun metodenya.** Cakupannya 110 dari 183
dosen resmi, jadi **73 dosen tidak punya topik sama sekali** dan langit-langit metode apa
pun adalah 60%. Karena itu keluarannya wajib berupa **usulan berperingkat untuk admin,
bukan penyaring** — sebagai penyaring, 73 orang itu lenyap tanpa suara, jebakan yang sama
persis dengan 74 kode tanpa JFA di C3. Dan kasusnya memang jarang: cuma dipakai C17/C18
saat daftar calon habis, bukan jalur utama.

---

## Tahap 3c — Mahasiswa tidak bisa di tanggalnya — **SELESAI 10 Agustus**

Alat `pindah_jadwal` (`app/pindah.py`). Memindahkan SATU sidang ke waktu lain sambil
menahan orangnya, kebalikan persis dari `ganti_penguji` yang menahan waktu dan menukar
orang. Memeriksa C1, C9, C10, C13 sendiri di slot tujuan karena jalur ini tidak lewat
solver, mempertahankan ruang lama bila masih kosong, dan menghapus persetujuan dosen yang
lama karena mereka menyetujui waktu yang lama, bukan yang baru.

**Catatan pengukuran yang mahal dan layak diingat:** menambahkannya sebagai alat ke-27
sempat merusak dua kalimat yang tidak berkaitan, bukan karena jumlah alatnya melainkan
karena docstring-nya kepanjangan. Lihat CLAUDE.md bagian tool-choice.

**Kenapa ini perlu ada:**

Mahasiswa **tidak punya bot dan tidak masuk lingkup kita** (keputusan Iqbal, 10 Agu).
Mereka melihat jadwalnya di web SIPETA. Tapi konsekuensinya ada di sisi kita: kalau
mahasiswa tidak bisa hadir di tanggal itu, **dia chat ke prodi, dan admin yang harus
menjadwalkan ulang.** Alur itu pasti terjadi, dan sekarang tidak ada alat yang melayaninya.

Yang ada sekarang, dan kenapa ketiganya salah:

| Alat | Kenapa tidak cocok |
|---|---|
| `mahasiswa_mundur` | Mengeluarkan mahasiswa dari periode. Dia tidak mundur, cuma minta pindah tanggal |
| `susun_jadwal` | Membongkar SELURUH jadwal. Satu orang minta pindah, semua orang bisa ikut bergeser |
| `kendala_dosen` | Jalur keberatan dosen, bukan mahasiswa |

Bentuk yang benar kemungkinan besar mirip `ganti_penguji`: **memindahkan satu sidang saja**
tanpa menyusun ulang yang lain, memeriksa C1/C9/C10 pada slot tujuan, menolak kalau
bentrok, dan memberi tahu dosen-dosennya kalau sidangnya sudah diblast. Bukan pekerjaan
besar, tapi belum ada, dan **belum diputuskan apakah masuk lingkup KP ini.**

---

## Tahap 3d: Temuan demo 11 Agustus (20 butir)

Iqbal menjalankan demo penuh di Telegram sungguhan, dua bot, dan menuliskan 20 temuan.
Ini pertama kalinya sistem dipakai berturut-turut oleh manusia, dan hasilnya jauh lebih
berharga daripada uji otomatis mana pun: sebagian besar temuan di bawah lolos dari
seluruh uji yang ada.

Penomorannya urut sesuai daftar yang Iqbal tulis, bukan urut kepentingan. Penilaiannya
sendiri soal yang terparah: *"Di dispute masih sangat jelek bisa aku bilang, tolong
perbaiki dengan sungguh2 karena memang ini adalah tahapan paling kompleks di system
kita."*

### Ringkasan status

| | Temuan | Status |
|---|---|---|
| 1 | Deep link email bertoken | **SELESAI**, sekali pakai, hangus 7 hari |
| 2 | Gerbang masuk admin | **SELESAI**, tabel + skrip, bot hanya bisa melihat |
| 3 | Skema impor data dummy | **SELESAI**, kolom Skema sampai ke berkas SIPETA |
| 4 | Email basi sesudah impor ulang | **SELESAI** (B4) |
| 5 | Deadline tidak terlihat dosen | **SELESAI**, di menu, hanya bila admin menyetel |
| 6 | Tombol hilang sesudah "bisa kapan saja" | **SELESAI**, disisir seluruh berkas |
| 7 | "Bebas" tidak terhitung sudah mengisi | **SELESAI** (B2) |
| 8 | **Periode tidak pernah reset** | **SELESAI** (B1) |
| 9 | Permintaan khusus "tidak ada" hilang | **SELESAI** (B3) |
| 10 | Terima satu sidang menutup `/jadwal` | **SELESAI** (D5) |
| 11 | Pesan pengantar berkas `.ics` | **SELESAI**, memakai teks Iqbal sendiri |
| 12 | Bot dosen lambat sampai timeout | **SELESAI**, diukur lalu diperbaiki |
| 13 | **Kalimat pindah dibaca terbalik** | **SELESAI** (D1) |
| 14 | `/menu` tidak berubah sesuai tahap | **SELESAI** |
| 15 | Periksa solver | **SELESAI**, 437 mahasiswa, 0 pelanggaran |
| 16 | Blast kendala ke semua dosen | **SELESAI** (D4) |
| 17 | Susun ulang atau pindah, tidak bisa dibedakan | **SELESAI** (D3) |
| 18 | Sesudah kendala, jadwal lama harus diterima ulang | **SELESAI** (D3) |
| 19 | **Sesi saja atau sehari penuh** | **SELESAI** (D2) |
| 20 | Dispute secara keseluruhan | **SELESAI**, payung untuk 13, 16, 17, 18, 19 |

---

### Yang sudah selesai

**8. Periode tidak pernah reset.** Iqbal menyebutnya fatal, dan memang. Sebabnya bukan
rentang tanggal yang sama seperti dugaannya, melainkan `periode.py` dan `mcp_server.py`
mencari periode lewat **`sheet_id`**. Sheet yang sama berarti baris periode yang sama,
jadi ketersediaan, permintaan, dan jadwal semester lalu tetap menempel, dan semester
baru dimulai dengan jawaban dosen yang tidak pernah mereka berikan untuk periode itu.

Sekarang mulai periode membuat baris baru, periode lama ditutup dan otomatis jadi
riwayat. Karena salah pakai berarti menghancurkan data, alatnya wajib menampilkan
pratinjau lebih dulu: periode lama yang mana, berapa sidangnya, apa yang jadi riwayat.
Periode yang belum tersentuh sama sekali tetap dipakai ulang, supaya salah ketik tidak
menimbun baris kosong.

**13. Kalimat pindah dibaca terbalik.** Iqbal menulis *"Ganti ke hari jumat sesi 2 ada
acara"*, maksudnya pindahkan ke sana. Bot mencatat **"TIDAK BISA dijadwalkan Jumat 28:
sesi 2"**, persis kebalikannya, lalu menyimpannya sebagai ketersediaan seluruh periode.
Bot mencatat dosen tidak bisa di waktu yang justru dia minta.

Sekarang di mode kendala, kalimat bertanggal berarti usul pindah secara bawaan. Dosen
menekan tombol pada satu sidang, dan konteks itu bukti yang lebih kuat daripada kata
kerja apa pun di kalimatnya.

Ada satu batas yang perlu diingat, karena uji lama menangkapnya waktu perbaikan pertama
terlalu longgar: *"ada rapat prodi, saya tidak bisa hari Senin"* menyebut hari yang
**tidak bisa**, dan membacanya sebagai tujuan berarti memindahkan sidang ke sana. Jadi
tanggal baru menjadi tujuan bila ada kata pindah yang memperkenalkannya. Kata itu satu
satunya yang memisahkan "pindah ke X" dari "bukan X".

**19. Sesi saja atau sehari penuh.** Aturan TANYA-18 benar: dosen yang bilang tidak bisa
hari Rabu berarti seluruh sidangnya hari Rabu ikut. Tapi bot tidak bisa membedakannya
dari "ganti ke Jumat sesi 2", dan menebak salah di kedua arah, entah menutup hari yang
tidak ditutup siapa pun, atau meninggalkan sidang lain berdiri di hari yang barusan
ditolak dosennya.

Sekarang ditanyakan sekali, sesudah bot memantulkan hasil bacaannya, dengan dua tombol.
Jawaban dosen yang menentukan apakah sapuan sehari jalan.

---

### Yang sedang dikerjakan: 16, 17, 18

Ketiganya satu perubahan perilaku, dan memecahnya akan meninggalkan keadaan setengah
jalan.

Sekarang satu satunya jalan keluar dari dispute adalah `susun_jadwal`, yang membongkar
seluruh periode. Akibatnya persis yang Iqbal lihat: dosen yang sudah menerima harus
menerima lagi, karena sidangnya ikut dibangun ulang, dan blast berangkat ke semua orang
karena semua sidang memang berubah.

Urutan barunya: coba pindahkan sidang yang terkendala saja lewat `pindah_jadwal`, ulangi
untuk tiap sidang bila dosennya menutup sehari penuh, dan hanya bila tidak ada slot yang
muat tawarkan susun ulang **dengan menyebut alasannya**. Blast mengikuti: hanya dosen
yang sidangnya benar benar berubah.

---

### Seluruh 20 temuan tertutup, 12 Agustus

Butir 12 yang paling perlu dicatat caranya, karena dilaporkan tanpa satu angka pun.
Diukur dulu, baru diperbaiki: penanganan kita sendiri 3 sampai 11 milidetik, panggilan
model 2,1 sampai 2,7 detik, dan timeout di log itu timeout BACA pada long polling 50
detik, yaitu kejadian biasa dan bukan tanda kerusakan.

Jadi lambatnya bukan kode yang lambat melainkan bentuknya: update dikerjakan satu per
satu, sehingga satu kalimat menahan semua orang selama tiga detik. Sesudah blast, 183
dosen menjawab dalam rentang yang sama dan yang terakhir menunggu sembilan menit.
Sekarang empat antrean, satu utas masing masing, dosen dipetakan lewat id, sehingga
pesan satu orang tetap urut sementara orang berbeda berjalan sejajar.

Yang perlu Iqbal lakukan: **jalankan satu sesi pakai sungguhan.** Durasi tiap update
sekarang tercatat, dan yang lewat 2 detik ditandai di log. Kalau masih ada yang lambat,
angkanya yang akan menunjukkan di mana, bukan tebakan.

Dua hal yang sengaja tidak dikerjakan dan sebabnya:

- **Bot tidak diberi alat menambah admin.** Alat yang bisa memberi akses adalah alat
  yang bisa dibujuk memakainya untuk dirinya sendiri. Menambah admin menuntut akses
  server, seperti menambah kunci menuntut akses gedung
- **Deep link melonggarkan keamanan, dan itu pilihan sadar Iqbal.** Token di email itu
  setara kunci: satu faktor, bukan dua. Pagarnya sekali pakai dan tujuh hari, dan jalur
  kode 3 huruf plus OTP tidak dihapus karena menutup satu satunya pintu cadangan adalah
  cara membuat orang terkunci di luar

## Tahap 3e: Admin per prodi, dari dokumen GCP Pak Rifki (12 Agustus)

Dibaca dari `paket/pindah-gcp/TUTORIAL.md`, dan ini kebutuhan yang **belum ada di sistem
mana pun**, termasuk skeleton Pak Rifki sendiri yang menandainya TODO.

**Adminnya lima, bukan dua.** Bu Mita plus empat admin prodi: Informatika, Sains Data,
Teknologi Informasi, RPL. Daftar admin kita sekarang berisi dua orang.

**Satu jadwal gabungan untuk empat prodi, bukan empat jadwal terpisah.** Alasannya bukan
kepraktisan melainkan kebenaran: dosen dan ruang dipakai bersama lintas prodi, jadi empat
solve terpisah tidak akan pernah melihat bentrok dosen antar prodi. Itu justru
meniadakan alasan utama memakai CP-SAT.

**Yang belum ada di kita:**

| | Keadaan sekarang |
|---|---|
| `Mahasiswa.prodi` | Disimpan waktu impor, **tidak dipakai untuk apa pun** |
| Solver | Tidak mengenal prodi sama sekali |
| Alat admin | Tidak ada yang menyaring per prodi |
| Data uji | Seluruhnya satu prodi, jadi jalur ini **belum pernah teruji** |

**KEPUTUSAN 12 Agustus (Iqbal): admin dijadikan satu kolam dulu.** Semua admin melihat
dan menyetujui semua, tanpa pembagian per prodi. Pertanyaannya **dibawa ke demo di depan
semua admin**, supaya dijawab orang yang benar-benar memakainya, bukan ditebak sekarang.
Tercatat sebagai **TANYA-41**.

Artinya bagian di bawah ini **bukan rencana kerja lagi, melainkan bekal untuk pertanyaan
itu**. Kalau jawabannya nanti "dibagi", ini yang sudah siap: `Mahasiswa.prodi` memang
sudah disimpan sejak impor, jadi datanya ada, tinggal dipakai.

**Yang harus dijawab di demo**, dan ini pertanyaan untuk lima adminnya, bukan keputusan
teknis:

1. **Apakah Bu Mita melihat keempat prodi sekaligus**, sementara empat admin prodi hanya
   melihat miliknya? Atau semua melihat semua dan pembatasannya cuma di tombol setujui?
2. **Sidang yang pengujinya lintas prodi milik siapa?** Mahasiswa Informatika dengan
   penguji dari Sains Data: yang menyetujui admin Informatika saja, atau keduanya?
3. **Kalau satu admin prodi menyetujui bagiannya dan yang lain belum**, apakah blast
   berjalan sebagian atau menunggu semua?

Pertanyaan ketiga yang paling menentukan bentuk kodenya, karena menyangkut apakah
`StatusJadwal.disetujui` masih boleh berlaku per periode atau harus jadi per sidang.

**Tempat sentuhnya nanti**, supaya tidak dicari lagi dari nol:

- `app/models.py`: `Admin` perlu kolom prodi, dan boleh kosong yang artinya melihat semua
- `app/tulis_sheet.py` `setujui()`: sekarang menyetujui seluruh periode sekaligus
- `app/mcp_server.py`: alat yang menampilkan jadwal perlu menyaring
- `scripts/buat_dummy.py`: data dummy perlu lebih dari satu prodi, kalau tidak jalur ini
  tetap tidak teruji

**Tidak dikerjakan, dan itu keputusan, bukan penundaan.** Membangun pembagian per prodi
sebelum ada yang meminta berarti menebak bentuk yang mungkin salah, lalu membongkarnya
lagi. Satu kolam adalah bentuk paling sederhana yang jalan hari ini, dan menambah
pembatasan di atasnya jauh lebih murah daripada mencabut pembatasan yang keliru.

---

## Tahap 4 — Ganti nama jadi SiTa — **SELESAI 12 Agustus** (commit `68f1ac7`)

Divoting 30 Juli, Pak Rifki: *"ganti semuanya, replace, dijadwal jadi sita"*. Namanya
**SiTa**, kepanjangannya **Sistem Sidang Akademik**.

Yang sudah dikerjakan:

- [x] Nama folder lokal, `sijadwal-ai` jadi `sita`
- [x] Seluruh teks bot yang menyebut nama lama, termasuk email OTP, email tautan masuk,
      catatan kaki sheet, dan `PRODID` berkas kalender
- [x] Persona `ATURAN` di `app/mcp_server.py`
- [x] Judul semua dokumen: `alur-jadwal.md`, `CLAUDE.md`, `docs/`, dan dokumen di luar repo
- [x] Nama basis data (`sita.db`, berkasnya ikut dipindah), `.env.example`, `alembic.ini`,
      `docker-compose.yml`, dan nama basis data CI
- [x] `mcp_sijadwal.py` jadi `mcp_sita.py`, nama server MCP jadi `sita`, dan jalurnya di
      konfigurasi profil Hermes ikut diperbarui
- [ ] **Nama repo GitHub** — dikerjakan Iqbal sendiri lewat Settings
- [ ] **Username kedua bot Telegram** — SENGAJA DITUNDA, lihat di bawah

**Kenapa token bot ditunda sampai migrasi GCP.** `telegram_id` menempel ke bot lama, jadi
menukar token berarti **setiap dosen yang sudah menaut akun harus menaut ulang**. Itu
dikerjakan sekali saja, ke `@sita_chatbot` dan `@admsita_chatbot` yang tokennya sudah ada
di tangan Iqbal, bersamaan dengan pindah ke GCP. Sampai saat itu `apps/api/README.md`
tetap menyebut nama bot yang lama, dan itu benar, bukan terlupa.

**Tiga hal yang ditemukan waktu mengerjakannya, dan layak diingat:**

**Inventaris dulu, baru ganti.** 36 berkas dan 72 kemunculan di repo dalam enam varian
huruf. **Empat hal harus TETAP memakai nama lama**, dan tiga di antaranya akan rusak
diam-diam kalau ikut tersapu: nama bot yang benar-benar jalan, catatan hasil uji Hermes 27
Juli di `infra/README.md`, seluruh `hermes-test/`, dan nama berkas proposal v3.

**`docs/archive/` juga ikut tersapu, dan itu kesalahan saya.** Sudah dikembalikan, dan
berkas `0-BACA-DULU.md` di sana sekarang menjelaskan kenapa arsip mempertahankan nama
lama. Mengganti nama di dalam arsip membuatnya tidak lagi cocok dengan notulen dan pesan
yang benar-benar ditulis saat itu.

**UID berkas kalender berubah, dan itu cuma murah hari ini.** `kalender.py` menyusun UID
acara berakhiran `@sijadwal.fif`, dan string itu identitas acara di kalender dosen.
Mengubahnya membuat `.ics` berikutnya masuk sebagai acara BARU, bukan pembaruan. Hari ini
biayanya nol karena baru satu orang yang pernah memasukkannya, dengan data dummy. Sesudah
produksi jalan, 183 dosen memegang acara ber-UID lama dan perubahan yang sama akan
menggandakan acara tiap orang. Kodenya sekarang membawa catatan: **kalau nama sistem
berubah lagi, domain itu jangan ikut diganti.**

---

## Tahap 5 — Siapkan yang baru (sebelum migrasi)

### Bot Telegram baru

Pak Rifki **sudah membuat dua bot di akun Telegram beliau** saat meet. Artinya tokennya di tangan beliau, bukan kamu.

- [x] ~~Minta kedua token ke Pak Rifki lewat japri~~ **SUDAH ADA 12 Agustus**
- [ ] Ganti `TELEGRAM_BOT_TOKEN` dan token bot admin di `.env`
- [ ] Perbarui `TELEGRAM_ALLOWED_USERS` di profil Hermes untuk **lima admin prodi** (TANYA-30) — **ini satu-satunya yang menjaga bot admin.** `ADMIN_TELEGRAM_IDS` di config kita tidak dipakai siapa pun
- [ ] Semua dosen yang sudah menaut akun **harus menaut ulang**, karena `telegram_id` menempel ke bot lama

### Service account Google baru

Yang sekarang (`service_account.json`) dibuat untuk pengembangan di laptopmu.

- [ ] Buat service account baru di **projek GCP milik Pak Rifki**
- [ ] Beri akses hanya ke spreadsheet yang dipakai, jangan ke seluruh Drive
- [ ] Simpan kuncinya di **Secret Manager**, jangan sebagai berkas di dalam kontainer
- [ ] Bagikan spreadsheet ke alamat email service account yang baru
- [ ] **Jangan pernah commit berkas kuncinya.** `.gitignore` di `develop` sudah menutup ini, tapi `.gitignore` di `main` **belum** — perlu dibereskan saat penggabungan

### Basis data

- [ ] Postgres di Cloud SQL. Pindahnya cuma ganti `DATABASE_URL` — `models.py` memang sengaja pakai tipe portabel sejak awal
- [ ] Hidupkan Alembic sebelum ada data sungguhan di dalamnya

---

## Tahap 6 — Migrasi ke GCP

Pak Rifki sudah membuat projeknya dan menjadikan semua anggota sebagai editor.

### Yang harus diputuskan sebelum menulis kode deployment

**1. Bot dosen harus pindah dari polling ke webhook — SELESAI 13 Agustus.**

`app/webhook.py` sudah ada dan diuji, polling tetap jadi bawaan supaya demo di laptop
tidak tersentuh. Bot admin ternyata **tidak ikut ke Cloud Run sama sekali**: Hermes
menyimpan percakapannya di SQLite lokal, jadi rumahnya VM. Lihat RAB bagian 8f. Yang
tertulis di bawah ini catatan aslinya, disimpan karena alasannya masih berlaku.

`app/bot_dosen.py:146` sekarang `while True` + `getUpdates` — proses ini harus hidup terus. Cloud Run menagih per detik kontainer hidup, dan **scale-to-zero** berarti kontainer tidur saat sepi, tagihan berhenti.

Keduanya tidak bisa bersamaan:

```
Polling:  bot nanya terus      → harus hidup 24 jam → scale-to-zero mustahil
Webhook:  Telegram yang nelpon → hidup saat dipakai → scale-to-zero jalan
```

Ini penting karena **seluruh argumen biaya Pak Rifki bertumpu pada scale-to-zero** ("3 bulan aktif, 9 bulan idle"). Dengan polling, `min-instances=1` sepanjang tahun dan hitungan itu gugur.

Di laptop kita pakai polling karena tidak ada HTTPS publik, dan itu pilihan yang benar untuk pengembangan. Di Cloud Run yang justru punya URL HTTPS, polling membuang keunggulan utamanya.

- [x] Ganti `getUpdates` jadi satu endpoint HTTP untuk bot dosen — `app/webhook.py`
- [x] Cek Hermes gateway — bisa webhook, tapi tidak relevan karena ia di VM, bukan Cloud Run

**2. Mesin untuk CP-SAT — SUDAH DIUKUR 10 Agustus, dan dugaannya meleset.**

Dari meet: *"0,25 vCPU satu giga tidak muat untuk CP-SAT 8 worker"*. Itu dugaan. Angkanya
sekarang ada (`cd apps/solver && python -m penjadwal.bench`):

| Mahasiswa | Puncak RSS | Status | Waktu |
|---:|---:|:---|---:|
| 100 | 165 MB | OPTIMAL | 4,8 dtk |
| 300 | 309 MB | OPTIMAL | 22,0 dtk |
| **437** | **398 MB** | OPTIMAL | 44,0 dtk |
| 600 | 692 MB | OPTIMAL | 49,4 dtk |

~~**1 GB cukup** untuk ukuran FIF sekarang.~~ **SALAH, dikoreksi 12 Agustus waktu
menyusun RAB GCP.** Angka di tabel atas diambil SESUDAH solver selesai, saat CP-SAT
sudah melepas struktur pencariannya, jadi puncaknya terlewat. Diukur ulang dengan
mencuplik selama solver bekerja, di proses terpisah per ukuran:

| Mahasiswa | Worker | Puncak sebenarnya | Waktu |
|---:|---:|---:|---:|
| 437 | 1 | 996 MB | 96,5 dtk |
| **437** | **2** | **1.520 MB** | **22,0 dtk** |
| 437 | 4 | 2.280 MB | 25,5 dtk |
| 437 | 8 | **3.510 MB** | 20,5 dtk |
| 600 | 2 | 2.067 MB | 31,2 dtk |
| 600 | 8 | 3.505 MB | 22,6 dtk |

Sisa memori sesudah selesai 413 MB, hampir persis angka lama 398 MB. Jadi angka lama
bukan derau, melainkan pengukuran yang benar pada saat yang salah.

**Kontainer 1 GB akan DIBUNUH di tengah penyusunan, bukan melambat**, dan sebabnya
sulit ditebak dari gejalanya. Ukuran yang dipakai RAB: 2 vCPU, 4 GiB, 2 worker.

Dan satu temuan yang menghemat: **2 worker sama cepatnya dengan 8 tapi memakai kurang
dari separuh memorinya.** Peringatan lama tetap berlaku, jangan turun ke SATU worker.

Rinciannya di [RAB-GCP.md](RAB-GCP.md) bagian 3.3.

**KOREKSI 10 Agustus, sore.** Bagian ini sempat memuat kesimpulan bahwa 8 worker cuma
membeli 2 persen atas satu worker, dan menyarankan `num_workers` diturunkan. **Itu salah,
dan pengukurannya tidak sah.** `solver.py` menyetel `num_workers` sesudah objek solver
dibuat, jadi tambalan dari luar ditimpa setiap kali: keempat angkanya adalah 8 worker
diukur empat kali.

Diukur dengan benar sesudah jumlah worker dijadikan argumen `selesaikan(worker=...)`,
pada 437 mahasiswa dan 30 hari:

| Worker | Waktu | Catatan |
|---:|---:|---|
| 1 | **144,4 dtk** | melewati batas waktu produksi 120 detik |
| 2 | 27,6 dtk | |
| 4 | 44,3 dtk | |
| 8 | 39,2 dtk | bawaan sekarang |

Dan pada batas produksi 120 detik yang sebenarnya, satu worker menghabiskan **120,2 detik
— seluruh anggaran waktu, tanpa margin**, sementara 8 worker selesai dalam 38.

Jadi kesimpulannya terbalik dari yang sempat tertulis: **jangan turunkan `num_workers`,
dan jangan memangkas vCPU.** Memorinya yang lega, bukan prosesornya. Angka 2 dan 4 worker
naik-turun tidak beraturan karena jumlah worker mengubah urutan penelusuran; yang pasti
hanya bahwa satu worker jauh lebih lambat.

**Satu peringatan supaya angka ini tidak dipakai terlalu jauh.** Instans ujinya sintetis
dan selesai OPTIMAL dengan cepat, jadi pencarian belum jadi bagian mahal. Pada instans
sungguhan yang sesak — ketersediaan dosen bergerombol, bukan acak merata — pencarian bisa
mendominasi dan worker mulai berarti. Ukur ulang setelah data dosen sungguhan masuk.

**3. Pertanyaan residensi data OpenRouter — TERJAWAB 13 sampai 14 Agustus.**

**OpenRouter tidak dipakai lagi di GCP.** Bot admin sudah membuktikannya 14 Agustus:
modelnya lewat Vertex AI, dan kunci OpenRouter bukan sekadar tidak dipakai melainkan
**tidak ada di mesin itu**, jadi jatuh diam-diam ke sana tidak mungkin.

Jawabannya harus dipisah dua, dan ini yang ditulis di proposal:

| | Di mana |
|---|---|
| Seluruh data mahasiswa, dosen, jadwal, audit | **Indonesia**, Cloud SQL Jakarta |
| Pemrosesan model | **Singapura**, karena Jakarta tidak melayani Gemini |

Yang menyeberang kalimat dosen apa adanya. Kami tidak menambahkan identitas apa pun,
tapi **4,3% dari 3.905 jawaban sungguhan memuat NIM dan nama mahasiswa** karena
dosennya sendiri menuliskannya. Diukur 14 Agustus, bukan diperkirakan.
Bukti dan cara mengulangnya di RAB bagian 8b. Catatan lama di bawah disimpan karena
menjelaskan kenapa pertanyaannya muncul.

Pak Rifki (meet 30 Juli, 1:32:45): *"harus ditanyain OpenRouter servernya ada di mana... kalian di profesional nanti ditanya kayak gitu."*

Konteksnya: ada kewajiban menyimpan data di Indonesia. GCP dipilih karena punya data center Jakarta. Yang disimpan: **183 nama dan email dosen, 483 nama mahasiswa dan judul TA.**

Masalahnya, OpenRouter itu lapisan perantara yang meneruskan ke banyak penyedia, jadi lokasi fisiknya berpindah tergantung model. Tidak ada satu jawaban "servernya di X". **Ini perlu diverifikasi, bukan ditebak.**

Selama pengembangan tidak jadi soal karena datanya dummy. **Produksi berarti kalimat dosen sungguhan mulai keluar dari mesin.**

Jalan keluar darurat sudah ada: `NLU_OFFLINE=1` mematikan semua panggilan model dalam satu tempat. Parser aturan tetap menangani sekitar 75% jawaban; sisanya diminta menulis ulang dengan tanggal yang jelas. Diukur dari 40 kalimat sulit sungguhan, sumbangan bersih model cuma sekitar **12% dari seluruh jawaban dosen** — jadi mematikannya bukan bencana.

- [x] Terjawab tanpa perlu ditanyakan: OpenRouter diganti Vertex AI, dan sudah terbukti
      jalan untuk bot admin
- [ ] **Sisa: `app/nlu/model.py` masih memanggil OpenRouter.** Bot dosen belum dipindah

### Keadaan 14 Agustus

**Bot admin sudah berjalan penuh di GCP.** Dibuktikan dari Telegram, bukan disimpulkan:

```
Telegram -> Hermes (VM Jakarta) -> proxy token -> Vertex AI Singapura
                                -> MCP sita   -> Cloud SQL Jakarta
```

| | Keadaan |
|---|---|
| Cloud SQL `sita-db`, skema 20 tabel | **jadi**, sekarang dihentikan |
| VM `sita-admin`, Hermes + proxy Vertex | **jadi**, sekarang dimatikan |
| MCP `sita`, 28 alat | **tersambung**, 16 dari 16 alat baca jalan |
| Google Sheets dari identitas VM | **jalan**, tanpa berkas kunci |
| Image bot dosen di Artifact Registry | **jadi**, 141 MB, terbukti tidak membawa data |

Perintah lengkapnya di `DEPLOY-GCP.md`, dan biayanya bisa dilihat kapan saja dengan
`python -m scripts.cek_biaya`.

### Yang tersisa supaya migrasi selesai

Diurutkan menurut apa yang memblokir apa.

**0. KEADAAN VM SEKARANG, 14 Agustus malam**

Dimatikan, dan seluruh kode di dalamnya sudah sama dengan repo. Yang tersimpan di sana dan
TIDAK ada di git: `~/.env` berisi SMTP dan `NAMA_BOT_DOSEN`, `~/.hermes/.env` berisi token
bot admin dan daftar pengguna, `~/.dburl` berisi sambungan basis data.

Menyalakannya lagi:

```bash
gcloud compute instances start sita-admin --zone=asia-southeast2-a
gcloud sql instances patch sita-db --activation-policy ALWAYS --quiet
```

IP eksternalnya **berubah tiap dinyalakan**, jadi SSH pertama akan mengeluh soal kunci
host. Tambahkan `--strict-host-key-checking=no` sekali.

Biaya saat mati **Rp 83 per jam**, murni disk. Kalau jeda sampai berminggu-minggu, lebih
murah dihapus: seluruh skrip pemasangannya ada, membangun ulang sekitar satu jam.

**A. Bot dosen ke Cloud Run — MENUNGGU PAK RIFKI**

Satu peran `Secret Manager Admin`, kurang dari satu menit lewat konsol. Pesannya siap di
`PERTANYAAN-bu-lathifah-dan-pak-rifki.md`, dan penjelasan lengkap kenapa izin itu perlu ada di
`PENJELASAN-secret-manager.md`, ditulis supaya bisa diteruskan ke beliau apa adanya.

Ringkasnya: Cloud Run tidak punya disk yang bertahan, jadi `.env` tidak bisa ikut. Yang
meminta tokennya bukan Iqbal melainkan akun robot Cloud Run, dan peran `Editor` **sengaja**
tidak diberi hak membaca rahasia oleh Google, supaya orang yang bisa deploy tidak otomatis
bisa mengintip semua sandi. Mengubah izin itu sendiri juga di luar Editor.

Sesudah izinnya turun, sisanya sekitar satu sesi kerja: rahasia, deploy, `setWebhook`,
impor data.

**B sampai E: SELESAI 14 Agustus.**

| | Hasil |
|---|---|
| Seluruh alur di Postgres | 8 tahap lulus, dibuktikan dari data yang tertinggal di Cloud SQL |
| Google Sheets lewat alat | impor 12 dosen, 5 ruang, 13 mahasiswa; tulis 3 tab; baca balik cocok |
| Solver di VM | 437 mahasiswa, puncak **1.656 MB**, OPTIMAL, nol pelanggaran, 58,8 detik |
| Alat MCP | **29 dari 29 disentuh**, termasuk jalur konfirmasinya |
| Cara memeriksanya | akibatnya ke baris basis data, bukan ke kalimat balasannya |
| Kirim Telegram dari VM | pesan biasa dan berkas `.ics`, keduanya sampai |
| Kirim email SMTP | sampai, dan `kirim_tautan_masuk` terbukti ujung ke ujung |
| Pemilihan alat | **50/52**, naik dari 44/52 dengan memperbaiki `ATURAN` |
| NLU di Vertex | **29/36**, lebih baik daripada 27/36 model produksi lama |

**Yang tidak tertutup, dan dicatat apa adanya:**

- Dua kalimat yang modelnya tetap tidak memanggil alat: "kenapa beban dosen bisa 8" dan
  "bisa tukar sesi ke sesi 3". Putaran ketiga perbaikan prompt justru memperburuk skor
  dari 50 ke 47, jadi dihentikan sesuai rencana
- Solver di VM **2,5 kali lebih lambat** daripada di laptop, 58,8 detik dari anggaran 120.
  Marginnya tipis untuk instans sungguhan yang lebih sesak, lihat TANYA-46
- `ekspor_sipeta` menulis ke disk VM, dan itu benar di VM. Yang belum: jalur Cloud Run

**F. Yang memang menunggu produksi**

- **Id admin.** Iqbal, 14 Agustus: tidak akan tersedia dalam waktu dekat, kemungkinan
  baru ada saat produksi. Jadi `scripts/admin.py impor-env` itu langkah produksi, bukan
  langkah migrasi, dan sampai saat itu daftar admin diambil dari berkas gateway
- **Token bot dosen** diganti ke `@sita_chatbot`, dan seluruh dosen menghubungkan akun
  ulang. Sekali, saat produksi

- [x] Postgres di Cloud SQL, jalankan migrasi
- [ ] Kunci ke Secret Manager untuk bot dosen — menunggu izin
- [ ] Deploy bot dosen sebagai Cloud Run service, pasang webhook Telegram
- [x] Deploy bot admin
- [ ] Impor data sungguhan **paling akhir**, sesudah semuanya terbukti dengan data dummy
- [x] Catat tiap langkah — `DEPLOY-GCP.md`, `CEK-GCP.md`, dan skrip di `sita/infra/`

---

## Yang bukan urusan proyek ini

Supaya tidak terseret: proposal grant (sudah selesai), website crab.fit-nya Hafid dan Fairuz, dan penjadwalan rapat struktural/KPT. Yang terakhir itu **agent yang berbeda** (meet 30 Juli, 1:42:20), bukan sistem sidang.

**Bot mahasiswa juga tidak termasuk** (keputusan Iqbal, 10 Agustus). Mahasiswa melihat
jadwalnya di web SIPETA, tidak lewat kita. Tapi satu akibatnya jatuh ke sisi kita dan
belum ada alatnya — lihat Tahap 3c. Diagram SKEMA yang dipakai presentasi masih
menggambar aktor "Mahasiswa" menempel ke Bot Percakapan; itu perlu dihapus dari
diagramnya supaya tidak menjanjikan yang tidak ada.

---

## Yang sedang menggantung sekarang

- ~~73 commit belum di-push~~ dan ~~`.gitignore` di `main` longgar~~ — **keduanya beres
  9 Agustus.** `develop` didorong dan `main` di-fast-forward ke titik yang sama, jadi
  `.gitignore` yang ketat sekarang berlaku di kedua cabang. `main` sempat bercabang
  dengan 8 commit dokumen; itu digabung, tidak ditimpa
- ~~**Nama mahasiswa asli masih ada di riwayat git.**~~ **BERES 12 Agustus** untuk
  `develop` dan `main`. Tiga NIM dan empat nama diganti dummy di seluruh riwayat lewat
  `git filter-repo`, 176 commit ditulis ulang, isi HEAD tidak berubah sedikit pun,
  cadangan penuh ada di `paket/CADANGAN-sebelum-purge-20260812-1204.bundle`.

  Satu koreksi terhadap yang pernah saya tulis di sini: kalimat "makin lama ditunda makin
  mahal karena makin banyak yang clone" **melebih-lebihkan**. Waktu diperiksa, repo-nya
  **privat**, jadi paparannya sejak awal terbatas ke orang yang memang punya akses.

  **Cabang Hafid ikut dibersihkan 12 Agustus.** Sempat tertinggal karena pemeriksaan
  pertama saya cuma mencari tiga string dan NIM itu bukan salah satunya. Perlu dicatat
  supaya tidak salah kaprah lain kali: **menyuruh clone ulang tidak menghapus apa pun**,
  karena clone ulang mengambil keadaan remote apa adanya. Yang menghapusnya menulis ulang
  riwayat cabang itu lalu mendorong paksa, dan itu yang dikerjakan.

  **Diperiksa dari clone baru, seluruh repo di GitHub: 183 commit, 5 cabang, nol data
  asli.** Hafid perlu clone ulang SEKALI LAGI, karena riwayat cabangnya sekarang berbeda. Pemeriksaan pertama saya melewatkannya karena
  saya cuma mencari tiga string dan NIM itu bukan salah satunya; yang menangkap
  pemeriksaan menyeluruh sesudahnya. Perintah pembersihnya terhalang izin, jadi
  pilihannya: izinkan perintahnya, hapus cabangnya, atau serahkan ke Hafid
- **Siapa yang merawat sistem ini setelah KP selesai?** Bu Lathifah menanyakannya dua
  kali dan agak keras: *"jangan membuat aplikasi yang tidak ada operasionalnya, itu
  malah bikin ribet"*. Yang beliau maksud bukan nama di dokumen, tapi orang yang
  benar-benar siap dihubungi seperti Pak Isman untuk SIPETA. Diminta ditanyakan ke Pak
  Rifki
- **Bu Lathifah akan mengundang admin prodi lain** untuk demo berikutnya begitu semuanya
  beres, dan minta diagendakan
- **Lima keputusan menunggu ratifikasi tim** di `docs/DEVELOPMENT_PLAN.md` bagian 0e
- ~~**Tag milestone belum pernah dipasang sejak `m0`**~~ **BERES 12 Agustus: `v4.25`
  dipasang dan didorong**, dan bagian 6 `DEVELOPMENT_PLAN` ditandai [LAMA] supaya cuma ada
  satu skema M1 sampai M6 yang berlaku. Pesan tagnya menyebut terang apa yang **belum**
  terbukti, terutama bahwa bagian I daftar uji belum pernah disentuh manusia. Rilis
  berikutnya `v5.0`, saat sistem benar-benar jalan di GCP. Catatan sebabnya:
  ada **dua skema M1 sampai M6** di repo ini yang isinya berbeda. Yang di README rencana
  sesudah pivot v4.0, yang di `DEVELOPMENT_PLAN` bagian 6 rencana kickoff, dan `m0` milik
  yang kedua. Isi tag `m0` bahkan menyebut skema 20 tabel yang sudah dibuang di pivot.
  Perlu dipilih satu yang berlaku sebelum ada tag baru
