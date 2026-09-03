# Alur Penjadwalan SiTa (Landasan Sistem Final)

> **Status: LANDASAN PROYEK.** Hasil rapat offline dengan Pak Rifki dan admin penjadwalan (Bu Mita dkk), 23 Juli 2026.
> Dokumen ini MENGGANTIKAN arah sebelumnya: `PROPOSAL-v3-telegram-admin.md` dan `SIJADWAL-v3.0-versi-kita.md` dianggap arsip.
> Bagian yang belum pasti ditandai **[TANYA]** dengan nomor. Daftar lengkapnya ada di bagian 14.
> Dokumen ini akan terus dimatangkan setiap ada info baru (file JAD, format SIPETA, kasus dispute, dll).
>
> **Nama sistemnya SiTa, kepanjangannya Sistem Sidang Akademik**, berganti dari
> SIJADWAL pada 12 Agustus 2026 (voting 30 Juli). Aturannya tidak berubah sedikit pun,
> cuma namanya. Nama lama masih muncul di dua tempat dan keduanya disengaja: di
> `docs/archive/` karena itu catatan keadaan pada waktunya, dan di username kedua bot
> Telegram karena menukar tokennya memaksa setiap dosen menaut ulang akunnya, jadi itu
> dikerjakan sekali saja bersamaan dengan pindah ke GCP.

---

## 1. Gambaran besar

Sistem ini membantu admin prodi (Bu Mita) menjadwalkan sidang TA dari awal sampai selesai:

1. Admin kirim semua data lewat Telegram (link Google Sheet / file).
2. Bot menyebar (blast) pertanyaan ketersediaan ke semua dosen lewat Telegram, plus reminder untuk yang belum jawab.
3. Sistem menyusun jadwal berdasarkan ketersediaan + daftar calon penguji + semua aturan (bagian 6).
4. Jadwal ditulis ke Google Sheet, admin cek dan approve. Admin bisa ubah lewat chat atau langsung di sheet.
5. Bot blast jadwal ke tiap dosen. Dosen pilih **Accept** atau **Dispute** per jadwal.
6. Accept: dosen dapat file kalender (.ics) ke emailnya. Dispute: sistem cari pengganti, lapor admin, lalu blast ulang hanya ke dosen yang terdampak.
7. Kalau semua beres, admin ekspor jadwal dalam format SIPETA (excel/csv).

### Diagram alur (dari rapat)

```mermaid
flowchart TD
    A[Initial link gsheet plot] --> B[Server]
    A -.- N[/"Masukkan banyak data: database KK, JAD,<br/>Kode Dosen, Email, No, dan folder lainnya"/]
    B <-->|cek| C[Blast ketersediaan jadwal<br/>rentang tgl]
    B --> D[Plot dosen, waktu,<br/>dan ruangan]
    D --> E[Blast jadwal fix]
    E -->|ada sanggahan| F[Dispute jadwal]
    F -->|revisi| D
    E --> G[Ekspor SIPETA]

    classDef start fill:#d4edda,stroke:#28a745,color:#155724;
    classDef done  fill:#cce5ff,stroke:#004085,color:#004085;
    class A start;
    class G done;
```

### Diagram alur versi detail

```mermaid
flowchart TD
    A["TAHAP 1<br/>Admin kirim data ke bot via Telegram<br/>(link gsheet / file)"] --> B["TAHAP 2<br/>Bot blast pertanyaan ketersediaan<br/>ke semua dosen + reminder"]
    B --> C["TAHAP 3<br/>Sistem susun jadwal<br/>(ketersediaan + calon penguji + aturan)"]
    C --> D["TAHAP 4<br/>Tulis ke Google Sheet<br/>+ sheet distribusi beban dosen"]
    D --> E{"Admin approve?"}
    E -->|"ubah via chat / edit sheet"| C
    E -->|"Ya"| F["TAHAP 5<br/>Blast jadwal ke tiap dosen<br/>(+ konfirmasi ke mahasiswa)"]
    F --> G{"Respons dosen per jadwal"}
    G -->|"Accept"| H["Kirim .ics ke email dosen"]
    G -->|"Dispute"| I["TAHAP 6<br/>Cari slot/dosen pengganti<br/>lapor admin, approve ulang"]
    I -->|"blast hanya ke yang terdampak"| F
    H --> J["TAHAP 7<br/>Jadwal final:<br/>ekspor format SIPETA (excel/csv)"]
```

---

## 2. Aktor

| Aktor | Siapa | Peran |
|---|---|---|
| **Admin** | Bu Mita (staff prodi) | Pemilik proses. Kirim data awal, approve jadwal, ubah jadwal (chat atau sheet), ekspor SIPETA |
| **Dosen** | Pembimbing dan penguji | Isi ketersediaan lewat Telegram, Accept/Dispute jadwal, terima .ics |
| **Mahasiswa** | Peserta sidang | Menerima konfirmasi jadwal juga (dari notulen: "mahasiswa juga ada konfirmasi") |
| **Bot** | Hermes (Telegram) | Terima data, blast, reminder, tulis sheet, kirim .ics, lapor ke admin |
| **Otak penjadwal** | **Solver CP-SAT** | Menyusun jadwal, seluruhnya. **TANYA-1 SUDAH DIJAWAB lewat uji 27 Juli 2026, hasilnya: Hermes tidak sanggup.** Bukti di `hermes-test/LAPORAN-AKHIR.md` |

**Pembagian tugas sudah final (hasil uji TANYA-1):**

| Komponen | Tugas |
|---|---|
| Hermes Agent | Gateway Telegram, blast, reminder, membaca jawaban ketersediaan dosen yang formatnya bebas, tombol Accept/Dispute, cron, menjelaskan hasil ke admin |
| Solver CP-SAT | Menyusun jadwal, seluruhnya |
| Skrip validasi | Menolak data cacat sebelum masuk solver |
| Google Sheet | Menampilkan hasil untuk approval admin |

Angka ringkas dari uji (kasus 120 mahasiswa, ketiganya dibuktikan punya solusi sempurna lebih dulu):

| | Hermes Agent | Solver CP-SAT |
|---|---|---|
| Mahasiswa terjadwal benar | 1 dari 120 | **120 dari 120** |
| Pelanggaran aturan keras | 127 | **0** |
| Waktu | 4,6 menit | **2 detik** |

Solver juga sudah diuji sampai 273 mahasiswa (seluruh data layak dari tiga KK) dan selesai OPTIMAL dalam 11,5 detik.

---

## 3. Data masukan (dikirim admin di Tahap 1)

Semua bisa dikirim ke bot dalam bentuk **file atau link** lewat Telegram.

| # | Data | Isi | Contoh file yang SUDAH kita punya | Status |
|---|---|---|---|---|
| 1 | Data dosen | Nama lengkap + gelar, KODE, email Tel-U, HP utama, HP alternatif | `Dosen FIF 2025.xlsx` (184 baris) | ✅ Ada |
| 2 | SKTA / daftar mahasiswa + calon penguji | NIM, nama, judul, KK, prodi, Pemb 1, Pemb 2, **Calon Penguji 1 sampai 6** plus kolom `Calon Dosen Penguji 2 dari KK lain` (total 8 kolom calon, sudah diverifikasi di file) | Sheet `PENGUJI 2526-1` di `2526-1_Proses Penjadwalan Sidang.xlsx` | ✅ Ada, tapi lihat bagian 3b |
| 3 | JAD (Jabatan Akademik Dosen) | Jenjang: **NJAD**, AA (Asisten Ahli), Lektor, Lektor Kepala, Guru Besar | Sheet `Dosen FIF25725` (161 dosen, paling lengkap) dan sheet `Data Dosen` (71 dosen) | ❌ **BOCOR, lihat bagian 3b nomor 1** |
| 4 | Status dosen (database SDM) | Aktif / sedang sekolah / status lain yang membuat dosen tidak bisa menguji | Kolom `STATUS SAAT INI` di sheet `Data Dosen` (contoh: "Aktif") | ⚠️ Contoh ada, file resmi menyusul |
| 5 | Ruangan | Daftar ruangan yang tersedia di hari sidang | Sheet `Ruangan` di file 2526-1: 26 baris tapi **25 ruang unik** (TULT 1701 tertulis dua kali) | ✅ Ada, perlu dedup |
| 6 | Rentang tanggal sidang | Tanggal mulai dan selesai periode sidang | Diketik admin di chat | ✅ Jelas |
| 7 | Plotting semester sebelumnya | Riwayat siapa biasa menguji siapa + cadangan calon penguji kalau KK tidak mengisi | Tiga tab jadwal di `2526-1_Proses Penjadwalan Sidang.xlsx`, 456 sidang setelah dedup per NIM | ✅ **Masuk sistem 5 Agu lewat `scripts/impor_riwayat.py`. Lihat bagian 3c** |
| 8 | Format SIPETA | Format ekspor akhir | `Template_Jadwal_Sidang.xlsx`, 11 kolom | ✅ **Terpasang 5 Agu, lihat bagian 10.** Sisa satu: arti kolom Skema |
| 9 | Data lain | "dll" yang belum teringat dari rapat | | ❌ **[TANYA-3]** lengkapi berkala |

**Temuan penting dari file:** `Dosen FIF 2025.xlsx` berisi email DAN nomor HP semua dosen. Ini menutup masalah lama (email dosen tidak ada di SiPProp) sekaligus jadi modal untuk blast.

---

## 3c. Riwayat plotting: jalur masuknya sudah ada (SELESAI 5 Agustus)

**Status per 31 Juli 2026: memblokir aturan C2 dan C6. Tidak lagi sejak 5 Agustus.**

Dua aturan bergantung penuh pada riwayat plotting semester sebelumnya:

- **C2** menyebut kalau kolom calon penguji di SKTA kosong, pengujinya diambil dari
  database plotting semester sebelumnya. Sekarang baris seperti itu **ditolak importer**
  dan tidak pernah sampai ke solver. Di data 2526-1 ini menyangkut 214 mahasiswa yang
  calon pengujinya kosong sama sekali.
- **C6** memakai riwayat yang sama sebagai preferensi pasangan penguji.

> **SELESAI 5 Agustus.** Jalur masuknya sudah ada dan riwayat aslinya sudah terbaca.
> Angka di bawah dikoreksi di bagian tersendiri, karena salah satunya salah dan sempat
> jadi dasar keputusan. Yang terukur sekarang: **240 mahasiswa siap dijadwalkan menjadi
> 454** dari 483 baris, karena 214 baris yang dulu ditolak sekarang dapat cadangan
> penguji dari riwayat.

Berkas fisiknya sudah ada (`Data Plotting Calon Dosen Penguji Mahasiswa TA Ganjil
2425.xlsx`), tapi **tidak ada satu pun jalur yang memasukkannya ke sistem**, dan itu
bukan hal yang bisa kita putuskan sendiri karena menentukan siapa yang bertanggung jawab
memperbarui datanya tiap semester.

### Tiga pilihan, dengan konsekuensinya masing-masing

| | Jalur | Yang terjadi tiap semester | Risiko |
|---|---|---|---|
| A | **Satu tab lagi di spreadsheet yang sama**, misalnya `RIWAYAT {TA-Sem}` | Admin menempelkan riwayat ke tab itu bersama data lain | Paling konsisten dengan yang sudah jalan, tapi spreadsheet membengkak ratusan baris tiap semester dan tab lama harus dibersihkan |
| B | **Sistem menyimpan sendiri**, riwayat tumbuh dari hasil penjadwalan periode sebelumnya | Tidak ada pekerjaan admin sama sekali setelah semester pertama | Semester pertama tetap butuh berkas awal, dan riwayat jadi hanya ada di basis data sehingga tidak terlihat admin |
| C | **Admin kirim berkasnya ke bot** saat memulai periode, seperti link sheet | Sekali per semester, eksplisit | Berkas terpisah dari spreadsheet kerja, dan bot harus bisa menerima unggahan |

**Catatan teknis dari tim:** pilihan B paling sedikit kerjanya untuk admin dan paling
tahan lupa, tapi ia hanya bekerja setelah sistem berjalan minimal satu periode. Apa pun
yang dipilih, semester pertama tetap butuh berkas awal, jadi B kemungkinan besar berarti
"C untuk sekali, lalu B seterusnya".

**Yang dipilih, 5 Agustus:** B dan C sekaligus, dan ternyata itu tidak butuh dua
mekanisme. Riwayat yang diimpor dari berkas disimpan di tabel `riwayat`; periode yang
sudah selesai dibaca langsung dari jadwalnya sendiri; setiap pertanyaan C2 dan C6
membaca keduanya sekaligus. Jadi berkas dipakai sekali di semester pertama, setelah itu
sistem menumbuhkan riwayatnya sendiri tanpa ada yang perlu diingat siapa pun. Persis
yang Bu Lathifah minta di 18:35 dan 18:49.

Skrip pemuatnya `apps/api/scripts/impor_riwayat.py`. Data dummy riwayat yang dulu dibuat
sebagai penunggu (`buat_riwayat.py`) sudah dihapus: berkasnya sudah ada, dan angka yang
jadi dasar pembuatannya ternyata salah.

### KOREKSI ANGKA: 51 persen itu salah, yang benar 18 persen

Diukur ulang 5 Agustus, dan ini perlu ditulis terang-terangan karena angkanya sempat
dipakai sebagai alasan membangun C6.

`2526-1_Proses Penjadwalan Sidang.xlsx` menyimpan **tiga tab berisi jadwal yang sama**
pada tahap penyuntingan berbeda: `Plotting Ruangan` (236 baris), `Plotting Ruangan NEW`
(225), dan `publish-s1if` (195). Ketiganya dijumlahkan menghasilkan 656 sidang dan "51
persen pasangan berulang", dan dari situlah angka 651 sidang serta NIK+RFU 8 kali berasal.

Setelah dibuang duplikatnya per NIM: **456 sidang, 370 pasangan unik, dan hanya 18 persen
berulang minimal dua kali.** NIK+RFU 4 kali, bukan 8. Yang 51 persen itu jadwal yang sama
dihitung tiga kali.

Akibatnya berbeda untuk dua aturan yang memakainya:

- **C2 tetap kuat.** 456 sidang sudah lebih dari cukup untuk tahu siapa yang biasa menguji
  di tiap KK, dan itu saja yang dibutuhkan cadangan penguji. Terbukti: 214 mahasiswa
  tertolong.
- **C6 tipis.** Empat dari lima pasangan cuma pernah terjadi sekali, jadi untuk sebagian
  besar mahasiswa memang tidak ada pasangan lama yang bisa dipilih. C6 tetap dikerjakan,
  tapi sebagai preferensi lemah yang tidak boleh mengalahkan apa pun yang nyata.

---

## 3b. Masalah kualitas data yang WAJIB dibereskan

Ditemukan saat uji TANYA-1 pada 27 Juli 2026. Semua sudah diverifikasi langsung ke file Excel, bukan dugaan. Rincian lengkap ada di `hermes-test/CATATAN-DATA.md`.

Ini bukan soal kerapian. Nomor 1 sampai 3 membuat sistem tidak bisa jalan benar sebelum dibereskan.

| # | Masalah | Akibat kalau dibiarkan | Tindakan |
|---|---|---|---|
| 1 | **Master JFA bocor. Dari 242 kode dosen yang dipakai di seluruh file, hanya 168 yang punya JFA.** 74 dosen tidak punya JFA di sumber mana pun, termasuk `SYJ`, `ZKP`, `DEC`, `OGO`, `ENY` yang aktif dipakai sebagai pembimbing dan calon penguji | **Aturan C3 (Penguji 1 minimal AA) tidak bisa dievaluasi untuk 74 dosen.** Sistem harus menolak atau menebak, dua-duanya buruk | Minta satu master dosen tunggal berisi 242 kode lengkap dengan JFA. Ini **[TANYA-14]**, sekarang jadi prioritas tinggi |
| 2 | **Dua sumber JFA saling bertentangan untuk 9 dosen.** Contoh: FFT dan EDF tertulis `NJAD` di satu sheet dan `Lektor` di sheet lain. Juga NKN, ACK, FVE, DAY, UNW, WRH, YLS | Dosen yang sama boleh jadi Penguji 1 menurut satu file dan dilarang menurut file lain | **[TANYA-15]** admin prodi harus memutuskan sumber mana yang mengikat |
| 3 | **Kolom Calon Penguji di sheet CITI dipakai menulis status mahasiswa.** Ada 36 sel berisi `pengganti sidang`, plus `sks kurang` dan `Sudah sidang` | Pembacaan otomatis akan menganggap "pengganti sidang" sebagai kode dosen | Pisahkan kolom status dari kolom kode dosen. Sementara itu, mahasiswa berstatus begitu disaring di depan karena memang bukan kasus penjadwalan biasa |
| 4 | **Satu mahasiswa punya Pembimbing 1 dan Pembimbing 2 orang yang sama** (NIM 1301229003) | Satu baris ini membuat SELURUH penjadwalan mustahil, karena orang yang sama diminta hadir dua kali di satu sidang | Validasi input wajib menolak baris seperti ini di depan, sebelum masuk solver |
| 5 | **Kolom sheet SEAL bergeser satu** dibanding CITI dan DSIS (ada kolom tambahan `Topik TA Capstone/Wrap Entre`) | Pembacaan naif salah kolom untuk seluruh 70 baris SEAL | Baca kolom berdasarkan nama header, jangan berdasarkan posisi |
| 6 | **Istilah JFA terendah salah di dokumen kita.** Kita menulis `NJFA`, isi file sebenarnya `NJAD` | Kode yang mencocokkan string `NJFA` tidak akan pernah cocok | Sudah dibetulkan di dokumen ini (bagian 13) |
| 7 | **Ruangan: 26 baris tapi 25 unik** (TULT 1701 dobel) | Kapasitas dihitung kelebihan satu ruang | Dedup saat membaca |
| 8 | **Konfigurasi Hermes tidak muat di VRAM laptop.** Model `qwen3-8b-64k` dengan context 65536 tumpah ke CPU, timeout 30 menit untuk tugas kecil | Bukan cuma soal penjadwalan. Balasan bot ke dosen di Telegram akan sangat lambat | Turunkan ke model 3 sampai 4B, atau kecilkan context. Uji ulang kecepatan balasan |

**Catatan angka data:** dari 344 baris mahasiswa (CITI 103, DSIS 171, SEAL 70), yang layak dipakai hanya **273 baris**. Sisanya dibuang karena memakai kode dosen yang tidak ada di master (64 baris), pembimbing kosong (6 baris), dan tidak punya calon penguji ber-JFA cukup (1 baris). Angka 64 itu langsung akibat masalah nomor 1.

## 4. Tahap 1: Inisiasi oleh admin

**TIGA masukan, bukan dua** (yang ketiga ditambahkan 5 Agustus dari jawaban TANYA-28):

1. **Link Google Sheet** plot, sudah dibagikan ke service account bot.
2. **Rentang tanggal sidang.**
3. **Batas akhir dosen mengisi ketersediaan.** Ini yang menentukan tenggat yang
   disebutkan ke dosen dan kapan daftar yang belum menjawab dikeluarkan untuk dikejar
   admin satu per satu. Bila admin memang belum menentukannya, beliau menjawab "tanpa
   batas", dan bot tidak akan menyebut tenggat apa pun ke siapa pun.

Ketiganya boleh datang dalam satu pesan. Yang tidak ada disebutkan namanya, karena admin
tidak bisa melengkapi apa yang tidak dikatakan kurang.

**Kenapa batasnya dibaca lebih dulu, baru rentangnya.** Satu pesan sekarang bisa memuat
tiga tanggal, dan hanya dua di antaranya rentang. Frasa batasnya dipotong dari teks lebih
dulu, sisanya baru diurai sebagai rentang, sehingga keduanya tidak mungkin saling mencuri
tanggal. Tanggal tunggal tanpa kata penanda ("batas", "deadline", "paling lambat") tidak
pernah dianggap batas.

Setelah itu:

4. Bot konfirmasi apa yang diterima: berapa mahasiswa, berapa dosen, berapa ruang, rentang tanggal, batas pengisian. Kalau ada yang kurang, bot bilang kurang apa.
5. Data disimpan di database sistem (untuk perhitungan), sheet tetap jadi tampilan kerja admin.

---

## 5. Tahap 2: Blast ketersediaan ke dosen

### Masalah teknis: bot Telegram tidak bisa chat duluan

Bot Telegram hanya bisa membalas orang yang sudah pernah menekan Start. Ada 2 pendekatan, **[TANYA-4] belum diputuskan**:

| Pendekatan | Cara | Plus | Minus |
|---|---|---|---|
| **A. Akun orang beneran (userbot)** | Pakai akun Telegram asli, blast ke nomor HP dosen (nomor ada di `Dosen FIF 2025.xlsx`) | Dosen tidak perlu melakukan apa pun duluan | Melanggar aturan Telegram (risiko akun diblokir). Nomor dosen belum tentu bisa ditemukan di Telegram (setting privasi). Butuh akun khusus |
| **B. Dosen Start bot dulu** | Dosen wajib tekan Start lalu kirim KODE DOSEN nya (contoh: ketik `ABK`). Setelah itu bot bisa chat dia selamanya | Resmi, aman, sekali seumur hidup | Butuh sosialisasi. Dosen yang belum Start tidak terjangkau bot, harus dikejar manual (WA/email) |

Usulan: jalankan B sebagai jalur resmi, dan siapkan daftar "dosen yang belum Start" untuk dikejar admin lewat WA (nomornya sudah ada). Keputusan final di tim + Pak Rifki.

### Isi blast ketersediaan

Referensi format lama: `Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx` (ekspor Microsoft Forms). Dari situ kita tahu yang selama ini dikumpulkan:

- **Daftar KETIDAKBISAAN** (bukan ketersediaan): dosen menyebut kapan TIDAK bisa. Contoh jawaban asli: "Senin-Kamis: all day. Jumat: ...".
- **Request khusus**: dosen bisa minta menguji mahasiswa tertentu (kolom "Masukkan nama dan NIM"). Dari notulen: "untuk dosen yang ada request tertentu, bisa dari blast ketersediaan saja".

Format jawaban di Telegram **bebas** (kalimat biasa). Bot mengekstrak jawabannya (di sinilah NLU qwen + rule-based kita tetap terpakai).

Contoh pesan blast (draf, kata-kata final digodok terpisah):

> "Selamat pagi, Bapak/Ibu. Periode sidang TA [tanggal mulai]-[tanggal selesai] akan dijadwalkan. Mohon informasikan tanggal/jam Bapak/Ibu TIDAK BISA hadir pada rentang tersebut. Bila ada mahasiswa tertentu yang ingin Bapak/Ibu uji, silakan sebutkan nama/NIM nya. Contoh jawaban: 'Senin 4 Agustus full tidak bisa, Jumat hanya bisa sebelum jam 11. Saya ingin menguji 1301220001.'"

### Reminder — TIGA kali, dan yang ketiga terakhir (terpasang 5 Agustus)

Usulan lama H-14, H-7, H-3, H-1 **dibatalkan**. Itu empat kali dan tidak pernah
dikonfirmasi siapa pun. Yang berlaku sekarang jawaban Bu Lathifah atas TANYA-5: tiga
kali, saat dibuka, di tengah, dan di hari batas, dan kata beliau **jangan seperti
rentenir**.

Tiga titik, bukan jarak tetap, jadi tanggalnya diturunkan bukan disetel:

| | Kapan |
|---|---|
| ke-1 | hari pengumpulan ketersediaan dibuka |
| ke-2 | tengah-tengah antara hari itu dan batas pengisian |
| ke-3 | hari batas pengisian |

Ganti batas pengisiannya, ketiganya ikut bergeser. Rentang tiap semester berbeda, jadi
jarak tetap akan selalu salah di salah satu semester.

Belum ada penjadwal yang berjalan sendiri, jadi admin tetap yang menekan tombolnya. Yang
dijaga sistem adalah **menekannya lebih awal atau untuk keempat kalinya tidak mengirim
apa-apa**, dan bot menyebutkan kapan yang berikutnya jatuh. Ada jalan paksa untuk keadaan
mendesak, dan itu harus diminta admin dengan tegas.

Sesudah pengingat ketiga, yang belum menjawab **diekspor jadi daftar** dan dikejar admin
satu per satu (TANYA-28). Berkasnya memuat email dan nomor HP, diurutkan dari yang paling
banyak membimbing karena diamnya mereka yang paling menahan jadwal, dan menyertakan dosen
yang belum pernah menghubungkan akun Telegram, yang justru tidak pernah masuk daftar
pengingat karena bot memang tidak bisa menjangkau mereka. Dua kolom terakhir dikosongkan
untuk diisi admin sambil menghubungi.

---

## 6. Tahap 3: Penyusunan jadwal (daftar aturan)

Ini inti sistem. Semua aturan dari rapat + notulen dikumpulkan di sini. Kolom status: PASTI berarti sudah jelas, KLARIFIKASI berarti perlu ditanya ulang.

| # | Aturan | Detail | Status |
|---|---|---|---|
| C1 | Ketersediaan waktu | Dosen tidak boleh dijadwalkan di waktu yang dia nyatakan tidak bisa | PASTI |
| C2 | Penguji dari daftar calon | **LUNAK sejak 19 Agustus, sebelumnya keras.** Utamakan kolom **Calon Penguji 1 sampai 6** di SKTA. Tapi Bu Lathifah menegaskan daftar itu **usulan, bukan ikatan**: kalau kedua calon tidak bisa (jadwalnya bentrok, atau JFA-nya tidak memenuhi C3), solver **boleh keluar dari daftar** dan mengambil dari **riwayat plotting semester sebelumnya**, yang variasinya jauh lebih banyak. Dua pagarnya tetap keras: **tetap di KK/topik yang berdekatan**, dan **beban menguji diratakan** (lihat C7). Pemicunya berubah, bukan cuma "kolomnya kosong" seperti sebelumnya. **Terpasang 5 Agustus** untuk cadangan riwayat, ketat di dalam KK; terukur 240 mahasiswa siap dijadwalkan menjadi 454. KK tanpa riwayat tetap ditolak. **Yang belum terpasang: pemicu kedua**, yaitu jatuh ke riwayat ketika daftar calonnya ADA tapi tidak ada yang bisa | PASTI, sebagian sudah jalan |
| C3 | JAD Penguji 1 | Penguji 1 minimal **AA** (Asisten Ahli). Urutan jenjang: **NJAD** → AA → Lektor → Lektor Kepala → Guru Besar. **Catatan uji: ini satu-satunya aturan yang tidak pernah dilanggar LLM mana pun**, karena bisa dicek per baris. Tapi **tidak bisa dievaluasi untuk 74 dosen** yang JFA nya hilang, lihat bagian 3b nomor 1 | **TERJAWAB 3 Agustus:** batasnya **AA (Asisten Ahli)**, bukan Lektor. Notulen yang menulis "minimal AA lektor" diabaikan. Di solver ini satu baris **BERUBAH 19 Agustus malam, dan ini menutup masalah dua minggu.** `Data Pegawai FIF per 19 Agustus 2026.xlsx` datang dari SDM lewat Pak Rifki. **JFA lengkap, nol bolong** untuk 190 dosen: 70 Lektor, 50 NJAD, 45 Asisten Ahli, 21 Lektor Kepala, 4 Guru Besar. Jadi 74 dosen yang JFA-nya hilang **tidak ada lagi**, dan C3 akhirnya bisa dievaluasi untuk semua orang. Belum diimpor, sengaja menunggu uji Ridwan dan Fajri selesai. Sesudah impor, ukur berapa mahasiswa yang bisa dijadwalkan sebelum dan sesudah, karena itu yang menunjukkan apakah JFA hilang benar-benar menahan sesuatu |
| C4 | Pembimbing hadir | **DIPERBARUI 4 Agustus.** Yang wajib hadir adalah **Pembimbing 1**, dan **Pembimbing 2 TIDAK wajib hadir** (meet 29:19). Bila Pembimbing 1 memang berhalangan, **Pembimbing 2 menggantikannya dan berperan sebagai Pembimbing 1 dalam sidang itu** (Iqbal, 4 Agu; meet 29:33). Jadi yang benar: **minimal satu dari kedua pembimbing hadir**, bukan keduanya. Konfigurasi `pemb2_wajib_hadir` kita berisi True, yang memaksa KEDUANYA hadir dan membuat solver menyerah pada kasus yang sebenarnya bisa dijadwalkan; diukur pada data uji, 10 mahasiswa sudah gagal padahal tanpa paksaan itu berhasil sampai 16. Harus diperbaiki | PASTI **TERPASANG 5 Agustus sebagai TINDAKAN ADMIN, bukan aturan solver.** Alasannya terbukti saat dikerjakan: yang berubah bukan siapa yang duduk di ruangan, tapi siapa yang TERCATAT sebagai Pembimbing 1, dan itu menggeser peran resmi orang di berita acara. Keduanya ditukar, bukan satu ditimpa, supaya pembimbing lama tetap ada di berkas mahasiswanya. Ditolak bila Pembimbing 2 juga berhalangan di slot itu, karena menaikkannya cuma memindahkan masalah ke orang berikutnya. |
| C5 | Pembimbing sibuk | **TERPASANG 5 Agustus.** Bila seorang pembimbing punya banyak mahasiswa tapi ketersediaannya sedikit, **bot meminta ketersediaan tambahan sambil menjelaskan kasusnya**: berapa mahasiswa yang dibimbing, berapa sesi yang masih terbuka, dan **nama mahasiswa yang tertahan**. Tanpa itu permintaannya terbaca seperti sistem yang rewel. Ambangnya pasti benar: seorang dosen tidak bisa berada di dua sidang pada sesi yang sama (C10), dan sejak Pembimbing 2 tidak wajib hadir (4 Agu), **wajib hadir = seluruh bimbingan sebagai Pembimbing 1**. Angkanya diambil dari perhitungan solver yang sama, bukan disalin, supaya dosen tidak pernah diminta membuka sesi yang tidak dibutuhkan. Sengaja tidak menghitung beban menguji, karena siapa menguji siapa baru ditentukan solver. Bot tidak mengusulkan sesi mana yang harus dibuka, itu kalender dosennya | PASTI, sudah jalan |
| C6 | Riwayat pasangan | Cek plotting sebelumnya: dosen A biasanya diplot bareng siapa. Dipakai sebagai preferensi pasangan penguji. **Datanya sudah masuk, aturannya belum dipasang.** Lebih tipis dari yang dikira: hanya 18 persen pasangan yang pernah berulang, bukan 51 persen (lihat koreksi di bagian 3c). **DIUKUR LAGI 10 Agustus dan makin tipis:** peringkat frekuensi riwayat tidak menebak penguji lebih baik daripada acak, dan "pernah menguji" hampir tidak menandakan keahlian — 86 persen judul yang seorang dosen uji tidak berbagi satu kata pun dengan topik yang dia nyatakan sendiri, cuma 1,6 kali lipat kebetulan. Jadi riwayat adalah petunjuk **kebiasaan penjadwalan**, bukan petunjuk keahlian, dan tidak boleh dibaca sebagai pengganti data topik. `python -m scripts.ukur_cadangan` | PASTI, tapi sinyalnya lemah |
| C7 | Beban seimbang | Jumlah membimbing + menguji tiap dosen harus seimbang antar dosen | PASTI |
| C8 | Beban 0 harus dicek | Kalau ada dosen yang tidak membimbing dan tidak menguji sama sekali, cek statusnya: sedang sekolah? ada halangan lain? Sumber: jawaban form + database SDM | PASTI |
| C9 | Ruangan | Hanya pakai ruangan yang tersedia di hari itu (input admin). Satu ruang satu sidang per sesi | PASTI |
| C10 | Nol bentrok | Satu dosen tidak boleh ada di dua sidang pada sesi yang sama. Ini fondasi, tidak pernah dilonggarkan | PASTI |
| C11 | Pembimbing ≠ penguji | Pembimbing tidak boleh menguji mahasiswa bimbingannya sendiri (aturan lama, tetap berlaku, ada cek "PENGUJI=PEMB" di Excel manual) | PASTI |
| C12 | Jam sesi dan permintaan jam | Sesi 1 08.00-09.30 · Sesi 2 10.00-11.30 · Sesi 3 **13.00-14.30** · Sesi 4 15.00-16.30. Sesi 3 sudah pasti, ikut Excel asli (TANYA-7 selesai 31 Juli). **BARU 4 Agustus:** pembimbing boleh meminta jam mulai tertentu di luar keempat blok itu, dan Bu Lathifah mengirim 24 pilihan jam (08.00, 08.20, 08.30, 08.40, 09.00, 09.20, 09.30, 09.40, 10.00, 10.20, 10.30, 10.40, 11.00, 11.20, 11.30, 12.00, 13.00, 13.20, 13.30, 13.40, 14.20, 14.30, 14.40, 15.00). Aturannya: **jam mulai + 1,5 jam, dan bila selesainya menyentuh atau terlalu mepet dengan sesi berikutnya, sidang itu MEMAKAN DUA SESI.** Bukan dibulatkan ke sesi terdekat. Beliau menolak usulan pembulatan secara langsung: "Enggak? Jadi makan 2 sesi mas" (21:53). Alasannya jeda pindah ruang, karena ruangannya bisa dari lantai 5 ke lantai 7 atau 15. Contohnya sendiri: 13.30 selesai 15.00, tepat saat sesi 4 mulai, dan beliau tetap menyebutnya dua sesi meski secara harfiah tidak tumpang tindih. Ambang jeda pindah ruangnya belum ditentukan, lihat [TANYA-37] | PASTI | **Diperiksa ke data 4 Agustus:** jadwal yang benar-benar terbit tidak pernah memakai jam non-baku, jadi permintaan jam ditangani persis seperti Capstone, yaitu sidangnya menempati DUA SLOT BERURUTAN lalu ditulis sebagai sesi 3 dan sesi 4. Keluarannya tetap empat blok. Prodi sudah punya mekanismenya di kolom SESI PERTAMA dan SESI KEDUA. Lihat [TANYA-37] **KEPUTUSAN SEMENTARA 4 Agustus, diambil dari data sambil menunggu konfirmasi [TANYA-37]:** keluaran sistem SELALU salah satu dari empat blok baku. Permintaan jam di luar blok dicatat tapi tidak dipenuhi otomatis; bila admin memang hendak memenuhinya harfiah, sidangnya ditandai memakai dua slot berurutan lewat mekanisme yang sama dengan Capstone (C13), yang kodenya sudah ada. Tidak ada aturan otomatis dan tidak ada ambang jeda pindah ruang, karena angka-angkanya menunjukkan kasusnya sangat jarang: dari 951 jawaban dosen, "13.30" muncul 40 kali tapi hanya **4 kali sebagai jam MULAI** (13 kali sebagai ujung rentang seperti "Jumat: 08-13.30", sisanya konteks lain). Jam berpola .20 dan .40 dari daftar 24 jam **tidak pernah disebut satu dosen pun**; yang sempat terhitung ternyata cap waktu pengisian formulir. Belum bisa dipastikan bagaimana permintaan jam diselesaikan prodi selama ini, karena korpus permintaan (2024-2026) dan jadwal terbit (2526-1) hampir tidak beririsan: dari 12 NIM peminta jam, hanya 1 yang ada di jadwal terbit, dan permintaannya justru tidak dipenuhi. Perlu formulir dan jadwal dari periode yang SAMA untuk menjawabnya
| C13 | TA Capstone dua sesi | **DIJAWAB Bu Mita 3 Agustus:** sidang TA Capstone memakai DUA sesi digabung. Sesi 1 jadi 08.00-11.30 (slot 1+2), sesi 2 jadi 13.00-16.30 (slot 3+4). Artinya satu sidang Capstone MENEMPATI dua slot: ruangnya terpakai di kedua paruh, dan seluruh panelnya juga. Sudah terpasang di solver dan di pemeriksa independen. **TERJAWAB [TANYA-26]:** cara membedakannya lewat kolom `Topik TA Capstone/Wrap Entre` di sheet SEAL, dicari lewat potongan kata dan dibaca ada-atau-tidak karena isinya teks bebas. Sudah tersambung** | PASTI, menunggu sumber data |
| C14 | Skema | **DIKOREKSI 4 Agustus.** Penjelasan lama di dokumen ini ("terjadwal = berkas belum komplit, terjadwal khusus = HMS") tidak dikonfirmasi Bu Lathifah dan kemungkinan keliru. Yang beliau katakan: bedanya hanya **cara pengumpulan berkasnya**, dan yang terjadwal berkasnya lewat form (meet 33:11, 33:24). Dari sisi penjadwalan tetap diperlakukan sama, jadi tidak ada perubahan kode | PASTI |
| C15 | Aturan lain | Ditanyakan langsung 4 Agustus dan beliau menjawab tidak ada yang terlewat (33:47), tapi tiga aturan justru muncul belakangan dalam percakapan yang sama dan kini menjadi C16, C17, dan C18. Pelajarannya: pertanyaan "ada yang terlewat?" tidak pernah menghasilkan apa pun; yang menghasilkan adalah menunjukkan kasus konkret | Terisi sebagian |
| C16 | Permintaan khusus WAJIB | **BARU 4 Agustus.** Permintaan dosen bersifat wajib, bukan diusahakan. Kata Bu Lathifah: "Wajib itu permintaan dia, kalau enggak ya sama aja bohong" (19:23), dan beliau menerima konsekuensinya bahwa penjadwalan ulang akan lebih sering (19:27). Bila dua permintaan bertabrakan, ambil yang terakhir masuk; bila dua pembimbing sama-sama meminta hari terakhir, bedakan sesinya (19:49, 53:34). Permintaan diplot di akhir dan titipan menunggu LoA sama-sama berarti hari-hari terakhir periode, H-2 dari penutupan (8:10, 20:24). Delapan dari sepuluh dosen mengajukan permintaan, jadi memperlakukan semuanya wajib akan sering membuat solver menyerah; bila itu terjadi, admin menjadwalkan manual (Iqbal, 4 Agu) | PASTI |
| C17 | Penguji pengganti | **TERPASANG 5 Agustus.** Dosen penguji yang berhalangan boleh menyebut penggantinya sendiri, misalnya "Pak Rifki tidak bisa, minta tolong ke Pak Gama" (39:30). Bot **membaca namanya** lalu mencocokkan ke data dosen, tapi **tidak menerapkannya**: yang mengganti admin, karena penggantinya harus lolos C11, C10, C1, dan C3, dan bot tidak boleh memutuskan siapa duduk di ruangan. Alat `ganti_penguji` memeriksa keempatnya lalu menukar SATU kursi tanpa menyusun ulang jadwal, sehingga sidang orang lain tidak ikut bergeser. Penggantinya yang di luar daftar calon KK (C2) tetap boleh, tapi disebut terang-terangan sebagai penyimpangan. Pemilihan pengganti **se-topik oleh sistem DIBATALKAN 10 Agustus**, bukan ditunda: penggantinya dicari admin, bot yang memvalidasi. Datanya sudah ada (tabel `topik_dosen`, 110 dosen) tapi sengaja tidak disambungkan, karena diukur ternyata sasarannya tidak bisa diuji — bahkan daftar calon buatan admin sendiri hanya menentukan 23 persen pasangan. Lihat Tahap 3b di `LANGKAH-BERIKUTNYA.md` | PASTI, sudah jalan |
| C18 | Sidang tanpa penguji yang cocok | **BARU 4 Agustus.** Bila kolom calon penguji kosong DAN riwayat pun tidak menemukan siapa pun, urutannya: pertama coba ganti hari atau ganti sesi; kedua ganti penguji dengan yang memenuhi syarat, se-KK dan se-topik; bila keduanya buntu, admin menjadwalkan manual (49:09, 49:57). Bu Lathifah sendiri menyebut penjadwalan sidang punya sangat banyak constraint (49:48) | PASTI **Ditunda 4 Agustus:** langkah kedua (mengganti penguji otomatis) belum dibangun; untuk sekarang langsung ke penjadwalan manual oleh admin. Lihat [TANYA-39] |
| C19 | Pergeseran jam: ambang 30 menit | **BARU 19 Agustus, dari Pak Rifki.** Bila selisih jam yang diminta **30 menit atau kurang**, jam mulainya **tidak diubah**. Bila **lebih dari 30 menit**, sidangnya **memakai plot 1 dan plot 2 sekaligus**. Kata beliau: *"kalau dia di bawah 30 menit ... di bawah 30 menit itu artinya range 8 sampai 8.30, mulainya itu enggak usah diubah. Tapi kalau lebih dari 30 menit, itu langsung plot 2"* (meet Pak Rifki 19 Agu, 4:39 sampai 5:05). **Batas tepat 30 menit ikut terjawab dari kalimatnya sendiri**: beliau menyebut 08.30 sebagai bagian dari *"range 8 sampai 8.30"*, jadi 30 menit pas masuk kelompok yang jam mulainya tidak diubah | **PASTI. Bacaan "memakai dua plot" dipastikan Iqbal 19 Agustus**, yang ada di ruangan dan melihat layarnya, bukan disimpulkan dari transkrip. Itu juga yang konsisten dengan C12 dan C13 yang sudah terpasang: sidang 1,5 jam yang mulai 08.40 selesai 10.10 dan memang menyentuh plot 2, jadi ruang dan seluruh panelnya terpakai di keduanya, persis seperti Capstone. Melengkapi C12, yang selama ini cuma mencatat permintaan jam tanpa aturan apa yang dilakukan terhadapnya. Belum terpasang di solver |
| C20 | Status studi dosen | **BARU 19 Agustus, dari Pak Rifki.** **Izin belajar: masih mengajar, masih kena kewajiban menguji, jadi TETAP masuk kolam penguji. Tugas belajar: tidak mengajar, jadi DIKELUARKAN.** Kata beliau: *"Izin belajar masih ngajar, masih dikenai kewajiban [meng]uji. Kalau tugas belajar enggak ngajar"* (18:11), lalu mengirim berkasnya (18:20). Ini menjawab C8 dari sisi sebaliknya: C8 menyuruh memeriksa dosen berbeban nol dengan pertanyaan "sedang sekolah?", dan C20 yang memberi tahu bahwa "sedang sekolah" itu ada dua macam dengan perlakuan berlawanan | **Jalurnya sudah ada, datanya kosong.** Kolom `Dosen.status_kepegawaian` ada, impor sudah membacanya dari kolom sheet `status kepegawaian`, dan kolom itu justru **dibuat admin 31 Juli supaya C8 punya bahan**. Tapi diperiksa 19 Agustus: **kosong untuk seluruh 184 dosen**, dan tidak pernah dipakai menyaring, cuma ditampilkan di lima tempat. Jadi yang kurang bukan kode, melainkan isinya **DATANYA DATANG 19 Agustus malam, beberapa jam sesudah aturannya.** `Data Pegawai FIF per 19 Agustus 2026.xlsx` punya kolom **`STATUS SAAT INI`**: **152 Aktif, 27 Tugas Belajar, 4 Aktif (ijin belajar), 7 kosong** dari 190 baris. Jadi **27 dosen keluar dari kolam penguji**, 14 persen. **Menyentuh C7 juga, bukan cuma kolam penguji:** Iqbal menegaskan izin belajar *masih dikenai kewajiban menguji*, jadi mereka memikul beban normal dan ikut penuh dalam pemerataan; sebaliknya 27 tugas belajar harus **keluar dari penyebut C7**, bukan sekadar tidak dijadwalkan, atau C7 melihat 27 orang berbeban nol lalu menumpuk beban ke dosen yang sudah penuh. **JEBAKAN yang wajib ditangani:** nilainya tidak konsisten spasi, ada `"Aktif"` dan `"Aktif "`, `"Tugas Belajar"` dan `"Tugas Belajar "`. Tanpa `.strip()` dan pembandingan tanpa peduli besar kecil huruf, penyaringnya meleset diam-diam tanpa galat. Tujuh baris berstatus kosong diperlakukan **aktif**, karena mengeluarkan dosen atas dasar data yang tidak ada lebih berbahaya daripada memasukkannya. Alias kolom di `sheet_format.py` belum mengenal `STATUS SAAT INI`, perlu ditambah **TERPASANG 23 Agustus 2026, dan satu kalimat di atas ternyata keliru.** Aturannya BUKAN "keluar dari penyebut C7" dan bukan "keluar dari kolam". Percobaan pertama mengeluarkan mereka dari kolam dosen, dan ujinya menangkap dua kerusakan: mereka **tetap terjadwal**, karena solver membaca `calon_penguji` apa adanya tanpa memeriksa keanggotaan kolam; dan dosen tugas belajar yang menjadi **pembimbing** hilang dari kolam sehingga bentrok jam serta beban C7-nya berhenti dihitung, yang melanggar prinsip 4. Yang benar: semuanya tetap di kolam, dan yang dipotong cuma **kelayakan menguji**, yaitu daftar calon penguji. Pembimbing tugas belajar tetap wajib hadir di sidang bimbingannya sendiri. Dipasang di `penjadwalan.bangun_input` lewat satu predikat `boleh_menguji`, dipakai juga oleh laporan C8 supaya 27 nama itu tidak dilaporkan sebagai keganjilan. **Harganya terukur, dan bukan nol:** pada data pegawai sungguhan, mahasiswa yang calon pengujinya kurang dari dua naik dari **0 menjadi 25**, seluruhnya karena calonnya tugas belajar. Itu bukan kemunduran melainkan kesalahan yang tadinya senyap kini terlihat, dan yang menyelesaikannya L3 (longgarkan C2) |
| C21 | Kolam penguji diambil dari data pegawai, bukan SIPROP | **BARU 19 Agustus, dan ini mengoreksi asumsi sejak kickoff.** SIPROP itu data **membimbing**, data pegawai itu data **menguji**: *"Yang di SIPROP itu membimbing ... kalau ini menguji, yang data pegawai"* (13:43, 13:49). Beliau meneruskan jawaban Bu Lathifah atas pertanyaan kenapa SIPROP isinya lebih sedikit: *"tidak semua dosen bisa di plot sebagai pembimbing, tetapi siap untuk menguji"* (12:42). Karena sistem ini mengurusi penguji, kolamnya dari data pegawai, dan **seluruh isinya boleh diplot sebagai penguji**: *"pokoknya itu semuanya di plot untuk jadi penguji, bisa"* (16:41), alasannya *"karena yang lebih banyak kan jadi nggak ada masalah"* (16:37) | **Sudah sesuai, tanpa perubahan kode.** Diperiksa 19 Agustus: impor membaca tab `DATA DOSEN` yang kolomnya memang kolom kepegawaian (`nama pegawai full gelar`, `status kepegawaian`), dan 184 dosen di basis data berasal dari sana. Angkanya pun cocok dengan yang beliau sebut di layar, sekitar 180 untuk data pegawai lawan seratus belasan untuk SIPROP. **Yang perlu dikoreksi cuma dokumennya**, yaitu prinsip 6 di `CLAUDE.md` yang masih menulis SiPProp sebagai satu-satunya sumber kebenaran **Dikonfirmasi berkasnya 19 Agustus malam:** 190 baris dosen, dan tab yang kita impor memang tab kepegawaian yang sama. Prinsip 6 sudah diperbaiki |


### Siapa yang menghitung: SUDAH DIPUTUSKAN lewat uji

Rapat menyebut bot (Hermes) yang menjadwalkan, dengan syarat dicek dulu sanggup atau tidak. **Ceknya sudah dilakukan 27 Juli 2026**, lengkap dengan juri berupa kode (bukan LLM), tiga ukuran kasus, dan tiga kali percobaan per kasus. Hasil: `hermes-test/LAPORAN-AKHIR.md`.

**Hasilnya: Hermes TIDAK LULUS.** Bukan sekadar keteteran di kasus besar, tapi gagal juga di kasus terkecil (10 mahasiswa), padahal kasusnya sudah dibuktikan punya solusi sempurna lebih dulu.

| Kasus | Hermes Agent terjadwal benar | Pelanggaran keras | Solver CP-SAT |
|---|---|---|---|
| A (10 mhs) | 0 dari 10 | 10 | 0 pelanggaran, 0,0 detik |
| B (40 mhs) | 0 dari 40 | 40 | 0 pelanggaran, 0,1 detik |
| C (120 mhs) | 1 dari 120 | 127 | 0 pelanggaran, 2 detik |

Tiga alasan kenapa LLM tidak bisa dipakai di sini, dari hasil uji:

1. **Aturan yang butuh melihat seluruh jadwal sekaligus selalu hancur.** Bentrok dosen, bentrok ruang, dan kelengkapan. Sebaliknya aturan yang bisa dicek per baris (C3, JAD Penguji 1) tidak pernah salah sama sekali. Ini menunjukkan batasnya jelas.
2. **Loop perbaikan tidak pernah konvergen.** Model sudah diberi daftar pelanggaran yang sangat spesifik (nama dosen, tanggal, sesi, NIM), tetap saja hasilnya tidak membaik. Ada yang malah memburuk (33 lalu 42 lalu 56), ada yang mengeluarkan jawaban identik huruf per huruf. Ini yang mematikan opsi "LLM menyusun, kode mengoreksi".
3. **Model mengarang data.** NIM dikarang setelah baris keempat, nama kolom berubah sendiri (`nim` jadi `nma`), penguji hilang seluruhnya, dan dua kali menyimpulkan kasusnya mustahil padahal solver menyelesaikannya dalam nol koma sekian detik.

Bahaya nomor 3 nyata untuk produksi: kalau bot bilang "tidak bisa dijadwalkan" ke Bu Mita padahal sebenarnya bisa, admin akan menambah hari sidang yang sebetulnya tidak perlu.

Catatan menarik dari uji: Hermes Agent justru **lebih buruk** daripada memanggil model yang sama langsung ke Ollama. Penyebabnya, instruksi penjadwalan cuma sekitar 3 persen dari konteks, sisanya system prompt Hermes (17,6 KB) dan skema 25 tool (46 KB). Modelnya jadi menjawab bergaya asisten serbaguna. Di satu percobaan, Hermes malah membuat file `main.py` berisi Hello World, dan di percobaan lain menjawab dengan daftar isi folder. Ini pelajaran penting untuk semua fitur lain juga: **kalau Hermes disuruh patuh pada format keluaran yang ketat, pangkas toolset-nya.**

---

## 7. Tahap 4: Tulis ke Sheet + approval admin

1. Jadwal jadi ditulis bot ke Google Sheet plot (sheet yang sama yang dikirim admin). Format kolom mengikuti kebiasaan admin (contoh nyata: sheet `publish-s1if`: NIM, Nama, Judul, Pemb 1, Pemb 2, Penguji 1, Penguji 2, Tanggal, Waktu, Ruang, Skema).
2. **Wajib ada juga sheet distribusi beban kerja dosen** (dari notulen): berapa kali tiap dosen membimbing, menguji, dan totalnya. Contoh nyata: sheet `Distribusi Dosen` (kolom Pemb, Penguji, Total).
3. Rumus dan pewarnaan yang sudah ada di sheet admin (contoh: penanda merah kalau bentrok) tetap jalan otomatis karena bot hanya menulis DATA ke sel, tidak menyentuh rumus.
4. Bot lapor ke admin: "jadwal selesai disusun, silakan dicek".
5. Admin bisa mengubah lewat **dua jalur**: perintah chat ke bot ("ganti penguji 2 mahasiswa X jadi dosen Y") atau **edit langsung di sheet**. Perubahan di sheet harus terbaca balik oleh sistem.
6. Admin approve. Tanpa approve, tidak ada blast ke dosen.

---

## 8. Tahap 5: Blast jadwal ke dosen (Accept / Dispute)

1. Setelah approve, bot mengirim pesan ke **tiap dosen**, **satu pesan per jadwal**. Contoh:

> "Bapak/Ibu dijadwalkan menguji sidang:
> Mahasiswa: [nama] ([NIM])
> Senin, 20 Juli 2026, Sesi 1 (08.00-09.30), Ruang [x]
> Peran: Penguji 1
> [ Accept ] [ Dispute ]"

2. Dosen dengan banyak jadwal menerima banyak pesan. Contoh: dapat 2 jadwal berarti 2 pesan konfirmasi.
3. **Kekhawatiran (dari Iqbal): spam.** Kalau satu dosen dapat lebih dari 5 jadwal, 5+ pesan beruntun terasa mengganggu. Usulan alternatif **[TANYA-10]**: satu pesan rekap berisi semua jadwal dosen itu, dengan tombol per jadwal, plus tombol "Terima semua". Belum diputuskan.
4. **Mahasiswa juga menerima konfirmasi jadwalnya** (dari notulen). Jalur pengiriman ke mahasiswa **[TANYA-11]**: Telegram juga, atau email saja?

### Kalau Accept

- Bot mengirim file **.ics** ke email dosen tersebut (email dari `Dosen FIF 2025.xlsx`), sehingga jadwal bisa langsung masuk kalender online masing-masing (Outlook/Google).
- Catatan urutan dari notulen: "ekspor SIPETA (format SIPETA) **baru** calendar invite". Sedangkan cerita rapat: accept → langsung .ics. **[TANYA-12]** pastikan urutan finalnya: .ics dikirim per-accept, atau ditahan sampai semua final dan SIPETA diekspor.

### Kalau Dispute

Lihat Tahap 6.

---

## 8b. Mahasiswa batal atau mundur sesudah jadwal dikirim (terpasang 5 Agustus)

Jawaban Bu Lathifah atas [TANYA-32] (53:00): dijadwalkan ulang, atau dilanjutkan semester
depan, "kalau memang belum siap untuk apa dijadwalkan".

Sebelum ini satu-satunya jalan adalah **membatalkan seluruh jadwal**, yang membuang semua
persetujuan dosen hanya karena satu mahasiswa belum siap.

Sekarang, per mahasiswa:

- Sidangnya dibatalkan dan **dosen-dosennya diberi tahu**. Empat orang sudah disuruh ada
  di satu ruangan; sidang yang hilang tanpa kabar berarti empat orang datang untuk
  sesuatu yang tidak ada. Karena itu memberi tahu adalah bawaannya, dan tidak memberi
  tahu harus disengaja.
- **Alasannya wajib diisi**, karena kalimat itu yang dikirim ke dosennya.
- Mahasiswanya ditandai tidak dijadwalkan periode ini beserta alasannya, supaya susun
  ulang berikutnya tidak diam-diam memasukkannya kembali.
- **Slot dan ruangnya dibiarkan kosong.** Mengisinya berarti menyusun jadwal lagi dan
  menggeser sidang orang lain yang sudah menerima, demi kerapian semata.

Barisnya dihapus, bukan disimpan berstatus "dibatalkan". Hampir semua perhitungan,
ekspor, dan blast di sistem ini membaca tabel jadwal tanpa menanyakan statusnya, jadi
baris batal yang ditinggalkan akan terus muncul sebagai sidang sungguhan di semuanya.
Catatannya disimpan di log audit lengkap dengan tanggal, sesi, ruang, dan pengujinya.

Kalau ternyata jadi sidang lagi, statusnya dikembalikan lalu jadwalnya disusun ulang.
Yang ditolak importir karena datanya bermasalah **tidak** bisa dipulihkan lewat jalan ini,
karena sebabnya ada di sheet dan harus dibereskan di sana.

---

## 9. Tahap 6: Dispute (sanggahan)

Alur dasar (dari rapat):

1. Dosen menekan Dispute, atau langsung chat ke bot minta reschedule.
2. **Bot bertanya balik: alasannya apa, dan kapan Bapak/Ibu bisa.** Rinciannya di bawah.
3. Dosen menjawab dengan kalimat bebas, bot mengurainya jadi data ketersediaan baru.
4. Sistem (solver) mencari **jadwal pengganti atau dosen pengganti**, sekarang dengan informasi baru itu.
5. Setelah ketemu solusi, bot **lapor ke admin**: "dosen X dispute jadwal Y, usulan penggantinya begini".
6. Admin approve perubahan.
7. Bot blast ulang **hanya ke dosen yang terpengaruh** perubahan itu (bukan semua orang).

### Percakapan saat dispute (langkah 2 dan 3)

Ini bagian yang paling menentukan berhasil tidaknya penjadwalan ulang. Kalau bot cuma tahu "dosen menolak" tanpa tahu kapan dia bisa, solver hanya menebak slot lain dan besar kemungkinan ditolak lagi. Jadi begitu dosen menekan Dispute, bot **wajib bertanya balik** sebelum menjadwalkan ulang.

1. Dosen menekan **Ada kendala** pada salah satu jadwalnya.
2. Bot bertanya dua hal sekaligus dalam satu pesan: apa kendalanya, dan kapan Bapak/Ibu bisa. Contoh kalimatnya ada di `docs/MESSAGE_CORPUS.md` bagian 4.3.
3. Dosen menjawab bebas, misalnya *"Saya ada rapat di jam itu. Bisa hari Rabu atau Kamis, jangan sesi pertama."*
4. Bot mengurai jawaban itu jadi data terstruktur, memakai **mesin yang sama persis** dengan pengumpulan ketersediaan di Tahap 2. Tidak ada mesin baru, cuma dipakai untuk satu dosen saja.
5. Bot menampilkan hasil uraiannya untuk dikonfirmasi, sama seperti Tahap 2. Tidak ada yang tersimpan sebelum dosen bilang benar.
6. Baru setelah itu solver menjadwalkan ulang, dengan batasan baru tersebut.

**Cara memandang yang paling mudah: percakapan dispute itu pengumpulan ketersediaan versi mini, hanya untuk satu dosen.** Jadi bukan fitur baru, melainkan pemakaian ulang yang sudah ada.

### Satu keputusan yang perlu dipastikan

Kalau dosen bilang "Rabu saya tidak bisa", apakah itu berlaku **untuk jadwal yang sedang disanggah saja**, atau **untuk semua jadwal dosen itu di periode ini**?

Menurut logika, kalau seorang dosen punya halangan di hari Rabu, halangan itu berlaku untuk semua sidang di hari Rabu, bukan cuma satu. Jadi jawaban dispute sebaiknya **memperbarui ketersediaan dosen itu secara umum**, dan solver menghitung ulang semua jadwal dosen tersebut yang terdampak, bukan cuma satu baris.

Kalau tidak begini, akan terjadi kejadian aneh: dosen menolak sidang A karena hari Rabu, lalu sistem memindahkannya ke Rabu jam lain untuk sidang B. Ditandai **[TANYA-18]**, dan sudah dijawab Bu Mita.

### Kalau tidak ada pengganti yang cocok

Solver bisa saja tidak menemukan slot yang memenuhi semua batasan baru. Dalam kasus itu bot **tidak boleh diam atau memaksa**. Yang benar: laporkan ke admin bahwa tidak ada solusi otomatis, sebutkan kendalanya apa, dan serahkan ke admin untuk memutuskan secara manual. Dosennya diberi tahu bahwa admin akan menghubungi langsung.

Kasus khusus yang disebut di rapat:

- **Mahasiswa tidak datang ujian** → sidang harus dijadwalkan ulang → bot harus blast ketersediaan lagi ke dosen terkait, lalu ulangi alur penjadwalan untuk sidang itu.

### Contoh kasus dispute (dari Bu Mita, 3 Agustus)

Dua yang disebutkan, dan keduanya bentuk yang sama: dosen sudah mengisi ketersediaan, lalu keadaannya berubah.

1. **Agenda dadakan.** Dosen tiba-tiba tidak bisa karena rapat atau agenda mendadak, di luar ketersediaan yang sudah dia isi.
2. **Agenda terlewat.** Dosen lupa mencantumkan satu agenda saat mengisi.

Keduanya ditangani jalur yang sama, karena dari sisi sistem tidak ada bedanya: ketersediaan yang tersimpan ternyata tidak lagi benar. Yang membedakan cuma perasaan dosennya, dan bot tidak perlu tahu itu.

**Aturan yang menyertainya, dan ini yang mengubah kode:** kalau dosen menyatakan satu hari tidak bisa, **seluruh jadwalnya di hari itu dijadwalkan ulang**, bukan hanya sidang yang tombolnya dia tekan. Sidang yang sedang tidak dia lihat justru yang paling berbahaya, karena tanpa aturan ini ia bertahan di atas ketersediaan yang baru saja dicabut, dan tidak ada yang menyadarinya sampai hari H. Lihat [TANYA-18], sudah terjawab dan sudah terpasang.

**[TANYA-13] PENTING: daftar kasus dispute belum lengkap.** Rapat membahas banyak skenario spesifik yang tidak semuanya teringat. Bagian ini WAJIB dilengkapi dengan bertanya ulang ke Bu Mita/Pak Rifki, misalnya:
- Dosen dispute setelah sebelumnya Accept, boleh?
- Dispute H-1 atau di hari H, prosedurnya apa?
- Ruangan mendadak tidak bisa dipakai?
- Dosen sakit mendadak?
- Batas waktu dosen merespons Accept/Dispute, dan kalau tidak merespons dianggap apa?

---

## 9b. Kalau dosen chat di luar alur

Dosen tidak akan patuh pada alur. Mereka akan mengeluh, bertanya hal lain, atau menjawab dengan nada kesal. Bagian ini menentukan apa yang bot lakukan saat itu terjadi, karena salah menangani hal ini bisa membuat satu fakultas berhenti memakai bot.

Contoh nyata: *"ah ini jadwalnya jelek saya gabisa, ngapain sih pakai bot segala"*.

### Tiga aturan

**1. Cari maksudnya di dalam keluhan.** Kalimat di atas mengandung **"saya gabisa"**, dan itu dispute betulan. Kalau bot menjawab "maaf, saya belum memahami maksud pesan tersebut", bot membuang satu-satunya informasi yang penting, dan dosennya makin yakin bot ini tidak berguna. Kekesalan itu bungkusnya, bukan isinya. Buka dulu bungkusnya.

**2. Bot tidak boleh berdebat atau membela diri.** Bot tidak menjelaskan kenapa dia ada, tidak membela jadwalnya, tidak balas berargumen. Bot yang membantah dosen senior itu masalah sosial, sekalipun bot-nya benar. Cukup: minta maaf sekali, kerjakan maksudnya, tawarkan jalur ke admin.

**3. Bot tidak boleh mengaku sudah melakukan sesuatu.** Ini yang paling berbahaya. Bot boleh menyusun kalimat sendiri untuk basa-basi dan empati, tapi **setiap kalimat yang menyatakan kondisi sistem** ("sudah saya ubah", "jadwal Bapak sudah diganti", "sudah saya teruskan") wajib datang dari template yang diisi data asli dari API, bukan dari model. Model yang menenangkan dosen dengan mengarang tindakan yang tidak terjadi akan menghasilkan sidang yang tidak dihadiri siapa-siapa, dan kesalahannya baru ketahuan di hari H.

### Jawaban untuk contoh di atas

> "Mohon maaf atas ketidaknyamanannya, Pak/Bu {nama}. Saya catat Bapak/Ibu berhalangan untuk jadwal **{tanggal}, Sesi {sesi}**.
> Agar bisa dicarikan pengganti, boleh saya tahu kapan Bapak/Ibu bisa?
> Bila lebih nyaman disampaikan langsung, Bapak/Ibu juga dapat menghubungi {nama_admin}."

Setelah itu dosennya masuk ke percakapan dispute biasa di bagian 9. Jadi tidak ada mesin baru yang dibangun untuk ini.

Kalau pesannya keluhan murni tanpa maksud yang bisa dikerjakan, bot minta maaf, bilang masukannya diteruskan ke admin, lalu **benar-benar meneruskannya ke admin** lengkap dengan kalimat asli dosennya. Keluhan diarahkan ke manusia, bukan ditelan bot.

**[TANYA-19]** Apakah deteksi keluhan pakai aturan, pakai model, atau tidak usah dulu di rilis pertama. Menganggap semua pesan tak dikenali sebagai "tidak jelas" itu masih masuk akal untuk M5, karena kerugian gagal mendeteksi keluhan lebih kecil daripada kerugian model mengarang di depan dosen.

Kalimat lengkapnya ada di `docs/MESSAGE_CORPUS.md` bagian 8.

---

## 9c. Percakapan bebas admin dengan bot

> **Status: rancangan awal, banyak yang masih terbuka.** Bagian ini sengaja ditulis lebih longgar dari bagian lain karena kita belum bertanya ke Bu Mita. Jangan dibangun dulu sebelum TANYA-20 dijawab.

Bagian 9b membatasi apa yang boleh dikatakan bot ke dosen. Bagian ini kebalikannya: di sinilah bot boleh paling pintar.

**Kenapa dibedakan.** Ukurannya bukan "seberapa canggih modelnya", tapi "kalau salah, siapa yang tahu dan kapan". Salah menjawab dosen itu senyap dan baru ketahuan di hari sidang. Salah menjawab admin itu ketahuan seketika, karena admin melihat sheet-nya sendiri dan dia yang approve semuanya sebelum apa pun sampai ke dosen. Kesalahan yang murah dan langsung ketahuan itu tempat yang tepat untuk membiarkan LLM bekerja.

### Yang kira-kira ditanyakan admin

Membaca (aman, jawaban langsung dari database):

- "siapa yang belum jawab ketersediaan?"
- "sidang si {nama mahasiswa} kapan?"
- "dosen {kode} dapat berapa sidang?"
- "mana saja yang masih dispute?"
- "ruang mana yang masih kosong hari Rabu?"

Memerintah (menulis, perlu penanganan lebih hati-hati):

- "blast ketersediaan sekarang"
- "jadwalin"
- "tukar penguji 2 punya {mahasiswa}"
- "pindahin sidang {mahasiswa} ke Rabu sesi 2"
- "ekspor SIPETA"

### Satu aturan yang sudah pasti

**Perintah dari chat tetap lewat solver dan checker, tidak pernah menulis langsung ke jadwal.** Admin bilang "pindahin ke Rabu sesi 2", bot tidak boleh langsung mengubah baris itu. Pemindahan manual bisa membuat bentrok dosen atau ruang yang tidak kelihatan oleh admin. Jadi urutannya: perintah dipahami, dijalankan sebagai batasan tambahan di solver, hasilnya dicek, baru ditawarkan ke admin.

Kalau permintaannya membuat jadwal jadi tidak mungkin, bot bilang apa yang bentrok, bukan sekadar menolak.

### Yang masih terbuka

**[TANYA-20] Seberapa banyak yang Bu Mita mau lakukan lewat chat?** Ini pertanyaan untuk Bu Mita, bukan untuk kita. Dia sudah bertahun-tahun bekerja di spreadsheet, dan bisa jadi untuk mengedit dia lebih suka tetap di sheet dan hanya memakai chat untuk bertanya. Kalau begitu, separuh daftar "memerintah" di atas tidak perlu dibangun sama sekali. Jangan ditebak, tanyakan.

**~~[TANYA-21]~~ DIJAWAB 4 Agustus, dan penandaannya terpasang 5 Agustus.** Perlu
konfirmasi setiap kali, dan perubahannya harus **ditandai**. Alasan beliau bukan
kerapian: satu sidang yang berpindah mengubah pemesanan ruangan, pesanan konsumsi, dan
honorarium empat dosen sekaligus (44:55, 45:06).

Bentuknya sekarang:

- Sidang yang **sudah pernah dikirim ke dosen** lalu berubah menyimpan keadaan lamanya:
  tanggal, sesi, ruang, penguji, dan versi keberapa.
- Setelah susun ulang, admin dapat **daftar barisnya satu per satu**, dari dan ke, bukan
  cuma jumlahnya. Itu daftar yang dibawa ke urusan ruangan, konsumsi, dan honorarium.
- Dosen yang menerima jadwal barunya melihat **"BERUBAH dari ..."** beserta jadwal
  lamanya. Dosen yang sudah menaruh waktu lama di kalendernya tidak punya cara lain untuk
  tahu, dan tanpa itu ia menahan slot yang salah lalu datang di slot yang salah.

Yang **tidak** ditandai: sidang yang keluar sama persis, dan draf yang bergeser sebelum
dilihat siapa pun. Draf yang bergeser belum mengubah apa pun di dunia nyata, dan menandai
semuanya akan mengubur segelintir perubahan yang benar-benar penting di antara ratusan
yang tidak.

**[TANYA-22] Bot boleh lapor duluan tanpa diminta?** Misalnya "Bu, 3 dosen belum jawab, besok batas waktunya". Berguna, tapi kalau kekerapan salah bisa berubah jadi gangguan.

Kalimat-kalimatnya belum ditulis, menunggu ketiga jawaban di atas.

---

## 10. Tahap 7: Ekspor SIPETA — SUDAH DIBANGUN (5 Agustus)

Formatnya `Template_Jadwal_Sidang.xlsx`, sebelas kolom, dan tab `publish-s1if` milik admin
memakai sebelas kolom yang sama plus dua kolom kerja. Kecocokan itu yang meyakinkan bahwa
formatnya tidak kami karang.

| Kolom | Isi kami |
|---|---|
| NIM, Nama, Judul | dari data mahasiswa |
| Pembimbing 1 dan 2, Penguji 1 dan 2 | **nama lengkap, bukan kode.** Berkas ini keluar dari tangan kami dan dibaca orang yang tidak hafal kode tiga huruf |
| Tanggal Sidang | `3 Agustus 2026`, bentuk yang dipakai contoh di templatnya |
| Waktu Sidang | `08.00 - 09.30`. Sidang Capstone memakai jendela gabungan `08.00 - 11.30` (C13) |
| Ruang Sidang | dari jadwal |
| Skema | **satu-satunya kolom yang belum pasti.** Lihat di bawah |

**Menolak jalan kalau masih ada sidang yang belum diterima dosennya**, dan menyebut berapa
serta statusnya apa. Berkas ini dibaca sebagai jadwal yang sudah pasti, dan yang belum
diterima masih bisa berubah. Ada jalan paksa, tapi hasilnya menyebutkan sendiri apa yang
ikut keluar dalam keadaan belum beres.

**Arti `final` di sini sempit, dan bot mengatakannya.** Tidak ada API ke SIPETA dan memang
tidak direncanakan (45:06), jadi final cuma berarti **berkasnya sudah jadi**, bukan SIPETA
sudah menerimanya. Unggahannya tetap dikerjakan admin, dan hanya admin yang tahu itu
selesai. Ini juga jawaban atas pertanyaan lama "status final tidak pernah disetel siapa
pun": yang menyetelnya adalah ekspor ini.

**Kolom Skema — TERJAWAB 10 Agustus (Iqbal).** Pertanyaannya ditutup, dan jawabannya
melegakan: **Skema tidak berpengaruh sama sekali ke penjadwalan.** Ia cuma penanda dari
mana kelengkapan berkas mahasiswa itu datang, dan ada tiga kemungkinan isinya:

| Isi | Artinya |
|---|---|
| dari SIPETA | berkasnya lengkap lewat jalur normal |
| dari form | biasanya karena telat, jadi didata lewat formulir |
| HMS | habis masa studi |

Jadi kolom ini **keterangan administratif, bukan masukan solver**. Tidak ada satu pun
aturan C1–C18 yang membacanya, dan tidak perlu ada. Dugaan lama di dokumen ini bahwa
kolomnya "berarti dua hal dan membingungkan" ternyata salah alamat: campuran
`TERJADWAL`/`REGULER` yang kami lihat memang bukan satu hal, tapi itu tidak pernah jadi
soal karena tidak ada yang memakainya untuk memutuskan apa pun.

**Yang perlu dikerjakan sekarang berbeda dari yang dikira.** Bukan bertanya, tapi
menyediakan tempatnya: sumber Skema adalah **tab PENGUJI yang diisi admin**, dan tab itu
sekarang **belum punya kolom Skema**. Sampai kolomnya ada, ekspor SIPETA menebak
`REGULER` untuk semua orang.

---

## 11. State machine satu entri jadwal

```mermaid
stateDiagram-v2
    [*] --> DISUSUN: data lengkap + ketersediaan masuk
    DISUSUN --> MENUNGGU_APPROVAL: bot tulis ke sheet + lapor admin
    MENUNGGU_APPROVAL --> DISUSUN: admin ubah (chat / edit sheet)
    MENUNGGU_APPROVAL --> DIBLAST: admin approve
    DIBLAST --> ACCEPTED: dosen Accept
    DIBLAST --> TANYA_KENDALA: dosen Ada kendala / minta reschedule
    TANYA_KENDALA --> TUNGGU_JAWABAN: bot tanya alasan + kapan bisa
    TUNGGU_JAWABAN --> KONFIRMASI_URAIAN: dosen jawab, bot uraikan
    KONFIRMASI_URAIAN --> TUNGGU_JAWABAN: dosen bilang uraian salah
    KONFIRMASI_URAIAN --> DISUSUN_ULANG: dosen konfirmasi benar
    DISUSUN_ULANG --> MENUNGGU_APPROVAL: solver dapat pengganti
    DISUSUN_ULANG --> BUNTU: tidak ada slot yang memenuhi
    BUNTU --> MENUNGGU_APPROVAL: admin putuskan manual
    ACCEPTED --> FINAL: semua pihak accept
    FINAL --> [*]: ekspor SIPETA + .ics terkirim
```

Tiga state di tengah (`TANYA_KENDALA`, `TUNGGU_JAWABAN`, `KONFIRMASI_URAIAN`) itu percakapan yang dijelaskan di bagian 9. Sebelumnya bagian ini langsung melompat dari dispute ke penjadwalan ulang, padahal di situlah bot mengumpulkan informasi yang membuat penjadwalan ulang punya peluang berhasil.

---

## 12. Yang tetap terpakai dari kerjaan lama

Supaya jelas tidak semua mulai dari nol:

| Aset lama | Dipakai untuk apa di sistem baru |
|---|---|
| NLU rule-based + qwen3:4b + eval harness | Membaca jawaban ketersediaan dosen yang formatnya bebas ("Senin full tidak bisa...") |
| `telegram_links` (tautan kode dosen ↔ akun Telegram) | Pendekatan B blast: dosen Start bot + kirim kode dosen |
| Hermes Agent (gateway Telegram, cron, sheet, sudah teruji spike) | Bot utamanya |
| Tabel `sessions`, `rooms`, `dosen`, `audit_log` | Masih relevan langsung |
| CP-SAT / kontrak solver | Cadangan resmi kalau Hermes tidak sanggup menjadwalkan **[TANYA-1]** |
| Data: `Dosen FIF 2025.xlsx`, file 2526-1, file plotting Ganjil 2425, form kesediaan | Sumber data inti sistem baru |

Yang GUGUR dari rencana lama: web dashboard React, form crab.fit, OAuth kalender dosen, baca kalender dosen, GPU VM 24 GB.

---

## 13. Kamus istilah

| Istilah | Arti |
|---|---|
| JAD / JFA | Jabatan Akademik Dosen. Nilai yang benar-benar ada di file: **NJAD** (belum punya jabatan), **Asisten Ahli** (AA), **Lektor**, **Lektor Kepala**, **Guru Besar**. Catatan: notulen rapat menulis "NJFA", tapi di file tertulis **NJAD**, dan tidak ada satu pun sel bernilai "NJFA" |
| SKTA | Berkas/daftar mahasiswa yang mengurus sidang TA, memuat calon penguji per mahasiswa |
| SIPETA | Web fakultas untuk mengurus TA. Tujuan ekspor akhir |
| Database SDM | Data kepegawaian dosen: status aktif / sedang sekolah / dll |
| KK | Kelompok Keahlian: CITI, DSIS, SEAL |
| Skema | Reguler (normal), Terjadwal (berkas belum komplit), Terjadwal Khusus (HMS) |
| Blast | Kirim pesan massal ke banyak dosen sekaligus lewat Telegram |
| Dispute | Sanggahan dosen terhadap jadwal yang sudah diblast |
| Plot / plotting | Penempatan dosen ke slot (tanggal, sesi, ruang) untuk satu sidang |

---

## 13c. PERMINTAAN KHUSUS DAN TITIPAN LoA — sudah dipatuhi solver (C16)

> **Diperbarui 5 Agustus.** Empat pertanyaan di bagian ini sudah dijawab Bu Lathifah,
> jadi aturan **C16**, dan sekarang **terpasang di solver**. Ringkasnya: permintaan
> bersifat **wajib**, tabrakan diselesaikan dengan mengambil yang terakhir, "di akhir"
> berarti dua hari kerja terakhir periode, dan permintaan jam ditangani lewat **C12**.
> Angka-angka di bawah tetap berlaku dan justru makin penting: delapan dari sepuluh dosen
> mengajukan permintaan, dan sekarang semuanya wajib dipenuhi.

Ditulis 3 Agustus setelah admin bertanya apakah fitur ini sudah jalan. Waktu itu
jawabannya setengah: permintaan tertangkap dan sampai ke admin, tapi solver tidak pernah
melihatnya. Bagian di bawah menyimpan alasan kenapa dulu ditahan, karena alasannya tidak
hilang begitu saja, hanya sudah ada jawabannya.

### Yang sudah jalan

Dosen mengetik `khusus` atau `loa` di bot, kalimatnya disimpan apa adanya, diurai jadi
NIM dan tanggal bila bisa, lalu muncul di alat `permintaan_dosen` milik admin. Yang
tidak terurai tetap sampai, karena kalimat aslinya yang jadi catatan resmi.

Permintaan yang tanggalnya terbaca sekarang **mengikat solver**: sidangnya pasti jatuh
di tanggal itu, bukan diusahakan. `tunggu_loa` berarti dua hari kerja terakhir periode.

### Yang masih di tangan admin

Permintaan **penguji tertentu** belum jadi batasan solver. Kode dosennya disimpan sebagai
catatan dan admin yang memutuskan. Ini menunggu [TANYA-39].

### Kenapa ini bukan fitur kecil

Dari 468 baris jawaban formulir periode-periode sebelumnya, **390 berisi permintaan
sungguhan.** Ini bukan kasus pinggiran, ini kebiasaan: sekitar delapan dari sepuluh
dosen mengajukan sesuatu.

Bentuknya, dihitung dari 390 permintaan itu:

| Bentuk | Berapa |
|---|---|
| Menyebut nama atau NIM mahasiswa tertentu | 349 (89%) |
| Minta tanggal tertentu | 200 (51%) |
| Minta jam tertentu | 70 (18%) |
| Menyebut LoA atau jurnal | 35 (9%) |
| Minta hybrid atau online | 4 (1%) |

Contoh apa adanya:

```
AHMAD FAUZAN DUMMY request diplot tanggal 8 Agustus (menunggu LoA)
1301229001 - Kania Dummy Putri diplot tanggal 30 Januari 2024
1301229002 - MUHAMMAD DUMMY PERTAMA, 19 atau 26 Januari 2024, jam 13.30 WIB
Lukman Dummy: tgl 22 hybrid
```

### Tiga keberatan yang dulu menahannya, dan jawabannya sekarang

Ketiganya ditulis 3 Agustus sebagai alasan menahan. Tidak satu pun terbantah; yang
berubah adalah semuanya sudah ada jalan keluarnya.

**"Uraiannya bisa meleset."** Masih benar. Yang menahannya bukan admin, tapi dosennya
sendiri: begitu permintaan masuk, bot langsung memantulkan balik apa yang dikenalinya,
NIM beserta nama mahasiswa yang dibaca dari data sheet dan tanggal yang terbaca. Yang
menulis kalimatnya adalah orang yang paling tahu apakah uraiannya benar. Bila lolos juga,
admin masih bisa menolak permintaan itu lewat `permintaan_dosen`.

**"Delapan dari sepuluh dosen mengajukan, solver akan menyerah."** Betul, dan Bu Lathifah
menerima konsekuensinya (19:27). Yang tidak boleh terjadi adalah solver menyerah **tanpa
menyebut sebabnya**. Karena itu permintaan yang mustahil disebut sebelum solver jalan:
tanggalnya di luar periode, atau pembimbingnya justru menutup tanggal itu. Keduanya
menyebut NIM dan kode dosennya.

**"Permintaan bisa saling bertabrakan."** Dua pembimbing meminta hari yang sama untuk
mahasiswa berbeda dengan penguji yang sama tetap tertangani: C10 melarang satu dosen ada
di dua sidang pada slot yang sama, jadi solver menggeser sesinya, persis yang Bu Lathifah
sebut di 53:34. Yang tidak bisa digeser akan keluar sebagai jadwal gagal disusun, dan di
situ admin yang memutuskan permintaan mana yang dikalahkan.

Untuk **satu mahasiswa** dengan lebih dari satu permintaan, yang terbaru menang. Tidak
ada yang perlu dihapus, jadi dosen yang meralat ucapannya cukup mengirim ralatnya.

Lihat [TANYA-33] sampai [TANYA-36].

## 13d. HASIL MEET DENGAN BU LATHIFAH — 4 AGUSTUS 2026

Demo sistem yang berjalan, lalu 20 pertanyaan terbuka dijawab sekaligus. Bagian ini
mencatat yang tidak masuk ke tabel aturan maupun tabel pertanyaan, karena bukan aturan
penjadwalan tapi tetap mengubah rencana.

> **Cara membaca transkrip meet ini.** Bu Lathifah menghadiri meet sambil bertugas
> sebagai admin di LAAK, jadi sebagian ucapannya ditujukan kepada orang lain di
> ruangannya, bukan kepada kami. Potongan yang menyebut validasi, warna oranye, jumlah
> SKS, yudisium, keuangan, dan pengaturan halaman adalah percakapan sampingan itu, dan
> **tidak boleh dijadikan dasar apa pun**.
>
> Ini sempat terjadi: pembahasan soal status validasi sudah masuk dokumen ini sebagai
> pertanyaan terbuka, lalu dicabut setelah Iqbal menjelaskan konteksnya. Percakapan
> sampingan itu juga menjelaskan kenapa satu pertanyaan kami tidak pernah terjawab —
> pertanyaan soal siapa yang berhak menyetujui jadwal (25:20) jatuh tepat di tengah
> beliau menjelaskan pengaturan halaman kepada orang lain.

### Yang mengubah tenggat

Bu Lathifah mengharapkan sistem ini **dipakai pada periode sidang berikutnya**, bukan
berhenti sebagai prototipe:

> **Bu Lathifah (5:05):** "Nah ini bisa dipakai pas penjadwalan sidang besok ya."
> **Iqbal:** "Kalau kalah cepat ya bu..."
> **Bu Lathifah (5:13):** "Harus bisa deh harus bisa."

### Yang mengubah bentuk sistem

**Tidak ada API ke SIPETA, dan memang tidak direncanakan** (45:06). Ekspor selamanya
berupa berkas yang diunggah admin. Artinya alur berakhir di berkas, dan status `final`
kita bergantung pada langkah manual yang tidak bisa kita amati.

**Blast jadwal kembali menjadi satu pesan rekap** berisi daftar bernomor dengan tombol
per sidang (46:53 sampai 47:50), supaya tidak terlihat menyepam dosen. Ini membalik
keputusan 31 Juli yang memilih satu pesan per sidang, dan kodenya sudah terlanjur dibuat
per pesan.

**Perubahan jadwal harus ditandai**, dan beliau meminta itu dua kali (13:43, 45:06).
Alasannya bukan kerapian: satu perubahan berdampak ke ruangan, snack sidang, dan
honorarium penguji serta pembimbing.

### Masalah data yang ditemukan saat meet

**Kode dosen berbeda antar berkas** (34:26). Terlihat langsung di layar. Kode yang tidak
cocok membuat baris mahasiswa ditolak importir tanpa sebab yang bisa dibaca admin. Lihat
[TANYA-40].

**Data dosen tersebar di beberapa berkas**, dan beliau meminta kita menyatukannya lebih
dulu, baru meminta yang bolong (36:37). Jumlah resminya **183 dosen** (35:10).

**Status kepegawaian tidak bisa diberikan langsung.** Beliau punya datanya tapi harus
lewat jalur resmi Pak Rifki ke SDM supaya legal (35:44, 36:57). Aturan C8 bergantung
pada data ini.

**Kolom Dosen Wali kosong atau berisi nol** di berkas SK TA, dan beliau bilang biarkan
saja (41:54 sampai 42:16).

### NLU: beliau melihat sendiri kesalahannya

Saat demo, Bu Lathifah menunjuk satu jawaban yang salah dibaca (5:41):

> "Ya tidak bisa diplot tanggalnya, maksudnya tidak bisa tidak bisa, tapi emang dosennya
> bisa-bisa."

Itu **kesalahan polaritas**, kegagalan paling berbahaya di seluruh sistem ini, dan
terjadi di depan orang yang akan memakainya. Beliau juga meminta parser diuji dengan
**data ketersediaan asli** miliknya, karena "biasanya enggak semua dosen ngasih bahasa
baku" (2:01).

### Yang beliau tekankan dan bukan soal teknis

Dua kali beliau menanyakan **siapa yang merawat sistem ini setelah KP selesai**
(54:42, 55:03):

> "Kalian jangan membuat aplikasi yang tidak ada operasionalnya, itu malah bikin ribet."

Yang beliau maksud bukan sekadar nama di dokumen, melainkan orang yang benar-benar siap
dihubungi, seperti pada SIPETA yang Pak Isman masih stand by bila ada kendala (55:13).
Diminta ditanyakan ke Pak Rifki.

Beliau juga akan **mengundang admin prodi lain** untuk demo berikutnya begitu semuanya
beres (33:54), dan menyebut masih akan ada penyesuaian ruangan serta keluaran lewat
Excel.

### Daftar ruang dan jam yang beliau kirim

17 ruang: TULT 0501, 0502, 0503, 0504, 0603, 1507, 1605 A, 1605 B, 1701, 1702, 1704,
1705, 1708, 1709, 1711, 1713, 1714. Semua setara, dimasukkan admin sendiri.

24 pilihan jam mulai, dipakai untuk permintaan pembimbing, aturannya di C12.

## 14. DAFTAR PERTANYAAN TERBUKA (dilengkapi berkala)

**Catatan 4 Agustus: 20 pertanyaan terjawab sekaligus** dalam meet dengan Bu Lathifah,
dan lima pertanyaan baru lahir dari jawabannya. Ringkasan yang tidak masuk tabel ada di
bagian 13d.

**Catatan 3 Agustus: koordinasi berpindah ke Bu Lathifah.** Bu Mita menyampaikan bahwa
pertanyaan penjadwalan sidang selanjutnya dialamatkan ke beliau, dan kolom "Ditanyakan
ke" sudah disesuaikan.

Dua hal sengaja tidak ikut diubah. Baris yang sudah terjawab tetap menulis nama orang
yang benar-benar ditanya waktu itu, karena catatan yang ditulis ulang berhenti menjadi
catatan. Dan Pak Rifki tetap tercantum di tempat beliau memang pihaknya, yaitu keputusan
tingkat fakultas dan hal-hal di luar kewenangan koordinator penjadwalan.


Dipecah dua 22 Agustus. Enam puluh baris dengan sel sepanjang paragraf tidak terbaca
sebagai tabel, dan yang paling menderita justru bagian yang paling sering dibuka, yaitu
pertanyaan yang masih terbuka. Isinya tidak diubah satu huruf pun, cuma dipindah.

### 14a. Masih terbuka, 17 pertanyaan

#### TANYA-9 · Constraint lain yang belum tercatat

**Ditanyakan ke:** Bu Lathifah

**SEBAGIAN 4 Agu.** Ditanya langsung dan beliau menjawab tidak ada yang terlewat (33:47),
tapi tiga aturan justru muncul belakangan di percakapan yang sama dan kini jadi C16, C17,
C18. Tetap dibiarkan terbuka: pertanyaan terbuka semacam ini tidak pernah menghasilkan apa
pun, yang menghasilkan adalah menunjukkan kasus konkret

#### TANYA-13 · Daftar lengkap kasus dispute

**Ditanyakan ke:** Bu Lathifah

**SEBAGIAN 4 Agu.** Yang disebut: **Penguji 2 tidak bisa**, dan **pergantian penguji** di
mana dosennya boleh mencari sendiri penggantinya, misalnya "Pak Rifki tidak bisa, minta
tolong ke Pak Gama" (39:07, 39:30). Ditambah dua dari Bu Mita 3 Agustus: agenda dadakan dan
agenda terlewat. Beliau setuju sisanya dilengkapi sambil jalan (39:45)

#### TANYA-19 · Deteksi keluhan dosen: pakai aturan, pakai model, atau tidak usah dulu di...

**Ditanyakan ke:** Tim (keputusan teknis)

Deteksi keluhan dosen: pakai aturan, pakai model, atau tidak usah dulu di rilis pertama?

**Status.** Baru, lihat bagian 9b

#### TANYA-20 · Seberapa banyak yang admin kerjakan lewat chat

**Ditanyakan ke:** Bu Lathifah

**SEBAGIAN 4 Agu.** Yang pasti: **lima admin prodi** akan memakai bot (44:12). Batas mana
yang lewat chat dan mana yang tetap di sheet belum ditanyakan

#### TANYA-39 · Data topik keahlian dosen ada di mana SEBAGIAN TERJAWAB SENDIRI 5 Agu

**Ditanyakan ke:** Bu Lathifah / SDM

**KOREKSI:** dokumen ini sebelumnya menyatakan data topik belum kita punya sama sekali.
**Tidak benar.** Ada di `Data Sipprop.xlsx` untuk **112 dosen**, lengkap dengan deskripsi
dan kontak, dan pengurainya sudah ada di `app/sipprop_import.py`. Yang tidak ada adalah
tempat menyimpannya: tabel `topik_proposal` yang dituju berkas itu hilang saat pivot v4.0.
Jadi C17 opsi 2 dan C18 langkah kedua terhalang **satu tabel**, bukan terhalang data. Yang
masih perlu ditanyakan ke beliau: 112 dari 183 dosen, sisanya dari mana, dan apakah SiPProp
memang sumber resminya

#### TANYA-40 · Kode dosen berbeda antar berkas

**Ditanyakan ke:** Pak Rifki → SDM

**SEDANG DIPROSES 4 Agu.** Diminta lewat Pak Rifki ke SDM supaya legal (meet 35:44).
Hasilnya berupa data dosen lengkap, dan **tiap periode bisa diperbarui lewat spreadsheet**.
Sampai itu datang, impor data asli masih berisiko menolak baris karena kode yang tidak
cocok. **DIPERSEMPIT 12 Agu:** ditelusuri ulang, data SDM ternyata **tidak dibutuhkan**
untuk apa pun. Yang sistem pakai cuma tiga kolom (JFA untuk C3, KK untuk C2, email untuk OTP
dan tautan masuk), dan ketiganya diisi admin lewat sheet, bukan datang dari SDM. Yang
benar-benar perlu diminta jauh lebih kecil dan bisa dijawab hari itu juga: **75 dosen
bolong** di salah satu dari ketiga kolom itu di sheet Bu Lathifah sendiri, daftarnya sudah
jadi di `kekurangan_dosen.csv` **DIPERSEMPIT LAGI 19 Agu:** kekhawatiran bahwa SIPROP kurang
lengkap ternyata salah sasaran, karena SIPROP memang bukan sumbernya (lihat C21). Yang
tersisa cuma satu dan tetap nyata: **data pegawai tidak punya kode dosen** (*"enggak ada,
enggak ada kode dosen"*, 12:14), sementara 75 baris bolong itu masih bolong **HAMPIR
TERTUTUP 19 Agustus malam.** Data SDM sungguhan datang: `Data Pegawai FIF per 19 Agustus
2026.xlsx`, 190 dosen. **JFA nol bolong**, email 7 kosong, kode 7 kosong. Dan sebab kode
kosong itu sekarang diketahui, dipastikan Iqbal ke sumbernya: **mereka memang dosen baru
atau belum dapat kode**, bukan data yang salah atau hilang. Jadi 75 baris bolong yang lama
sudah terjawab; yang tersisa cuma 7 baris yang memang belum punya kode di dunia nyata.
Ditutup penuh sesudah impornya benar-benar jalan **Akibatnya R4 batal:** permintaan Pak
Rifki membuat agent pengambil JFA dari PDDIKTI (50:09) ada semata-mata untuk menutup kolom
yang bolong ini, dan kolomnya sekarang penuh. Beliau menawarkannya ke Arya, jadi Arya perlu
diberi tahu sebelum mulai.

#### TANYA-45 · Sesudah web rapat struktural digabung, bot Telegram ini untuk apa saja

**Ditanyakan ke:** Pak Rifki dan Hafid

Hafid sedang membangun web pengumpulan kehadiran gaya crab.fit untuk rapat struktural, dan
rencananya digabung ke bot yang sama, jadi satu bot melayani DUA hal: sidang dan rapat
struktural. Yang belum ditanyakan: apakah dosen memakai Telegram hanya untuk **memberi
ketersediaan**, sementara sisanya lewat web, atau bot juga mengabari hasil, menerima
keberatan, dan mengirim undangan kalender seperti di alur sidang? Batas itu menentukan
apakah `dosen_bot` tumbuh jadi dua alur di satu percakapan, atau tetap satu alur dengan web
sebagai pintu kedua

**BELUM DITANYAKAN, dicatat 13 Agustus.** Iqbal menyebutnya sendiri saat pekerjaannya
diserahkan. Belum memblokir apa pun, tapi menentukan bentuk `dosen_bot` sesudah
penggabungan, dan menjawabnya SESUDAH kodenya digabung jauh lebih mahal daripada sebelum
**DIPERBARUI 22 Agustus sesudah cabang `website-sita` diperiksa langsung, dan satu anggapan
di sini ternyata salah.** `LANGKAH-BERIKUTNYA.md` sempat menulis bahwa Hafid akan memakai
NLU kita dengan kata kunci berbeda, seolah TANYA ini sudah terjawab. **Tidak.** Cabang itu
punya backend FastAPI penuh sendiri dengan `users`, `meetings`, dan `availability_rules`,
dan tidak menyentuh NLU kita sama sekali. Kedua cabang bahkan **tidak punya satu pun leluhur
bersama** di git. TANYA ini tetap terbuka dan dipertajam oleh **TANYA-59**. Sementara itu
diputuskan 22 Agustus bahwa keduanya jalan sebagai **dua aplikasi terpisah yang berbagi
login saja**, jadi TANYA ini tidak menahan pekerjaan mana pun

#### TANYA-49 · Jadwal antar prodi diselaraskan bagaimana sesudah masing-masing prodi jadi

**Ditanyakan ke:** Pak Rifki

Muncul 19 Agustus dan Bu Lathifah sendiri menolak menjawabnya: *"nah maunya itu, itu lebih
rumit, makanya ini perlu diskusi ke Pak Rifki lagi"* (21:32). Yang beliau gambarkan sebagai
praktik sekarang: sesudah semua prodi punya jadwal, mereka menggeser jam **10 sampai 30
menit** supaya tidak bentrok, dikerjakan **manual di Excel** karena sheet-nya online dan
saling terlihat. Begitu semuanya diunduh, *"kami balik lagi ke manual"* (20:19). Jadi
pertanyaannya bukan apakah perlu, melainkan apakah v1 memfasilitasinya atau membiarkannya
manual

**BELUM DITANYAKAN.** Beliau sendiri mengarahkan supaya v1 tidak memaksakannya: *"yang
penting jalan saja dulu, nanti kalau ada perbaikan versioning aja"* (21:42), dan *"daripada
jadi tapi error, mending jadi tapi ada pembatasan"* (22:26). Rekomendasi kami: **tulis
sebagai batasan masalah v1**, jangan dibangun **DIJAWAB SEBAGIAN 19 Agu sore, dan beliau
sendiri minta dipastikan.** Pak Rifki: semua prodi memakai musim sidang, slot, dan tenggat
yang SAMA, jadi blast dan batas pengumpulan jawaban berjalan **serentak**: *"betul serentak
... seingat saya semua prodi tuh sama ininya, jadi ngeblast-nya bareng-bareng, deadline
ngumpulin jawabnya itu yang bareng"* (6:19). Kalau ini benar, penyelarasan antar prodi
sebagian besar hilang dengan sendirinya, karena tidak ada prodi yang menjadwal di atas
jadwal prodi lain yang sudah jadi. **Tapi beliau memagari sendiri jawabannya** dengan *"saya
ingat saya ya"*, *"seingat saya"*, dan *"sambil ditanya ya"*, jadi ini belum boleh dipakai
sebagai dasar membangun. C19 menutup sisanya dari arah lain: geser di bawah 30 menit tidak
dilakukan sama sekali

#### TANYA-50 · Kapan tepatnya .ics dianggap final, dan siapa yang menekan tombolnya

**Ditanyakan ke:** Bu Lathifah, di demo berikutnya

Turunan langsung TANYA-12 yang baru saja tertutup. Beliau minta .ics keluar di akhir periode
disertai **validasi "ini sudah fix atau belum"**, tapi tidak menyebut siapa yang memvalidasi
maupun apakah itu perbuatan terpisah dari ekspor SIPETA

**BELUM DITANYAKAN.** Kalau jawabannya "sama dengan ekspor SIPETA", ini tidak butuh alat
baru sama sekali: .ics tinggal ikut di langkah ekspor yang sudah ada

#### TANYA-53 · Pemindahan jadwal yang sudah disepakati dosen: auto-ACC atau menunggu admin...

**Ditanyakan ke:** Pak Rifki

**Pemindahan jadwal yang sudah disepakati dosen: auto-ACC atau menunggu admin prodi menekan
setuju?** Pak Rifki menaikkannya sendiri sebagai pilihan yang belum diputuskan: *"nanti
tinggal di ini aja auto ACC gitu kan, mau auto ACC mau enggak nih?"* (9:37)

**TERBUKA.** Menentukan apakah `pindah_jadwal` menulis langsung atau menaruh permintaan di
antrean persetujuan. Bersinggungan dengan prinsip 5 CLAUDE.md, manusia di tengah lingkaran
sebelum sistem bertindak atas nama dosen

#### TANYA-54 · Catatan audit menulis "hermes" untuk semua admin, jadi tidak bisa menjawab...

**Ditanyakan ke:** Iqbal, dan Pak Rifki bila menyangkut kebijakan

**Catatan audit menulis "hermes" untuk semua admin, jadi tidak bisa menjawab siapa yang
mengubah apa.** Ditemukan 19 Agustus sewaktu menelusuri L5. Ke-25 alat di
`app/mcp_server.py` memanggil dengan `aktor="hermes"`, satu kata mati yang sama untuk semua
orang, dan di seluruh berkas itu tidak ada satu pun `telegram_id`, `user_id`, maupun
`chat_id`. Servernya satu proses stdio yang dipakai bersama semua admin

**TERBUKA, dan sudah berlaku sekarang, bukan nanti.** Kalau ada jadwal berubah dan tidak ada
yang mengaku, kolom `aktor` kita menjawab "hermes" untuk kelima admin. **Tidak menahan L5**,
karena L5 arahnya keluar (bot memberi tahu admin) dan tidak perlu tahu siapa pemanggilnya.
Ini berdiri sendiri sebagai pertanyaan keamanan. Yang perlu diperiksa lebih dulu: apakah
gateway Hermes bisa meneruskan ID Telegram pengirim ke pemanggilan MCP. Kalau tidak bisa,
pilihannya berubah bentuk

#### TANYA-55 · Rapat yang sudah diterima memblokir slot sidang, dan sebaliknya

**Ditanyakan ke:** Pak Rifki

Kedua sistem punya ketersediaan dengan bentuk berbeda: `ketersediaan(periode_id, dosen_kode,
tanggal, sesi, bisa)` di sisi sidang, `availability_rules(weekday, hour)` plus override di
sisi rapat. Sekarang tidak satu pun tahu tentang yang lain, jadi satu dosen bisa punya rapat
dan sidang di jam yang sama tanpa ada yang mencegah

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **ya, keduanya, dan
keras, yang lebih dulu dikonfirmasi yang menang.** Implementasinya tidak menyatukan tabel,
cukup satu fungsi `sibuk(dosen, tanggal, sesi)` yang dibaca dua sisi, dan laporan sebab
solver menyebut "rapat" beserta nama dosennya bila itu yang membuat periode mustahil.
**Menganggur selama keputusan dua aplikasi terpisah berlaku**, dan itu berarti bentrok rapat
lawan sidang memang mungkin terjadi sampai TANYA ini dijawab

#### TANYA-56 · Profil ketersediaan mingguan di web otomatis jadi jawaban ketersediaan sidang

**Ditanyakan ke:** Pak Rifki

Di web dosen mengisi sekali dan berlaku terus. Di sidang, ketersediaan baru sah sesudah
`dikonfirmasi_at` terisi, dan bawaannya tidak bisa. Kalau profil web dipakai langsung, dosen
terjadwal berdasarkan kalimat yang ditulisnya berbulan-bulan sebelumnya

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **tidak otomatis, profil
dipakai sebagai isian awal yang dosen konfirmasi.** `dikonfirmasi_at` tetap wajib dan
`sumber` mendapat nilai baru `profil_web` supaya bisa ditelusuri. Alasannya prinsip 5,
manusia di tengah lingkaran: profil lama tidak bisa memberi persetujuan untuk sidang bulan
Desember

#### TANYA-57 · Siapa boleh membuat rapat, dan mengundang siapa

**Ditanyakan ke:** Pak Rifki

Di sidang, admin prodi yang menggerakkan semuanya. Di web, setiap dosen bisa membuat meeting
dan memilih peserta. Digabung dengan TANYA-55, itu berarti siapa pun bisa memblokir kalender
siapa pun cukup dengan mengirim undangan

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **setiap dosen boleh
membuat dan mengundang sesama dosen, tapi undangan yang belum diterima tidak memblokir apa
pun.** Hanya peserta ber-status `accepted` yang masuk hitungan, dan model responsnya sudah
ada di sisi web, jadi nol tabel baru

#### TANYA-58 · Peserta rapat selalu dosen FIF, atau bisa dari luar

**Ditanyakan ke:** Pak Rifki

Rapat struktural sering melibatkan tendik, dekanat, atau fakultas lain. Tabel `dosen` berisi
184 dosen FIF saja, dan seluruh alur Telegram bergantung pada `dosen.telegram_id`

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **v1 hanya orang yang ada
di tabel `dosen`.** Peserta luar dicatat sebagai teks di agenda, tanpa akun, tanpa
notifikasi, dan tidak ikut dihitung bentrok. Kalau ternyata peserta luar sering, itu konsep
pengguna baru yang lebih baik dibangun sadar di v2 daripada ditambal

#### TANYA-59 · Satu bot Telegram atau dua sesudah web digabung

**Ditanyakan ke:** Pak Rifki dan Hafid

Mempertajam TANYA-45. Kalau web punya dua bagian, muncul dugaan botnya juga harus punya dua
mode

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **satu bot, dan bot tidak
punya menu mode sama sekali.** Undangan rapat dan undangan sidang sudah menjelaskan dirinya
sendiri di isi pesannya, jadi dosen tidak pernah perlu memilih. `dosen_bot.py` bercabang
berdasarkan jenis pesan, bukan berdasarkan mode yang dipilih orang. Ini yang membuat
pekerjaannya jauh lebih kecil dari yang terlihat, dan dosen tidak perlu menyimpan dua kontak

#### TANYA-60 · Admin prodi punya wewenang apa di sisi rapat

**Ditanyakan ke:** Pak Rifki

TANYA-41 sudah memutuskan admin ketat per prodi. Kalau admin juga mengurus rapat, pemisahan
itu bocor, karena rapat struktural melintasi prodi

**BELUM DITANYAKAN, dicatat 22 Agustus.** Jawaban yang kami pilih: **admin prodi tidak
mengurus rapat sama sekali.** Admin hanya melihat rapat sebagai sebab bentrok saat menyusun
jadwal, lengkap dengan nama dosen dan jamnya, dan tidak bisa mengubah atau membatalkannya.
Kalau perlu digeser, admin menghubungi dosennya, dan itu memang percakapan antar manusia

### 14b. Sudah terjawab, 43 pertanyaan

Riwayat, bukan pekerjaan. Tetap berbentuk tabel karena gunanya cuma dicari lalu dibaca
satu baris.

| # | Pertanyaan | Ditanyakan ke | Status |
|---|---|---|---|
| ~~TANYA-1~~ | ~~Hermes sanggup menjadwalkan sendiri atau perlu solver?~~ | Tim (uji teknis) | ✅ **SELESAI 27 Jul: Hermes TIDAK LULUS, pakai solver CP-SAT.** Bukti: `hermes-test/LAPORAN-AKHIR.md` |
| ~~TANYA-2~~ | ~~Contoh format ekspor SIPETA~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Template_Jadwal_Sidang.xlsx**, dikirim Bu Lathifah lewat chat. Ekspor selamanya berupa berkas, TIDAK ada rencana API ke SIPETA (meet 4 Agu 45:06), jadi alurnya berakhir di berkas yang diunggah admin |
| ~~TANYA-3~~ | ~~Data masukan lain yang "dll" di rapat~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** masukannya hanya **SK TA, daftar ruangan, dan data dosen** (meet 1:19). Ditambah dua daftar yang beliau kirim saat meet: 17 ruang dan 24 pilihan jam. Tidak ada berkas lain |
| ~~TANYA-4~~ | ~~Blast pakai userbot atau dosen Start bot dulu?~~ | Bu Lathifah | ✅ **SELESAI 3 Agu: pakai bot saja.** Dosen menekan Start lebih dulu, tidak ada userbot. Konsekuensinya diterima: dosen yang belum pernah menekan Start tidak bisa dihubungi bot sama sekali, dan hanya admin yang dapat menjangkau mereka |
| ~~TANYA-5~~ | ~~Jarak reminder ketersediaan~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Tiga kali: saat publish, tengah deadline, dan akhir.** Kata beliau jangan sampai seperti rentenir. Sisanya ekspor daftar yang belum mengisi lalu di-chat satu per satu (meet 4 Agu 25:43) |
| ~~TANYA-6~~ | ~~Penguji 1 minimal AA atau minimal Lektor?~~ | Bu Lathifah | ✅ **SELESAI 3 Agu: minimal AA (Asisten Ahli).** Sudah sesuai yang dipakai solver, tidak ada perubahan kode |
| ~~TANYA-7~~ | ~~Jam Sesi 3 yang benar~~ | Iqbal | ✅ **SELESAI 31 Jul: ikut Excel asli, 13.00-14.30.** Notulen diabaikan. Sudah sesuai yang dipakai sistem, tidak ada perubahan kode |
| ~~TANYA-8~~ | ~~"Khusus RPL dua sesi" maksudnya apa~~ | Bu Mita | ✅ **SELESAI 3 Agu: TA Capstone pakai 2 sesi digabung.** Sesi 1 = 08.00-11.30, sesi 2 = 13.00-16.30. Sudah terpasang di solver dan pemeriksa |
| ~~TANYA-10~~ | ~~Format blast jadwal: per pesan atau rekap~~ | Iqbal | ✅ **SELESAI 31 Jul: SATU PESAN PER SIDANG.** Tiap pesan punya tombol Terima (mengirim .ics sidang itu) dan Ada kendala (dosen mengirim usulan waktu lain + alasan). Bentuk rekap yang sempat dibangun dibatalkan. **DIBALIK LAGI 4 Agustus, dan ini keadaan sekarang:** Bu Lathifah minta kembali ke rekap sesudah melihat bot bekerja, karena dosen dengan sepuluh sidang menerima sepuluh pesan dan terbaca seperti spam. Kata beliau "jadi intinya satu pesan tapi isinya list" (meet 46:53-47:50). Jadi: **satu pesan per dosen berisi seluruh sidangnya, bernomor, dengan tombol per sidang**, lima per halaman. Pembalikan ini sempat hanya tercatat di docstring `blast_jadwal.py` |
| ~~TANYA-11~~ | ~~Konfirmasi mahasiswa lewat jalur apa~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Mahasiswa tidak diberi akses maupun notifikasi di versi 1.** Jadwal dilihat langsung dari SIPETA. Kalau ada perubahan, konfirmasinya lewat prodi, bukan ke mahasiswa (meet 4 Agu 26:40, 27:12) |
| ~~TANYA-12~~ | ~~Urutan .ics vs ekspor SIPETA (per-accept atau setelah final)~~ | Bu Lathifah | ✅ **SELESAI 19 Agu: SETELAH FINAL, bukan saat Terima.** Alasannya beliau sebut sendiri: *"kalau masih dalam rentang penjadwalan itu perubahannya cepet banget"*, jadi .ics keluar di hari-hari terakhir periode penjadwalan (meet 19 Agu 26:11). Beliau menambahkan satu syarat yang belum ada di sistem: **validasi eksplisit "ini berkas yang fix, sudah fix atau belum"** sebelum .ics boleh terbit. Artinya .ics tidak lagi ikut di pesan Terima, melainkan menunggu satu perbuatan admin **TERPASANG 23 Agustus 2026.** Gerbangnya `StatusJadwal.final` per sidang, keadaan yang sudah ditulis `ekspor.sipeta()` sendiri, jadi tidak ada bendera baru yang bisa berselisih dan ekspor sebagian tertangani tanpa aturan tambahan. Pengirimnya alat tersendiri, `kirim_kalender`, berpola sama dengan blast jadwal: dipanggil tanpa kirim lebih dulu untuk melihat siapa menerima berapa. **Yang berubah cuma DORONGANNYA:** tombol tarik milik dosen tetap terbuka kapan saja, keputusan Iqbal 23 Agustus, karena dosen yang sengaja meminta tahu apa yang dia minta dan UID tetap membuat perubahan jam menimpa acara lama. `_kirim_ics` untuk satu sidang ikut dihapus, karena satu-satunya pemanggilnya jalur Terima |
| ~~TANYA-14~~ | ~~Master dosen tunggal berisi 242 kode lengkap dengan JFA~~ | Iqbal | ✅ **SELESAI 31 Jul: tab DATA DOSEN jadi satu-satunya master**, kolomnya KODE, NAMA PEGAWAI FULL GELAR, PROGRAM STUDI, Pendidikan Terakhir, Kelompok Keahlian Baru, JFA, Email, Status. Data lengkap disiapkan admin tiap semester |
| ~~TANYA-15~~ | ~~Dua sumber JFA bertentangan untuk 9 dosen~~ | Iqbal | ✅ **SELESAI 31 Jul: pertanyaannya gugur.** Sumbernya tinggal satu, jadi tidak ada lagi yang bisa bertentangan. Berlaku selama satu spreadsheet berisi satu semester dan diimpor ulang tiap periode |
| ~~TANYA-16~~ | ~~Mahasiswa berstatus pengganti sidang~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Pengganti sidang berarti TIDAK sidang** (memakai paper, HKI, atau produk lain). Jangan dijadwalkan dan jangan diimpor sebagai baris sidang (meet 4 Agu 27:49, 41:06) |
| ~~TANYA-17~~ | ~~Sumber SKTA yang dipakai sistem~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** format SK TA yang ada sudah sesuai untuk impor (40:19), berisi judul dan rekomendasi CP1 sampai CP4 (41:19). Barisnya harus dirapikan admin lebih dulu, dan **baris berstatus pengganti sidang jangan dimasukkan** (41:03) |
| ~~TANYA-18~~ | ~~Jawaban dosen saat dispute berlaku untuk satu jadwal atau semua?~~ | Bu Lathifah | ✅ **SELESAI 3 Agu: berlaku untuk SEMUA jadwal dosen itu pada waktu yang ditutup.** Kata Bu Mita, kalau hari Rabu tidak bisa berarti semua jadwal di hari itu dijadwalkan ulang. Sudah terpasang |
| ~~TANYA-21~~ | ~~Perintah yang mengubah jadwal perlu konfirmasi tiap kali~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Perlu, setiap kali, dan perubahannya harus DITANDAI.** Alasannya bukan kerapian: satu perubahan berdampak ke ruangan, snack sidang, dan honorarium penguji serta pembimbing (meet 4 Agu 44:55, 45:06) |
| ~~TANYA-22~~ | ~~Bot boleh mengirim laporan tanpa diminta~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Boleh, asal tidak terlihat menyepam dosen.** Yang diingatkan bot adalah ADMIN; admin yang memutuskan mengirim ke dosen (meet 4 Agu 46:38) |
| ~~TANYA-23~~ | ~~Riwayat plotting masuk sistem lewat jalur mana~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Berkas Excel, dimasukkan SEBELUM penjadwalan.** Dan periode yang sudah selesai otomatis menjadi riwayat untuk semester berikutnya, kata beliau biar sistemnya lebih pintar (meet 4 Agu 18:35, 18:49) |
| ~~TANYA-24~~ | ~~Riwayat berapa semester dan bobotnya~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Yang paling baru lebih berbobot.** Sistem harus menyesuaikan riwayat terbaru (meet 4 Agu 48:23) |
| ~~TANYA-25~~ | ~~Kalau riwayat pun tidak menemukan calon penguji~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Opsi 1 ganti hari atau sesi. Opsi 2 ganti penguji yang memenuhi syarat, se-KK DAN se-topik.** Kalau tetap buntu, admin menjadwalkan manual (meet 4 Agu 49:09, 49:29) |
| ~~TANYA-26~~ | ~~Mana mahasiswa TA Capstone~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Kolom `Topik TA Capstone/Wrap Entre` di sheet SEAL** pada berkas Data Plotting Calon Dosen Penguji. Ada isinya berarti Capstone (Iqbal, 4 Agu). Bu Lathifah masih ingin memastikan mekanisme dua sesinya ke pihak RPL (meet 4 Agu 17:37) |
| ~~TANYA-27~~ | ~~Berapa porsi mahasiswa Capstone~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Sedikit, hanya beberapa orang per periode** (meet 4 Agu 50:25). Jadi tidak mengancam kapasitas pekan |
| ~~TANYA-28~~ | ~~Dosen yang tidak menjawab sampai batas waktu~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Diekspor menjadi daftar, lalu di-chat satu per satu oleh admin.** Admin sekalian mengecek apakah dosennya sedang sekolah atau memang belum mengisi. Konsekuensinya ada MASUKAN BARU saat memulai periode: tanggal deadline pengisian ketersediaan (meet 4 Agu 22:33, 22:43) |
| ~~TANYA-29~~ | ~~Ruang sidang benar-benar bisa dipertukarkan~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Ya, semua setara.** Tidak ada ruang khusus per KK maupun untuk Capstone. Daftarnya 17 ruang, dimasukkan admin sendiri (meet 4 Agu 23:17, 23:19) |
| ~~TANYA-30~~ | ~~Siapa yang berhak menekan approve~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Admin prodi.** Lima orang akan memakai bot, karena prodinya ada lima (Iqbal 4 Agu; meet 4 Agu 44:12) |
| ~~TANYA-31~~ | ~~Berapa periode sidang dalam setahun~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Sidang ada setiap bulan, tapi bot hanya untuk yang besar dan kolektif**, kira-kira satu per semester dan berlangsung sekitar dua bulan. Yang isinya satu atau dua mahasiswa tetap di-chat manual, karena menyuruh dosen mengisi ketersediaan untuk dua sidang tidak sepadan (meet 4 Agu 50:57, 52:18, 52:37) |
| ~~TANYA-32~~ | ~~Mahasiswa batal atau mundur setelah jadwal diblast~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Dijadwalkan ulang, atau dilanjutkan semester depan.** Kata beliau kalau memang belum siap untuk apa dijadwalkan (meet 4 Agu 53:00) |
| ~~TANYA-33~~ | ~~Permintaan khusus wajib atau diusahakan~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **WAJIB.** Kata beliau persis: "Wajib itu permintaan dia, kalau enggak ya sama aja bohong." Konsekuensinya diterima: penjadwalan ulang akan lebih sering (meet 4 Agu 19:23, 19:27) |
| ~~TANYA-34~~ | ~~Kalau dua permintaan bertabrakan~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Ambil yang terakhir masuk.** Khusus dua pembimbing yang sama-sama meminta hari terakhir: bedakan SESI-nya, bukan harinya (meet 4 Agu 19:49, 53:34) |
| ~~TANYA-35~~ | ~~Titipan LoA dan diplot di akhir artinya apa~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Hari-hari terakhir periode.** Dibaca H-2 dari penutupan: kalau penutupan tanggal 10, berarti 8, 9, atau 10. Berlaku sama untuk titipan menunggu LoA (meet 4 Agu 8:10, 20:24) |
| ~~TANYA-36~~ | ~~Permintaan jam tertentu dan sidang hybrid~~ | Bu Lathifah | ✅ **SELESAI 4 Agu:** **Tidak ada sidang hybrid atau online.** Yang ada aturan jam: permintaan jam dihitung mulai + 1,5 jam, dan bila selesainya menyentuh atau terlalu mepet dengan sesi berikutnya, sidang itu MEMAKAN DUA SESI. Bukan dibulatkan ke sesi terdekat. Lihat C12 (meet 4 Agu 20:43, 21:53, 25:07) |
| ~~TANYA-37~~ | ~~Daftar 24 jam itu untuk sidang atau untuk pemakaian ruangan~~ | Bu Lathifah | ✅ **SELESAI 19 Agu: EMPAT SESI SAJA, 24 blok jam TIDAK dipakai.** Kata beliau persis: *"kalau misalkan ada 4 sesi aja gitu, ya udah itu aja dulu"* (meet 19 Agu 19:24, 19:39). Semua bukti yang dikumpulkan dari data ternyata benar: 195 sidang periode 2526-1 memakai hanya empat blok baku, dan tidak satu pun dosen dari 951 jawaban menyebut jam .20 atau .40. C12 tetap seperti sekarang. **Yang beliau sebut sebagai kebutuhan sungguhan justru berbeda dan lebih kecil:** menggeser jam **10 sampai 30 menit** saat menyelaraskan antar prodi, dan itu dikerjakan manual di Excel sesudah ekspor (20:19). Bukan 24 sesi |
| ~~TANYA-38~~ | ~~Mahasiswa tanpa Pembimbing 2, kalau Pembimbing 1 berhalangan~~ | Bu Lathifah | ✅ **SELESAI 4 Agu (Iqbal):** **Pembimbing 1 wajib hadir bagaimanapun juga**, tidak ada penggantinya. Bila jadwalnya tidak ketemu: blast ketersediaan baru ke dosen itu, dan bila masih buntu dicarikan manual. Ini menegaskan rumus C5: bimbingan yang tidak punya Pembimbing 2 adalah **batas bawah yang keras**, bukan perkiraan |
| ~~TANYA-41~~ | ~~Tiap admin prodi hanya menangani prodinya sendiri, atau semua melihat semua?~~ | Bu Lathifah dan Pak Rifki | ✅ **SELESAI 19 Agu: KETAT PER PRODI, dan di bot itu datang gratis dari ID admin yang berbeda.** Bu Lathifah pagi: *"dibuat strik aja, masing-masing prodi RPL, DS, IF, PJJ, cuma ada tambahan super admin yang bisa menjadwalkan semuanya"*, alasannya mengurangi risiko (17:59); satu sheet satu prodi, dan rentang periode maupun deadline yang admin masukkan berlaku hanya untuk prodinya (25:03). Pak Rifki sore **menguatkan, bukan membantah**: *"kan yang harusnya ngurus IF kan Bu Lathifah, kalau yang RPL yang lain"* (7:09), lalu *"maksudnya dia tuh cara berpikirnya gitu, padahal kan kita ya udah kan memang nanti setiap admin itu ngechat ke ID masing-masing, ada ID admin masing-masing"* dan *"itu kan sudah clear harusnya"* (7:28, 7:58). **Yang beliau tolak cuma pemodelannya**, yaitu menyalin tingkatan hak akses gaya web ke dalam bot: *"itu mikirnya masih cara lama ... kayak di web, ada super admin ada admin. Enggak, enggak gitu. Kita satu orang yang ngurusin itu semua, SiTa admin bot"* (8:37). Jadi **super admin bukan peran berhak-lebih, melainkan admin yang tidak dibatasi satu prodi**, dan pemisahannya sudah ada dengan sendirinya karena tiap admin punya ID Telegram sendiri. Dua hal disalurkan ke admin prodi yang bersangkutan: dispute yang tidak selesai (7:58 sampai 9:09) dan konfirmasi pemindahan jadwal (9:13). **Keputusan sementara 12 Agustus "satu kolam, semua melihat semua" tetap DIBATALKAN.** `Mahasiswa.prodi` sudah tersimpan sejak impor; `Admin` belum punya kolom prodi. **Koreksi: entri v4.47 sempat membaca ini sebagai pertentangan antara dua supervisor dan membuka TANYA ini lagi. Salah, dan dikoreksi Iqbal yang ada di kedua ruangan****TERPASANG 23 Agustus 2026, dan bagian pembatasan aksesnya TETAP tidak dibangun.** Yang dipasang cuma arah keluar: kolom `Admin.prodi` (kosong berarti tidak dibatasi), `TELEGRAM_ADMIN_BOT_TOKEN`, dan lima kaitan di `dosen_bot.py` yang meneruskan kendala, usulan pindah, serta sidang yang ikut terdampak ke admin prodi MAHASISWA yang disidangkan. **Sebelum ini bot sudah mengatakan 'sudah saya teruskan ke admin prodi' di sepuluh tempat dan tidak meneruskan apa pun**, dan `ADMIN_TELEGRAM_IDS` di config dibaca nol berkas. **Satu temuan yang mengubah rancangannya:** kosakata prodi mahasiswa dan dosen TIDAK sama, mahasiswa menulis `S1 RPL` sementara dosen menulis `S1 Rekayasa Perangkat Lunak`, jadi peruteannya lewat kunci ternormalkan di `app/lapor_admin.py`, bukan lewat teks mentah yang akan gagal senyap untuk 19 mahasiswa. **Satu yang masih terbuka:** `S1 Teknologi Informasi` punya 55 mahasiswa dan TIDAK ada di daftar empat prodi beliau, jadi sementara ini jatuh ke admin tak-terbatas |
| ~~TANYA-42~~ | ~~**Siapa yang merawat sistem ini sesudah KP selesai?** Bukan nama di dokumen, melainkan orang yang benar-benar siap dihubungi, seperti Pak Isman untuk SIPETA~~ | Pak Rifki | ✅ **SELESAI 19 Agu: Iqbal dan Ridwan, dibayar Pak Rifki dari dana pengabdian masyarakat.** Kata beliau: *"kan yang ngurusin Iqbal nih sama Ridwan nih ... nanti kan saya dapat uang dari Abdimas tuh, nah kalian berdua nerusin ini aplikasi ini sampai selesai, itu saya bayar pakai uangnya Abdimas"* (meet Pak Rifki 19 Agu, 0:33 sampai 1:02). Batas "sampai selesai" beliau definisikan sebagai **pengujian yang benar-benar diulang berkali-kali**, bukan sampai fiturnya habis: *"testingnya benar-benar diulang-ulang, di-look-nya berkali-kali"* (1:13). Ini menjawab keberatan Bu Lathifah *"jangan membuat aplikasi yang tidak ada operasionalnya"* dengan orang yang bisa dihubungi sekaligus sumber dananya. **Catatan transkrip:** kata dananya terdengar sebagai *"abi mas"* dan *"abdi mas"*, hampir pasti Abdimas, tapi belum dipastikan ke beliau. **Yang masih kosong: tanggal berakhirnya, dan siapa sesudah Iqbal dan Ridwan lulus.** Beliau juga menawarkan langganan alat berbayar satu untuk berdua bila dananya cukup (1:45) |
| ~~TANYA-43~~ | ~~Rentang periode boleh dilebarkan sistem sendiri?~~ **TERTUTUP 16 Agustus, dan pertanyaannya memang tidak pernah perlu ditanyakan.** Angka lama "19 hari menghasilkan UNKNOWN" **artefak instans uji yang bentuknya salah**: 437 mahasiswa dengan satu dosen per 2,2 mahasiswa, padahal satu periode sungguhan berisi sekitar 201 mahasiswa dengan 184 dosen, hampir satu banding satu. Diukur ulang pada bentuk yang benar: 14 hari OPTIMAL 7,0 detik, 10 hari OPTIMAL 4,9 detik, 8 hari OPTIMAL 5,3 detik, **5 hari masih OPTIMAL 3,0 detik**, dan baru 4 hari gagal, itu pun dengan sebab yang disebut terang: kapasitas 2,0 kursi per mahasiswa. Periode sungguhan FIF berkisar 5 sampai 15 hari kerja, seluruhnya di dalam jangkauan | Diukur sendiri | **SELESAI.** Pelajarannya bukan soal rentang periode melainkan soal alat ukur: sebuah angka yang memblokir keputusan selama sebelas hari ternyata mengukur instans yang tidak pernah terjadi. Lihat `bentuk-periode-sidang.md` |
| ~~TANYA-44~~ | ~~Apakah model Gemini dilayani di region Jakarta?~~ **TERJAWAB 13 Agustus: TIDAK.** Diuji langsung ke API dengan permintaan yang sama persis ke empat region: `us-central1` 200, `asia-northeast1` 200, `asia-southeast1` 200, `asia-southeast2` **400 FAILED_PRECONDITION**. Tiga menjawab dan satu menolak di project yang sama, jadi yang membedakan region-nya, bukan billing dan bukan izin. Seluruh keluarga flash-lite juga 404 di Singapura, jadi tidak ada di Asia Tenggara sama sekali | Sudah dijalankan Iqbal | **SELESAI.** Akibatnya: aplikasi tetap Jakarta, model dipanggil ke Singapura, dan klaim residensi ditulis dua bagian, yaitu data tersimpan di Indonesia dan pemrosesan model di Singapura. Rinciannya di `RAB-GCP.md` bagian 8b |
| ~~TANYA-46~~ | ~~Berapa memori dan waktu solver pada data berbentuk sungguhan?~~ **TERJAWAB 14 Agustus, dan bentuk sungguhan ternyata sedikit LEBIH RINGAN.** Bentuknya diukur dari 951 jawaban dosen sungguhan lewat `scripts/ukur_bentuk.py`, bukan dikarang: porsi hari kerja yang diblokir bertengah 14,3% tapi berata 31,7%, dengan **83 dari 512 dosen memblokir hampir seluruh bulan**, dan 367 dari 1.533 blokir panjangnya tepat 5 hari yaitu satu minggu kerja penuh. Diuji pada 437 mahasiswa, 2 worker: bentuk sungguhan **1.714 MB, 41,9 detik**, bentuk acak lama **1.774 MB, 43,3 detik**, keduanya OPTIMAL dan nol pelanggaran | Diukur sendiri | **SELESAI.** Sebabnya masuk akal sesudah dilihat: dosen berekor panjang yang nyaris tidak bisa justru MEMANGKAS ruang cari, bukan memperbesarnya. Satu dugaan terbantah dan sengaja dicatat: kami menyangka blokir menumpuk di hari yang sama antar dosen; ternyata sebarannya 14% sampai 18% per hari kerja, nyaris rata. Yang menumpuk di dalam satu dosen. `e2-medium` 4 GiB tetap cukup |
| ~~TANYA-47~~ | ~~Kolom Calon Penguji 3 sampai 6 apakah masih dipakai, dan 17 mahasiswa yang kedua calonnya NJAD siapa yang menambahkan calon ketiga?~~ | Bu Lathifah | ✅ **SELESAI 19 Agu, dan jawabannya membalik aturannya, bukan mengisi datanya.** Tiga hal beliau jawab sekaligus. **(a) Memang cuma dua.** *"Sekarang mah cuman 2, kadang 4, tapi sudah jarang"* (14:15), dan beliau membenarkan pengukuran per-KK: CITI dua karena *"dosennya dikit tapi topiknya banyak dan spesifik"* (14:45). **(b) Daftar calon TIDAK MENGIKAT.** Itu jawaban yang menghapus masalahnya: *"calon penguji itu enggak serta merta bisa saklek"* (9:11), dan kalau kedua calon tidak bisa, *"mending ngambilnya dari database riwayat penjadwalan, itu lebih banyak variasinya"* (13:09). **(c) C3 tetap mengikat.** Sepuluh sidang dengan kedua penguji NJAD itu *"kayaknya yang lama, kalau yang baru wajib AA; meskipun S3, kalau belum punya jabatan masih NJAD itu enggak bisa"* (17:13). **Akibatnya untuk kode:** rencana lama yaitu importir menolak baris yang kedua calonnya tak layak Penguji 1 **dibatalkan**, karena baris itu sah dan solvernya yang harus boleh keluar dari daftar calon. Lihat C2 yang sudah diperbarui. Dua pagar yang beliau sebut ikut wajib: **kedekatan KK/topik** (*"kakaknya CITI tapi diujinya sama orang permodelan, itu juga enggak bisa"*, 13:48) dan **pemerataan beban** (*"pak rizky sudah 10 sesi, pak erwin masih 5, itu harus disetarakan, setidaknya sama-sama 7 atau 8"*, 12:05) |
| ~~TANYA-48~~ | ~~Hari libur nasional dalam periode sidang, daftarnya dari mana?~~ **DIPUTUSKAN 16 Agustus: dari admin, lewat bot.** Ditemukan dengan menjalankan solver pada periode 2526-1 yang sungguhan: `bangun_input` menyerahkan **setiap hari kalender** ke solver, sehingga jadwalnya menempatkan **16 sidang pada 25 Desember, 19 pada Sabtu 3 Januari, dan 17 pada Minggu 4 Januari**. Akhir pekan kini dibuang karena bisa dihitung dari kalender; tanggal merah tidak bisa, dan FIF juga melewati 26 Desember dan 1 Januari | Iqbal, 16 Agu | **SELESAI.** Bukan syarat keempat saat membuka periode, karena pesan pembuka sudah menuntut tiga hal sekaligus dan tanggal merah sering belum diketahui saat itu. Bentuknya alat tersendiri, `tutup_tanggal` dan `buka_tanggal`, boleh dipanggil kapan saja sebelum menyusun jadwal, dan pesan konfirmasi periode menyebutnya sebagai langkah berikutnya. Penguraiannya memakai pengurai ketersediaan yang sudah ada, tanpa satu baris pengurai baru |
| ~~TANYA-51~~ | ~~**C19 mengukur 30 menit dari apa, dan "langsung plot 2" itu pindah atau memakan dua plot?**~~ | Iqbal, yang ada di ruangan | ✅ **SELESAI 19 Agu, di hari yang sama ia dibuat: MEMAKAN plot 1 dan 2.** Dipastikan Iqbal, dan konsisten dengan C12 serta C13 yang sudah terpasang. Batas tepat 30 menit terjawab dari kalimat Pak Rifki sendiri, karena beliau memasukkan 08.30 ke dalam *"range 8 sampai 8.30"* yang jam mulainya tidak diubah. C19 sekarang PASTI dan tinggal dipasang |
| ~~TANYA-52~~ | ~~**Tanggal 10 itu tanggal apa?** Pak Rifki menyebutnya sebagai batas yang sudah dipahami bersama: *"masa dari sekarang sampai tanggal 10 diam aja"* (4:30), tanpa menyebut bulannya~~ | Pak Rifki | ✅ **SELESAI 19 Agu, dan tidak perlu ditanyakan sama sekali: 10 September 2026, batas keras KP.** Sudah tertulis di enam tempat di repo ini, termasuk `DEVELOPMENT_PLAN.md` (*"KP window 10 Jul sampai 10 Sep 2026"*, dan M6 bertanda *"10 Sep, hard stop"*) dan baris keenam `LANGKAH-BERIKUTNYA.md`. Sempat ditulis sebagai pertanyaan terbuka di sesi ini juga, lalu ditutup dalam sesi yang sama sesudah repo diperiksa. Dicatat justru karena itu: gerbang pertama "sudah ada belum" berlaku untuk pertanyaan, bukan cuma untuk kode |

---

## 15. Perkiraan usaha mesin penjadwal

Dari `hermes-test/LAPORAN-AKHIR.md` bagian 10. Prototipe solver sudah jalan (sekitar 90 baris, sudah menangani 8 aturan keras + 1 aturan lunak), jadi angka di bawah adalah selisih dari yang sudah ada ke siap produksi.

| Pekerjaan | Perkiraan |
|---|---|
| Model CP-SAT inti (sudah ada, tinggal dirapikan) | 1 hari |
| Prapengolahan C2 dan C6 (logika sudah terbukti dari 651 sidang riwayat) | 1 hari |
| Validasi data masukan + pesan error yang dimengerti admin | 2 hari |
| Penanganan infeasible: jelaskan kendala mana yang bikin mustahil | 3 hari |
| Aturan lunak tambahan (pemerataan beban, preferensi jam) | 2 hari |
| Bungkus jadi HTTP tool lokal yang dipanggil Hermes | 1 hari |
| Tulis hasil ke Google Sheet + alur approval | 2 hari |
| Uji regresi dengan data semester sebelumnya | 2 hari |
| **Total** | **sekitar 14 hari kerja** |

## 16. Catatan untuk tim

- Sistem baru ini terasa besar, tapi sebenarnya scope teknisnya LEBIH KECIL dari rencana lama: tidak ada web app, tidak ada OAuth, tidak ada baca kalender, tidak ada GPU besar. Intinya: Telegram bot + Google Sheet + solver + email .ics.
- Proyek ini efektif satu alur kerja bersama (bukan lagi 3 kelompok terpisah). Usulan pembagian: (1) bot + blast + membaca jawaban ketersediaan dosen, (2) solver + aturan C1 sampai C15, (3) sheet + .ics + ekspor SIPETA, (4) korpus kata-kata pesan (bareng Bu Florita).
- **Kelompok yang tadinya mau mengerjakan penjadwalan tetap punya pekerjaan**, malah lebih terukur: solver bisa diuji dengan angka, LLM tidak.
- Setiap info baru (jawaban TANYA-x, file baru) langsung dimasukkan ke dokumen ini supaya tetap jadi satu-satunya landasan.
