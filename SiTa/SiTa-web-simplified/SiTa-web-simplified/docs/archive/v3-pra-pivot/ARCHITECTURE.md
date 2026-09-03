# ARCHITECTURE.md — SIJADWAL-AI

> Status: DRAFT (through DEVELOPMENT_PLAN v3.0 — see its changelog for version history) — "How it's built" — diagrams & schemas. Decision reasoning lives in DEVELOPMENT_PLAN.

> **⚠️ v3.0 pivot (Pak Rifki 22 Jul) — parts of this file below still show the pre-v3.0 design; the decisions that override them:**
> - **Microsoft OUT → Google only** (MS tenant blocks the connection). Dosen calendars can't be read → availability = **Telegram + form only**; Google Calendar used only to **send invitations**.
> - **I/O = Google Sheet** (read Bu Mita's sheet, write the schedule back into it — output schema = `publish-s1if` columns), not upload-to-dashboard + email/ICS. DB + solver stay internal (guarantee zero-bentrok); the Sheet is Bu Mita's surface.
> - **Notification = Google Calendar invitation** (⚠️ pending verify vs ICS).
> - **Flow reversal:** system proposes a schedule FIRST → dosen confirm via Telegram (≤3 rounds) → no match → crab.fit form.
> - **Examiner S1/S2:** S1 = pick 2 from the KK-head candidate list; S2 (contingency) = agent finds an examiner from the TA judul.
> - **Hermes model 8B → 3–4B + tuning**; deploy on member **Azure Ubuntu servers** (no 24 GB GPU VM).

## 1. Topology
```mermaid
flowchart LR
  subgraph Input["Judul 8 — input layer"]
    TG[Telegram bot]
    FORM[crab.fit-style web form]
    SHEET[Google Sheet\nBu Mita I/O · v3.0]
  end
  HERMES[Hermes Agent — orchestrator\nlocal Ollama · qwen3 3-4B · member Ubuntu servers]
  API[apps/api — FastAPI\nNLU extraction, availability, Sheet sync]
  POOL[(PostgreSQL\navailability pool)]
  SOLVER[apps/solver — CP-SAT\nJudul 4, extended by Judul 3]
  SIPPROP[(SiPProp import\nData Sipprop / Dosen FIF25725 → DB)]
  NOTIF[Google Calendar invitations\ndedicated email · v3.0]

  TG --> HERMES --> API --> POOL
  FORM --> API
  SHEET <--> HERMES
  HERMES --> SOLVER
  POOL --> SOLVER --> NOTIF
  SIPPROP --> SOLVER
```

Hermes Agent (v1.5) is the orchestrator + Telegram gateway: it routes messages, runs cron, reads/writes **Bu Mita's Google Sheet** (v3.0), and **calls** `apps/api` (extraction) and `apps/solver` (CP-SAT) as tools — it never schedules itself (principle #3). Backend = local Ollama, **qwen3 3–4B + tuning (v3.0 — 8B was too slow)**, on the dev laptop (M1–M4) then **member Azure Ubuntu servers** for deploy (no 24 GB GPU VM). The deterministic stack (api, solver, web, Postgres) is unchanged — it guarantees zero double booking; the Google Sheet is only the I/O surface for Bu Mita.

**Hermes thinness rule (v1.8):** Hermes skills contain routing and message-shaping only — no parsing, no validation, no business rules, no state beyond the current turn. Every decision it relays comes from an apps/api response, and everything it forwards is validated again by apps/api. Conversation state lives in the DB (`scheduling_requests`, `slot_proposals`), never in Hermes memory. If a skill needs an if-statement about domain data, that if-statement moves into apps/api.

**Cross-app ownership (v1.8):** every app has ONE owning group (`apps/api` = J8, `apps/solver` = J4, `apps/web` = J8). Code for another group's FR inside an app lives in a dedicated module written by the FR's group (`apps/api/app/modules/sipprop_import/` — J3 · `apps/api/app/modules/aggregation/` and `.../notify/` — J4 · `apps/web/src/pages/coordinator/` — J3 · `apps/solver/app/constraints/j3/` — J3); such PRs need one approval from the app-owning group AND one from the FR-owning group. Shared files (`models.py`, router registration, compose files) change only via the app owner. Full rule in CLAUDE.md.

Component ↔ FR map (every component names the FRs it serves; FR definitions in SPEC §2):

| Component | Home | Serves | Notes |
|---|---|---|---|
| Telegram gateway (Hermes Agent built-in) | Hermes Agent | FR-J8-01..09, FR-J8-13 | Hermes owns the Telegram surface (v1.5); polling in dev (no public HTTPS on laptops), webhook in staging/prod |
| Web app (React + Vite + TS + Tailwind) | `apps/web` | FR-J8-02 (linking page), FR-J8-10 (crab.fit availability form — the no-match fallback), FR-J3-07 (review/approval) — screens in SPEC §4 | Web login = **Google** OAuth (v3.0 — MS dropped) + campus-email magic link fallback. Note (v3.0): the coordinator "dashboard" is largely replaced by the **Google Sheet** surface; FR-J8-11 calendar-connect is dropped (can't read dosen MS calendars) |
| API service (FastAPI) | `apps/api` | FR-P-01/03/04/05, **FR-P-07 (role checks — v1.8)**, FR-J8-01..10, FR-J4-02 (aggregation), FR-J4-07 (**Google Calendar invite send** — v3.0), FR-J3-02 (SiPProp import), **Google Sheet read/write (v3.0)** | **Sole DB writer** (design rule): Hermes and web call API endpoints, never raw SQL, so validation + audit stay single-pathed; Alembic migrations live here |
| Eval harness | `apps/api/eval` | FR-J8-07, NFR-05 | n=61 eval set (mixed ID/EN); regression gate for any prompt/model change |
| Solver service (FastAPI + OR-Tools CP-SAT) | `apps/solver` | FR-J4-01/03/04/05/06/08, FR-J3-01/03/04/05/06/09/10 | **Stateless**: full input arrives in the request payload; never touches the DB (FR-J4-03). FR-J3-09 (preference) = soft term; FR-J3-10 (min-gap) = constraint param in the payload |
| **Hermes Agent — orchestrator** (replaces n8n, v1.5) | skills/config in `workflows/`; dev laptop (M1–M4) → member Azure Ubuntu servers (v3.0) | FR-P-06 (handoff), FR-J8-08 (forwarding), FR-J8-13 (negotiation relay), reminder cron (FR-J3-11), Telegram gateway, **Google Sheet read/write (v3.0)** | Self-hosted agent runtime; **local Ollama backend, qwen3 3–4B + tuning** (never cloud Sonnet — FR-P-02); calls api/solver as tools, never schedules (principle #3) |
| PostgreSQL | Docker volume | FR-P-01 + all tables (§3) | Single instance; nightly `pg_dump` (NFR-08) |
| Ollama — **qwen3:4b (NLU)** + Hermes tool-calling model **qwen3 3–4B + tuning** (v3.0 — 8B dropped, too slow) | Dev laptop (M1–M4) → member Azure Ubuntu servers (deploy) | FR-P-02 (on-premise), FR-J8-06/07, invoked via FR-P-03 | Model names only in `.env` (`OLLAMA_MODEL`, `HERMES_MODEL`); hermes3 removed (v1.3); RAM in §5. The 24 GB GPU VM / gemma-31B plan (v2.5) is dropped (v3.0) |
| **Google Calendar invitation sender** (v3.0 — replaces email+ICS) | via `apps/api` | FR-J4-07, FR-J3-11 (reminders) | A **dedicated Google account** ("Penjadwalan Sidang", held by Bu Mita) sends calendar invitations to dosen (works cross-platform to their Outlook). ⚠️ verify invitation-vs-ICS before finalizing (§7) |

## 2. Sequence — chat → availability (J8 section)
```mermaid
sequenceDiagram
  autonumber
  actor D as Dosen (Telegram)
  participant TG as Telegram Bot API
  participant N as Hermes Agent
  participant API as apps/api
  participant LLM as Ollama (model from .env)
  participant DB as PostgreSQL

  D->>TG: "Saya bisa Senin jam 10 sampai 12"
  TG->>N: Telegram Trigger (polling in dev)
  N->>API: POST /nlu/inbound (telegram_user_id, text)
  API->>DB: resolve identity via telegram_links (FR-J8-02)
  alt not linked
    API-->>N: link_required
    N->>TG: polite link-first message + web deep link (copy in MESSAGE_CORPUS)
  else linked
    API->>API: rule-based parse + intent first (FR-J8-06, FR-J8-03)
    opt rule miss - ambiguous tail only
      API->>LLM: extraction + intent prompt (FR-P-03 max 2 JSON retries then polite retry reply - NFR-06)
      LLM-->>API: intent + multi-slot JSON
    end
    API->>API: relative dates → absolute, Asia/Jakarta (FR-J8-04, deterministic code)
    alt intent = AMBIGU
      N->>TG: inline-keyboard clarification, never guess (FR-J8-05)
    else intent = INFO_KETERSEDIAAN
      N->>TG: HITL confirmation "Benar? (Ya/Ubah)" (FR-J8-09, FR-P-04)
      D->>TG: "Ya"
      TG->>N: callback
      N->>API: confirmed
      API->>DB: INSERT availability (source=telegram) + audit_log (FR-P-01, FR-P-05)
      N->>TG: saved-confirmation reply (copy in MESSAGE_CORPUS §1)
    end
  end
```

MEET_SPESIFIK / SIDANG_TA follow the same steps 1–10, then — after the same HITL confirmation — the request is **forwarded** to the §4 pipeline (FR-J8-08: the bot never computes schedules). NON_JADWAL gets a polite deflection and writes nothing (FR-J8-03).

**API contracts are code, not prose (v1.8).** All request/response models are Pydantic v2 models in `packages/shared/schemas/` (J4 owns solver payloads, J8 owns api payloads; changes via PR + 3-day meeting, like the DB schema). `apps/web` consumes TypeScript types generated from the FastAPI OpenAPI export — TS types are generated, never hand-written. **Error format (all services):** HTTP status + body `{"error": {"code": "<UPPER_SNAKE>", "message": "<human ID>", "detail": {}}}`; codes enumerated in `packages/shared/schemas/errors.py`. The M0 exit gate includes a committed v0 of the `/solve` request/response schema with one worked example fixture (structural + sidang), signed off by all 3 groups.

## 3. Database schema (draft — jointly owned, lock in the joint schema session)
Initial tables (from DEVELOPMENT_PLAN v1.0 §3): dosen · topik_proposal · calendar_accounts · calendar_events · availability · scheduling_requests · sidang_assignments · audit_log · telegram_links (proposed: one-time telegram_user_id ↔ dosen_id linking). Column-level draft below; **Alembic migrations live in `apps/api`**; tables marked *(proposed)* are additions for the joint schema session to ratify.

- **`dosen`** — `id` PK · `kode` varchar(3) UNIQUE NOT NULL · `nama` text NOT NULL · `kk` text CHECK IN (CITI, DSIS, SEAL) (only 3 KK in the data — v1.4) · `prodi` text NULL (**v3.0** — the real master `Dosen FIF25725` has 161 dosen across 8 prodi; faculty-wide) · `jfa` text NULL (**v3.0** — academic rank Guru Besar/Lektor Kepala/Lektor/Asisten Ahli/NJAD; candidate column, confirm with Bu Mita if rank limits examiner eligibility) · `kontak` text NULL (WhatsApp/email as given in SiPProp — v1.4) · `email` text NULL (**v1.9/v2.1** — acquisition chain: (a) parsed from `kontak` at import (10/112 today), (b) optional lecturer-contact CSV/XLSX import, (c) **auto-filled from the verified OAuth campus email at FR-J8-02 login/linking**; still-missing → import-validation "fill manually"; admin-editable; notification recipient for FR-J4-07/J3-11) · `created_at`/`updated_at`. Written by the SiPProp xlsx import (FR-J3-02); read by everything.
- **`topik_proposal`** — `id` PK · `dosen_id` FK→dosen · `topik` text · `deskripsi` text · `kk` text · `import_id` FK→sipprop_imports · `source_row` int (SiPProp row — traceability for FR-J3-01). Written by the xlsx import; read by the solver-payload builder. **No `jumlah_bimbingan`** — SiPProp has no PBB1 column (v1.4); supervision/examiner load is derived from assignments (FR-J3-04).
- **`telegram_links`** — `telegram_user_id` bigint PK (one link max — FR-J8-02) · `dosen_id` FK UNIQUE · `linked_via` enum(oauth, magic_link) (SPEC §6 OQ#1) · `linked_at` · `revoked_at` NULL (unlink = revoke, keeps audit trail).
- **`calendar_accounts`** *(v3.0 — reading dosen calendars is DROPPED; MS tenant blocks it, dosen are on MS. Availability now = Telegram + form only. This table + `calendar_events` are dormant; keep for a possible Google-only reader later.)* — `id` PK · `dosen_id` FK · `provider` enum(**google** — microsoft dropped v3.0; **LOCKED enum change → PR + 3-day meeting**) · `access_token_enc` bytea (Fernet) · `refresh_token_enc` bytea · `scope` text · `connected_at` · `last_sync_at` · `sync_status` enum(ok, error, expired). (Was FR-J8-11.)
- **`calendar_events`** — `id` PK · `account_id` FK · `provider_event_id` text · `starts_at`/`ends_at` timestamptz · `busy_status` enum(busy, free, tentative) · `title_enc` bytea NULL (**Fernet-encrypted** — titles ARE read for classification but never displayed by default; §0c#2 resolved v1.6, NFR-02) · `jenis` enum(penelitian, kampus, abdimas, lainnya) NULL (FR-J8-12 event classification — **active** v1.6) · `synced_at` · UNIQUE(account_id, provider_event_id). Title display, if ever enabled, is gated by role-based visibility (Bu Florita — §0c#2). On account disconnect: rows + derived `availability` deleted; `audit_log` keeps only the fact of sync (MESSAGE_CORPUS §8 decision).
- **`availability`** — `id` PK · `dosen_id` FK · `starts_at`/`ends_at` timestamptz · `kind` enum(available, busy, **override_available**) — override_available = explicit lecturer override that beats calendar busy (SPEC §6 OQ#3 decision) · `source` enum(telegram, form, calendar) (FR-P-01) · `source_ref` text (message id / event id / form submission id) · `created_at` · `revoked_at` NULL. Overlaps allowed in-table; the aggregation step resolves them busy-wins (FR-J4-02).
- **`dosen_preferensi`** *(proposed)* — `id` PK · `dosen_id` FK→dosen · `tanggal` date NULL (NULL = general; set = per-date) · `bagian_hari` enum(pagi, siang, sore) NULL · `room_id` FK→rooms NULL (chat-stated room preference — **post-MVP**, add when the override is built) · `created_at`. **One table for all soft dosen preferences** (time-of-day FR-J3-09, room FR-J3-06); each row sets one. Captured from the form or chat (Hermes → apps/api), read by the solver-payload builder as a soft objective term — never a hard constraint (never overrides FR-J4-01).
- **`scheduling_requests`** — `id` PK · `jenis` enum(rapat_struktural, meet_spesifik, sidang_window) · `requested_by` FK→app_users · `constraint_json` jsonb (duration, participants, window, recurrence — FR-J4-08 — per-round preferences, and for sidang: the coordinator-supplied student list via CSV upload or form — §7#2 decision) · `window_start`/`window_end` date · `status` enum(pending, solving, proposed, negotiating, awaiting_approval, approved, booked, infeasible, cancelled, error) · `retry_count` int DEFAULT 0 · `last_error` text NULL (status-in-DB handoff — FR-P-06) · timestamps.
- **`slot_proposals`** *(proposed)* — `id` PK · `request_id` FK · `round` int (bound default 3 — SPEC §6 OQ#4) · `options` jsonb (ranked + score breakdown — FR-J4-04) · `feedback` jsonb (choice or free-text preference relayed by the bot — FR-J8-13/FR-J4-05) · `created_at`.
- **`sidang_assignments`** — `id` PK · `request_id` FK · `nim` text · `nama_mahasiswa` text · `email_mahasiswa` text NULL (**v1.9**: from the student-list upload's required `email` column — username-based, NOT NIM-derivable; ICS/reminder recipient) · `judul` text · `skema` enum(reguler, terjadwal, terjadwal_khusus) (v1.4) · `prodi` text (S1 Teknologi Informasi, S1 RPL — v1.4) · `topik_proposal_id` FK (SiPProp traceability — FR-J3-01) · `pembimbing1_dosen_id` FK NOT NULL · `pembimbing2_dosen_id` FK NULL (P1/P2 — v1.4; drive the supervisor ≠ examiner check, FR-J3-05) · examiners PENG1/PENG2 in **`sidang_examiners`** (join table — §7#3) · `kk_match` text · `tanggal` date · `sesi` smallint (session 1–4 — discrete slot, v1.4) · `room_id` FK NULL (FR-J3-06) · `status` enum(proposed, approved, rejected) (FR-J3-07) · timestamps. **A slot = (`tanggal`, `sesi`, `room_id`)** — discrete, not continuous time; zero double booking holds per lecturer AND per (tanggal, sesi, room).
- **`sidang_examiners`** — `assignment_id` FK→sidang_assignments · `dosen_id` FK→dosen · `examiner_no` smallint (PENG1/PENG2; count/composition per sidang = §0c#3) · PK(assignment_id, dosen_id). Join table, not an array (§7#3 decision): load-balancing queries (FR-J3-04 — GROUP BY dosen_id) and per-assignment examiner attributes require it. Supervision/examiner load (the manual `Distribusi Dosen` sheet) is a **derived query** over P1/P2 + this table (v1.4), not a stored column.
- **`rooms`** — `id` PK · `name` text · `capacity` int NULL · `active` bool. **Rooms are in solver scope** (§0c#1 resolved v1.6): the solver auto-assigns a room per sidang; no room double-booked per (date, session). A lecturer's chat-stated room preference is stored structured in **`dosen_preferensi.room_id`** (Hermes captures it → writes via apps/api → solver reads it as a soft preference) — **not** Hermes's raw memory, so it stays queryable + auditable (FR-J3-06). **MVP = auto-assign only**; the preference/override is a post-MVP add. ~26 rooms in the real data (v1.4).
- **`sessions`** *(proposed — v1.8, review B4)* — `sesi` smallint PK (1–4) · `starts_at` time · `ends_at` time. Reference table; values **transcribed 17 Jul 2026 from `2526-1_Proses Penjadwalan Sidang.xlsx` (`publish-s1if`, unambiguous across all 195 rows — verify at M0): SESI 1 = 08.00–09.30 · SESI 2 = 10.00–11.30 · SESI 3 = 13.00–14.30 · SESI 4 = 15.00–16.30** (90-minute sessions; the 30-min inter-session gaps are consistent with the FR-J3-10 default). Availability↔session rule: a lecturer is available for (tanggal, sesi) iff their aggregated free intervals fully cover [starts_at, ends_at] on that date. The `/solve` payload carries one **`slot_model` discriminator** — `continuous` (structural/meet: window + duration) or `discrete` (sidang: tanggal × sesi × room) — both in the same schema from v0 (§2 contract rule).
- **`app_users`** *(proposed)* — `id` PK · `dosen_id` FK NULL (coordinator/admin may have none) · `role` enum(dosen, koordinator, admin) · `oauth_subject` text NULL (Google/MS web login — SPEC §6 OQ#1) · `campus_email` text UNIQUE · `created_at`. Magic-link tokens (hashed, expiring) = child table, detail at the joint session. Also answers v1.0 open item #4 (who triggers `scheduling_requests`).
- **`sipprop_imports`** *(proposed)* — `id` PK · `filename` · `sha256` · `imported_at` · `row_count` · `notes` text (structure deviations found at extraction — FR-J3-02 reconciliation).
- **`audit_log`** — `id` PK · `at` timestamptz · `actor_type` enum(dosen, koordinator, admin, system, bot) · `actor_id` · `action` text (availability.write, booking.commit, approval, intent.classified, override, …) · `entity` text · `entity_id` · `detail` jsonb. Written on every commit path (FR-P-05); intent classifications land here for prompt tuning (v1.2 gap-closing plan).

## 4. Pipeline & agent handoff
Dev: periodic polling (not webhooks — dev laptops lack public HTTPS). Agent handoff: status-in-DB with retry (upgrade path: queue). Graph subscription renewal (~3 days) = scheduled M5 task: a **Hermes cron** renews every subscription at least every 3 days once webhooks replace polling (§7#5 decision).

Request lifecycle (pipeline; FR IDs on each stage):

```mermaid
flowchart TD
  REQ["scheduling_requests row created:<br/>coordinator dashboard (FR-J3-07) or bot forward after HITL (FR-J8-08/09)"] --> POLL["Hermes polls status=pending (FR-P-06)"]
  POLL --> AGG["apps/api aggregates availability:<br/>3 sources normalized, busy-wins + explicit override (FR-J4-02)"]
  AGG --> SOLVE["apps/solver POST /solve — stateless (FR-J4-03)<br/>hard: zero double booking (FR-J4-01)<br/>sidang blocks: discrete slot date×session(1–4)×room (v1.4) · examiners picked from KK-head candidate list (FR-J3-01, v2.8/v3.0-S1) · window (FR-J3-03) · load equalize bimbingan+nguji (FR-J3-04, v2.8) · supervisor≠examiner (FR-J3-05) · rooms (FR-J3-06) · min-gap (FR-J3-10) · time-of-day soft (FR-J3-09)"]
  SOLVE -->|feasible| RANK["3 ranked options + explanations (FR-J4-04)"]
  SOLVE -->|INFEASIBLE| LADDER["relaxation ladder — one rung at a time, R1→R4 (FR-J4-06, v1.7)<br/>zero double booking never relaxed"]
  LADDER -->|"still infeasible"| OVR["R5 coordinator override — manual, audit-logged (FR-J4-06, FR-P-05)"]
  RANK --> NEGO{"negotiation: preference given & round ≤ 3?"}
  NEGO -->|"yes — preference via bot (FR-J8-13)"| RESOLVE["re-solve with added constraints (FR-J4-05)"] --> RANK
  NEGO -->|"option accepted"| GATE{"commit gate (FR-P-04)"}
  GATE -->|"structural/meet: participant confirmation"| BOOK
  GATE -->|"sidang: coordinator approval (FR-J3-07)"| BOOK["booking committed + audit_log (FR-P-05)"]
  BOOK --> NOTIF["schedule written to Bu Mita's Google Sheet (v3.0)<br/>+ Google Calendar invitations to dosen (FR-J4-07, v3.0)<br/>+ Telegram relay via bot<br/>+ H-7/3/1 sidang reminders via Hermes cron (FR-J3-11)"]
```

Negotiation & booking handoff (sequence):

```mermaid
sequenceDiagram
  autonumber
  actor C as Coordinator
  actor D as Dosen (participants, via bot)
  participant W as apps/web
  participant N as Hermes Agent
  participant API as apps/api
  participant S as apps/solver
  participant M as Google Calendar invite (v3.0)

  C->>W: create scheduling request (structural / sidang window)
  W->>API: POST /requests → status=pending
  N->>API: poll pending (FR-P-06 status-in-DB, retry on error)
  N->>API: build solver payload (FR-J4-02 aggregation)
  API->>S: POST /solve (base + optional J3 blocks — FR-J4-03)
  S-->>API: 3 ranked options (FR-J4-04) or INFEASIBLE + ladder (FR-J4-06)
  N->>D: bot presents options (FR-J8-13)
  D-->>N: choice, or free-text preference "8–11 saya free"
  opt preference given (round ≤ 3)
    N->>API: add constraint → re-solve (FR-J4-05)
    API->>S: POST /solve (updated payload)
    S-->>API: updated ranked options
  end
  D-->>N: confirm chosen slot (HITL — FR-P-04)
  opt sidang request
    C->>W: review conflicts + load, approve proposal (FR-J3-07)
  end
  N->>API: commit booking (+ audit_log — FR-P-05); write to Google Sheet (v3.0)
  API->>M: Google Calendar invitation to all participants (FR-J4-07, v3.0)
  N->>D: Telegram confirmation relay
```

`scheduling_requests.status` state machine: `pending → solving → proposed → negotiating (≤3 rounds) → awaiting_approval (sidang only) → approved → booked`; any step may go `→ error` (retried, FR-P-06) or `→ infeasible` (ladder/override, FR-J4-06) or `→ cancelled`. Solver stays stateless: every `/solve` call carries the full payload; all state lives in these rows.

## 5. RAM / resource budget (measured on RTX 4060 laptop, 16GB RAM)
| Component | RAM | Notes |
|---|---|---|
| qwen3:4b (Ollama) — default NLU, thinking ON | 3.9 GB loaded | p50 45.6s thinking ON (default), 3.7s no-think; unloaded by default on dev laptops. hermes3 removed (v1.3) |
| PostgreSQL | ~0.5–1 GB | |
| apps/api + apps/solver (uvicorn ×2) | ~0.3–0.6 GB (estimate) | Idle Python services; CP-SAT peaks transiently during solve — measure on the reference load at M3/M4 (NFR-04) |
| apps/web | ~0.3 GB dev (Vite) / ~0 prod (estimate) | Static build in staging/prod |
| bge-m3 (stretch — FR-J3-08) | ~1.2 GB loaded (estimate) | NOT resident by default (§0d: no LLM resident on dev laptops); load on demand only |
| **Worst case concurrent (dev laptop)** | **≈ 6–7 GB with qwen3:4b loaded** | Fits 16 GB comfortably; 8 GB laptops rely on Ollama auto-unload (DEVELOPMENT_PLAN §7). Laptop = deterministic stack only |
| **Hermes tool-calling model — qwen3 3–4B + tuning (v3.0)** | ~4 GB loaded | 8B dropped (too slow: ~45 s–2 min/msg). Fits the laptop + member Ubuntu servers; the 24 GB GPU VM / gemma-31B plan (v2.5) is dropped |

Hermes hosting (v3.0): **M1–M4 = everything on the dev laptop** — deterministic stack + qwen3:4b NLU + Hermes with **qwen3 3–4B + tuning** (8B was too slow). **Deploy = member Azure Ubuntu servers** (each person registers one; team picks which/how-many) — no single 24 GB GPU VM. Without Ollama, the rule-based extraction path still works (NFR-06). Any other project sharing an Ollama instance registers in `infra/README.md` (DEVELOPMENT_PLAN §8).

## 6. Non-functional targets
LLM extraction fallback: p50 ≤60s (qwen3:4b thinking ON measured 45.6s; relaxed from ≤5s after hermes3 was removed — v1.3), covered by a "sedang memproses" holding message. Extraction accuracy ≥90% on the committed eval set (currently unmet — see DEVELOPMENT_PLAN v1.2 gap-closing plan); gate operationalization: intent ≥90% AND slot-field ≥90% on the *common*-tagged subset (SPEC §6 OQ#2). Solver: reference load 40 sidang / 20 lecturers / 2-week window solves in ≤60 s on a dev laptop (proposed — NFR-04). Degradation: rule-based path independent of Ollama (NFR-06). Portability: everything via Docker Compose (NFR-07). Full NFR set with verification methods lives in SPEC §3 (NFR-01..08) — this section is a pointer to avoid drift.

## 7. Open questions
Supervisor items are now **all resolved** in DEVELOPMENT_PLAN §0c (v1.5/v1.6) — rooms are in solver scope, calendar titles are read (encrypted, hidden). Items 1–5 below were team decisions (15 Jul); items 6–10 (Hermes Agent) are now resolved (v1.5/v1.6):

**⚠️ v3.0 open items (Pak Rifki 22 Jul):** (a) **verify Google Calendar invitation vs ICS** before finalizing FR-J4-07; (b) **J4 structural scope** — free-slot dashboard linked to sidang, or standalone meeting scheduler? (still pending Rifki); (c) confirm the **authoritative dosen master** (`Dosen FIF25725` 161 vs `Data Sipprop` 112) and whether **JFA (rank)** limits examiner eligibility.

1. ✅ **Hermes host** — RESOLVED (v3.0): Hermes runs qwen3 **3–4B** on the dev laptop (M1–M4) → member **Ubuntu servers** for deploy; the 24 GB GPU VM plan is dropped. §1/§5 updated.
2. ✅ **Student list + I/O source** — UPDATED (v3.0): input **and** output = **Google Sheet** (Bu Mita's link), not CSV upload to a dashboard; output schema = `publish-s1if`. The sheet must carry the `email` column (student email username-based — v1.9). Reflected in §1 topology + SPEC FR-J3-03.
3. ✅ **Examiner storage** — RESOLVED: join table `sidang_examiners`, not an array — load-balancing queries (FR-J3-04) and per-assignment examiner attributes require it. Reflected in §3. Residual for the joint schema session: app_users/magic-link token detail only.
4. ✅ **Notification** — UPDATED (v3.0): **Google Calendar invitation** from a dedicated Google account ("Penjadwalan Sidang"), replaces SMTP email+ICS. ⚠️ verify invitation-vs-ICS first. Reflected in §1.
5. ✅ **Graph subscription renewal** — RESOLVED as assigned work: scheduled M5 task — a **Hermes cron** renews subscriptions at least every 3 days once webhooks replace polling (staging/prod). Reflected in §4.

Hermes Agent — **resolved** (v1.5/v1.6):

6. ✅ **Hermes replaces n8n (§0c#6)** — Hermes Agent is the orchestrator; n8n removed. Topology (§1), component map, and pipeline (§4) updated; `workflows/` = Hermes skills/config.
7. ✅ **Hermes backend (§0c#7)** — local Ollama, never cloud Sonnet (FR-P-02).
8. ✅ **Telegram surface (§0c#8)** — Hermes owns it via its built-in gateway (§1 Telegram row).
9. ✅ **Cost (§0c#9)** — KP dev/demo on the team's Azure credit (self-funded interim); prod = on-prem server (funding expected, timing TBD).
10. ✅ **Deployment (§0c#10)** — Hermes on an on-demand Azure GPU VM (~24 GB, Spot, deallocate when idle); hybrid dev (laptop = deterministic stack). §5 RAM budget updated.
