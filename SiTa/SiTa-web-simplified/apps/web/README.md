# SiTa Web

SiTa adalah website tracking dan penjadwalan meeting untuk dosen Fakultas Informatika Telkom University. Dosen dapat mengelola availability, mencari waktu bersama, membuat meeting, mengundang dosen lain, dan memantau respons peserta.

Web Scheduling berdampingan dengan SiTa Sidang sebagai dua produk dengan database jadwal berbeda:

- **Website SiTa** untuk pengelolaan lengkap dan monitoring.
- **SiTa Sidang** untuk periode, mahasiswa, availability sidang, solver, dan jadwal sidang.

`web-api` menjadi sumber kebenaran untuk akun, event, availability, dan integrasi Web Scheduling. Dari SiTa Sidang hanya login/identitas dan snapshot direktori `code`, `name`, `active` yang diterima. Google Calendar dan Microsoft Teams Calendar tersedia sebagai ekstensi opsional melalui OAuth backend.

## Status implementasi

Versi saat ini mempunyai **frontend M1 dan backend yang dapat dijalankan** dengan dua role dan 20 data dosen contoh:

- **Dosen:** mengelola availability sendiri, membaca availability dosen lain, membandingkan beberapa dosen, membuat meeting, memilih peserta, dan merespons undangan.
- **Admin:** CRUD akun dosen (soft delete), CRUD event web, pengelolaan availability web, pencabutan integrasi, monitoring direktori, dan audit log.

Mode mock tetap menyimpan data di `localStorage`. Jika `VITE_USE_MOCK_API=false`, login, direktori, availability, meeting, respons, penautan Telegram, monitoring, Google Calendar, dan Microsoft Teams Calendar memakai FastAPI serta database bersama. Pengiriman Telegram nyata aktif setelah token bot dikonfigurasi. OAuth kalender aktif setelah Client ID, Client Secret, redirect URI, consent, dan Fernet key tersedia.

Website tidak mempunyai chatbot. Bot SiTa Sidang dipakai untuk membuktikan identitas login, tetapi jadwal/availability sidang tidak disalin ke database web.

Untuk production, login tidak bergantung pada izin SSO kampus. Rancangan utama adalah akun yang diprovisikan Admin berdasarkan direktori dosen, aktivasi identitas kampus, lalu passkey. Password panjang dan aplikasi authenticator dapat menjadi fallback. SSO OIDC tetap dapat ditambahkan jika kampus mengizinkan.

## Dokumentasi arsitektur

Mulai dari [indeks dokumentasi](./docs/README.md), kemudian baca:

1. [Konsep produk](./docs/01-KONSEP-PRODUK.md)
2. [Arsitektur website](./docs/02-ARSITEKTUR-WEB.md)
3. [Struktur project](./docs/03-STRUKTUR-PROJECT.md)
4. [Alur dan status](./docs/04-ALUR-DAN-STATUS.md)
5. [Kontrak integrasi](./docs/05-KONTRAK-INTEGRASI.md)
6. [Roadmap implementasi](./docs/06-ROADMAP.md)
7. [Pemetaan modul dan kepemilikan data](./docs/07-PEMETAAN-MODUL-DAN-DATA.md)
8. [Arsitektur satu bot Telegram](./docs/08-ARSITEKTUR-BOT-TELEGRAM.md)

## Menjalankan aplikasi lengkap

Kebutuhan minimum: Python 3.11, Node.js 20 LTS, dan npm 10. Jalankan API terlebih dahulu:

```powershell
cd C:\sijadwal\apps\web-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SITA_DATABASE_URL="sqlite:///./sita.db"
uvicorn app.main:app --reload
```

Lalu jalankan frontend pada terminal lain:

```powershell
cd C:\sijadwal\apps\web
Copy-Item .env.example .env
npm install
npm run dev
```

Buka URL yang ditampilkan Vite, biasanya `http://localhost:5173`. Gunakan email akun demo yang sudah terisi, atau pilih akses cepat **Dosen**/**Admin** tanpa password.

Jika dependency dan `.env` sudah tersedia:

```powershell
cd C:\sijadwal\apps\web
npm run dev
```

## Alur demo dosen

1. Masuk sebagai Dosen.
2. Buka **Availability**.
3. Gunakan tombol **Pilih tanggal**, lalu atur jam dan durasi slot 30 menit sampai 6 jam.
4. Pilih kode dosen sendiri untuk mengubah slot atau aktifkan chip kode pada mode **Gabungan**. Demo menyediakan 20 dosen agar gradasi heatmap dapat diuji.
5. Buka **Buat Event**, isi agenda, rentang tanggal, window jam yang memungkinkan (slider 30 menit), zona waktu, dan cari peserta berdasarkan nama atau kode dosen maksimal tiga karakter.
6. Buat meeting; semua undangan langsung mengisi grid slot ketersediaan — tidak ada respons terima/tolak di web.
7. Pada detail event, lihat heatmap (semakin pekat semakin banyak dosen tersedia), arahkan kursor ke sel untuk melihat "m dari n dosen tersedia", dan klik sel untuk mengosongkan/mengisi slot.
8. Jika kalender (Google/Microsoft) sudah terhubung, gunakan **Import dari Kalender**: slot sibuk dikosongkan, slot kosong diisi, dengan dialog konfirmasi.
9. Pantau status dan preview integrasi opsional yang tersedia pada demo.

## Struktur source

```text
src/
|-- app/                   router dan layout aplikasi
|-- features/
|   |-- admin/             monitoring untuk role Admin
|   |-- auth/              session, role, permission, dan guard
|   |-- availability/      availability individu dan gabungan
|   |-- integrations/      satu bot Telegram dan ekstensi kalender opsional
|   |-- meetings/          meeting, peserta, undangan, dan respons
|   |-- profile/           identitas dan koneksi akun dosen
|   `-- public/            login, 403, dan 404
|-- mocks/                 fixture khusus mode demo
|-- shared/                API client, UI generik, config, utilitas, dan tipe bersama
|-- test/                  test role, route, availability, meeting, Telegram, dan kalender
|-- index.css
`-- main.tsx
```

Batas tiap folder dan aturan dependensinya dijelaskan pada [Struktur Project](./docs/03-STRUKTUR-PROJECT.md).

## Environment frontend

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_USE_MOCK_API=false
```

Untuk mode frontend tanpa backend, ubah `VITE_USE_MOCK_API=true`. Jangan menyimpan client secret OAuth, token bot, password database, atau key enkripsi pada environment Vite karena nilainya dapat dibaca dari browser.

## Pemeriksaan kualitas

```powershell
npm run lint
npm run test
npm run build
```

## Route aktif

Dosen memakai route top-level (route `/lecturer/*` lama dialihkan otomatis ke sini):

- `/login` — login minimalis; tombol "Masuk dengan Google" di semua mode, dua pilihan role demo hanya saat mock, tautan "Masuk sebagai Admin"
- `/auth/bridge` — menghubungkan akun Google ke akun dosen: kode dosen 3 karakter → konfirmasi nama → OTP email
- `/admin/login` — login admin dengan password bersama (`SITA_ADMIN_PASSWORD`), tanpa Google
- `/link/telegram?token=demo-link-valid`
- `/403`

Dosen (menu tiga item: Event Saya, Buat Event, Profil):

- `/events`
- `/events/new`
- `/events/:id`
- `/availability` — peran dosen/Admin otomatis; legacy `/lecturer/availability` tetap berfungsi
- `/profile` — identitas, akun Google, dan koneksi Telegram/kalender

Admin:

- `/admin/dashboard`
- `/admin/events`
- `/admin/events/new`
- `/admin/events/:id`
- `/admin/events/:id/edit`
- `/admin/availability` — monitoring serta penggantian pola per dosen; tidak tampil di navigasi utama
- `/admin/users`
- `/admin/users/new`
- `/admin/users/:id/edit`
- `/admin/integrations`
- `/admin/audit-logs`

Route guard frontend membantu UX, tetapi backend production tetap wajib memvalidasi session, role, ownership, dan permission pada setiap operasi.
