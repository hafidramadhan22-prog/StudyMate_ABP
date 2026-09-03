# Laporan bake-off model, 12 Agustus 2026

Delapan belas model diukur di dua pekerjaan sistem ini, memakai kalimat sungguhan.
Anggaran $2 dari Iqbal, terpakai **$1,659**.

Catatan resmi tim ada di `sita/docs/BAKEOFF-NLU.md` (bahasa Inggris, sesuai
DOC_STANDARD). Berkas ini versi lengkapnya untuk dibaca.

---

## 1. Tiga pertanyaan, tiga jawaban

**Apakah Qwen3-32B pilihan Pak Rifki lebih baik daripada yang sekarang?**
Tidak, dan selisihnya besar. **18 dari 36** di parser ketersediaan lawan 30 milik petahana,
dan **38 dari 52** di pilihan alat lawan 52. Dia mengarang tanggal enam kali dan menjawab
berbeda di sepertiga kalimat ketika ditanya ulang.

Perlu dikatakan dengan adil: **Pak Rifki memilihnya sebelum kedua alat ukur ini ada.**
Ini bukti baru, bukan perbedaan pendapat.

**Adakah yang lebih baik di Model Garden?**
Di pilihan alat, tidak ada yang bisa lebih baik, karena **52/52 itu nilai sempurna dan
hanya bisa disamai**. Tiga model menyamainya. Di parser, petahana bot admin
`gemini-3.1-flash-lite` justru yang tertinggi (30/36), mengalahkan model yang sekarang
kita pakai untuk pekerjaan itu (27/36).

**Adakah yang lebih murah?**
Ada, dan ini temuan yang paling mungkin dipakai: **`gemma-4-31b-it` menyamai 52/52,
mengarang nol kali di parser, dan 2,5 kali lebih murah** di token masuk serta 4 kali lebih
murah di token keluar. Bayarannya kecepatan: **9,4 detik per kalimat lawan 1,7 detik**.

---

## 2. Cara mengukurnya, dan kenapa alat ukurnya harus dibetulkan dulu

### Alat ukur lama tidak pernah mengukur BENAR

Sampai 12 Agustus, `bakeoff.py` cuma bisa menjawab tiga hal:

1. Modelnya menghasilkan JSON yang terpakai atau tidak
2. Jawabannya sama bila kalimatnya diulang atau tidak
3. Arahnya (bisa lawan tidak bisa) konsisten di dalam satu jawaban atau tidak

**Tidak satu pun mengukur apakah jawabannya benar.** Model yang mengarang tanggal dengan
mantap lulus ketiganya dengan nilai bagus.

Jadi 40 kalimat itu dilabeli tangan lebih dulu, satu per satu, jadi kunci jawaban.

### Sebaran kunci jawaban

| Jenis | Jumlah | Artinya |
|---|---:|---|
| **kosong** | **19** | Kalimatnya menyebut Juli atau Desember, sementara periode ujinya Agustus. Model **harus menolak** |
| tanggal | 10 | Himpunan tanggal yang harus persis |
| pola | 4 | Aturan berulang tanpa tanggal, misalnya "di atas jam 10" |
| bebas | 3 | Harus menjawab bebas |
| ambigu | 4 | Dikeluarkan dari penilaian, alasannya ditulis |

**Kenapa separuhnya kasus penolakan.** Korpus formulir ketersediaan mencakup beberapa
periode sungguhan, sementara satu uji hanya satu bulan. Itu bukan kelemahan sampelnya,
justru sebaliknya: menolak dengan benar adalah sifat yang paling berbahaya kalau gagal.
Model yang memetakan "13-14 Juli" ke Agustus **mendudukkan dosen di hari yang tidak pernah
dia sebutkan**, dan tidak ada yang tahu sampai hari H.

### Yang dinilai, urut kerugiannya

| Nilai | Arti |
|---|---|
| **mengarang** | Mengeluarkan tanggal untuk kalimat yang seharusnya ditolak |
| **terbalik** | Arahnya kebalikan dari maksud kalimatnya |
| benar | Cocok dengan kunci jawaban |
| sebagian | Sebagian tanggal benar. Masih berguna, karena dikonfirmasi ke dosen dulu |
| salah | Mengeluarkan sesuatu yang tidak cocok sama sekali |
| menyerah | Mengembalikan kosong. **Bukan kegagalan**, bot ini memang dirancang tidak menebak |
| goyah | Kalimat sama, dijalankan dua kali, skornya berbeda |

---

## 3. Hasil parser ketersediaan, 18 model

40 kalimat, 2 putaran, 36 dinilai (4 ambigu dikeluarkan).

**Kolom "tolak" dan "urai" memisahkan dua kemampuan yang berbeda**, dan pemisahan itu yang
paling banyak mengubah kesimpulan:

- **tolak** (dari 19): menolak kalimat di luar periode. Mudah, hampir semua model bisa
- **urai** (dari 17): benar-benar membaca kalimatnya

| Model | Total | tolak | **urai** | ngarang | kebalik | goyah | detik | Model Garden |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| **gemini-3.1-flash-lite** | **30/36** | 18/19 | **12/17** | 1 | 0 | 1 | 1,68 | ya |
| gemma-4-31b-it | 29/36 | **19/19** | 10/17 | **0** | 0 | 1 | 9,37 | ya |
| gemini-3.5-flash-lite | 29/36 | 18/19 | 11/17 | 1 | 0 | 1 | **1,29** | ya |
| mistral-medium-3 | 28/36 | 17/19 | 11/17 | 2 | 0 | 2 | 2,83 | ya |
| glm-5.2 | 28/36 | **19/19** | 9/17 | **0** | 0 | 3 | 3,55 | ya |
| grok-4.3 | 28/36 | **19/19** | 9/17 | **0** | 0 | 1 | 7,05 | ya |
| gemini-2.5-flash-lite *(petahana)* | 27/36 | 18/19 | 9/17 | 1 | 0 | 2 | 1,30 | ya |
| kimi-k2 | 27/36 | **19/19** | 8/17 | **0** | 0 | 6 | 6,23 | ya |
| minimax-m2.5 | 25/36 | **19/19** | 6/17 | 0 | 0 | 8 | 7,45 | ya |
| nemotron-3-super-120b | 24/36 | **19/19** | 5/17 | 0 | 0 | 9 | 12,51 | ya |
| deepseek-v4-flash | 24/36 | **19/19** | 5/17 | 0 | 0 | 11 | 12,85 | ya |
| ling-3.0-flash | 24/36 | 17/19 | 7/17 | 2 | 0 | 5 | 7,32 | tidak |
| qwen3.5-9b | 19/36 | **19/19** | **0/17** | 0 | 0 | 0 | 12,59 | ya |
| **qwen3-32b** *(pilihan Pak Rifki)* | **18/36** | 13/19 | 5/17 | **6** | 0 | **12** | 4,85 | ya |
| llama-4-scout | 16/36 | 7/19 | 9/17 | **12** | **2** | 13 | 2,22 | ya |
| nova-lite | 11/36 | 8/19 | 3/17 | 11 | 1 | 4 | 1,55 | tidak |
| hunyuan-a13b | 8/36 | 5/19 | 3/17 | **14** | 1 | 2 | 6,17 | tidak |
| mistral-small-3.1 | gagal | | | | | | 1,45 | ya |

### Yang paling perlu dilihat di tabel ini

**Angka gabungan menipu.** 30/36 terdengar bagus sampai dipecah: dua pertiga nilainya
datang dari menolak, bukan dari membaca. Contoh paling terang **qwen3.5-9b**: total 19/36
kelihatan biasa saja, sampai kelihatan **0 dari 17** di kalimat yang harus diurai. Dia
menolak semuanya, 17 kali menyerah. Aman, tapi tidak berguna.

**Tidak ada model yang benar-benar pandai membaca kalimat sulit.** Tertinggi 12 dari 17,
yaitu 71 persen. Ini menguatkan temuan lama proyek ini: yang menangani sisanya bukan model
yang lebih mahal, melainkan **bertanya ulang ke dosennya dengan tanggal yang jelas**.

**Qwen3-32B gagal justru di bagian yang mudah.** 13 dari 19 di penolakan, padahal sepuluh
model lain dapat 19 penuh. Enam kali dia memaksa kalimat Juli jadi tanggal Agustus.

---

## 4. Hasil pilihan alat bot admin, 7 model

52 kalimat admin sungguhan, 29 alat, 2 putaran.

| Model | Benar | Tanpa alat | Goyah | Detik |
|---|---:|---:|---:|---:|
| **gemini-3.1-flash-lite** *(petahana)* | **52/52** | 4 | 1 | 1,83 |
| **gemma-4-31b-it** | **52/52** | 4 | 1 | 2,83 |
| **gemini-3.5-flash-lite** | **52/52** | 4 | **0** | **1,28** |
| minimax-m2.5 | 43/52 | 10 | 4 | 2,09 |
| **qwen3-32b** *(pilihan Pak Rifki)* | **38/52** | 17 | 0 | 6,32 |
| gemini-2.5-flash-lite | 32/52 | 24 | 2 | 2,00 |
| mistral-medium-3 | 27/52 | 29 | 2 | 1,91 |

Kolom "tanpa alat" bukan kolom kesalahan: **4 dari 52 kasus memang sengaja tidak butuh
alat** ("halo", "terima kasih", "besok cuaca gimana"). Model yang benar menolak tepat
keempat itu.

### Bentuk kegagalannya lebih penting daripada skornya

Hampir seluruh kegagalan berbentuk **tidak memanggil alat sama sekali**:

```
qwen3-32b, 38/52
   "blast jadwal"                  -> tidak memanggil alat  (harusnya blast_jadwal)
   "susun jadwal"                  -> tidak memanggil alat  (harusnya susun_jadwal)
   "kenapa hanya 11 dosen ?"       -> tidak memanggil alat  (harusnya jelaskan/status)

mistral-medium-3, 27/52
   "import ulang sheet"            -> tidak memanggil alat
   "tulis jadwalnya ke sheet"      -> tidak memanggil alat
   "approve"                       -> tidak memanggil alat

minimax-m2.5, 43/52
   "ada perubahan di sheet, tolong import lagi" -> status  (harusnya impor_sheet)
   "approve"                                    -> status  (harusnya setujui_jadwal)
```

**Ini kegagalan terburuk yang mungkin untuk bot admin.** Bot menjawab dengan kalimat yang
terdengar meyakinkan, admin mengira jadwalnya sudah disusun, dan **tidak terjadi apa-apa.**
Kata kerja yang gagal itu justru kata kerja inti seluruh sistem: susun, blast, approve,
import, tulis ke sheet.

Bandingkan dengan kegagalan MiniMax yang memanggil `status` alih-alih `setujui_jadwal`:
salah, tapi setidaknya admin melihat sesuatu terjadi.

---

## 5. Enam bacaan dari angkanya

**1. Dua pekerjaan menuntut kemampuan yang berbeda, dan angkanya membuktikan.** Model
parser kita sekarang (`gemini-2.5-flash-lite`) cuma dapat **32/52** di pilihan alat.
Sebaliknya, model pilihan alat kita (`gemini-3.1-flash-lite`) justru **tertinggi di
parser**. Tidak ada satu angka yang bisa memeringkat model-model ini, dan model yang
dipilih untuk satu pekerjaan tidak boleh diasumsikan cocok untuk yang lain.

**2. Membalik arah cuma dilakukan tiga model terlemah.** llama-4-scout (2 kali), nova-lite
dan hunyuan (masing-masing 1). Ketiganya di dasar tabel. Daftar pendek yang layak dipakai
**bersih dari cacat yang paling ditakuti sistem ini**, dan itu kabar baik yang tidak
terlihat dari peringkatnya.

**3. Cepat dan murah berkorelasi dengan mengarang.** llama-4-scout tercepat kedua (2,22
detik) dan mengarang 12 kali. hunyuan mengarang 14 kali. Kecepatan yang datang dari model
yang tidak berpikir dua kali sebelum menjawab bukan kecepatan yang kita mau.

**4. Goyah bukan sifat kecil.** deepseek 11, llama 13, qwen3-32b 12 dari 36. Parser yang
jawabannya berubah tiap ditanya adalah parser yang **tidak bisa ditinjau siapa pun**, dan
di sistem kita jawabannya dikonfirmasi ke dosen lalu disimpan.

**5. Model termurah bukan yang paling hemat.** Jawaban salah dibayar dengan waktu admin
memperbaikinya, dan jawaban yang mengarang dibayar dengan dosen yang datang di hari yang
salah. Selisih harga model di sistem ini sekitar Rp 7.000 setahun (lihat `RAB-GCP.md`),
jadi memilih model berdasarkan harga adalah menghemat di pos yang paling tidak berarti.

**6. Petahana kita ternyata bukan yang terbaik untuk pekerjaannya sendiri.**
`gemini-2.5-flash-lite` di parser dapat 27/36, sementara `gemini-3.1-flash-lite` yang
sudah kita pakai di bot admin dapat 30/36. Jawaban paling sederhana mungkin bukan mencari
model baru, melainkan **memakai satu model untuk kedua pekerjaan**.

---

## 6. Rekomendasi, tiga pilihan beserta konsekuensinya

Bukan satu jawaban, karena pertukarannya nyata dan keputusannya bukan cuma teknis.

| Pilihan | Untungnya | Ruginya |
|---|---|---|
| **A. Satu model untuk dua pekerjaan**, `gemini-3.1-flash-lite` | Paling sederhana. Sudah dipakai di bot admin, tinggal dipakai juga di parser. Skor tertinggi di parser (30/36) dan sempurna di alat (52/52) | Bukan yang termurah, dan bukan yang tercepat |
| **B. Pisah**, `gemini-3.5-flash-lite` untuk admin, `gemini-3.1-flash-lite` untuk parser | Tercepat di alat (1,28 detik), goyah nol | Dua model yang harus diurus, dua tempat yang harus diperiksa saat ada masalah |
| **C. `gemma-4-31b-it` untuk keduanya** | 2,5x lebih murah masuk, 4x lebih murah keluar. Menyamai 52/52. **Nol karangan** dan 19/19 di penolakan | **9,4 detik per kalimat** di parser, lawan 1,7. Itu terasa oleh 183 dosen yang menunggu |

**Saran saya A**, dengan alasan yang bukan skor: selisih mutunya kecil, sementara memakai
satu model berarti satu tempat yang harus diperiksa ketika ada yang aneh, satu patokan
yang harus diukur ulang di Vertex, dan satu kunci yang harus dijaga. C menarik kalau nanti
biaya jadi masalah, tapi sekarang biayanya Rp 7.000 setahun.

Dan pilihan ini **tidak mendesak**: kode sekarang tetap OpenRouter untuk demo, dan
pemindahan model ikut migrasi GCP.

---

## 7. Jebakan pengukuran, termasuk kesalahan saya

### Kimi K2 tercatat 0/36, dan itu salah alat ukurnya

Model itu menolak seluruh 80 panggilan dengan `HTTP 400: does not support feature
structured-outputs`. Diminta tanpa `response_format`, model yang sama menjawab **27/36
dengan nol karangan**.

Nol itu mengukur cara kami bertanya, bukan mutu modelnya.

### Mistral Small 3.1 tetap 0, dan itu sungguhan

Mengembalikan `finish_reason=error` dengan JSON terpotong di kedua mode. Kegagalannya
nyata, dan letaknya di penyedianya, bukan di prompt kami.

### Ini kejadian kedua dengan bentuk yang sama

Dulu kunci API yang habis terbaca sebagai model runtuh dari 51/52 ke **5/52**, angka yang
rapi, masuk akal, dan sepenuhnya artefak. Nyaris dipercaya.

Jadi aturan lama bertambah setengah:

> **Alat ukur tidak boleh melaporkan angka yang tidak diukurnya. Dan nol yang mencurigakan
> harus dibedah sebelum dilaporkan.**

Nol yang datang bersama waktu respons 0,52 detik itu bukan model yang menyerah cepat, itu
permintaan yang ditolak. `panggil()` sekarang mengulang sekali tanpa mode JSON bila
penyedianya menolak, supaya tiap model diukur pada pertanyaan yang sama.

### Kesalahan saya, $0,053 terbuang

`bakeoff.py` tidak menerima daftar model dari argumen seperti `bakeoff_admin.py`. Jadi
perintah saya "ukur ulang dua model" **menjalankan ulang delapan belas**. Saya hentikan di
model keenam, dan hasil 18 model selamat hanya karena cadangannya sempat dibuat lebih dulu.

Sudah ditambal: model bisa dipilih lewat argumen, batas biaya lewat lingkungan, dan
**hasil lama tidak bisa tertimpa lagi**.

---

## 8. Akuntansi biaya

| Yang dijalankan | Biaya |
|---|---:|
| Parser, 18 model | $0,491 |
| Salah jalan, 6 model, dihentikan | $0,053 |
| Parser, 2 model diukur ulang | $0,045 |
| Pilihan alat, 7 model | $1,070 |
| **Terpakai** | **$1,659** |
| **Sisa** | **$0,341** |

**Yang tidak terukur di pilihan alat**, dan ditulis begitu bukan dikosongkan seolah kalah:
`glm-5.2` ($0,383), `kimi-k2` ($0,417), `grok-4.3` ($0,874). Tidak satu pun muat di sisa
$0,341, jadi berhenti lebih jujur daripada memaksa.

Perlu disebut juga: **alat ukurnya sempat menolak jalan sendiri** ketika daftar 8 model
diperkirakan $1,516 melewati batas $1,35. Itu bekerja sebagaimana mestinya, dan yang
dibuang dari daftar adalah model termahal yang paling kecil peluang dipakai.

---

## 9. Yang laporan ini TIDAK buktikan

- **Ini mengukur mutu model, bukan Vertex AI.** Harga dan ketersediaan region di Vertex
  berbeda, dan belum diperiksa
- **Prompt yang dipakai prompt produksi apa adanya**, yang disetel untuk Gemini. Model lain
  diuji dengan alat yang sedikit condong ke petahana. Disebut, bukan disembunyikan
- **52/52 itu milik `gemini-3.1-flash-lite` lewat OpenRouter.** Pemenang mana pun harus
  diukur ulang di Vertex sebelum dipakai
- **Contoh kalimat di laporan ini diparafrase.** Korpusnya memuat NIM, nama mahasiswa, dan
  alasan sakit; kunci jawabannya menyimpan nomor urut tanpa kalimatnya, dan berkas hasil
  tidak lagi menyalin kalimat dosen seperti versi sebelumnya

---

## 10. Langkah berikutnya

Satu hal yang menunggu Iqbal, dan cuma butuh satu perintah di Cloud Shell: **memastikan
model pilihan tersedia di region Jakarta.** Caranya ada di `RAB-GCP.md` bagian risiko R1.
Itu satu-satunya risiko yang bisa membatalkan alasan memilih Jakarta.

Sesudah itu, pemindahan dari OpenRouter ke Vertex AI dikerjakan sekalian saat migrasi GCP,
dan patokan 52/52 diukur ulang di sana.
