# Daftar tangkapan layar untuk PPT demo

Untuk demo di hadapan Dekan. Urutannya mengikuti `SKEMA-DEMO.md`, jadi satu nomor di
sini kira-kira satu slide di sana.

## Sebelum mulai, tiga aturan

**1. Semua pakai data buatan.** Jalankan ini dulu supaya sheet berisi data dummy dengan
tata letak kolom yang sama persis seperti aslinya:

```bash
cd C:/KPINTERNAL/paket/repo/sita/apps/api
python -m scripts.buat_dummy          # data bersih
python -m scripts.buat_dummy --cacat  # versi bercacat, untuk SS nomor 3
```

**Jangan** ada nama dosen, nama mahasiswa, NIM, email, atau nomor HP yang asli di satu
pun tangkapan layar. Kalau ragu, jangan diambil.

**2. Dua bot dijalankan di dua terminal.**

```bash
python -u -m app.bot_dosen      # bot dosen
hermes -p admin gateway run     # bot admin
```

**3. Ambil dari Telegram, bukan dari terminal**, kecuali yang memang ditandai terminal.
Yang dilihat Dekan sebaiknya tampilan yang dilihat pengguna, bukan log.

Mode gelap atau terang bebas, asal **konsisten di semua tangkapan**. Perbesar dulu
tampilan Telegram supaya hurufnya terbaca saat diproyeksikan.

---

## A. Wajib ada — sembilan tangkapan inti

Kalau waktunya mepet, sembilan ini saja sudah cukup untuk seluruh presentasi.

### SS-1 · Admin memulai periode
**Layar:** Telegram, chat bot admin
**Cara:** ketik
`mulai periode sidang 24 sampai 28 Agustus 2026, batas pengisian 14 Agustus, sheet-nya <link>`
**Harus terlihat:** balasan bot yang **mengulang tanggal, batas pengisian, dan sheet**
lalu meminta dipastikan.
**Kenapa:** memperlihatkan bot tidak pernah langsung mengerjakan; dikonfirmasi dulu.

### SS-2 · Laporan impor yang bersih
**Layar:** Telegram, chat bot admin
**Cara:** jawab konfirmasi tadi dengan `ya`
**Harus terlihat:** "Data diterima" beserta jumlah dosen, ruang, dan mahasiswa siap.
**Kenapa:** satu perintah, seluruh data masuk.

### SS-3 · Laporan impor yang menemukan cacat  ⭐ penting
**Layar:** Telegram, chat bot admin
**Cara:** jalankan `python -m scripts.buat_dummy --cacat` lalu ketik `impor ulang sheet`
**Harus terlihat:** bagian yang menyebut **error rumus dikelompokkan jadi satu sebab**,
dan baris yang ditolak beserta alasannya.
**Kenapa:** ini pembeda yang paling gampang dimengerti orang non-teknis — admin
memperbaiki satu rumus, bukan mengejar ratusan mahasiswa satu per satu.

### SS-4 · Dosen mengisi ketersediaan dengan kalimat biasa  ⭐ penting
**Layar:** Telegram, chat bot dosen
**Cara:** kirim `maaf tanggal 26 saya ada rapat prodi seharian, tanggal 27 pagi juga tidak bisa`
**Harus terlihat:** balasan bot yang mengurai jadi daftar tanggal dan sesi, **beserta
tombol Benar / Ubah**.
**Kenapa:** inti nilai jual bot dosen. Ambil dua pesan sekaligus dalam satu frame
(pesan dosen di atas, balasan bot di bawah).

### SS-5 · Jadwal tersusun
**Layar:** Telegram, chat bot admin
**Cara:** ketik `susun jadwal`
**Harus terlihat:** baris **"Pemeriksa independen: 0 pelanggaran aturan keras"** dan
waktu penyusunan dalam detik.
**Kenapa:** ini kalimat yang dibacakan saat menjelaskan pemeriksa terpisah. Pastikan
baris itu tidak terpotong.

### SS-6 · Bot menjelaskan sebab
**Layar:** Telegram, chat bot admin
**Cara:** ketik `kenapa beban dosen AAA bisa sekian?` (sesuaikan kodenya dengan data dummy)
**Harus terlihat:** rincian membimbing berapa, menguji berapa, dan ketersediaannya.
**Kenapa:** memperlihatkan setiap angka bisa ditelusuri, bot tidak mengarang.

### SS-7 · Jadwal diterima dosen, satu pesan rekap  ⭐ penting
**Layar:** Telegram, chat bot dosen
**Cara:** dari sisi admin: `setujui jadwal` lalu `blast jadwal`
**Harus terlihat:** satu pesan berisi **daftar bernomor** seluruh sidang dosen itu,
dengan tombol Terima / Ada kendala per nomor.
**Kenapa:** ini permintaan langsung Bu Lathifah supaya bot tidak terbaca menyepam.

### SS-8 · Dosen menekan Terima dan menerima berkas kalender
**Layar:** Telegram, chat bot dosen
**Harus terlihat:** konfirmasi bot **dan berkas .ics yang terkirim** di frame yang sama.
**Kenapa:** hasil yang paling konkret bagi dosen; tinggal diklik masuk kalender.

### SS-9 · Berkas ekspor SIPETA
**Layar:** Excel
**Cara:** dari admin `ekspor jadwal ke sipeta`, lalu buka berkas hasilnya
**Harus terlihat:** baris header sebelas kolom dan beberapa baris isi.
**Kenapa:** ujung seluruh proses, dan bentuknya sama dengan template yang dipakai prodi.

---

## B. Bagus kalau ada — memperkuat bagian tanya jawab

### SS-10 · Bot menolak ekspor karena masih ada kendala
**Cara:** minta `ekspor sipeta` saat masih ada sidang berstatus kendala
**Harus terlihat:** penolakan beserta jumlah sidang yang belum beres.
**Kenapa:** memperlihatkan sistem menolak menghasilkan berkas yang terlihat resmi
padahal belum. Bagus untuk pertanyaan "apa yang terjadi kalau botnya salah".

### SS-11 · Dosen menyampaikan kendala
**Layar:** Telegram, chat bot dosen
**Cara:** tekan **Ada kendala**, lalu tulis `ada rapat fakultas mendadak, saya tidak bisa 27 agustus`
**Harus terlihat:** bot mengulang pemahamannya untuk dikonfirmasi.

### SS-12 · Jadwal disusun ulang, yang berubah ditandai
**Layar:** Telegram, chat bot admin
**Cara:** sesudah SS-11, ketik `susun jadwal`
**Harus terlihat:** kalimat berapa sidang yang **keluar sama persis dan tidak dikirimi
ulang**, dan daftar sidang yang **BERUBAH** beserta asalnya.
**Kenapa:** satu dosen berhalangan tidak membuat semua orang dijadwalkan ulang.

### SS-13 · Tab jadwal di spreadsheet admin
**Layar:** Google Sheets
**Cara:** dari admin `tulis jadwal ke sheet`, lalu buka tab PENJADWALAN
**Kenapa:** memperlihatkan sistem menulis ke tempat kerja admin yang sudah ada, bukan
memaksa pindah ke aplikasi baru.

### SS-14 · Daftar dosen yang belum mengisi
**Layar:** Excel
**Cara:** dari admin `buatkan daftar dosen yang belum mengisi`
**Harus terlihat:** kolom kontak dan dua kolom kosong di ujung untuk diisi admin.
**Kenapa:** bagian yang paling menghemat waktu admin.

### SS-15 · Bot mengingatkan admin duluan
**Cara:** ketik `apa yang perlu saya kerjakan sekarang`
**Kenapa:** memperlihatkan bot ikut menjaga proses, bukan cuma menunggu perintah.

---

## C. Untuk slide angka, bukan tangkapan chat

Tiga ini dari terminal, dan yang dipakai **angkanya**, bukan tampilannya. Boleh diketik
ulang jadi tabel di PPT supaya rapi.

### SS-16 · Seluruh alur lulus
```bash
python -m scripts.uji_alur
```
Ambil bagian penutupnya: `OK, seluruh alur Tahap 1 sampai 7 lulus`

### SS-17 · Pemeriksa independen menangkap pelanggaran buatan
```bash
cd ../solver && python -m penjadwal.pemeriksa
```
Ambil barisnya: `OK, pemeriksa menangkap 10 pelanggaran yang disuntikkan`

### SS-18 · Solver pada beban penuh
```bash
python -m penjadwal.solver
```
Ambil baris status, jumlah sidang, waktu, dan `0 pelanggaran dari 60 sidang`.

---

## Yang JANGAN masuk PPT

- Tangkapan layar berisi nama, NIM, email, atau nomor HP sungguhan.
- Isi berkas `laporan_impor.txt`, `kekurangan_dosen.csv`, atau ekspor dari data asli —
  semuanya memuat data sungguhan.
- Token bot, kunci API, atau isi berkas `.env`. Periksa lagi frame terminal sebelum
  dipakai; token Telegram sering ikut tercetak di baris awal.
- Nama dosen sungguhan di contoh kalimat kendala.

---

## Saran tata letak

Satu tangkapan per slide, diperbesar, dengan **satu kalimat** di bawahnya yang menyebut
apa yang harus dilihat. Jangan dua tangkapan berdampingan — huruf Telegram terlalu kecil
untuk diproyeksikan.

Untuk SS-3, SS-4, SS-5, SS-7 (yang bertanda ⭐), beri lingkaran atau sorotan pada baris
yang jadi intinya. Itu empat slide yang paling menentukan.
