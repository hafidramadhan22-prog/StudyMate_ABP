# Keputusan final Web Scheduling — 28 Agustus 2026

Status: **disetujui dosen pembimbing dan dieksekusi**.

## Keputusan

1. Web Scheduling dipindahkan ke repositori baru **`TelU-FKI/SiTa-Web-Scheduling`**.
2. Database jadwal Web Scheduling dan database jadwal SiTa Sidang **tetap terpisah**.
3. Data yang boleh dibagikan dari SiTa Sidang ke Web Scheduling hanya direktori dosen:
   `code`, `name`, dan `active`.
4. Admin Web Scheduling mempunyai pengelolaan lengkap untuk domain web: akun dosen,
   event web, availability web, pencabutan integrasi, monitoring, dan audit log.
5. Admin Web Scheduling tidak dapat mengubah jadwal sidang, availability sidang, atau
   data mahasiswa pada database SiTa Sidang.

## Batas sistem

```text
SiTa Sidang (apps/api)                         Web Scheduling (apps/web-api)
┌────────────────────────────┐                 ┌────────────────────────────┐
│ dosen, mahasiswa, periode  │  snapshot PUT   │ lecturer_directory_entries│
│ jadwal sidang, availability├────────────────>│ users, meetings            │
│ Telegram identity          │ code/name/active│ availability, integrations │
└────────────────────────────┘                 └────────────────────────────┘
           tidak ada shared DB / cross-database query
```

Snapshot memakai `schemaVersion: 1`, digest SHA-256 sebagai `snapshotId`, dan shared
service token pada header `X-SiTa-Token`. Pengiriman idempotent. Snapshot tidak membuat
akun web otomatis; admin memprovisikan akun dan mencocokkannya melalui kode dosen.

Field jadwal, availability, Telegram ID, email, nomor telepon, KK, JFA, dan data
kepegawaian ditolak oleh skema endpoint. Kegagalan Web Scheduling juga tidak boleh
menggagalkan impor atau penjadwalan sidang.

## Definisi “admin lengkap”

- Akun: create, read, update, nonaktifkan (soft delete), aktifkan kembali, dan pencabutan
  sesi aktif. Hard delete tidak digunakan agar histori tidak rusak.
- Event web: buat atas nama dosen, baca semua, edit selama terbuka, finalisasi, dan
  batalkan (soft delete).
- Availability web: lihat, ganti deterministik, dan kosongkan.
- Integrasi: lihat status dan cabut tautan bermasalah tanpa memperlihatkan secret.
- Audit: setiap mutasi mencatat aktor, aksi, target, metadata aman, dan waktu.
- Admin dapat membaca rekap slot, tetapi tidak boleh mengisi respons/slot sebagai dosen.

## Dampak yang diterima

Karena jadwal tidak dibagi, Web Scheduling tidak memblokir slot sidang dan sebaliknya.
Bentrok lintas-sistem masih mungkin dan bukan diselesaikan dengan shared database. Jika
fitur pencegahan bentrok diperlukan kemudian, ia harus dirancang sebagai kontrak layanan
baru dan disetujui terpisah.

## Bukti implementasi

- `apps/web-api/tests/test_directory_sync.py`: kontrak tiga field, autentikasi service,
  digest, idempotensi, tanpa auto-provision, dan isolasi jadwal/availability.
- `apps/web-api/tests/test_admin_crud.py`: CRUD, RBAC, audit, soft delete, session revoke,
  availability, event, dan integrasi.
- `apps/api/scripts/uji_direktori_web.py`: snapshot dari sisi SiTa Sidang tanpa jaringan
  dan tanpa menyentuh database sungguhan.
- `apps/web/src/test/admin-crud.test.tsx`: alur admin dan penjelasan batas dua database.
