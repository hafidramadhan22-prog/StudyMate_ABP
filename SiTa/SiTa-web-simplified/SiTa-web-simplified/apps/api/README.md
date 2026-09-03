# apps/api — FastAPI (J8)

Kedua bot, seluruh logika, dan satu-satunya penulis basis data.

> **Diperbarui 10 Agustus 2026.** Baris lama menyebut OAuth Google/Microsoft, endpoint
> HTTP, dan qwen3 lewat Ollama. Tidak satu pun berlaku: tidak ada OAuth, tidak ada
> FastAPI yang dijalankan, dan modelnya lewat OpenRouter. Yang berjalan adalah dua
> proses Telegram plus server MCP yang di-spawn Hermes.

## Menjalankan sendiri

**Anggota tim yang baru mulai: baca `MENJALANKAN.md` di folder ini.** Isinya langkah dari
`git clone` sampai jalan, dibagi tiga tingkat menurut apa yang benar-benar dibutuhkan.

Ringkasnya, dan ini yang sering disalahpahami: **sebagian besar tidak menunggu GCP dan
tidak butuh satu pun rahasia.** Seluruh alur tujuh tahap, solver, pengurai kalimat, dan
pemeriksa mandiri berjalan dari hasil clone dengan `pip install -r requirements.txt` saja.
Yang butuh token cuma kedua bot Telegram, dan untuk itu pun sebaiknya memakai bot buatan
sendiri lewat `@BotFather`, bukan token produksi: `telegram_id` menempel pada bot, jadi dua
orang menjalankan bot yang sama akan saling mencuri pesan.

## Database
Schema = SQLAlchemy 2.0 models in `app/models.py` — **17 tabel**, ditulis ulang dari
`alur-jadwal.md` dan menggantikan draf 20 tabel era M0 yang tidak pernah dipakai.
Tipe kolomnya portabel (tanpa JSONB, tanpa enum native) supaya SQLite sekarang dan
Postgres nanti cukup beda `DATABASE_URL`. Periksa tanpa DB: `python -m app.db`.

- **Dev bootstrap** (quick, no migrations): `python -c "from app.db import create_all; create_all()"`
- **Real migrations (Alembic):**
  1. `pip install -r requirements.txt`
  2. `alembic init alembic`; in `alembic/env.py` set `target_metadata = app.models.Base.metadata` and read `DATABASE_URL` from env
  3. `alembic revision --autogenerate -m "initial schema"` → **review the generated migration** → `alembic upgrade head`

## Run

Dua bot, dua terminal, dan keduanya dijalankan dari `apps/api`. Tidak ada yang
lain yang perlu dinyalakan: server MCP di-spawn sendiri oleh Hermes lewat stdio,
dan basis datanya SQLite yang dibuat otomatis saat bot start.

```bash
cd apps/api

# terminal 1 — bot dosen (@sijadwal_ai_bot), proses polling kita sendiri
python -u -m app.bot_dosen

# terminal 2 — bot admin (@sijadwal_ai_admin_bot), lewat Hermes
hermes -p admin gateway run
```

Berhentikan dengan Ctrl+C di masing-masing terminal.

> **Nama botnya masih `sijadwal`, dan itu disengaja.** Sistemnya sudah berganti nama jadi
> SiTa 12 Agustus, tapi **token bot sengaja belum ditukar**. Alasannya satu: `telegram_id`
> menempel ke bot lama, jadi mengganti token berarti setiap dosen yang sudah menaut akun
> harus menaut ulang. Itu dikerjakan sekali saja, bersamaan dengan migrasi GCP, ke
> `@sita_chatbot` dan `@admsita_chatbot` yang tokennya sudah ada di tangan Iqbal.

Tiga hal yang akan menghabiskan waktumu kalau dilupakan:

- **`-p admin` wajib.** Tanpa itu Hermes memakai profil bawaan, yang tokennya
  bot dosen. Dua proses menarik update dari bot yang sama akan saling mencuri
  pesan, dan gejalanya cuma "bot kadang tidak menjawab".
- **Jangan pakai `hermes -z`.** Mode itu tidak pernah memuat MCP, jadi bot admin
  menyala tanpa satu pun tool dan mulai mengarang jawaban alih-alih mengaku
  tidak bisa.
- **`tool_search` harus tetap `false`** di `profiles/admin/config.yaml`. Kalau
  menyala, ke-27 tool kita tersembunyi di belakang pencarian dan model sering tidak
  menemukannya.

Uji cepat tanpa menyalakan apa pun (tidak menyentuh Telegram):

```bash
python -m scripts.uji_alur       # SELURUH alur Tahap 1 sampai 6, dari nol
python -m app.nlu.ketersediaan   # parser aturan, 951 jawaban asli
python -m app.dosen_bot          # alur percakapan dosen
python -m app.verifikasi         # OTP: kedaluwarsa, jeda, brute force
python -m app.permintaan         # penangkap permintaan khusus
python -m app.config             # cek .env terbaca, tanpa mencetak rahasia
```

Yang pertama itu yang paling berharga. Tiap modul punya uji sendiri dan semuanya lulus
tetap tidak membuktikan apa pun tentang urutan tahapnya. Bug yang benar-benar memakan
waktu di sini semuanya ada di sambungan: alat yang menolak sesuatu yang dibutuhkan
langkah sebelumnya, status yang tidak terbaca langkah berikutnya, perintah yang berhenti
menjawab begitu tahapnya berganti.


## Skrip operasional

Semuanya dijalankan dari `apps/api` sebagai `python -m scripts.<nama>`. Empat teratas
bisa merusak sesuatu yang tidak bisa dikembalikan; baca kolom kanan sebelum menjalankan.

| Skrip | Fungsi | Yang perlu diwaspadai |
|---|---|---|
| `anggap_diterima.py` | Memalsukan persetujuan seluruh dosen, untuk menguji tahap sesudahnya | **Melewati satu-satunya hal yang membuat sistem ini sah: persetujuan sungguhan.** Sengaja tidak pernah jadi alat admin, mencatat diri sebagai aktor `uji`, dan menolak jalan bila ada jawaban dosen asli |
| `reset.py` | Reset pabrik. Basis datanya dipindah, bukan dihapus | **Tidak bisa dikembalikan:** tautan akun Telegram, ketersediaan yang dosen ketik sendiri, jawaban Terima dan kendala. Pakai `--tautan` untuk mempertahankan tautannya |
| `satukan_dosen.py` | Menggabungkan data dosen dari lima sumber yang saling bertentangan | Melaporkan konflik, **tidak menyelesaikannya**. Keluarannya `kekurangan_dosen.csv`, berkas yang dikirim ke Bu Lathifah |
| `impor_riwayat.py` | Memasukkan plotting semester lalu, sekali pakai | Sesudah satu periode selesai, periode itu jadi riwayatnya sendiri |
| `impor_topik.py` | Topik keahlian dosen dari `Data Sipprop.xlsx` | Tabelnya sengaja tidak tersambung ke apa pun, lihat LANGKAH-BERIKUTNYA Tahap 3b |
| `impor_sheet.py` | Impor Tahap 1 lewat CLI | `SHEET_ID=<id> python -m scripts.impor_sheet` |
| `buat_dummy.py` | Dua set data uji; `--cacat` menanam 11 cacat nyata yang disalin dari berkas asli | Penanganan cacat di importer **hanya** diuji lewat ini |
| `telegram_id.py` | Menemukan `ADMIN_TELEGRAM_IDS` | Satu-satunya cara mendapatkannya |
| `dosen_handler.py` | Jembatan plugin Hermes | Sengaja tidak pernah mengimpor kode proyek: venv Hermes tidak punya sqlalchemy, dan kaitannya akan patah tiap `hermes update`. **Tidak boleh keluar dengan kode selain 0** untuk kegagalan yang sudah ditangani |
| `uji_alur.py` | Seluruh alur Tahap 1–7, luring, tidak menyentuh apa pun | Yang paling berharga dari semuanya |
| `bakeoff.py`, `bakeoff_admin.py` | Perbandingan model, dan gerbang pilihan alat | Berbiaya. Ada batas keras di kodenya |
| `ukur_korpus.py`, `ukur_cadangan.py` | Mengukur cakupan parser, dan apakah riwayat menebak penguji | Keluarannya memuat kalimat dosen asli, gitignored |
| `buat_katalog_alat.py` | Membangkitkan `docs/TOOLS.md` | Jalankan tiap kali menambah atau mengubah alat |

## Berkas keluaran berisi data pribadi

`keluaran/` menyimpan hasil ekspor **berisi nama mahasiswa dan dosen sungguhan** — berkas
SIPETA dan daftar dosen yang belum mengisi. Gitignored, dan sengaja dikumpulkan di satu
tempat supaya ada yang bisa dijaga. **Bersihkan sebelum serah terima**, dan jangan pernah
mengirimkan isinya ke luar tanpa alasan.
