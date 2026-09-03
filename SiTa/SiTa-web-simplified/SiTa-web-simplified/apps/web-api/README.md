# Backend SiTa

Backend ini menjadi sumber data tunggal untuk website, `@sijadwal_ai_bot`, dan
client MCP. Website tidak memiliki chatbot. Telegram dan MCP hanyalah adapter;
validasi role, kepemilikan event, respons undangan, dan audit tetap berada di
service backend yang sama.

## Menjalankan lokal

```powershell
cd apps/web-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API tersedia di `http://localhost:8000`, dokumentasi di `/docs`, dan health check
di `/health`. Default lokal memakai SQLite `apps/web-api/sita.db`; Docker memakai
PostgreSQL.

Akun demo: `dosen.demo@telkomuniversity.ac.id`, `dosen02` sampai `dosen20` pada
domain yang sama, dan `admin.demo@telkomuniversity.ac.id`. Endpoint login demo
hanya aktif jika `SITA_ALLOW_DEMO_LOGIN=true`; nonaktifkan pada production.

## Telegram

1. Ambil token bot milik Anda melalui BotFather, lalu isi
   `SITA_TELEGRAM_BOT_TOKEN` di `.env`. Jangan commit atau kirim token melalui chat.
2. Buat secret acak di `SITA_TELEGRAM_WEBHOOK_SECRET`.
3. Jalankan API pada URL HTTPS publik.
4. Verifikasi bot dan daftarkan webhook:

```powershell
python -m app.telegram_setup https://api-domain-anda.example
```

Dosen mengetik `/start`, membuka tautan sekali pakai di web dalam keadaan login,
lalu mengonfirmasi. Perintah yang tersedia adalah `/agenda` dan `/undangan`.
Respons hadir/tidak hadir memakai callback token pendek, bukan ID meeting mentah.

Untuk demo lokal tanpa domain HTTPS, gunakan polling pada terminal terpisah:

```powershell
python -m app.telegram_polling
```

Script memverifikasi username bot, menghapus webhook lama agar tidak konflik,
kemudian menerima `/start`, `/agenda`, dan `/undangan` melalui `getUpdates`.
Polling hanya untuk development; production tetap memakai webhook HTTPS.

## MCP

Actor MCP ditentukan lewat `SITA_MCP_ACTOR_EMAIL`. Untuk Inspector/local client:

```powershell
python -m app.mcp_server
```

Transport default `stdio`. Untuk Streamable HTTP, isi
`SITA_MCP_TRANSPORT=streamable-http` dan jalankan perintah yang sama; endpoint
berada di `http://127.0.0.1:8001/mcp`. Jangan membuka endpoint ini ke internet
tanpa autentikasi reverse proxy.

Tools: `cari_dosen`, `lihat_availability`, `lihat_meeting_saya`, `buat_meeting`,
dan `respons_undangan`.

## Google Calendar

Backend mendukung OAuth Google web-server dengan state sekali pakai, PKCE,
refresh token, token terenkripsi, free/busy, revoke, dan sinkronisasi event setelah
seluruh peserta menerima meeting. Scope yang diminta hanya identitas dasar,
`calendar.freebusy`, dan `calendar.events`.

1. Buat project di Google Cloud Console dan aktifkan **Google Calendar API**.
2. Konfigurasikan OAuth consent screen. Pada mode Testing, tambahkan akun Google
   dosen sebagai test user.
3. Buat OAuth Client ID bertipe **Web application**.
4. Tambahkan authorized redirect URI berikut secara persis:

```text
http://localhost:8000/integrations/calendar/google/callback
```

5. Buat key enkripsi:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

6. Isi `C:\sijadwal\.env`:

```env
SITA_GOOGLE_CLIENT_ID=client-id.apps.googleusercontent.com
SITA_GOOGLE_CLIENT_SECRET=client-secret
SITA_GOOGLE_REDIRECT_URI=http://localhost:8000/integrations/calendar/google/callback
SITA_FERNET_KEY=hasil-generator-fernet
```

Restart API, login sebagai Dosen, buka **Profil**, lalu tekan **Hubungkan Google
Calendar**. Token tidak pernah dikirim ke frontend.

Free/busy dapat diperiksa melalui:

```text
GET /integrations/calendar/free-busy?from=2026-08-12T08:00:00%2B07:00&to=2026-08-12T17:00:00%2B07:00
```

## Microsoft Teams Calendar

Backend juga mendukung delegated OAuth Microsoft Graph dengan state sekali pakai,
PKCE, refresh token, token terenkripsi, `getSchedule`, dan pembuatan event. Event
yang dibuat oleh dosen pembuat meeting meminta `teamsForBusiness`, sehingga akun
Microsoft 365 yang mendukung Teams menghasilkan tautan rapat Teams.

1. Daftarkan aplikasi **Web** pada Microsoft Entra ID.
2. Tambahkan delegated permission `User.Read` dan `Calendars.ReadWrite`.
3. Tambahkan redirect URI berikut secara persis:

```text
http://localhost:8000/integrations/calendar/microsoft/callback
```

4. Buat Client Secret, lalu isi backend environment:

```env
SITA_MICROSOFT_CLIENT_ID=application-client-id
SITA_MICROSOFT_CLIENT_SECRET=client-secret-value
SITA_MICROSOFT_TENANT_ID=organizations
SITA_MICROSOFT_REDIRECT_URI=http://localhost:8000/integrations/calendar/microsoft/callback
SITA_FERNET_KEY=hasil-generator-fernet-yang-sama
```

Gunakan `organizations` untuk akun kerja/sekolah. Tenant ID organisasi dapat
dipakai untuk membatasi login hanya ke tenant kampus. Menghapus koneksi dari SiTa
menghapus token lokal; pencabutan consent organisasi dilakukan dari halaman akun
Microsoft atau oleh administrator Entra.
