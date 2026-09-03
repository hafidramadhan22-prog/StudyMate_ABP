# SiTa — Sistem Penjadwalan Sidang Tugas Akhir

Demo dan tanya jawab bersama **Bu Lathifah** · Kerja Praktik 2026
Pembimbing: Pak Rifki Wijaya
**Diperbarui 16 Agustus 2026**, menggantikan versi 5 Agustus

> **Cara pakai dokumen ini. Urutannya: demo dulu, pertanyaan sesudahnya.**
>
> | | |
> |---|---|
> | **Bagian 1** | pembuka, satu menit |
> | **Bagian 2** | **DEMO**, tahap demi tahap, bisa diikuti sambil presentasi |
> | **Bagian 3** | **PERTANYAAN**, dan inilah yang paling menentukan dari pertemuan ini |
> | **Bagian 4 dan 5** | berjaga kalau ditanya lebih dalam, tidak untuk dibacakan |
>
> Tiap tahap demo menandai **di mana pertanyaannya jatuh dengan sendirinya**, karena
> pertanyaan yang menempel pada hal yang baru saja dilihat jauh lebih mudah dijawab
> daripada pertanyaan yang datang dingin di akhir.
>
> Kalau waktunya dipotong: Tahap 1, 3, dan 6 saja, lalu **langsung Bagian 3 kelompok A**.

> **PERUBAHAN BESAR SEJAK VERSI 5 AGUSTUS.** Tiga angka yang dulu dipakai sebagai temuan
> utama ternyata salah, dan sudah dikoreksi di dokumen ini. Yang paling besar: temuan
> *"periode 19 hari tidak bisa dijadwalkan"* **terbantah**. Rinciannya di Bagian 5.

---

## Bagian 1 — Masalah yang dikerjakan, dalam angka

Satu periode sidang berarti mencocokkan **sekitar 200 sampai 230 mahasiswa** dengan
**184 dosen**, **25 ruang**, dan **4 sesi per hari**, di dalam **12 sampai 15 hari kerja**,
dengan syarat yang tidak boleh dilanggar satu pun: tidak ada dosen di dua tempat pada jam
yang sama, pembimbing tidak menguji mahasiswanya sendiri, Penguji 1 minimal Asisten Ahli,
dan tidak ada yang dijadwalkan di waktu yang sudah dinyatakan berhalangan.

> Angka periode ini diambil dari tab `Proses Penjadwalan` di berkas 2526-1: **227
> mahasiswa diproses, 201 terbit**. Kolam plotting satu semester memang 483, tapi yang
> sidang di satu periode kira-kira setengahnya.

Selama ini itu dikerjakan dengan spreadsheet dan ingatan, sambil menagih jawaban ratusan
dosen satu per satu lewat pesan pribadi.

Yang kami bangun: **dua bot Telegram** yang membagi pekerjaan itu jadi dua sisi.

| | |
|---|---|
| **Bot dosen** | Dosen menuliskan kapan tidak bisa dengan kalimat biasa, menerima jadwalnya, lalu menekan Terima atau menyampaikan kendala |
| **Bot admin** | Impor data, susun jadwal, setujui, kirim ke dosen, sampai ekspor berkas SIPETA. Semuanya lewat percakapan |

**Tiga prinsip, dan ketiganya bisa diperiksa di kode:**

**Jadwalnya dihitung, bukan ditebak.** Penyusunan memakai solver matematis (OR-Tools
CP-SAT), bukan AI. Hasilnya sama setiap kali dijalankan dengan data yang sama.

**AI hanya membaca kalimat.** Perannya sebatas mengubah kalimat dosen menjadi tanggal. AI
tidak pernah menentukan siapa menguji siapa, dan tidak pernah menghitung.

**Tidak ada yang dikerjakan tanpa dikonfirmasi manusia.** Jawaban dosen diulang kembali
untuk dibenarkan. Jadwal tidak terkirim tanpa persetujuan admin.

---

## Bagian 2 — DEMO

> Yang dijalankan di layar memakai **data buatan** dengan format sheet yang sama persis.
> Data dosen dan mahasiswa yang sebenarnya tidak dibawa ke demo.

**Cara memakai bagian ini.** Kolom kiri yang diketik, kolom kanan yang perlu diucapkan.
Yang **tebal** di bawah tiap tahap adalah satu kalimat yang layak disebut, bukan seluruh
paragraf. Kalau waktunya dipotong, bawakan Tahap 1, 3, dan 6 saja.

**Dua menit sebelum mulai:**

```bash
cd apps/api
python -m scripts.uji_alur
```

Kalau hijau, seluruh alur tujuh tahap sehat. Ini juga cadangan kalau Telegram bermasalah:
keluarannya bertahap dan cukup untuk dibawakan sebagai demo.

Pastikan terminalnya **tidak** sedang menyetel `DATABASE_URL`. Bawaannya `sita.db` yang
berisi data dummy; `struktur.db` berisi data sungguhan dan tidak boleh muncul di layar.

---

## Tahap 1 · Mulai periode

> **Admin:** *mulai periode sidang 22 Desember sampai 9 Januari, batas pengisian 15
> Desember, sheet-nya https://docs.google.com/spreadsheets/d/...*

Bot mengulang tanggal dan sheet yang dipahaminya, lalu **berhenti dan meminta dipastikan**
sebelum menyentuh apa pun.

**Yang ditunjukkan:** bot tidak pernah bertindak atas tafsirnya sendiri. Kalau sheet itu
sudah pernah dipakai periode lain, bot menyebutkan isinya dan memperingatkan bahwa
melanjutkan berarti periode lama ditutup jadi riwayat.

> **Admin:** *ya, benar*

Bot mengimpor, lalu **menyebutkan tiga hal yang belum lengkap** tanpa diminta.

### Tahap 1b · Tanggal merah

> **Admin:** *tutup 25 dan 26 Desember, 1 Januari*

**Yang ditunjukkan, dan ini baru kemarin:** akhir pekan sudah dilewati otomatis, karena
bisa dihitung dari kalender. Tanggal merah **tidak bisa**, jadi admin yang menyebutkannya.

Layak disebut apa adanya kalau ditanya: **sistem ini sempat menjadwalkan sidang di hari
Sabtu, Minggu, dan Natal.** Ditemukan saat diuji pada periode 22 Desember sampai 9 Januari
yang sungguhan, dan tidak ada uji yang menangkapnya berbulan-bulan karena tidak ada
manusia yang perlu diberi tahu "jangan sidang hari Minggu".

---

## Tahap 2 · Impor dan laporannya

Laporan impor **mengelompokkan sebab, bukan memuntahkan kesalahan.**

> **Bot:** Data diterima.
> — 184 dosen, 25 ruang, 454 mahasiswa siap dijadwalkan
> — 193 mahasiswa punya sel calon penguji berisi error rumus (#N/A) di sheet sumber.
> **Ini satu rumus lookup yang rusak, bukan kesalahan isian satu per satu.**
> — 23 dosen tanpa JFA. Aturan Penguji 1 minimal Asisten Ahli tidak bisa dicek untuk
> mereka.

**Yang ditunjukkan:** admin memperbaiki **satu hal**, bukan mengejar 193 mahasiswa. Baris
yang ditolak tidak pernah hilang diam-diam; semuanya disimpan beserta alasannya, karena
admin cuma bisa memperbaiki yang bisa dia lihat.

**Di sini pertanyaan nomor 2 jatuh dengan sendirinya**, soal kolom Calon Penguji 3 sampai
6. Beliau baru saja melihat sistem mengeluh soal kolom itu.

---

## Tahap 3 · Dosen mengisi ketersediaan

Dosen menaut akunnya lewat tautan yang dikirim ke email kampus, supaya tidak ada yang bisa
mengaku sebagai dosen lain. Lalu cukup mengetik apa adanya:

> **Dosen:** *maaf tanggal 26 saya ada rapat prodi seharian, tanggal 29 pagi juga tidak
> bisa*
>
> **Bot:** Saya catat begini, mohon dikoreksi bila keliru:
> — Jumat, 26 Desember 2025 — seharian
> — Senin, 29 Desember 2025 — Sesi 1 dan Sesi 2
> Sudah benar? *[Benar]* *[Ubah]*

**Yang ditunjukkan:** dosen tidak menghafal format apa pun, dan bot **tidak pernah
menebak**. Yang tidak terbaca dikembalikan untuk dituliskan ulang, bukan dikira-kira.

Diuji terhadap **951 jawaban dosen sungguhan**. Angkanya perlu disebut beserta cara
mengukurnya, karena dua cara memberi dua angka:

| | |
|---|---|
| seluruh korpus, jendela lebar | **81,8%** ditangani aturan, tanpa AI |
| **periode Ganjil 2526 saja**, 116 jawaban | **91% aturan + 4% menyatakan bebas = 96%** |

Yang kedua yang meramalkan produksi, karena diukur pada periode yang jawabannya memang
ditulis untuk periode itu.

### Tahap 3b · Permintaan khusus

> **Dosen:** *tolong mahasiswa saya yang bernama Hana dijadwalkan di akhir periode, dia
> masih menunggu LoA*

Bot menangkapnya sebagai permintaan, meneruskannya ke admin, dan **solver
memperlakukannya sebagai aturan keras** (C16, keputusan Bu Lathifah 4 Agustus).

---

## Tahap 4 · Penyusunan jadwal, adegan utama

> **Admin:** *susun jadwal*
>
> **Bot:** Jadwal tersusun: 201 sidang dalam 2,1 detik.
> Pemeriksa independen: 0 pelanggaran aturan keras.
> Beban dosen: paling ringan 1, paling berat 15, rata-rata 5,4.
> Versi 1, statusnya masih draft dan belum dikirim ke siapa pun.

**Yang paling kami jaga, dan ini yang layak dijelaskan pelan-pelan:** ada **pemeriksa
terpisah** yang menghitung ulang hasil solver dari nol sebelum apa pun disimpan, ditulis
tanpa berbagi satu baris kode pun dengan solver.

Alasannya: solver yang salah **tidak menghasilkan error**. Ia menghasilkan jadwal yang
kelihatan wajar dan menempatkan satu dosen di dua ruangan pada jam yang sama. Yang membuat
kesalahan itu terlihat cuma pemeriksa yang menghitung ulang.

Pemeriksa itu sendiri diuji dengan disuntik pelanggaran buatan: **harus menangkap sepuluh
dari sepuluh.** Pemeriksa yang tidak pernah berbunyi tidak bisa dibedakan dari pemeriksa
yang rusak.

**Di sini pertanyaan nomor 3 jatuh**, soal Penguji 1 minimal Asisten Ahli.

### Tahap 4b · Kalau ada yang tidak bisa dijadwalkan

> **Bot:** SEBAGIAN. 1 mahasiswa TIDAK masuk jadwal.
> Jadwal tersusun: 200 sidang. Pemeriksa independen: 0 pelanggaran.
> Yang belum terjadwal: 1301220003, calon penguji sah cuma 1, butuh 2.
> Sisanya di atas sudah sah dan boleh diteruskan.

**Yang ditunjukkan, dan ini baru kemarin:** dulu satu mahasiswa yang mustahil membuat
**seluruh periode** gagal, dan yang keluar cuma "tidak bisa disusun" tanpa menyebut siapa.
Admin memegang kegagalan tanpa alamat.

---

## Tahap 5 · Bot menjelaskan, bukan sekadar melapor

> **Admin:** *kenapa beban Pak AAA bisa 9?*
>
> **Bot:** Membimbing 4 mahasiswa yang semuanya wajib beliau hadiri, menguji 5.
> Beliau tercantum sebagai calon penguji di 18 mahasiswa, tertinggi kedua angkatan ini.
> Ketersediaan: menutup 26 Desember seharian.

**Yang ditunjukkan:** setiap angka bisa ditelusuri ke sumbernya. Bot **dilarang menghitung
sendiri** — semua angka datang dari alat yang memang membacanya, supaya tidak ada angka
yang terdengar meyakinkan tapi dikarang.

---

## Tahap 6 · Tulis ke sheet, setujui, kirim

> **Admin:** *tulis ke sheet*

Jadwal masuk ke spreadsheet admin **dalam tata letak miliknya sendiri**, bukan tata letak
kami.

> **Admin:** *setujui jadwal*
> **Admin:** *kirim ke dosen*

**Tanpa persetujuan, tidak ada satu pesan pun terkirim.** Menyetujui 201 sidang lalu
mengirim ke 184 dosen dalam satu ketukan bukan hal yang boleh terjadi tak sengaja.

Tiap dosen menerima **satu pesan rekap** berisi seluruh sidangnya, dengan tombol Terima
dan Ada kendala per sidang, plus Terima semua. Bukan satu pesan per sidang: dosen dengan
enam sidang akan menerima enam pesan beruntun.

> **Dosen:** *[Terima semua]*
>
> **Bot:** 5 sidang saya kirimkan dalam SATU berkas kalender di bawah.

**Yang ditunjukkan, baru kemarin:** satu berkas untuk semua sidangnya, ketuk sekali. Kalau
berubah nanti, berkas berikutnya **memindahkan acara yang sama** di kalender dosen, bukan
menambah acara kedua.

**Di sini pertanyaan nomor 4 jatuh**, soal lima admin dan blast sebagian.

### Tahap 6b · Dosen menyampaikan kendala

> **Dosen:** *[Ada kendala]* → *saya ada rapat pimpinan mendadak, bisa dipindah?*

Kendalanya masuk ke admin lengkap dengan kalimat aslinya. Admin memindahkan satu sidang
saja, **bukan menyusun ulang seluruh periode**:

> **Admin:** *pindahkan sidang Hana, dosennya ada rapat pimpinan*

Bot mencarikan waktunya sendiri, menampilkan **pratinjau** yang menyebut dari mana ke
mana, dan baru menulis sesudah dibenarkan. Yang dikirimi pesan cuma **tiga dosen yang
terdampak**, bukan semuanya.

---

## Tahap 7 · Ekspor SIPETA

> **Admin:** *ekspor sipeta*

**Yang ditunjukkan:** bot **menolak mengekspor** selama masih ada sidang yang belum
diterima dosennya, dan menyebutkan berapa. Berkas SIPETA dibaca sebagai jadwal yang sudah
pasti; mengekspor yang separuhnya belum dijawab menghasilkan berkas yang terlihat resmi
padahal belum.

---

## Kalau ada yang tidak jalan di depan beliau

Jangan diperbaiki di tempat. Sebut apa adanya, lanjut ke tahap berikutnya, dan catat
untuk dibereskan. Kalau Telegram atau jaringannya bermasalah:

```bash
python -m scripts.uji_alur
```

Seluruh Tahap 1 sampai 7 sebagai teks bertahap, tanpa jaringan.


# Bagian 3 — PERTANYAAN

## Bukti yang mendasari pertanyaan di bawah

> Bagian ini perlu kehati-hatian saat dibawakan. **Bukan menyalahkan siapa pun.** Justru
> sebaliknya: kalau penjadwalan manual bisa serapi ini dengan spreadsheet, itu argumen
> paling kuat kenapa alatnya layak dibangun.

Kami membuat pemeriksa yang menilai **jadwal yang sudah terbit** dengan aturan yang sama
yang dipasang di solver. Hasilnya pada tab `publish-s1if` periode 2526-1:

| Temuan | Jumlah |
|---|---|
| Satu dosen di dua sidang pada jam yang sama | **15 dari 98** sidang yang tanggalnya lengkap |
| Sidang tanpa penguji yang memenuhi syarat Penguji 1 | **10** |
| Sidang yang kedua pengujinya di luar daftar calon | **54 dari 169** |
| NIM ganda | 3, satu di antaranya NIM cacat |

**Dua catatan yang harus ikut disebut, jangan dilepas:**

1. Jadwal 2526-1 **belum selesai**, baru 197 dari 483, jadi sebagian mungkin masih di
   tengah proses penyuntingan
2. Dua baris tengah **belum tentu prodi yang keliru** — bisa jadi aturan kami yang terlalu
   ketat. Itu persis pertanyaan A1 dan A3 di bawah

Yang **tidak bisa dibantah** hanya baris pertama: satu orang tidak bisa ada di dua ruangan
sekaligus. Dan itulah yang paling sulit dijaga manusia dengan spreadsheet.

---

## Daftar pertanyaannya

Dua belas, dikelompokkan menurut akibatnya. Yang **A** menahan kode; kalau waktunya
sempit, tanyakan A saja dan sisanya lewat chat.

---

## A. Menahan pekerjaan, mohon dijawab hari ini

### A1. Daftar calon penguji itu mengikat atau usulan?

Kami memasangnya sebagai aturan keras. Tapi di jadwal terbit 2526-1, **54 dari 169 sidang
memakai dua penguji yang tidak satu pun tercantum di kolom calon**.

**Sampai sebatas mana sistem boleh mencari sendiri, Bu?**

| | |
|---|---|
| **a** | Ketat, hanya dari kolom calon. Kurang, admin yang menambah manual |
| **b** | Boleh ambil dosen se-KK yang pernah menguji di KK itu, **kalau calonnya kurang dari dua** *(yang kami pakai sekarang)* |
| **c** | Boleh ambil dosen se-KK **kapan pun calonnya tidak bisa**, termasuk kalau jamnya bentrok |
| **d** | Boleh di luar KK juga |

**Bedanya b dan c nyata:** kalau kedua calonnya ada tapi jamnya bentrok, sistem sekarang
**menyerah** dan mahasiswanya tidak terjadwal. Dengan c, sistem mencari pengganti lalu
memberi tahu admin.

### A2. Kolom Calon Penguji 3 sampai 6 masih dipakai?

Di sheet 2526-1 yang terisi cuma kolom 1 dan 2; **kolom 3 sampai 6 kosong seluruhnya**.
Di semester sebelumnya, **485 dari 617 mahasiswa terisi tiga calon atau lebih**.

Apakah memang cukup dua sekarang, atau sheet 2526-1 memang belum selesai diisi?

*Kalau belum selesai, tidak ada yang perlu diubah. Kalau memang dua, sistemnya kami
sesuaikan.*

### A3. Penguji 1 minimal Asisten Ahli: wajib atau diusahakan?

Di jadwal terbit ada **10 sidang yang kedua pengujinya NJAD**.

Kami memasangnya sebagai aturan keras, jadi sistem **menolak** menjadwalkan yang seperti
itu. Kalau di lapangan boleh, aturannya kami turunkan jadi preferensi.

> Catatan: 31% kursi calon penguji diisi dosen NJAD atau dosen yang JFA-nya tidak
> tercatat, jadi ini bukan kasus langka.

### A4. Pembagian admin per prodi

Adminnya lima orang: Bu Mita plus empat admin prodi.

> **Sebagian sudah dijawab Pak Rifki 16 Agustus, jadi jangan ditanyakan lagi:**
> **satu link, satu Google Sheet untuk semua orang**, tidak dibagi per prodi. Tambahannya:
> kalau ada yang perlu dikonfirmasi dari prodi tertentu, bot **mengirim notifikasi ke
> Telegram pribadi admin prodi itu**, sementara tindakannya tetap dilakukan di bot admin.

Yang belum, dan ini pertanyaan untuk yang memakainya sehari-hari:

| | |
|---|---|
| **a** | Sidang yang **pengujinya lintas prodi** jadi tanggung jawab admin mana? |
| **b** | Kalau satu admin sudah menyetujui bagiannya dan yang lain belum, **blast jalan sebagian atau menunggu semua?** |

Yang **b** paling menentukan bentuk kode: apakah persetujuan berlaku per periode atau harus
per sidang. Datanya sudah siap, `prodi` disimpan sejak impor, jadi jawaban apa pun tidak
memaksa impor ulang.

---

## B. Menentukan bentuk, boleh menyusul

### B1. Permintaan jam di luar empat blok baku

Ibu pernah mengirim daftar **24 pilihan jam**. Yang kami temukan di data:

- jadwal terbit 2526-1 memakai **hanya empat blok baku**, seluruh sidangnya
- jam berpola .20 dan .40 **tidak pernah disebut satu dosen pun** dari 951 jawaban
- "13.30" muncul 40 kali, tapi cuma **4 kali sebagai jam mulai**

Keputusan sementara kami: keluaran selalu empat blok baku, permintaan di luar itu dicatat
lalu diserahkan ke admin.

**Sudah sesuai Bu, atau daftar 24 jam itu sebenarnya untuk pemakaian ruangan?**

### B2. Batas mana yang lewat chat, mana yang tetap di sheet

Sudah pasti lima admin akan memakai bot. Yang belum: apakah semua pekerjaan pindah ke
chat, atau ada yang memang lebih enak tetap di spreadsheet.

*Berguna untuk menentukan alat mana yang perlu dipoles dan mana yang tidak usah dibuat.*

### B3. Urutan berkas kalender dan ekspor SIPETA

Berkas `.ics` dikirim ke dosen **begitu dia menekan Terima**, sedangkan ekspor SIPETA
menunggu seluruh sidang final. Kami punya dua versi informasi soal urutan ini.

**Sudah benar begitu, atau kalender juga menunggu final?**

### B4. Daftar lengkap kasus keberatan dosen

Yang sudah tercatat: Penguji 2 tidak bisa, pergantian penguji, agenda dadakan, agenda
terlewat. Ibu setuju sisanya dilengkapi sambil jalan.

**Sudah ada tambahan sejak 4 Agustus?**

### B5. Aturan lain yang belum tercatat

Pertanyaan terbuka *"ada yang terlewat?"* pernah dijawab tidak ada, lalu tiga aturan baru
justru muncul di percakapan yang sama. Jadi yang kami tanyakan bukan itu, melainkan:

**Kalau sistem menolak menjadwalkan seorang mahasiswa, apa yang biasanya Ibu lakukan?**
Jawabannya biasanya memuat aturan yang belum pernah dituliskan siapa pun.

---

## C. Butuh orang lain, cukup diketahui Bu Lathifah

### C1. Data dosen dari SDM

**23 dosen JFA-nya tidak tercatat**, dan **75 baris data dosen tidak lengkap**.

Akibatnya nyata: sistem memakai riwayat plotting untuk menambal, dan pada impor terakhir
**20 mahasiswa mendapat calon penguji yang bukan pilihan KK-nya, melainkan tebakan sistem
dari riwayat**. Jalan, tapi bukan yang seharusnya.

Pak Rifki sudah menawarkan memfasilitasi ke SDM. Yang dibutuhkan: kode, nama, KK, JFA,
status kepegawaian.

### C2. Siapa yang merawat sistem sesudah KP selesai

Ibu menanyakan ini **dua kali** di meet 4 Agustus, dan sampai sekarang belum ada
jawabannya. Bebannya sudah kami hitung: **6 sampai 7 hari kerja setahun**. Yang belum ada
namanya, bukan angkanya.

*Ini pertanyaan untuk Pak Rifki, tapi Ibu yang dua kali mengangkatnya.*

### C3. Letak data dan pemakaian AI

Prinsip kami: tidak ada data dosen dan mahasiswa ke layanan AI luar. **Saat ini prinsip itu
kami langgar dengan sadar**, dan disampaikan apa adanya.

- **81,8%** jawaban dosen ditangani aturan di mesin sendiri, tidak pernah keluar
- Yang keluar hanya kalimatnya. Kami tidak menambahkan apa pun, **tapi 4,3% jawaban memuat
  NIM dan 3,8% menyebut nama mahasiswa**, karena dosennya sendiri menuliskannya
- Ada saklar yang mematikannya sepenuhnya, sistem tetap jalan

Pemrosesan AI sekarang di **Singapura**, karena layanannya tidak tersedia di region
Jakarta; datanya sendiri tetap di Indonesia. Pertanyaan Pak Rifki 30 Juli soal letak
server belum terjawab resmi.

---

# Bagian 4 — Status sejujurnya

**Sudah berjalan dan diuji otomatis:** seluruh alur tujuh tahap, dari impor sampai berkas
SIPETA, termasuk dosen menerima jadwal, menyampaikan kendala, dan jadwal disusun ulang
tanpa mengganggu sidang orang lain yang sudah setuju. Seluruhnya sudah dibuktikan berjalan
di Google Cloud, bukan hanya di laptop.

**Belum:** **belum ada satu tombol pun yang ditekan manusia sungguhan di Telegram.** Semua
bukti berasal dari uji otomatis. Uji dengan pengguna asli pekerjaan berikutnya, dan kami
tidak ingin mengesankan tahap itu sudah lewat.

**Bot dosen menunggu satu izin akses** dari Pak Rifki, diminta 14 Agustus, belum turun.

Angka yang mungkin ditanyakan:

| | |
|---|---|
| Mahasiswa yang bisa dijadwalkan | **454 dari 483** baris kolam plotting |
| Sebelum riwayat plotting masuk | 240, jadi **214 tertolong** oleh satu fitur |
| Satu periode sungguhan | **201 sidang, tersusun 2,1 detik, 0 pelanggaran** |
| Kebutuhan memori | **422 MB**, jauh di bawah mesin yang disewa |
| Ketepatan bot admin memilih tindakan | **50 dari 52** kalimat uji |

---

# Bagian 5 — Kalau ditanya lebih dalam

## Tiga angka yang kami koreksi sendiri

Disampaikan kalau ditanya, dan **sebaiknya disampaikan lebih dulu kalau versi 5 Agustus
pernah dikirim ke Ibu**, karena tiga angkanya sudah tidak berlaku.

**1. "Periode 19 hari tidak bisa dijadwalkan" TERBANTAH.** Itu diukur pada instans uji yang
bentuknya salah: 437 mahasiswa dengan satu dosen per 2,2 mahasiswa, padahal satu periode
berisi sekitar 201 mahasiswa dengan 184 dosen, hampir satu banding satu. Diukur ulang pada
bentuk yang benar:

| hari kerja | hasil |
|---:|---|
| 14 | OPTIMAL 7,0 detik |
| 8 | OPTIMAL 5,3 detik |
| **5** | **OPTIMAL 3,0 detik** |
| 4 | ditolak, sebabnya disebut: kapasitas kurang |

Periode FIF berkisar 5 sampai 15 hari kerja, **seluruhnya aman.** Jadi keputusan panjang
periode yang dulu kami minta, **tidak diperlukan.**

**2. "Satu dosen membimbing 36 mahasiswa"** itu dari kolam plotting satu semester. Dalam
satu periode, beban terberat **13 membimbing, 16 total**.

**3. "51% pasangan penguji berulang"** ternyata satu jadwal dihitung tiga kali dari tiga
tab. Yang benar **18%**, dari 456 sidang bukan 651.

## Cacat yang kami temukan pada sistem kami sendiri

Disebut kalau ditanya "bagaimana kalian tahu programnya benar":

**Sistem menjadwalkan sidang di hari Sabtu, Minggu, dan Natal.** Ditemukan 16 Agustus saat
menjalankannya pada periode 22 Desember sampai 9 Januari yang sungguhan: empat hari
tersibuknya adalah dua akhir pekan dan tanggal merah. Tidak ada uji yang menangkapnya
berbulan-bulan, karena tidak ada manusia yang perlu diberi tahu "jangan sidang hari
Minggu", jadi tidak ada yang pernah menuliskannya sebagai aturan.

Sudah diperbaiki, dan sekarang admin bisa menyebutkan tanggal merahnya sendiri.

Kami sebutkan ini bukan untuk merendahkan pekerjaan sendiri, tapi karena **inilah yang
membedakan sistem yang diuji dari sistem yang kelihatan jalan.**

## Pertanyaan yang sudah sering muncul

**"Kenapa tidak pakai AI saja untuk menyusun jadwalnya?"**
AI tidak bisa menjamin. Diukur sendiri: pada 120 mahasiswa, AI menjadwalkan benar **0
sampai 1 dari 120**; solver **120 dari 120 dalam 2 detik.**

**"Apa yang terjadi kalau botnya salah?"**
Setiap keputusan yang berdampak melewati manusia. Yang bisa dilakukan bot sendirian
hanyalah membaca dan menghitung.

**"Ini bisa dipakai fakultas lain?"**
Aturan penjadwalannya terpisah dari programnya; sesi dan ruang disimpan sebagai data,
bukan ditulis di kode. Yang khas FIF tinggal tata letak spreadsheetnya.

---

Terima kasih atas waktunya.
