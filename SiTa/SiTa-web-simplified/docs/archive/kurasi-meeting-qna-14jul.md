# Kurasi Hasil Meeting Q&A — 14 Juli 2026 (±30 menit)

Pemetaan jawaban Pak Rifki terhadap agenda pertanyaan kita. Format: ✅ terjawab · ◐ terjawab sebagian · ❌ belum tersentuh.

---

## 1. Jawaban per pertanyaan agenda

### A. Produk & bentuk sistem
- **A1 — Satu sistem atau tiga?** ✅ **"Yes betul" — SATU sistem**, nama SIJADWAL-AI. Bentuknya: **ada web** (connect kalender + form availability) **+ Telegram bot**.
- **A2 — Repo/monorepo?** ◐ Tidak dijawab langsung. Yang ada: file .md ditaruh di **OneDrive** dan diminta **dirapikan (Galuh disebut namanya)**. Struktur repo GitHub belum diputuskan → tanya di grup.
- **A3 — Definisi berhasil?** ✅ Rifki menunjukkan **dokumen success criteria** resmi:
  1. Availability dosen tercapture otomatis (WA/Telegram/crabfit-style)
  2. Akurasi ekstraksi jadwal **≥90%** untuk pola pesan umum ("bisa Senin 10:00" → auto-plot)
  3. Rekomendasi slot sidang: **zero double booking**
  4. Matching penguji sesuai bidang, **tervalidasi data SiPProp**
  5. Seluruh komponen AI berjalan **on-premise**
  6. Waktu penjadwalan signifikan lebih cepat dari baseline manual
  → Ini jadi acuan evaluasi KP. Masukkan ke SPEC.md & proposal.
- **A4 — Integrasi sistem lama?** ❌ Tidak dibahas.

### B. Sumber data jadwal (perbedaan pendapat internal)
- **B1 — Sumber availability?** ✅ **TIGA jalur, semuanya benar**: (1) **Telegram bot** — dosen chat natural ("saya bisa Senin 10:00") → diekstrak → auto-plot; (2) **input manual web ala crabfit**; (3) **sinkron kalender** — dosen opt-in connect akun Google/Outlook via web. Jadi debat kemarin selesai: bukan either/or, ketiganya masuk. Catatan Rifki: "flownya sama kayak diagram yang saya kasih, **cuma ada Telegram bot**."
- **B2 — Urutan build?** ❌ Tidak eksplisit. Perlu diputuskan tim (lihat §4).
- **B3 — Akses tenant Microsoft?** ◐ Terjawab lewat desain: **dosen connect akunnya sendiri (opt-in OAuth per orang)** — tidak butuh admin consent tenant kampus. Detail scope tetap perlu diverifikasi saat implementasi.
- **B4 — Form crabfit tetap dibutuhkan?** ✅ Ya, salah satu dari tiga jalur resmi.

### C. Arsitektur & infrastruktur
- **C1 — Hermes?** ✅ Selesai: **TIDAK WAJIB untuk SIJADWAL-AI** (bahkan review AI di dokumennya bilang tidak perlu, dan Rifki setuju untuk project ini). Rifki tetap membangunnya **untuk kerjaan lain** — Hermes = agent pribadinya dengan skills (cron→Telegram, voice memo, Gmail report), biaya ~$32–37/bulan di VPS. Kesimpulan buat tim: **jangan alokasikan waktu KP untuk Hermes.**
- **C2 — Server/VM?** ✅ Server on-prem **belum dibeli** (~Rp 20–30 jt, disimpan di FIF nanti). Sementara: **pakai Azure for Students** yang belum kepakai (≈$100/tahun per akun) sebagai VPS untuk n8n self-hosted + dev. **Action: cek siapa di tim yang masih punya kredit Azure student.** Dev utama tetap di laptop masing-masing.
- **C3 — Tech stack ACC?** ◐ Implisit ACC: n8n self-hosted (gratis), **Qwen3 4B** ("menyesuaikan spek 16GB — kalau spek naik, model naik"), web + Telegram bot. Stack pelengkap (frontend, ORM, dll.) tidak dibahas → usulan kita tetap berlaku, ajukan di grup.
- **C4 — Akses SiPProp?** ✅ **Tidak perlu API** — "ngapain ngambil, kita sudah screenshot." Data topik per KK **sudah dilampirkan Rifki sebagai PDF di OneDrive**. Kelompok judul 3 tinggal olah PDF itu, tidak perlu login/scrape.
- **C5 — GitHub dirapikan?** ◐ Yang diminta dirapikan justru **folder OneDrive** (file .md dkk.). Standar "rapi" untuk GitHub belum didefinisikan.

### D. Interaksi dengan user
- **D1 — User pilot?** ◐ Sistem **untuk dosen saja** (bukan mahasiswa — dikonfirmasi di diskusi tim setelah Rifki off). Telegram bot memerankan "**penengah pengganti Bu Wita**" (staf penjadwalan). Pilot spesifik belum ditunjuk.
- **D2 — Interface per peran?** ✅ Dosen: Telegram bot + web (connect kalender / isi availability). Web juga tempat opt-in sinkronisasi.
- **D3 — Bentuk konfirmasi?** ◐ Pola yang dicontohkan: sistem **menawarkan 3 opsi waktu** → dosen pilih / kasih preferensi ("8:00–11:00 saya free") → sistem plot. Negosiasi via Telegram bot. Detail UI konfirmasi belum dibahas.
- **D4 — Channel chatbot?** ✅ **Telegram utama** (via BotFather — Rifki sudah pernah bikin). WhatsApp: **jalur unofficial/WA Web** (gratis, tanpa Business API) — **risiko nomor diblok**, "ada cara lain nanti." Rekomendasi tim: Telegram dulu, WA belakangan.
- **D5 — Bahasa interaksi?** ❌ Tidak dibahas (contoh-contoh Rifki berbahasa Indonesia — asumsikan Indonesia, konfirmasi di grup).

### E. Scope & prioritas
- **E1 — Briefing pra-meeting?** ❌ Tidak disebut sama sekali — DAN tidak ada di success criteria. Indikasi kuat: **bukan scope KP**. Konfirmasi singkat di grup sebelum resmi dicoret.
- **E2 — Kuota vs pemerataan beban?** ❌ Belum terjawab. Success criteria hanya menyebut zero double booking + matching tervalidasi.
- **E3 — Ruangan sidang ikut dijadwalkan?** ❌ Belum terjawab.

### F. Administrasi
- **F1 — Surat KP?** ❌ Tidak dibahas.
- **F2/F3 — Proposal & grant?** ✅ **PERUBAHAN PENTING**: proposal dana internal **dipecah 2–3 (per judul), BUKAN satu gabungan** — karena satu proposal hanya ~Rp 10–15 jt sedangkan server butuh ~Rp 20–30 jt. (Pertanyaan Fajri, dijawab "Betul".) Sistemnya tetap satu; **proposalnya yang dipecah untuk memaksimalkan dana.** Ini menimpa jawaban chat sebelumnya ("satu sistem satu proposal"). Proposal harus selesai dulu supaya server bisa dibeli.

---

## 2. Keputusan/perubahan yang menimpa kesepakatan sebelumnya

| Sebelumnya | Sekarang |
|---|---|
| 1 proposal gabungan untuk seluruh sistem | **2–3 proposal, dipecah per judul** (dana per proposal terbatas) |
| Judul 8 = OAuth connector saja (chatbot dicoret di DEVELOPMENT_PLAN) | **Telegram bot KEMBALI masuk scope** sebagai salah satu dari 3 jalur input + peran negosiator |
| "Hermes" bagian arsitektur | **Hermes resmi di luar scope KP** (project pribadi Rifki) |
| Dev menunggu VM/server | **Azure for Students** jadi lingkungan dev/hosting sementara |

## 3. Action items baru dari meeting

1. **Invite Pak Rifki via kalender Teams untuk meeting berikutnya** — dia minta eksplisit sebagai latihan profesional (pakai scheduling assistant, cari slot hijau). Dia ke Aceh besok; meeting ±30 menit, mungkin dari bandara.
2. **Cek kredit Azure for Students** semua anggota — siapa yang belum kepakai; itu jadi VPS n8n + dev server.
3. **Rapikan folder OneDrive** (file .md, PDF SiPProp, contoh proposal) — Galuh disebut namanya.
4. **Baca semua file .md dengan kritis** — pesan Rifki: "jangan langsung percaya... harus kritis" (mis. review AI-nya sendiri menolak Hermes dan dia setuju).
5. **Revisi strategi proposal**: susun 2–3 proposal per judul (bukan satu gabungan).
6. **Masukkan success criteria ke SPEC.md & proposal** sebagai indikator capaian.
7. **Jangan japri Pak Rifki** — semua pertanyaan di grup (japri sering tidak terbalas).
8. **Pikirkan portabilitas server** dari awal (Azure → on-prem harus gampang pindah) — dukung keputusan Docker Compose.
9. Rifki akan **share workflow prompting Cowork-nya via WA** — tunggu & pelajari.
10. **Kerja bareng fisik** dianjurkan ("yang penting kalian bertemu, kerja semua").

## 4. Masih terbuka — tanyakan di GRUP (bukan japri)

1. Urutan build tiga jalur input: mana duluan — Telegram bot, form crabfit, atau calendar sync? (B2)
2. Struktur repo GitHub: monorepo SIJADWAL-AI atau repo per komponen? (A2)
3. Beban penguji judul 3: kuota resmi per dosen atau pemerataan otomatis? (E2)
4. Ruangan sidang ikut dijadwalkan atau cukup waktu + penguji? (E3)
5. Fitur briefing pra-meeting resmi dicoret dari scope KP? (E1)
6. Bahasa interaksi bot: Indonesia saja? (D5)
7. Surat-surat KP: prosedur & deadline? (F1)
8. Deadline submit proposal dana internal batch terdekat? (F2)
