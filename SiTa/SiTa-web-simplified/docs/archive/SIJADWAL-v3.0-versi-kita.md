# SiTa v3.0 — Versi Kita (Solver tetap + Google Sheet + Propose-First)

> Ini penjelasan **v3.0 yang sudah masuk `sita/docs/`** (changelog DEVELOPMENT_PLAN v3.0), ditulis dalam format sederhana ala `PROPOSAL-v3-telegram-admin.md` supaya bisa disandingkan langsung.
>
> **Inti bedanya dengan proposal Pak Rifki:** kita **PERTAHANKAN solver CP-SAT** — komputer yang menyusun usulan jadwal dulu, dosen tinggal konfirmasi. Di proposal Pak Rifki, **manusia (Bu Mita + dosen) yang menyusun**, bot cuma koordinasi.

---

## 1. Apa yang berubah dari repo sebelumnya

| Aspek | Repo v2.x (lama) | v3.0 (versi kita) |
|---|---|---|
| Kalender dosen | OAuth baca kalender dosen | **Dibuang** (tenant MS blokir) → ketersediaan dari **Telegram + form** |
| Input/Output | Upload CSV ke dashboard | **Google Sheet** (Bu Mita kirim link; hasil ditulis balik ke sheet yang sama) |
| Notifikasi | Email + lampiran ICS | **Undangan Google Calendar** (nempel langsung di kalender dosen) |
| Alur | Dosen kasih availability dulu | **Sistem usulkan jadwal dulu** → dosen konfirmasi |
| Penyusun jadwal | Solver CP-SAT | **Solver CP-SAT (TETAP)** ← ini beda utama vs proposal Pak Rifki |
| Penguji | Match by KK | **Dari daftar calon ketua KK** (S1); kalau kosong → agent cari dari judul TA (S2) |
| Model Hermes | 8B / gemma-31B | **3–4B + tuning** (8B kelamaan) |
| Deploy | 1 GPU VM 24 GB | **Server Ubuntu tiap anggota** |

## 2. Aktor & role

| Role | Siapa | Bisa apa |
|---|---|---|
| **Admin (utama)** | **Bu Mita** | Kirim link Google Sheet, review usulan solver, approve, kirim undangan; ngobrol ke bot sebagai "Manager" (siapa belum dapat jadwal, siapa cocok) |
| Dosen | Penguji/pembimbing | Konfirmasi ✅ / tolak ❌ / usul slot 🔁 lewat Telegram; nanti terima undangan kalender |
| Mahasiswa | — | Penerima pasif (undangan kalender), tanpa akses sistem |

Registrasi sekali: dosen tautkan Telegram ↔ akun dosen lewat web (login Google), sekali seumur hidup.

## 3. Arsitektur — VERSI KITA (mermaid)

```mermaid
flowchart TD
  BuMita["Bu Mita (admin)"] -->|"kirim link Sheet"| SHEET[("Google Sheet<br/>mahasiswa + calon penguji")]
  Dosen["Dosen"] <-->|"konfirmasi Ya/Tidak/Usul"| TG["Telegram"]
  TG <--> HERMES
  SHEET <-->|"baca / tulis balik"| HERMES["Hermes Agent<br/>orchestrator + gateway + cron"]
  OLLAMA["Ollama qwen3 3-4B<br/>ngobrol saja, BUKAN mikir jadwal"] -.-> HERMES
  HERMES -->|"thinness: semua keputusan lewat api"| API["apps/api (FastAPI)<br/>penulis DB tunggal + validasi + audit"]
  API --> DB[("PostgreSQL<br/>sumber kebenaran")]
  API ==>|"★ SUSUN jadwal otomatis"| SOLVER["apps/solver — CP-SAT<br/>0 bentrok + beban rata"]
  SOLVER ==> API
  FORM["Form crab.fit<br/>fallback kalau tak match"] --> API
  API -->|"undangan"| GCAL["Google Calendar<br/>undangan ke dosen + mahasiswa"]

  style SOLVER fill:#fde,stroke:#c39,stroke-width:3px
```

★ (kotak merah muda) = **komponen yang di proposal Pak Rifki DIHAPUS, di versi kita DIPERTAHANKAN** — komputer yang menyusun jadwal otomatis.
Yang dipertahankan dari repo: Hermes orchestrator, apps/api sole DB writer + audit, Postgres, HITL, `telegram_links`. Deploy: laptop (M1–M4) → server Ubuntu.

## 3b. State Machine Jadwal — VERSI KITA (mermaid)

Alur satu jadwal sidang, dari mulai sampai undangan terkirim. Formatnya sama dengan §4 proposal Pak Rifki biar gampang dibandingkan — bedanya: versi kita ada state **DISOLVE** (komputer menyusun otomatis) + jalur negosiasi/relaksasi.

```mermaid
stateDiagram-v2
  [*] --> DIIMPOR: Bu Mita kirim link Google Sheet
  DIIMPOR --> DISOLVE: apps/api bangun payload (mahasiswa + calon penguji + ketersediaan)
  DISOLVE --> DIUSULKAN: solver CP-SAT susun usulan (0 bentrok, beban rata)
  DISOLVE --> INFEASIBLE: tak ada solusi
  INFEASIBLE --> DISOLVE: relaksasi 1 langkah (R1..R4) / override koordinator
  DIUSULKAN --> DISOLVE: dosen tolak / usul slot (re-solve, ronde maks 3)
  DIUSULKAN --> CRABFIT: 3 ronde gagal
  CRABFIT --> DISOLVE: dosen isi ketersediaan di form -> re-solve
  DIUSULKAN --> DISETUJUI: semua dosen setuju
  DISETUJUI --> DIAPPROVE: Bu Mita review + approve
  DIAPPROVE --> DIUNDANG: jadwal ditulis ke Google Sheet + undangan Google Calendar
  DIUNDANG --> [*]
```

**Cara baca:**
- **DIIMPOR → DISOLVE:** Bu Mita cukup kirim link; komputer yang menyusun (beda dari Pak Rifki, di mana Bu Mita menyusun manual).
- **DISOLVE → DIUSULKAN:** solver keluarkan usulan tanpa bentrok, lalu bot tawarkan ke dosen.
- **Loop negosiasi:** dosen tolak/usul → solver hitung ulang (maks 3 ronde); mentok → kirim form crab.fit → hitung ulang lagi.
- **INFEASIBLE:** kalau benar-benar tak ada slot, sistem tawarkan relaksasi satu-satu (perluas rentang, dst) atau override koordinator.
- **DIAPPROVE → DIUNDANG:** setelah Bu Mita setuju, jadwal ditulis balik ke Sheet + undangan Google Calendar terkirim.

**Beda inti dengan state machine Pak Rifki (§4 proposalnya):** di sana tidak ada state **DISOLVE** — Bu Mita yang menyusun (DRAFT → PROPOSED), bot mengumpulkan approval. Di sini komputer yang menyusun (DIIMPOR → DISOLVE → DIUSULKAN), dengan loop negosiasi + relaksasi otomatis.

## 4. Alur inti (propose-first) — flowchart

```mermaid
flowchart TD
  A["Bu Mita kirim link Google Sheet<br/>(mahasiswa + judul + pembimbing + calon penguji)"] --> B["Solver CP-SAT MENYUSUN usulan jadwal<br/>0 bentrok, beban rata ← komputer yang kerja"]
  B --> C["Bot usulkan slot ke tiap dosen via Telegram"]
  C --> D{"Dosen cocok?"}
  D -->|"Ya"| F["Bu Mita review + approve"]
  D -->|"Tidak (ronde maks 3)"| E["Kirim form crab.fit<br/>dosen isi ketersediaan"]
  E --> B
  F --> G["Jadwal ditulis BALIK ke Google Sheet yang sama"]
  G --> H["Undangan Google Calendar<br/>ke semua dosen + mahasiswa"]
  H --> I([Selesai])

  style B fill:#cccc,stroke:#c39,stroke-width:2px
```

Bedanya dengan proposal Pak Rifki: di sana **tidak ada kotak "Solver menyusun"** (yang kusorot merah muda) — Bu Mita yang menyusun manual, bot mengumpulkan approval. Di sini komputer yang bikin usulan awal, lalu dosen tinggal konfirmasi.

## 5. Cara kerja per fitur

- **Susun jadwal:** Bu Mita kirim link Sheet → apps/api baca → solver susun usulan (0 bentrok per dosen & per ruang, pemerataan beban bimbingan+nguji) → tulis ke Sheet.
- **Penguji (S1):** ambil 2 dari daftar calon ketua KK (s/d 6 kandidat + kolom lintas-KK) yang cocok jadwalnya + bukan pembimbing sendiri.
- **Penguji (S2, kontingensi):** kalau daftar calon kosong/habis → agent baca judul TA + konteks, usulkan penguji, Bu Mita approve.
- **Konfirmasi dosen:** bot kirim usulan slot; dosen tekan ✅/❌/🔁 di Telegram; ≤3 ronde; kalau tetap gagal → crab.fit.
- **Notifikasi:** setelah approve → undangan Google Calendar (dari akun khusus) langsung nempel di kalender dosen.
- **Ketersediaan dosen:** hanya dari Telegram + form (baca kalender dosen dibuang, tenant MS blokir).

## 6. Tech stack

| Layer | Pilihan | Status |
|---|---|---|
| Orchestrator + Telegram | Hermes Agent (long-polling) | Dipertahankan |
| LLM | qwen3:4b NLU + Hermes 3–4B (tuning) | Dipertahankan, model diciutkan |
| API | Python + FastAPI (sole DB writer) | Dipertahankan |
| **Solver** | **OR-Tools CP-SAT** | **DIPERTAHANKAN** ← beda utama |
| DB | PostgreSQL + SQLAlchemy/Alembic (20 tabel) | Dipertahankan |
| Sheet | Google Sheets API (service account) | BARU (v3.0) |
| Undangan | Google Calendar invitation | BARU (v3.0, ganti email+ICS) |
| Web | React (form crab.fit + view approval tipis) | Diciutkan (dashboard → Sheet) |
| Deploy | Docker Compose · server Ubuntu | Dipertahankan |
| ~~OAuth baca kalender dosen~~ | ~~Google/MS~~ | **DIHAPUS** (tenant blokir) |

## 7. Skema data
Tetap **20 tabel** (skema M0 yang sudah LOCKED). `calendar_accounts`/`calendar_events` jadi dormant (baca kalender dibuang). Solver dipertahankan, jadi tabel `sidang_assignments`, `sidang_examiners`, `sessions`, `rooms`, `dosen_preferensi` tetap terpakai.
*(Proposal Pak Rifki menciutkan ke ~8 tabel karena membuang solver.)*

## 8. Dampak ke 3 kelompok
- **J8 (Iqbal, Ridwan, Fajri):** input layer, Telegram, Sheet I/O, undangan — bertambah scope (Sheet write, invite) ganti OAuth.
- **J4 (Hafid, Arya):** solver CP-SAT **tetap inti** — kerja mereka utuh. *(Di proposal Pak Rifki, ini yang hilang.)*
- **J3 (Fairuz, Galuh):** aturan sidang (penguji dari daftar calon, pemerataan beban, ruangan, min-gap) **tetap** sebagai constraint solver.

---

## Ringkasan beda vs proposal Pak Rifki

| | Versi kita (v3.0 docs) | Proposal Pak Rifki |
|---|---|---|
| Penyusun jadwal | **Solver CP-SAT (komputer)** | **Manusia** (Bu Mita + dosen) |
| Peran bot | Usulkan jadwal + koordinasi | Koordinasi saja |
| J4 (solver) | Inti, utuh | Dihapus/ditunda |
| J3 (aturan) | Constraint solver | Validator/warning |
| Skema DB | 20 tabel | ~8 tabel |
| Kesederhanaan | Lebih kompleks (tapi "otomatis") | Lebih simpel (tapi manual) |
| Undangan | Google Calendar (akun Gmail khusus) | .ics dari akun Outlook Bu Mita |
| Risiko utama | Solver susah + performa skala besar | Kehilangan "otomatis" yang Pak Rifki mau |

**Keputusan inti yang harus diputuskan Pak Rifki:** komputer yang menyusun (versi kita) vs manusia yang menyusun (proposal beliau). Saran jalan tengah: **solver jadi fitur "usulkan jadwal" opsional** — Bu Mita menyusun manual (simpel), tapi bisa minta bot auto-usul kalau mau (biar J4 tetap punya kerja + opsi otomatis tetap ada).
