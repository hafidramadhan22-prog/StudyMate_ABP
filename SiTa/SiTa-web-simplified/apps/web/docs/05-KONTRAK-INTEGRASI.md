# Kontrak API dan Integrasi

Dokumen ini menetapkan rancangan kontrak antara frontend, backend, dan satu bot Telegram. Nama endpoint masih dapat disesuaikan, tetapi kepemilikan data, permission, dan bentuk status harus tetap konsisten.

## Ketentuan umum API

- Semua endpoint production menggunakan HTTPS dan session aman.
- Response dan request utama menggunakan JSON.
- Setiap error memakai envelope yang konsisten.
- Backend tidak mempercayai role, user ID, atau status yang dikirim frontend tanpa validasi session.
- Operasi yang mengubah data mendukung idempotensi jika dapat dipanggil ulang dari Telegram atau retry jaringan.

## Kontrak frontend inti

| Method | Endpoint | Akses | Tujuan |
|---|---|---|---|
| `GET` | `/me` | Login | Mengambil identitas, role, dan permission. |
| `POST` | `/auth/dev-login` | Dev saja | Membuat session akun contoh; wajib dimatikan pada production. |
| `POST` | `/auth/logout` | Login | Mencabut session aktif. |
| `GET` | `/lecturers?query=` | Dosen/Admin | Mencari dosen berdasarkan nama atau kode. |
| `GET` | `/availability?query=` | Dosen/Admin | Membaca pola dan override availability dosen. |
| `PUT` | `/availability/me/slots` | Dosen | Menyimpan availability milik sendiri. |
| `GET` | `/meetings` | Dosen/Admin | Membaca meeting yang boleh dilihat pengguna. |
| `POST` | `/meetings` | Dosen | Membuat meeting dan daftar peserta. |
| `GET` | `/meetings/{id}` | Dosen terkait/Admin | Membaca detail dan progres respons. |
| `POST` | `/meetings/{id}/responses/me` | Peserta | Menerima atau menolak undangan. |
| `POST` | `/meetings/{id}/cancel` | Pembuat | Membatalkan meeting. |
| `GET` | `/integrations/telegram/status` | Dosen | Membaca status tautan Telegram milik sendiri. |
| `GET` | `/integrations/telegram/link/inspect` | Token publik | Memeriksa token tautan sekali pakai. |
| `POST` | `/integrations/telegram/link/confirm` | Dosen | Mengonfirmasi token tautan sekali pakai. |
| `POST` | `/integrations/telegram/revoke` | Dosen | Mencabut tautan Telegram. |
| `POST` | `/telegram/webhook` | Telegram | Menerima update dengan secret header. |
| `GET/POST` | `/admin/users` | Admin | Membaca dan membuat akun. |
| `GET/PATCH/DELETE` | `/admin/users/{id}` | Admin | Membaca, memperbarui, dan menonaktifkan akun tanpa menghapus histori. |
| `POST` | `/admin/users/{id}/restore` | Admin | Mengaktifkan kembali akun. |
| `PUT/DELETE` | `/admin/users/{id}/availability` | Admin | Mengganti atau mengosongkan availability web. |
| `DELETE` | `/admin/users/{id}/integrations/{kind}` | Admin | Mencabut Telegram atau kalender tanpa mengekspos secret. |
| `GET` | `/admin/directory` | Admin | Membaca direktori dosen dan status snapshot. |
| `POST` | `/admin/meetings` | Admin | Membuat event web atas nama dosen. |
| `PUT/DELETE` | `/admin/meetings/{id}` | Admin | Mengedit atau membatalkan event web. |
| `GET` | `/admin/audit-logs` | Admin | Membaca jejak mutasi. |
| `GET` | `/admin/integrations` | Admin | Membaca ringkasan integrasi tanpa data rahasia. |

## Kontrak direktori dari SiTa Sidang

`PUT /integrations/sita/lecturer-directory` hanya menerima `schemaVersion`,
`snapshotId`, dan array `lecturers` berisi `code`, `name`, `active`. Request wajib
memakai `X-SiTa-Token`. Extra field ditolak. Sinkronisasi tidak membawa jadwal,
availability, Telegram ID, atau data mahasiswa dan tidak membuat akun web otomatis.

Endpoint kepemilikan seperti `/availability/me` dan `/responses/me` memakai identitas session. Frontend tidak memilih user ID lain untuk operasi tersebut.

## Login tanpa ketergantungan SSO kampus

1. Admin memprovisikan akun dosen dari data direktori yang disetujui.
2. Email kampus dipakai untuk aktivasi atau verifikasi kepemilikan alamat, bukan sebagai faktor autentikasi utama.
3. Setelah aktivasi, pengguna mendaftarkan passkey WebAuthn.
4. Backend memverifikasi challenge dan membuat session melalui cookie `HttpOnly`, `Secure`, dan `SameSite` yang sesuai.
5. Password panjang ditambah TOTP authenticator dapat disediakan sebagai fallback dengan rate limit dan audit.
6. OIDC/SAML kampus hanya ditambahkan jika izin tersedia dan tetap dipetakan ke akun SiTa yang sama.

Demo M1 hanya mencari email pada fixture lokal dan menyimpan session di browser. Perilaku tersebut bukan implementasi autentikasi production. NIST menyatakan email tidak digunakan sebagai out-of-band authenticator, sedangkan passkey/WebAuthn memberi ketahanan phishing melalui pengikatan ke domain. Rujukan: [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) dan [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## Bentuk pembuatan meeting

```json
{
  "title": "Koordinasi Kurikulum",
  "agenda": "Menyepakati pembagian pekerjaan dan tenggat berikutnya.",
  "date": "2026-08-12",
  "startTime": "09:00",
  "endTime": "10:00",
  "location": "Ruang Rapat Fakultas",
  "participantEmails": [
    "dosen02@telkomuniversity.ac.id",
    "dosen03@telkomuniversity.ac.id"
  ]
}
```

Backend mengambil nama dan email peserta dari direktori. Frontend tidak menjadi sumber kebenaran identitas dosen.

## Kontrak respons undangan

```json
{
  "response": "accepted"
}
```

Nilai `response` hanya `accepted` atau `declined`. Backend menetapkan `responded_at` dan menghitung ulang status meeting. Pada kanal Telegram, idempotensi berasal dari `update_id` serta action token server-side, bukan input bebas dari browser.

## Integrasi satu bot Telegram

Backend Telegram harus:

- menggunakan satu token bot untuk seluruh dosen;
- menerima update melalui webhook HTTPS pada production;
- memvalidasi secret webhook;
- memakai `update_id` atau action token sebagai kunci idempotensi;
- memetakan `telegram_user_id` ke user kampus melalui proses penautan;
- menolak penautan Admin sebagai identitas peserta dosen;
- tidak menaruh meeting ID mentah atau data sensitif dalam callback yang mudah dimanipulasi;
- memanggil use case meeting/availability yang sama dengan website.

Rancangan lengkap terdapat pada [Arsitektur Bot Telegram](./08-ARSITEKTUR-BOT-TELEGRAM.md).

## Event internal yang disarankan

| Event | Pemicu | Konsumen |
|---|---|---|
| `meeting.created` | Meeting berhasil disimpan | Notification worker |
| `meeting.updated` | Waktu, agenda, atau peserta berubah | Notification worker dan audit |
| `invitation.response.recorded` | Peserta merespons | Meeting status handler dan notification worker |
| `meeting.confirmed` | Aturan konfirmasi terpenuhi | Notification worker |
| `meeting.cancelled` | Pembuat membatalkan | Notification worker |
| `telegram.account.linked` | Penautan berhasil | Audit |

Event internal disimpan melalui outbox pada transaksi yang sama dengan perubahan domain agar notifikasi tidak hilang saat Telegram sedang gagal.

## Error envelope

```json
{
  "error": {
    "code": "MEETING_NOT_PARTICIPANT",
    "message": "Anda tidak terdaftar sebagai peserta meeting ini.",
    "detail": {},
    "request_id": "req_01H..."
  }
}
```

Frontend dan bot hanya menampilkan pesan aman. Stack trace, token, dan response provider mentah masuk ke log backend.

## Ekstensi kalender opsional

Google Calendar dan Microsoft Teams Calendar memakai OAuth backend, token terenkripsi, refresh token, free/busy, disconnect, dan sinkronisasi event melalui outbox. Endpoint utamanya:

| Method | Endpoint | Tujuan |
|---|---|---|
| `POST` | `/integrations/calendar/google/authorize` | Membuat authorization URL dengan state dan PKCE. |
| `GET` | `/integrations/calendar/google/callback` | Memvalidasi callback dan menyimpan token terenkripsi. |
| `POST` | `/integrations/calendar/microsoft/authorize` | Membuat authorization URL Microsoft dengan state dan PKCE. |
| `GET` | `/integrations/calendar/microsoft/callback` | Menukar code Microsoft Graph dan menyimpan token terenkripsi. |
| `GET` | `/integrations/calendar/status` | Membaca status koneksi dosen. |
| `GET` | `/integrations/calendar/free-busy` | Membaca interval sibuk tanpa isi agenda. |
| `DELETE` | `/integrations/calendar` | Revoke provider dan menghapus credential lokal. |

Provider aktif pada setiap dosen menentukan adapter free/busy dan tujuan sinkronisasi. Kalender tetap bukan blocker untuk meeting, availability manual, Telegram, atau MCP.
