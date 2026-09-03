# ARCHITECTURE

> Status: current as of DEVELOPMENT_PLAN **v4.0** (27 July 2026). This describes the admin-centric Telegram system decided at the 23 July offline meeting. Everything before v4.0 is archived in `docs/archive/v3-pra-pivot/` and does not apply.
>
> Human-facing source of truth: `docs/alur-jadwal.md` (Indonesian). This file is its technical derivative. If they disagree, `alur-jadwal.md` wins.
>
> Purpose of this file: how the system is built. Why we decided things lives in DEVELOPMENT_PLAN. Scheduling rules live in SCHEDULING_RULES. Data problems live in DATA_SOURCES.

---

## 1. What the system does, in one paragraph

The scheduling admin (Bu Mita) sends her data to a Telegram bot. The bot asks every lecturer when they cannot attend, chases the ones who do not reply, then a CP-SAT solver builds a full sidang schedule that satisfies every hard rule. The schedule is written back into the admin's own Google Sheet for approval. Once approved, the bot sends each lecturer their personal schedule with Accept and Dispute buttons. Accept produces a calendar invite by email. Dispute triggers a re-solve for the affected entries only. When everything is settled, the admin exports the schedule in SIPETA format.

The system never decides on a human's behalf. The admin approves before anything reaches a lecturer, and lecturers confirm their own slots.

---

## 2. Component map

| Component | Technology | Owns | Explicitly does NOT own |
|---|---|---|---|
| **Bot** | Hermes Agent, Telegram long polling | Conversation, onboarding, blast, reminders, buttons, cron, relaying results | Scheduling decisions, clash checking, writing to DB directly |
| **API** | Python FastAPI | Sole database writer, validation, audit log, Sheets read and write, .ics and calendar invites, SIPETA export | Deciding a schedule |
| **Solver** | Python, OR-Tools CP-SAT | Building the schedule, proving infeasibility | Anything stateful, any I/O, talking to users |
| **NLU** | Rule-based first, qwen3:4b via Ollama as fallback | Turning free-text lecturer replies into structured availability | Any decision beyond extraction |
| **Database** | PostgreSQL | Source of truth for schedule state, responses, audit | Being the admin's working surface |
| **Google Sheet** | Google Sheets API, service account | The admin's working surface, mirrors the schedule | Being the source of truth |

### The single most important boundary

**LLMs never decide a schedule, and never verify one.** This is not a stylistic preference, it is the result of the TANYA-1 measurement (see DEVELOPMENT_PLAN v4.0). Hermes scheduled 1 student correctly out of 120; CP-SAT scheduled 120 out of 120 in 2 seconds. More importantly, when told exactly which rules it broke, the LLM never converged to a correct answer across any configuration.

What LLMs are used for here is the thing they are actually good at: reading a sentence like "Senin sampai Kamis saya tidak bisa, Jumat hanya pagi" and turning it into structured data, with a human confirming the result.

### Hermes thinness rule

Hermes skills contain routing and message shaping only. No parsing, no validation, no business rules, no state beyond the current turn. Every decision it relays comes from an API response, and everything it forwards gets validated again by the API. Conversation state lives in the database, not in Hermes memory.

There is now measured evidence for keeping Hermes thin. During TANYA-1, with 25 tools registered, Hermes ignored the task entirely: one attempt created a Hello World `main.py`, another replied with a directory listing. Cutting the toolset to one (`-t file`) made it produce JSON immediately, with no prompt change. **Register the minimum number of tools per skill.**

---

## 3. Topology

```mermaid
flowchart TD
    ADMIN["Admin (Bu Mita)"] -->|"data + link sheet"| TG
    DOSEN["Lecturers"] <-->|"availability, Accept/Dispute"| TG
    TG["Telegram"] <--> HERMES

    subgraph LOCAL["One machine (dev laptop, later an Ubuntu server)"]
        HERMES["Hermes Agent<br/>gateway, blast, reminders, cron"]
        NLU["NLU<br/>rules first, qwen3:4b fallback"]
        API["API (FastAPI)<br/>sole DB writer, validation, audit"]
        SOLVER["Solver (CP-SAT)<br/>builds the schedule"]
        DB[("SQLite today, PostgreSQL on GCP<br/>source of truth")]
        HERMES -->|"every decision goes through the API"| API
        NLU --> API
        API --> DB
        API -->|"solve request"| SOLVER
        SOLVER -->|"schedule or infeasible"| API
    end

    API <-->|"read input, write schedule"| SHEET[("Google Sheet<br/>admin surface")]
    API -->|"calendar invite"| MAIL["Email to lecturers"]
    API -->|"export"| SIPETA["SIPETA file (xlsx or csv)"]
```

Everything runs on one machine, and there is no web application and no per-lecturer OAuth.

> **Corrected 10 August 2026.** This paragraph used to end "and no cloud LLM". That is no
> longer true and has not been since early August: both bots reach OpenRouter, and the
> outbound list is Google Sheets API, outgoing mail, Telegram, **and OpenRouter**. Only
> the sentence goes: no name, no code, no NIM, and `NLU_OFFLINE=1` stops it entirely.
> Principle 1 is knowingly violated and awaiting a written decision; see CLAUDE.md.
>
> The scheduling itself never leaves the machine. CP-SAT is a local, deterministic tool
> and the model is never asked to place anyone.

---

## 4. Data flow through the seven stages

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    actor D as Lecturer
    participant H as Hermes
    participant API as API
    participant S as Solver
    participant DB as PostgreSQL
    participant SH as Google Sheet

    A->>H: sheet link + files + date range
    H->>API: import request
    API->>API: validate (reject bad rows, report to admin)
    API->>DB: store students, lecturers, rooms, candidates
    API-->>H: summary (counts, warnings)
    H-->>A: "N students, M lecturers, K rooms, X rows rejected"

    H->>D: availability question (blast)
    D-->>H: free text reply
    H->>API: raw text
    API->>API: NLU, rules first, LLM only on miss
    API-->>H: parsed slots for confirmation
    H-->>D: "Confirm, you cannot attend ... (Yes/Edit)"
    D-->>H: Yes
    H->>API: confirmed
    API->>DB: store unavailability + audit
    Note over H,D: cron re-asks non-responders

    A->>H: "schedule it"
    H->>API: solve request
    API->>S: full payload (stateless)
    S-->>API: schedule, or INFEASIBLE + reason
    API->>DB: store as DRAFT
    API->>SH: write schedule + workload sheet
    API-->>H: done
    H-->>A: "schedule ready, please review"

    A->>H: approve (or edit by chat / in the sheet)
    H->>API: approve
    API->>DB: status APPROVED
    API-->>H: per-lecturer schedules
    H->>D: schedule + [Accept] [Dispute]
    D-->>H: Accept
    H->>API: accepted
    API->>MAIL: calendar invite
    Note over D: Dispute path re-solves affected entries only
```

---

## 5. Database schema

The 20-table schema from M0 was built for a different product and is unlocked as of v4.0. This is the replacement. It is smaller because the system is smaller.

Design rules: the API is the only writer, every state change is audited, and the Google Sheet is a mirror rather than a second source of truth.

### Reference data (imported, rarely changes)

- **`dosen`**: `kode` varchar(3) PK, `nama` text, `email` text, `hp` text, `kk` text, `prodi` text NULL, `jfa` text NULL, `status_kepegawaian` text NULL, `aktif` bool, `updated_at`.
  `jfa` is nullable **on purpose**: 74 of 242 lecturer codes have no rank in any source file. A null here means rule C3 cannot be evaluated for this lecturer, and the API must surface that to the admin rather than guess. Source and conflicts are documented in DATA_SOURCES.

- **`ruang`**: `nama` text PK, `aktif` bool. Deduplicate on import: the source sheet has 26 rows but 25 distinct rooms.

- **`sesi`**: `nomor` smallint PK (1 to 4), `mulai` time, `selesai` time.
  Seeded 1 = 08:00-09:30, 2 = 10:00-11:30, 3 = 13:00-14:30, 4 = 15:00-16:30. Session 3 was disputed between the meeting notes and the source file (TANYA-7); settled 31 July in favour of the file, 13.00-14.30. Keep it in a table so changing it is a data edit, not a code edit.

### Per-period data (one row set per sidang period)

- **`periode`**: `id` PK, `nama` text, `tanggal_mulai` date, `tanggal_selesai` date, `sheet_id` text, `status` enum(`impor`, `kumpul_ketersediaan`, `dijadwalkan`, `disetujui`, `final`), `created_at`.

- **`mahasiswa`**: `id` PK, `periode_id` FK, `nim` text, `nama` text, `judul` text, `kk` text, `prodi` text, `skema` text NULL, `pemb1` FK to dosen, `pemb2` FK to dosen NULL, `status_khusus` text NULL, `layak_dijadwalkan` bool, `alasan_tidak_layak` text NULL, UNIQUE(`periode_id`, `nim`).
  `status_khusus` holds values like `pengganti sidang` that currently pollute the candidate columns in the CITI sheet. Extracting them here is what stops the parser from reading them as lecturer codes. `layak_dijadwalkan` false plus a reason is how validation rejects a row without silently dropping it.

- **`calon_penguji`**: `mahasiswa_id` FK, `dosen_kode` FK, `urutan` smallint, `dari_kk_lain` bool, PK(`mahasiswa_id`, `dosen_kode`).
  A table, not columns, because the source has up to 6 candidate columns plus 2 cross-KK columns, and that count will keep changing. `dari_kk_lain` matters because cross-KK candidates usually fill the P2 slot.

- **`ketersediaan`**: `id` PK, `periode_id` FK, `dosen_kode` FK, `tanggal` date, `sesi` smallint NULL, `bisa` bool, `sumber` enum(`telegram`, `manual`), `pesan_asli` text, `dikonfirmasi_at` timestamptz NULL, `created_at`.
  `sesi` null means the whole day. `pesan_asli` keeps the lecturer's original sentence so a wrong parse can be traced and corrected. Nothing counts until `dikonfirmasi_at` is set, which is the human-in-the-loop rule made physical.

- **`blast`**: `id` PK, `periode_id` FK, `jenis` enum(`ketersediaan`, `jadwal`, `reminder`), `dosen_kode` FK, `dikirim_at`, `dibalas_at` NULL, `isi` text.
  This is what makes reminders possible: anyone with `dibalas_at` null after N days gets chased.

### Schedule and responses

- **`jadwal`**: `id` PK, `periode_id` FK, `mahasiswa_id` FK, `tanggal` date, `sesi` smallint, `ruang` FK, `penguji1` FK to dosen, `penguji2` FK to dosen, `status` enum(`draft`, `menunggu_approval`, `diblast`, `diterima`, `dispute`, `final`), `versi` int, `sheet_row` int NULL, `created_at`, `updated_at`.
  `versi` increments on every re-solve so dispute history is not lost. A slot is the triple (`tanggal`, `sesi`, `ruang`).

- **`respons_jadwal`**: `id` PK, `jadwal_id` FK, `dosen_kode` FK, `peran` enum(`pemb1`, `pemb2`, `penguji1`, `penguji2`), `respons` enum(`menunggu`, `terima`, `dispute`), `alasan` text NULL, `responded_at` NULL.
  This is the Accept and Dispute matrix. It answers the admin's real question, which is "who has not replied yet".

- **`undangan`**: `id` PK, `jadwal_id` FK, `dosen_kode` FK, `email` text, `ics_uid` text, `dikirim_at`, `status` enum(`terkirim`, `gagal`).

- **`audit_log`**: `id` PK, `at` timestamptz, `aktor` text, `aksi` text, `entitas` text, `entitas_id` text, `detail` jsonb.
  Written on every state change. This is what lets the admin ask "who changed this and when" six weeks later.

### Added after this section was first written (10 August 2026)

Five tables exist in `models.py` that this document never listed. Recorded here so the
count agrees with the code: 17 tables, not 12.

- **`verifikasi`**: `telegram_id` PK, `dosen_kode`, `otp`, `dikirim_ke`, `percobaan`, `lewat_admin` bool, `created_at`.
  Lecturer onboarding (section 7). `lewat_admin` records that the OTP went via the admin rather than by email, which happens only when a lecturer has no email on file: SMTP itself is configured.

- **`permintaan`**: `id` PK, `periode_id` FK, `dosen_kode` FK, `jenis` enum(`tunggu_loa`, `plot_khusus`), `teks_asli` text, `nim` text NULL, `tanggal` date NULL, `catatan` text NULL, `status` enum.
  The two form questions besides availability. **Stored verbatim first, parsed second**: a sentence we cannot parse is still a fact the admin must act on. A row with both `nim` and `tanggal`, and status other than `ditolak`, becomes a hard C16 pin, which is why `permintaan_dosen(tolak_nomor=…)` exists, so the admin can take one back out.

- **`sesi_dosen`**: `dosen_kode` PK, `mode` text NULL, `updated_at`.
  One line of conversation state for the lecturer bot: which question the lecturer is currently answering. Deliberately a table and not memory, because the bot restarts.

- **`riwayat`**: `id` PK, `sumber` text, `nim` text, `kk`, `pemb1`, `pemb2`, `penguji1`, `penguji2`, `tanggal` NULL, unique(`sumber`, `nim`).
  Past plotting, the input rules C2 and C6 both needed and neither had. **Not tied to `periode_id`**: history outlives the periods in this database. Measured 10 August and worth knowing before relying on it, history frequency does not predict the actual examiner any better than chance, so it is evidence of scheduling habit, not of expertise.

- **`topik_dosen`**: `dosen_kode` PK, `kk`, `topik` text, `deskripsi` NULL.
  Lecturer topics from `Data Sipprop.xlsx`, 110 of 183 official lecturers. **Deliberately connected to nothing.** Automatic topic matching was ruled out of scope on 10 August; the table is filled so the data is not lost. Read LANGKAH-BERIKUTNYA Tahap 3b before wiring it to anything.

### Modules this document never mentioned (added 10 August 2026)

Seven modules carried no documentation trace anywhere. Each holds an invariant a
maintainer would otherwise have to rediscover from a bug.

| Module | What it holds |
|---|---|
| `status_jadwal.py` | **The single authority on a sitting's status.** Two invariants, both found by audit: a dispute survives while ANY lecturer still objects, and `final` is never demoted by a lecturer's answer. Three call sites used to decide this separately and all three were wrong the same way |
| `sinkron.py` | Drift detection between sheet and database, by fingerprinting the source tabs at import time. This is what makes "the admin's hand edits are read back" actually verifiable |
| `jelaskan.py` | Answers "why" as a **query**, never as inference. Exists because the admin bot once invented a reason for "why did the blast cover 11 of 13 lecturers" |
| `sheet_format.py` | The only place holding the real sheet's tab names and column headers. Tabs are found by **prefix**, because the term suffix changes every semester |
| `teks.py` | One rule: a shortened list always states how much it omitted. That omission is what let the bot fabricate an explanation once |
| `kalender.py` | Hand-written `.ics`. CRLF and 75-octet folding because Outlook is strict; **UID stable per sitting** so a correction moves the event instead of adding a second one; `SEQUENCE` = `jadwal.versi`, so any code that moves a sitting MUST raise `versi` or the calendar silently ignores the update |
| `mcp_server.py` | The entire admin tool surface. Catalogue in `TOOLS.md`, generated |

### What happened to the old tables

`calendar_accounts`, `calendar_events`, `dosen_preferensi`, `scheduling_requests`, `slot_proposals`, `sidang_examiners`, `topik_proposal`, `sipprop_imports`, `app_users`, `magic_link_tokens`, `telegram_link_requests`, `bookings`, `booking_participants` are all dropped. They belonged to the OAuth and web-dashboard product. `telegram_links` survives in simplified form as part of onboarding (see section 7).

---

## 6. Solver interface

The solver is a pure function. Same input plus same seed gives the same output, always. It never touches the database, never calls a network, and never knows a lecturer's name.

**Input:** period dates, session list, room list, lecturers (code, rank, unavailability), students (NIM, supervisors, candidate examiners), configuration (minimum rank for P1, whether P2 must attend, weights for soft rules).

**Output, one of two shapes.** Either a schedule, one entry per student, each with date, session, room, examiner 1 and examiner 2, plus a workload summary. Or an infeasibility report naming which constraint group caused it, because "cannot schedule" without a reason is useless to the admin.

Infeasibility handling deserves emphasis. During testing, one single bad row (a student whose two supervisors are the same person) made the entire instance unsolvable, and the solver reported INFEASIBLE in 0.6 seconds without saying which row. That is technically correct and practically useless. Validation must catch such rows first, and when the solver still returns infeasible, the API must narrow it down before telling the admin.

Full rule list, encoding, and the exact JSON shape: SCHEDULING_RULES.

---

## 7. Lecturer onboarding

Telegram bots cannot message someone first. That fact shapes this whole flow, and the team decision (v4.0) is to use a normal bot rather than a userbot, so the constraint stands.

1. Lecturer opens the bot and presses Start.
2. Lecturer sends their lecturer code, for example `ABK`.
3. The API matches the code against `dosen` and links `telegram_user_id` to `kode`. One active link per lecturer and per Telegram account.
4. From then on the bot can message that lecturer whenever needed.

**Lecturers who never press Start are unreachable by the bot, permanently.** This is not a bug to engineer around, it is a property of the platform. The system handles it by keeping a "not yet linked" list for the admin, and by letting the bot draft the WhatsApp or email text the admin sends manually. The lecturer phone numbers needed for that are already in `Dosen FIF 2025.xlsx`.

This makes socialisation a real project dependency, not a nice-to-have. It belongs in the launch plan.

---

## 8. Google Sheet integration

The sheet is the admin's surface, the database is the truth. The API writes data cells only, never formulas, so the admin's existing conflict-detection formulas and conditional formatting keep working on their own.

Two rules that prevent the classic two-source mess:

**The API writes, the admin edits, and edits are read back as proposals.** When the admin edits the sheet directly, a reconciliation pass detects the difference and reports it rather than silently overwriting either side. The admin confirms which version wins.

**Write to the admin's existing template, never restructure it.** Column layout comes from the real `publish-s1if` sheet: NIM, Nama, Judul, Pembimbing 1, Pembimbing 2, Penguji 1, Penguji 2, Tanggal Sidang, Waktu Sidang, Ruang Sidang, Skema. A second sheet carries the workload distribution (supervising count, examining count, total per lecturer), which the meeting explicitly asked for.

---

## 9. Models and hardware

| Purpose | Model | Where |
|---|---|---|
| NLU, reading availability replies | qwen3:4b via Ollama, rule-based tried first | Dev laptop |
| Hermes reasoning and tool calling | qwen3 3B to 4B class | Dev laptop, later an Ubuntu server |

The current Hermes configuration (`qwen3-8b-64k`, context 65536) does not fit in 8 GB of VRAM. It spills to CPU and timed out at 30 minutes on a task the 4B model finished in 96 seconds. **This must be reduced before any Telegram work**, because it affects how fast the bot replies to lecturers, not just scheduling.

Model names live in `.env` only. No cloud LLM, ever, for lecturer or schedule data.

---

## 10. Work tracks and interfaces

Four tracks work in parallel. The interfaces below are what let them do so without waiting on each other, so they are agreed first and changed only by explicit decision.

| Track | People | Owns | Interface it must respect |
|---|---|---|---|
| Solver | Hafid, Arya | CP-SAT model, infeasibility reporting, soft-rule optimisation | Solver input and output JSON (SCHEDULING_RULES) |
| Rules and data | Fairuz, Galuh | Rules C1 to C15, input validation, master data reconciliation, SIPETA export | Database schema (section 5), rule definitions |
| Bot and Telegram | Iqbal, Ridwan | Hermes skills, onboarding, blast, reminders, buttons, admin commands | API endpoints, thinness rule |
| Language and messages | Fajri, with Bu Florita | NLU extraction, message corpus | Parsed availability shape, MESSAGE_CORPUS |

---

## 11. Non-functional targets

| Target | Value | Why |
|---|---|---|
| Solver time, 273 students | Under 60 seconds | Already measured at 11.5 s, so there is headroom |
| Hard rule violations | Exactly zero | Success criterion 3; enforced by the solver and re-checked by validation |
| Bot reply time to a lecturer | Seconds, not minutes | Requires the model downsizing in section 9 |
| Availability parsing accuracy | 90 percent or better on common phrasings | Success criterion 2; measured by the existing eval harness |
| Data safety | No lecturer or student data to any cloud LLM | Principle 1; local Ollama only |
| Auditability | Every state change recorded with actor and time | The admin must be able to reconstruct what happened |

---

## 12. What this replaces

For anyone returning to this project later, these were real parts of the plan until 23 July 2026 and are now gone: React web dashboard, crab.fit availability form as the primary path, per-lecturer calendar OAuth, reading lecturer calendars for availability, the 24 GB GPU VM, and structural meeting scheduling. The archived documents in `docs/archive/v3-pra-pivot/` describe that system. They are kept for history and should not be used as a specification.
