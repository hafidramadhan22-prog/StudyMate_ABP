# USER_JOURNEY.md — SIJADWAL-AI

> Status: DRAFT (through DEVELOPMENT_PLAN v3.0 — see its changelog for version history). One journey per actor; at least one as a mermaid journey diagram; every step traceable to FR IDs & MESSAGE_CORPUS sections.
>
> **⚠️ v3.0 pivot (Pak Rifki 22 Jul) — the primary flows below are being reframed:**
> - **Bu Mita's Google Sheet is the surface:** she sends the Sheet link to the bot; the schedule is written back into it.
> - **Flow reversed:** the system **proposes** a schedule first → dosen confirm via Telegram (≤3 rounds) → no match → crab.fit form.
> - **Calendar-connect journey DROPPED** (can't read dosen MS calendars).
> - **Notification = Google Calendar invitation** (not ICS attachment; verify).
> - **New journey: dosen who has never logged in** can't be reached by the bot → socialisation needed.

## J8 — Lecturer submits availability via Telegram (→ FR-J8-01, MESSAGE_CORPUS §1)
> **v3.0 framing:** the PRIMARY sidang flow is **propose-first** (system proposes → dosen confirm/adjust; see J3). This "dosen submits availability first" path is now the **fallback** (crab.fit form) when a proposal doesn't match after 3 rounds, and the general path for structural/meet requests.
1. Lecturer messages the bot for the first time → unlinked → polite link-first message with web deep link (FR-J8-02; MESSAGE_CORPUS §5).
2. One-time account linking on the web: login via Google/MS OAuth or campus-email magic link, confirm identity, link (FR-J8-02, SPEC §6 OQ#1; MESSAGE_CORPUS §5). Never repeated per session.
3. Lecturer sends free text: "Saya bisa Senin jam 10 sampai 12" (FR-J8-01; MESSAGE_CORPUS §1).
4. Rule-based parse first, qwen3:4b (thinking ON) fallback for the ambiguous tail (FR-J8-06); multi-slot + relative dates normalized (FR-J8-04); intent classified (FR-J8-03). Ambiguity → one targeted clarification via inline keyboard (FR-J8-05; MESSAGE_CORPUS §6). Ollama down / staging → degradation reply teaching the rule-based format (NFR-06; MESSAGE_CORPUS §9).
5. HITL confirmation: "Benar? (Ya/Ubah)" — nothing is written before "Ya" (FR-J8-09, FR-P-04; MESSAGE_CORPUS §1).
6. Availability written to the shared pool with source=telegram + audit log (FR-P-01, FR-P-05).
7. Any later message updates availability the same way; mixed-EN input accepted, replies stay formal Indonesian (SPEC §6 OQ#5; MESSAGE_CORPUS §6).

## ~~J8 — Lecturer connects their calendar via web OAuth~~ — DROPPED (v3.0)
FR-J8-11 is gone: the campus MS tenant blocks the connection and dosen are on MS, so their calendars can't be read. **Availability comes from Telegram + the crab.fit form only.** (`calendar_accounts`/`calendar_events` stay dormant for a possible Google-only reader later.)

## J-DOSEN — Dosen who has NEVER logged in (new, v3.0 — adoption risk)
1. The bot can only reach a dosen who has **already linked Telegram** (FR-J8-02). A never-logged-in dosen is unreachable → the system cannot auto-remind them.
2. Mitigation (not code): **socialisation** — Bu Mita / prodi asks dosen to link once; until then, Bu Mita contacts them manually (the bot can draft/queue the WA/email text — Bu Florita's corpus).
3. Once linked, the dosen falls into the propose-first flow below.

## J4 — Staff schedules a structural meeting for N lecturers (→ FR-J4-01..08, MESSAGE_CORPUS §3; negotiation MESSAGE_CORPUS §2)
1. Coordinator/staff creates the request on the dashboard: title, participants, duration, window, optional weekly recurrence (FR-J4-08; SPEC §4 screen 4; MESSAGE_CORPUS §3).
2. Hermes Agent picks it up via status-in-DB polling (FR-P-06); apps/api aggregates the three availability sources, busy-wins + override (FR-J4-02).
3. Stateless solve (FR-J4-03) with zero double booking as the hard floor (FR-J4-01) → 3 ranked options with explanations (FR-J4-04).
4. For peer-to-peer meetings the bot relays the options and collects a choice or free-text preference, re-solving up to 3 rounds (FR-J8-13, FR-J4-05; MESSAGE_CORPUS §2).
5. INFEASIBLE → relaxation ladder on the dashboard, **one rung at a time** (R1→R4, locked v1.7), R5 coordinator override with typed reason; zero double booking never relaxed (FR-J4-06; MESSAGE_CORPUS §3).
6. Commit gate: participant confirmation (peer meetings) or coordinator approval (coordinator-initiated) (FR-P-04; MESSAGE_CORPUS §2/§3).
7. Booking committed + audit (FR-P-05); Google Calendar invitation to every participant — lecturers retain agency via invitation accept/decline (FR-J4-07; MESSAGE_CORPUS §3).
8. Counterpart silent → 24 h + one reminder → expiry with no write, restartable (MESSAGE_CORPUS §2 decision).

## J3 — Coordinator generates & approves a sidang-window schedule (→ FR-J3-01..07)
```mermaid
journey
  title Bu Mita — sidang scheduling (v3.0, Google Sheet + propose-first)
  section Preparation
    Send Google Sheet link to the bot (students + candidate examiners): 4: BuMita
  section Solve
    System proposes a schedule (CP-SAT), writes into the Sheet: 4: System
    Bot proposes slots to dosen via Telegram (<=3 rounds): 4: System
    No match -> crab.fit form -> re-match: 3: System
  section Commit
    Review load + conflicts, approve: 5: BuMita
    Google Calendar invitations to examiners & students: 5: System
```

Step traceability:

| Journey step | FR | MESSAGE_CORPUS |
|---|---|---|
| Import dosen data (`Data Sipprop.xlsx` / `Dosen FIF25725` → DB — v1.4/v3.0) | FR-J3-02 | §4 (import validation copy) |
| Send **Google Sheet link** (students + candidate examiners) — 1–2 week window (v3.0, replaces CSV upload) | FR-J3-03 | §4 |
| System proposes a schedule | FR-J3-01/03/04/05/06, FR-J3-09 (time-of-day preference, soft), FR-J3-10 (min-gap same-lecturer), FR-J4-01/03; infeasible subsets via FR-J4-06 | §4 (incl. too-few-examiners edge); preference input MESSAGE_CORPUS §7 |
| Review conflicts & lecturer load (both balancing modes; zero-conflict badge; min-gap met) | FR-J3-04, FR-J3-10, FR-J4-01 | §4 (load displays, overlap-test proof, min-gap line) |
| Approve schedule (proposal until approved; scoped re-approval on later changes) | FR-J3-07 | §4 (incl. change-after-approval edge) |
| Google Calendar invitations to examiners & students (v3.0, replaces ICS) | FR-J4-07 | §4 (notification copy) |

## J3 — Lecturer receives a sidang assignment (→ FR-J3-01/05/07/11, FR-J4-07, MESSAGE_CORPUS §4)
1. Nothing reaches the lecturer before coordinator approval (FR-J3-07; MESSAGE_CORPUS §4).
2. On approval: Telegram notification (if linked) + **Google Calendar invitation** (v3.0, replaces email+ICS; FR-J4-07; MESSAGE_CORPUS §4 copy).
3. The assignment respects KK/topic match traceable to a SiPProp row (FR-J3-01), the supervisor ≠ examiner rule while §0c#3 is pending (FR-J3-05), the active balancing mode (FR-J3-04), and the minimum gap from the lecturer's other sidang (FR-J3-10).
4. Lecturer accepts/declines via the Google Calendar invitation; objections go to the coordinator, who edits → scoped re-approval (MESSAGE_CORPUS §4 decision). Objection handling itself is manual for the MVP.
5. Reminders arrive at H-7, H-3, and H-1 before the sidang (FR-J3-11; MESSAGE_CORPUS §4).
6. The student receives the same schedule by Google Calendar invitation as a passive recipient — no system access (SPEC §1); the student also gets the H-7/3/1 reminders (FR-J3-11).

---
Actor coverage note: the **system admin**'s only journeys are SiPProp import (step 1 of the coordinator journey, FR-J3-02) and account management (SPEC §1) — no separate diagram warranted. **Students** are passive recipients only (SPEC §1); their touchpoint is the final Google Calendar invitation in both J3 journeys.
