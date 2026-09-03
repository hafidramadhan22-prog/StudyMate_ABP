# Sinkron website dan Telegram: apa yang sudah ada, apa yang belum, dan cara mencobanya

Ditulis 22 Agustus 2026, sesudah memeriksa cabang `website-sita` commit `d2cf46e` milik
Hafid dan membandingkannya baris demi baris dengan sistem yang berjalan di `main`.

Iqbal minta tiga hal: teknisnya bagaimana, implementasinya bagaimana, dan eksekusinya
bagaimana, dengan syarat dicoba di laptop lebih dulu. Dokumen ini menjawab ketiganya,
tapi ada satu temuan yang harus dibaca lebih dulu karena mengubah arti seluruh
pertanyaannya.

> **Keputusan final Pak Rifki 28 Agustus:** Web Scheduling pindah ke repo baru. Kedua
> aplikasi tetap memakai database jadwal berbeda. Yang dibagi hanya login/identitas dan
> direktori dosen (`code`, `name`, `active`); availability serta jadwal tidak dibagi.
> Admin Web Scheduling dibuat lengkap untuk domain web. Lihat
> [ADR keputusan final](ADR-WEB-SCHEDULING-2026-08-28.md).

---

## 1. Temuan yang mengubah segalanya: kedua cabang tidak punya leluhur bersama

```
git merge-base --all origin/main origin/website-sita
(kosong)
```

Perintah itu tidak mengembalikan apa-apa. Artinya bukan "sedikit berbeda" dan bukan
"ketinggalan jauh". Artinya **kedua cabang adalah dua sejarah yang sama sekali terpisah
di dalam satu repositori yang sama.**

| | `main` | `website-sita` |
|---|---|---|
| Commit akar | `f12d066`, 15 Juli, watchsss | `0b6357d`, 17 Juli, hafid ramadhan |
| Jumlah commit | 239 | 7 |
| Commit terakhir | 22 Agustus | 22 Agustus |
| Leluhur bersama | **tidak ada satu pun** | |

**Konsekuensinya:** `git merge` bukan pilihan, dan bukan karena akan konflik. Ia akan
mencoba menggabungkan dua pohon yang tidak pernah berhubungan, dan tiap berkas dengan
nama sama akan tercatat sebagai konflik total. Yang bisa dilakukan namanya **port**,
memindahkan bagian yang dipilih dengan sadar, bukan merge.

### Dan keduanya memodelkan produk yang berbeda

Ini yang lebih penting daripada soal git. Nama berkasnya sama, isinya bukan soal yang
sama.

| | `main`, yang berjalan di produksi | `website-sita` |
|---|---|---|
| Yang dijadwalkan | **sidang TA**: mahasiswa, penguji, pembimbing, periode | **meeting umum** gaya crab.fit |
| Tabel inti | `dosen`, `mahasiswa`, `periode`, `ketersediaan`, `jadwal`, `sesi` | `users`, `meetings`, `meeting_participants`, `availability_rules` |
| Identitas dosen | `dosen.kode` + `dosen.telegram_id` | `users.id` + `users.lecturer_code` + tabel `telegram_accounts` |
| Penyusun jadwal | CP-SAT OR-Tools + pemeriksa independen | tidak ada, meeting dibuat manual |
| Bentuk backend | dua proses Telegram + MCP server, **tanpa server HTTP** | FastAPI penuh dengan 25+ endpoint |
| Basis data | SQLite di laptop, Postgres di Cloud SQL | SQLite `sita.db` |

Tidak ada `periode`, `mahasiswa`, `sidang`, atau solver di sisi Hafid. Tidak ada `users`,
`session`, atau endpoint HTTP di sisi kita. **Keduanya bukan dua bagian dari satu sistem,
melainkan dua sistem yang kebetulan bernama sama dan memakai bot yang sama.**

Ini bukan kritik terhadap kerja Hafid. Ia membangun persis yang ditugaskan sejak 30 Juli,
yaitu website gaya crab.fit, dan itu memang produk yang berbeda dari penjadwal sidang.
Yang perlu diputuskan sekarang adalah apakah keduanya akan jadi satu, dan itu keputusan
Pak Rifki, bukan keputusan teknis.

---

## 2. Yang Hafid sudah bangun, dan rancangannya benar

Mekanisme di tangkapan layar WhatsApp itu **bukan rencana, ia sudah ada kodenya** di
`apps/api/app/telegram_login.py` dan sudah punya endpoint.

| Bagian | Tempatnya |
|---|---|
| Buat challenge | `POST /auth/telegram/challenges` |
| Web menanyakan status | `POST /auth/telegram/challenges/status` |
| Tukar jadi session cookie | `POST /auth/telegram/challenges/complete` |
| Bot menerima deep link | `t.me/<bot>?start=login_<challenge_token>` |
| Profil sesudah masuk | `GET /me` |

Alur statusnya: `pending` lalu `awaiting_code` lalu `awaiting_otp` lalu `verified` lalu
`consumed`, dengan `expired` sebagai jalan buntu.

**Keamanannya sudah dipikirkan, dan ini perlu disebut karena bagian inilah yang paling
sering dibuat asal.** Yang saya periksa di kodenya:

- `challenge_token`, `browser_token`, dan `otp` **ketiganya disimpan sebagai hash**, bukan
  nilai aslinya
- Ada `browser_token` terpisah dari `challenge_token`, jadi session hanya diberikan ke
  browser yang memulai. Orang yang mencuri deep link tidak mendapat session
- Kedaluwarsa 5 menit (`SITA_TELEGRAM_LOGIN_MINUTES`), percobaan OTP dibatasi 5 kali
- Challenge yang sudah dipakai ditandai `consumed` dan ditolak kalau dipakai lagi
- Kalau akun Telegram lain membuka challenge milik orang lain, ditolak

Arah OTP-nya juga benar: **angka tampil di browser, diketik ke bot.** Itu membuktikan
orang yang memegang browser adalah orang yang memegang akun Telegram. Saya tidak
menyarankan mengubah apa pun dari rancangan ini.

Hafid juga sudah menulis dua dokumen ujinya sendiri,
`apps/web/docs/12-TEST-SINKRONISASI-TELEGRAM-WEB.md` dengan 18 test case dan
`13-SKENARIO-E2E-DOSEN-WEB-TELEGRAM.md`, plus uji otomatis di `apps/api/tests/test_api.py`
yang memakai fake Telegram client sehingga tidak menyentuh Telegram sungguhan.

---

## 3. Tiga hal yang akan menggagalkan percobaan di laptop, dan semuanya bisa dihindari

### 3.1 Tabrakan token bot, dan ini yang paling berbahaya

`apps/web/.env.example` di cabang itu berisi:

```
VITE_TELEGRAM_BOT_USERNAME=sita_chatbot
```

`sita_chatbot` adalah **bot dosen produksi kita.** Dan `.env.example` di akarnya menyebut
`SITA_TELEGRAM_BOT_USERNAME=sita_chatbot` juga.

Kalau `app/telegram_polling.py` miliknya dijalankan dengan token bot itu sementara
`app/bot_dosen.py` kita juga jalan, keduanya memanggil `getUpdates` pada bot yang sama.
Telegram hanya mengizinkan satu pembaca. Yang terjadi:

- Telegram mengembalikan **409 Conflict** ke salah satunya, bergantian
- Pesan dosen **dicuri bergantian** oleh dua proses, jadi sebagian dijawab bot yang salah
  dan sebagian hilang
- Gejalanya bukan galat yang jelas, melainkan balasan yang kadang datang kadang tidak

Kode Hafid sendiri sudah menyiapkan pesan untuk 409, jadi dia menyadari kemungkinannya.
README kita juga sudah melarangnya sejak lama di bagian **Menjalankan di laptop**:
*"Pakai botmu sendiri, jangan token produksi."*

Ada satu lagi yang lebih halus. `telegram_polling.py` memanggil **`deleteWebhook`** sebelum
mulai. Selama produksi memakai polling, itu tidak berakibat apa-apa. Begitu bot dosen
pindah ke webhook di Cloud Run, satu kali menjalankan skrip itu dengan token produksi akan
**melepas webhook produksi tanpa memberi tahu siapa pun**, dan bot berhenti menjawab sampai
ada yang sadar.

**Jalan keluarnya satu baris:** buat bot sendiri lewat `@BotFather`, dan isi
`SITA_TELEGRAM_BOT_TOKEN` serta kedua `..._BOT_USERNAME` dengan bot itu. Kode Hafid sudah
memeriksa kecocokan token dan username lewat `getMe` dan berhenti kalau tidak cocok, jadi
salah isi akan ketahuan langsung, bukan diam-diam.

### 3.2 Jangan `git checkout website-sita` di folder kerja yang sekarang

Kedua cabang punya `apps/api` dengan isi yang sama sekali berbeda. Checkout akan
**mengganti seluruh `apps/api` kita** dengan miliknya. Berkas yang di-gitignore seperti
`.env` dan `struktur.db` akan tetap tinggal di sana, jadi folder itu akan terlihat
setengah benar, dan perintah kita seperti `python -m scripts.uji_alur` akan gagal dengan
pesan yang tidak menunjuk sebabnya.

Pakai worktree, yang memberi folder terpisah tanpa clone ulang:

```bash
git worktree add ../sita-web website-sita
```

Menghapusnya nanti: `git worktree remove ../sita-web`.

### 3.3 README-nya menyebut `C:\sijadwal`, dan folder itu tidak ada

README web dan pesan galat di `telegram_polling.py` menyebut `C:\sijadwal\.env`. Itu jalur
di laptop Hafid, bukan di sini. Abaikan, dan pakai jalur worktree di atas.

---

## 4. Menjalankan di laptop

**Sudah dipasang 22 Agustus, jadi bagian ini cara MENJALANKAN, bukan cara memasang.**
Worktree, venv, dependensi Python, dependensi npm, dan kedua berkas `.env` sudah jadi.

| | |
|---|---|
| Kode web | `../sita-web`, worktree di cabang `web-login-sita` |
| Basis data web | `../sita-web/apps/api/sita.db`, SQLite, terpisah dari punya sidang |
| Rahasia bersama | sudah dibuat dan sudah cocok di kedua `.env` |
| Bot dosen | `@sijadwal_ai_bot`, bot laptop yang sudah ada. **Bukan** `@sita_chatbot` |

### Menyalakan, dan urutannya

Tiga jendela terminal, dan **masing-masing tetap terbuka selama dipakai.** Perintahnya
tidak selesai lalu kembali ke prompt; ia memang menempel sampai dihentikan.

Urutannya penting satu arah saja: **API web paling dulu.** Website memanggilnya waktu
halaman login dibuka, dan bot memanggilnya waktu tautan diketuk. Kalau ia belum hidup,
website menampilkan galat dan bot menjawab "website sedang tidak bisa dihubungi".

**Terminal 1, API web.** Ini yang paling dulu.

```powershell
cd C:\KPINTERNAL\paket\repo\sita-web\apps\api
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Tandanya jadi: `Uvicorn running on http://127.0.0.1:8000`. Memastikannya dari terminal
lain: `curl http://127.0.0.1:8000/health` menjawab `{"status":"ok",...}`.

**Terminal 2, website.**

```powershell
cd C:\KPINTERNAL\paket\repo\sita-web\apps\web
npm run dev
```

Tandanya jadi: `Local: http://localhost:5173/`.

**Terminal 3, bot dosen.** Paling akhir, dan **jalankan dari repo `sita`, bukan
`sita-web`.**

```powershell
cd C:\KPINTERNAL\paket\repo\sita\apps\api
python -u -m app.bot_dosen
```

Tandanya jadi: `Bot dosen jalan: @sijadwal_ai_bot.` **Kalau yang tertulis nama bot lain,
hentikan segera** dan periksa `TELEGRAM_BOT_TOKEN` di `.env`, karena itu berarti botnya
bukan yang dimaksud tautan.

Sesudah ketiganya hidup, buka <http://localhost:5173>.

### Mematikan

**Ctrl+C di tiap terminal**, urutannya bebas. Tidak ada yang perlu dibersihkan dan tidak
ada data yang hilang; ketiganya menyimpan ke berkas.

Kalau terminalnya sudah keburu ditutup dan prosesnya masih jalan di belakang, ini
menghentikan ketiganya sekaligus lewat port dan nama modulnya, bukan lewat nama program,
supaya tidak ikut mematikan Python lain yang sedang kamu pakai:

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*app.bot_dosen*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

### Satu perintah yang JANGAN dijalankan

```
python -u -m app.telegram_polling      # milik cabang web, di ../sita-web
```

Itu bot milik web, dan susunan ini tidak memakainya. Menjalankannya berarti dua proses
membaca satu bot Telegram, lalu pesan dosen dicuri bergantian dan sebagiannya hilang.
Gejalanya bukan galat, melainkan balasan yang kadang datang kadang tidak. Lihat bagian 3.1.

### Memeriksa keempat berkas .env sekaligus

```bash
cd apps/api && python -m app.config
```

Ada **empat** berkas `.env`, dan dua di antaranya milik program lain sehingga nama
variabel maupun letaknya bukan kita yang menentukan:

| Berkas | Dibaca | Isinya |
|---|---|---|
| `sita/.env` | kode kita | token bot **dosen**, SMTP, Sheet, `WEB_API_*` |
| profil admin Hermes | **Hermes** | token bot **admin**, `TELEGRAM_ALLOWED_USERS` |
| `sita-web/.env` | API web | basis data web, `SITA_SERVICE_TOKEN` |
| `sita-web/apps/web/.env` | **Vite, ikut ke browser** | alamat dan path saja |

**Menyatukannya tidak mungkin, dan alasannya bukan selera.** Dua berkas pertama sama-sama
memakai nama `TELEGRAM_BOT_TOKEN` dengan nilai berbeda, dan satu berkas tidak bisa
memegang dua nilai untuk satu nama. Berkas keempat ikut terkompilasi ke dalam bundel
browser, jadi menaruh rahasia di sana sama dengan menerbitkannya.

Perintah di atas mencetak keempatnya, jumlah kuncinya, mana yang wajib tapi kosong, dan
lima pemeriksaan silang yang **gagalnya tidak pernah bersuara**: rahasia bersama tidak
cocok, kedua bot memakai token yang sama, web ikut memegang token bot, nama bot berbeda
antara API dan browser, dan alamat API berbeda dilihat dari bot dan dari browser.

Nilainya tidak pernah dicetak, cuma "terisi" atau "KOSONG". Di mesin yang tidak memasang
website, pemeriksaan yang menyangkut web dilewati dan disebut dilewati, bukan ditandai
salah.

`python -m app.config --uji` membuktikan tiap pemeriksaan itu **bisa gagal**, dengan
merusak satu hal pada satu waktu. Laporan yang selalu menjawab OK lebih berbahaya
daripada tidak ada laporan.

### Membuktikannya tanpa Telegram

```bash
cd apps/api && python -m scripts.uji_login_web
```

Ia memanggil `dosen_bot.tangani` langsung, fungsi yang sama persis yang dipanggil bot
waktu Telegram mengirim pesan sungguhan, lalu memeriksa sepuluh langkah berurutan sampai
`/me` menjawab dengan nama dosen yang benar. Syaratnya cuma terminal 1 sudah jalan.

### Yang harus dilakukan sendiri, dan cuma satu

Dosen yang dipakai menguji **harus sudah tertaut** di basis data sidang, karena persis
itu yang dijadikan bukti. Kalau `telegram_id` Anda belum ada di tabel `dosen`, bot akan
menolak dan menyebutkan caranya. Menautkan lewat bot: kirim kode dosen 3 huruf, lalu
masukkan kode yang datang ke email.

### Kalau ingin memasangnya ulang dari nol

```bash
git worktree add -b web-login-sita ../sita-web origin/website-sita
cd ../sita-web/apps/api && python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
cd ../web && npm install
```

Lalu isi `../sita-web/.env` dengan `SITA_SERVICE_TOKEN` dan
`SITA_TELEGRAM_BOT_USERNAME`, dan `.env` repo sidang dengan `WEB_API_URL` serta
`WEB_API_TOKEN` yang nilainya sama dengan `SITA_SERVICE_TOKEN`.

**`SITA_TELEGRAM_BOT_TOKEN` di sisi web dibiarkan KOSONG dengan sengaja.** Web tidak
menjalankan bot sendiri di susunan ini, dan mengisinya berarti dua proses membaca satu
bot lalu saling mencuri pesan dosen. Lihat bagian 3.1.

## 5. Sesudah jalan: yang DIPUTUSKAN, dan batasnya

**Diperbarui oleh keputusan Pak Rifki 28 Agustus: dua aplikasi terpisah yang berbagi
login/identitas dan direktori dosen saja.** Jadwal dan availability tetap terpisah.

Alasannya beliau sebut sendiri sesudah membaca keenam TANYA yang muncul dari penggabungan
penuh: **tiap jawaban menambah kerumitan, dan belum tentu itu yang diminta.** Keenamnya
dicatat sebagai TANYA-55 sampai TANYA-60 di `alur-jadwal.md` dan akan ditanyakan ke Pak
Rifki di meet berikutnya, bukan dijawab sendiri sekarang.

### Yang dibagi, dan hanya ini

Satu: **identitas dosen.** Sumbernya tabel `dosen` kita, karena ia memegang 184 dosen
sungguhan yang identitas Telegram-nya sudah dibuktikan lewat OTP email, dan itu bukti yang
lebih kuat daripada kode dosen tiga huruf yang bukan rahasia. Hafid sendiri menulis di
README-nya bahwa penautan pertama di produksi tetap butuh OTP email atau aktivasi admin,
jadi kita sudah punya persis yang dia butuhkan.

Dua: **direktori dosen terbatas.** Sisi sidang mendorong snapshot versi 1 yang hanya
memuat `code`, `name`, dan `active`. Snapshot idempotent, memakai service token, disimpan
di tabel terpisah, dan tidak membuat akun web secara otomatis.

Selain dua hal itu **tidak ada.** Ketersediaan tidak dibagi, jadwal tidak dibagi,
kalender tidak dibagi, dan tidak ada query lintas database.

### Harga keputusan ini, dan ia nyata

**Seorang dosen bisa punya rapat dan sidang di jam yang sama, dan tidak ada satu pun bagian
sistem yang akan mencegahnya.** Itu bukan kelalaian melainkan akibat langsung dari memilih
dua aplikasi terpisah, dan ia berlaku sampai TANYA-55 dijawab.

Prinsip 4 di `CLAUDE.md` mengatakan bentrok jadwal adalah batasan mutlak. Yang tetap dijaga
adalah maknanya yang lama, yaitu **tidak ada dosen di dua sidang sekaligus**. Bentrok
dengan rapat berada di luar jangkauan sistem sidang selama kedua aplikasi terpisah, dan itu
harus disebut waktu menjelaskan ke Pak Rifki, bukan ditemukan beliau sendiri di demo.

### Dan satu hal yang membuat peluncurnya belum perlu dibuat

**Sisi sidang tidak punya antarmuka web sama sekali.** Ia dijalankan lewat dua bot Telegram
dan satu Google Sheet, dan tidak ada satu pun halaman yang bisa dituju tombol "Sidang".

Jadi peluncur dua pilihan itu, untuk sekarang, cuma punya satu tujuan yang benar-benar ada.
**Bangun peluncurnya nanti, waktu ada yang kedua untuk diluncurkan.** Yang dikerjakan
sekarang cukup: web Hafid memakai login kita.

### Dan karena itu, login di sisi kita tidak perlu OTP sama sekali

Ini bagian yang membuat pekerjaannya kecil. Hafid butuh OTP karena `telegram_accounts`
miliknya mungkin belum berisi apa-apa saat dosen menekan tombol. Di sisi kita,
`dosen.telegram_id` **sudah terisi** begitu dosen menyelesaikan verifikasi email, dan itu
sudah berjalan di produksi.

Jadi alurnya menyusut jadi:

1. Web membuat challenge, menampilkan tombol yang membuka `t.me/<bot>?start=web_<token>`
2. Dosen menekannya. `dosen_bot.py` **sudah menangani deep link `?start=<token>`**, jadi
   tidak ada mekanisme baru yang perlu dibuat di bot
3. Bot mencari `Dosen` berdasarkan `telegram_id` pengirim. Ketemu dan aktif, challenge
   langsung `verified` dengan `dosen.kode` terisi
4. Kalau `telegram_id`-nya belum dikenal, bot menjalankan **alur verifikasi yang sudah
   ada**, yaitu kode dosen lalu OTP email, lalu menandai challenge verified
5. Web melihat perubahan status, menukarnya jadi session cookie

**Sekali ketuk untuk dosen yang sudah tertaut, dan tidak ada OTP baru yang dibuat**,
karena pembuktiannya sudah terjadi sekali dan tercatat.

### Yang benar-benar dibangun, dan rancangan awal di atas ternyata salah arah

**Dokumen ini sempat menyebut satu tabel `login_web` plus tiga endpoint di sisi kita.
Waktu kodenya dibaca sungguhan, itu ternyata membangun ulang yang sudah ada.** Web sudah
punya tabel challenge, endpoint status, penukaran session, `/me`, dan seluruh dashboard
yang berdiri di atas session itu. Menaruh session kedua di sisi sidang berarti satu dosen
punya dua session, dan halaman rapat tetap tidak terbuka karena datanya memang ada di
sana, bukan di sini.

Jadi arahnya dibalik. Web tetap memiliki login dan session-nya sendiri; bot sidang cuma
memberi tahu siapa yang mengetuk.

| Sisi | Yang ditambahkan |
|---|---|
| Sidang | `app/login_web.py`, satu cabang deep link di `dosen_bot.py`, dua nilai `.env` |
| Web | satu endpoint server ke server, satu fungsi verifikasi, `otp` dikosongkan |

**Nol tabel baru. Nol endpoint baru di sisi sidang.** FastAPI juga tidak jadi dipasang
lagi, karena tidak ada satu pun endpoint yang perlu dilayani dari sini.

Arah panggilannya satu, dan itu disengaja: **bot memanggil web, web tidak pernah memanggil
bot.** Artinya bot tidak perlu alamat publik, tidak perlu hidup lebih dulu, dan web tidak
perlu tahu bot ada di mana.

### Yang menjaganya

| Jalan gagal | Yang terjadi |
|---|---|
| Rahasia bersama salah atau kosong | endpoint web MATI, 403 atau 503. Gagal yang aman: tidak ada yang bisa masuk, bukan semua orang bisa |
| Telegram belum tertaut | bot menolak dan menyebut cara menaut. **Tidak ada apa pun yang dikirim keluar** |
| Dosen nonaktif | ditolak, juga sebelum dikirim |
| Challenge kedaluwarsa atau bekas | web menolak, kalimatnya diteruskan bot apa adanya ke dosen |
| Web mati | bot menjawab dengan sebabnya, bukan diam dan bukan melempar galat |

Alur kode dosen plus OTP milik web **tidak dihapus.** Ia mati sendiri begitu
`SITA_SERVICE_TOKEN` diisi, dan hidup lagi kalau dikosongkan, tanpa migrasi apa pun.

### Dua jebakan yang cuma ketahuan karena dijalankan sungguhan

Keduanya lolos dari uji satuan di kedua sisi, dan keduanya gagal diam-diam.

**`env_prefix` menelan nama field.** Setelan web memakai prefiks `SITA_`, jadi field
bernama `sita_service_token` dicari sebagai `SITA_SITA_SERVICE_TOKEN` dan selamanya
kosong, tanpa satu pun galat. Akibatnya seluruh jalur baru mati sambil terlihat terpasang.
Diperbaiki dengan alias eksplisit.

**Pembuatan challenge menuntut token bot.** Di jalur ini botnya milik sistem sidang dan
berjalan di proses lain, jadi web memang tidak memegang tokennya dan tidak boleh. Syaratnya
diperbaiki jadi username bot, bukan token.

---

## 6. Urutan kerja

| | Apa | Keadaan |
|---|---|---|
| 1 | Worktree, venv, dependensi, kedua `.env` | **selesai 22 Agustus** |
| 2 | `app/login_web.py` dan cabang deep link `web_<token>` di sisi sidang | **selesai** |
| 3 | Endpoint verifikasi server ke server di sisi web | **selesai** |
| 4 | Halaman login berhenti meminta OTP di jalur ini | **selesai** |
| 5 | Uji: 6 di `login_web`, 2 di sisi web, 10 langkah ujung ke ujung | **selesai, semuanya hijau** |
| 6 | Iqbal mencobanya sendiri lewat Telegram sungguhan | menunggu |
| 7 | Kirim cabang `web-login-sita` ke Hafid | sesudah 6 |
| 8 | Konfirmasi repo, batas data, dan admin ke Pak Rifki | **selesai 28 Agustus** |

**Peluncur dua pilihan TIDAK ada di daftar ini**, dan itu disengaja. Lihat bagian 5: sisi
sidang belum punya halaman web yang bisa dituju, jadi peluncurnya belum punya tujuan kedua.

**Langkah 8 tidak menahan yang lain.** Keenam TANYA itu soal berbagi data, dan yang sudah
dikerjakan cuma berbagi login.

---

## 7. Yang masih terbuka

Enam pertanyaan berbagi data sudah pindah ke `alur-jadwal.md` sebagai **TANYA-55 sampai
TANYA-60**, lengkap dengan jawaban yang kami pilih untuk tiap satunya. Dokumen ini tidak
mengulangnya.

Dua yang tidak masuk ke sana karena bukan wilayah Pak Rifki:

- **Repo tujuan sudah diputuskan:** `TelU-FKI/SiTa-Web-Scheduling`. Migrasi harus berasal
  dari fresh clone dan menjaga history `apps/web` serta `apps/web-api`; workspace lokal
  yang bukan git root tidak boleh dipakai untuk commit.
- **Siapa yang menjalankan web-nya di produksi, dan di mana?** VM `sita-admin` sekarang
  `e2-medium` dan sudah memuat dua bot plus solver. Menambah uvicorn dan berkas statis
  mungkin muat, tapi itu belum diukur

## 8. Tambahan 25 Agustus: kedua sisi kini ada di repo ini, dan jalurnya sudah jalan

Cabang `website-sita` sudah masuk ke repo ini sebagai `apps/web` + `apps/web-api`. Versi
yang tergabung TIDAK membawa endpoint verifikasi yang bagian 2 dan 6 sebut selesai — itu
hanya hidup di worktree `web-login-sita`. Yang hilang itu kini dibangun di tempatnya:

| Sisi | Berkas |
|---|---|
| Web | `apps/web-api/app/sita_login.py`, tabel `sita_login_challenges`, endpoint `/auth/sita/challenges{,/status,/complete}` dan `/integrations/sita/telegram-login/verify` |
| Sidang | tidak berubah; `login_web.py` adalah kontraknya |

Dua keputusan baru di sesi ini: **tanpa provisioning** (dosen tanpa baris `users` yang
cocok ditolak dengan pesan menghubungi admin, bukan dibuat diam-diam), dan challenge yang
dimulai dari halaman profil **terbinding ke akun yang sedang login** sehingga tombol
profil "Sambungkan ke SiTa Bot Telegram" menautkan tanpa membuat session kedua.

Peringatan §3.1 kini berlaku di dalam satu repo juga: `SITA_TELEGRAM_BOT_TOKEN` di `.env`
root sengaja dikosongkan. Jangan isi dengan token bot dosen selama `app.bot_dosen`
berjalan, kecuali `telegram_polling.py` web memakai bot lain.
