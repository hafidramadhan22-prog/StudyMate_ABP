# Konsep Produk SiTa

## Ringkasan

SiTa adalah sistem informasi berbasis website untuk dosen Fakultas Informatika. Tujuan utamanya adalah mempermudah dosen dalam:

- mencatat availability;
- mencari waktu yang sama-sama tersedia;
- membuat dan menjadwalkan meeting;
- memilih dosen yang perlu hadir;
- menerima atau menolak undangan;
- melacak progres respons peserta sampai meeting siap dilaksanakan.

Setelah backend tersedia, satu bot Telegram SiTa menjadi kanal pendamping website untuk notifikasi, pengingat, melihat agenda, dan merespons undangan. Website dan bot tidak boleh menyimpan keadaan meeting yang berbeda.

Bot tidak ditanam sebagai chatbot di website. Website hanya menampilkan status penautan, tombol menuju alur Telegram, dan data hasil tindakan bot yang sudah tersimpan pada backend.

## Masalah yang diselesaikan

Tanpa SiTa, pencarian waktu dan konfirmasi meeting tersebar di percakapan pribadi atau grup. Pengguna sulit mengetahui siapa yang tersedia, siapa yang belum merespons, dan jadwal mana yang sudah final.

SiTa menyatukan tiga informasi utama:

1. **Siapa yang perlu hadir.**
2. **Kapan para dosen tersedia.**
3. **Bagaimana status meeting dan respons setiap peserta.**

## Pengguna dan tanggung jawab

### Dosen

Dosen dapat:

- mengatur availability miliknya sendiri;
- melihat availability dosen lain dalam mode baca-saja;
- memilih beberapa dosen untuk melihat availability gabungan;
- membuat meeting berisi judul, agenda, tanggal, waktu, lokasi, dan peserta;
- melihat meeting yang dibuat dan progres respons pesertanya;
- menerima atau menolak undangan melalui website;
- menautkan akun Telegram miliknya untuk tindakan cepat pada fase integrasi.

### Admin

Admin dapat:

- melihat ringkasan aktivitas meeting;
- melihat seluruh meeting sesuai permission;
- melihat direktori dan status akun dosen;
- melihat availability dalam mode baca-saja;
- memonitor status integrasi website dan bot Telegram.

Admin tidak boleh mengubah availability, membuat keputusan respons, atau bertindak sebagai peserta atas nama dosen.

## Ruang lingkup inti

| Kemampuan | Termasuk inti |
|---|---|
| Login, session, role, dan permission | Ya |
| Direktori dosen Informatika | Ya |
| Availability individual dan gabungan | Ya |
| Pembuatan dan tracking meeting | Ya |
| Undangan serta respons peserta | Ya |
| Satu bot Telegram untuk seluruh dosen | Ya, setelah backend |
| Google/Microsoft Calendar | Opsional setelah alur inti stabil |
| Solver otomatis, AI, atau orkestrator percakapan | Tidak |

### Keputusan login

SiTa tidak mewajibkan SSO kampus. Admin memprovisikan akun berdasarkan direktori dosen, pengguna mengaktifkan identitasnya, lalu passkey menjadi metode masuk utama. Password panjang dengan aplikasi authenticator dapat menjadi fallback. OIDC/SAML kampus tetap dapat ditambahkan sebagai adapter opsional jika izin tersedia, tanpa mengubah role atau kepemilikan akun SiTa.

## Istilah produk

| Istilah | Arti |
|---|---|
| Availability | Waktu ketika seorang dosen menyatakan dapat menghadiri meeting. |
| Meeting | Pertemuan yang mempunyai pembuat, agenda, waktu, lokasi, peserta, dan status. |
| Undangan | Permintaan kepada seorang dosen untuk merespons meeting. |
| Respons | Jawaban `belum merespons`, `diterima`, atau `tidak bisa hadir`. |
| Tracking meeting | Pemantauan status meeting dan respons setiap peserta. |
| Gabungan | Perbandingan availability dari dosen yang dipilih. |
| Satu bot | Satu identitas bot Telegram yang melayani seluruh dosen dan terhubung ke backend SiTa. |

Source M1 masih memakai nama teknis `AcademicEvent` pada beberapa tipe. Dokumentasi menggunakan istilah **meeting** sebagai istilah produk dan migrasi nama teknis dilakukan saat kontrak backend dikunci.

## Prinsip produk

1. **Sederhana:** alur utama dapat digunakan tanpa solver atau AI.
2. **Kepemilikan jelas:** dosen hanya mengubah availability dan respons miliknya.
3. **Satu sumber kebenaran:** website dan Telegram selalu membaca data backend yang sama.
4. **Konfirmasi eksplisit:** status meeting berubah berdasarkan respons yang tersimpan, bukan asumsi frontend.
5. **Privasi:** pengguna lain tidak melihat detail agenda pribadi di balik availability.
6. **Mudah dilacak:** pembuat meeting dapat melihat peserta yang menerima, menolak, atau belum menjawab.
7. **WIB sebagai tampilan utama:** production tetap menyimpan waktu secara konsisten dengan timezone IANA.

## Status saat ini

Mode mock menyimpan data lokal pada browser untuk demonstrasi. Mode API memakai backend bersama untuk meeting, availability, Telegram, MCP, Google Calendar, dan Microsoft Teams Calendar. Tersedia 20 dosen contoh agar pemilihan gabungan dan gradasi availability dapat diuji. Deployment production serta autentikasi non-demo tetap memerlukan konfigurasi infrastruktur dan keputusan kampus.

## Kriteria keberhasilan produk inti

- Dosen dapat menemukan waktu bersama tanpa bertanya satu per satu.
- Dosen dapat membuat meeting dan memilih peserta dari direktori.
- Setiap peserta dapat memberikan respons yang tercatat.
- Pembuat dapat mengetahui progres respons dengan jelas.
- Respons dari Telegram nantinya langsung terlihat di website tanpa duplikasi data.
