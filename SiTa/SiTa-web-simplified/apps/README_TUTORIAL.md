# SiTa: Panduan Setup & Menjalankan Aplikasi

Tutorial ini mencakup cara menjalankan dua komponen utama:
1. **apps/web** — Frontend Vite (React + Tailwind)
2. **apps/web-api** — Backend FastAPI

Aplikasi **apps/api** (bot Telegram & solver) sudah memiliki dokumentasi terpisah.

---

## 1. Persyaratan Minimum

| Komponen | Versi |
|---|---|
| Python | 3.11+ |
| Node.js | 20 LTS |
| npm | 10+ |
| Git | terbaru |

---

## 2. Menjalankan Backend (apps/web-api)

Akses HTTP publik dibutuhkan untuk Telegram webhook, atau gunakan polling untuk development.

### 2.1 Setup Python Environment

```powershell
cd C:\sijadwal\apps\web-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2.2 Konfigurasi Environment

Salin file contoh dan isi nilai yang sesuai:

```powershell
Copy-Item .env.example .env
```

**Setting wajib di `.env`:**
- `SITA_DATABASE_URL="sqlite:///./sita.db"` — Gunakan SQLite untuk development
- `SITA_TELEGRAM_BOT_TOKEN` — Token bot dari BotFather (opsional jika polling)
- `SITA_FERNET_KEY` — Kunci enkripsi untuk token sensitif (Google/Microsoft Calendar)

**Setting opsional:**
- Lihat `.env.example` untuk daftar lengkap

### 2.3 Jalankan Server

```powershell
uvicorn app.main:app --reload
```

API tersedia di `http://localhost:8000`.
- Dokumentasi otomatis: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 2.4 Mode Development vs Produksi

- **Development**: Gunakan SQLite (`sqlite:///./sita.db`) dan polling Telegram
- **Produksi**: Konfigurasi PostgreSQL via `DATABASE_URL`, gunakan webhook HTTPS

### 2.5 Telegram Bot (Opsional —untuk fitur lengkap)

1. Dapatkan token dari `@BotFather`
2. Isi `SITA_TELEGRAM_BOT_TOKEN` di `.env`
3. Atur webhook atau jalankan polling:

```powershell
# Polling (development saja)
python -m app.telegram_polling

# Atau setup webhook (butuh domain HTTPS)
python -m app.telegram_setup https://api-domain-anda.example
```

### 2.6 Google Calendar Integration

1. Buat project di Google Cloud Console, aktifkan **Google Calendar API**
2. Konfigurasikan OAuth consent screen, tambahkan akun Google dosen sebagai test user
3. Buat OAuth Client ID bertipe **Web application**
4. Redirect URI: `http://localhost:8000/integrations/calendar/google/callback`
5. Buat Fernet key:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

6. Isi di `.env`:

```env
SITA_GOOGLE_CLIENT_ID=client-id.apps.googleusercontent.com
SITA_GOOGLE_CLIENT_SECRET=client-secret
SITA_GOOGLE_REDIRECT_URI=http://localhost:8000/integrations/calendar/google/callback
SITA_FERNET_KEY=hasil-generator-fernet
```

### 2.7 Microsoft Graph (Microsoft Teams Calendar)

1. Daftarkan aplikasi **Web** pada Microsoft Entra ID
2. Permission: `User.Read`, `Calendars.ReadWrite`
3. Redirect URI: `http://localhost:8000/integrations/calendar/microsoft/callback`
4. Client Secret + Tenant ID

---

## 3. Menjalankan Frontend (apps/web)

### 3.1 Setup Node Environment

```powershell
cd C:\sijadwal\apps\web
npm install
```

### 3.2 Konfigurasi Environment

```powershell
Copy-Item .env.example .env
```

**Isi `.env`:**

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_USE_MOCK_API=false
```

- `VITE_API_BASE_URL`: Alamat backend API (default: `http://localhost:8000`)
- `VITE_USE_MOCK_API`: `true` untuk mode tanpa backend (fixture di localStorage), `false` untuk nyata

### 3.3 Jalankan Development Server

```powershell
npm run dev
```

Aplikasi akan terbuka di `http://localhost:5173` (atau port lain jika 5173 sudah digunakan).

### 3.4 Akun Demo

Gunakan email yang sudah terisi di halaman login, atau pilih **Dosen**/**Admin** tanpa password pada mode mock.

---

## 4. Menjalankan Keduanya Bersama

### 4.1 Jalankan Backend Terlebih Dahulu

```powershell
# Terminal 1
cd C:\sijadwal\apps\web-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 4.2 Jalankan Frontend di Terminal Lain

```powershell
# Terminal 2
cd C:\sijadwal\apps\web
npm install     # hanya sekali pertama kalinya
npm run dev
```

### 4.3 Akses Aplikasi

Buka `http://localhost:5173` di browser. Website akan terhubung ke backend otomatis melalui `VITE_API_BASE_URL`.

---

## 5. Troubleshooting

| Masalah | Solusi |
|---|---|
| `EADDRINUSE` pada port 5173/8000 | Matikan proses lain atau ganti port di `vite.config.mjs` / `.env` |
| CORS error dari frontend | Pastikan backend berjalan di port yang sesuai di `VITE_API_BASE_URL` |
| Telegram bot tidak merespons | Cek `SITA_TELEGRAM_BOT_TOKEN` dan pastikan webhook/dapat diakses |
| Google Calendar tidak login | Cek `SITA_FERNET_KEY` dan konfigurasi OAuth di Google Cloud Console |
| Database error "file is locked" | Tutup semua koneksi, gunakan `SITA_DATABASE_URL` yang berbeda per sesi |

---

## 6. Catatan Penting

- **Backend (web-api)** adalah sumber data tunggal untuk akun, event, availability, integrasi, dan MCP milik Web Scheduling
- **Frontend (web)** hanya menampilkan data; validasi bisnis tetap di backend
- **Google Calendar** dan **Microsoft Graph** opsional — fitur akan "tidak tersedia" jika tidak dikonfigurasi
- **Dua database jadwal sengaja terpisah** — `apps/api/sita.db` menyimpan sidang, sedangkan `apps/web-api/sita.db` menyimpan meeting dan availability web. Keduanya tidak melakukan query lintas database.
- **Yang dibagikan hanya direktori dosen** — SiTa Sidang mendorong snapshot `code`, `name`, dan `active` ke web secara idempotent. Jadwal, availability, Telegram ID, dan data mahasiswa tidak ikut.
- Untuk mencoba sinkronisasi, samakan `WEB_API_TOKEN` di sisi `apps/api` dengan `SITA_SERVICE_TOKEN` di web-api, lalu dari `apps/api` jalankan `python -m scripts.sinkron_direktori_web`.
- Gunakan akun demo untuk evaluasi sebelum setup produksi penuh
