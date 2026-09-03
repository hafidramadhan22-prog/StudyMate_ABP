# Indeks dokumen SiTa

Seluruh dokumen proyek ada di folder ini. Tidak ada yang tercecer di root, dan tidak ada
yang di luar git.

**Mulai dari tabel di bawah, bukan dari daftar berkas.** Kolom kirinya pertanyaan yang
mungkin kamu punya; kolom kanannya berkas yang menjawabnya.

## Aku mau tahu...

| Pertanyaan | Baca |
|---|---|
| **Apa yang harus dikerjakan sekarang** | [LANGKAH-BERIKUTNYA.md](LANGKAH-BERIKUTNYA.md) bagian 1 |
| Aturan penjadwalan C1 sampai C18, dan pertanyaan yang masih terbuka | [alur-jadwal.md](alur-jadwal.md) |
| **Kenapa sesuatu jadi begini**, dan kapan diputuskan | [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md), entri terbaru di paling bawah |
| Sejauh mana proyek ini sudah jalan | [LAPORAN-PROGRES.md](LAPORAN-PROGRES.md) |
| Apa yang harus diuji, dan bagaimana melaporkannya | [DAFTAR-UJI.md](DAFTAR-UJI.md) |
| Cara menjalankan satu putaran uji dari awal sampai akhir | [JALAN-UJI.md](JALAN-UJI.md) |
| Apa yang ditunjukkan saat demo ke supervisor | [SKEMA-DEMO.md](SKEMA-DEMO.md) |
| Berapa biaya cloud-nya, dan dari mana angkanya | [RAB-GCP.md](RAB-GCP.md) |
| Cara memasang ulang dari nol di GCP | [DEPLOY-GCP.md](DEPLOY-GCP.md), [CEK-GCP.md](CEK-GCP.md) |
| Cara menyalakan dan mematikan yang sudah berjalan | [../README.md](../README.md) bagian **Menjalankan di GCP** |
| Website Hafid, kenapa belum tersambung, dan cara mencobanya di laptop | [WEB-TELEGRAM-SINKRON.md](WEB-TELEGRAM-SINKRON.md) |

## Untuk yang menulis kode

| Pertanyaan | Baca |
|---|---|
| Komponen apa saja, dan skema basis datanya | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Aturan solver dan kontraknya | [SCHEDULING_RULES.md](SCHEDULING_RULES.md) |
| Kebutuhan per tahap, dengan kriteria diterima | [SPEC.md](SPEC.md) |
| Berkas data mana yang menang kalau bertentangan | [DATA_SOURCES.md](DATA_SOURCES.md) |
| Kalimat persis yang dibaca dosen dan admin | [MESSAGE_CORPUS.md](MESSAGE_CORPUS.md) |
| Alat MCP bot admin, dan mana yang perlu konfirmasi | [TOOLS.md](TOOLS.md), **dibuat mesin, jangan disunting tangan** |
| Teknologi per lapisan, dan apa yang ditolak beserta alasannya | [TECH_STACK.md](TECH_STACK.md) |
| Angka model NLU, dan cara tiap angka diukur | [BAKEOFF-NLU.md](BAKEOFF-NLU.md) |
| Bentuk satu periode sidang yang sungguhan | [bentuk-periode-sidang.md](bentuk-periode-sidang.md) |
| Proses manual yang jadi pembanding keberhasilan | [BASELINE_MANUAL.md](BASELINE_MANUAL.md) |
| Aturan tentang dokumen itu sendiri | [DOC_STANDARD.md](DOC_STANDARD.md) |

## Tiga hal yang menghemat waktumu

**Kalau dua dokumen bertentangan, `alur-jadwal.md` menang** dan yang lain diperbaiki, tidak
pernah sebaliknya. Ia berbahasa Indonesia dan berubah paling cepat; berkas berhuruf besar
lainnya adalah turunannya dalam bahasa Inggris.

**Angka apa pun di sini datang dengan cara mengukurnya.** Kalau kamu menemukan angka tanpa
asal-usulnya, jangan dikutip. Beberapa angka proyek ini pernah terbukti salah justru karena
terdengar meyakinkan, dan yang terkenal ada di `DEVELOPMENT_PLAN.md` v4.39.

**`archive/` itu sejarah, bukan spesifikasi.** Isinya benar pada zamannya. Kalau kamu
mendapati dirimu mengutip berkas dari sana untuk membenarkan sebuah keputusan, berhenti.
