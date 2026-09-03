# 12. Roadmap Redesign Minimalis SiTa (Iterasi 1–3)

> Dikeluarkan dari sesi desain, 19 Agustus 2026. Keputusan yang tercatat di sini
> sudah disetujui langsung oleh tim (lihat bagian "Keputusan yang dikunci").

## Status: iterasi 3 SELESAI (19 Agustus 2026)

Iterasi 3 = **form event date-range** (`CalendarRangePicker`, maks 31 hari) +
**window "jam yang memungkinkan"** (`TimeRangeSlider` dual-handle, snap 30 menit,
maks 10 jam, default 07:00–17:00) + **pilihan timezone** → setiap creator/undangan
mengisi **grid slot** (`EventPollGrid`): toggle sel (kosong = tidak tersedia),
heatmap "semakin pekat semakin banyak", hover "m dari n tersedia", legenda, dan
**Import dari Kalender** (busy → kosong, free → terisi, source `calendar`, lewat
`ConfirmDialog`). Detail event legacy (tanpa poll fields) tetap kartu tanggal
tunggal.

Keputusan yang mengikat iterasi 3:

- **Respons Terima/Tidak Bisa dihapus dari web**: semua peserta langsung mengisi
  grid; `MeetingParticipant.response` + `respond_meeting` backend tetap untuk bot.
- **n "m dari n tersedia" = creator + semua undangan**, bukan yang sudah mengisi.
- **Import kalender = override pengisian manual setelah konfirmasi**, memakai
  provider kalender yang terhubung.
- **Satu timezone event untuk semua penampil** (default Asia/Jakarta).
- **Tanpa langkah kunci slot final** — poll tidak akan pernah `confirmed` di web;
  lock-slot masuk fase berikutnya.
- Perubahan tetap uncommitted di `website-sita` sampai keputusan commit/PR.

Gate iterasi 3: lint 0 warning, **60/60 test frontend**, build OK,
**pytest 18/18** (backend, termasuk `tests/test_meeting_slots.py`). Backend
`Meeting` memakai mode poll lewat `date_start IS NOT NULL`; kolom lama tetap
NOT NULL (placeholder dari poll), sehingga bot/MCP tidak patah.

## Status: iterasi 2 SELESAI (19 Agustus 2026)

Iterasi 2 = penghubungan Google lewat **kode dosen 3 karakter + OTP email**,
**admin login via password bersama** (tanpa Google), dan **nav admin ringkas 4
item**. Gate hijau: lint 0 warning, 59/59 test frontend, build OK, pytest 11/11.
Perubahan biarkan uncommitted di branch `website-sita` sampai keputusan commit/PR.

**Setup Google Cloud Console (manual, untuk tes login asli):** daftarkan
`http://localhost:8000/auth/google/callback` pada **Authorized redirect URIs**
OAuth client `198515144446-3sgifd3llh2p...` (client yang sama dengan consent
kalender; `SITA_GOOGLE_CLIENT_ID` sudah terisi di `apps/web-api/.env`). Alur tes
satu akun: email Google cocok → GoogleIdentity yang sudah ada → langsung masuk;
belum pernah dihubungkan → selalu ke `/auth/bridge` (tanpa auto-link, karena
Gmail dianggap pribadi, bukan SSO kampus) → kode dosen → konfirmasi nama →
OTP email. Consent screen tidak perlu scope baru karena login memakai
`openid email profile`.

**Backend** (`apps/web-api`):

- `POST /auth/link/start` `{googleSub, googleEmail, dosenCode}` → `{name,
  maskedEmail}`; kode harus 3 karakter (`^[A-Z]{3}`), lookup `lecturer_code`; 404
  jika tidak dikenal.
- `POST /auth/link/send-otp` → simpan OTP 6 digit di tabel `LinkOtp` (5 menit,
  reuse row per `google_sub`, target `dosen_email`); tanpa SMTP → OTP dicetak ke
  log (`[OTP] verifikasi di kirim ke {to}: {code}`), smtplib opsional.
- `POST /auth/link/verify` `{googleSub, otp}` → cek hash + batas 5 percobaan →
  `link_google_identity` + session cookie.
- `POST /auth/login` → admin login: `email` + `password` bersama dari env
  (`SITA_ADMIN_PASSWORD`, `secrets.compare_digest`); tanpa env → 503.
- Dihapus: `PendingGoogleLink`, `POST /auth/link`, `/admin/google-links`,
  `request_pending_link`, `decide_pending_link`.

**Frontend** (`apps/web`):

- `BridgePage` (route `/auth/bridge`) — wizard 3 langkah: kode → konfirmasi nama
  + email ter-mask → OTP → selesai → lanjut ke `returnTo`.
- `AdminLoginPage` (route `/admin/login`) — email + password; link "Masuk
  sebagai Admin" di `LoginPage`.
- Nav admin ringkas 4 item: Dashboard, Semua Event, Data Dosen, Integrasi;
  `/admin/availability` tetap ada (route + smoke test), tidak di nav.
- `auth.service.ts`: `linkStart`, `linkSendOtp`, `linkVerify`, `adminLogin`
  (mock: OTP simulasi `000000`, kode `DMD` = Dosen Demo).
- `GoogleLinkPage` lama dihapus; copy Profil diperbarui (tidak lagi "diverifikasi
  Admin").

## Konteks

Branch aktif: `website-sita`. Masalah yang mau dibereskan: design frontend terlalu
dekoratif ("AI slop" — gradient, shadow besar, landing marketing 218 baris), dan
alur login belum sesuai kebutuhan (email dosen sering memakai SSO kampus, sehingga
login via Google diperlukan dan email Google boleh berbeda dari email dosen).

Prinsip penjaga seluruh perombakan: **compact, bukan ubah arah.** Model data,
backend (single source of truth), adapter Telegram/MCP, dan peran admin tidak
berubah. Yang berubah hanya permukaan web + jalur auth (Google login).

## Cakupan iterasi 1

- Design system frontend minimalis (buang ornamen, sistem bersih yang mudah
  diremajakan).
- Login via Google OAuth (cocok-email dulu + siapkan flow linking).
- Navigasi dosen hanya 3 menu: Event Saya, Buat Event, Profil.
- Halaman Profil: identitas, status koneksi bot Telegram, koneksi akun Google,
  dan koneksi kalender (Google/Microsoft).
- Peran admin dan halaman availability **dipertahankan di belakang** (route tetap
  ada, tidak dihapus, hanya tidak menonjol di navigasi dosen).

## Keputusan yang dikunci (iterasi 2 menimpa butir 2)

1. **Route dosen top-level**: `/events`, `/events/new`, `/events/:id`, `/profile`.
   Redirect dari `/lecturer/*` dan `/availability` lama.
2. **Linking Google↔dosen = kode dosen 3 karakter + OTP email** (iterasi 2,
   menggantikan verifikasi Admin iterasi 1). OTP dicetak ke console selama SMTP
   belum dikonfigurasi.
3. **Warna aksen**: pertahankan merah Tel-U, tapi flat. Hapus gradient/shadow
   dekoratif; permukaan flat + border 1px.
4. **Scope**: iterasi 1 & 2 hanya UI + auth. Event-range, invite token email,
   public link, dan per-event availability → fase 2 (lihat bagian Fase 2).
5. **Admin login tanpa Google**: password bersama dari env, `POST /auth/login`
   hanya role admin; route `/admin/login`.
6. **Tanpa auto-link** bila email Google cocok dengan email dosen: Gmail = akun
   pribadi, bukan SSO kampus → callback Google selalu `/auth/bridge` bila
   `GoogleIdentity` belum ada.

## Tahap 1A — Design system minimalis (frontend)

File yang disentuh:

- `apps/web/src/index.css` — tulis ulang token & class komponen.
  - Hapus: `app-hero`, `login-stage`, `login-hero`, `login-panel`,
    `hero-status-panel`, `security-*`, `interactive-lift`, `page-enter`, semua
    radial-gradient, grid background, box-shadow dekoratif.
  - Pertahankan: `skip-link`, `prefers-reduced-motion`, palet (dipangkas),
    `button-base` (dirampingkan).
  - Ganti ke: permukaan flat, border 1px `slate-200`, radius konsisten
    (`rounded-lg`), satu warna aksen, kolom konten terbatas (`max-w-3xl` form,
    `max-w-6xl` list), whitespace dominan.
- `apps/web/src/shared/components/ui.tsx` — sesuaikan `Card`, `Button`, `Badge`,
  `Input`, `PageHeader` ke token baru (hapus hover-lift, shadow besar).
- `apps/web/src/app/AppShell.tsx` — header sederhana: logo + nav + avatar/logout,
  border-bottom doang (buang strip merah 3px & backdrop-blur gradient).
- `apps/web/src/features/public/LoginPage.tsx` — ganti landing marketing menjadi
  satu halaman utilitarian: logo, satu kalimat, tombol "Masuk dengan Google";
  dua link kecil demo Dosen/Admin hanya saat `isMockApi`. Hapus section "Cara
  Kerja" & "Role Pengguna".
- Bersihkan kelas dekoratif yang ditinggalkan dari seluruh halaman
  (availability, meetings, admin).

## Tahap 1B — Login Google (backend + frontend)

> **Catatan (iterasi 2):** bagian linking di bawah ini (`PendingGoogleLink`,
> `POST /auth/link`, `GoogleLinkPage`, verifikasi Admin) sudah diganti oleh
> iterasi 2 (kode dosen + OTP). Dipertahankan sebagai catatan sejarah.

### Backend (`apps/web-api`)

- Model baru di `app/models.py` (skema dibuat lewat `Base.metadata.create_all`,
  sama seperti skema lama):
  - `GoogleIdentity`: `user_id` (FK), `google_sub` (unique, index),
    `google_email`, `created_at`, `revoked_at`.
  - `GoogleLoginState`: `state_hash` (PK), `code_verifier`, `return_to`,
    `expires_at`, `used_at`. (Tabel OAuth state lama mewajibkan `user_id`; login
    belum punya user, jadi tabel terpisah lebih bersih.)
- Modul baru `app/google_auth.py` (pisah dari `google_calendar.py`, pinjam
  pattern PKCE/state/Fernet):
  - `GET /auth/google` → redirect ke Google, scope **hanya `openid email
    profile`** (konsent kalender tetap terpisah).
  - `GET /auth/google/callback?state&code&error` → validasi state, tukar code,
    ambil `userinfo` (`sub`, `email`), lalu:
    - `GoogleIdentity` cocok → `create_session`, redirect web.
    - Google email == `User.email` → auto-link `GoogleIdentity` + session.
    - Tak cocok → redirect `/auth/link?googleEmail=...`.
  - `POST /auth/link` → simpan `PendingGoogleLink` (`google_sub`,
    `google_email`, `dosen_email`, status `pending`). Diputuskan Admin lewat
    `/admin/users` (iterasi 1; tanpa SMTP).
- `app/config.py`: `SITA_ALLOW_GOOGLE_LOGIN`, `SITA_GOOGLE_LOGIN_REDIRECT_URI`
  (default `http://localhost:8000/auth/google/callback`),
  `SITA_GOOGLE_LOGIN_SCOPES`.
- `app/main.py`: daftarkan route; handler error/access_denied → redirect
  `/login?error=...`.
- `.env.example` & `.env`: isi `SITA_GOOGLE_LOGIN_REDIRECT_URI`; catatan Google
  Cloud perlu redirect URI kedua untuk login.

### Frontend (`apps/web`)

- `auth.service.ts`: `startGoogleLogin(returnTo)` →
  `window.location.assign('/auth/google?return_to=...')` (pattern `startOAuth`
  existing). Set `VITE_AUTH_GOOGLE_PATH=/auth/google`. Tambah
  `requestGoogleLink(dosenEmail)` + mock handler.
- `AuthContext.tsx`: tambah `linkGoogleAccount`, `linkStatus`.
- Halaman baru `features/auth/GoogleLinkPage.tsx` (route `/auth/link`):
  "Email Google kamu `x@gmail.com` tidak cocok dengan akun SiTa mana pun.
  Masukkan email SiTa kamu untuk meminta penghubungan."
- `LoginPage`: tombol Google aktif (mode real) + demo (mode mock).
- Route `/auth/google/callback` diproses backend via redirect; frontend cukup
  handle `?error=`.

## Tahap 1C — Tiga menu + routing

- `apps/web/src/shared/config/navigation.ts` — dosen = 3 item: **Event Saya**
  (`/events`), **Buat Event** (`/events/new`), **Profil** (`/profile`). Admin
  tetap 5 item (`/admin/*`).
- `apps/web/src/app/App.tsx` — route dosen top-level + redirect dari
  `/lecturer/*` dan `/availability` lama (availability dosen tetap ada di route
  tapi tidak di nav).
- `apps/web/src/features/meetings/MeetingPages.tsx` (581 baris) — compact:
  - `EventsPage`: satu daftar = event dibuat + diundang, badge "menunggu
    responsmu" untuk yang pending (gabung "Event Saya" + "Undangan").
  - `EventDetailPage`: info + peserta + tombol terima/tolak.
  - `NewEventPage`: form existing (title, agenda, tanggal, jam, lokasi, cari
    peserta).
- `ProfilePage`: 3 seksi — Identitas (nama, email SiTa), Akun Google (email
  Google, status linked/mismatch + tombol hubungkan), Koneksi (Telegram +
  Google/Microsoft Calendar, dipindah utuh dari halaman existing).
- Admin & availability: tidak diubah fungsinya, hanya disesuaikan ke token
  design baru.

## Tahap 1D — Tes, lint, docs

- Update test yang menyangkut landing & nav (`auth-rbac.test.tsx`,
  `route-smoke.test.tsx`, `role-navigation.test.tsx`) — heading, link demo,
  3 menu.
- Tambah test: login page baru, route redirect `/lecturer/*` → `/events`,
  profile menampilkan status Google.
- Verifikasi: `npm run lint` (`--max-warnings=0`), `npm run test`,
  `npm run build`; backend `pytest apps/web-api/tests` + manual `uvicorn`.
- Update `apps/web/README.md` (route aktif, alur login) dan changelog
  `docs/DEVELOPMENT_PLAN.md` (prinsip #8 — keputusan scope iterasi 1).

## Fase 2 — sisa (belum dikerjakan)

Diterima di iterasi 3: rentang tanggal event (`date_start`/`date_end`),
per-event availability grid, dan free/busy per event. Sisa fase 2:

- Lock/kunci slot final sehingga poll dapat jadi `confirmed`.
- Invite token per peserta + email link, public link anonim.
- Pengiriman email (SMTP) untuk OTP sungguhan.
- Design UI fase 2 mudah ditambahkan karena token iterasi 1 sudah bersih.
