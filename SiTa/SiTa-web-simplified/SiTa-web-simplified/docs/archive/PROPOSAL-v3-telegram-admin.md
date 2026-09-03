# SiTa v3 — Proposal Arah Baru (Admin-Centric, Telegram + Hermes)

> **STATUS: DRAFT untuk review Rifki. BELUM di-commit ke repo.**
> Menggantikan arah `docs/ARCHITECTURE.md` v2.5 (dosen-input → CP-SAT auto-solver)
> dengan model lebih simpel sesuai 5 requirement. Solver CP-SAT (J4) & KK-matching
> otomatis (J3) **di-drop / ditunda** — lihat §9 dampak scope KP.
>
> Keputusan yang sudah dikonfirmasi (23 Jul 2026):
> 1. Ganti ke model lebih simpel (manusia susun jadwal, bot urus koordinasi).
> 2. Output = **Google Sheets** (service account).
> 3. Invite = **akun Outlook Bu Mita di server** (via email + .ics).

---

## 1. Apa yang berubah dari repo sekarang

| Aspek | Repo v2.5 (sekarang) | v3 (proposal ini) |
|---|---|---|
| Model inti | Dosen input availability → pool → **CP-SAT auto-generate** jadwal | **Manusia (dosen+Bu Mita) susun jadwal**; bot koordinasi |
| Penyusun jadwal | Solver (J4) + matching KK (J3) | Bu Mita + dosen, kolaboratif via Telegram |
| Output terlihat | Dashboard React | **Google Sheet bersama** (Bu Mita kerja di sini) |
| Approval | Web dashboard koordinator (FR-J3-07) | **Via Telegram** (dosen ✅/❌ ke Bu Mita) |
| Invite kalender | OAuth per-dosen (terbentur admin-consent tenant) | **Akun server Bu Mita kirim .ics** (tanpa consent) |
| Query "sidang hari ini" | Tidak ada | **Ada** — `/hariini` untuk dosen |
| Orchestrator | Hermes Agent | **Hermes Agent** (tetap) |
| LLM | qwen3:4b NLU + Hermes backend | Sama, tapi porsi LLM lebih kecil (banyak command terstruktur) |
| CP-SAT solver | Inti J4 | **Dihapus/ditunda** (§9) |

**Kenapa model invite Anda lebih baik secara teknis:** spike tim (DEVELOPMENT_PLAN
v2.3, Check 5) menemukan tenant Microsoft Telkom **memblokir user-consent**
`Calendars.Read` — OAuth per-dosen mentok butuh admin IT. Model "satu akun Bu Mita
kirim .ics" **melewati blocker itu sepenuhnya**: dosen cuma menerima undangan email,
accept/decline di Outlook sendiri, nol consent.

---

## 2. Aktor & Role

| Role | Siapa | Bisa apa |
|---|---|---|
| `admin` | **Bu Mita** (+ Rifki sebagai supervisor) | CRUD jadwal, publish konfirmasi, finalize, kirim invite, lihat matriks approval |
| `dosen` | Dosen penguji/pembimbing | Konfirmasi/tolak/usul slot jadwal sendiri, query `/hariini`, set reminder |
| `server account` | Akun Bu Mita (M365/Outlook) + Google service account | Kirim .ics invite (Outlook) · tulis Google Sheet |

Registrasi sekali: dosen `/daftar KODE_DOSEN` → Bu Mita approve → mapping
`telegram_user_id ↔ dosen_id` (tabel `telegram_links` sudah ada di repo). Tanpa ini
bot menolak perintah.

---

## 3. Arsitektur

```mermaid
flowchart TD
  BuMita["Bu Mita (admin)<br/>SUSUN jadwal manual"] <-->|"CRUD, publish, finalize"| TG["Telegram"]
  Dosen["Dosen"] <-->|"Setuju / Bentrok / Usul slot, /hariini"| TG
  TG <--> HERMES

  subgraph SERVER["Server / Mesin Bu Mita (1 mesin)"]
    HERMES["Hermes Agent — orchestrator + gateway + cron<br/>skills: daftar dosen · publish + kumpulkan approval · query /hariini · kirim .ics · reminder"]
    OLLAMA["Ollama qwen3<br/>kalimat bebas (opsional)"]
    API["apps/api (FastAPI)<br/>sole DB writer · validasi bentrok · audit<br/>write-through Sheet · generate .ics"]
    DB[("PostgreSQL<br/>source of truth:<br/>jadwal + approval + audit")]
    OLLAMA -.-> HERMES
    HERMES -->|"thinness: keputusan & tulis lewat api"| API
    API --> DB
  end

  API -->|"gspread (service account)"| SHEET[("Google Sheet<br/>bersama Bu Mita")]
  API -->|"email + .ics via SMTP"| OUTLOOK["Outlook/M365 akun Bu Mita<br/>invite ke dosen"]

  NOTE["TIDAK ADA: solver CP-SAT · web dashboard · OAuth per-dosen"]
  style NOTE fill:#cccc,stroke:#999,stroke-dasharray:4
```

Yang **dipertahankan** dari repo: Hermes sebagai orchestrator/gateway, apps/api
sebagai sole DB writer + audit log, Postgres, aturan HITL, `telegram_links`.
Yang **dihapus**: apps/solver (CP-SAT), OAuth per-dosen, apps/web dashboard
(diganti Google Sheet), tabel-tabel solver (§7).

---

## 4. State Machine Jadwal (inti coding loop)

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> PROPOSED: Bu Mita publish
  PROPOSED --> APPROVED: semua dosen setuju
  PROPOSED --> NEEDS_REVISION: ada Bentrok / Usul slot
  NEEDS_REVISION --> DRAFT: Bu Mita revisi
  APPROVED --> FIXED: Bu Mita /finalize
  FIXED --> INVITED: per dosen setuju invite kalender
  INVITED --> [*]
```

- `PROPOSED`: bot blast ke tiap dosen terkait, inline button **✅ Setuju / ❌ Bentrok / 🔁 Usul slot lain**. Jawaban tercatat per dosen (+audit).
- `APPROVED`: semua dosen entry itu ✅ → bot notif Bu Mita otomatis (R5).
- `FIXED`: Bu Mita `/finalize` → row di Sheet ditandai FIX (warna + kolom status).
- `INVITED`: bot tanya tiap dosen "masukkan ke kalender? [Ya/Tidak]" → Ya → .ics dikirim dari akun Bu Mita (R3).

---

## 5. Coding Loop per Requirement

**R1 — Susun jadwal bersama → Google Sheet.**
Bu Mita: `/tambah` (form bertahap) atau paste tabel TSV → apps/api parse → validasi
bentrok (dosen & ruang, query DB) → simpan `DRAFT` → write-through ke Sheet.
Dosen boleh `/usul <id> <slot>` pada entry-nya; masuk antrian approval Bu Mita.
DB = source of truth; Sheet = mirror. Cron reconcile harian deteksi edit manual di
Sheet → lapor konflik ke Bu Mita (tidak silent overwrite).

**R2 — Konfirmasi H-x.**
`/publish <range>` oleh Bu Mita → set `PROPOSED` + blast konfirmasi. Hermes cron
kirim ulang ke yang belum jawab pada H-14/H-7/H-3/H-1 (configurable per Anda).

**R3 — Izin kalender + invite via Outlook Bu Mita.**
Saat `FIXED`, bot per dosen: "Jadwal X sudah fix. Masukkan ke kalender + invite ke
email kamu? [Ya/Tidak]". Ya → apps/api generate `.ics` (VEVENT + attendee dosen) →
kirim email dari akun Bu Mita → masuk Outlook dosen, accept/decline sendiri.
*Opsi upgrade:* Graph `createEvent` di akun Bu Mita (butuh app-registration 1 akun).

**R4 — Query & reminder dosen.**
`/hariini`, `/minggu`, `/jadwal <tgl>` → jawab dari DB (nama mhs, judul, ruang, jam,
peran dosen). `/ingatkan <id> 30m` → one-off Hermes cron job. Kalimat bebas
("sidang saya besok apa?") → qwen3 fallback (opsional, fase akhir).

**R5 — Approval rekap untuk Bu Mita.**
`/status <range>` → matriks entry × dosen (✅/❌/⏳). Saat satu entry lengkap ✅, bot
push notif otomatis ke Bu Mita. `/finalize <range>` kunci semua yang APPROVED → FIX
di Sheet.

---

## 6. Tech Stack

| Layer | Pilihan | Status vs repo |
|---|---|---|
| Orchestrator + Telegram | **Hermes Agent** (Nous Research), long-polling | Dipertahankan |
| Backend LLM Hermes | Ollama lokal (qwen3:8b dev / gemma-31B prod) | Dipertahankan |
| NLU (opsional) | qwen3:4b, rule-based first | Dipertahankan, porsi lebih kecil |
| API | Python 3.12 + FastAPI (sole DB writer) | Dipertahankan |
| Scheduler/cron | Hermes cron (reminder, blast) | Dipertahankan |
| DB | PostgreSQL + SQLAlchemy/Alembic | Dipertahankan (skema diciutkan, §7) |
| **Sheet** | **Google Sheets + gspread + service account** | **BARU** |
| **Invite** | **.ics via SMTP akun Bu Mita** (Graph opsional) | **BARU** (ganti OAuth per-dosen) |
| Deploy | Docker Compose | Dipertahankan |
| ~~Solver~~ | ~~OR-Tools CP-SAT~~ | **DIHAPUS** |
| ~~Web dashboard~~ | ~~React+Vite+TS~~ | **DIHAPUS** (diganti Sheet) |
| ~~OAuth per-dosen~~ | ~~Google/MS OAuth~~ | **DIHAPUS** |

---

## 7. Skema Data (ciutkan dari 20 → ~8 tabel)

**Dipakai (sudah ada di repo):** `dosen`, `telegram_links`, `telegram_link_requests`,
`app_users`, `audit_log`, `rooms`, `sessions`, `sidang_assignments` (disederhanakan).

**Baru / ubah:**
- `jadwal` — id · jenis(sidang/rapat/meet) · tanggal · sesi/jam · room_id · status(DRAFT..INVITED) · sheet_row · created/updated.
- `jadwal_dosen` — jadwal_id · dosen_id · peran(pembimbing/penguji/peserta) · approval(pending/setuju/bentrok/usul) · usul_slot · responded_at. *(Ini inti R5.)*
- `sheet_sync` — jadwal_id · sheet_range · last_pushed · last_hash (reconcile R1).
- `invites` — jadwal_id · dosen_id · ics_uid · sent_at · rsvp(none/accepted/declined).

**Dihapus:** `calendar_accounts`, `calendar_events` (OAuth per-dosen), `scheduling_requests`,
`slot_proposals`, `sidang_examiners` (jika matching manual), `topik_proposal`,
`sipprop_imports`, `dosen_preferensi` (kalau tanpa solver). *Simpan sebagai arsip
kalau J3/J4 mau dilanjutkan terpisah — lihat §9.*

---

## 8. Milestone (re-scope, 1–2 jam/hari)

| M | Deliverable | Estimasi |
|---|---|---|
| M0 | Bot skeleton + /daftar + role + skema DB baru (Alembic migrasi baru) | 1 minggu |
| M1 | R1: input jadwal + validasi bentrok + write Google Sheet + reconcile | 1–2 minggu |
| M2 | R2+R5: publish, blast konfirmasi inline-button, matriks status, finalize | 2 minggu |
| M3 | R3+R4: invite .ics dari akun Bu Mita, `/hariini`, `/ingatkan` | 1–2 minggu |
| M4 (ops.) | NLU kalimat bebas (qwen3), Graph invite single-account, analytics | stretch |

---

## 9. Dampak ke scope KP 3 kelompok — WAJIB Anda putuskan

Model ini menghapus inti kerja 2 kelompok. Ini keputusan Anda sebagai supervisor,
tapi saya angkat eksplisit:

- **J4 (Hafid, Arya) — CP-SAT solver:** hilang dari jalur utama. Opsi: (a) di-drop,
  (b) tetap sebagai modul opsional "usul slot otomatis" yang dipanggil bot saat
  Bu Mita minta saran, bukan auto-generate.
- **J3 (Fairuz, Galuh) — matching KK + load balancing:** di model manual, Bu Mita
  yang menentukan penguji. Opsi: (a) di-drop, (b) tetap sebagai **validator/warning**
  ("penguji beda KK dari topik" / "dosen A sudah 8 sidang") yang bot tampilkan saat
  input — bukan pengambil keputusan. **Saya sarankan (b)** — mempertahankan nilai
  akademik 2 kelompok tanpa mengubah model manusia-yang-memutuskan.
- **J8 (Iqbal, Ridwan, Fajri):** paling selaras — bot, Telegram, input layer. Scope
  bertambah (Sheet write, invite, query, approval) menggantikan OAuth per-dosen.

Kalau Anda pilih semua "di-drop", tim mengecil efektif jadi 1 kelompok kerja. Kalau
"validator/warning" (saran saya), ketiga kelompok tetap punya deliverable jelas.

---

## 10. Open Questions

1. **J3/J4 di-drop total atau jadi validator/warning?** (§9 — paling menentukan bentuk & pembagian kerja tim.)
2. Akun server Bu Mita: **1 akun Google** (service account untuk Sheet) + **akun M365 Bu Mita** (untuk kirim .ics) — konfirmasi dua akun ini tersedia?
3. Reminder R2 cadence Anda mau berapa? (default usul saya: H-14/7/3/1)
4. Semua dosen pakai Telegram? Kalau ada yang tidak → jalur email konfirmasi fallback (nice-to-have).
5. Repo: bikin branch baru `feature/v3-telegram-admin` + arsip docs lama ke `docs/archive/`, atau rewrite langsung di `develop`? (Saya sarankan branch baru + PR, sesuai governance repo Anda sendiri.)
6. Setelah proposal ini fix, saya baru sentuh file: perbaiki `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md` (changelog v3.0), `TECH_STACK.md`, `README.md`, skema `models.py`. Konfirmasi daftar ini.
```
