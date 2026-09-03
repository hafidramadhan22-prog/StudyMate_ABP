# Dokumentasi Arsitektur SiTa Web

Folder ini adalah acuan arsitektur website SiTa setelah revisi konsep produk. SiTa merupakan sistem informasi untuk dosen Fakultas Informatika dalam mencatat availability, mencari waktu bersama, membuat meeting, mengundang peserta, dan melacak respons meeting.

Arsitektur inti mempunyai dua kanal pengguna:

1. **Website SiTa** untuk pengelolaan lengkap.
2. **Satu bot Telegram SiTa** untuk notifikasi dan tindakan cepat.

Kedua kanal memakai backend dan data yang sama. Bot Telegram bukan aplikasi penjadwalan kedua dan tidak mempunyai database meeting sendiri.

## Urutan baca

1. [Konsep produk](./01-KONSEP-PRODUK.md)
2. [Arsitektur website](./02-ARSITEKTUR-WEB.md)
3. [Struktur project frontend](./03-STRUKTUR-PROJECT.md)
4. [Alur fungsional dan status](./04-ALUR-DAN-STATUS.md)
5. [Kontrak API dan integrasi](./05-KONTRAK-INTEGRASI.md)
6. [Roadmap implementasi](./06-ROADMAP.md)
7. [Pemetaan modul dan kepemilikan data](./07-PEMETAAN-MODUL-DAN-DATA.md)
8. [Arsitektur bot Telegram](./08-ARSITEKTUR-BOT-TELEGRAM.md)
9. [Arsitektur MCP](./09-ARSITEKTUR-MCP.md)
10. [Integrasi Google Calendar](./10-INTEGRASI-GOOGLE-CALENDAR.md)
11. [Integrasi Microsoft Teams Calendar](./11-INTEGRASI-MICROSOFT-TEAMS-CALENDAR.md)

## Keputusan arsitektur utama

- Role aplikasi hanya **Dosen** dan **Admin**.
- Login production tidak bergantung pada SSO kampus: akun diprovisikan Admin dan passkey menjadi opsi utama; SSO hanya adapter tambahan jika diizinkan.
- Dosen adalah pengguna utama untuk meeting dan availability.
- Admin memonitor data dan integrasi; Admin tidak menjawab undangan atau mengubah availability atas nama dosen.
- Website dan bot Telegram memanggil use case backend yang sama.
- Website tidak mempunyai chatbot; bot SiTa hanya tersedia melalui Telegram sebagai kanal eksternal.
- Backend dan database menjadi sumber kebenaran production.
- Availability dosen lain ditampilkan sebagai tersedia/tidak tersedia, bukan isi agenda pribadi.
- Frontend memakai struktur feature-first dan tidak menyimpan secret integrasi.
- Google Calendar dan Microsoft Teams Calendar adalah ekstensi opsional dengan OAuth backend, free/busy, token terenkripsi, dan sinkronisasi event terkonfirmasi.

## Cara membaca status implementasi

- **Sudah ada:** UI, route, role guard, mode mock, FastAPI, database, API meeting/availability, webhook dan account linking Telegram, serta server MCP.
- **Membutuhkan konfigurasi deployment:** token `@sijadwal_ai_bot`, secret webhook, HTTPS publik, PostgreSQL, dan autentikasi production.
- **Membutuhkan kredensial eksternal:** OAuth Google/Microsoft hanya aktif setelah Client ID, Client Secret, redirect URI, consent, dan Fernet key dikonfigurasi.

Dokumen alur membedakan mode mock, implementasi backend yang sudah berjalan, dan kebutuhan production yang masih memerlukan kredensial/infrastruktur eksternal.

Dokumen ini mengikuti source `apps/web` dan `apps/web-api` per 18 Agustus 2026. Perubahan role, alur meeting, aturan availability, Telegram, atau MCP harus memperbarui dokumen terkait dalam perubahan yang sama.
