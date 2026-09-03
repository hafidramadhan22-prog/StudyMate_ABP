# Integrasi Microsoft Teams Calendar SiTa

## Tujuan

Microsoft Teams menampilkan kalender Microsoft 365/Outlook pengguna. SiTa
mengakses kalender itu melalui Microsoft Graph delegated OAuth. Adapter ini
membaca interval sibuk tanpa mengambil isi agenda dan menulis event SiTa setelah
seluruh peserta menerima meeting. Untuk dosen pembuat, event meminta online
meeting provider `teamsForBusiness` agar akun yang berlisensi menghasilkan tautan
Microsoft Teams.

## Izin

- `openid`, `profile`, dan `email` untuk identitas akun eksternal;
- `offline_access` agar backend menerima refresh token;
- `User.Read` untuk membaca alamat akun yang terhubung;
- delegated `Calendars.ReadWrite` untuk membaca jadwal dan membuat event.

SiTa tidak meminta application permission untuk membaca seluruh mailbox
organisasi. Setiap dosen memberi consent untuk kalender miliknya sendiri.

## Alur OAuth

```mermaid
sequenceDiagram
    participant D as Dosen
    participant W as Website
    participant A as Backend SiTa
    participant E as Microsoft Entra
    participant G as Microsoft Graph
    participant DB as Database

    D->>W: Hubungkan Microsoft Teams Calendar
    W->>A: POST /integrations/calendar/microsoft/authorize
    A->>DB: Simpan hash state + PKCE verifier (10 menit)
    A-->>W: authorizationUrl
    W->>E: Redirect login dan consent
    E->>A: callback code + state
    A->>A: Validasi session, user, state, expiry, PKCE
    A->>E: Tukar code menjadi access/refresh token
    A->>G: GET /me untuk alamat akun
    A->>DB: Simpan token terenkripsi Fernet
    A-->>W: Redirect profil dengan status connected
```

## Free/busy dan event

Endpoint umum `GET /integrations/calendar/free-busy` memilih adapter berdasarkan
provider aktif dosen. Untuk Microsoft, backend memanggil
`POST /me/calendar/getSchedule` dan hanya mengembalikan pasangan `start`/`end`.
Isi agenda Microsoft tidak diteruskan ke website.

Outbox `calendar.meeting.fixed` membuat event melalui `POST /me/events`
setelah pembuat mengunci event. Constraint unik `meeting_id`, `user_id`, dan
`provider` serta `transactionId` mencegah event ganda saat worker melakukan
retry. Waktu lokal menggunakan `Asia/Jakarta`/`SE Asia Standard Time`.

## Keamanan dan disconnect

- Client Secret, access token, refresh token, dan Fernet key hanya berada di backend.
- Token disimpan terenkripsi dan access token diperbarui otomatis.
- State di-hash, sekali pakai, dan kedaluwarsa setelah sepuluh menit.
- Authorization code diikat dengan PKCE.
- Frontend tidak pernah menerima token Microsoft.
- Disconnect menghapus credential lokal tanpa meminta izin tinggi untuk mencabut
  seluruh sesi Microsoft pengguna. Pengguna/admin dapat mencabut consent aplikasi
  secara global melalui pengaturan akun atau Microsoft Entra.

## Konfigurasi

Daftarkan platform **Web** pada Microsoft Entra dengan redirect URI:

```text
http://localhost:8000/integrations/calendar/microsoft/callback
```

Environment backend:

```env
SITA_MICROSOFT_CLIENT_ID=
SITA_MICROSOFT_CLIENT_SECRET=
SITA_MICROSOFT_TENANT_ID=organizations
SITA_MICROSOFT_REDIRECT_URI=http://localhost:8000/integrations/calendar/microsoft/callback
SITA_FERNET_KEY=
```

Nilai `organizations` menerima akun kerja/sekolah. Untuk production kampus,
gunakan tenant ID Microsoft Entra kampus agar login tidak terbuka ke organisasi
lain. Redirect production wajib HTTPS dan harus didaftarkan persis pada Entra.
