# Kenapa bot dosen butuh izin Secret Manager

Ditulis 14 Agustus 2026 untuk Iqbal, dan boleh diteruskan ke Pak Rifki apa adanya.

Pertanyaannya wajar dan sering: kenapa bot admin bisa jalan tanpa izin apa pun, sementara
bot dosen berhenti menunggu satu peran. Jawabannya bukan soal bot, melainkan soal **tempat
keduanya berjalan**.

---

## 1. Masalahnya sederhana: bot butuh token, dan token itu rahasia

Bot Telegram dikendalikan lewat satu teks panjang, kira-kira 46 karakter, yang disebut
token. Siapa pun yang memegangnya **adalah** bot itu: bisa membaca semua pesan yang masuk,
membalas atas nama bot, dan mengirim pesan ke siapa pun yang pernah menghubunginya.

Untuk sistem ini artinya konkret. Yang memegang token bot dosen bisa mengirim pesan ke 183
dosen sebagai SiTa, menerima sidang atas nama mereka, dan mengubah ketersediaan orang.

Jadi pertanyaannya bukan "perlukah token disimpan", tapi **di mana menyimpannya**.

---

## 2. Di laptop, jawabannya gampang: taruh di berkas

Selama ini token ada di berkas `.env` di laptop Iqbal. Yang menjaganya cuma satu hal:
berkas itu ada di komputernya, dan komputernya dia yang pegang.

Itu cukup, karena prosesnya **berjalan sebagai Iqbal**, di mesin yang dia kuasai, dengan
disk yang isinya bertahan.

---

## 3. Di Cloud Run, ketiga hal itu tidak ada

Cloud Run bukan komputer yang menyala terus. Ia menjalankan aplikasi dalam **kontainer**,
dan kontainer itu:

- **Dibuat ulang tiap kali ada pesan masuk**, lalu dibuang lagi saat sepi. Itu justru yang
  membuat biayanya Rp 0, karena kita tidak membayar mesin yang menganggur
- **Tidak punya disk yang bertahan.** Apa pun yang ditulis ke dalamnya hilang saat ia mati
- **Tidak berjalan sebagai orang.** Ia berjalan sebagai *service account*, semacam akun
  robot milik project

Jadi `.env` tidak bisa ikut. Tidak ada tempat menaruhnya, dan tidak ada "Iqbal" di sana.

---

## 4. Tiga cara menaruh token, dan kenapa dua di antaranya buruk

**Cara pertama: masukkan token ke dalam image aplikasi.**

Image itu paket berisi kode yang dijalankan Cloud Run, dan ia disimpan di Artifact
Registry. Masalahnya, siapa pun yang boleh menarik image itu ikut mendapat tokennya,
sekarang maupun tahun depan. Menggantinya berarti membangun ulang seluruh image. **Rahasia
yang masuk ke dalam image tidak bisa ditarik kembali.**

**Cara kedua: tempel sebagai variabel biasa di konfigurasi layanan.**

Bisa, dan tidak butuh izin apa pun. Tapi token itu lalu tersimpan sebagai **teks biasa** di
konfigurasi Cloud Run, terbaca siapa pun yang punya akses lihat ke project, dan ikut
tercetak di berbagai tempat yang menampilkan konfigurasi.

**Cara ketiga: Secret Manager.**

Layanan Google khusus menyimpan rahasia. Isinya terenkripsi, tiap pembacaan tercatat siapa
dan kapan, dan menggantinya cukup menambah versi baru tanpa menyentuh kode maupun image.
Biayanya Rp 1.084 per rahasia per bulan.

Cara ketiga yang dipakai. Dua yang pertama bukan lebih hemat, cuma lebih mudah bocor.

---

## 5. Cara kerjanya, langkah demi langkah

```
1. Rahasia disimpan sekali        Iqbal  ->  Secret Manager
2. Layanan dideploy, dan diberi tahu rahasia mana yang dipakai
3. Ada pesan Telegram masuk       Telegram  ->  Cloud Run
4. Kontainer bangun
5. Kontainer meminta rahasianya   kontainer  ->  Secret Manager
6. Secret Manager memeriksa: "yang meminta ini boleh tidak?"
7. Kalau boleh, isinya diberikan sebagai variabel lingkungan
8. Bot jalan, menjawab, lalu tidur lagi
```

Yang menentukan ada di **langkah 6**, dan di situlah kita berhenti sekarang.

---

## 6. Yang meminta itu robot, bukan Iqbal

Ini bagian yang paling sering membingungkan, jadi disebut terpisah.

Ada **dua identitas** yang terlibat, dan keduanya beda:

| Siapa | Perannya | Bisa apa |
|---|---|---|
| **Iqbal**, `iqbal123.2004@gmail.com` | `roles/editor` | Membuat Cloud SQL, VM, Cloud Run, menyimpan rahasia |
| **Robot Cloud Run**, `198515144446-compute@...` | `roles/editor` | Menjalankan kontainer |

Waktu bot dosen bangun dan meminta tokennya, yang meminta **robot itu**, bukan Iqbal. Jadi
yang butuh izin baca rahasia juga robot itu, bukan Iqbal.

Dan robot itu sekarang **tidak boleh** membacanya.

---

## 7. Kenapa Editor tidak boleh membaca rahasia, dan itu memang disengaja Google

Peran `Editor` sangat luas: boleh membuat basis data, menghapus server, mengubah
konfigurasi apa pun. Tapi Google **sengaja mengeluarkan pembacaan rahasia dari Editor**.

Alasannya masuk akal kalau dibalik: kalau Editor otomatis boleh membaca rahasia, maka semua
orang yang bisa deploy juga bisa mengintip seluruh sandi basis data, token bot, dan sandi
email fakultas. Memisahkan keduanya berarti **bisa menjalankan sistem tidak sama dengan
boleh membaca isinya**.

Jadi ini bukan konfigurasi yang terlewat. Ini keputusan rancangan Google, dan menurut kami
keputusan yang benar.

Diuji langsung, bukan ditebak:

```
resourcemanager.projects.setIamPolicy   TIDAK
secretmanager.versions.access           TIDAK
cloudsql.instances.create               ya
run.services.create                     ya
artifactregistry.repositories.create    ya
cloudbuild.builds.create                ya
```

---

## 8. Kenapa Iqbal tidak bisa memberi izin itu sendiri

Memberi peran kepada siapa pun berarti mengubah IAM, dan itu `setIamPolicy`, yang juga
**tidak** ada di Editor. Yang punya cuma Owner.

Jadi bukan soal Iqbal kurang teliti mencari menunya. Tombolnya memang tidak ada untuk
perannya.

---

## 9. Apa yang diminta, dan dua bentuknya

**Bentuk paling sempit**, sekali pakai. Pak Rifki memberi izin baca ke robotnya, untuk tiap
rahasia:

> Secret Manager → centang rahasianya → panel **Permissions** → **ADD PRINCIPAL** →
> `198515144446-compute@developer.gserviceaccount.com` → peran **Secret Manager Secret
> Accessor** → Save

Selesai untuk hari ini, tapi harus diulang tiap ada rahasia baru.

**Bentuk yang disarankan**, sekali untuk seterusnya. Akun Iqbal diberi
`roles/secretmanager.admin`:

> IAM & Admin → IAM → **GRANT ACCESS** → `iqbal123.2004@gmail.com` → **Secret Manager
> Admin** → Save

Yang berubah dengan peran itu: Iqbal bisa mengatur sendiri izin rahasia, dan bisa membaca
isinya. Yang **tidak** berubah: tidak menyentuh billing, tidak bisa menghapus project,
tidak bisa mengubah peran orang lain. Cakupannya hanya Secret Manager di project ini.

Disarankan yang kedua karena rahasianya akan bertambah. Sekarang ada dua, dan saat produksi
menjadi tujuh: dua token bot, dua secret webhook, sandi basis data, sandi SMTP, dan
kredensial Google Sheets.

---

## 10. Kenapa bot admin tidak butuh ini sama sekali

Karena bot admin **tidak berjalan di Cloud Run**. Ia berjalan di VM, dan VM itu komputer
biasa dengan disk yang bertahan. Jadi rahasianya cukup ditaruh di berkas `.env`, persis
seperti di laptop.

Bot admin ada di VM bukan karena hemat, melainkan karena Hermes menyimpan seluruh riwayat
percakapannya di basis data lokal. Kontainer Cloud Run yang tidak punya disk akan membuat
bot itu lupa semua percakapan tiap kali tidur.

Jadi kedua bot memang berbeda rumahnya, dan karena itu berbeda pula cara menyimpan
rahasianya:

| | Bot admin | Bot dosen |
|---|---|---|
| Rumahnya | VM | Cloud Run |
| Punya disk yang bertahan | ya | tidak |
| Rahasianya di | berkas `.env` | Secret Manager |
| Butuh izin tambahan | tidak | **ya** |

---

## 11. Kalau Pak Rifki bertanya "memang tidak ada jalan lain?"

Ada, dan sudah dipertimbangkan:

- **Taruh token di konfigurasi layanan sebagai teks biasa.** Jalan hari ini tanpa izin
  siapa pun, tapi tokennya jadi terbaca siapa pun yang punya akses lihat ke project. Untuk
  token yang bisa mengirim pesan ke 183 dosen, itu terlalu murah harganya
- **Pindahkan bot dosen ke VM juga.** Bisa, tapi harganya sekitar Rp 15 juta setahun karena
  mesinnya harus hidup terus, dibandingkan Rp 0 di Cloud Run. Itu membatalkan alasan utama
  memilih Cloud Run
- **Tunda sampai produksi.** Bisa, tapi berarti masalah deploy baru ketahuan saat 183 dosen
  sudah menunggu, bukan sekarang saat datanya masih dummy

Yang diminta satu peran, sekali, kurang dari satu menit lewat konsol.
