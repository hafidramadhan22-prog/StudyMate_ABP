# SiTa

> **Keputusan dosen pembimbing 28 Agustus 2026:** produk meeting **Web Scheduling**
> dipindahkan ke repo baru `TelU-FKI/SiTa-Web-Scheduling`. Jadwal web dan jadwal sidang
> tetap memakai database berbeda; hanya login/identitas serta direktori kode-nama dosen
> yang dibagikan. Keputusan dan batas implementasinya ada di
> [ADR Web Scheduling](docs/ADR-WEB-SCHEDULING-2026-08-28.md).

> Branch `website-sita` menambahkan website SiTa tanpa mengganti backend bot yang
> sudah ada. Frontend berada di `apps/web`, sedangkan backend khusus website berada
> di `apps/web-api`. Keduanya dirancang terhubung ke satu bot Telegram SiTa serta
> kalender Google atau Microsoft Teams milik dosen.

Sistem penjadwalan sidang Tugas Akhir untuk Fakultas Informatika, Telkom University. Admin prodi mengirim data lewat Telegram, bot mengumpulkan ketersediaan dosen, solver menyusun jadwal tanpa bentrok, hasilnya ditulis ke Google Sheet milik admin untuk disetujui, lalu dikonfirmasi ke dosen dan diekspor ke SIPETA.

> Tim KP 2026, satu tim dengan empat jalur kerja. **Semua keputusan tercatat di `docs/DEVELOPMENT_PLAN.md`. Jangan menyimpang diam-diam.**
>
> Landasan sistem (bahasa Indonesia): [alur-jadwal.md](docs/alur-jadwal.md) di `docs/`. **Baca ini dulu sebelum yang lain.** Dokumen di `docs/` adalah turunannya dalam bahasa Inggris.

## Alur sistem

```mermaid
flowchart LR
    A["1. Admin kirim data<br/>(link sheet + rentang tanggal)"] --> B["2. Blast ketersediaan<br/>ke dosen + reminder"]
    B --> C["3. Solver CP-SAT<br/>susun jadwal"]
    C --> D["4. Tulis ke Google Sheet<br/>+ approval admin"]
    D --> E["5. Blast jadwal ke dosen<br/>Terima / Ada kendala"]
    E -->|kendala| F["6. Cari pengganti<br/>approve, blast ulang"]
    F --> E
    E --> G["7. Ekspor SIPETA"]
```

## Status

Diperbarui **19 Agustus 2026**.

> **Namanya SiTa, kepanjangannya Sistem Sidang Akademik.** Berganti dari SIJADWAL pada
> 12 Agustus. Bot produksi sekarang **`@sita_chatbot`** (dosen) dan
> **`@AdmSita_chatbot`** (admin), keduanya berjalan di GCP. Bot lama
> `@sijadwal_ai_bot` dan `@sijadwal_ai_admin_bot` masih ada di laptop pengembang dengan
> token berbeda, dan **tidak boleh dipakai untuk menguji**: basis datanya lain.

**Kedua bot tayang di GCP sejak 19 Agustus.** Satu VM di Jakarta, Cloud SQL Postgres, dan
model dipanggil ke Vertex AI Singapura tanpa satu pun kunci penyedia luar tersimpan di
mesin. Cara menyalakan, mematikan, dan memeriksanya ada di bagian **Menjalankan di GCP**.

| Fase | Isi | Status |
|---|---|---|
| Uji arsitektur | Hermes lawan solver untuk penjadwalan | ✅ 27 Jul: CP-SAT menang telak, 120/120 dalam 2,7 detik lawan 1/120 dalam 4,6 menit |
| M1 | Impor data, validasi, onboarding dosen | ✅ termasuk verifikasi OTP lewat email |
| M2 | Blast ketersediaan, parsing jawaban, reminder | ✅ parser aturan menangani **82%** dari 951 jawaban sungguhan diukur menyeluruh, **92%** bila diukur per periode dengan jendela masing-masing |
| M3 | Solver produksi, penanganan infeasible | ✅ dengan pemeriksa independen, penyebut sebab, dan **jadwal sebagian** kalau sebagian mahasiswa mustahil |
| M4 | Tulis ke Sheet, approval, blast jadwal | ✅ dua arah: editan tangan admin terbaca balik dan diperiksa |
| M5 | Dispute, undangan kalender, ekspor | ✅ ekspor SIPETA terpasang 5 Agu. Alur dispute diaudit menyeluruh 10 Agu: **15 lubang ditemukan dan ditutup** |
| M6 | Uji menyeluruh, ukur kriteria sukses, handover | 🟡 uji otomatis lengkap, **uji oleh orang lain baru mulai 20 Agustus** |
| Deploy | Kedua bot di GCP | ✅ 19 Agu |

### Yang sudah terukur, bukan diperkirakan

| Apa | Angka | Cara mengulang |
|---|---|---|
| Menyusun jadwal satu periode sungguhan | **2,1 detik, 422 MB** | `cd apps/solver && python -m penjadwal.bench` |
| Bentuk periode sungguhan | **201 sampai 227 mahasiswa, 12 sampai 15 hari kerja, 184 dosen, 25 ruang** | `bentuk-periode-sidang.md` |
| Parser ketersediaan | **81,8%** dari 951 jawaban sungguhan | `python -m app.nlu.ketersediaan` |
| Panggilan model lewat Vertex | **0,5 sampai 0,9 detik** per kalimat | di VM, lihat bagian GCP |
| Riwayat menebak penguji | **tidak lebih baik daripada acak** | `python -m scripts.ukur_cadangan` |

> **Angka lama yang sudah TIDAK berlaku, dan jangan dikutip lagi.** README ini pernah
> menulis "penjadwalan 437 mahasiswa, 44 detik, 398 MB". Bentuk uji itu memakai satu dosen
> untuk 2,2 mahasiswa, sementara periode sungguhan hampir satu banding satu. Ia mengukur
> instans yang tidak pernah terjadi di FIF. Begitu pula **51/52 pilihan alat bot admin**:
> itu diukur pada model dan jumlah alat yang keduanya sudah berganti.

### Yang menahan sekarang

Berbeda dari yang tertulis di sini seminggu lalu: **pekerjaan kode kembali jadi jalur
utama**, karena jawaban yang dulu ditunggu sudah datang.

- **Longgarkan aturan calon penguji.** Bu Lathifah menjawab 19 Agustus bahwa daftar calon
  itu usulan, bukan ikatan. Sekarang satu mahasiswa yang buntu membuat seluruh periode
  ditolak, dan itu yang menahan periode sungguhan
- **Bagi admin per prodi**, disepakati kedua supervisor 19 Agustus. Sengaja sesudah pengujian,
  karena menyentuh hampir semua alat sekaligus
- **Uji oleh Ridwan dan Fajri**, 20 Agustus. Semua bukti sejauh ini datang dari program,
  atau dari orang yang menulis programnya
- **Status kepegawaian kosong untuk seluruh 184 dosen.** Aturannya baru datang 19 Agustus,
  izin belajar tetap menguji dan tugas belajar tidak, dan kolomnya sudah disiapkan sejak 31
  Juli. Yang kurang cuma isinya

Urutan kerjanya di [LANGKAH-BERIKUTNYA.md](docs/LANGKAH-BERIKUTNYA.md), daftar uji manual di
[DAFTAR-UJI.md](docs/DAFTAR-UJI.md).

## Siapa mengerjakan apa

Empat jalur kerja pernah direncanakan di awal KP. Yang benar-benar terjadi berbeda, dan
tabel ini mengikuti isi repo, bukan rencananya: dari 130+ commit, hampir seluruhnya dari satu orang.

| Orang | Mengerjakan |
|---|---|
| Iqbal | kedua bot: `apps/api`, `apps/solver`, dan dokumen |
| Ridwan | pengujian, dan tabel daftar uji ([DAFTAR-UJI.md](docs/DAFTAR-UJI.md)) |
| Galuh, Arya | proposal penelitian, bukan kode |
| Hafid, Fairuz | website gaya crab.fit: `apps/web`, baru dokumen arsitektur |

Pembagian ini ditetapkan Pak Rifki secara lisan di meet 30 Juli, dan menggantikan
pembagian per kelompok J3/J4/J8 yang tidak pernah dipakai.

## Menjalankan di laptop

Tidak perlu Docker, tidak perlu Ollama, tidak perlu migrasi. Basis datanya SQLite dan
dibuat sendiri saat bot start. Keduanya masih ada di repo untuk penerapan nanti.

```bash
git clone git@github.com:watchsss/SiTa.git
cd SiTa
cp .env.example .env                # lalu isi, lihat tabel di bawah
cd apps/api
pip install -r requirements.txt
```

Yang wajib diisi di `.env` supaya bot bisa start:

| Kunci | Dari mana | Wajib? |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | **botmu sendiri** lewat `@BotFather`, bukan token produksi | ya |
| `OPENROUTER_API_KEY` | openrouter.ai | tidak, kalau `NLU_OFFLINE=1` |
| `SMTP_USER`, `SMTP_PASSWORD` | Gmail app password | cuma untuk verifikasi email |
| `SHEET_ID`, `GOOGLE_CREDENTIALS` | spreadsheet dan service account | cuma untuk baca/tulis sheet |

**Pakai botmu sendiri, jangan token produksi.** Dua proses yang polling satu bot akan
saling mencuri pesan, dan gejalanya bukan galat melainkan balasan yang hilang secara
acak. Lagi pula `telegram_id` terikat ke bot, jadi akun yang kamu hubungkan di botmu
tidak berlaku di bot lain.

Menjalankannya:

```bash
python -u -m app.bot_dosen          # terminal 1: bot dosen
hermes -p admin gateway run         # terminal 2: bot admin
```

Menguji tanpa menyalakan apa pun, dan tanpa menyentuh Telegram maupun spreadsheet:

```bash
python -m scripts.uji_alur          # SELURUH alur Tahap 1 sampai 7, dari nol
python -m app.nlu.ketersediaan      # parser aturan lawan 951 jawaban dosen sungguhan
python -m app.dosen_bot             # alur percakapan dosen
```

Yang pertama paling berharga. Tiap modul punya uji sendiri dan semuanya lulus tetap
tidak membuktikan apa pun tentang urutan tahapnya: bug yang paling memakan waktu di
sini semuanya ada di sambungan antar tahap.

Tiga jebakan yang akan menghabiskan waktumu kalau dilupakan ada di
[apps/api/README.md](apps/api/README.md): `-p admin` wajib, jangan pakai `hermes -z`,
dan `tool_search` harus tetap `false`.

Kalau yang kamu mau cuma mengukur solver atau menguji NLU tanpa menyentuh bot sama
sekali, [apps/api/MENJALANKAN.md](apps/api/MENJALANKAN.md) membaginya jadi tiga tingkat
menurut apa yang perlu kamu punya lebih dulu.

## Menjalankan di GCP

**Proyeknya sudah jadi dan sudah dibayar. Kamu tidak memasang apa pun.**

Bagian ini sering dibaca sebagai daftar yang harus dikerjakan sebelum bisa mulai, dan itu
keliru. Mesinnya sudah ada, basis datanya sudah ada, kedua bot sudah terpasang dan sudah
dipakai. **Bagian 6, Memasang dari nol**, adalah catatan cara membangunnya ulang kalau
semuanya hilang, bukan pekerjaan yang menunggu.

Delapan bagian di bawah **bukan urutan langkah**. Nomornya cuma penunjuk arah, dan
kebanyakan orang cuma butuh satu atau dua. Cari perananmu:

| Kamu sedang | Yang perlu kamu lakukan |
|---|---|
| Menguji bot lewat Telegram | **Tidak ada.** Buka `@sita_chatbot` atau `@AdmSita_chatbot`, mulai. Tanpa akun GCP, tanpa `gcloud`, tanpa tagihan |
| Menyalakan atau mematikan mesin | **Bagian 1** sekali seumur hidup, lalu **bagian 2** tiap kali |
| Mesinnya nyala tapi bot diam | **Bagian 5**, tabel cara memeriksa tiap layanan |
| Memastikan tidak ada yang menagih | **Bagian 3** |
| Membangun ulang dari nol | **Bagian 6**, dan hampir pasti kamu tidak sedang melakukan ini |

**Soal angka rupiah di halaman ini, supaya tidak salah paham.** Semuanya ditagih ke satu
akun billing milik proyek KP. Memakai bot, mengetik perintah di bawah, atau menguji lewat
Telegram **tidak menagih apa pun atas namamu** dan tidak pernah meminta kartu. Angkanya
ditulis supaya kita tahu kapan mesin sebaiknya dimatikan, bukan sebagai peringatan.

### 1. Memasang gcloud, dan di mana perintahnya diketik

Perintah `gcloud` di halaman ini diketik di **terminal laptopmu sendiri**, bukan di dalam
mesin GCP dan bukan di halaman web Google Cloud.

Windows, lewat PowerShell:

```powershell
winget install Google.CloudSDK
```

Kalau `winget` tidak ada, unduh pemasangnya di <https://cloud.google.com/sdk/docs/install>.
macOS dan Linux ada di halaman yang sama.

**Begitu selesai, pemasang Windows langsung menjalankan `gcloud init` sendiri**, dan
layarnya menanyakan *"Pick configuration to use"* dengan dua pilihan. **Itu bukan galat.**
Jawab `1`, lalu:

- **Akun.** Kalau yang tampil bukan akun yang sudah diberi akses ke proyek ini, pilih
  *"Log in with a new account"*. Akun yang salah tetap lolos di layar ini dan baru gagal
  di layar berikutnya
- **Proyek.** Pilih `government-and-bussiness-fif`. **Kalau nama itu tidak ada di daftar,
  akunmu belum diberi akses**, dan tidak ada yang bisa kamu ketik untuk memperbaikinya.
  Kirim alamat Gmail yang kamu pakai ke Iqbal
- **Default region dan zone.** Jawab tidak. Semua perintah di halaman ini menyebut
  zone-nya sendiri

Sesudah itu `gcloud init` sudah mengerjakan dua perintah di bawah, jadi kamu bisa langsung
lompat ke bagian memastikan berhasil.

Kalau `gcloud init` tidak muncul, atau kamu mau mengulanginya, ini padanannya dan cukup
sekali seumur hidup:

```bash
gcloud auth login
gcloud config set project government-and-bussiness-fif
```

`gcloud auth login` membuka browser. Pakai akun Google yang sudah diberi akses ke proyek
ini, dan minta Iqbal kalau belum. Memastikan berhasil:

```bash
gcloud compute instances list
```

Satu baris `sita-admin` muncul, entah `RUNNING` atau `TERMINATED`. **Daftar kosong berarti
akunmu belum masuk proyek yang benar**, bukan berarti mesinnya tidak ada.

Pertama kali menjalankan `gcloud compute ssh`, ia menanyakan host key dan menunggu
jawaban. Ketik `y`. Pertanyaan itu muncul lagi tiap kali VM dinyalakan ulang, karena IP
eksternalnya berganti.

### 2. Menyalakan dan mematikan

Bagian yang paling sering dipakai, dan isinya cuma dua perintah tiap arah.

**Menyalakan. Urutannya penting, basis data lebih dulu:**

```bash
gcloud sql instances patch sita-db --activation-policy=ALWAYS
gcloud compute instances start sita-admin --zone=asia-southeast2-a
```

Cloud SQL butuh 2 sampai 5 menit. **Kedua bot menyala sendiri** saat VM boot dan tidak ada
yang perlu dijalankan manual: `sita-dosen` sudah `enable`, dan `hermes-gateway` jalan lewat
lingering. Tunggu sekitar tiga menit, lalu periksa:

```bash
gcloud compute ssh sita-admin --zone=asia-southeast2-a --command="
  systemctl is-active cloudsql vertex-proxy sita-dosen
  systemctl --user is-active hermes-gateway"
```

Empat baris, semuanya harus `active`. Kalau `sita-dosen` yang gagal, hampir pasti karena
Cloud SQL belum siap saat VM boot, dan `sudo systemctl restart sita-dosen` menyelesaikannya.

**Mematikan kalau sudah selesai:**

```bash
gcloud compute instances stop sita-admin --zone=asia-southeast2-a
gcloud sql instances patch sita-db --activation-policy=NEVER
```

Kedua bot diam total. Pesan dosen yang masuk selama mati tidak hilang: Telegram menahannya
sampai 24 jam dan bot memprosesnya begitu hidup lagi, dan seluruh data tetap utuh.

**Satu bot saja:**

```bash
sudo systemctl stop sita-dosen           # bot dosen
sudo systemctl start sita-dosen
systemctl --user stop hermes-gateway     # bot admin, TANPA sudo
systemctl --user start hermes-gateway
```

Bot admin memakai `--user` dan tanpa `sudo`, karena ia user unit. `sudo systemctl stop
hermes-gateway` akan bilang unit tidak ditemukan padahal botnya sedang jalan.

**Kenapa dimatikan, dan kenapa aman.** Mesin yang dibiarkan hidup terus menghabiskan
sekitar **Rp 900rb per bulan** dari akun billing proyek (VM `e2-medium` Rp 670rb, Cloud
SQL Rp 242rb), sementara yang mati cuma menyisakan disk 20 GB sekitar **Rp 34rb per
bulan**. Sekali lagi, itu ditagih ke proyek, bukan ke orang yang mengetik perintahnya.
**Kalau ragu, matikan.** Tidak ada data yang hilang dan menyalakannya lagi cuma butuh tiga
menit.

**Sebelum membuat mesin baru, jalankan `gcloud compute instances list`.** Mesin yang
dimatikan tidak muncul di daftar Cloud Run maupun Cloud SQL, jadi mudah dikira tidak ada,
dan itulah yang membuat VM kedua sempat dibuat sia-sia pada 19 Agustus.

### 3. Memastikan tidak ada yang menagih diam-diam

```bash
gcloud compute instances list          # harus TERMINATED
gcloud sql instances describe sita-db --format='value(state)'   # harus STOPPED
gcloud compute addresses list          # IP statis menganggur tetap ditagih
gcloud compute snapshots list
gcloud artifacts repositories list     # image Docker ditagih per GB
```

IP statis yang tidak terpakai itu jebakan paling umum: ia ditagih justru ketika **tidak**
dipasang ke mesin mana pun. VM ini memakai IP efemeral, yang ikut terlepas saat mesin
dimatikan, jadi daftarnya harus kosong.

### 4. Kenapa bentuknya begini

Kedua bot jalan di **satu VM di Jakarta**, `sita-admin`, dan basis datanya Cloud SQL
Postgres yang disambung lewat Cloud SQL Auth Proxy.

Bukan Cloud Run, dan alasannya bukan selera. `hermes gateway` tidak punya mode webhook
sama sekali, dan `state.db` miliknya menyimpan riwayat percakapan di disk, jadi kontainer
yang tidur kehilangan keduanya. Mesin itu harus ada. Dan begitu ia ada, ia sudah harus
muat solver, karena `mcp_server.py` memanggil solver lewat import biasa. Bot dosen numpang
di mesin yang sama tanpa menambah biaya.

Cloud Run untuk bot dosen tetap disiapkan dan tidak dibatalkan: `app/webhook.py` lulus
ujinya dan langkahnya ada di [DEPLOY-GCP.md](docs/DEPLOY-GCP.md). Itu jadi langkah berikutnya
kalau bot dosen perlu terpisah dari nasib VM ini.

**Model dipanggil lewat Vertex AI Singapura, bukan OpenRouter, dan tidak ada satu pun
kunci model di mesin ini.** Tokennya diambil dari identitas VM sendiri. Jakarta tidak
melayani satu pun model Gemini, diperiksa langsung ke API 13 Agustus, jadi endpoint-nya
Singapura sementara datanya tetap di Jakarta.

### 5. Apa yang jalan di mana

| Bagian | Bentuknya | Diperiksa dengan |
|---|---|---|
| Bot dosen | systemd `sita-dosen` | `systemctl is-active sita-dosen` |
| Bot admin | systemd **user** unit `hermes-gateway` | `systemctl --user is-active hermes-gateway` |
| Basis data | Cloud SQL Postgres lewat systemd `cloudsql` | `systemctl is-active cloudsql` |
| Model | systemd `vertex-proxy`, menempel token segar | `systemctl is-active vertex-proxy` |

Bot admin sengaja **user unit**, bukan system unit, karena itu yang dipasang
`hermes gateway install`. Ia hidup tanpa sesi login karena lingering menyala. Periksa
dengan `loginctl show-user $USER --property=Linger`, dan kalau jawabannya `no`, bot admin
akan mati begitu SSH ditutup.

### 6. Memasang dari nol

**Ini SUDAH dikerjakan, dan tidak menunggu siapa pun.** Langkah 1 sampai 6 di bawah
dijalankan sekali waktu VM ini dibuat, dan hasilnya masih hidup. Ia ditulis supaya bisa
dibangun ulang kalau proyeknya hilang atau harus pindah, dan supaya tiap pilihan yang
terlihat aneh punya alasan tertulis.

Kalau kamu cuma mau memakai atau menguji sistemnya, **lewati seluruh bagian ini** dan
kembali ke **bagian 2**. Menjalankan langkah 1 sekarang justru membuat mesin kedua yang
sia-sia, dan itu pernah terjadi.

**1. Mesin dan basis data.**

```bash
gcloud compute instances create sita-admin \
  --zone=asia-southeast2-a --machine-type=e2-medium \
  --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
  --boot-disk-size=20GB --scopes=cloud-platform
```

`--scopes=cloud-platform` yang membuat VM boleh mengambil token Vertex dan membaca Secret
Manager atas namanya sendiri. Itu yang menghapus kebutuhan menyimpan kunci di sini.

Jangan pakai `--no-address`: tanpa IP eksternal tidak ada jalan keluar sama sekali, jadi
tidak ada apt, tidak ada Telegram, tidak ada Vertex. Cloud NAT lebih mahal untuk beban ini.

Cloud SQL harus dibuat dengan `--edition=ENTERPRISE`. Bawaannya sekarang ENTERPRISE_PLUS,
yang **menolak `db-f1-micro`** dan menawarkan kelas beberapa kali lipat harganya tanpa
mengatakan bahwa itu perubahan harga.

**2. Sisanya lewat skrip yang sudah ada:**

```bash
gcloud compute ssh sita-admin --zone=asia-southeast2-a --command="bash -s" < infra/vm-admin-setup.sh
```

Itu memasang Cloud SQL Auth Proxy, Hermes Agent (versi dipatok), dan venv untuk kode SiTa.
Rinciannya di [infra/README.md](infra/README.md).

**3. Kirim kodenya.** Repo ini privat, dan kredensial GitHub **sengaja tidak** ditaruh di
VM. Kodenya dikirim dari laptop, dan `git archive` dipakai supaya hanya berkas terlacak
yang ikut: tidak ada `.db`, `.env`, atau berkas laporan berisi NIM.

```bash
git archive --format=tar HEAD apps/api apps/solver deploy | gzip > /tmp/sita-kode.tar.gz
gcloud compute scp /tmp/sita-kode.tar.gz sita-admin:/tmp/ --zone=asia-southeast2-a
gcloud compute ssh sita-admin --zone=asia-southeast2-a --command="
  cd /tmp && rm -rf keluar && mkdir keluar && tar -xzf sita-kode.tar.gz -C keluar
  cp -a /tmp/keluar/apps/api/. ~/sita/api/
  cp -a /tmp/keluar/apps/solver/. ~/sita/solver/
  cp -a /tmp/keluar/deploy ~/sita/
  rm -rf /tmp/keluar /tmp/sita-kode.tar.gz"
```

Strukturnya di VM `~/sita/api` dan `~/sita/solver`, bukan `apps/`. Itu tetap benar karena
`penjadwalan.py` mencari solver di `parents[2]/solver`, dan keduanya tetap bersebelahan.

**4. Kunci tool bot admin. Ini langkah paling penting di halaman ini.**

```bash
hermes tools disable web browser terminal file code_execution vision image_gen bfl \
  tts skills todo memory session_search delegation cronjob computer_use --platform telegram
hermes config set tools.tool_search.enabled false
hermes tools list --platform telegram    # harus tersisa: clarify, dan sita
```

Hermes memberi Telegram **terminal, file operations, code execution, computer use, dan
browser** secara bawaan. Diperiksa langsung di VM ini 19 Agustus dan memang begitu: bot
yang menghadapi admin prodi punya akses penuh ke mesin yang memegang kredensial basis
data. Daftar tool itu **per platform**, jadi mematikannya untuk CLI tidak cukup.

`tool_search` bawaannya `auto`, bukan `false`. Selama ada satu MCP server terdaftar, mode
itu mengganti seluruh daftar tool dengan tiga meta-tool, dan model kecil tidak sanggup
menembusnya lalu menyimpulkan dirinya tidak punya tool sama sekali.

**5. Rahasia.** Tidak satu pun diketik ke dalam VM. Dibuat sekali di Secret Manager dari
laptop (tempel nilainya, lalu **Ctrl+D**):

```bash
gcloud secrets create sita-token-dosen   --replication-policy=automatic --data-file=-
gcloud secrets create sita-smtp-password --replication-policy=automatic --data-file=-
```

VM perlu izin membacanya, dan ini tidak otomatis:

```bash
SA=$(gcloud compute instances describe sita-admin --zone=asia-southeast2-a \
     --format='value(serviceAccounts[0].email)')
for s in sita-token-dosen sita-smtp-password; do
  gcloud secrets add-iam-policy-binding $s \
    --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
done
```

Lalu di VM, susun env bot dosen:

```bash
bash ~/sita/deploy/env-bot-dosen.sh
```

**Periksa ukurannya, jangan percaya "tersimpan".** Rahasia yang diketik lewat
`gcloud compute ssh --command` tidak dapat TTY, jadi `read` langsung kena EOF, menulis
nilai kosong, dan tetap mencetak berhasil. `wc -c ~/sita/.env` harus ratusan byte.

**6. Bot dosen sebagai layanan.**

```bash
sudo cp ~/sita/deploy/sita-dosen.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sita-dosen
```

Bot admin **tidak** perlu unit tambahan: `hermes gateway install` sudah membuatnya sebagai
user unit. Membuat unit kedua menghasilkan `Gateway already running (PID ...)` dan restart
berulang yang terlihat seperti kerusakan padahal cuma dua tuan untuk satu proses.

### 7. Membuktikan ia benar-benar jalan

"Tidak ada galat" bukan bukti. Yang membuktikan:

```bash
# Basis datanya sungguhan Postgres, bukan SQLite yang diam-diam dibuat sendiri
cd ~/sita/api && set -a && . ~/sita/.env && set +a
~/sita-venv/bin/python -c "
from app.db import engine
from sqlalchemy import text
with engine.connect() as c:
    print(engine.dialect.name, c.execute(text('select count(*) from dosen')).scalar())"

# Modelnya sungguhan lewat Vertex, dan kunci OpenRouter memang tidak ada
~/sita-venv/bin/python -c "
import app.nlu.model as m
print('vertex :', m.VERTEX_PROYEK or 'KOSONG, berarti OpenRouter')
print('openrouter:', 'ADA' if m.OPENROUTER_API_KEY else 'tidak ada')"

# Dan satu panggilan sungguhan
~/sita-venv/bin/python -c "
from datetime import date
from app.nlu.model import urai_model
print(urai_model('tanggal 3 sampai 5 September saya tidak bisa',
                 date(2026,9,1), date(2026,9,30)).ringkas())"
```

### 8. Merawatnya

```bash
sudo journalctl -u sita-dosen -f            # log bot dosen
journalctl --user -u hermes-gateway -f      # log bot admin
sudo systemctl restart sita-dosen
systemctl --user restart hermes-gateway
```

Baris log bot dosen menyebut ke mana waktunya habis, misalnya
`update dari 12345 makan 3.4 detik  model 1x=3.1 telegram 2x=0.3`. Kalau `lain` yang
besar, waktunya habis di tempat yang belum dipasangi pengukur. Lihat `app/jejak.py`.

Memasang perbaikan: ulangi langkah 3 di bagian 6 (kirim kode), lalu restart keduanya.

## Layout repo

```
apps/api        FastAPI: penulis DB tunggal, validasi, audit, Sheets, undangan, ekspor
apps/solver     OR-Tools CP-SAT: mesin penjadwalan
workflows/      Hermes Agent skills dan config
packages/       Skema dan util bersama
infra/          Catatan deploy dan hasil spike
hermes-test/    Uji TANYA-1, prototipe solver, skrip verifikasi data
docs/           Satu set dokumen untuk seluruh sistem
```

## Indeks docs

| Dokumen | Isi |
|---|---|
| [DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) | Changelog keputusan, satu-satunya catatan resmi kenapa sesuatu diputuskan |
| [SPEC.md](docs/SPEC.md) | Kebutuhan per tahap, acceptance criteria, prioritas |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Komponen, topologi, skema DB, kontrak antar jalur |
| [SCHEDULING_RULES.md](docs/SCHEDULING_RULES.md) | Semua aturan penjadwalan, kontrak solver, validasi |
| [DATA_SOURCES.md](docs/DATA_SOURCES.md) | Isi tiap file data, sumber mana yang menang, masalah kualitas data |
| [USER_JOURNEY.md](docs/USER_JOURNEY.md) | Pengalaman tiap aktor, langkah demi langkah |
| [MESSAGE_CORPUS.md](docs/MESSAGE_CORPUS.md) | Kata-kata verbatim tiap pesan bot, PIC Bu Florita |
| [TECH_STACK.md](docs/TECH_STACK.md) | Teknologi per layer dan yang ditolak beserta alasannya |
| [BASELINE_MANUAL.md](docs/BASELINE_MANUAL.md) | Ukuran proses manual, pembanding kriteria sukses |
| [DOC_STANDARD.md](docs/DOC_STANDARD.md) | Aturan penulisan dokumen |
| [BAKEOFF-NLU.md](docs/BAKEOFF-NLU.md) | Perbandingan model untuk parser ketersediaan |
| [TOOLS.md](docs/TOOLS.md) | Katalog 27 alat bot admin beserta pagar konfirmasinya. Dibangkitkan, jangan disunting tangan |

Dokumen sistem lama (sebelum pivot 23 Juli) ada di `docs/archive/v3-pra-pivot/`. Itu sejarah, bukan spesifikasi.

## Prinsip

1. Semua AI jalan on-premise. Tidak ada data dosen atau mahasiswa yang dikirim ke API LLM cloud.
   > **Sedang dilanggar, disengaja, dan belum diratifikasi.** Kedua bot memakai model
   > cloud lewat OpenRouter. Yang keluar hanya kalimat dosennya: tanpa nama, tanpa kode,
   > tanpa NIM, dan `NLU_OFFLINE=1` menghentikannya sama sekali. Pertanyaan Pak Rifki
   > soal letak server OpenRouter masih terbuka sejak meet 30 Juli. Rinciannya di
   > [CLAUDE.md](CLAUDE.md).
2. **Penjadwalan pakai solver deterministik, tidak pernah LLM.** Ini bukan preferensi gaya, ini hasil pengukuran: Hermes menjadwalkan 1 dari 120 mahasiswa dengan benar, CP-SAT 120 dari 120 dalam 2 detik.
3. LLM dipakai untuk membaca bahasa, bukan mengambil keputusan.
4. Zero double booking adalah aturan keras yang tidak pernah dilonggarkan.
5. Human-in-the-loop sebelum apa pun dikirim atas nama seseorang. Admin approve dulu, dosen konfirmasi sendiri.
6. Setiap perubahan keputusan masuk changelog.

## Etika dan lisensi

File data berisi nomor telepon dosen dan nama mahasiswa. Tidak pernah di-commit, tidak pernah dikirim ke LLM cloud. Audit log wajib untuk setiap perubahan status. Lisensi internal FIF Tel-U, ditentukan bersama pembimbing.
