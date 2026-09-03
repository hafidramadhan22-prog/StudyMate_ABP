# Audit dokumen /docs vs. hasil meeting Pak Rifki (22 Jul 2026)

> Dibuat dari transkrip **KP MEET-20260722** (1j26m) vs. isi folder `docs/` (ARCHITECTURE, SPEC, DEVELOPMENT_PLAN, USER_JOURNEY, TECH_STACK, DEMO_CASES, BASELINE_MANUAL, DOC_STANDARD, RAG_CORPUS_SOURCES).
>
> **Ini validasi bentuk TEKS dulu — sesuai perintah Pak Rifki ("validasi semua konsepnya, dalam bentuk teks dulu, jangan langsung perbaiki").** Belum ada file yang diedit. Setelah tim setuju, baru file MD-nya diubah (arsitektur → user journey → development plan), belum implementasi kode.

---

## Ringkasan eksekutif

Meeting 22 Jul membalik / mengubah **5 keputusan besar** yang saat ini masih tertulis sebaliknya di docs, memformalkan **2 perubahan alur**, memerintahkan **1 penghapusan** (demo), dan memunculkan beberapa item baru. Beberapa hal justru **sudah benar** di docs (jangan diulang). Yang paling berbahaya: 3 kontradiksi menyentuh artefak yang statusnya **LOCKED** (schema `models.py` + kontrak `/solve`, dikunci v2.4) sehingga perubahannya wajib lewat PR + rapat 3 hari, bukan diubah diam-diam.

Catatan penting: docs tidak seragam versinya. **SPEC & DEVELOPMENT_PLAN sudah di v2.8** (sudah menyerap wawancara Bu Mita 21 Jul), tetapi **ARCHITECTURE (v2.5), DEMO_CASES (v2.1), USER_JOURNEY (v2.1), TECH_STACK (v1.9)** ketinggalan — jadi sebagian "yang salah" bukan cuma karena meeting kemarin, tapi karena kaskade v2.8 belum turun ke dokumen lain.

---

## A. Kontradiksi kritis — docs bilang X, meeting bilang BUKAN X

### A1. Microsoft TIDAK bisa dikoneksikan → pindah ke Google (kalender + email)
- **Docs sekarang:** SPEC `FR-J8-11` = "**Microsoft Outlook = primary** — campus MS tenant; Google = secondary, first on the cut ladder". DEVELOPMENT_PLAN **v2.1 #5** = "**cut Google OAuth, ship Microsoft-only**… Microsoft not cuttable". Screen #2 = "Provider choice (Google/**Outlook**)". `calendar_accounts.provider enum(google, microsoft)`. Login web = Google/**MS** OAuth. DEMO §8 = "Hubungkan Google / **Outlook**".
- **Meeting:** Iqbal sudah cek ke Puti/IT — **Microsoft tidak bisa dikoneksikan** ("nanti kebaca semua seluruh email atau seluruh kalender" → diblok tenant). Maka pakai **Google Calendar**. ("kenapa Google calendar? Karena Microsoft-nya kita enggak mau dikonekan… saya udah ngobrol dengan Puti, enggak bisa katanya.")
- **Dampak:** membalik total keputusan kalender terbaru (v2.1). Google jadi primary/satu-satunya; Microsoft OAuth di-drop atau ditunda menunggu admin-consent yang faktanya tidak diberi IT.
- **File/FR terdampak:** SPEC FR-J8-11, §4 screen #2, §6; ARCHITECTURE §1 topologi + tabel `calendar_accounts.provider` + login; TECH_STACK; DEMO_CASES §8; DEVELOPMENT_PLAN (balik keputusan v2.1 #5, catat sebagai entri baru). **Menyentuh LOCKED** (`provider` enum di schema).

### A2. Format pertukaran data = Google Sheet (link berbagi), bukan upload Excel/CSV
- **Docs sekarang:** daftar mahasiswa = **coordinator CSV/XLSX upload** ke dashboard (FR-J3-03, screen #4, ARCHITECTURE §7#2, DEMO §4). Output notifikasi lewat email/ICS.
- **Meeting:** input **dan** output pakai **Google Sheet ber-link**. Bu Mita mengisi sheet lalu kirim link → agent/cloud yang bisa meng-edit sheet itu; semua orang bisa view/edit. Alasannya persis: Microsoft/Excel tidak bisa di-connect via API, sedangkan Google Sheet punya link yang bisa diedit agent. ("makanya jadi kita milihnya Google sheet… input-nya Excel… si bu Mita ngirim linknya… output-nya Google sheet.")
- **Dampak:** mekanisme input berubah dari "upload file ke dashboard" jadi "Google Sheet berbagi"; output balik ke Google Sheet yang sama, bukan (hanya) email/ICS. Dashboard koordinator bisa jadi berkurang perannya.
- **File/FR terdampak:** ARCHITECTURE §1 (input layer + jalur output), SPEC FR-J3-03 + screen #4, USER_JOURNEY J3, DEMO §4, RAG_CORPUS_SOURCES (sumber data), DEVELOPMENT_PLAN.

### A3. Notifikasi = undangan Google Calendar (langsung), bukan lampiran ICS yang harus di-klik
- **Docs sekarang:** `FR-J4-07` = "**email + ICS attachment**"; SPEC §6 item 9 = "**ICS accept/decline sufficient**"; ARCHITECTURE NOTIF box = "email + ICS"; DEMO §2/§3/§4 semua "Undangan kalender (**ICS**)"; USER_JOURNEY J3 mermaid = "**ICS** notifications".
- **Meeting:** Pak Rifki menemukan **ICS harus di-klik dulu** oleh dosen supaya masuk kalender. Beliau lebih mau **invitation** (seperti undangan meeting) yang langsung muncul di kalender + notifikasi — "lebih humanly". Boleh dua-duanya (email + invitation). **PERLU DIVERIFIKASI** — Rifki eksplisit: "tolong dicek, kata-kata saya jangan langsung dipercaya."
- **Dampak:** FR-J4-07 berubah dari "email + ICS" jadi "undangan Google Calendar (+ opsional email)". SPEC §6 item 9 dibuka lagi.
- **File/FR terdampak:** SPEC FR-J4-07 + §6 item 9 + §8 (PF-6.3); ARCHITECTURE NOTIF box + tabel SMTP; DEMO §2/§3/§4 (semua copy ICS); USER_JOURNEY J3/J4; DEVELOPMENT_PLAN M5. **Menyentuh LOCKED sebagian** (kontrak notifikasi). ⚠️ tandai "PENDING VERIFIKASI".

### A4. Model Hermes turun 8B → 4B (dengan tuning)
- **Docs sekarang:** Hermes = **qwen3:8b @64K** di laptop (M1–M4) → **gemma-31B-class ~24 GB** di Azure PAYG GPU VM (M5+). Seluruh budget RAM ARCHITECTURE §5 dibangun di atas ini.
- **Meeting:** 8B **kelamaan** (±45 detik – 2 menit per pesan). Rifki: **hapus 8B, ganti 4B**, ukuran ideal **3–4 billion**, pelajari **tuning LM/hyperparameter**, pakai thinking vs non-thinking sesuai kebutuhan. Iqbal menjelaskan pembagian sekarang: 4B untuk **NLU**, 8B untuk **Hermes/extraction messaging** — dan itu yang mau diturunkan ke 4B. ("8B-nya hapus aja dulu, ganti 4B… turun ke 4B, tapi tuning.")
- **Dampak:** kalau Hermes = 4B, rencana **GPU VM 24 GB / gemma-31B** (v2.5) kemungkinan besar **tidak perlu**.
- **File/FR terdampak:** ARCHITECTURE §1 (baris Ollama/Hermes) + §5 (RAM budget) + §7; TECH_STACK (AI + infra); DEVELOPMENT_PLAN v2.5 + M5; SPEC NFR-03 (angka latensi).

### A5. Infra = tiap anggota register Azure Ubuntu server, bukan satu GPU VM 24 GB
- **Docs sekarang:** M5+ = **satu Azure PAYG GPU VM (~24 GB), self-funded Iqbal** (v2.5, §0c#9/#10).
- **Meeting:** **semua anggota register Azure**, pakai **server Ubuntu** (bukan Windows), masing-masing punya server; nanti ditentukan **server mana** yang dipakai & **berapa** server yang dibutuhkan untuk deploy. ("yang Azure masing-masing tolong diregister… jangan pakai Windows, pakainya Ubuntu server… nanti kita tentukan server mana yang dipakai.")
- **Dampak:** model infra bergeser dari "satu VM GPU besar" ke "banyak Ubuntu server anggota". Digabung dengan A4 (model 4B) → GPU 24 GB tidak diperlukan.
- **File/FR terdampak:** DEVELOPMENT_PLAN §0c#9/#10 + v2.5 + §6 (M0/M5 actions); ARCHITECTURE §5; TECH_STACK infra; NFR-07 (portability).

---

## B. Perubahan alur / struktur

### B1. Arah alur penjadwalan dibalik: sistem mengusulkan dulu, dosen konfirmasi/sesuaikan
- **Meeting (alur baru, dikonfirmasi Ridwan → Rifki "Yes"):** Bu Mita input sheet → **Hermes menyusun usulan jadwal dulu** → kirim usulan ke tiap dosen via Telegram (sampai **3x**) → kalau **cocok = selesai**; kalau **tidak cocok** → kirim form gaya **crab.fit/Calendly** ("crewtify/creativy") untuk mengisi ketersediaan → **re-match**. Jadi bukan dosen kasih availability duluan, tapi **kita bikin jadwal duluan, dosen kasih tahu availability hanya kalau tidak match**.
- **Docs sekarang:** mesin negosiasinya sudah ada (FR-J8-13, FR-J4-05, batas 3 ronde, form crab.fit), TAPI journey **utama** J8 (USER_JOURNEY J8 langkah 1–6, DEMO §1) masih **dosen submit availability duluan**.
- **Dampak:** sebagian besar mekanisme sudah ada; yang perlu diubah adalah **framing alur utama**: usulkan-dulu, bukan availability-dulu.
- **File terdampak:** USER_JOURNEY J8/J3, ARCHITECTURE §2 & §4 (sequence), DEMO §1/§2, SPEC (urutan FR-J8 vs FR-J4/J3).

### B2. Dua skenario penentuan penguji (formalkan Skenario 1 & 2)
- **Skenario 1 (normal):** ketua KK **sudah** menyediakan calon penguji (ada di link/SKTA) → sistem tinggal **mencocokkan jadwal** calon penguji itu. (SPEC v2.8 FR-J3-01 sudah benar untuk ini.)
- **Skenario 2 (kontingensi):** ketua KK **tidak** menyediakan calon penguji, **ATAU** calon penguji **tidak available / diganti** oleh Bu Mita → **agent mencari penguji dari JUDUL TA** (baca dokumen, pahami konteks, rekomendasikan). Rifki: "si agent ini tetap harus ada, untuk nyariin menguji berdasarkan judul."
- **Kontradiksi:** SPEC **v2.8 men-drop `FR-J3-08` (embedding/topic matching) sebagai "redundant"** karena "KK head yang melakukan". Padahal meeting **menghidupkan lagi** kemampuan cari-penguji-dari-judul sebagai **kontingensi** (bukan bge-m3 pipeline, tapi agentic). → FR-J3-08 **jangan di-drop total**; reframe jadi jalur kontingensi berbasis agent.
- **File/FR terdampak:** SPEC FR-J3-01 (tambah Skenario 1/2) + FR-J3-08 (reframe, bukan drop) + §5 deviasi; ARCHITECTURE §4 (cabang pipeline); USER_JOURNEY J3; DEVELOPMENT_PLAN. **Menyentuh LOCKED** (kontrak `/solve` untuk kandidat penguji).

### B3. Google Form (manual) → Telegram bot (sistem) — sudah sejalan, tinggal ditegaskan
- Baseline manual Bu Mita = bagikan **Google Form** ke dosen (BASELINE_MANUAL §2 sudah benar). Sistem baru menggantinya dengan **Telegram bot**. Docs sudah Telegram-centris → cukup pastikan konsisten, bukan perubahan besar.

---

## C. Penghapusan — "demo"

### C1. Hapus semua yang berbau demo (bangun aplikasi asli langsung)
- **Meeting:** "Kita enggak usah ada demo lagi. Hapus aja segala sesuatu tentang demo." Alasannya cloud bisa build sistem asli dalam ±1–2 jam, jadi tak perlu demo.
- **Docs:** `DEMO_CASES.md` (satu file penuh) + rujukan "DEMO §X" bertebaran di SPEC, ARCHITECTURE, USER_JOURNEY, DEVELOPMENT_PLAN, dan indeks traceability. DOC_STANDARD mewajibkan DEMO_CASES sebagai tipe dokumen + rantai "DEMO story → FR → journey".
- **⚠️ Nuansa penting (jangan asal hapus):** DEMO_CASES juga menyimpan **copy verbatim pesan bot** (Indonesia + gloss EN). Ini justru **"corpus kata-kata"** yang di meeting Rifki bilang **penting dan harus ada yang menggarap** (lihat D2). Rekomendasi: **jangan buang copy-nya**; pindahkan ke dokumen baru mis. `BOT_COPY.md` / `MESSAGE_CORPUS.md`, lalu **hapus framing "demo/skenario demo" + semua rujukan "DEMO §X"**, dan sesuaikan DOC_STANDARD (rantai traceability tanpa DEMO). Kalau dihapus mentah, hilang materi wording yang masih dibutuhkan.
- **File terdampak:** DEMO_CASES (rename/rework), DOC_STANDARD (rule 1 & daftar dokumen), SPEC §7 traceability (kolom DEMO_CASES), ARCHITECTURE (rujukan DEMO), USER_JOURNEY (rujukan DEMO), DEVELOPMENT_PLAN.

---

## D. Item baru dari meeting (belum ada di docs)

- **D1. Notifikasi ringkasan (summary agent):** Rifki ingin agent yang **meringkas** notifikasi HP yang banyak. Kemungkinan future / out-of-scope KP — catat sebagai ide, jangan masuk MVP tanpa konfirmasi.
- **D2. Corpus/wording dua bahasa (ID + EN):** Florita usul copy bot bisa **dwi bahasa** (antisipasi profesor/mahasiswa asing). Masuk ke dokumen corpus pesan (lihat C1). Butuh satu orang PIC "corpus kata-kata".
- **D3. Timeline di Notion:** Rifki minta bikin **Notion** untuk timeline & siapa mengerjakan apa. Proses/manajemen, bukan spec.
- **D4. Tooling development:** pakai **Claude Code (cloud code)/Codex**, **Opus untuk plan/validasi MD**, **Sonnet untuk coding**, kerja lewat **Cowork (folder + project)**. Bisa dicatat di CLAUDE.md / DEVELOPMENT_PLAN §tooling.
- **D5. Aksi infra & agenda:** tiap anggota register **Azure Ubuntu server**; Rifki akan **presentasi ke Bappenas**; ada agenda **video kelas** (sertifikasi dosen) hari Kamis — administratif, catat di action items.

---

## E. Yang SUDAH benar di docs — jangan diulang/diributkan

- **Solver = CP-SAT deterministik.** Meeting mengonfirmasi persis ("solvernya mesin deterministic… pakai CP-SAT"). Docs (OR-Tools CP-SAT) ✅.
- **Penguji BUKAN di-match by KK; ketua KK merekomendasikan 1–5 kandidat, solver pilih 2.** SPEC v2.8 FR-J3-01 ✅.
- **Tidak ada kuota minimum; pemerataan atas beban gabungan (bimbingan + nguji).** SPEC v2.8 FR-J3-04 ✅.
- **2 pembimbing + 2 penguji; pembimbing ≠ penguji (mutlak); sesi 90 menit; semua prodi FIF satu run.** ✅.
- **Telegram sebagai antarmuka dosen; rule-based dulu → qwen3:4b NLU.** ✅.
- **MCP sebagai jalur tool Hermes** — meeting sebut "tipsnya pakai MCP", selaras catatan TECH_STACK ✅.

---

## F. Masalah lintas-dokumen (kaskade versi belum turun)

Bahkan sebelum meeting kemarin, dokumen non-SPEC masih menyimpan keputusan lama v2.8:
- ARCHITECTURE §4 kotak SOLVE masih tulis **"KK match (FR-J3-01)"** (harusnya sudah "pilih dari daftar kandidat" per v2.8).
- ARCHITECTURE topologi + NOTIF masih **"Email + ICS"**; USER_JOURNEY J3 mermaid masih **"ICS notifications"**.
- TECH_STACK masih di **v1.9**, belum menyebut koreksi v2.8 sama sekali, dan masih mencantumkan **Microsoft** + **email/ICS** + **gemma-31B**.
→ Sesuai DOC_STANDARD rule 6 ("entri changelog yang mengubah keputusan tapi tak meng-update semua dokumen yang menyatakan keputusan lama = tidak lengkap"), perbaikan meeting ini **harus sekaligus** menuntaskan kaskade v2.8 yang belum turun.

---

## G. Urutan & cara perbaikan (sesuai perintah Rifki)

1. **Sekarang:** validasi konsep bentuk teks (dokumen ini) — belum edit file. ✅
2. Setelah tim setuju: **ubah file MD**, urut **ARCHITECTURE → USER_JOURNEY → DEVELOPMENT_PLAN** (user journey mengikuti arsitektur; dev plan mengikuti keduanya). SPEC ikut karena FR berubah.
3. Pembaca/PIC per file (dari meeting): **Iqbal = arsitektur**, **Galuh = user journey**, dev plan = PIC ditunjuk. Tiap orang audit filenya, jangan malas baca.
4. Pakai **Opus untuk validasi/plan MD**, **Sonnet untuk coding**. Belum implementasi kode — **ubah MD dulu**.
5. Semua perubahan masuk **changelog DEVELOPMENT_PLAN** sebagai entri versi baru (mis. v2.9/v3.0) dengan alasan + daftar file tersentuh (DOC_STANDARD rule 2 & 6).
6. **3 perubahan menyentuh artefak LOCKED** (schema `provider` enum, kontrak `/solve` untuk kandidat penguji, jalur notifikasi) → wajib **PR + rapat 3 hari**, bukan diubah sepihak.
7. **Verifikasi dulu** klaim ICS→invitation sebelum ditulis final (Rifki minta dicek langsung).

---

## Lampiran — matriks file × perubahan

| File | A1 MS→Google | A2 Google Sheet | A3 ICS→invite | A4 8B→4B | A5 infra Ubuntu | B1 alur | B2 skenario 2 | C1 hapus demo | Kaskade v2.8 |
|---|---|---|---|---|---|---|---|---|---|
| ARCHITECTURE.md | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| SPEC.md | ● | ● | ● | ○(NFR-03) | ○ | ● | ● | ● | ● |
| DEVELOPMENT_PLAN.md | ● | ● | ● | ● | ● | ○ | ● | ● | ● |
| USER_JOURNEY.md | ○ | ● | ● | | | ● | ● | ● | ● |
| TECH_STACK.md | ● | ○ | ● | ● | ● | | ○ | | ● |
| DEMO_CASES.md | ● | ● | ● | | | ● | ○ | ●(rename) | ● |
| BASELINE_MANUAL.md | | ○ | | | | ○ | ○ | | — sudah OK |
| DOC_STANDARD.md | | | | | | | | ● | |
| RAG_CORPUS_SOURCES.md | | ● | | | | | ○ | | |

● = perubahan langsung · ○ = penyesuaian minor/rujukan · kosong = tak terdampak

**LOCKED (butuh PR + rapat 3 hari):** A1 (enum `provider`), A3 (kontrak notifikasi), B2 (kontrak `/solve` kandidat penguji).

---

# BAGIAN H — Validasi silang: wawancara Bu Mita (21 Jul) + Excel asli `2526-1 Proses Penjadwalan Sidang.xlsx`

> Ditambahkan setelah tim mengirim transkrip wawancara **Bu Hasmita (Mita)** — staff prodi yang menjadwalkan manual — beserta **file Excel kerja aslinya**. Wawancara ini adalah SUMBER di balik update v2.8 (jadi SPEC/DEVELOPMENT_PLAN/BASELINE sudah sebagian menyerapnya). Nilai tambah di sini: (a) memvalidasi temuan audit 22 Jul dengan realita proses manual, dan (b) **Excel asli mengunci detail data-model** yang selama ini hanya diperkirakan.

## H1. Yang DIVALIDASI (temuan audit makin kuat, ada bukti selnya)

- **Beban gabungan, BUKAN kuota minimum** (audit D4 / FR-J3-04) — terbukti di sheet **`Distribusi Dosen`** dengan kolom `Pemb`, `Penguji`, `Total`. Contoh nyata: **AJG = Pemb 10 / Penguji 1 / Total 11** (pembimbing berat → hampir tak menguji); FAZ = 6/2/8; ALH = 0/4/4. Persis "tersebar rata atas beban gabungan (bimbingan+nguji)". Tidak ada kolom kuota minimum di mana pun. ✅
- **Penguji dari daftar rekomendasi ketua KK, bukan match-by-KK** (audit B2 / FR-J3-01) — terbukti di sheet **`PENGUJI 2526-1`**: kolom `Calon Penguji 1..6` + dua kolom `Calon Dosen Penguji 2 dari KK lain`. Sistem tinggal pilih 2 sesuai availability; lintas-KK punya kolom khusus (biasanya mengisi PENG2). ✅
- **2 pembimbing + 2 penguji; P1 wajib, P2 opsional; pembimbing ≠ penguji = mutlak** — output `publish-s1if` = Pemb1/Pemb2/Penguji1/Penguji2; sheet kerja `Proses Penjadwalan` punya kolom cek **`PENGUJI=PEMB`** (formula deteksi pembimbing-jadi-penguji). ✅
- **Slot diskret = tanggal × sesi × ruang; 4 sesi PERSIS** — `publish-s1if` kolom `Waktu Sidang` hanya berisi 4 nilai: **08.00–09.30 (65×), 10.00–11.30 (63×), 13.00–14.30 (43×), 15.00–16.30 (24×)**; `Ruang Sidang` = **26 ruang TULT**. Mengunci tabel `sessions` + `rooms` di ARCHITECTURE §3. ✅
- **Deteksi bentrok = rumus Excel; nilai sistem = kecepatan, bukan mengurangi kesalahan** — sheet `Proses Penjadwalan` punya matriks dosen × tanggal untuk cek bentrok. Bu Mita: "bentrok jarang, karena sudah ada form kesediaan + rumus Excel". BASELINE_MANUAL benar. ✅
- **Baseline waktu** (±1 minggu penjadwalan + ±3 hari validasi, 1 staff part-time, 100–200 mhs/periode) ✅.
- **Struktural (rapim) = constraint waktu-terblokir hari Rabu, tentatif tiap semester, bukan dijadwalkan tim** ✅. Bu Mita malah usul struktural dibuat **dashboard slot-kosong** yang bisa di-*link* ke sidang (menangkap rapat prodi/unit lain yang belum tercakup) — sejalan dengan eskalasi J4 di DEV_PLAN v2.8-I: **J4 = free-slot dashboard atau meeting scheduler? masih abu-abu → wajib tanya Pak Rifki.**
- **Semua prodi satu run** — terbukti: master **`Dosen FIF25725` = 161 dosen dari 8 prodi** (S1 Informatika, S1 TI, S1 RPL, S1 Sains Data, S1 PJJ, S2/S3 Informatika, S2 Ilmu Forensik). Dosen dipakai lintas prodi → wajib dijadwalkan satu run agar tak bentrok. ✅
- **Skema tak beda dari sisi penjadwalan kecuali HMS** — `publish-s1if`: REGULER 119 / TERJADWAL 78; boleh di-exclude dari solver. ✅
- **Alur "usulkan dulu" + follow-up** (audit B1) — Bu Mita mengonfirmasi konsep: dosen blok jam via kalender → solver susun → konfirmasi; dan **wajib follow-up berkali-kali** karena dosen sering lupa mengisi kesediaan. ✅

## H2. KOREKSI / refinement dari Excel (yang harus diubah di docs)

- **Kandidat penguji: docs tulis "1–5" → seharusnya "sampai 6 + 2 kolom lintas-KK".** Sheet `PENGUJI 2526-1` menyediakan `Calon Penguji 1..6` PLUS 2 kolom `Calon Dosen Penguji 2 dari KK lain`. Realita terisi ~2–3 (CP1 385, CP2 451, CP3 69 dari 483 mhs), tapi **struktur kontrak `/solve` (`candidate_examiner_dosen_ids`) harus menampung hingga 6 + jalur lintas-KK khusus PENG2** — jangan di-hardcode 5. → SPEC FR-J3-01/03 ("1–5" → "hingga 6, + kandidat PENG2 lintas-KK") dan kontrak `/solve` (**LOCKED**).
- **Master dosen sebenarnya = `Dosen FIF25725` (161 dosen, ada kolom Prodi + JFA), berbeda dari `Data Sipprop.xlsx` (112 dosen)** yang dipakai docs sebagai sumber tunggal. File penjadwalan riil pakai master faculty-wide 161 dosen. → RAG_CORPUS_SOURCES + FR-J3-02 harus menyebut kedua file dan mana yang otoritatif untuk daftar dosen/KK (kemungkinan `Dosen FIF25725` untuk cakupan semua prodi).
- **Field JFA (Guru Besar / Lektor Kepala / Lektor / Asisten Ahli / NJAD) ADA di master dosen tapi TIDAK ada di skema `dosen` docs** (docs cuma kode/nama/kk/kontak/email). Belum terbukti jadi constraint penjadwalan (kolom kandidat penguji di sheet rekomendasi 100% berisi kode dosen spesifik, bukan pangkat), tapi aturan penguji riil sering melibatkan pangkat. → catat `dosen.jfa` sebagai kolom kandidat untuk jaga-jaga; konfirmasi ke Bu Mita apakah pangkat membatasi kelayakan penguji.
- **Contoh format OUTPUT (Google Sheet) sudah ada = sheet `publish-s1if`.** Kolom persis: `NIM · Nama · Judul · Pembimbing 1 · Pembimbing 2 · Penguji 1 · Penguji 2 · Tanggal Sidang · Waktu Sidang · Ruang Sidang · Skema`. → pakai ini sebagai skema output Google Sheet (audit A2); docs belum mencantumkan skema kolom output ini secara eksplisit.
- **Email/kontak dosen TIDAK ADA di file penjadwalan ini** (`Dosen FIF25725` hanya KODE/NAMA/PRODI/Pendidikan/KK/JFA). Menguatkan "email gap": sumber email dosen harus dari luar (OAuth login / import terpisah). Ini prasyarat audit A1 & A3 (undangan kalender butuh email dosen).

## H3. Item BARU dari wawancara Bu Mita (belum ada di docs)

- **Risiko adopsi / onboarding dosen (penting).** Dosen sering lupa/terlewat mengisi kesediaan → Bu Mita harus follow-up manual berkali-kali. Iqbal: sistem hanya bisa auto-remind **kalau dosen sudah pernah login & konek Telegram**; kalau belum pernah → mustahil dihubungi bot → **butuh sosialisasi dosen**. → tambahkan sebagai *risk* + *assumption* (README risks / NFR) dan jalur USER_JOURNEY "dosen belum pernah login".
- **Struktural sebagai dashboard slot-kosong lintas-unit** (usul Bu Mita) — value-add nyata, tapi definisi J4 masih menunggu Pak Rifki (pertegas eskalasi DEV_PLAN v2.8-I).
- **File yang masih dijanjikan Bu Mita:** panduan TA, proses bisnis, **proses penghitungan sidang** (Excel sudah dikirim; sisanya belum). Kejar untuk kelengkapan J3.

## H4. Kesimpulan Bagian H

Wawancara Bu Mita **tidak membalik satu pun** temuan audit 22 Jul — justru menguatkan semuanya, terutama **beban-gabungan (FR-J3-04)** dan **penguji-dari-rekomendasi (FR-J3-01)** yang kini ada bukti sel Excel-nya. Yang bertambah hanya **presisi data-model** (kandidat s.d. 6 + lintas-KK, JFA, master 161 dosen, skema output `publish-s1if`) dan satu **risiko adopsi dosen** yang harus masuk dokumen. Karena wawancara ini adalah sumber v2.8, sebagian besar sudah masuk SPEC/DEV_PLAN/BASELINE; pekerjaan tetap sama: **turunkan v2.8 + temuan Excel ini ke ARCHITECTURE / USER_JOURNEY / TECH_STACK** yang masih ketinggalan versi.
