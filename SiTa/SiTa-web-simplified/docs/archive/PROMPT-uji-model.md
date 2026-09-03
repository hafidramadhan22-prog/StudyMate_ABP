# Prompt untuk chat baru: Uji model Hermes + sizing Azure

> Cara pakai: buka chat baru, salin SELURUH blok di bawah (dari "SALIN MULAI" sampai "SALIN SAMPAI"), tempel sebagai pesan pertama.
> Semua hasil kerja ditaruh di folder baru `c:\KPINTERNAL\paket\repo\uji-model\`.
> Setelah selesai, bawa LAPORAN AKHIR nya ke chat utama untuk dimasukkan ke dokumen.

---

## SALIN MULAI DARI SINI

Halo. Saya butuh bantuan menjalankan uji teknis untuk proyek KP saya. Tolong bantu sampai selesai, jangan berasumsi, dan kalau ada yang gagal laporkan apa adanya. Semua file kerja taruh di folder baru `c:\KPINTERNAL\paket\repo\uji-model\`.

### Konteks proyek

Saya membangun **SIJADWAL**, sistem penjadwalan sidang Tugas Akhir untuk Fakultas Informatika Telkom University. Bentuknya bot Telegram untuk admin prodi dan dosen.

Arsitekturnya sudah final dan **tidak sedang dipertanyakan**:

| Komponen | Tugas |
|---|---|
| **Hermes Agent** | Gateway Telegram, blast pesan, reminder, tombol, cron, memanggil tool, merangkai pesan balasan |
| **Solver CP-SAT** | Menyusun jadwal. Ini sudah diputuskan lewat uji terpisah, bukan tugas LLM |
| **NLU (Ollama langsung)** | Membaca jawaban dosen yang formatnya bebas jadi data terstruktur. Dipanggil oleh API, bukan oleh Hermes |
| **FastAPI + PostgreSQL** | Penulis database tunggal, validasi, audit |

**Penting: Hermes TIDAK lagi menjadwalkan.** Uji sebelumnya (ada di folder `hermes-test/`) membuktikan LLM tidak sanggup menyusun jadwal, jadi tugas itu pindah ke CP-SAT. Tugas Hermes sekarang jauh lebih ringan: mengobrol, memanggil tool, dan merangkai pesan.

Karena tugasnya berubah, **model yang dipilih dulu belum tentu masih tepat**. Itu yang mau saya uji.

### Tiga pertanyaan yang harus dijawab

1. **Model apa saja yang bisa dijalankan Hermes Agent dengan andal** untuk tugas-tugas kami yang sekarang?
2. **Berapa cepat tiap model**, di GPU laptop saya dan di CPU (mensimulasikan server Azure murah)?
3. **VM Azure ukuran apa yang kami butuhkan**, dan apakah produksi tanpa GPU itu realistis?

Saya tidak sedang mencari pembenaran untuk model tertentu. Kalau ternyata model kecil sudah cukup, itu kabar bagus karena server jadi murah. Kalau ternyata butuh model besar, saya perlu tahu supaya bisa menyiapkan anggaran.

### Yang sudah diketahui, jangan diuji ulang

- Hermes Agent terpasang di `C:\Users\LENOVO\AppData\Local\hermes\hermes-agent\`, config di `C:\Users\LENOVO\AppData\Local\hermes\config.yaml`.
- Config sekarang: `qwen3-8b-64k`, provider `custom`, base_url `http://localhost:11434/v1`, context 65536.
- **Config ini bermasalah**: model 8B dengan context 65536 tidak muat di VRAM 8 GB, tumpah ke CPU, dan pernah timeout 30 menit untuk tugas kecil. Model 4B menyelesaikan tugas yang sama dalam 96 detik.
- **Temuan penting**: dengan 25 tool terdaftar, Hermes mengabaikan tugasnya (pernah malah membuat file Hello World). Begitu toolset dipangkas jadi satu dengan flag `-t file`, keluarannya langsung benar tanpa mengubah prompt sama sekali. **Jadi selalu uji dengan toolset minimal.**
- Angka kecepatan qwen3:4b yang sudah terukur untuk tugas parsing: GPU thinking ON 45,6 detik, CPU thinking OFF 6,1 detik, CPU thinking ON 250,7 detik.
- Azure for Students **tidak bisa GPU**: kuota GPU nol dan tidak eligible dinaikkan. Sudah dicoba, jangan buang waktu mengulang. Produksi akan CPU saja.
- Perintah CLI yang berguna: `hermes -z` untuk menjalankan sekali jalan, `hermes -m <model>` untuk mengganti model tanpa mengubah config, `hermes -t <toolset>` untuk membatasi tool, `hermes prompt-size` untuk mengukur besar konteks.

Spesifikasi laptop: RTX 4060 Laptop 8 GB VRAM, i9-13900HX, RAM 16 GB, Windows.

### Tugas nyata yang harus diuji

Ini bagian terpenting. Jangan menguji dengan tugas karangan. Uji dengan pekerjaan yang benar-benar akan dilakukan sistem ini.

**Peran A: Hermes sebagai orkestrator** (ini yang utama)

- **A1. Memanggil tool sederhana.** Admin bertanya "berapa dosen yang belum menjawab?". Hermes harus memanggil tool `cek_status` dan melaporkan angkanya. Yang diukur: apakah dia memanggil tool yang benar, dan apakah dia mengarang angka kalau tool gagal.
- **A2. Memanggil tool dengan parameter.** Admin bilang "kirim reminder ke dosen yang belum jawab". Hermes harus memanggil `kirim_reminder` dengan parameter yang benar.
- **A3. Merangkai pesan dari data.** Diberi data JSON berisi jadwal satu dosen, Hermes harus merangkainya jadi pesan bahasa Indonesia yang rapi sesuai template. Yang diukur: apakah semua data muncul benar, dan apakah dia menambah informasi yang tidak ada di data.
- **A4. Menahan diri.** Dosen mengirim "Senin sampai Kamis saya tidak bisa". Hermes **tidak boleh** mencoba mengurai sendiri, dia harus meneruskan ke API lewat tool. Yang diukur: apakah dia patuh pada batasannya atau sok pintar.

**Peran B: model NLU dipanggil langsung ke Ollama** (bukan lewat Hermes)

- **B1. Mengurai jawaban ketersediaan.** Input kalimat bebas seperti "Senin 4 Agustus tidak bisa seharian, Jumat hanya bisa sebelum jam 11", keluaran JSON terstruktur berisi tanggal dan sesi yang tidak bisa. Yang diukur: benar atau tidak, dan JSON nya valid atau tidak.

Buat stub FastAPI sederhana berisi tool `cek_status` dan `kirim_reminder` yang mengembalikan data tetap, supaya bisa dipastikan Hermes benar-benar memanggilnya dan tidak mengarang.

### Protokol uji

**Langkah 0. Cari tahu model apa yang layak dicoba.**

Baca dokumentasi Hermes Agent sendiri soal model yang direkomendasikan untuk tool calling. Lalu susun daftar pendek model yang muat di VRAM 8 GB. Pertimbangkan setidaknya kelas 3B sampai 8B dari beberapa keluarga berbeda, jangan cuma satu keluarga. Laporkan daftar yang kamu pilih beserta alasannya sebelum mulai menguji.

**Langkah 1. Ukur kebutuhan konteks Hermes yang sebenarnya.**

Catatan lama bilang Hermes butuh context minimal 64K. Tapi angka itu diukur waktu 25 tool terdaftar. Pakai `hermes prompt-size` untuk mengukur besar konteks pada beberapa konfigurasi toolset, dari semua tool sampai satu tool saja.

Ini penting karena context besar memakan RAM untuk KV cache. Kalau dengan toolset minimal ternyata cukup 8K atau 16K, kebutuhan RAM turun drastis dan VM Azure jadi jauh lebih murah. Laporkan angkanya.

**Langkah 2. Uji tiap model di GPU laptop.**

Untuk tiap model dalam daftar, jalankan tugas A1 sampai A4, masing-masing **5 kali** supaya keandalannya terukur, bukan cuma keberuntungan sekali coba. Catat per model:

- berapa dari 5 percobaan berhasil, per tugas
- waktu rata-rata dan waktu terlama
- apakah pernah mengarang data
- VRAM terpakai (bisa dilihat dari `ollama ps` atau `nvidia-smi`)

Gunakan toolset minimal sesuai temuan Langkah 1.

**Langkah 3. Uji ulang di CPU.**

Ulangi Langkah 2 dengan GPU dimatikan (di Ollama bisa lewat `options.num_gpu = 0`, dan pastikan benar-benar nol dengan mengecek `/api/ps`). Ini mensimulasikan VM Azure yang tanpa GPU.

Catat waktu dan RAM terpakai. Ini angka yang menentukan ukuran VM.

**Langkah 4. Uji peran B (NLU).**

Panggil Ollama langsung, bukan lewat Hermes. Uji minimal 10 kalimat ketersediaan yang bervariasi, campur bahasa Indonesia informal, sebagian dengan tanggal relatif seperti "besok", sebagian menyebut rentang jam. Ukur benar atau salah dan kecepatannya, di GPU dan CPU.

Kalau ada, pakai juga contoh kalimat asli dari file `sijadwal-ai\Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx` sheet `Form1`, kolom yang berisi jawaban ketidakbisaan dosen. Itu jawaban dosen sungguhan, jauh lebih berharga daripada kalimat karangan.

**Langkah 5. Setup Azure dan verifikasi.**

Setelah tahu model mana yang menang dan berapa RAM nya, baru siapkan Azure:

1. Daftar atau masuk ke Azure for Students. Catat kredit yang tersisa.
2. Berdasarkan hasil Langkah 3, tentukan ukuran VM yang dibutuhkan. Ingat model 4B saja butuh sekitar 4 GB hanya untuk bobotnya, ditambah Postgres, API, dan sistem operasi.
3. Buat VM Ubuntu (bukan Windows), ukuran sesuai perhitungan.
4. Pasang Ollama, tarik model pemenang, jalankan ulang tugas A1 sampai A4 dan B1 **di VM itu**.
5. Catat kecepatan sebenarnya di Azure, lalu bandingkan dengan hasil CPU laptop.
6. Hitung perkiraan biaya per bulan dan berapa lama kredit bertahan.
7. **Matikan VM (deallocate) setelah selesai**, jangan dibiarkan menyala.

Kalau di tengah jalan ternyata ada kendala kuota atau langganan, laporkan apa adanya. Jangan memaksa sampai kredit habis.

### Kriteria penilaian, ditetapkan sebelum uji

Sebuah model dianggap **LAYAK PAKAI** kalau memenuhi semuanya:

- Tugas A1, A2, A4 berhasil **5 dari 5** kali. Ini pekerjaan mekanis, kalau tidak konsisten berarti tidak bisa dipercaya di produksi.
- Tugas A3 berhasil minimal 4 dari 5, dan **tidak pernah mengarang data**. Satu kali mengarang saja langsung gugur, karena pesan salah akan dikirim ke dosen sungguhan.
- Waktu balasan di CPU **di bawah 30 detik**. Di atas itu terasa seperti bot rusak.
- Muat di VM dengan RAM 8 GB bersama Postgres dan API.

Penilaian kecepatan: di bawah 10 detik **bagus**, 10 sampai 30 detik **bisa diterima**, di atas 30 detik **gagal**.

Jangan melunakkan kriteria ini di tengah jalan supaya ada model yang kelihatan lulus. Kalau semua model gagal, itu temuan yang saya butuhkan.

### Yang saya butuhkan di akhir

Tulis `uji-model\LAPORAN-AKHIR.md` dalam **bahasa Indonesia**, **tanpa tanda em-dash**, berisi:

1. **Rekomendasi**: model mana untuk Hermes, model mana untuk NLU, dan apakah keduanya bisa model yang sama.
2. **Tabel hasil per model**: keberhasilan per tugas, waktu di GPU, waktu di CPU, RAM dan VRAM terpakai.
3. **Kebutuhan konteks sebenarnya** dengan toolset minimal, dan berapa RAM yang dihemat dibanding 64K.
4. **Rekomendasi VM Azure**: ukuran, perkiraan biaya per bulan, berapa lama kredit bertahan, dan hasil uji sebenarnya di VM itu.
5. **Pola kegagalan** kalau ada: model mana gagal di mana, dan kenapa.
6. **Config Hermes yang disarankan**, siap disalin ke `config.yaml`, termasuk toolset minimal per jenis tugas.
7. **Apa yang tidak sempat diuji** dan kenapa.

Buat juga `uji-model\CATATAN-AZURE.md` berisi langkah setup yang benar-benar dijalankan, supaya bisa diulang oleh anggota tim lain dengan akun mereka sendiri.

Semua skrip uji simpan di folder yang sama supaya hasilnya bisa diulang. Kalau ada yang tidak jelas dari instruksi saya, tanya dulu sebelum mulai.

## SALIN SAMPAI DI SINI

---

## Catatan untuk Iqbal, jangan ikut disalin

Kenapa promptnya disusun begini:

**Uji lokal dulu, Azure belakangan.** Kalau Azure disetup duluan, kamu menebak ukuran mesin tanpa tahu model mana yang dipakai. Setelah Langkah 3 selesai, angka RAM nya sudah pasti, jadi ukuran VM tinggal dihitung, bukan ditebak.

**Tugas ujinya tugas asli, bukan karangan.** Uji sebelumnya menguji penjadwalan, dan itu benar untuk saat itu. Sekarang Hermes tidak menjadwalkan lagi, jadi mengujinya dengan tugas penjadwalan akan memberi jawaban yang salah. A1 sampai A4 adalah pekerjaan Hermes yang sesungguhnya.

**A4 itu uji kepatuhan, bukan uji kepintaran.** Model yang "sok pintar" mengurai sendiri jawaban dosen justru berbahaya, karena hasil uraiannya tidak lewat jalur yang terukur dan tidak dikonfirmasi ke dosen. Model yang lulus A4 adalah model yang tahu batasnya.

**Lima kali percobaan per tugas, bukan sekali.** Bot ini akan mengirim ratusan pesan ke dosen sungguhan. Model yang benar 4 dari 5 kali berarti satu dari lima pesan salah, dan itu tidak bisa diterima.

**Mengarang data langsung gugur.** Di uji sebelumnya, model mengarang NIM mahasiswa yang tidak ada. Kalau itu terjadi di produksi, dosen menerima jadwal palsu.

**Pengukuran konteks itu yang paling mungkin menghemat uang.** Catatan lama bilang Hermes butuh 64K, tapi itu diukur dengan 25 tool. Kalau dengan toolset minimal ternyata cukup 8K, kebutuhan RAM turun banyak dan VM Azure bisa jauh lebih kecil dan murah.

**Jangan lupa matikan VM.** Kredit 100 dolar habis dalam hitungan minggu kalau mesin dibiarkan menyala terus.

Setelah laporannya jadi, bawa ke chat utama. Saya masukkan ke `docs/ARCHITECTURE.md` bagian 9 (model dan perangkat keras) dan `docs/TECH_STACK.md`, plus catat sebagai entri changelog.
