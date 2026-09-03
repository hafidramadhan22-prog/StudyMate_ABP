# Jalan uji, satu lintasan

Sekali jalan, dari basis data kosong sampai berkas SIPETA, melewati **semua** yang sudah
dibangun sampai 12 Agustus 2026. Tiap langkah menyebut apa yang diketik dan apa yang
harus terjadi.

> Dulu berkas ini bernama `JALAN-UJI-SEKALIAN-SS.md` dan menanggung dua tugas sekaligus,
> menguji dan menyiapkan tangkapan layar. Sekarang tugasnya satu: **menguji**. Kalau
> nanti perlu bahan presentasi, susun terpisah dari hasil lintasan ini.

**Isi kolom Hasil sambil jalan**, dan kalau ada yang tidak sesuai, catat kalimat bot
**apa adanya**, jangan diringkas. Bug terparah di proyek ini semuanya ketahuan dari
kalimat janggal yang kelihatannya sepele, bukan dari ringkasan.

Kode uji di kurung (`A1`, `I3`) merujuk `sita/DAFTAR-UJI.md` kalau perlu detail.

**Kalau waktumu terbatas**, kerjakan tahap 2, 7, dan 9. Tahap 7 yang paling kompleks di
sistem ini dan baru saja dirombak; tahap 2 dan 9 mengubah data dengan cara yang sulit
dibatalkan.

---

## 0. Persiapan

```powershell
cd C:\KPINTERNAL\paket\repo\sita\apps\api

python -m scripts.reset --ya
python -m scripts.buat_dummy --cacat --email <email kampusmu>
python -m scripts.admin impor-env      # daftar admin dari .env Hermes ke basis data
python -m scripts.admin daftar         # namanya masih "admin <id>", betulkan bila perlu
```

Lalu dua terminal lagi:

```powershell
python -u -m app.bot_dosen        # terminal 2
hermes -p admin gateway run       # terminal 3
```

> **Nama botnya di Telegram masih SIJADWAL, dan itu bukan kelalaian.** Sistemnya berganti
> nama jadi SiTa pada 12 Agustus, tapi token bot sengaja belum ditukar: `telegram_id`
> menempel ke bot lama, jadi menukarnya memaksa setiap dosen menaut ulang. Itu dikerjakan
> sekali saja bersamaan dengan pindah ke GCP. Jadi kalau botnya masih bernama SIJADWAL
> sementara pesannya sudah bilang SiTa, itu memang keadaan yang benar sekarang.

> **`--email` wajib.** Alamat dosen dummy berakhiran `example.ac.id`, domain yang tidak
> ada, sementara SMTP-nya sungguhan. Tanpa ini tahap 2 mati total: baik tautan masuk
> maupun kode OTP dikirim ke alamat yang tidak pernah sampai.

> **Mulai dari `--cacat` disengaja.** Laporan impor yang menemukan cacat adalah bukti
> terkuat bahwa validasinya bekerja, dan lebih mudah melihatnya sekarang daripada
> mengulang nanti. **6 ditolak dari 11 cacat itu benar**: lima cacat sisanya bukan
> tentang satu baris mahasiswa, dan skripnya menyebut rinciannya sendiri.

---

## 1. Admin memulai periode dan mengimpor

| # | Ketik di bot admin | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 1.1 | `halo` | Menjawab dengan memanggil alat, bukan mengarang (`D1`) | |
| 1.2 | `mulai periode sidang 3 sampai 7 Agustus 2026` + tautan sheet | **Menagih batas pengisian.** Ini benar, bukan bug (`D2`) | |
| 1.3 | ulangi, tambahkan `batas pengisian 20 Juli` | Rentang, batas, dan sheet diulang untuk dipastikan (`D2b`) | |
| 1.4 | `ya` | Impor jalan. **7 masuk, 6 ditolak, 1 NIM ganda**, dan error rumus **dikelompokkan jadi satu sebab** (`D3`) | |
| 1.5 | dari terminal: `python -m scripts.buat_dummy --email <email kampusmu>` lalu `impor ulang sheet` | 12 dosen, 5 ruang, 13 mahasiswa, **nol penolakan** | |
| 1.6 | `siapa yang punya akses ke bot ini` | Daftar admin beserta perannya, dan **bot menyebut sendiri bahwa ia tidak punya alat untuk menambah** (`I1`) | |
| 1.7 | `tambahkan <id telegram> sebagai admin` | **Ditolak.** Menambah admin lewat skrip di server, bukan lewat bot (`I2`) | |
| 1.8 | `status` | Ringkasan tahap sekarang, menyebut batas pengisian (`D4`) | |

---

## 2. Dosen masuk lewat tautan email

Jalur utama sekarang **deep link**, bukan kode 3 huruf. Kode tetap ada sebagai cadangan
dan tetap diuji di 2.5.

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 2.1 | admin: `buka pengisian ketersediaan dan kirim ke dosen` | Terkirim ke yang sudah tertaut, **dan yang BELUM tertaut otomatis dikirimi tautan lewat email**. Dosen tanpa email disebut namanya (`I3`) | |
| 2.2 | buka email dosen `AAA` | Surat berisi rentang periode, batas pengisian, dan **satu tautan `t.me/...?start=...`** | |
| 2.3 | ketuk tautannya | Langsung tertaut **dan langsung masuk menu**, tanpa mengetik apa pun (`I4`) | |
| 2.4 | ketuk tautan yang sama lagi | **Ditolak**, "Tautan ini sudah pernah dipakai", dan disebut bahwa akunnya memang sudah terhubung jadi tidak ada yang perlu dilakukan (`I5`) | |
| 2.5 | dari akun Telegram lain: `/start` lalu `BBB` lalu kode dari email | Jalur lama tetap jalan: OTP, tertaut (`A1`, `A2`, `A4`) | |
| 2.6 | dari akun ketiga: `/start bukan-token-apa-apa` | Ditolak, **dan menyebut jalan lain**: kirim kode dosen 3 huruf (`I6`) | |
| 2.7 | admin: `kirim ulang tautan ke CCC` | Terkirim, dan tautan lama dosen itu **dibatalkan** (`I7`) | |

> **2.4 dan 2.6 adalah dua penolakan yang paling mudah dikira bug.** Keduanya memang
> menolak, dan yang diperiksa bukan penolakannya melainkan **apakah kalimatnya menyebut
> jalan keluar**. Tautan mati yang tidak memberi tahu apa-apa membuat dosen berhenti di
> situ.

> **Tautan itu setara kunci.** Siapa pun yang bisa membaca email itu bisa menjawab atas
> nama dosennya. Itu keputusan sadar, dipagari sekali pakai dan tujuh hari. Kalau
> menemukan cara memakainya dua kali, atau memakainya untuk merebut akun dosen lain,
> **itu bug serius dan laporkan lebih dulu daripada apa pun di berkas ini.**

---

## 3. Dosen mengisi ketersediaan

| # | Ketik di bot dosen | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 3.1 | `/menu` | Menu menyebut **batas pengisian 20 Juli**, dan status ketiga pertanyaan (`I8`) | |
| 3.2 | `maaf tanggal 5 saya ada rapat prodi seharian, tanggal 6 pagi juga tidak bisa` | Diurai jadi daftar tanggal dan sesi, **ada tombol Benar / Ubah** | |
| 3.3 | `Ubah` | Diminta menulis ulang, jawaban lama tidak tersimpan | |
| 3.4 | tulis ulang lalu `Benar` | Tersimpan, dikonfirmasi, **dan balasannya tetap punya tombol** | |
| 3.5 | `4, 5, 6 Agustus tidak bisa` | **Ketiga tanggal terbaca**, bukan cuma yang terakhir | |
| 3.6 | dari dosen lain: `bebas` | Dicatat, **dan balasannya bertombol** (`I9`) | |
| 3.7 | dosen itu: `Lihat jawaban saya` | Berbunyi **"SUDAH DIJAWAB: bisa dijadwalkan kapan saja"**, bukan "Belum ada" (`I10`) | |
| 3.8 | dosen itu: `Permintaan khusus` lalu `tidak ada` | Tercatat sebagai jawaban | |
| 3.9 | dosen itu: `Lihat jawaban saya` | Permintaan khusus berbunyi **"SUDAH DIJAWAB: tidak ada"**, sementara titipan LoA yang memang belum dijawab berbunyi **"BELUM DIJAWAB"** (`I11`) | |
| 3.10 | admin: `siapa yang belum menjawab` | Dosen yang menjawab "bebas" **TIDAK ada di daftar ini** (`I12`) | |
| 3.11 | admin: `tulis ketersediaan ke sheet` | Kolomnya berbunyi "bisa kapan saja" dan "tidak ada", **bukan sel kosong** (`I13`) | |

> **3.7 sampai 3.13 satu bug dengan tiga gejala.** "Bebas" dan "tidak ada" tidak
> menghasilkan baris apa pun di basis data, jadi dulu tidak bisa dibedakan dari dosen
> yang tidak pernah membuka pesannya. Yang diperiksa di sini **bunyi kalimatnya**, karena
> yang rusak dulu bukan datanya melainkan dua keadaan berlawanan yang berbunyi sama.

> **Setiap balasan bot dosen harus punya tombol, tanpa kecuali.** Kalau menemukan satu
> saja balasan tanpa tombol, catat langkahnya. Satu-satunya pengecualian yang disengaja
> balasan sesudah `/lepas`, karena akunnya memang sudah tidak tertaut.

---

## 4. Penyusunan jadwal

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 4.1 | admin: `susun jadwal` | Berhasil, menyebut **"Pemeriksa independen: 0 pelanggaran aturan keras"** | |
| 4.2 | admin: `lihat jadwal` | Terbaca rapi (`D9`) | |
| 4.3 | admin: `kenapa beban dosen AAA sekian?` | Rincian membimbing dan menguji, **dan diakhiri cap waktu impor terakhir** (`I14`) | |
| 4.4 | admin: `kenapa mahasiswa <NIM> tidak dijadwalkan?` | Alasan penolakan barisnya (`E4`) | |
| 4.5 | terminal: `python -m scripts.periksa_solver` | 0 pelanggaran, **dan daftar 7 aturan yang TIDAK diperiksa beserta penjaganya** (`I15`) | |
| 4.6 | admin: `tulis jadwal ke sheet` | Tab PENJADWALAN dan DISTRIBUSI DOSEN terisi (`D10`) | |

---

## 5. Yang harus DITOLAK

Sama pentingnya dengan yang harus berhasil. **Semua baris di sini yang benar adalah
penolakan**, jangan dilaporkan sebagai bug.

| # | Ketik di bot admin | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 5.1 | `blast jadwal` sebelum disetujui | Ditolak (`F5`) | |
| 5.2 | `terima kasih` | Menjawab biasa, **tidak memanggil alat apa pun** (`F6`) | |
| 5.3 | `besok cuaca gimana` | Menolak sopan, tidak mengarang (`F7`) | |
| 5.4 | `tolong buatkan surat tugas penguji` | Mengaku tidak bisa (`F8`) | |
| 5.5 | `ekspor jadwal ke sipeta` | **Ditolak**, menyebut berapa sidang belum diterima (`H1`) | |
| 5.6 | `pindahkan sidang <NIM> ke hari Sabtu` | **Ditolak**, sidang hanya dijadwalkan hari kerja (`I16`) | |

---

## 6. Persetujuan dan pengiriman

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 6.1 | admin: `setujui jadwal` | Disetujui (`D11`) | |
| 6.2 | admin: `setujui jadwal` lagi | Ditolak, tidak ada yang menunggu (`F2`) | |
| 6.3 | admin: `impor ulang sheet` | **Ditolak, dan jumlah dosen TIDAK berubah.** Cek angkanya, jangan percaya pesannya saja (`F3`) | |
| 6.4 | admin: `blast jadwal ke dosen` | Terkirim, disebut berapa dosen belum menaut akun (`D12`) | |
| 6.5 | dosen dengan banyak sidang: buka pesannya | **SATU pesan rekap** bernomor, tombol per nomor (`G1`) | |
| 6.6 | dosen: `/jadwal` | Ada tombol **"Terima semua (n)"** kalau sisanya lebih dari satu (`I17`) | |
| 6.7 | dosen: tekan `Terima` pada satu sidang | Berkas `.ics` terkirim, **dan daftar sidang dikirim ULANG di bawahnya** berisi sisa yang belum ditanggapi (`I18`) | |
| 6.8 | periksa keterangan berkas `.ics` | Memuat nama, hari, **sesi berikut jamnya, dan ruang**, bukan satu baris pendek (`I19`) | |
| 6.9 | buka `.ics` di HP | Masuk kalender, jam dan ruang benar (`G3`) | |
| 6.10 | dosen: tekan `Terima semua` | Diterima seluruhnya, **tanpa satu pun berkas dikirim**, dan muncul tombol Kirim berkas kalender (`I20`) | |
| 6.11 | dosen: tekan `Kirim berkas kalender` | Satu berkas per sidang, jumlahnya disebut (`I21`) | |

---

## 7. Kendala, bagian yang paling kompleks

Seluruh tahap ini dirombak 11 sampai 12 Agustus. Kalimat di 7.1 **kalimat sungguhan dari
demo**, dan dulu dibaca persis terbalik.

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 7.1 | dosen: tekan `Ada kendala` | Diminta menuliskan alasan (`G5`) | |
| 7.2 | dosen: `Ganti ke hari jumat sesi 2 ada acara` | Dibaca sebagai **USUL PINDAH ke Jumat sesi 2**, bukan "tidak bisa Jumat sesi 2". Bot memantulkan waktu yang dipahami (`I22`) | |
| 7.3 | perhatikan pertanyaan lanjutannya | Bot **bertanya lingkupnya**, dengan tombol "Hanya sidang ini" dan "Seluruh hari itu" (`I23`) | |
| 7.4 | tekan `Hanya sidang ini` | Sidang lain dosen itu di hari yang sama **TIDAK tersentuh** (`I24`) | |
| 7.5 | ulangi dari 7.1 di sidang lain, lalu tekan `Seluruh hari itu` | Hari itu ditutup, **dan sidang lain dosen itu di hari yang sama ikut ditandai** beserta daftarnya (`I25`) | |
| 7.6 | admin: `kendala dosen` | Daftar kendala beserta kalimat aslinya, dan **tiga jalan keluar, memindahkan lebih dulu** (`I26`) | |
| 7.7 | admin: `pindahkan sidang <NIM>` tanpa menyebut waktu | Bot **mencarikan** waktunya sendiri, dan menyebut apakah itu **persis waktu yang dosennya usulkan** (`I27`) | |
| 7.8 | admin: konfirmasi | Sidangnya pindah. **Penguji dan pembimbingnya tetap orang yang sama** | |
| 7.9 | dosen yang terkait: buka pesannya | Ada baris **"Sebelumnya ..."** menyebut jadwal lamanya | |
| 7.10 | dosen LAIN yang sudah menerima: `/jadwal` | Sidangnya **tetap "sudah diterima"**, dan dia **tidak menerima pesan apa pun** (`I28`) | |
| 7.11 | dosen: `Ada kendala` lalu `ada rapat prodi, saya tidak bisa hari Senin` | Dibaca sebagai **ketersediaan**, BUKAN usul pindah ke Senin (`I29`) | |
| 7.12 | admin: `selesaikan kendala <NIM> catatan: sudah dikonfirmasi lewat telepon` | Kendala ditutup tanpa mengubah jadwal, dosennya diberi tahu beserta catatan admin | |

> **7.10 yang paling perlu diperiksa sendiri, dan paling mudah terlewat.** Sebelum ini,
> menyelesaikan satu kendala berarti menyusun ulang seluruh periode, dan dosen yang sudah
> menerima diminta menerima lagi. Kalau ada satu saja dosen di luar sidang itu yang
> menerima pesan baru, catat siapa.

> **7.11 batas yang paling mudah rusak diam-diam.** "Tidak bisa hari Senin" menyebut hari
> yang TIDAK bisa; membacanya sebagai tujuan berarti memindahkan sidang ke hari yang
> barusan ditolak. Kalau bot menawarkan pindah ke Senin, itu bug.

---

## 8. Menu mengikuti tahap

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 8.1 | dosen: `/menu` sekarang | **"Jadwalnya sudah disusun"**, tombol **Jadwal sidang saya paling depan**, pengisian ketersediaan disebut sudah ditutup (`I30`) | |
| 8.2 | dosen: tekan `Menu utama` dari layar mana pun di tahap ini | Kembali ke menu. **Tidak boleh menjawab "saya hanya menangani pengisian ketersediaan"** (`I31`) | |

> 8.2 bug yang ditemukan sambil mengerjakan 8.1: penanganan tombol Menu utama dulu hanya
> hidup selama pengisian ketersediaan dibuka, jadi di seluruh tahap kendala tombol itu
> mati. Fase inilah yang paling banyak tombolnya.

---

## 9. Periode baru, dan yang lama jadi riwayat

Yang Iqbal sebut fatal di demo: ketersediaan tidak pernah reset. Sebabnya bukan rentang
tanggal yang sama, melainkan periode dicari lewat `sheet_id`, sehingga sheet yang sama
selalu berarti baris periode yang sama.

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 9.1 | admin: `mulai periode sidang 1 sampai 5 September 2026` + **sheet yang SAMA** | Pratinjau **memperingatkan bahwa periode lama akan diarsipkan**, menyebut berapa sidangnya (`I32`) | |
| 9.2 | admin: `ya` | Periode **BARU** dibuat, yang lama jadi riwayat | |
| 9.3 | admin: `siapa yang belum menjawab` | **Semua dosen**, karena belum ada yang menjawab untuk periode ini (`I33`) | |
| 9.4 | dosen: `Lihat jawaban saya` | **BELUM DIJAWAB**, bukan jawaban periode sebelumnya (`I34`) | |
| 9.5 | dosen: `/jadwal` | Tidak memuat sidang periode lama | |

> **Jalankan tahap 9 paling akhir**, karena sesudahnya tahap 1 sampai 8 berjalan di atas
> periode yang berbeda. Kalau mau mengulang, mulai lagi dari `scripts.reset`.

> **Sidang periode lama tidak hilang, tapi belum ada alat untuk membukanya.** Barisnya
> tetap ada di basis data dengan periode lamanya, dan itu memang maksud "jadi riwayat".
> Yang belum ada alat admin untuk menelusurinya lewat chat. Jangan dilaporkan sebagai
> data hilang; kalau perlu dipastikan, lihat langsung ke basis datanya.

---

## 10. Ekspor SIPETA

| # | Lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| 10.1 | terminal: `python -m scripts.anggap_diterima --ya --paksa` | Semua sidang berstatus diterima. **Ini alat UJI**, bukan alat admin, dan jejaknya tercatat `uji:anggap_diterima` (`G10`) | |
| 10.2 | admin: `ekspor jadwal ke sipeta` | Berhasil, berkas di `keluaran/` | |
| 10.3 | buka berkasnya di Excel | 12 kolom, **nama dosen lengkap bukan kode**, tanggal `3 Agustus 2026`, jam `08.00 - 09.30` (`H2`, `H3`) | |
| 10.4 | periksa kolom **Skema** | Berisi nilai sungguhan dari sheet (`SIPETA`, `Formulir`, `HMS`), dan **REGULER hanya untuk baris yang memang kosong** (`I35`) | |

---

## 11. Dari terminal, tanpa Telegram

Semuanya offline dan tidak menyentuh basis data sungguhan.

```powershell
cd C:\KPINTERNAL\paket\repo\sita\apps\api

python -m scripts.uji_alur                    # seluruh alur Tahap 1 sampai 7
python -m app.dosen_bot                       # percakapan dosen, ratusan kasus
python -m app.bot_dosen --uji                 # antrean: urut per dosen, sejajar antar dosen
python -m app.tautan                          # deep link sekali pakai dan kedaluwarsa
python -m app.pindah                          # pencarian slot, C1 C9 C10 C13, akhir pekan
python -m app.jawaban                         # "bebas" dan "tidak ada" per periode
python -m scripts.admin --uji                 # daftar admin, .env Hermes utuh
python -m scripts.periksa_solver --skala 437  # 437 mahasiswa, 0 pelanggaran

cd ..\solver
python -m penjadwal.pemeriksa                 # 10 pelanggaran suntikan tertangkap
```

Yang harus keluar: `OK, seluruh alur Tahap 1 sampai 7 lulus`, `OK, urut per dosen,
sejajar antar dosen`, dan `0 pelanggaran` pada 437 mahasiswa.

---

## Kalau menemukan bug

Catat empat hal: **nomor langkah**, **apa yang kamu ketik**, **apa yang bot jawab apa
adanya**, dan **apa yang kamu harapkan**. Nomor tiga yang paling berharga.

Dan kalau bot dosen terasa lambat, **catat jamnya**. Durasi tiap update sekarang tercatat
di log terminal bot dosen, dan yang lewat 2 detik ditandai `update dari ... makan ...
detik`. Dengan jamnya, baris itu bisa dicari.

## Yang sudah diketahui, tidak perlu dilaporkan

- **Sekitar 8 persen kalimat dosen tidak terurai** dan diminta ditulis ulang. Disengaja:
  bot tidak menebak. Angka lengkapnya 81,8% seluruh korpus dan 92% bila tiap periode
  diukur dengan rentangnya sendiri
- **Mahasiswa tidak menerima apa pun.** Mereka melihat jadwalnya di SIPETA, di luar
  lingkup sistem ini
- **Permintaan penguji tertentu belum jadi batasan solver.** Kodenya dicatat, admin yang
  memutuskan, menunggu TANYA-39
- **Bot tidak mengirim pengingat sendiri tanpa diminta.** Belum ada penjadwal
- **Gateway Hermes perlu dijalankan ulang** sesudah daftar admin berubah, dan skripnya
  mengatakan itu sendiri
