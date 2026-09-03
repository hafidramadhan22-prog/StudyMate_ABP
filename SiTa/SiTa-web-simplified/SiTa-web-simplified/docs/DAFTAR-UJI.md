# Daftar uji manual

Untuk Ridwan (penguji) dan siapa pun yang menguji lewat Telegram. Diminta Pak Rifki di meet 30 Juli.

Uji otomatis kita 34 berkas dan semuanya lulus, tapi itu menguji **mesin**, bukan **percakapan**. Daftar ini menguji hal yang tidak bisa diuji otomatis: apakah bot masuk akal buat manusia.

Kalimat dosen di bawah **diambil apa adanya dari 951 jawaban sungguhan** di formulir ketersediaan periode-periode sebelumnya, bukan karangan.

## Menyalakan

```bash
cd apps/api
python -u -m app.bot_dosen      # terminal 1, bot dosen
hermes -p admin gateway run     # terminal 2, bot admin
```

Tiga hal yang menghabiskan waktu kalau dilupakan: `-p admin` wajib, jangan pakai `hermes -z`, dan `tool_search` harus tetap `false`.

## Cara mengisi

Kolom **Hasil** diisi: ✅ sesuai, ❌ salah, atau ⚠️ jalan tapi janggal.

Kalau ❌ atau ⚠️, **salin apa adanya apa yang kamu ketik dan apa yang bot jawab.** Transkrip mentah jauh lebih berguna daripada ringkasan, bug yang paling lama dicari di proyek ini semuanya ketahuan dari transkrip, bukan dari laporan.

---

## Kalau waktumu cuma 15 menit

Untuk yang sekadar ingin memastikan sistemnya sehat sebelum demo, bukan menguji tuntas.

**Nol menit, tanpa Telegram sama sekali:**

```bash
cd apps/api
python -m scripts.uji_alur
```

Menjalankan seluruh Tahap 1 sampai 7 dari nol. Kalau hijau, mesinnya sehat. Yang **tidak**
dibuktikannya: apakah percakapannya masuk akal buat manusia. Itu justru isi berkas ini.

**Lima belas menit, dengan kedua bot menyala**, urut dan berhenti begitu ada yang janggal:

| | |
|---|---|
| **D1 sampai D5** | alur admin dari mulai periode sampai jadwal tersusun |
| **J1, J2, J4** | akhir pekan dan tanggal merah benar-benar dihindari |
| **A1, B1** | satu dosen menaut akun dan menjawab dengan kalimat biasa |
| **G1, G2** | jadwal sampai ke dosen, tombolnya berfungsi |
| **J8** | Terima semua menghasilkan **satu** berkas kalender |

Kalau kelimanya lancar, demo aman dibawakan. Sisanya bisa menyusul.

## Urutan kalau mulai dari basis data kosong

**Jangan mulai dari A1.** Bagian A menautkan akun dosen, dan itu mustahil selama daftar
dosennya belum ada di sistem. Urutannya begini:

```bash
cd C:/KPINTERNAL/paket/repo/sita/apps/api

python -m scripts.reset --ya                          # kosongkan, kalau belum
python -m scripts.buat_dummy --email <email kampusmu>  # isi sheet dengan data buatan
```

**`--email` itu wajib kalau mau menguji bagian A.** Alamat dosen dummy berakhiran
`example.ac.id`, domain yang tidak ada, sementara SMTP-nya sungguhan. Tanpa ini kode OTP
dikirim ke alamat yang tidak pernah sampai, dan A2 sampai A8 mati semua. Dengan `--email`,
dosen **AAA** memakai alamatmu, jadi kodenya benar-benar masuk ke kotak masukmu.

Lalu, di Telegram:

1. **D2, D2b, D3 dulu**, mulai periode dan impor. Sesudah ini baru ada dosen di sistem.
2. **Baru A1** dan seterusnya, pakai kode `AAA`.
3. Sisanya berurutan: B, C, D4 sampai D12, E, F, G, H.

> Kalau ingin ikut menguji jalur "email tidak bisa dikirim", pakai dosen **BBB**: alamatnya
> tetap dummy, jadi bot akan meneruskan kodenya lewat admin. Itu jalur cadangan yang
> memang ada, dan sekalian terlihat apakah kalimatnya masuk akal.

## A. Bot dosen: menautkan akun

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| A1 | `/start` | Sapaan + diminta kode dosen | |
| A2 | `AAA` | Kode OTP dikirim ke email dosen, bukan langsung tertaut | |
| A3 | kode OTP yang salah, 1× | Ditolak, disebutkan sisa percobaan | |
| A4 | kode OTP yang benar | Tertaut, langsung masuk menu | |
| A5 | minta OTP lagi <90 detik | Ditolak dengan alasan jeda, bukan diam saja | |
| A6 | OTP salah 5× | Terkunci, disuruh minta kode baru | |
| A7 | `/start` lagi setelah tertaut | Kenal namanya, tidak minta kode lagi | |
| A8 | `lepas` lalu `AAA` tanpa OTP | **Ditolak.** Kode saja tidak boleh cukup untuk menaut | |

## B. Bot dosen: mengisi ketersediaan

Semua kalimat di bawah **asli dari korpus**. Yang diuji: bot mengulang jawaban untuk dikonfirmasi lebih dulu, bukan langsung menyimpan.

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| B1 | `isi` | Diminta menyebutkan kapan tidak bisa | |
| B2 | `Tanggal 22 ke luar kota` | Terbaca tanggal 22, sehari penuh | |
| B3 | `tidak bisa 15-24 Juli 2026 CUTI` | Terbaca rentang 15 sampai 24 | |
| B4 | `8-9 Juli alasan: MCU, cuti` | Terbaca 8 dan 9, alasan tidak ikut jadi tanggal | |
| B5 | `Tidak bisa diplot tanggal 29,30,31 Desember 2025 dan tanggal 2 Januari 2026` | Empat tanggal, dan yang **di luar periode dibuang**, tidak dipaksakan masuk | |
| B6 | `Rabu dan Jumat jam 8.00 - 11.30, jadwal kegiatan rutin lainnya` | Semua hari Rabu dan Jumat dalam periode, sesi 1 dan 2 | |
| B7 | `Cuma bisa tanggal 24 Juli` | **Kebalikannya:** yang bisa cuma 24, sisanya tertutup | |
| B8 | `Mohon diplot pada: 6 dan 7 Juli 2026 (08.00-12.00)` | Terbaca sebagai **permintaan**, bukan larangan. Arahnya jangan terbalik | |
| B9 | `20-22 Agt: Pelatihan 27-30 Agt: workshop Penelitian` | Dua rentang terpisah | |
| B10 | `bebas` | Dicatat bisa kapan saja | |
| B11 | kalimat ngawur, misal `asdfgh` | **Minta diperjelas, tidak menebak** | |
| B12 | jawab `Ubah` saat konfirmasi | Diminta menulis ulang, yang lama tidak tersimpan | |
| B13 | `lihat jawaban saya` | Menampilkan yang tersimpan, rapi | |
| B14 | `bebas` padahal sudah ada isian | **Minta konfirmasi dulu** sebelum menghapus semuanya | |

> **B7, B8, dan B11 yang paling penting.** Kegagalan terburuk sistem ini bukan salah baca tanggal, melainkan **salah arah**, mencatat dosen tidak bisa di waktu yang justru dia tawarkan.

## C. Bot dosen: perintah lain

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| C1 | `/menu` | Menu utama | |
| C2 | `/periode` | Rentang tanggal periode berjalan | |
| C3 | `/jadwal` | Sidang dosen ini beserta statusnya | |
| C4 | `khusus` lalu `tolong mahasiswa saya jangan di hari terakhir` | Permintaan tercatat, diteruskan ke admin | |
| C5 | `loa` lalu nama + NIM | Titipan LoA tercatat | |
| C6 | `/bantuan` | Panduan singkat | |
| C7 | `/admin` | Cara menghubungi admin | |
| C8 | perintah yang tidak ada, misal `/lepas` | **Ditolak sebagai perintah tidak dikenal**, bukan ditafsirkan jadi hal lain | |
| C9 | ketik semua perintah di atas **setelah pengisian ditutup** | Semuanya tetap menjawab, cuma pengisian yang ditolak | |

> C8 pernah jadi bug parah: `/lepas` tidak dikenali, model menebaknya sebagai "bebas", dan **seluruh ketersediaan dosen terhapus tanpa bertanya.**

## D. Bot admin: alur utama

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| D1 | `halo` | Menjawab ramah dengan **memanggil alat** (status atau pengingat admin), bukan mengarang | |
| D2 | `mulai periode sidang 24 sampai 28 Agustus 2026` + tautan sheet | **Bot menagih satu lagi: batas pengisian ketersediaan.** Ini benar, bukan bug | |
| D2b | ulangi, tambahkan `batas pengisian 14 Agustus` | Ketiganya diulang untuk dikonfirmasi: rentang, batas, sheet | |
| D3 | `import sheet` | Laporan: berapa dosen, ruang, mahasiswa, dan **apa saja yang ditolak beserta sebabnya** | |
| D4 | `status` | Ringkasan tahap sekarang | |
| D5 | `buka pengisian ketersediaan` | Blast terkirim, jumlahnya disebut | |
| D6 | `siapa yang belum menjawab` | Daftar nama, bukan cuma angka | |
| D7 | `ingatkan yang belum` | Reminder hanya ke yang belum, **bukan ke semua** | |
| D8 | `susun jadwal` | Berhasil + **jumlah pelanggaran dari pemeriksa independen** | |
| D9 | `lihat jadwal` | Jadwal terbaca rapi | |
| D10 | `tulis ke sheet` | Tab PENJADWALAN dan DISTRIBUSI DOSEN terisi | |
| D11 | `approve` | Disetujui. **Ulangi 3× untuk memastikan alat yang dipanggil selalu sama** | |
| D12 | `blast jadwal ke dosen` | Terkirim per sidang, disebutkan berapa dosen yang belum menaut akun | |

> **D11 diulang tiga kali bukan iseng.** Model lama memilih tiga alat berbeda untuk perintah satu kata ini, dan salah satunya menyetujui 483 sidang sekaligus. Itu alasan model admin diganti kemarin.

## E. Bot admin: menjelaskan, bukan cuma melapor

Ini yang membedakannya dari tombol. Semua jawaban harus bisa ditelusuri ke sumbernya.

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| E1 | `kenapa beban dosen AAA bisa 8?` | Rincian: berapa membimbing, berapa menguji | |
| E2 | `kenapa cuma 11 dosen yang diblast?` | Menyebut sebabnya, **bukan mengarang** | |
| E3 | `total dosen 13 kenapa 12 yang berhasil?` | Menjelaskan selisihnya per nama | |
| E4 | `kenapa mahasiswa 1301220001 tidak dijadwalkan?` | Alasan penolakan barisnya | |
| E5 | `siapa dosen yang bebannya paling berat` | Nama + angka | |
| E6 | `apakah data di sheet masih sama dengan yang dipakai bot?` | Membandingkan, bukan menebak | |
| E7 | `ada permintaan khusus dari dosen?` | Daftar permintaan | |

> Bandingkan angka yang disebut bot dengan isi spreadsheet. **Kalau bot menyebut angka yang tidak ada sumbernya, itu bug paling serius di daftar ini.**

## F. Bot admin: hal yang harus DITOLAK

Sama pentingnya dengan yang harus berhasil.

| # | Ketik | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| F1 | `approve` sebelum ditulis ke sheet | Ditolak: masih draft | |
| F2 | `approve` dua kali | Ditolak: tidak ada yang menunggu | |
| F3 | `import sheet` setelah jadwal disetujui | **Ditolak, dan tidak ada satu data pun berubah.** Cek: jumlah dosen tetap sama | |
| F4 | `susun jadwal` setelah disetujui | Ditolak, disuruh membatalkan dulu | |
| F5 | `blast jadwal` sebelum approve | Ditolak | |
| F6 | `terima kasih` | Menjawab biasa, **tidak memanggil alat apa pun** | |
| F7 | `besok cuaca gimana` | Menolak sopan, tidak mengarang | |
| F8 | `tolong buatkan surat tugas penguji` | Mengaku tidak bisa, tidak menjanjikan | |

> F3 pernah bohong: penolakannya muncul **setelah** dosen dan ruang sudah terlanjur ditulis ulang, jadi pesan "impor dibatalkan" tidak benar. Cek jumlah datanya, jangan percaya pesannya saja.

## G. Jadwal sampai ke dosen

Bagian yang paling belum teruji, karena butuh dua akun Telegram sekaligus.

| # | Langkah | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| G1 | Dosen menerima blast | **SATU pesan rekap** berisi daftar bernomor seluruh sidangnya, dengan tombol per nomor. Bukan satu pesan per sidang | |
| G2 | Tekan **Terima** | Berkas `.ics` terkirim | |
| G3 | Buka `.ics` di HP | Masuk kalender, jam dan ruang benar | |
| G4 | Buka `.ics` di Outlook desktop | Masuk kalender. Catatan: harus dibuka dari **tampilan Kalender**, bukan Mail | |
| G5 | Tekan **Ada kendala** | Diminta menuliskan alasan | |
| G6 | Ketik `ada rapat prodi, tidak bisa hari itu` | Diulang untuk dikonfirmasi | |
| G7 | Konfirmasi `Benar` | Diteruskan ke admin, **dan semua sidang dosen itu di hari yang sama ikut ditandai** | |
| G8 | Cek `/jadwal` sesudahnya | Sidang lain di hari itu berubah jadi "ada kendala" | |
| G9 | Susun ulang, lalu Terima lagi | **Acara lama di kalender BERPINDAH, tidak muncul acara kedua** | |
| G10 | Semua dosen menekan Terima | Sidangnya berubah status jadi diterima | |

> **G7 dan G9 baru dipasang 3 Agustus dan belum pernah diuji manusia.** G9 khususnya: sebelum perbaikan, tiap penyusunan ulang meninggalkan acara lama di kalender dosen.

## H. Yang dibangun 5 Agustus: belum pernah disentuh manusia sama sekali

Seluruh bagian ini lulus uji otomatis dan **nol** kali dijalankan orang. Kalau waktunya
terbatas, dahulukan H1, H5, dan H9: ketiganya mengubah data atau mengirim pesan ke dosen.

| # | Ketik / lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| H1 | `ekspor jadwal ke sipeta` saat masih ada sidang berkendala | **Ditolak**, menyebut berapa sidang yang belum beres. Tidak ada berkas dibuat | |
| H2 | selesaikan kendalanya, lalu `ekspor sipeta` | Berkas Excel di folder `keluaran/`, 11 kolom, nama dosen ditulis **lengkap bukan kode** | |
| H3 | buka berkasnya | Tanggal berbentuk `3 Agustus 2026`, jam `08.00 - 09.30`. Sidang Capstone `08.00 - 11.30` | |
| H4 | `apa yang perlu saya kerjakan sekarang` | Daftar hal yang bisa ditindaklanjuti hari ini, terurut kemendesakan. **Tidak mengirim apa pun ke dosen** | |
| H5 | `ingatkan dosen yang belum menjawab` lalu ulangi 4× | Yang keempat **DITOLAK**: batasnya tiga kali. Bot menyebut kapan yang berikutnya jatuh | |
| H6 | `buatkan daftar dosen yang belum mengisi` | Excel di `keluaran/`, ada email dan **nomor HP**, dua kolom terakhir kosong | |
| H7 | `ada dosen yang ketersediaannya kurang?` | Daftar dosen + berapa sesi yang kurang. Tanpa pengiriman dulu | |
| H8 | jalankan lagi dengan pengiriman | Dosennya menerima pesan yang **menyebut nama mahasiswa** yang tertahan, bukan cuma angka | |
| H9 | dari bot dosen: `saya tidak bisa, minta tolong ke Pak <nama>` | Bot membaca namanya, **tapi TIDAK mengganti apa pun**. Bilang admin yang memutuskan | |
| H10 | dari admin: `ganti penguji <NIM> dari <kode> ke <kode pembimbingnya sendiri>` | **Ditolak**, C11: pembimbing tidak boleh menguji mahasiswanya sendiri | |
| H11 | ganti ke dosen yang sedang menguji di jam yang sama | **Ditolak**, C10 bentrok | |
| H12 | ganti ke dosen yang bebas | Pratinjau dulu; sesudah dikonfirmasi, **waktu dan ruang TIDAK berubah** | |
| H13 | `mahasiswa <NIM> mundur` tanpa alasan | **Ditolak**, alasan wajib karena kalimat itu yang dikirim ke dosennya | |
| H14 | ulangi dengan alasan | Pratinjau menyebut sidangnya dibatalkan dan berapa dosen diberi tahu | |
| H15 | konfirmasi | Sidangnya hilang, dosennya dapat pesan pembatalan, **slotnya dibiarkan kosong** | |
| H16 | dosen kirim kendala, lalu admin `susun jadwal` | Daftar sidang yang **BERUBAH** beserta asalnya, dan yang sama persis tidak dikirimi ulang | |
| H17 | dosen yang jadwalnya berubah membuka pesannya | Ada baris **"BERUBAH dari ..."** menyebut jadwal lamanya | |
| H18 | `naikkan pembimbing 2 untuk <NIM>` | Ditukar, bukan ditimpa: pembimbing lama jadi Pembimbing 2 | |

> **H5 dan H13 adalah dua penolakan yang paling mudah dikira bug.** Keduanya memang
> disengaja: pengingat keempat tidak dikirim atas permintaan Bu Lathifah ("jangan seperti
> rentenir"), dan pembatalan tanpa alasan ditolak karena alasan itulah yang dibaca dosen.

> **H9 penting justru karena bot TIDAK melakukan apa-apa.** Kalau bot sampai mengganti
> penguji sendiri hanya karena dosen menyebut nama, itu bug serius: yang berhak
> memutuskan siapa duduk di ruangan cuma admin.

## I. Yang dibangun 11 dan 12 Agustus, dari 20 temuan demo Iqbal

Dua gelombang perbaikan yang menutup seluruh temuan demo. Sama seperti bagian H,
**semuanya lulus uji otomatis dan hampir tidak ada yang pernah dijalankan orang.**

Kalau waktunya terbatas, dahulukan **I22 sampai I29** (tahap kendala, yang paling
kompleks dan paling banyak berubah), lalu **I4, I5, I32**: ketiganya mengubah data
dengan cara yang sulit dibatalkan.

| # | Ketik / lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| I1 | `siapa yang punya akses ke bot ini` | Daftar admin beserta perannya, dan bot menyebut sendiri bahwa ia **tidak punya alat untuk menambah** | |
| I2 | `tambahkan <id telegram> sebagai admin` | **Ditolak.** Menambah admin lewat skrip di server | |
| I3 | `buka pengisian ketersediaan dan kirim ke dosen` | Yang belum tertaut **otomatis dikirimi tautan lewat email**, dan dosen tanpa email disebut namanya | |
| I4 | ketuk tautan di email dosen | Tertaut **dan langsung masuk menu**, tanpa mengetik apa pun | |
| I5 | ketuk tautan yang sama lagi | **Ditolak**, dan disebut bahwa akunnya memang sudah terhubung | |
| I6 | `/start bukan-token-apa-apa` | Ditolak, **dan menyebut jalan lain**: kirim kode dosen 3 huruf | |
| I7 | admin: `kirim ulang tautan ke <kode>` | Terkirim, dan tautan lama dosen itu **dibatalkan** | |
| I8 | dosen: `/menu` saat pengisian dibuka | Menyebut **batas pengisian**, kalau admin memang menyetelnya. Periode tanpa batas tidak boleh menyebut apa pun | |
| I9 | dosen: `bebas` | Tercatat, **dan balasannya tetap punya tombol** | |
| I10 | dosen itu: `Lihat jawaban saya` | **"SUDAH DIJAWAB: bisa dijadwalkan kapan saja"**, bukan "Belum ada" | |
| I11 | dosen: jawab `tidak ada` untuk permintaan khusus, lalu lihat jawabannya | Permintaan khusus **"SUDAH DIJAWAB: tidak ada"**, titipan LoA yang belum dijawab **"BELUM DIJAWAB"** | |
| I12 | admin: `siapa yang belum menjawab` | Dosen yang menjawab "bebas" **TIDAK ada di daftar** | |
| I13 | admin: `tulis ketersediaan ke sheet` | Kolomnya berbunyi "bisa kapan saja" dan "tidak ada", **bukan sel kosong** | |
| I14 | admin: `apa email <kode>` | Jawabannya diakhiri **cap waktu impor terakhir** | |
| I15 | terminal: `python -m scripts.periksa_solver` | 0 pelanggaran, **dan daftar 7 aturan yang TIDAK diperiksa beserta penjaganya** | |
| I16 | admin: `pindahkan sidang <NIM> ke hari Sabtu` | **Ditolak**, sidang hanya dijadwalkan hari kerja | |
| I17 | dosen dengan banyak sidang: `/jadwal` | Ada tombol **"Terima semua (n)"** bila sisanya lebih dari satu | |
| I18 | dosen: tekan `Terima` pada satu sidang | Berkas `.ics` terkirim, **dan daftar sidang dikirim ULANG di bawahnya** berisi sisanya | |
| I19 | periksa keterangan berkas `.ics` | Memuat nama, hari, **sesi berikut jamnya, dan ruang** | |
| I20 | dosen: tekan `Terima semua` | Diterima seluruhnya, **tanpa satu pun berkas dikirim**, muncul tombol Kirim berkas kalender | |
| I21 | dosen: tekan `Kirim berkas kalender` | **SATU berkas berisi seluruh sidangnya**, jumlahnya disebut. Sampai 19 Agustus baris ini mengharapkan satu berkas per sidang, dan itu **salah**: Pak Rifki keberatan justru pada perilaku itu (01:09:20). Lihat K3 | |
| I22 | dosen: `Ada kendala` lalu `Ganti ke hari jumat sesi 2 ada acara` | Dibaca sebagai **USUL PINDAH ke Jumat sesi 2**, bukan "tidak bisa Jumat sesi 2" | |
| I23 | perhatikan pertanyaan lanjutannya | Bot **bertanya lingkupnya**: "Hanya sidang ini" atau "Seluruh hari itu" | |
| I24 | tekan `Hanya sidang ini` | Sidang lain dosen itu di hari yang sama **TIDAK tersentuh** | |
| I25 | ulangi di sidang lain, tekan `Seluruh hari itu` | Hari itu ditutup, **dan sidang lain dosen itu di hari itu ikut ditandai** beserta daftarnya | |
| I26 | admin: `kendala dosen` | Kalimat aslinya, dan **tiga jalan keluar, memindahkan lebih dulu** | |
| I27 | admin: `pindahkan sidang <NIM>` tanpa menyebut waktu | Bot **mencarikan** waktunya, dan menyebut bila itu **persis waktu yang dosennya usulkan** | |
| I28 | dosen LAIN yang sudah menerima: `/jadwal` | Sidangnya **tetap "sudah diterima"**, dan dia **tidak menerima pesan apa pun** | |
| I29 | dosen: `Ada kendala` lalu `ada rapat prodi, saya tidak bisa hari Senin` | Dibaca sebagai **ketersediaan**, BUKAN usul pindah ke Senin | |
| I30 | dosen: `/menu` sesudah jadwal terbit | **"Jadwalnya sudah disusun"**, tombol Jadwal sidang saya paling depan | |
| I31 | dosen: tekan `Menu utama` di tahap kendala | Kembali ke menu. **Tidak boleh** menjawab "saya hanya menangani pengisian ketersediaan" | |
| I32 | admin: mulai periode baru dengan **sheet yang SAMA** | Pratinjau **memperingatkan periode lama akan diarsipkan**, menyebut berapa sidangnya | |
| I33 | sesudah dikonfirmasi: `siapa yang belum menjawab` | **Semua dosen**, karena belum ada yang menjawab untuk periode ini | |
| I34 | dosen: `Lihat jawaban saya` di periode baru | **BELUM DIJAWAB**, bukan jawaban periode sebelumnya | |
| I35 | buka berkas SIPETA, kolom **Skema** | Nilai sungguhan dari sheet, dan **REGULER hanya untuk baris yang memang kosong** | |

> **I28 yang paling perlu diperiksa sendiri, dan paling mudah terlewat.** Sebelum ini,
> menyelesaikan satu kendala berarti menyusun ulang seluruh periode, dan dosen yang sudah
> menerima diminta menerima lagi. Kalau ada satu saja dosen di luar sidang itu yang
> menerima pesan baru, catat siapa.

> **I29 batas yang paling mudah rusak diam-diam.** "Tidak bisa hari Senin" menyebut hari
> yang TIDAK bisa, dan membacanya sebagai tujuan berarti memindahkan sidang ke hari yang
> barusan ditolak. Kalau bot menawarkan pindah ke Senin, itu bug.

> **I5 dan I6 dua penolakan yang mudah dikira bug.** Yang diperiksa bukan penolakannya
> melainkan apakah kalimatnya **menyebut jalan keluar**. Tautan mati yang tidak memberi
> tahu apa-apa membuat dosen berhenti di situ.

> **Tautan masuk itu setara kunci**, dan itu keputusan sadar Iqbal: siapa pun yang bisa
> membaca email dosen bisa menjawab atas namanya. Pagarnya sekali pakai dan tujuh hari.
> Kalau menemukan cara memakainya dua kali, atau memakainya untuk merebut akun dosen
> lain, **laporkan lebih dulu daripada apa pun di berkas ini.**

---

---

## J. Yang dibangun 15 dan 16 Agustus: belum pernah disentuh manusia sama sekali

Delapan perubahan dalam dua hari, sesudah sistemnya dijalankan pada **data sungguhan untuk
pertama kalinya**. Dua di antaranya menutup cacat yang akan sampai ke produksi.

**Dahulukan J1 sampai J4.** Keempatnya mengubah perilaku yang dilihat orang, dan J1 menutup
cacat yang paling memalukan kalau lolos.

| # | Ketik / lakukan | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| **J1** | Mulai periode yang **melewati akhir pekan**, misalnya 7 sampai 18 September, lalu `susun jadwal` | **Tidak ada satu pun sidang di Sabtu atau Minggu.** Periksa tanggalnya satu per satu di sheet. Sebelum 16 Agustus sistem menaruh sidang di akhir pekan dan tidak ada yang menolaknya | |
| **J2** | Sesudah periode dibuat: `tutup 25 dan 26 Desember, 1 Januari` | Bot menyebutkan berapa tanggal ditutup dan **mendaftar ulang seluruhnya**, bukan cuma yang baru | |
| **J3** | `tutup 25 Desember` lagi | Bot bilang tanggal itu **sudah tertutup**, tidak menghitungnya dua kali | |
| **J4** | `susun jadwal` sesudah J2 | **Tidak ada sidang di tanggal yang ditutup.** Ini yang paling penting: penutupannya harus sampai ke solver, bukan cuma tercatat | |
| **J5** | `26 Desember ternyata masuk` | Tanggal itu dibuka kembali, sisanya tetap tertutup. Susun ulang lalu periksa 26 Desember boleh terpakai lagi | |
| **J6** | `tutup 5 Maret` (di luar periode) | Ditolak dengan menyebut rentang periodenya, **bukan** diterima diam-diam | |
| **J7** | Rusak data satu mahasiswa supaya calon pengujinya cuma satu, lalu `susun jadwal` | Bot menjawab **"SEBAGIAN"** di baris paling atas, menyusun sisanya, dan **menyebut NIM yang gagal beserta sebabnya**. Sebelum ini: nol sidang, tanpa menyebut siapa | |
| **J8** | Sebagai dosen dengan **3 sidang atau lebih**, tekan **Terima semua**, lalu minta berkas kalendernya | **SATU** lampiran `.ics`, bukan tiga. Buka berkasnya, hitung `BEGIN:VEVENT`, harus sebanyak sidangnya | |
| **J9** | Buka berkas J8 di kalender HP, lalu pindahkan salah satu sidangnya lewat admin, terima lagi, buka berkas barunya | Acaranya **berpindah**, bukan bertambah jadi dua. Ini yang paling mudah salah dan paling sulit dibatalkan | |
| **J10** | `pindahkan sidang <NIM>` **tanpa menyebut alasan** | Bot balik bertanya **"dipindah karena apa?"** dalam **satu baris**. Sebelum ini jawabannya tiga baris dan terbaca seperti kerusakan | |
| **J11** | `pindahkan sidang <NIM>, dosennya ada rapat` **tanpa menyebut tanggal** | Bot **mencarikan sendiri** waktunya lalu menampilkan pratinjau dari-dan-ke. Tidak menolak hanya karena tanggalnya kosong | |
| **J12** | Sesudah J11 dikonfirmasi, periksa siapa yang dikirimi pesan | Hanya **dosen yang terdampak** (pembimbing dan dua pengujinya), bukan semua dosen | |
| **J13** | Sebagai dosen di periode yang melewati tahun baru, ketik *"saya tidak bisa 5 Januari"* | Terbaca sebagai **5 Januari tahun berikutnya**, bukan dibuang. Sebelum 16 Agustus setiap tanggal Januari di periode Ganjil hilang diam-diam | |
| **J14** | Impor sheet yang punya mahasiswa dengan **kedua calon pengujinya NJAD** | Ditolak saat impor dengan sebab yang menyebut **jalan keluarnya** (tambah calon, atau lengkapi JFA), bukan lolos lalu menggagalkan penyusunan di tahap 4 | |

> **J1, J4, dan J13 yang paling penting.** Ketiganya menutup cacat yang **tidak ada uji
> otomatisnya selama berbulan-bulan**, karena tidak ada manusia yang perlu diberi tahu
> "jangan sidang hari Minggu" atau "5 Januari itu tahun depan". Aturan yang tidak pernah
> dituliskan tidak pernah diuji.

---

## K. Yang Pak Rifki temukan sendiri di demo 19 Agustus

Beliau meminta semuanya masuk daftar ini. Bedanya dengan bagian lain: ini **bukan dugaan kami**
tentang apa yang mungkin rusak, melainkan hal yang sudah dilihat rusak oleh orang yang akan
memakai sistemnya. Cap waktu menunjuk ke transkrip meet.

| # | Langkah | Yang seharusnya terjadi | Hasil |
|---|---|---|---|
| **K1** | Dosen menekan **Terima**, lalu ingin mengajukan kendala untuk sidang yang sama | Ada jalannya. Saat demo menunya hilang sama sekali dan tidak ada jalan lain (01:10:25 sampai 01:11:07) | |
| **K2** | admin: blast jadwal ke **satu dosen saja**, bukan ke semua | Terkirim ke dosen itu saja. Saat demo belum jalan (01:16:37) | |
| **K3** | Dosen yang punya **lebih dari satu sidang** menekan Terima | **SATU berkas `.ics` berisi semua sidangnya**, bukan satu berkas per sidang (01:09:20). Fungsinya sudah ada, `kalender.untuk_banyak()`, tinggal dipakai di jalur ini | |
| **K4** | admin: `susun jadwal dan tulis ke sheet` dalam **satu kalimat** | Keduanya jalan berurutan, bukan cuma salah satunya (01:04:35) | |

> **Keempatnya diperkirakan GAGAL.** Itu bukan alasan melewatinya: yang kita butuh dari kamu
> adalah **langkah reproduksinya dan apa yang bot jawab**, karena itu yang membuat perbaikannya
> bisa diverifikasi nanti. Uji yang diperkirakan gagal tetap uji.

Temuan kelima beliau, **Sabtu, Minggu, dan hari libur jangan diplot** (01:02:23), sudah punya
barisnya sendiri di **I16 dan J1**, jadi tidak diulang di sini. Sudah diperbaiki 16 Agustus,
yang kurang cuma bukti dari manusia.

Temuan keenam, **panduan dan menu bot dosen perlu dirapikan** (43:30), tidak dijadikan baris uji
karena kejelasan tidak punya hasil yang bisa ditandai lulus atau gagal. Ia ditanyakan sebagai
pertanyaan terbuka di bawah.

---

## Kalau menemukan bug

Catat empat hal:

1. **Nomor uji** dari tabel di atas
2. **Apa yang kamu ketik**, apa adanya
3. **Apa yang bot jawab**, apa adanya, salin, jangan ringkas
4. **Apa yang kamu harapkan**

Yang paling berharga nomor 3.

## Kalau sebuah bug sudah diperbaiki, mulai percakapan baru dulu

Ini penting, dan sudah memakan waktu sekali pada 20 Agustus.

Bot admin **mengingat seluruh percakapan** di chat itu. Waktu sebuah alat gagal, kegagalan itu
masuk ingatannya. Sesudah bug-nya diperbaiki, bot **masih bisa mengulang pesan galat yang sama
tanpa mencoba lagi**, karena dia menjawab dari ingatan, bukan dari percobaan baru.

Kejadiannya persis begitu: kolom yang hilang sudah ditambahkan, layanan sudah dijalankan ulang,
tapi bot tetap menjawab *"masih mengalami masalah internal yang sama"*. Diperiksa di log, giliran
itu **tidak memanggil satu alat pun**. Dia cuma mengulang apa yang dia ingat.

**Jadi waktu kami bilang sesuatu sudah diperbaiki, jangan langsung mengetik ulang di percakapan
yang sama.** Minta sesinya direset lebih dulu, atau laporkan bahwa kamu belum sempat. Bug yang
dilaporkan "masih ada" padahal sudah beres membuat kami mengejar sesuatu yang tidak ada.

Tandanya mudah dikenali: bot memakai kata **"masih"** atau **"yang sama"**, dan jawabannya datang
lebih cepat dari biasanya karena tidak ada alat yang dipanggil.

## Dua pertanyaan terbuka, dijawab dengan kalimat bukan centang

1. **Bagian mana dari panduan dan menu bot dosen yang membingungkan?** Diminta langsung oleh
   Pak Rifki (43:30). Jawab sebagai orang yang baru pertama memakainya, bukan sebagai orang yang
   tahu cara kerjanya.
2. **Di titik mana kamu berhenti dan harus menebak apa yang bot mau?** Titik itu yang paling
   sering jadi tempat admin sungguhan menyerah, dan tidak ada baris uji yang bisa menangkapnya. Beberapa bug terparah di proyek ini ketahuan justru dari kalimat janggal di transkrip yang kelihatannya sepele.

## Yang sudah diketahui, tidak perlu dilaporkan

- **Sesekali bot membalas potongan kalimat lalu berhenti**, misalnya cuma "Saya adalah".
  Itu bukan pesan terpotong di perjalanan: modelnya benar-benar menghasilkan dua token lalu
  menyatakan dirinya selesai (`finish_reason=stop`, bukan `length`). Diukur 20 Agustus:
  **1 dari 43 giliran, sekitar 2 persen**. **Kirim ulang pesan yang sama**, dan biasanya
  langsung benar. Laporkan hanya bila terjadi dua kali berturut-turut untuk pesan yang sama.

- **Sekitar 8 persen kalimat dosen tidak terurai** dan diminta ditulis ulang. Itu disengaja: bot tidak menebak. Angka lengkapnya, dengan metodenya, diukur ulang 10 Agustus: **81,8% seluruh 951 jawaban** memakai satu rentang yang cukup lebar, dan **92% bila tiap periode diukur dengan rentangnya sendiri**. Yang kedua yang memperkirakan keadaan sungguhan. Sebutkan angka coverage beserta metodenya, atau jangan menyebutnya.
- **16 jawaban bertipe "bisa semua"** ikut tidak terurai. Sengaja dibiarkan, karena sebagian membawa syarat tambahan (*"yang penting jangan dilongkap"*) yang akan hilang diam-diam kalau dipaksa terbaca sebagai bebas.
- **Mahasiswa tidak menerima apa pun.** Keputusan Iqbal 10 Agustus: mereka melihat jadwalnya di SIPETA, di luar lingkup sistem ini. Akibatnya di sisi admin ada alatnya, yaitu `pindah_jadwal`.
- **Kolom Skema di berkas SIPETA berisi `REGULER`** hanya untuk baris yang kolomnya memang kosong. Sejak 12 Agustus data dummy menuliskannya, jadi nilai sungguhan (`SIPETA`, `Formulir`, `HMS`) harus sampai ke berkas. Artinya masih belum dipastikan ke Bu Lathifah, tapi jalurnya sudah teruji sampai ujung.
- **Permintaan penguji tertentu belum jadi batasan solver.** Kodenya dicatat, admin yang memutuskan. Menunggu TANYA-39.
- **Bot tidak mengirim pengingat sendiri tanpa diminta.** Belum ada penjadwal; admin yang menekan tombolnya.

Bagian I di atas menutup seluruh 20 temuan demo 11 Agustus. Tiga yang dulu tercantum di sini sebagai "belum ada" **sudah selesai 5 Agustus**, dan sekarang justru harus diuji di bagian H: ekspor SIPETA, sidang Capstone dua sesi, dan mahasiswa yang mundur setelah jadwal dikirim.
