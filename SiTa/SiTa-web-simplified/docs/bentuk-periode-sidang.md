# Bentuk satu periode sidang, diukur dari berkas FIF

**16 Agustus 2026.** Semua angka di sini diukur dari
`2526-1_Proses Penjadwalan Sidang.xlsx`, `Data Plotting Calon Dosen Penguji Mahasiswa TA
Ganjil 2425.xlsx`, dan `Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx`.
Berkasnya gitignored; yang di sini hitungan, tanpa nama, NIM, atau kode dosen.

Ditulis karena seluruh angka kinerja solver sampai 15 Agustus diukur pada instans yang
**tidak menyerupai satu periode sidang mana pun**, dan dua cacat sungguhan bersembunyi di
balik itu. Dokumen ini merekam bentuk yang benar supaya kesalahan yang sama tidak diulang.

---

## 1. Yang salah, dan besarnya

| | dipakai sampai 15 Agu | periode 2526-1 sungguhan |
|---|---|---|
| mahasiswa satu periode | 437 sampai 454 | **201 terjadwal, 227 diproses** |
| dosen | 198, yaitu 1 per 2,2 mahasiswa | **184, hampir 1 per 1** |
| rentang | 30 hari kalender | **12 sampai 15 hari kerja** |
| akhir pekan | ikut dipakai | **tidak pernah** |
| ruang | 25, dipakai semua | 25 tersedia, **2 sampai 15 dipakai per hari** |

Sumber kesalahannya satu: angka 198:437 diambil dari **kolam plotting satu semester**
(`PENGUJI 2526-1`, 480 NIM), bukan dari daftar yang benar-benar sidang di satu periode
(`Proses Penjadwalan`, 227 NIM). Kolam itu memuat seluruh mahasiswa TA yang punya
pembimbing, termasuk yang belum mendaftar sidang.

Akibatnya pada angka yang selama ini dilaporkan:

| | angka lama | bentuk sungguhan |
|---|---:|---:|
| waktu, 201 mahasiswa | tidak pernah diukur | **3,5 detik** |
| waktu, 437 mahasiswa | 41,9 detik | **9,9 detik** |
| puncak memori, 201 | tidak pernah diukur | **422 MB** |
| puncak memori, 437 | 1.714 MB | **815 MB** |

Rasio dosen yang membuat bedanya: dengan 1 dosen per 2,2 mahasiswa, tiap dosen memikul dua
kali beban yang sebenarnya, dan kalender yang harus dicocokkan serentak jadi jauh lebih
sesak. Mesin `e2-medium` 4 GiB bukan sekadar cukup, ia berlebih.

---

## 2. Periode sungguhan, dari formulir ketersediaan

Kolom "Periode Sidang" di formulir menyebut rentangnya sendiri, sebelas periode:

| Periode | Rentang | Hari kerja |
|---|---|---:|
| Ganjil 2526 | 22 Des 2025 sampai 7 Jan 2026 | 12 |
| Genap 2526 | 13 sampai 24 Juli 2026 | 10 |
| Januari 2025 | 20 Jan sampai 7 Feb 2025 | 15 |
| Agustus 2024 | 19 sampai 30 Agustus 2024 | 10 |
| Genap 2425 | 28 Juli sampai 1 Agustus 2025 | 5 |

**Lima sampai lima belas hari kerja.** Tidak ada yang mendekati 30.

Pemakaian harian pada 2526-1, dari `Plotting Ruangan NEW`:

```
tgl  22  23  24  29  30  31 |   2   5   6   7   8   9  12
sdg  21  15  12  19  19   4 |   9  36  41  34   4   3   3
rng  10   9   7   8  11   3 |   5  15  14  13   3   2   2
```

Tiga hari memikul 111 dari 220 sidang. FIF **memusatkan**, sementara solver kita
menyebar rata. Bukan pelanggaran aturan mana pun, tapi bentuk keluaran kita akan terasa
asing bagi admin.

Sesi juga tidak rata: sesi 1 dan 2 dipakai 139 kali, sesi 3 dan 4 hanya 81. Tidak ada
aturan yang menyebutnya.

---

## 3. Dua cacat yang ditemukan karena memakai bentuk yang benar

### 3.1 Akhir pekan dan hari libur dijadwalkan (DIPERBAIKI sebagian)

`bangun_input` menyerahkan **setiap hari kalender** ke solver. Diuji pada periode 2526-1
yang sungguhan, jadwal yang keluar menempatkan **16 sidang pada 25 Desember, 19 pada Sabtu
3 Januari, dan 17 pada Minggu 4 Januari**. Empat hari tersibuknya adalah dua akhir pekan
dan Natal.

Tidak ada uji yang menangkapnya selama berbulan-bulan, dan sebabnya patut dicatat:

- `bench` memulai periodenya 1 September dan **tidak ada yang memeriksa hari apa yang terpakai**
- pemeriksa mandiri memeriksa C1 sampai C16, dan **"jangan sidang hari Minggu" bukan salah satunya**

Aturan itu tidak pernah ditulis karena tidak ada manusia yang perlu diberi tahu.

**Sudah diperbaiki**: `bangun_input` dan `bench.instans` kini menyaring `weekday() < 5`.

**Belum**: hari libur nasional. FIF melewati 25 dan 26 Desember serta 1 Januari, dan itu
tidak bisa disimpulkan dari kalender. Daftarnya harus datang dari admin. Lihat TANYA-48.

### 3.2 Solver menyerah total, bukan sebagian

Pada instans 454 mahasiswa (yang kini kita tahu tidak pernah terjadi), solver
mengembalikan `UNKNOWN` tanpa satu pun sidang, bahkan setelah 1.805 detik. Penyebabnya
diisolasi: ketersediaan, bukan struktur. Instans yang sama tanpa blokir ketersediaan
selesai penuh.

Ini tetap perlu diperbaiki walau bentuknya tidak realistis, karena perilakunya salah:
440 mahasiswa yang sebenarnya bisa dijadwalkan ikut tidak dijadwalkan, dan pesannya tidak
menunjuk siapa pun. Yang benar: **jadwal untuk yang bisa, plus daftar yang tidak bisa
beserta sebabnya.** Belum dikerjakan.

---

## 4. Aturan C1 sampai C18 terhadap data

Hanya yang datanya berkata sesuatu. Sumber aturan tetap `alur-jadwal.md`.

| Aturan | Yang data tunjukkan | Status |
|---|---|---|
| **C2** penguji dari daftar calon | **54 dari 167 sidang terbit memakai dua penguji yang tak satu pun tercantum sebagai calon.** Daftar calon di praktik adalah usulan, bukan ikatan. Kita menegakkannya sebagai aturan keras | **TANYA-47**, belum ditanyakan |
| **C3** Penguji 1 minimal AA | **10 sidang terbit tidak punya penguji yang memenuhi syarat**; 5 lagi cuma soal urutan kolom. Dari 480 kursi calon, 119 NJAD dan 32 tanpa JFA | **TANYA-47** |
| **C7** beban seimbang | Sungguhan: total per dosen maks 16, tengah 5. Solver kita pada periode yang sama: maks 15, tengah 5. **Cocok** | sesuai |
| **C8** beban 0 dicek | **60 dari 184 dosen berbeban 0** di periode sungguhan. Jadi beban 0 itu lumrah, bukan tanda kesalahan | laporan bot sudah benar |
| **C12** jam sesi | Sesi 1 dan 2 dipakai 139 kali, sesi 3 dan 4 hanya 81. Tidak ada aturan yang menyebutnya, dan tidak ada jadwal terbit yang memakai jam non-baku | keputusan 4 Agu tetap |
| **C13** Capstone dua sesi | Kolom `SESI KEDUA` **kosong seluruhnya** di 2526-1. Aturannya terpasang tapi belum pernah teruji data sungguhan | terpasang, belum teruji |
| **C16** permintaan khusus | 315 jawaban mengisi kolom "mahasiswa yang ingin dijadwalkan di akhir" | terpasang |

**Satu masukan yang belum kita baca sama sekali.** Formulir kolom 13 dan 26, "KONFIRMASI
SEBAGAI PEMBIMBING jika ingin request mahasiswa", terisi **951 kali** dan isinya antara
lain permintaan penguji tertentu, contohnya *"Rekomendasi penguji <mahasiswa>: <dua kode
dosen>"*. Itu masukan langsung untuk C2 dari orang yang paling tahu, dan sistem tidak
menyentuhnya. Belum diukur berapa banyak yang benar-benar menyebut kode dosen.

---

## 5. Yang harus dikerjakan, terurut

1. **Daftar hari libur per periode** dari admin. Tanpa ini sidang bisa jatuh di tanggal
   merah, dan penyaring hari kerja tidak menolong. TANYA-48
2. **Jadwal sebagian, bukan menyerah total**, beserta daftar siapa yang tidak bisa dan
   kenapa. Pemeriksa mandiri harus ikut disesuaikan supaya jadwal sebagian tidak lolos
   dengan pelanggaran
3. **Jawaban TANYA-47** menentukan apakah C2 dan C3 tetap aturan keras. Kalau keduanya
   dilonggarkan, solver punya jauh lebih banyak ruang dan sebagian keluhan hilang sendiri
4. **Baca kolom permintaan penguji** di formulir, ukur dulu berapa yang bisa diurai jadi
   kode dosen sebelum memutuskan menyambungkannya

Nomor 1 dan 2 tidak menunggu siapa pun.

---

## 6. Cara mengulang pengukurannya

```bash
cd apps/api
DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_riwayat   # cadangan C2
DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_xlsx      # data asli
python -m scripts.periksa_sheet          # audit sheet, hasil ke laporan_sheet.txt
python -m scripts.ukur_struktur          # struktur vs buatan, hasil ke docs/bukti/
```

`impor_riwayat` **harus** lebih dulu. Tanpa itu cadangan C2 tidak punya bahan, jumlah
mahasiswa layak terbaca 240 alih-alih 454, dan kesimpulannya salah. Ini terjadi 15 Agustus
dan menghasilkan satu hari kerja yang dibuang.
