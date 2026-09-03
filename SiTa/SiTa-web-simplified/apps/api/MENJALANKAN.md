# Menjalankan sendiri, tanpa menunggu GCP

Ditulis 16 Agustus 2026 untuk Ridwan, Fajri, Arya, dan Fairuz, setelah Pak Rifki meminta
pekerjaan ini dibagi.

**Tidak perlu menunggu migrasi GCP selesai.** Sebagian besar yang kalian butuhkan berjalan
di laptop sendiri dari hasil `git clone`, tanpa satu pun kunci, token, atau akses cloud.
Yang benar-benar butuh rahasia cuma kedua bot Telegram, dan untuk itu pun kalian sebaiknya
memakai bot buatan sendiri, bukan bot produksi.

```bash
git clone <repo>
cd sita/apps/api
python -m pip install -r requirements.txt
```

Python 3.12. Itu saja persiapannya.

---

## Tingkat 1 — Jalan langsung, tanpa apa pun

Empat perintah ini bekerja segera setelah `pip install`. Tidak menyentuh jaringan, tidak
menyentuh Telegram, tidak butuh `.env`, dan tidak mengubah apa pun di luar berkas uji.

```bash
cd apps/api
python -m scripts.uji_alur        # SELURUH alur Tahap 1 sampai 7, dari nol
python -m app.nlu.ketersediaan    # pengurai kalimat dosen
python -m app.importer            # validasi impor, 8 cacat yang harus tertangkap
python -m app.libur               # tanggal merah, dan solver benar-benar menolaknya

cd ../solver
python -m penjadwal.solver        # solver plus pemeriksa mandiri
python -m penjadwal.pemeriksa     # pemeriksa diuji dengan pelanggaran suntikan
python -m penjadwal.bench         # solver di beberapa ukuran, dengan waktu dan memori
```

**`uji_alur` yang paling berharga bagi penguji.** Tiap modul punya uji sendiri dan
semuanya lulus tetap tidak membuktikan apa pun tentang sambungan antar tahap, dan bug yang
paling memakan waktu di proyek ini semuanya ada di sambungan.

### Untuk Arya, pengukuran solver yang Pak Rifki minta

Angkanya sudah ada, jadi tidak perlu mengulang dari nol:

```bash
cd apps/solver
python -c "from penjadwal.bench import ukur; ukur((100,200,300,400,500,600))"
python -c "from penjadwal.bench import ukur_memori; ukur_memori()"
```

Yang pertama memberi status dan waktu per ukuran, yang kedua puncak memorinya. **Status
solver harus ikut dilaporkan, jangan waktunya saja**: `INFEASIBLE` selalu lebih cepat
daripada `OPTIMAL` dan akan terbaca seperti prestasi.

Bentuk instansnya sudah dikalibrasi ke periode sungguhan 16 Agustus; alasannya ada di
`docs/bentuk-periode-sidang.md`. Jangan memakai angka sebelum tanggal itu.

### Untuk Fairuz, NLU yang akan digabung

`app/nlu/ketersediaan.py` adalah pengurai aturan, dan `app/nlu/model.py` jalur modelnya.
Uji mandirinya jalan tanpa kunci API. Yang perlu diketahui sebelum menggabungkan: aturan
dijalankan lebih dulu dan menangani 82% kalimat, model hanya dipanggil untuk sisanya.

Pak Rifki meminta **kata kunci alur rapat dibedakan** dari alur sidang, supaya keduanya
tidak saling rebut kalimat.

---

## Tingkat 2 — Butuh berkas data sungguhan

Berkas `.xlsx` FIF **tidak ikut git**, dan itu disengaja: isinya nama, NIM, dan email
ratusan orang. Minta ke Iqbal bila memang diperlukan, dan jangan menaruhnya di mana pun
selain folder repo di laptop sendiri.

```bash
python -m scripts.ukur_korpus     # cakupan parser pada 951 jawaban dosen sungguhan
python -m scripts.periksa_sheet   # audit sheet plotting dan jadwal terbit
DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_riwayat   # cadangan C2
DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_xlsx      # data asli
python -m scripts.ukur_struktur   # solver pada struktur pembimbing sungguhan
```

**Urutannya mengikat.** `impor_riwayat` harus lebih dulu daripada `impor_xlsx`, atau
cadangan C2 tidak punya bahan dan jumlah mahasiswa layak terbaca 240 alih-alih 454. Itu
terjadi 15 Agustus dan menghabiskan satu hari kerja.

Keluaran ketiga skrip ini memuat NIM dan nama, semuanya gitignored. Jangan dikirim ke
grup, jangan dilampirkan ke paper.

---

## Tingkat 3 — Menjalankan botnya

Ini satu-satunya bagian yang butuh rahasia, dan **jangan memakai token produksi.**

Alasannya bukan kerahasiaan semata: `telegram_id` menempel pada bot, jadi dua orang
menjalankan bot yang sama akan saling mencuri pesan, dan gejalanya cuma "bot kadang tidak
menjawab". Buat bot sendiri, gratis dan dua menit:

1. Buka `@BotFather` di Telegram, kirim `/newbot`, ikuti langkahnya
2. Salin tokennya
3. Buat `.env` di `apps/api` berisi minimal:

```
TELEGRAM_BOT_TOKEN=token_bot_kamu_sendiri
ADMIN_TELEGRAM_IDS=id_telegram_kamu
```

`python -m app.config` mencetak apa yang terbaca **tanpa mencetak isinya**, dipakai untuk
memastikan `.env` terbaca.

```bash
python -u -m app.bot_dosen      # terminal 1, bot dosen
hermes -p admin gateway run     # terminal 2, bot admin
```

Tiga hal yang akan menghabiskan waktumu kalau dilupakan:

| | |
|---|---|
| **`-p admin` wajib** | tanpa itu Hermes memakai profil bawaan yang tokennya bot dosen |
| **jangan `hermes -z`** | mode itu tidak memuat MCP, bot admin menyala tanpa satu pun alat lalu **mengarang jawaban** |
| **`tool_search` harus `false`** | di `profiles/admin/config.yaml`, atau 31 alat kita tersembunyi di belakang pencarian |

### Data untuk demo

```bash
python -m scripts.buat_dummy           # data bersih, semua baris sah
python -m scripts.buat_dummy --cacat   # data yang sama plus 11 cacat sungguhan
```

Nama dan NIM-nya karangan, tapi **tata letak kolomnya persis** seperti berkas asli,
termasuk bagian yang menjengkelkan seperti dua kolom berjudul sama. Yang `--cacat` menyalin
cacat yang benar-benar ada di berkas FIF hari ini, bukan cacat yang dikarang.

Butuh Google Sheet sendiri dan service account yang bisa menulisinya. Minta ke Iqbal.

---

## Yang TIDAK perlu ditunggu

| | |
|---|---|
| migrasi GCP | tidak menghalangi apa pun di Tingkat 1 dan 2 |
| izin Secret Manager | sudah turun 16 Agustus, dan itu pun hanya untuk deploy |
| data SDM | hanya memengaruhi 23 dosen yang JFA-nya kosong |

**Jangan menunggu semuanya siap sebelum mulai menguji.** Yang paling menemukan hal tidak
terduga sejauh ini bukan uji otomatis, melainkan orang yang memakai botnya seperti admin
sungguhan memakainya, dan itu belum pernah terjadi satu kali pun.

Daftar uji manualnya ada di `docs/DAFTAR-UJI.md` bagian I.
