# SPEC.md — SIJADWAL-AI (SRS)

> Status: DRAFT (through DEVELOPMENT_PLAN v3.0 — see its changelog for version history) — groups review via PR.
>
> **⚠️ v3.0 pivot (Pak Rifki 22 Jul):** Microsoft OUT → **Google only** · I/O = **Google Sheet** (not upload/dashboard) · notification = **Google Calendar invitation** (verify vs ICS) · dosen calendar-read **dropped** (availability = Telegram + form) · flow **reversed** (system proposes first) · examiner **S1/S2** scenarios. Some FRs below still show the pre-v3.0 wording where not yet rewritten — the changelog v3.0 governs. Follow `DOC_STANDARD.md`. FR format: ID · description · source (which meeting/doc) · phase · MoSCoW · acceptance criteria.

## 1. Actors & roles
- Lecturer (owns availability; interacts via Telegram bot / web form / their own calendar)
- Sidang coordinator / scheduling staff (creates scheduling requests, approves schedules)
- System admin (account management, SiPProp import)
- **Bu Mita (prodi scheduling staff) = the PRIMARY user (v3.0):** works from her **Google Sheet**, chats with the bot as a "Manager" (asks who's unplotted, who fits, tells the bot to contact dosen), approves. The system's job is to make HER work faster (kriteria #6), not to add a system for dosen to learn
- Student (mahasiswa) — passive stakeholder only: receives final sidang notifications (Google Calendar invitation); no system access. The system is for lecturers (Q&A 14 Jul, D1)
- *Not an actor:* the Telegram bot plays the "staff-replacement mediator" persona (Q&A 14 Jul, D1) — it is a system component; its behaviour is specified in FR-J8 and MESSAGE_CORPUS.

## 2. Functional requirements

### FR-P — Shared platform (jointly owned; change only via PR + 3-day meeting)
| ID | Requirement | Source | Phase | MoSCoW | Acceptance criteria |
|---|---|---|---|---|---|
| FR-P-01 | Single availability pool in PostgreSQL fed by 3 input paths | Q&A meeting 14 Jul | M1 | Must | Schema agreed by all 3 groups; all three paths write to the same tables |
| FR-P-02 | All AI components run on-premise (local Ollama); no lecturer/schedule data sent to cloud LLM APIs. Only allowed external traffic: Google/Microsoft OAuth + calendar endpoints | Success criteria #5 (§0b); CLAUDE principles 1–2 | All | Must | Dependency/egress review per release finds no cloud-LLM endpoint; `.env` contains no cloud LLM keys; OAuth/calendar hosts are the only external hosts in config |
| FR-P-03 | Model-agnostic LLM access: model name lives only in `.env` (`OLLAMA_MODEL`); all calls go through the Ollama API | DEVELOPMENT_PLAN v1.2, v1.3 | M1 | Must | Swapping the Ollama model (e.g. qwen3:4b ↔ any future model) is a one-line `.env` change with zero code edits; the eval harness (`apps/api/eval`) runs unchanged against either model |
| FR-P-04 | Human-in-the-loop before the system commits anything on a lecturer's behalf (availability plot, booking, sidang assignment) | CLAUDE principle 5; Q&A 14 Jul D3 | M1 | Must | Every commit path ends in an explicit lecturer confirmation or coordinator approval — no exceptions; MESSAGE_CORPUS shows the confirmation copy per branch; verified per branch in tests |
| FR-P-05 | Audit log of every write of lecturer data and every automated decision (intent classification, solver run, booking, approval) | DEVELOPMENT_PLAN v1.0 §3 (`audit_log`); README ethics | M1 | Must | Each availability write, booking, assignment and approval carries actor + timestamp + source path in `audit_log`; intent classifications are logged for eval/prompt tuning |
| FR-P-06 | Agent handoff (J8→J4→J3 via Hermes Agent) uses status-in-DB with retry; message queue = documented upgrade path | Validation 14 Jul (§0d); v1.5 | M5 | Should | Killing a worker mid-handoff loses no request: request status stays queryable and a retry picks it up; covered by an integration test |
| FR-P-07 | Role-based authorization on every non-public endpoint: `dosen` reads/writes only their own availability, links, preferences; `koordinator` additionally owns scheduling_requests + approval; `admin` additionally owns app_users + SiPProp import. Checks live in apps/api (sole DB writer) as a FastAPI dependency; apps/web hides UI by role but never relies on that alone. Koordinator/admin rows seeded by hand at M0 (admin UI = post-MVP) | External review 17 Jul 2026; v1.8 | M1 | Must | An automated test calls each protected endpoint with the wrong role and gets 403; the denial is audit-logged (FR-P-05) |

### FR-J8 — Input layer & calendar sync (Judul 8 group)
| ID | Requirement | Source | Phase | MoSCoW | Acceptance criteria |
|---|---|---|---|---|---|
| FR-J8-01 | Schedule extraction from Telegram chat ("bisa Senin 10:00") → plot availability after confirmation | Success criteria #1–2 | M1 | Must | ≥90% accuracy on the committed eval set (n=61, mixed ID/EN) — measured by `apps/api/eval` harness; rule-based handles common patterns before the LLM |
| FR-J8-02 | One-time account linking telegram_user_id ↔ dosen_id via the web — never per-session login; unlinked users get a polite link-first message | J8 draft workflow review notes (docs/archive); prompt-judul8; v2.1 | M1 | Must | Linking happens once via the web linking page (lecturer authenticates via web login — §6 OQ#1 decision); afterwards every chat resolves dosen_id with no login step; an unlinked user always gets the link-first copy (MESSAGE_CORPUS) and nothing is written; DB constraint: one telegram_user_id maps to at most one dosen_id; **the verified OAuth campus email auto-fills `dosen.email` on match (v2.1 — closes the SiPProp 10/112 email gap for every lecturer who ever logs in)** |
| FR-J8-03 | Intent classification of every message into INFO_KETERSEDIAAN / MEET_SPESIFIK / SIDANG_TA / AMBIGU / NON_JADWAL | J8 draft workflow (docs/archive); eval set v1.2 (NON_JADWAL added late) | M1 | Must | Intent accuracy reported by the eval harness across all 5 intents; AMBIGU never reaches J4/J3 without clarification (FR-J8-05); NON_JADWAL gets a polite deflection and writes nothing |
| FR-J8-04 | Multi-slot parsing: several days and several time ranges in one message, normalized to absolute dates/times (Asia/Jakarta) relative to the message timestamp | J8 draft workflow §4 (docs/archive) | M1 | Must | Eval-set multi-slot cases produce the nested per-day JSON with correct absolute dates; "besok/lusa/‹weekday›" resolved deterministically by code, not the LLM; ambiguous times ("jam 1-2") carry an ambiguity note and force confirmation |
| FR-J8-05 | Inline-keyboard clarification for AMBIGU intent and for ambiguous person/KK matches — the bot never guesses | J8 draft workflow §5 + review notes (docs/archive) | M1 | Must | Every AMBIGU classification yields an inline keyboard (intent buttons + cancel); an ambiguous target person yields candidate buttons; no downstream processing until the user taps; taps are audit-logged |
| FR-J8-06 | Rule-based extraction/classification runs first; the LLM (default qwen3:4b thinking ON via Ollama) handles only the ambiguous tail | DEVELOPMENT_PLAN v1.1 #8, v1.3 | M1 | Must | Rule-pattern list documented in `apps/api`; logs prove common patterns never call Ollama; LLM invoked only on rule miss, via FR-P-03 (model from `.env` only) |
| FR-J8-07 | M1 accuracy gap-closing: rule-based coverage of common patterns + qwen3-specific prompt tuning + eval-set cleanup (`status` field, NON_JADWAL) | DEVELOPMENT_PLAN v1.2 gap-closing plan, v1.3, **v2.0** | M1 | Must | Combined pipeline (rules → qwen3:4b thinking ON) passes the M1 exit gate: intent ≥90% AND slot-field ≥90% on the *common*-tagged subset, exact match secondary. **Tags exist (committed 17 Jul: 16 common / 45 hard); gate semantics approved v2.1 — the supervisor's tag-list review happens BEFORE the M1 exit measurement, not at reporting time; the common subset grows to ≥30 rows as rule-covered patterns land** — at n=16 the gate already passes today (REVIEW v2 N2: qwen3-thinking 94%, margin = one row), so growing it is what makes the gate able to measure this FR's work. Overall (n=61) field accuracy stays the reported secondary number (81% at bake-off). A miss at end of M1 is closed by more prompt tuning + rule coverage, not a model swap (the v1.2 flip trigger is consumed) |
| FR-J8-08 | The bot never computes schedules: it extracts + confirms + forwards via Hermes Agent to J4/J3, then relays results back | J8 draft workflow review note #2 (docs/archive); CLAUDE principle 3; v1.5 | M1 | Must | Bot/API code contains no slot-search, booking, or KK-verification logic (code-review checklist item); scheduling intents produce a `scheduling_requests` row forwarded via Hermes Agent; solver results are relayed, not recomputed |
| FR-J8-09 | HITL confirmation in every bot branch, including MEET_SPESIFIK | J8 draft workflow review note #3 (docs/archive); CLAUDE principle 5 | M1 | Must | For each intent branch MESSAGE_CORPUS contains the confirmation copy; tests prove no availability write and no forward to J4/J3 happens before the user confirms |
| FR-J8-10 | crab.fit-style web availability form (week grid) | Q&A 14 Jul B1/B4; success criteria #1 | M1 | Must | Lecturer paints availability on a week grid; submitted slots land in the shared pool attributed to the correct dosen_id (FR-P-01); every write is audit-logged (FR-P-05); web login = Google/Microsoft OAuth or campus-email magic link (§6 OQ#1 decision) |
| FR-J8-11 | ~~Calendar OAuth sync~~ — **DROPPED (v3.0):** the campus MS tenant blocks the connection (IT-confirmed), and dosen are on MS → their calendars **cannot be read**. Dosen availability comes from **Telegram + crab.fit form only**. Google Calendar is used only to **send invitations** (FR-J4-07), not to read | DEVELOPMENT_PLAN v1.1 #2, **v3.0** | — | Won't-have (KP) | `calendar_accounts`/`calendar_events` tables kept dormant for a possible Google-only reader later |
| FR-J8-12 | ~~Event classification (penelitian/kampus/abdimas/lainnya)~~ — **MOOT (v3.0):** depended on reading calendar titles, which is now dropped (FR-J8-11). The meeting-vs-research analytics (Bu Florita) becomes post-KP | v1.6; **v3.0** | — | Won't-have (KP) | Revive only if a Google-only calendar read is added later |
| FR-J8-13 | Negotiation front-end: bot presents J4's 3 ranked options, collects a choice or a free-text preference ("8–11 saya free"), forwards it to J4 for re-solve, relays the outcome | Q&A 14 Jul D3; DEVELOPMENT_PLAN v1.1 #1 | M5 | Must | Options rendered as inline keyboard + summary text; a free-text preference goes through the same extraction path (FR-J8-01/04) and reaches J4 as added constraints (FR-J4-05); the final slot is booked only after explicit confirmation (FR-J8-09) |

### FR-J4 — Scheduling engine (Judul 4 group)
| ID | Requirement | Source | Phase | MoSCoW | Acceptance criteria |
|---|---|---|---|---|---|
| FR-J4-01 | Zero double booking as a hard solver constraint | Success criteria #3 | M3 | Must | Test suite proves no overlapping assignment per lecturer |
| FR-J4-02 | Availability aggregation: all three input paths (declared chat/form slots + calendar busy blocks) normalized into per-lecturer free/busy intervals as solver input | DEVELOPMENT_PLAN v1.0 §4; FR-P-01 | M3 | Must | Fixture combining all 3 sources aggregates to the correct intervals (unit tests); precedence rule "busy from any source overrides declared-available on overlap" implemented + tested; an explicit lecturer override ("I am available then anyway") beats calendar busy and is audit-logged (§6 OQ#3 decision) |
| FR-J4-03 | Solver is a stateless FastAPI service (`apps/solver`) whose request schema J3 can extend without forking | CLAUDE stack; DEVELOPMENT_PLAN v1.0 §4 | M3 | Must | `POST /solve` accepts base constraints + optional J3 constraint blocks (ignored when absent); identical input → identical output (fixed seed); no server-side session state; J3 (M4) adds constraints without modifying J4 code paths |
| FR-J4-04 | Ranked candidate slots (default top-3) with a per-slot explanation | Q&A 14 Jul D3 ("3 opsi waktu"); DEVELOPMENT_PLAN v1.0 §4 | M3 | Must | Response is an ordered list with a score breakdown (participants available, preference fit, load effect); ordering deterministic for identical input; N configurable, default 3 |
| FR-J4-05 | Negotiation re-solve: accept preference/constraint updates and return updated ranked options until acceptance or escalation | Q&A 14 Jul D3; v1.7 | M3 | Must | A preference payload (time-window restriction, cannot-attend) re-solves and returns new options; rounds bounded to **3** (locked v1.7), then escalate to FR-J4-06; the end-to-end loop over Telegram lands in M5 with FR-J8-13 |
| FR-J4-06 | Explicit infeasibility relaxation ladder ending in coordinator override; zero double booking is never relaxed at any rung | Validation 14 Jul (§0d); success criteria #3 | M3 | Must | On INFEASIBLE the API proposes **one relaxation at a time** (the next rung): the coordinator accepts → re-solve, or rejects → propose the next. Order: R1 widen date/time window → R2 include non-preferred hours → R3 drop optional participants → R4 shorten/split duration → R5 coordinator override (manual, audit-logged) (locked v1.7). Tests prove no rung can produce a double booking |
| FR-J4-07 | Booking notification: **Google Calendar invitation** to all participants after approval (v3.0 — replaces email+ICS; ⚠️ verify invitation-vs-ICS behaviour first, Pak Rifki) | milestone M5; **v3.0** | M5 | Must | A dedicated Google account ("Penjadwalan Sidang", Bu Mita) sends a calendar invitation that lands in each dosen's calendar (incl. Outlook, cross-platform) with WIB times + participants; sent only after HITL/approval (FR-P-04); delivery logged. Email fallback optional |
| FR-J4-08 | Recurring/structural meetings (e.g., weekly rapat struktural across a semester window) | DEVELOPMENT_PLAN v1.0 §1 (problem No 4) | M3 | Should | A request may declare weekly recurrence + window; solver returns a slot valid for all occurrences or per-occurrence exceptions; double-booking checked per occurrence |
| FR-J4-09 | Manual-baseline measurement: time/effort of the current manual scheduling process captured BEFORE the system exists | Success criteria #6 (§0b); milestone M3 note | M3 | Must | A dated baseline note (method, respondent, hours per structural meeting and per sidang window) committed to `docs/` before the M6 E2E comparison; success criterion #6 is measured against it — **quantified and APPROVED (v1.9/v2.1): structured scheduling = ≥50% fewer staff-hours than the baseline** |

### FR-J3 — Sidang scheduling (Judul 3 group)
| ID | Requirement | Source | Phase | MoSCoW | Acceptance criteria |
|---|---|---|---|---|---|
| FR-J3-01 | Examiner assignment — TWO scenarios (v3.0). **S1 (normal):** the KK-head candidate list exists in the Sheet → solver picks 2 by availability + supervisor≠examiner + load. Candidates = **up to 6** (`Calon Penguji 1..6`) **+ 2 cross-KK columns** (usually fill PENG2) — Excel-verified, not "1–5" (v3.0/H2). **S2 (contingency):** no candidate list, OR a candidate is unavailable / swapped by Bu Mita → the **agent finds an examiner from the TA judul** (reads the doc, understands context — agentic, see FR-J3-08). NOT KK-matching | Success criteria #4; J3 SRS PF-3.2/5.1; **Bu Mita v2.8; Pak Rifki v3.0** | M4 | Must | S1: the 2 examiners are both from that student's candidate list (fixture); supervisor≠examiner holds; traceable to the recommendation row. S2: agent proposes an examiner from the judul when the list is empty/exhausted. KK is metadata, NOT the matching rule |
| FR-J3-02 | SiPProp import: **`Data Sipprop.xlsx`** (supervisor-provided) → DB (`dosen`, `topik_proposal`) | DEVELOPMENT_PLAN v1.1 #7, **v1.4**; Q&A 14 Jul C4; J3 SRS §2.1/§14.6 | M2 | Must | Importer reads the xlsx (sheets CITI/DSIS/SEAL), mapping **by header** (`kode_dosen, nama_dosen, kontak, topik, deskripsi`; DSIS reorders the columns); rerunnable upsert (no duplicates); per-sheet row count reconciles (CITI 20 / DSIS 58 / SEAL 34 at receipt); **no `jumlah_bimbingan` column exists** → supervision load is derived from assignments, not imported (FR-J3-04); KK values ∈ {CITI, DSIS, SEAL} (no 4th KK in the data — §6#6); no manual re-entry (CLAUDE principle 6) |
| FR-J3-03 | Batch sidang scheduling inside a 1–2 week window under contention, **across ALL FIF prodi in one run** (shared dosen → avoid cross-prodi bentrok — v2.8; design prodi-agnostic, KP delivery scope per Pak Rifki) | DEVELOPMENT_PLAN v1.0 §1 (problem No 3), **v1.4, v1.9, v2.8**; MESSAGE_CORPUS §4; J3 SRS PF-2.1/4.1 | M4 | Must | Bu Mita supplies the student list via a **Google Sheet link** she sends to the bot (v3.0 — replaces CSV/XLSX upload; real source = SiPETA/iGracias export) with columns NIM, nama, judul, skema, prodi, KK, P1, P2 **+ `email` (required — v1.9)** **+ the KK-head candidate-examiner recommendation (up to 6 + 2 cross-KK columns per student — Excel-verified, FR-J3-01, v3.0/H2)**; the schedule is written **back into that same Google Sheet** (output schema = `publish-s1if`: …Penguji1·Penguji2·Tanggal·Waktu·Ruang·Skema); the solver assigns per sidang PENG1, PENG2 from the candidate list and a **discrete slot = date × session (SESI 1–4) × room** (v1.4); **skema (Reguler/Terjadwal/Terjadwal Khusus) is ignored by the solver — no scheduling difference, v2.8** (HMS edge = cross-prodi examiners, covered by the recommendation list); all assignments fall inside the window + examiner availability; zero double booking (per lecturer AND per room/session) proven by an automated overlap test; real 2526-1 period ≈ 236 sidang (S1 IF; all-prodi is larger — revalidate NFR-04); infeasible subsets reported through the FR-J4-06 ladder |
| FR-J3-04 | Examiner load — active mode = **equalization over COMBINED load (pembimbing count + penguji count), NO minimum quota** (corrected v2.8 — Bu Mita: "tersebar rata"; a dosen with many bimbingan gets fewer nguji); soft-quota/warning + hard-quota modes stay switchable behind one flag | Q&A 14 Jul E2; CLAUDE principle 7; J3 SRS PF-4.2/7.1; v1.4, v1.6, **v2.8** | M4 | Must | Equalization mode: minimize the max–min spread of **combined (bimbingan + nguji) load** per dosen; load derived from the schedule assignments + supervisor roles (as the manual `Distribusi Dosen` sheet does) — SiPProp has no PBB1 column (v1.4); per-examiner load queryable from `sidang_examiners` (ARCHITECTURE §3); the other two modes stay switchable |
| FR-J3-05 | Supervisor ≠ examiner — **enforced in the manual process** (a "PENGUJI=PEMB" check, v1.4); on by default, toggleable. Composition = **2 pembimbing + 2 penguji** (§0c#3 resolved v1.6) | DEVELOPMENT_PLAN §0c#3, **v1.4/v1.6**; J3 SRS §3 (P1/P2 vs PJ1/PJ2) | M4 | Must | With the flag on (default): no student's P1/P2 appears as their PENG1/PENG2 (fixture test); flag off restores eligibility |
| FR-J3-06 | Rooms are a solver resource — **auto-assigned** (§0c#1 resolved v1.6): every sidang gets a room; a lecturer's chat-stated room preference is captured via chat → apps/api → **`dosen_preferensi.room_id`** (never Hermes raw memory — FR-P-05; storage aligned v1.8) as a soft input. **MVP (M4) = auto-assign only; the chat-preference path is a post-MVP add** | DEVELOPMENT_PLAN §0c#1; J3 SRS PF-4.7; v1.6, v1.8 | M4 | Must | The solver assigns a room per sidang; **no room double-booked per (date, session)** (hard, automated test); `dosen_preferensi.room_id` exists and the solver payload accepts it (may be empty — v1.8); once the post-MVP path ships, a chat room-preference is honored when feasible (soft), overridable; ~26 rooms from the real data (v1.4) |
| FR-J3-07 | Coordinator approval flow: solver output is a proposal until the coordinator approves; only then do notifications go out | DEVELOPMENT_PLAN v1.0 §3 (`scheduling_requests` status); USER_JOURNEY J3; J3 SRS PF-3.5/4.4 | M4 | Must | The proposed schedule is visible on the review screen with conflict + load views; approve/reject works per batch or per assignment; no email/ICS leaves before approval (FR-J4-07); approval actor + time in the audit log |
| FR-J3-08 | **Agentic contingency examiner-finder (reframed v3.0 — NOT dropped, NOT bge-m3):** when the KK-head candidate list is empty or exhausted (FR-J3-01 S2), the **agent reads the TA judul + context and proposes a suitable examiner**. This is agent reasoning over the document, not an embedding/NLP pipeline | Pak Rifki v3.0 (revives §0d contingency); ~~bge-m3 v2.8~~ | M4 (contingency path) | Should | When a student has no usable candidate, the agent proposes ≥1 examiner justified by the judul; the coordinator (Bu Mita) approves; the proposal is audit-logged. The old bge-m3 embedding is shelved |
| FR-J3-09 | Time-of-day preference per lecturer (pagi/siang/sore) as a soft scheduling constraint | J3 SRS PF-2.6/4.3 | M4 | Should | Lecturer marks a per-date or general time-of-day preference on the form (FR-J8-10); the solver treats it as a soft objective term (violable — never overrides zero double booking); a fixture shows preferred windows favored when feasible and relaxed when not (reported via FR-J4-06). Input path shared with J8 |
| FR-J3-10 | Minimum gap between a lecturer's back-to-back sidang | J3 SRS PF-4.6 | M4 | Should | Configurable minimum buffer (**default 30 min**, changeable — locked v1.7) between consecutive sidang for the same lecturer; a fixture proves no same-lecturer pair is scheduled closer than the buffer; solver constraint, relaxable via the FR-J4-06 ladder but never below zero double booking (FR-J4-01) |
| FR-J3-12 | **Dosen-request: a lecturer can request to examine a specific student** (topic fit) via the availability form (new — v2.8, Bu Mita) | Bu Mita interview v2.8 | M4 | Should | The request is captured as an input to examiner assignment; solver honors it when feasible; **hard vs soft = pending Pak Rifki** (§ escalation v2.8) — default soft (preference) until confirmed; a fixture shows a requested examiner assigned when available |
| FR-J3-11 | Pre-sidang reminders (H-7, H-3, H-1) to examiners and students | J3 SRS PF-6.4 | M5 | Should | After a sidang is approved (FR-J3-07), scheduled reminders fire at H-7/H-3/H-1 over the FR-J4-07 channel; a Hermes cron drives the schedule (reuses the M5 cron pattern, ARCHITECTURE §7#5); cadence configurable; each send logged (FR-P-05) |

## 3. Non-functional requirements
Privacy (calendar sync reads titles but stores them **encrypted + hidden by default** — §0c#2 resolved v1.6; see NFR-01) · security (encrypted tokens + titles, audit log) · performance (LLM fallback p50 ≤60s with qwen3:4b thinking ON, relaxed from ≤5s after hermes3 was removed — v1.3) · graceful degradation when Ollama is down (rule-based path keeps working; LLM-only messages get a polite retry reply). Detail:

| ID | Category | Requirement / target | Verification |
|---|---|---|---|
| NFR-01 | Privacy | Calendar sync **reads event titles** (official @telkomuniv email — §0c#2 resolved v1.6) but stores them **encrypted** (`title_enc`, NFR-02) and **never displays them by default**; titles used only for classification (penelitian/kampus/abdimas — FR-J8-12). Optional role-based visibility ("visibility to whom" — Bu Florita) may expose them to specific roles, else hidden. Lecturer data never leaves on-prem components except OAuth/calendar traffic (FR-P-02) | OAuth consent-screen review; egress/dependency review; DB shows encrypted titles |
| NFR-02 | Security | OAuth tokens **and calendar event titles** Fernet-encrypted at rest (`title_enc` — v1.6); bot/OAuth secrets only in `.env` / Hermes secrets store, never in the repo; audit log per FR-P-05 | DB inspection shows ciphertext (tokens + titles); secret scan in CI; audit-log spot check |
| NFR-03 | Performance — NLU | Rule-based path near-instant; LLM fallback p50 ≤60 s (qwen3:4b thinking ON measured 45.6 s; relaxed from ≤5 s after hermes3 was removed — v1.3), covered by a "sedang memproses" holding message (MESSAGE_CORPUS §1) so the wait is never silent. Thinking OFF (3.7 s) is the documented lever if latency must drop, at an accuracy cost | Eval-harness latency report per model; **p50 measured per machine class (GPU / CPU-only) in M1 week 1 (v2.0 — the 45.6 s figure is RTX-4060-only); CPU-only >60 s → thinking-OFF lever for those machines; the accuracy gate runs only on the reference GPU machine, recorded in infra/README** |
| NFR-04 | Performance — solver | Reference load (40 sidang / 20 lecturers / 2-week window) solves in ≤60 s on a dev laptop (proposed target). **Real 2526-1 scale ≈ 236 sidang** (v1.4) — validate timing at real scale before M6 | Timed solver test on the reference fixture + a real-scale run |
| NFR-05 | Accuracy | Extraction ≥90% on the committed eval set (n=61, mixed ID/EN) — success criterion #2; operationalized as intent ≥90% AND slot-field ≥90% on rows tagged *common* (exact match secondary). **Tags committed 17 Jul; gate semantics APPROVED (v2.1) — the supervisor's tag-list review happens BEFORE the M1 exit measurement; common subset grows to ≥30 rows** (at n=16 the gate passes today while overall field = 81% — REVIEW v2 N2). Closing the overall gap stays explicit M1 scope via prompt tuning + rule coverage (FR-J8-07) | `apps/api/eval` harness — the regression gate for any prompt/model change; CI eval step becomes a HARD gate at M1 exit (ci.yml TODO) |
| NFR-06 | Degradation | Ollama down → rule-based extraction keeps working; LLM-only messages get a polite retry reply (copy in MESSAGE_CORPUS); form, solver and sync are unaffected. This mode applies **whenever no Ollama is reachable** — e.g. the GPU VM deallocated (the old "staging hosts no LLM" was reversed by v1.5; whether staging hosts qwen3:4b on the GPU VM = open team decision, v1.8) | Integration test with Ollama stopped |
| NFR-07 | Portability | Laptop → Azure Student VPS → on-prem server with Docker Compose only (`compose up` + `.env` + volume restore) | Staging deployment exercise (M5) |
| NFR-08 | Maintainability / ops | CI runs the eval harness + solver tests on every PR; nightly `pg_dump` retained ≥7 days (minimal backup, §0d); handover = updated CLAUDE.md + DEVELOPMENT_PLAN open items | CI config in repo; one restore drill before M6 |

Targets marked "proposed" are team proposals (per §0d: NFR + testing/CI + minimal backup written into SPEC) — ratify at the 3-day meeting.

**Test conventions (v2.0):** pytest for api/solver (`apps/*/tests/`), Vitest for web; shared solver fixtures live in `packages/shared/fixtures/` (JSON, versioned with the `/solve` schema — ARCHITECTURE §2); every FR-P integration test has a named owning group in the milestone task lists — **FR-P-06 (kill-a-worker) = J4**. **Operational logging:** structured logs to stdout (JSON in staging); the FR-J8-06 "rule-hit vs LLM-call" decision is a **required log line** (format locked with the M1 extractor) — it is the proof that common patterns never call Ollama.

## 4. Screens inventory
| # | Screen | App | Serves | Key elements |
|---|---|---|---|---|
| 1 | Availability form (crab.fit-style) | apps/web | FR-J8-10, FR-P-01 | Week grid painting, existing entries, submit with confirmation (FR-P-04) |
| 2 | ~~Calendar OAuth connect~~ | — | — | **DROPPED (v3.0)** — FR-J8-11 gone (can't read dosen MS calendars) |
| 3 | Telegram account linking | apps/web | FR-J8-02 | One-time deep link from the bot, dosen identity verification, link status; never a per-session login |
| 4 | Coordinator surface — **primarily the Google Sheet** (v3.0), thin web dashboard for approval | apps/web + Google Sheet | FR-J3-07, FR-P-05 | Bu Mita sends the **Google Sheet link** to the bot; the schedule is written back into it. A thin web view remains for review/approval + audit; the heavy "create request via upload" screen is replaced by the Sheet flow |
| 5 | Schedule review & approval | apps/web | FR-J3-07, FR-J3-04, FR-J4-06 | Proposed assignments, conflict + examiner-load view, relaxation-ladder report when infeasible, approve/reject (batch or per assignment) |

The Telegram bot is a conversational interface, not a screen — its full copy lives in **MESSAGE_CORPUS.md** (renamed from MESSAGE_CORPUS, v3.0). Web login = **Google** OAuth (v3.0 — MS dropped) with a campus-email magic link as fallback (§6 OQ#1 decision).

## 5. Recorded deviations
| Date | Deviation from source documents | Reason |
|---|---|---|
| 14 Jul 2026 | Telegram bot back in scope (DEVELOPMENT_PLAN v1.0 had removed it) | Q&A meeting decision |
| 15 Jul 2026 | Default NLU model = hermes3 despite qwen3+thinking leading the bake-off on accuracy | Team-lead decision: latency + agent-direction alignment + swappable design; fallback & revisit trigger recorded in DEVELOPMENT_PLAN v1.2 |
| 15 Jul 2026 (superseded above) | **Correction: default NLU model = qwen3:4b (thinking ON); hermes3 removed entirely.** "Hermes" was a conflation — it means **Hermes Agent** (a supervisor-directed platform), not the hermes3 model. The v1.2 "agent-direction alignment" premise was therefore void; with it gone, qwen3 wins the bake-off outright | Supervisor confirmation 15 Jul 2026 ("pakai yang hermes ai agent bukan language model"); full record in DEVELOPMENT_PLAN v1.3. LLM-fallback NFR relaxed to p50 ≤60s (NFR-03) as a consequence |
| 15 Jul 2026 (J3 SRS reconciliation) | Expertise/topic data comes from the SiPProp import, not lecturer self-input (vs J3 SRS PF-1.1–1.5) | SiPProp = single source of truth (CLAUDE #6); no duplicate/stale re-entry |
| 15 Jul 2026 (J3 SRS reconciliation) | Examiner matching = deterministic, no generative NLP / self-learning (vs PF-3.1, PF-5.5, NF-7.2/7.4) | Schedules must be reproducible & auditable (principle #3) |
| 21 Jul 2026 (Bu Mita interview, v2.8) | Examiner matching is **NOT** by KK: the KK heads recommend 1–5 candidates per student (human, topic-level); the solver only picks 2 by availability + load. Embedding (FR-J3-08) dropped as redundant | The real process delegates topic→examiner to the KK heads |
| 15 Jul 2026 (J3 SRS reconciliation) | Scale = faculty + 1–2 week sidang window; not 100 concurrent users / 500+ sidang-per-semester / 3-month range (vs NF-2.1/2.4, NF-4.4, §12) | The J3 SRS was the pre-merge standalone ambition; KP scope narrowed at the 14 Jul Q&A |
| 15 Jul 2026 (J3 SRS reconciliation) | UI/interaction = Indonesian + mixed-EN input; not 3 languages (vs NF-5.5) | Scope decision (§6 item 5); supervisor examples all Indonesian |
| 15 Jul 2026 (J3 SRS reconciliation) | Lecturer-facing only: students passive, no student/leadership dashboards or full analytics suite (vs SRS §4.3/4.4, PF-7) | Q&A 14 Jul D1 (system for dosen); the coordinator dashboard covers the required reporting |
| 16 Jul 2026 (v1.4 data files) | SiPProp source = `Data Sipprop.xlsx`, not PDF; **no PBB1/supervision-count column** (vs v1.0 §2 expecting a PDF with Supervision Count) — load derived from assignments instead | Actual supervisor-provided data inspected; xlsx is clean & structured |
| 16 Jul 2026 (v1.4 data files) | Sidang slots are **discrete date × session (1–4) × room**, not continuous clock time; each sidang has 2 supervisors + 2 examiners | Matches the real manual workbook `2526-1_Proses Penjadwalan Sidang.xlsx` |

## 6. Open questions
Supervisor-decision items stay in DEVELOPMENT_PLAN §0c — referenced here, never decided here: rooms (FR-J3-06 ← §0c#1), calendar titles scope (FR-J8-11/12 ← §0c#2), supervisor ≠ examiner (FR-J3-05 ← §0c#3), quota vs equalization default (FR-J3-04 ← §0c#4). Team-level items raised while writing this SRS (✅ = resolved by team decision, 15 Jul 2026):

1. ✅ **Web authentication** — RESOLVED (team decision 15 Jul 2026): reuse the same Google/Microsoft OAuth as web login (one identity system for calendar connect + web); magic link via campus email as fallback for lecturers who have not connected yet. Reflected in FR-J8-02/10 and §4 screens.
2. ✅ **Eval metric operationalizing "≥90% extraction accuracy"** — RESOLVED (team decision 15 Jul 2026, sharpened v2.0): eval rows tagged *common* vs *hard* (committed 17 Jul: 16/45); gate = intent ≥90% AND slot-field ≥90% on the common subset; exact match secondary. **Supervisor sign-off on the tag list moves to BEFORE the M1 exit measurement** (was "at reporting time") and the common subset grows to ≥30 — at n=16 the gate already passes today, so it can't yet measure the M1 work (REVIEW v2 N2). Reflected in FR-J8-07 and NFR-05.
3. ✅ **Aggregation precedence rule** — RESOLVED (team decision 15 Jul 2026): busy-wins over stated availability (safe default, consistent with zero double booking), with an explicit lecturer override that beats calendar busy and is audit-logged. Reflected in FR-J4-02.
4. ✅ **RESOLVED (v1.7):** negotiation round bound = 3; relaxation ladder proposes **one rung at a time** (order R1–R5); min-gap default = 30 min (changeable). Reflected in FR-J4-05/06, FR-J3-10.
5. ✅ **Bot interaction language** — RESOLVED (team decision 15 Jul 2026): formal Indonesian by default; mixed-EN input accepted in extraction (the eval set is already mixed ID/EN). Register specified per message in MESSAGE_CORPUS.
6. ✅ **4th KK — RESOLVED (v1.4/v1.5/v1.9):** 3 KK only (CITI, DSIS, SEAL) — data + faculty website + team confirmation. No 4th KK exists.
7. ✅ **SiPProp column structure** — RESOLVED (v1.4): actual columns are `kode_dosen, nama_dosen, kontak, topik, deskripsi` (no PBB1). FR-J3-02 updated.
8. **Sidang composition (P1/P2/PJ1/PJ2)** — data (v1.4) **confirms** 2 supervisors (P1, P2) + 2 examiners (PENG1, PENG2), supervisor ≠ examiner enforced. Still **feeds §0c#3** for the remaining rules (min/max examiners, KK composition) — supervisor to lock.
9. ⚠️ **REOPENED (v3.0):** notification changed from ICS-attachment to **Google Calendar invitation** (Pak Rifki prefers the invitation — appears directly, "lebih humanly"). **Verify invitation-vs-ICS behaviour before finalizing** (Rifki: "cek dulu"). Examiner confirmation still via accept/decline on the invitation + objections to Bu Mita.
10. ⚠️ **NEW (v3.0) — dosen adoption/onboarding risk:** the bot can only auto-remind a dosen who has **already logged in + linked Telegram**; a never-logged-in dosen can't be reached by the bot → **needs a socialisation plan** + a "dosen never logged in" journey (USER_JOURNEY). Bu Mita is the primary user (Manager role); dosen are lighter participants who respond to proposals.
10. ✅ **Topic data source** — RESOLVED (v1.4): use `Data Sipprop.xlsx` directly (clean, structured). Supersedes the PDF→CSV path and the SRS §14.6 pointer. FR-J3-02 updated.

## 7. Traceability index
Where each FR appears outside this SRS (verified 15 Jul 2026 — regenerate after any FR change). Journey shorthand: **T** = Lecturer via Telegram, **O** = Calendar OAuth, **S** = Structural meeting, **C** = Coordinator sidang, **R** = Lecturer receives assignment (step numbers / table). "—" = deliberately absent, reason in Notes; task-level coverage lives in DEVELOPMENT_PLAN §6 (M1–M5 detail).

| FR | ARCHITECTURE | MESSAGE_CORPUS | USER_JOURNEY | Notes |
|---|---|---|---|---|
| FR-P-01 | §1, §3 (`availability`) | §1, §7 | T6, O4 | |
| FR-P-02 | §1 (Ollama row), §5 | — | — | Invisible platform constraint; verified by egress review, not a story |
| FR-P-03 | §1, §2 | — | — | Internal (`.env`-only model name) |
| FR-P-04 | §2, §4 (commit gate) | §1–§4, §7 | T5, S6 | |
| FR-P-05 | §3 (`audit_log`), §4 | §5 (+ resolutions of §1–§4) | T6, S7 | |
| FR-P-06 | §1 (Hermes row), §4 (state machine) | — | S2 | Infrastructure guarantee, no user copy |
| FR-P-07 | §1 (api row) | — | — | New (v1.8, external review) — role checks = FastAPI dependency in apps/api; no user copy |
| FR-J8-01 | §2 | §1 | T3 | |
| FR-J8-02 | §2, §3 (`telegram_links`) | §5 | T1–T2 | |
| FR-J8-03 | §2 | §6 | T4 | |
| FR-J8-04 | §2 | §6 | T4 | |
| FR-J8-05 | §2 | §2, §6 | T4 | |
| FR-J8-06 | §1, §2 | §9 | T4 | |
| FR-J8-07 | §1 (eval harness), §6 | — | — | Eval gate, no user copy; work = DEVELOPMENT_PLAN M1.7 |
| FR-J8-08 | §1, §2 (note), §4 | §2 | — | Internal guarantee, not a journey step |
| FR-J8-09 | §2 | §1, §2 | T5 | |
| FR-J8-10 | §1 (web row) | §7 | O5 | |
| FR-J8-11 | §1, §3 (`calendar_accounts`, `calendar_events.title_enc`) | §8 | O1–O6 | Titles read + encrypted (v1.6) |
| FR-J8-12 | §1, §3 (`calendar_events.jenis`) | §8 (classification note) | O4 | **Active** (v1.6): penelitian/kampus/abdimas |
| FR-J8-13 | §1, §4 (both diagrams) | §2 | S4 | |
| FR-J4-01 | §4 (both diagrams) | §3, §4 | S3, C table | |
| FR-J4-02 | §3 (`availability`), §4 | §7 | O5, S2 | |
| FR-J4-03 | §1 (solver row), §4 | — | S3 | Internal (stateless API contract) |
| FR-J4-04 | §3 (`slot_proposals`), §4 | §2 | S3 | |
| FR-J4-05 | §4 | §2 | S4 | |
| FR-J4-06 | §4 | §2 (edge), §3, §4 (edge) | S5, C table | |
| FR-J4-07 | §1 (SMTP row), §4 | §2, §3, §4 | S7, C table, R2 | |
| FR-J4-08 | §3 (`scheduling_requests`) | §3 (edge) | S1 | |
| FR-J4-09 | — | — | — | Process FR (measure before building); home = DEVELOPMENT_PLAN §6 M3 task 1 |
| FR-J3-01 | §3 (`topik_proposal`, `sidang_assignments`), §4 | §4 | C table, R3 | |
| FR-J3-02 | §1 (api row), §3 (`sipprop_imports`) | §4 (import validation) | C table | |
| FR-J3-03 | §4, §6 | §4 | C table | |
| FR-J3-04 | §1, §3 (`sidang_examiners`), §4 | §4 | C table, R3 | |
| FR-J3-05 | §3, §4 | §4 | R3 | |
| FR-J3-06 | §3 (`rooms`), §4 | §4 | C table | |
| FR-J3-07 | §1, §3, §4 | §4 | C table, R1 | |
| FR-J3-08 | §5 (bge-m3 row) | — | — | Stretch (Could) — never a milestone blocker |
| FR-J3-09 | §1 (solver row), §3 (`dosen_preferensi`), §4 (SOLVE box) | §7 (form preference) | C table | New (J3 SRS PF-2.6/4.3) — soft objective term, never a hard constraint |
| FR-J3-10 | §1 (solver row), §4 (SOLVE box) | §4 (min-gap line) | C table, R3 | New (J3 SRS PF-4.6) — relaxable, never below zero double booking |
| FR-J3-11 | §1 (Hermes + SMTP rows), §4 (NOTIF box) | §4 (reminder beat) | R5–R6 | New (J3 SRS PF-6.4); reuses §7#5 cron + FR-J4-07 |

## 8. Source reconciliation — J3 SRS v1.0 (24 Sep 2025)
The Judul-3 SRS (the supervisor's original standalone spec, predating the 3-judul merge) reconciled against SIJADWAL-AI on 15 Jul 2026. Disposition of every requirement group — **covered** (existing FR), **new** (added this pass), **deviation** (§5), or **open** (§6 / DEVELOPMENT_PLAN §0c). No supervisor decision was invented; cross-module coverage (J8 input, J4 solver) is named where the SRS requirement is not J3-owned.

| J3 SRS item | Disposition in SIJADWAL-AI |
|---|---|
| PF-1.1–1.5 lecturer expertise-topic management | **Deviation** (§5): data from SiPProp import (FR-J3-02), not self-input; field categorization = KK (FR-J3-01) |
| PF-2.1 admin sets sidang date range | Covered: FR-J3-03 (1–2 wk window), FR-J3-07 |
| PF-2.2–2.4, 2.7 lecturer availability input | Covered (J8): FR-J8-10 (form), FR-J8-01 (Telegram), FR-J8-11 (calendar) |
| PF-2.5 conflict detection | Covered: FR-J4-01 (zero double booking) |
| PF-2.6 time-of-day preference (pagi/siang/sore) | **New: FR-J3-09** |
| PF-3.1 NLP topic analysis | **Deviation** (§5): topic→examiner done by KK heads (human recommendation, FR-J3-01 v2.8), not NLP/embedding |
| PF-3.2/3.4/5.1 examiner matching + suitability score | Covered: FR-J3-01, FR-J3-08 (embedding, stretch) |
| PF-3.3 examiner history for similar topics | Folded into FR-J3-08 (advisory signal); no historical data until the system runs |
| PF-3.5 admin override of recommendation | Covered: FR-J3-07 (approval), FR-J4-06 R5 (override) |
| PF-4.1 optimize on all parties' availability | Covered: FR-J4-02 (aggregation) + FR-J4-01 |
| PF-4.2 workload distribution | Covered: FR-J3-04 |
| PF-4.3 lecturer preference | Covered: FR-J3-09 (new) + FR-J4-05 (negotiation) |
| PF-4.4 reallocate on sudden change | Covered: FR-J3-07 scoped re-approval (MESSAGE_CORPUS §4) + FR-J4-05 re-solve |
| PF-4.5 no simultaneous sidang (different rooms) | Covered: FR-J4-01 + FR-J3-06 (room double-booking) |
| PF-4.6 minimum gap between a lecturer's sidang | **New: FR-J3-10** |
| PF-4.7 room-usage optimization | Covered/OPEN: FR-J3-06 (rooms ← §0c#1) |
| PF-5.2/5.6 schedule recommendation + alternatives | Covered: FR-J4-04 (ranked), FR-J4-06 (ladder) |
| PF-5.3 justification for recommendations | Covered: FR-J4-04 explanations + deterministic/auditable principle (#3) |
| PF-5.4 admin tunes recommendation params | Covered: FR-J3-04 config flags |
| PF-5.5 learn from past patterns | **Deviation** (§5): deterministic solver, no self-learning |
| PF-6.1/6.2 schedule + change notifications | Covered: FR-J4-07 (Google Calendar invitation) + scoped re-approval |
| PF-6.3 attendance confirmation | Covered (v2.1): invitation accept/decline confirmed sufficient (§6 item 9 resolved); objections via coordinator |
| PF-6.4 reminders H-7/H-3/H-1 | **New: FR-J3-11** |
| PF-6.5 recipient channel choice | Covered: FR-J4-07 (email) + Telegram relay (FR-J8) |
| PF-7 reporting/analytics | Covered (subset): coordinator dashboard (screen 4, FR-J3-07); full analytics = **deviation** (§5) |
| §3 P1/P2/PJ1/PJ2 composition | **Open** (§6 item 8 → §0c#3); FR-J3-05 assumes supervisor ≠ examiner |
| §4.3/4.4 student & leadership dashboards | **Deviation** (§5): lecturer-facing system (§1) |
| NF-2/NF-4 scale (100 users, 500+/sem, 3-mo) | **Deviation** (§5): faculty scale, 1–2 wk window |
| NF-5.5 three-language UI | **Deviation** (§5): Indonesian + mixed-EN input |
| NF-7 explainable AI | Covered: deterministic solver (#3) + FR-J4-04 |
| §14.6 topik_proposal_dosen.xlsx + Scholar | **Open** (§6 item 10): reconcile with the SiPProp-PDF source |
