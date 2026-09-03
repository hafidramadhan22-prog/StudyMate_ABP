# Arsitektur Satu Bot Telegram SiTa

## Tujuan

SiTa menggunakan satu bot Telegram untuk seluruh dosen Fakultas Informatika. Bot berfungsi sebagai kanal pendamping website, bukan sistem penjadwalan terpisah.

Bot hanya berjalan di aplikasi Telegram. Website tidak menyediakan chatbot, percakapan bebas, atau widget pesan; website hanya menangani penautan akun dan tampilan data yang berasal dari backend bersama.

Fungsi awal bot:

- mengirim notifikasi undangan meeting;
- menampilkan ringkasan agenda;
- menerima respons Terima atau Tidak Bisa;
- mengirim pemberitahuan perubahan jadwal;
- mengirim pengingat meeting;
- membuka tautan menuju detail meeting di website.

## Posisi bot dalam sistem

```mermaid
flowchart LR
    D[Dosen] --> TG[Telegram]
    TG --> BOT[Bot SiTa]
    BOT --> HOOK[Webhook Backend]
    HOOK --> ID[Verifikasi Tautan Akun]
    ID --> UC[Use Case Meeting]
    UC --> DB[(Database SiTa)]
    UC --> OUT[(Outbox)]
    OUT --> BOT

    WEB[Website SiTa] --> UC
```

Website dan webhook berakhir pada use case yang sama. Perbedaannya hanya adapter serta cara identitas diperoleh.

## Penautan akun

1. Dosen membuka bot dan memilih **Tautkan akun**.
2. Backend menghasilkan token acak sekali pakai dengan masa berlaku singkat.
3. Bot mengirim tautan menuju website SiTa.
4. Dosen login menggunakan identitas kampus.
5. Website menampilkan username Telegram yang akan ditautkan.
6. Dosen memberi konfirmasi eksplisit.
7. Backend menyimpan pasangan `user_id` dan `telegram_user_id`.
8. Token ditandai sudah digunakan dan tidak dapat dipakai ulang.

Satu akun Telegram tidak boleh tertaut ke dua dosen aktif. Admin tidak ditautkan sebagai peserta dosen.

## Alur respons undangan

```mermaid
sequenceDiagram
    participant T as Telegram
    participant W as Webhook SiTa
    participant M as Meeting Service
    participant DB as Database

    T->>W: callback Terima + action token
    W->>W: Validasi secret, update_id, dan akun tertaut
    W->>M: respondToInvitation(user, meeting, accepted)
    M->>DB: Validasi peserta dan simpan respons
    M->>DB: Hitung ulang status meeting
    M-->>W: Status terbaru
    W-->>T: Edit pesan dan tampilkan hasil
```

Callback tidak membawa data sensitif. Action token di server mereferensikan meeting, aksi yang diizinkan, dan tanggal kedaluwarsa.

## Command dan callback tahap awal

| Interaksi | Tujuan |
|---|---|
| `/start` | Memulai bot dan memeriksa status tautan. |
| `/undangan` | Melihat undangan yang masih membutuhkan respons. |
| `/agenda` | Melihat meeting terdekat milik dosen. |
| Tombol `Terima` | Menyimpan respons accepted. |
| Tombol `Tidak Bisa` | Menyimpan respons declined. |
| Tombol `Buka Website` | Membuka route detail meeting yang sesuai. |

Pembuatan meeting melalui percakapan bebas tidak termasuk tahap awal. Meeting dibuat melalui form website agar alurnya sederhana dan dapat divalidasi.

## Data minimum tautan Telegram

| Field | Keterangan |
|---|---|
| `user_id` | ID user SiTa. |
| `telegram_user_id` | ID numerik Telegram, bukan username. |
| `telegram_username` | Informasi tampilan yang dapat berubah. |
| `status` | `linked`, `revoked`, atau `blocked`. |
| `linked_at` | Waktu tautan berhasil. |
| `revoked_at` | Waktu tautan dicabut. |

## Idempotensi dan konsistensi

- `update_id` Telegram dicatat untuk mencegah pemrosesan ulang.
- Setiap action token hanya mewakili satu aksi yang diizinkan.
- Respons yang sama boleh dikirim ulang dan menghasilkan keadaan akhir yang sama.
- Respons yang berbeda setelah meeting terkunci mengikuti aturan perubahan respons backend.
- Bot selalu menampilkan status hasil dari backend, bukan status yang diasumsikan dari tombol.

## Keamanan

- Token bot disimpan sebagai secret backend.
- Webhook memakai HTTPS dan secret token.
- Log tidak menyimpan token penautan atau payload sensitif secara utuh.
- Action token memiliki masa berlaku dan ditandatangani atau disimpan server-side.
- Permission dan ownership divalidasi pada use case backend.
- Rate limit diterapkan untuk command, callback, dan proses penautan.

## Penanganan kegagalan

- Meeting tetap tersimpan walaupun Telegram sedang tidak tersedia.
- Outbox mencoba ulang notifikasi dengan batas dan backoff.
- Callback yang sudah berhasil tidak diproses dua kali.
- Jika akun memblokir bot, status tautan diperbarui tanpa menghapus histori meeting.
- Pengguna selalu dapat merespons melalui website ketika Telegram bermasalah.

## Status implementasi

Backend telah menyediakan webhook dengan secret header, deduplikasi `update_id`, `/start`, `/agenda`, `/undangan`, token tautan sekali pakai, callback respons pendek, penyimpanan tautan, dan outbox notifikasi. Aktivasi pada `@sijadwal_ai_bot` tetap memerlukan token BotFather dan URL HTTPS milik deployment; keduanya disimpan di environment backend, bukan frontend atau repository.
