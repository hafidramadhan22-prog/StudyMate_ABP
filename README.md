# StudyMate Modern Full Stack

StudyMate adalah platform kolaborasi belajar untuk mahasiswa: registrasi/login, profil akademik, grup belajar, rekomendasi partner (matchmaking), AI “Golden Hour”, dan chat grup.

## Arsitektur
- Frontend: Vue 3 + Vite (`frontend/`)
- Backend: Laravel 12 API (`backend-laravel/`)
- Database: MySQL (direkomendasikan)

## Struktur Proyek
```
studymate-platform-modern/
├─ frontend/
└─ backend-laravel/
```

## Fitur (Penjelasan)

### 1) Autentikasi
- Register, Login, Logout
- Data sesi disimpan di localStorage untuk kebutuhan prototipe (bukan konfigurasi produksi).

### 2) Profil
- Data utama: Nama, Email, Universitas, Program Studi, Semester
- Minat akademik: input manual, otomatis CAPS
- Mata kuliah yang diambil: input manual, otomatis CAPS (bisa ketik nama/kode; sistem mencocokkan jika course tersedia)
- Foto profil: upload gambar, disimpan sebagai `avatar_url`

### 3) Grup Belajar
- Buat/Edit/Hapus grup
- Join grup
- Pencarian grup realtime: 1 kolom (nama grup/topik/deskripsi/mata kuliah)
- Chat grup: hanya anggota grup yang bisa akses

### 4) Dashboard
- Grup yang diikuti: termasuk grup yang dibuat (owner otomatis menjadi anggota)
- Mata kuliah aktif: diambil dari profil (relasi user-courses)
- Sinyal kecocokan: skor berdasarkan “sering satu grup yang sama”

### 5) AI “Golden Hour”
Golden Hour adalah rekomendasi waktu belajar terbaik untuk grup berdasarkan ketersediaan (availability) anggota.
Cara kerja:
1. Sistem mengumpulkan slot availability dari semua anggota grup.
2. Menghitung slot yang paling sering muncul.
3. Slot dengan jumlah tertinggi menjadi Golden Hour, beserta persentase anggota yang cocok.

Catatan: jika availability anggota kosong, hasil akan “Belum cukup data”.

## Persyaratan
- PHP 8.2+ dan Composer
- Node.js 18+ dan npm
- MySQL 8+ (atau kompatibel)

## Setup Database (MySQL)

### Opsi A (Disarankan): Import dump bersih
File: `studymate_dump_clean.sql`

Langkah:
1. Buat database `studymate`
2. Import file `studymate_dump_clean.sql` ke database `studymate`

Dump ini berisi:
- Struktur tabel inti (termasuk `group_messages` untuk chat dan `avatar_url` untuk foto profil)
- Master data minimal (programs, courses, locations)
- Tanpa akun demo dan tanpa grup demo

### Opsi B: Jalankan migrasi Laravel
Jika tidak import dump:
1. Atur koneksi DB di `backend-laravel/.env`
2. Jalankan `php artisan migrate`

## Konfigurasi

### Backend (Laravel)
File: `backend-laravel/.env`

Contoh:
```
APP_URL=http://127.0.0.1:4000

DB_CONNECTION=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_DATABASE=studymate
DB_USERNAME=root
DB_PASSWORD=
```

Catatan penting:
- `APP_URL` digunakan untuk membentuk URL foto profil (agar tidak salah host/port).

### Frontend (Vite)
- Default base URL API ada di `frontend/src/services/api.js`.
- Jika ingin override via env, buat `frontend/.env`:
```
VITE_API_BASE_URL=http://localhost:4000/api
```

## Menjalankan Aplikasi

### Backend
```bash
cd backend-laravel
composer install
php artisan migrate
php artisan serve --host=127.0.0.1 --port=4000
```

Health check:
- `GET http://127.0.0.1:4000/api/health`

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Akses:
- Frontend: http://localhost:5173
- Backend: http://127.0.0.1:4000

## Endpoint API (Ringkas)

### Health & Bootstrap
- `GET /api/health`
- `GET /api/bootstrap`

### Auth
- `POST /api/auth/register`
- `POST /api/auth/login`

### User & Profil
- `GET /api/users/{id}`
- `PUT /api/users/{id}`
- `POST /api/users/{id}/avatar`

### Dashboard
- `GET /api/dashboard/{userId}`

### Groups
- `GET /api/groups`
- `POST /api/groups`
- `PUT /api/groups/{id}`
- `DELETE /api/groups/{id}`
- `POST /api/groups/{id}/join`
- `GET /api/groups/{id}/golden-hour`
- `GET /api/groups/{id}/messages?userId=...`
- `POST /api/groups/{id}/messages`

### Matchmaking
- `GET /api/matchmaking/{userId}`

### Admin
- `GET /api/admin/summary`
- CRUD programs/courses/locations

## Skema Data (Inti)
- `users`: data user + `university`, `program_name`, `semester`, `interests`, `avatar_url`
- `courses`: master mata kuliah
- `course_user`: relasi user mengambil mata kuliah
- `locations`: master lokasi belajar
- `study_groups`: grup belajar (course_id, location_id, schedule, capacity, owner_id)
- `group_user`: relasi anggota grup
- `group_messages`: chat grup
- `activities`: log aktivitas

## Troubleshooting

### “Could not open input file: artisan”
Pastikan Anda menjalankan perintah di folder `backend-laravel`.

### “User tidak ditemukan” saat simpan profil
Biasanya terjadi setelah import ulang DB sehingga ID user di localStorage tidak valid.
Solusi: logout → login ulang. Jika perlu hapus localStorage `studymate_user` dan `studymate_token`.

### “group_messages doesn’t exist”
Solusi: import `studymate_dump_clean.sql` atau jalankan `php artisan migrate`.

### Foto profil tidak tampil / ORB blocked
Pastikan URL avatar mengarah ke backend (port 4000) dan `APP_URL` sesuai.

## Catatan Pengembangan
Untuk menuju produksi, disarankan menambahkan:
- Middleware auth yang lebih aman (Sanctum/JWT)
- Role-based authorization untuk endpoint admin
- Chat realtime (WebSocket) jika diperlukan
