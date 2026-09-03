# SiTa Development Plan

**Integration of Judul 3, 4, 8** · Single source of truth for decisions. Every change = a changelog entry with its reason.

---

## Changelog

### v4.3 (25 August 2026) Login via SiTa Bot Telegram built on BOTH sides of the split

The two-apps-one-repo layout gained its second working bridge. `apps/web-api` merged from Hafid's branch did NOT carry the server-to-server verify endpoint that `WEB-TELEGRAM-SINKRON.md` §5 described as done — that lived only in the `web-login-sita` worktree. It is now implemented inside this repo, matched against `apps/api/app/login_web.py` as the fixed contract.

**1. New module `apps/web-api/app/sita_login.py` plus table `sita_login_challenges`.** Challenge token and browser token stored as hashes; expiry `SITA_LOGIN_MINUTES` (default 5); one-time consume. The bot-facing endpoint keeps the exact path, header (`X-SiTa-Token`) and body of `login_web.py`, and its errors are deliberately `{"detail": ...}` at top level — NOT the app error envelope — because `login_web._kirim` forwards that sentence verbatim to the waiting lecturer. Fail-closed: empty `SITA_SERVICE_TOKEN` means the endpoint answers 503 to everything.

**2. Decision recorded: NO account provisioning on the web side.** When neither `users.lecturer_code` nor email matches what the bot reports, verify returns "akun belum dibuat admin" and creates nothing. Accounts belong to the admin, not to a click. A challenge started while already logged in (profile page) binds to that account and wins over whatever code the message carries.

**3. Frontend: one component, two pages.** `SitaBotConnect` drives challenge → deep link `t.me/<bot>?start=web_<token>` → status polling → session exchange. LoginPage gains "Masuk lewat SiTa Bot Telegram"; the profile button label changed from "Mulai dari Bot Telegram" to "Sambungkan ke SiTa Bot Telegram" and now runs this flow instead of a bare t.me link (event-flow test updated accordingly).

**4. Root `.env`:** `WEB_API_URL`, `WEB_API_TOKEN`, `SITA_SERVICE_TOKEN` added (the last two share ONE value by design) and documented in `.env.example`. The duplicated `SITA_TELEGRAM_BOT_TOKEN` (identical value to the dosen bot token) is now commented out per `WEB-TELEGRAM-SINKRON.md` §3.1 — running web-api's `telegram_polling.py` beside `bot_dosen` would steal updates 409-style.

**5. Verified:** `pytest apps/web-api/tests` 36 passed including 10 new `test_sita_login.py` cases mirroring `login_web._uji`; vitest 67 passed; `tsc -b` and eslint clean.

### v4.2 (29 July – 2 August 2026) Stages 1–6 built. Schema changed without a PR. Four TANYA closed.

This entry is late, and its lateness is itself the finding. Six days of building happened between v4.1 and here, several decisions touched shared files, and none of it was written down until now. Principle 8 exists because supervisor decisions have flipped between days; it protects against exactly the situation where the only record of why `models.py` looks like this lives in one person's head.

**1. `models.py` changed substantially, outside the PR + 3-day-meeting rule.** It is a shared file and CLAUDE.md says shared files change only via the app owner and ratification. What changed: a new `verifikasi` table (pending Telegram-to-lecturer claims); `dosen.status_kepegawaian` now populated and `dosen.urutan` added; `StatusJadwal` gained `disetujui`; every timestamp default moved from the database clock to the application clock. **This needs ratification, not just reading.** Recorded here rather than quietly kept, because the alternative is the next person discovering it by confusion.

**2. `StatusJadwal.disetujui` is a state the diagram does not have.** `alur-jadwal.md` section 11 goes MENUNGGU_APPROVAL to DIBLAST on approve, collapsing approval and sending into one act. Section 7 item 6 and section 8 item 1 read as two acts, and approving 483 sittings while messaging every lecturer in the same keystroke is not something to do by accident. So approval opens a gate and blasting walks through it. **Deviation from the guiding document, deliberate, needs ratification.**

**3. A transition bug that made approval impossible.** `setujui()` moved a schedule INTO `menunggu_approval`, so "approve" left it in a state whose name says it still needs approving, and the same function then refused to approve it again because it was already waiting. The transition was correct for the write step and wrong for the approve step: writing to the sheet is what puts a sitting in front of the admin. Found by the admin testing on Telegram, not by us.

**4. TANYA-10 answered: one message per sitting, not a recap.** The recap form was built first, on the reasoning that a flood of messages was the more dangerous of two undecided options. The admin decided per-sitting on 31 July and it was reversed. Per-sitting also makes the .ics natural, since one recap message would have to carry several calendar files. The spam concern does not disappear by being overruled, so messages go out oldest-sitting-first; a lecturer with eight sittings reads a schedule rather than a burst.

**5. TANYA-7 answered: session 3 follows the Excel, 13.00-14.30.** The meeting notes ("11 - 13 40") are set aside. No code change; this is what the system already used.

**6. TANYA-14 answered, and TANYA-15 falls with it.** The `DATA DOSEN` tab is now the single lecturer master: KODE, NAMA PEGAWAI FULL GELAR, PROGRAM STUDI, Pendidikan Terakhir, Kelompok Keahlian Baru, JFA, Email, Status. One source per semester, imported fresh each period, so the nine lecturers whose JFA disagreed between two files have nothing left to disagree with.

**7. Sheet restructured to six tabs, found by prefix, one semester per spreadsheet.** Tab names now carry the term, and the admin hands over a new sheet link every semester. Tabs the bot writes keep the admin's own spelling: the real sheet says `DISTRIBUS DOSEN`, missing an I, and writing to the canonical name would orphan her tab beside a near-twin.

**8. Rule C8 built, which is why the Status column exists.** A lecturer who neither supervises nor examines has to have their status checked. The report names the cause per person, because a zero from never being listed as a candidate is a data problem while a zero on someone marked non-active is expected. `DISTRIBUSI DOSEN` now lists every active lecturer in DATA DOSEN order including the zeroes; it previously hid exactly the people C8 exists to surface.

**9. Lecturer identity now proven by email, not by knowing a code.** Three-letter codes sit in a spreadsheet many people can open. Anyone who knew a colleague's code could answer on their behalf, and the real lecturer would find out by being scheduled on a day they had blocked. Phone numbers vanished from the sheet on 30 July, so email is the only channel left that can prove ownership. Codes expire in 15 minutes, attempts are counted, and repeat requests are throttled.

**10. The availability tab is two-way.** `SumberKetersediaan.manual` had been in the schema from the start with nothing writing it. Some lecturers will never use Telegram, and the admin needs to enter an answer for them. A lecturer's own confirmed answer always wins over an admin cell; conflicts are reported, never silently overwritten.

**11. "Why" questions belong to tools, not to the model.** Asked why a lecturer's load was 8, the bot said the tool does not explain. Asked why a blast covered 11 lecturers out of 13, it invented an explanation. The persona forbids the model from computing, and that rule is right: it invented ten students, a spreadsheet tab, and stale numbers on day one. What was missing is that every "why" here has a deterministic answer in the database. Hence the `jelaskan` tool. **The fix for a model that guesses is a tool that looks up, not a freer model.**

**12. Tool count is a real constraint, and it was approached.** TANYA-1 recorded that at 25 registered tools Hermes ignored the task entirely. After stages 5 and 6 the list hit 22. Six status reports were merged into one `status(bagian=...)`, bringing it to 17.

**13. Test isolation, after the self-tests destroyed real data twice.** They ran against the same SQLite file the admin bot reads: two fixture lecturers stayed behind and made the bot report 15 lecturers where the import reported 13, and the importer own test wipes every `Periode` row, taking the collected availability with it.

**14. Timestamps unified to the application clock.** SQLite `func.now()` is UTC while every other timestamp came from `datetime.now()`. Audit rows read 09:45 for something that happened at 16:45, and any comparison across the two families was silently seven hours wrong.

**15. TANYA-23, 24, 25 opened, and TANYA-23 blocks 226 of 483 students.** Rules C2 and C6 both need the previous semester plotting history, and it has no route into the system. Three options with their consequences are in `alur-jadwal.md` section 3c. Dummy history generated meanwhile so the import path can be built before the real file arrives.

**16. Cross-app note for J4.** `apps/solver` was not edited, but its input contract is shaped by `bangun_input` in `apps/api`, which changed. Under the v1.8 cross-app rule this needs J4 eyes before any merge.

**17. Unresolved contradiction, stated rather than hidden.** Principle 1 forbids sending lecturer data to cloud LLM APIs. The NLU fallback currently calls OpenRouter, so the code contradicts the principle for the 23 percent of answers the rules cannot parse. This was raised on 28 July, Pak Rifki deferred pending a written document and two other opinions, and no decision exists. The principle stands until one does. Worth knowing: the answers that fail the rules are disproportionately the sensitive ones, including pregnancies, hospital appointments, and family funerals.

**Still open, all for Bu Mita:** TANYA-2 (SIPETA export format, blocks stage 7 entirely), TANYA-13 (dispute scenario list, still the largest gap), TANYA-23 (plotting history route), plus TANYA-18, 20, 21, 22 from v4.1.

---

### v4.1 (28 July 2026) `alur-jadwal.md` moved into git. Conversation layer specified.

**1. `alur-jadwal.md` is now committed at the repo root**, reversing the v4.0 rule that kept it outside git. Reason: every `docs/*.md` file names it as the source of truth, so leaving it untracked meant the team could read a derivative without being able to read what it derives from, and its history was lost. It stays Indonesian and stays owned by Iqbal. `docs/DOC_STANDARD.md` updated accordingly.

**2. Dispute is a conversation, not a flag.** A dispute alone says the current slot is wrong but not which slot is right, so re-solving on it is guessing. The bot now asks back for the reason and for new availability, parses the reply with the stage 2 parser, echoes it, and only then re-solves. This is a small availability collection scoped to one lecturer, not new machinery. See X-01b, X-01c, and `alur-jadwal.md` section 9. Open: TANYA-18, whether that availability applies period-wide.

**3. Off-script and complaint handling (K-01 to K-05).** A message like "ah ini jadwalnya jelek saya gabisa, ngapain sih pakai bot segala" carries a real dispute inside a complaint, and the generic fallback would discard it. The bot routes on the intent, never argues, and always offers the admin. **K-01 is the load-bearing rule: the model may generate warmth but never a claim about system state.** A hallucinated "sudah saya ubah" costs a defence nobody attends, and the failure stays invisible until the day itself. This does not change if the model gets better, because the downside is unbounded and the upside is a slightly nicer sentence. Open, TANYA-19.

**4. Admin free conversation drafted, not approved (G-01 to G-05).** Marked draft on purpose. Its scope depends on how much Bu Mita actually wants to do by chat rather than in her sheet, and nobody has asked her (TANYA-20). One rule is already fixed: **G-02, a chat command that changes the schedule runs through the solver and the checker, never a direct write**, because a manual move can create a clash the admin cannot see.

**5. Why the lecturer and admin surfaces differ** is recorded in SPEC 12.3. The dividing question is not model capability but who discovers an error and when. Admin mistakes surface in the same minute and she approves everything before any lecturer is contacted; lecturer mistakes surface on the day of the defence. Cheap, visible errors are where model latitude is worth spending.

**Still open, all for Bu Mita:** TANYA-13 (full dispute scenario list, still the largest gap), TANYA-18, TANYA-20, TANYA-21, TANYA-22. Best sent as one batch.

---

### v4.0 (23-27 July 2026) FULL PIVOT: admin-centric Telegram + solver. Docs rewritten from scratch.

Source: offline meeting with Pak Rifki and the scheduling admins (Bu Mita and team) on 23 July, plus the TANYA-1 test executed 27 July. This entry is a **hard reset of the product**, not an amendment. Everything from v1.0 to v3.0 described a different system.

**The system we are actually building now** is specified in `alur-jadwal.md` (Indonesian, kept at repo root as the human-facing foundation, owned by Iqbal). All `docs/*.md` files are English derivatives of it, written for development work. If the two ever disagree, `alur-jadwal.md` wins and the docs get fixed.

**1. New product shape (7 stages).** Admin sends all data to the bot via Telegram (Google Sheet link or files). Bot blasts availability questions to all lecturers plus reminders. System builds the schedule from availability, the candidate-examiner list, and the rules. Schedule is written into the Google Sheet, admin reviews and approves, and can edit by chat or directly in the sheet. Bot blasts the schedule to each lecturer with Accept and Dispute buttons. Accept sends an .ics to the lecturer's email; Dispute triggers a replacement search, admin re-approval, and a re-blast to affected lecturers only. Final schedule is exported in SIPETA format.

**2. TANYA-1 answered by measurement, not opinion. Hermes cannot schedule. Use CP-SAT.**
Full report and reproducible scripts in `hermes-test/`. Judge is plain code, not an LLM, and was itself tested with 15 injected violations. All three test cases were proven solvable before Hermes was tested.

| Case | Hermes Agent, correct | Hard violations | CP-SAT solver |
|---|---|---|---|
| A (10 students) | 0 of 10 | 10 | 0 violations, 0.0 s |
| B (40 students) | 0 of 40 | 40 | 0 violations, 0.1 s |
| C (120 students) | 1 of 120 | 127 | 0 violations, 2 s |

Solver scales to 273 students (all usable rows across three KK) in 11.5 s, OPTIMAL.

Three findings that close the question permanently:
- **Repair loops do not converge.** Given the exact list of violations (lecturer, date, session, NIM), no configuration improved to zero across three attempts. One got worse (33 then 42 then 56), one returned byte-identical output. This kills the "LLM drafts, code corrects" architecture, not just the "LLM schedules alone" one.
- **Per-row rules are fine, global rules collapse.** Rule C3 (P1 minimum academic rank) had zero violations across every model and configuration, because it is checkable one row at a time. Everything requiring a view of the whole schedule (lecturer clash, room clash, unavailability, completeness) failed badly.
- **Hermes Agent performed worse than calling the same model directly.** Scheduling instructions were about 3 percent of context; the rest was Hermes system prompt (17.6 KB) and 25 tool schemas (46 KB). In one attempt Hermes created a Hello World `main.py` instead of scheduling; in another it replied with a directory listing. **Lesson beyond scheduling: when Hermes must obey a strict output format, cut its toolset.**

**Architecture decision (locked):** Hermes owns Telegram, blast, reminders, free-text reading, buttons, cron, and talking to the admin. CP-SAT owns scheduling entirely. Validation scripts reject bad data before the solver. Google Sheet is the admin's surface.

**3. Team decisions (Iqbal, 27 July).**
- **Repo: continue this one.** Old docs archived to `docs/archive/v3-pra-pivot/`, not deleted.
- **One team, four work tracks** (was three separate judul groups): Solver (Hafid, Arya), Rules and data (Fairuz, Galuh), Bot and Telegram (Iqbal, Ridwan), Language and messages (Fajri, with Bu Florita). Cross-group PR approval rules from v1.8 are dropped as pure overhead.
- **TANYA-4 answered: normal bot, lecturers press Start first.** No userbot, no blasting to phone numbers. Lecturers link once by sending their KODE DOSEN. Consequence: onboarding flow needed, plus a "never linked" list the admin chases manually.
- **Structural meeting scheduling (former judul 4) is out of scope.** It was not raised at all in the offline meeting. Recorded as a scope change to raise with Pak Rifki explicitly, since it affects the academic framing for two team members.
- **Docs language stays English** even though `alur-jadwal.md` is Indonesian, because development will be largely AI-assisted and English produces better results.

**4. Schema unlocked.** The 20-table schema locked at M0 (v2.4) was designed for the old product and no longer fits. It is formally unlocked and will be redesigned in the new `ARCHITECTURE.md`. The `/solve` contract v0 is likewise superseded. Tables that survive in some form: `dosen`, `telegram_links`, `sessions`, `rooms`, `audit_log`.

**5. Data quality blockers found during the TANYA-1 test.** Details in `hermes-test/CATATAN-DATA.md` and in the new `DATA_SOURCES.md`. The severe ones:
- **74 of 242 lecturer codes have no academic rank (JFA) in any source file.** Rule C3 cannot be evaluated for them. This caused 64 student rows to be dropped from the test set. Blocker, tracked as TANYA-14.
- **9 lecturers have conflicting JFA between two sources** (FFT and EDF read `NJAD` in one sheet and `Lektor` in another, which flips their eligibility as P1). Needs an authoritative-source decision, tracked as TANYA-15.
- **CITI candidate-examiner columns contain student status text**, 36 cells reading `pengganti sidang` plus `sks kurang` and `Sudah sidang`. Naive parsing reads these as lecturer codes.
- One student (NIM 1301229003) has the same person as Pembimbing 1 and 2, which alone makes the whole instance infeasible.
- SEAL sheet columns are shifted by one relative to CITI and DSIS. Read by header name, never by position.
- Rooms sheet has 26 rows but 25 unique rooms (TULT 1701 duplicated).
- Correction to our own vocabulary: the lowest rank value in the files is `NJAD`, not `NJFA` as previously written.

**6. Also dropped by this pivot:** React web dashboard, crab.fit form as the primary availability path, per-lecturer calendar OAuth, reading lecturer calendars, the 24 GB GPU VM. Hermes model config must come down from `qwen3-8b-64k`, which does not fit in 8 GB VRAM and timed out at 30 minutes on a small task.

**7. Open questions** are tracked in `alur-jadwal.md` section 14 as a numbered TANYA list, currently TANYA-2 through TANYA-17. TANYA-1 is closed by this entry.

Files touched: all of `docs/`. Archived to `docs/archive/v3-pra-pivot/`, SPEC, ARCHITECTURE, USER_JOURNEY, TECH_STACK, MESSAGE_CORPUS, RAG_CORPUS_SOURCES. Rewritten from scratch afterwards. Kept: DEVELOPMENT_PLAN (this changelog is continuous), DOC_STANDARD, BASELINE_MANUAL.

### v3.0: 22–23 July 2026 (Pak Rifki meeting, Google pivot + Google-Sheet I/O + flow reversal, doc cascade)
Source: **KP MEET 22 Jul** (1h26m, transcript on file) + the text-form audit `AUDIT_MEET_22JUL_1.md` (validation-in-text FIRST, per Pak Rifki's instruction, "validasi konsepnya dalam bentuk teks dulu, jangan langsung perbaiki"). **This entry + the doc cascade update the MD only: NO code implementation yet** (Rifki, "ubah MD dulu"). Three changes touch **LOCKED** artifacts (schema `provider` enum, `/solve` candidate field, notification path) → those code changes wait for PR + 3-day meeting; the docs here record the intent. Offline clarification session set for Thu.

**A1. Microsoft OUT → Google (reverses v2.1 #5 entirely).** Iqbal confirmed with IT ("Puti"): the Telkom MS tenant **blocks** the calendar/email connection ("kebaca semua email/kalender" → tenant policy). So, **Google Calendar + Google Sheet**, Microsoft dropped. Consequence: **reading dosen calendars is dead** (dosen are on MS, blocked) → dosen availability now comes from **Telegram + form only**, not calendar sync. Kills FR-J8-11 as an availability *source*; the MS admin-consent escalation is now MOOT. Cut ladder C1 (v2.1 "cut Google, ship MS-only") is **void**.

**A2. Data exchange = Google Sheet (shared link), not upload/dashboard + email/ICS.** Bu Mita's existing Excel *represents her whole job*; the system must **read her sheet, solve, and write the schedule BACK into the same Google Sheet**: not force a new dashboard/DB re-entry. Flow, Bu Mita sends the Sheet link to the Telegram bot → Hermes works → result written into that Sheet → bot pings "selesai". **Output schema = the real `publish-s1if` columns** (NIM · Nama · Judul · Pemb1 · Pemb2 · Penguji1 · Penguji2 · Tanggal · Waktu · Ruang · Skema). DB + solver still exist internally (guarantee zero-bentrok); the Google Sheet is the **I/O surface for Bu Mita**.

**A3. Notification = Google Calendar INVITATION, not ICS attachment ⚠️ PENDING VERIFICATION.** Rifki found ICS must be clicked to land in the calendar; he prefers a calendar *invitation* (appears + notifies directly, "lebih humanly"). Mechanism: one **dedicated email account** (familiar name e.g. "Penjadwalan Sidang", held by Bu Mita) that **invites** the dosen (works cross-platform to their Outlook). Rifki explicit, "cek dulu, jangan langsung percaya" → mark PENDING until the team verifies ICS-vs-invitation behaviour. Reopens SPEC §6 item 9.

**A4. Hermes model 8B → 4B + tuning.** qwen3:8b (Hermes tool-calling) is too slow (~45 s–2 min/message). Rifki: drop 8B, use **3–4B**, learn **prompt/hyperparameter tuning** (state goal/input/output/process), thinking vs non-thinking per need. → the M5 **24 GB GPU VM / gemma-31B plan (v2.5) is likely unnecessary**. (NLU stays qwen3:4b.)

**A5. Infra = each member registers an Azure Ubuntu server** (not one 24 GB GPU VM). Everyone provisions an **Ubuntu server** (not Windows); the team then picks which/how-many servers to deploy on. Combined with A4 (4B model) → no single big GPU VM needed. Supersedes §0c#9/#10 + v2.5's "one PAYG GPU VM".

**B1. Flow reversal: system proposes first, dosen confirm/adjust** (Ridwan → Rifki "Yes"). Bu Mita inputs the Sheet → Hermes **builds a proposed schedule first** → sends the proposal to each dosen via Telegram (≤3 rounds) → **match = done**; **no match → send a crab.fit form** to fill availability → re-match. So the *primary* journey is propose-first, not availability-first (the negotiation machinery FR-J8-13/FR-J4-05 already exists. This is a framing change).

**B2. Two examiner scenarios (formalize).** **S1 (normal):** the KK-head candidate list exists (in the Sheet/SKTA) → solver just matches schedules (SPEC v2.8 FR-J3-01 already right). **S2 (contingency):** no candidate list, OR a candidate is unavailable/swapped by Bu Mita → the **agent finds an examiner from the TA judul** (reads the doc, understands context, agentic, NOT the bge-m3 pipeline). → **FR-J3-08 is NOT dropped**; reframe from "embedding stretch" to "agentic contingency examiner-finder".

**C1. Remove "demo" framing.** Rifki: "enggak usah ada demo, hapus." BUT DEMO_CASES holds the **verbatim bot copy** = the "corpus kata-kata" Rifki+Florita call essential (D2). So, **rename `DEMO_CASES.md` → `MESSAGE_CORPUS.md`**, keep the verbatim ID+EN copy, drop the "demo scenario" framing + all "DEMO §X" references; update DOC_STANDARD (no DEMO requirement) + traceability.

**D (new items):** D1 notification-summary agent (future/out-of-MVP) · D2 **bilingual (ID+EN) bot copy, PIC = Bu Florita** ("wording") · D3 Notion for timeline/ownership · D4 tooling: Opus for MD plan/validation, Sonnet for coding · D5 actions, everyone registers Azure Ubuntu server; Bappenas presentation + Thu class-video (admin).

**H2 (Excel-locked data-model corrections):** candidate examiners **up to 6 + 2 cross-KK columns** (not "1–5"); the real master dosen file = **`Dosen FIF25725` (161 dosen, 8 prodi, has Prodi + JFA)**, broader than `Data Sipprop.xlsx` (112): reconcile the authoritative dosen source; add **`dosen.jfa`** as a candidate column (confirm if academic rank limits examiner eligibility); output schema = `publish-s1if`; dosen email absent from these files (reinforces the email gap → OAuth login / separate import).

**H3 (Bu Mita risks):** **dosen adoption/onboarding risk**, the bot can only auto-remind a dosen who has already logged in + linked Telegram; never-logged-in dosen can't be reached → needs a socialisation plan + a "dosen never logged in" journey. Structural = free-slot dashboard idea (still pending Rifki, §v2.8-I).

**LOCKED-pending (PR + 3-day meeting; code unchanged this pass):** `calendar_accounts.provider` enum (drop microsoft), `/solve` `candidate_examiner_dosen_ids` (accept up to 6 + cross-KK), notification path (invitation).
Files touched: DEVELOPMENT_PLAN.md · ARCHITECTURE.md · SPEC.md · USER_JOURNEY.md · TECH_STACK.md · DEMO_CASES.md→MESSAGE_CORPUS.md · DOC_STANDARD.md · RAG_CORPUS_SOURCES.md · README.md.

### v2.8: 21 July 2026 (Bu Mita interview, real sidang process, examiner model corrected, scope widened)
Source: 35-min interview with **Bu Hasmita (Mita)**, the prodi staff who does the manual scheduling (transcript on file), 21 Jul 2026. Attended, Hafid, Arya, Iqbal, Fajri. These are FACTUAL findings about the current process: authoritative. Where they change a LOCKED artifact (schema / `/solve` contract), the change is flagged for the 3-day meeting, not applied unilaterally.

**A. Baseline manual (FR-J4-09, the criterion #6 number is now in hand):**
- **Validation** (berkas mahasiswa) ≈ **3 work days**, SEPARATE and BEFORE scheduling.
- **Scheduling itself** ≈ **up to 1 week**, by **1 staff**, part-time (staff also do non-TA work, ~half a day/day).
- ~100 students (S1 IF). Bentrok **rarely happens**: they already use a dosen-availability form + an Excel with clash-detection formulas → **our value = SPEED, not correctness.** → write to `docs/BASELINE_MANUAL.md`.

**B. Examiner matching: CORRECTED (was our biggest wrong assumption).** It is **NOT** KK-matching by the system. Real flow (two-way with the KK heads):
1. Staff/system **generate a list** (mahasiswa + NIM + **topik** + pembimbing 1&2) → send to **each ketua KK** (3 KK, CITI/DSIS/SEAL).
2. Ketua KK **return a recommendation of 1–5 candidate examiners per student** (by topic/bidang, finer than KK; "ketua KK yang paling tahu"), as an Excel ("PENGUJI 25-26", `calon penguji` + columns **P & K**; candidates **may be cross-KK**).
3. Solver **picks 2** candidates that fit **availability** + supervisor≠examiner + load balance. **Cross-KK candidates usually fill the PENG2 slot**, not PENG1.
→ The system's job is *availability/load matching over a human-provided candidate list*: not topic→KK matching. **FR-J3-01 rewritten. FR-J3-08 (embedding) → drop candidate** (humans do the topic matching).

**C. NEW input: dosen-request (was missing entirely):** a dosen can **request to examine a specific student** (topic fit) via the availability form. Soft-preference input for examiner assignment, **hard vs soft = ask Pak Rifki**. → new FR-J3-12.

**D. Load balancing: CORRECTED (FR-J3-04):** the active goal is **equalization over COMBINED load = (pembimbing count + penguji count)**, with **NO minimum quota**. A dosen with many bimbingan is given fewer nguji. Supersedes the v1.6 "soft-quota / warning threshold" as the *primary* mode (that mode can remain switchable).

**E. Composition: CONFIRMED:** 2 penguji always; **P1 wajib, P2 opsional** (P1 prioritized to attend, P2 = backup); **supervisor ≠ examiner = absolute** ("pasti, enggak boleh"). 4 dosen schedules checked per sidang (P1, P2, PENG1, PENG2). Session = **90 min** confirmed. Volume **100–200/period** confirmed.

**F. Skema → EXCLUDE for MVP:** Reguler / Terjadwal / Terjadwal Khusus have **no scheduling difference** ("dari sisi penjadwalan sama, kecuali HMS"). Definitions kept for reference (Terjadwal = bypass, berkas later; Terjadwal Khusus = LTW/HMS, angkatan tertentu; **HMS = examiners can be cross-prodi**). FR-J3 notes skema is ignored by the M4 solver.

**G. Scope WIDENED: all FIF prodi, not just S1 IF:** sidang covers **every prodi in the faculty** (IF/IT/RPL/…), scheduled in **one run** (shared dosen → avoid cross-prodi bentrok; "satu kali input data, semua prodi"). Consistent with our faculty-level framing. **Design stays prodi-agnostic (already true); how much the KP must DELIVER/demo across prodi = Pak Rifki decision** (timeline-sensitive). Verify with Bu Mita whether `Data Sipprop.xlsx` (112 dosen, 3 KK) covers all FIF dosen.

**H. Data sources: confirmed/refined:** student sidang list from **SiPETA** (faculty app) + **iGracias** (registration) → Excel export. Availability **form** captures the **dates a dosen CANNOT do** (+ examiner requests, per C). Update method, minor → inline edit, major → re-import (provide both). Structural time = a **blocked constraint** (rapim every Wed, tentative per semester), NOT scheduled.

**I. J4 (structural) scope: still vague, escalate:** Bu Mita, structural is a blocked-time constraint for sidang. But J4/judul-3 = "penjadwalan struktural / kebutuhan umum" is "abu-abu banget dari Pak Rifki." Bu Mita's suggestion: a **free-slot dashboard integrated with sidang**; it would also capture other-prodi/unit meetings currently uncaptured (a real value-add). → **ask Pak Rifki: J4 = free-slot dashboard linked to sidang, or a standalone meeting scheduler?**

**J. Files Bu Mita will send** (chase them, gold for J3): panduan TA · proses bisnis penjadwalan · **contoh Excel (data mhs + rekomendasi penguji)** · proses penghitungan sidang.

**Contract/schema impact (for the 3-day meeting, NOT applied yet):** `/solve` `SidangStudent` needs `candidate_examiner_dosen_ids: list[int]` (+ optional `requested_examiner_dosen_ids`), and examiner matching drops KK-as-the-rule; load metric becomes combined bimbingan+nguji. These touch the LOCKED contract → PR + 3-day meeting.

**Escalations to Pak Rifki:** (1) J4 scope (I); (2) all-prodi KP delivery scope (G); (3) dosen-request hard/soft (C); (4) [still open] calendar write-back a/b + "review meeting" analytics.

Applied in this entry: SPEC FR-J3-01/02/03/04/08 + new FR-J3-12; docs reflect reality. Solver contract change parked for ratification.
Files touched: DEVELOPMENT_PLAN.md · SPEC.md.

### v2.7: 19 July 2026 (doc cleanup, not a decision)
1. **CLAUDE.md stale-wording fix (v2.5 cascade miss):** principle #1 and the Commands block still said "Azure GPU VM in dev" / "Hermes runs on the Azure GPU VM": contradicting the v2.5 decision (dev = laptop M1–M4). Corrected; no decision or scope change.
Files touched: CLAUDE.md · DEVELOPMENT_PLAN.md.

### v2.6: 19 July 2026 (release rhythm set; M0 tagged on main)
1. **Release rhythm (team process):** at every milestone exit, `develop` merges to `main` + an annotated tag (`m0`, `m1`, …). `main` = "what is definitely done"; it lagging behind `develop` between milestones is normal. Recorded in CLAUDE.md Git workflow. First application: **tag `m0` pushed** (M0 exit, CI all green incl. the Alembic-vs-Postgres gate). Merged `feature/m0-schema-session` branch deleted (its content lives in develop/main).
Files touched: DEVELOPMENT_PLAN.md · CLAUDE.md.

### v2.5: 19 July 2026 (infra decision LOCKED, laptop for M1–M4, Azure PAYG for M5+)
Source: team decision (Iqbal, 19 Jul) after the Azure-Students GPU block (v2.3) and the infra options review.
1. **M1–M4 development runs entirely on Iqbal's laptop** (RTX 4060 8 GB · i9-13900HX · 16 GB RAM, also the NFR-05 reference machine): deterministic stack + qwen3:4b NLU + Hermes gateway with **qwen3:8b @64K** (the proven spike config). Viable because the thinness rule keeps all logic in apps/api and M1–M4 only needs single-step routing (spike checks 1–4). Known limits recorded, 16 GB RAM → Ollama swaps the two models (latency blips, not breakage); multi-step autonomy waits for the 24 GB model.
2. **M5+ (full orchestration with a gemma-31B-class model, staging 24/7) = Azure PAYG GPU VM (~24 GB), self-funded by Iqbal**: supersedes §0c#9's "Azure Student credit" (cannot host GPU, v2.3) and refines §0c#10. Keep receipts, reimbursement path = the funding proposal when it lands.
3. **ACTION NOW (lead time, not setup, is the long pole):** submit the PAYG GPU quota request immediately, needed approved before M5 starts (±14 Aug).
4. **Docker Desktop install on the dev laptop = M1 prerequisite** (compose postgres + backup service; local `alembic upgrade head` verification alongside the CI gate).
Files touched: DEVELOPMENT_PLAN.md · ARCHITECTURE.md · CLAUDE.md · README.md · TECH_STACK.md · infra/README.md.

### v2.4: 19 July 2026 (schema + /solve v0 DECLARED LOCKED; Alembic initial migration lands; M0 exit)
1. **All three group leads assented in the group chat (19 Jul)** → per governance, `models.py` (20 tables) and the `/solve` contract v0 are **LOCKED**. From here, changes = PR + 3-day meeting, no exceptions.
2. **Alembic initial migration `e193587cce87`** (J8 task, discharged): generated from `Base.metadata`; PostgreSQL DDL verified offline (`--sql` render, 20 tables + `alembic_version`, every enum type created exactly once, partial uniques `WHERE revoked_at IS NULL`, `now()` defaults). Two manual corrections recorded for honesty: shared `kk` enum → `create_type=False` on its second table; autogenerate's bare `Text()` in JSONB prefixed to `sa.Text()`. **CI gains a `postgres:16` service running `alembic upgrade head` as a HARD gate**, real-database verification on every PR (no Docker on the dev laptop, so CI is the mechanical verifier).
3. **`feature/m0-schema-session` merged → `develop`** (branch created per CLAUDE Git workflow; `main` stays releases-only).
4. **Exposed spike bot token revoked** (per pending list, done 19 Jul); replacement lives only in `.env` files, never the repo.
5. `M0_RUNBOOK.md` archived to `docs/archive/` (personal-use guide); README index + phase table updated (**M0 ✅ → M1 🔄**).
Files touched: DEVELOPMENT_PLAN.md · README.md · .github/workflows/ci.yml · apps/api/alembic.ini (new) · apps/api/alembic/ (new) · docs/archive/M0_RUNBOOK.md (moved).

### v2.3: 18 July 2026 (M0 runbook executed: spike verdict, NFR-03 numbers, schema-session objections applied, LOCK pending group sign-off)
1. **Hermes spike verdict (runbook §2) recorded in `infra/README.md`:** capabilities (1)–(4) all ✅ on Iqbal's RTX 4060 laptop (qwen3:8b @64K ctx, local Ollama, zero cloud key). **(5) = admin consent REQUIRED**: Telkom tenant blocks user consent for `Calendars.Read`/`offline_access` (Graph Explorer test, student account; admin-consent workflow exists). Escalation to IT via supervisor needed before demo/production; not a dev blocker. **Azure for Students cannot host the GPU VM** (quota ineligible, "upgrade to Pay-As-You-Go"); infra alternatives under exploration; SKU/$-hr deferred until a 24 GB GPU exists. Production tool-calling model must be ~24 GB class (`gemma4:31b` per Hermes docs), qwen3:8b wanders on multi-step autonomous flows.
2. **NFR-03 CPU numbers (runbook §3) recorded:** i9-13900HX CPU-only, 16-row common subset, thinking ON p50 250.7 s (5/16 timeout) vs thinking OFF p50 6.1 s (field 92%). Decision rule fires: non-GPU machines run thinking OFF for live demos; accuracy gate only on the reference GPU machine (= Iqbal's laptop, now recorded).
3. **Schema-session objections applied to `models.py` (17 → 20 tables): asynchronous session (v2.2 §1 run as async review; groups assented in chat, formal sign-off pending):**
   - J8: `telegram_link_requests` (new), pending bot→web link handoff with token binding (FR-J8-02 security gap, a bare telegram_user_id in a URL is forgeable);
   - J8: `telegram_links` reworked, surrogate PK + **partial** uniques (`WHERE revoked_at IS NULL`) so a dosen who changes Telegram accounts can re-link after revoke;
   - J8: `SyncStatus` += `pending_admin_consent` (direct consequence of spike Check 5);
   - J4: `bookings` + `booking_participants` (new), committed structural/meet slots become SELECT-able (principle #4 requires the double-booking check to never parse JSONB);
   - J3: `sidang_assignments.explanation` column (fixture's per-assignment rationale now has a home);
   - J3: `kk_match` format documented ("+"-joined, e.g. "DSIS+SEAL"); infeasible-response storage documented on `slot_proposals.options`.
   - **Sessions seed times VERIFIED against `2526-1_Proses Penjadwalan Sidang.xlsx` publish-s1if** (sesi 1–4 = 08.00–09.30 / 10.00–11.30 / 13.00–14.30 / 15.00–16.30): the models.py "verify at M0" note is discharged.
4. **LOCK status: NOT yet declared.** Per governance, each group lead replies explicit assent in the group chat → then schema + `/solve` v0 are declared LOCKED and the Alembic initial migration lands (J8).
Files touched: apps/api/app/models.py · apps/api/app/db.py · infra/README.md · DEVELOPMENT_PLAN.md.

### v2.2: 17 July 2026 (eval-tag sign-off = team self-decision; M0 runbook added)
1. **Common/hard tag list finalized by team decision (Iqbal, 17 Jul)**: supersedes the v2.1 #1 "supervisor reviews the tag list before M1 exit" step, the 16-row *common* tagging is declared final by the team ("memang sudah seperti ini biasanya", the rows match ordinary usage patterns). **Residual risk accepted & recorded (REVIEW MJ7/N2):** the gate is now self-graded; mitigations that stay in force, the common subset still grows to ≥30 rows as rule coverage lands, and overall accuracy (81% at bake-off) is still reported alongside as the secondary number.
2. `docs/M0_RUNBOOK.md` added: step-by-step guides for the joint schema session, the Hermes spike (Iqbal+Arya), and the CPU latency measurement (M1 wk 1). Guides, not decisions.
Files touched: DEVELOPMENT_PLAN.md · docs/M0_RUNBOOK.md (new).

### v2.1: 17 July 2026 (Chat-1/2 answers recorded; cut ladder FLIPPED to Microsoft-first environment)
Source: team/supervisor answers relayed by Iqbal, 17 Jul evening (incl. CeLOE LMS screenshot, campus login = "Sign in with Microsoft").
1. **Gate semantics + criterion #6 APPROVED (Chat 1):** the v2.0 #3 proposal stands: supervisor signs off the 16-row *common* tag list **before the M1 exit measurement**; common subset grows to ≥30; overall accuracy reported as secondary. **Criterion #6 = ≥50% fewer staff-hours** vs the FR-J4-09 baseline, confirmed. Remaining ACTION (not decision), the actual tag-list review must happen before M1 exit.
2. **Examiner attendance = ICS accept/decline is sufficient** (may change later, revisit trigger: supervisor says so). Closes SPEC §6 item 9; J3 SRS PF-6.3 now fully covered.
3. **Student list source = coordinator CSV/XLSX upload, confirmed as THE mechanism** (no source-system integration for the KP). Fully closes ARCHITECTURE §7#2's residual.
4. **Dosen data editable + email acquisition chain (closes the 10/112 email gap):** dosen records are admin-editable; email fills from, in order: (a) SiPProp `kontak` parse (10/112 today), (b) an optional lecturer-contact CSV/XLSX import (file exists per supervisor), (c) **capture from web-login OAuth, the verified @telkomuniversity email at FR-J8-02 linking auto-fills `dosen.email` on match**: zero manual work for every lecturer who ever logs in.
5. **Cut ladder C1 FLIPPED (supersedes the v1.9 ladder order): C1 = cut *Google* OAuth (ship Microsoft-only)**, the campus runs on the Microsoft tenant (CeLOE = MS SSO; dinas calendars = Outlook), so Microsoft is the primary provider and is **not cuttable**. Spike item (5) upgraded, if MS tenant consent is blocked, the response is **escalate for tenant admin consent via the supervisor/IT**, never "cut MS". No cut is being taken now: the ladder order is just corrected.
6. **Backups owner = Fairuz (J3 lead)**: nightly `pg_dump` service + the pre-M6 restore drill.
Files touched: DEVELOPMENT_PLAN.md · SPEC.md · ARCHITECTURE.md · DEMO_CASES.md (status line) · USER_JOURNEY.md (status line) · infra/README.md.

### v2.0: 17 July 2026 (REVIEW v2 response: /solve contract v0 committed, importer hardened, N-findings closed)
Source: external review v2 cross-check (REVIEW.md, 17 Jul evening, 15/22 v1 findings verified resolved, 5 new).
1. **v0 `/solve` contract committed (review R1/B2 closed):** `packages/shared/schemas/solve.py` (+`errors.py`): Pydantic v2 request/response with the `slot_model` discriminator, optional J3 block, ONE-rung `next_relaxation` (v1.7), shared error format; two worked fixtures in `packages/shared/fixtures/` validated by a new CI hard gate. **DRAFT v0, sign-off at the M0 joint session (19 Jul)**, then PR + 3-day meeting like the DB schema.
2. **N1 gateway contingency (amends v1.9 #4, does not reopen it):** spike ❌ on capability (1) (Telegram gateway + inline keyboards) = escalate to the supervisor within 24h with the evidence, options (a) Hermes gateway in pass-through mode + plain bot for keyboards, or (b) defer the Hermes gateway to M5, python-telegram-bot for M1. **Pre-agreed default if no answer within 3 days: (a).**
3. **N2 recorded (gate semantics):** on the committed dumps the common-subset gate (n=16) **already passes today**: qwen3-thinking 94%/15-16 AND the rejected hermes3 95%/16-16, while overall field accuracy is 81%; margin = one row. SPEC FR-J8-07/NFR-05/§6 OQ#2 rewritten: tags exist NOW (committed 17 Jul), supervisor sign-off required **before the M1 exit measurement** (chat drafted), and the common subset **grows to ≥30 rows** as rule-covered patterns land so the gate can actually measure the FR-J8-07 work.
4. **N3 importer hardened (pre-M2):** multi-topic clobber fixed (topik rows cleared once per dosen per run); every dosen upsert audit-logged (FR-P-05); `kontak`→`email` parse + missing-email report implemented. **Measured on the real file: only 10/112 dosen have a parseable email, lecturer-email source added to the supervisor questions** (manual fill = the main path otherwise). Empty-topic rows no longer created.
5. **N4 drift cleanup:** status lines → v2.0; M1 task 1 SMTP owner aligned to v1.9 #3 (Iqbal + Arya interim); DEMO §4 upload columns now include `email`; DEMO §4 import-validation copy gains the "dosen tanpa email" line ARCHITECTURE §3 promised.
6. **MJ8 closed:** NFR-03 verification now requires per-machine-class p50 measurement (GPU vs CPU-only) in M1 week 1; CPU-only >60s → thinking-OFF lever for those machines; the accuracy gate runs only on the reference GPU machine (recorded in infra/README).
7. **MJ9 closed:** test conventions written into SPEC §3, pytest (`apps/*/tests/`), Vitest (web), shared fixtures in `packages/shared/fixtures/` versioned with the schema, FR-P-06 integration test owner = **J4**. Operational-logging line added (FR-J8-06 rule-hit vs LLM-call = a required log line).
8. **MN4 closed:** governance (daily report, 3-day meeting = merge point, no-DM rule) lifted from `docs/archive/0-BACA-DULU.md` into CLAUDE.md.
9. **R4 (partial):** nightly `pg_dump` service (7-day retention) added to docker-compose; restore command documented in infra/README; `backups/` gitignored (dumps contain lecturer data). Backups owner still = kickoff.
10. **R8:** MS-tenant admin-consent verification added to the spike checklist (decides whether cut C1 stays optional).
11. Pending team decisions (asked 17 Jul): take cut **C1 now** per review R3 (slack ≈ 0–1 wk)? · backups owner name.
Files touched: DEVELOPMENT_PLAN.md · SPEC.md · ARCHITECTURE.md (status line) · DEMO_CASES.md · USER_JOURNEY.md (status line) · CLAUDE.md · docker-compose.yml · .gitignore · .github/workflows/ci.yml · infra/README.md · packages/shared/ (README, schemas/, fixtures/) · apps/api/app/sipprop_import.py.

### v1.9: 17 July 2026 (KP timeline + roster + owners locked; review §5 answers recorded)
Source: team answers (Iqbal, 17 Jul 2026) to the REVIEW.md §5 human-decision list.
1. **KP window = 10 July – 10 September 2026** (9 weeks; ~8 remain as of this entry). Target end dates added to the §6 milestone table; critical path ≈ 7–8 weeks → **slack ≈ 0–1 week** → the pre-agreed cut ladder (§6, review MJ4) is live, not theoretical.
2. **Roster (review MN1):** J8 = Iqbal, **Ridwan (lead)**, Fajri (3 people, matches J8 owning the largest FR set) · J3 (sidang) = **Fairuz (lead)**, Galuh · J4 (structural) = **Hafid (lead)**, Arya. Recorded in §1.
3. **M0 infra owners:** Azure GPU VM provisioning + the 3-day Hermes spike = **Iqbal (J8) + Arya (J4)**; account provisioning (SMTP mailbox, Telegram bot token, Google/MS OAuth app registrations) = same duo interim: redistribute at kickoff if overloaded. **Azure subscription = Iqbal's Student credit (~$100), switchable to another member's account when depleted** (§0c#9 note).
4. **Hermes Agent is mandatory in M1** (team relay of the standing supervisor direction: the review's Q7 "plain bot first?" escape hatch is CLOSED). Consequence, the Hermes spike is the first M1-gating task, and the review-B3 fallback is narrowed: any capability that fails the spike is implemented as a plain Python worker **behind the Hermes gateway**: the gateway itself is non-negotiable.
5. **Complementary stack ratified** (decision delegated to the doc maintainer by the team, 17 Jul): all six "(proposal)" rows confirmed as-is, React+Vite+TS+Tailwind, SQLAlchemy 2.0/Alembic, Pydantic v2, Fernet, email+ICS, bge-m3 (stretch). Markers cleared in TECH_STACK + apps/web README (review MJ5). Supervisor may still veto at the next touchpoint.
6. **Success criterion #6 quantified (team proposal, pending supervisor confirmation, chat drafted):** "significantly faster" = **≥50% fewer staff-hours** than the FR-J4-09 manual baseline.
7. **Student email is username-based, NOT NIM-derivable** (review MJ3 closed): `{username}@student.telkomuniversity.ac.id`. Consequence, the student-list upload (CSV **or XLSX**, both accepted) **must carry an `email` column** (FR-J3-03 updated); schema gains `sidang_assignments.email_mahasiswa` and `dosen.email` (parsed from `kontak` at import; unparseable → import-validation screen "email missing: fill manually").
8. **M6 evaluation pilot = the whole team** (all 7 role-play the actors); an external lecturer/coordinator pilot = post-KP, supervisor's discretion (review Q10).
9. **4th KK definitively closed:** 3 KK only (CITI, DSIS, SEAL), SPEC §6#6 fully resolved.
Files touched: DEVELOPMENT_PLAN.md · SPEC.md · ARCHITECTURE.md · TECH_STACK.md · apps/web/README.md · infra/README.md · apps/api/app/models.py.

### v1.8: 17 July 2026 (external review pass, contradictions fixed, integration rules added)
Source: external document review (`REVIEW.md`, 17 Jul 2026). **No supervisor decision changes here**, this entry aligns stale wording with existing decisions and adds team-level integration rules.
1. **Room-preference storage aligned (review B5).** The v1.6 #1 wording "persisted in Hermes memory" is superseded on implementation grounds: the preference is captured via chat → apps/api → **`dosen_preferensi.room_id`** (queryable + auditable, FR-P-05), never Hermes raw memory. The supervisor's intent (the system remembers a chat-stated preference) is unchanged. Phasing locked, **M4 = auto-assign only**; the chat-preference path is a **post-MVP add** (the column + solver-payload field exist from M4). SPEC FR-J3-06 + DEMO §4 aligned to ARCHITECTURE §3.
2. **Staging-LLM wording fixed (review MJ1).** SPEC NFR-06 + DEMO §9 still said "staging hosts no LLM": stale since v1.5 #2 reversed it. Corrected, the degradation mode applies **whenever no Ollama is reachable** (e.g. the GPU VM is deallocated), not "permanently on staging". Whether staging also hosts qwen3:4b on the GPU VM (3.9 GB, it fits) = **OPEN team decision**, decide before the M5 staging exercise.
3. **SESI → clock-time mapping (review B4).** New **`sessions` reference table** (sesi 1–4 → starts_at/ends_at) added to ARCHITECTURE §3 + `apps/api/app/models.py`; values transcribed from `2526-1_Proses Penjadwalan Sidang.xlsx` (`publish-s1if`, consistent across all 195 rows: verify at M0), **SESI 1 = 08.00–09.30 · 2 = 10.00–11.30 · 3 = 13.00–14.30 · 4 = 15.00–16.30** (90 min each). Availability↔session rule: a lecturer is available for (tanggal, sesi) iff their aggregated free intervals fully cover it. The `/solve` payload carries one **`slot_model` discriminator**: `continuous` (structural/meet) or `discrete` (sidang): both in the same schema from v0.
4. **FR-P-07 role-based authorization added (review B7)**: roles existed in `app_users` with no FR enforcing them anywhere. M1 Must; checks live in apps/api (sole DB writer); apps/web hides UI by role but never relies on that alone.
5. **Magic-link email dependency fixed (review B8):** J8 implements a minimal shared `send_email()` in apps/api at **M1** (`SMTP_*` env); J4's M5 FR-J4-07 work extends the **same function** with ICS: one email path, never two. SMTP mailbox provisioning = M0 action item, owner **[FILL at kickoff]**.
6. **Integration rules added (review B1/B2/MJ10):** cross-app ownership rule (CLAUDE.md Git workflow + ARCHITECTURE §1) · API-contracts-are-code rule incl. shared error format (ARCHITECTURE §2) · Hermes thinness rule (ARCHITECTURE §1).
7. **Stale-drift cleanup (review MJ6 + v1.7 cascade):** README M2 (xlsx → DB, not PDF→CSV) · ARCHITECTURE `calendar_accounts.scope` comment (titles read, v1.6) · DEMO §4 CSV columns (real FR-J3-03 set) + min-gap gloss (30 min locked v1.7) · relaxation-ladder copy aligned to v1.7 "one rung at a time" in DEMO §3/§4, ARCHITECTURE §4, USER_JOURNEY, M3 task 6 · CLAUDE.md principles 6/7 (xlsx source; load derived, no PBB1 column).
8. **Doc rule (DOC_STANDARD Cross-cutting #6, team addition):** every changelog entry lists the files it touched; an entry that changes a decision without updating every doc stating the old decision is incomplete.
Files touched: DEVELOPMENT_PLAN.md · SPEC.md · ARCHITECTURE.md · DEMO_CASES.md · USER_JOURNEY.md · CLAUDE.md · README.md · DOC_STANDARD.md · apps/api/app/models.py · apps/api/app/db.py.

### v1.7: 16 July 2026 (team-decision defaults locked; calendar-visibility input closed)
Team ratified the pending FR-J4/J3 defaults (were SPEC §6 item 4 / DEMO Open Questions).
1. **Negotiation round bound = 3** (FR-J4-05): after 3 re-solve rounds without agreement, escalate to the coordinator.
2. **Relaxation ladder = one relaxation at a time** (FR-J4-06): on INFEASIBLE the system proposes the *next single* relaxation (not the whole R1–R5 report at once); coordinator accepts → re-solve, or rejects → propose the next rung. Order R1 widen window → R2 non-preferred hours → R3 drop optional participants → R4 shorten/split → R5 coordinator override. Zero double booking still never relaxed.
3. **Minimum gap between a lecturer's back-to-back sidang = 30 min** (FR-J3-10, default; configurable, can change later).
4. **Calendar-visibility input closed**: Bu Florita's answer stands; Bu Sabrina's input not needed. §0c#2 fully resolved.

### v1.6: 16 July 2026 (supervisor answers, rooms, examiner KK rule, load quota, calendar titles)
Supervisor (Pak Rifki) + faculty input (Bu Florita) closing the remaining sidang/privacy §0c items.
1. **Rooms = automatic, with human override (§0c#1 closed).** The solver assigns rooms: **rooms are in scope** (FR-J3-06 activates). Manual intervention is allowed, a lecturer can state a room preference via chat, and **Hermes Agent remembers it in memory** for future scheduling. So: auto-assign by default; chat-driven preference/override persisted in Hermes memory.
2. **Examiner KK rule (§0c#3 closed):** an examiner must be from the **same KK as the topic**; **cross-KK only when the judul spans 2 KK** ("tidak boleh lintas kk kecuali judul ada di 2 kk"). Refines FR-J3-01. With the data-confirmed 2 supervisors + 2 examiners and supervisor ≠ examiner, the sidang composition rules are now fully specified.
3. **Load = soft quota / warning, not a hard cap (§0c#4 closed):** each lecturer gets a quota, but **not strict**, dynamic; the system only **warns** ("sudah sekian") and the coordinator may still add more. So of the two FR-J3-04 modes, the active one is **quota, but soft** (a warning threshold, overridable): not the hard-cap variant and not pure equalization. Refines FR-J3-04.
4. **Calendar titles = readable + encrypted + hidden by default; used for classification (§0c#2 closed).** Because lecturer calendars are official **@telkomuniversity (dinas) email**, event titles **may be read** (Pak Rifki + Bu Florita), **encrypted in the DB**, and **not displayed by default**. Purpose: **classify each event** (penelitian / kampus / abdimas / lainnya) → **FR-J8-12 activates** (new taxonomy, replacing event/meeting/deadline). **Enhancement (Bu Florita):** optional **role-based visibility** ("visibility to whom", e.g. the Dean's calendar visible to Wadek but not to non-official lecturers) + analytics (meeting-time vs research-time); if role-based visibility is feasible, titles may be shown for those purposes, otherwise keep them hidden. Titles **encrypted at rest** (extends NFR-02). *Input still invited from Bu Sabrina, the display/visibility detail may refine; the read + encrypt + classify core is decided.*
5. **Hermes hardware/cost (§0c#9/#10 closed):** KP dev/demo runs on an **on-demand Azure GPU VM** (~24 GB VRAM for a tool-calling-capable local model: a ~27–31B-class model per the Hermes model guidance; Spot + deallocate when idle), on the team's **Azure Student credit** (self-funded interim). The laptop runs the deterministic stack (solver, api, web, qwen3 NLU) → **hybrid dev**. Production hosting = the on-prem server (funding proposal). **All of §0c is now resolved for the KP phase** (production hardware remains a deferral tied to the server purchase).

### v1.5: 16 July 2026 (Hermes Agent replaces n8n; input-layer & data confirmations)
Supervisor + team decisions closing several §0c items. Big architectural change: the orchestrator flips from n8n to Hermes Agent.
1. **Hermes Agent replaces n8n entirely as the orchestrator** (supervisor confirmed 16 Jul, "Ya betul": to an explicit question). All orchestration/workflow, Telegram triggers, calendar-sync scheduling, inter-process handoff, cron: is built in **Hermes Agent**, not n8n. Closes §0c#6 and §0c#8 (Hermes owns the Telegram surface via its own gateway). **Unchanged invariants:** the CP-SAT solver + zero double booking stay deterministic in `apps/solver` (principle #3), and rule-based-first extraction stays in `apps/api` with the eval harness as the gate: Hermes *calls* these as tools; it never schedules. **Trade-off recorded (not re-litigated):** n8n was chosen in v1.0/v1.1 for visual, hand-over-friendly workflows across rotating student teams; dropping it loses that, accepted because the supervisor wants Hermes as the post-KP agent foundation. **Canonical n8n → Hermes mapping (applied across all docs):**
   - n8n orchestrator/glue → **Hermes Agent** runtime
   - n8n Telegram node/trigger → **Hermes Agent built-in messaging gateway** (Telegram)
   - n8n cron (Graph-subscription renewal, H-7/3/1 reminders) → **Hermes Agent cron**
   - n8n status-in-DB handoff + retry → **Hermes Agent** handoff (status-in-DB pattern retained)
   - `workflows/` (n8n JSON exports) → **Hermes Agent skills/config**, version-controlled
   - dev polling (no public HTTPS on laptops) → unchanged (Hermes polls Telegram in dev)
2. **Hermes Agent backend = local Ollama, not cloud Claude Sonnet** (team decision): keeps success criterion #5 (all AI on-premise) + principle #1 intact. Self-hosted Ollama on a VPS still counts as on-premise (the model is ours; no third-party cloud LLM API). Closes §0c#7. **Consequence:** a tool-calling-capable local model needs more RAM than a laptop → capable VPS/server; this **reverses the earlier "staging VPS hosts no LLM" assumption** (ARCHITECTURE §7#1), and the hardware/where-it-runs question stays OPEN (§0c#9/#10, tied to the not-yet-purchased server).
3. **crab.fit web app confirmed in scope** (supervisor): privacy-averse lecturers who won't sync their calendars still need the manual availability form, so `apps/web` with the real crab.fit UI is required, not just backend + form. Locks FR-J8-10.
4. **KK = 3 only (CITI, DSIS, SEAL)**: verified from the faculty website (team). Closes SPEC §6#6; matches the v1.4 data finding.
5. **Repo = team repo first** (`watchsss/SiTa`), easy migration to the supervisor's GitHub later if wanted. Closes §0c#5.
6. Still OPEN (pending the supervisor's second thread): rooms (§0c#1), examiner KK-matching (§0c#3), quota vs equalization (§0c#4), calendar titles scope (§0c#2); plus Hermes hardware/cost (§0c#9/#10).

### v1.4: 16 July 2026 (actual data files received, SiPProp export + manual scheduling workbook)
The team received two real supervisor-provided files (`Data Sipprop.xlsx`, `2526-1_Proses Penjadwalan Sidang.xlsx`) and studied them; several v1.0–v1.3 assumptions are corrected against reality. **No §0c supervisor decision is resolved here**: only data-grounded facts.
1. **SiPProp source = `Data Sipprop.xlsx`, not a PDF.** Clean structured export (sheets CITI/DSIS/SEAL). FR-J3-02 changes from "PDF→CSV→DB" to "xlsx→DB". Columns: `kode_dosen, nama_dosen, kontak, topik, deskripsi` (the DSIS sheet reorders columns, importer maps by header, not position). Resolves SPEC §6 open questions #7 (column structure) and #10 (xlsx vs PDF).
2. **SiPProp has NO supervision-count (PBB1) column.** v1.0 §2 and FR-J3-02/04 assumed it. Correction: **examiner/supervision load is derived from the schedule assignments** (counting P1/P2/examiner appearances per lecturer, exactly as the manual `Distribusi Dosen` sheet does), not imported. FR-J3-04 updated.
3. **Only 3 KK in the data (CITI, DSIS, SEAL)**: no 4th present. The long-open "4th KK abbreviation" may simply not exist; to confirm with the supervisor, but the data says 3.
4. **Real sidang model, from `2526-1_Proses Penjadwalan Sidang.xlsx`:** composition = **2 supervisors (P1, P2, P2 optional) + 2 examiners (PENG1, PENG2)**, supervisor ≠ examiner enforced manually (a "PENGUJI=PEMB" check) → confirms FR-J3-05 and the §6#8 composition (still the supervisor's to lock via §0c#3). **Slots are discrete: date × session (SESI 1–4) × room**, not free-form time → the CP-SAT model adopts discrete session slots. **Rooms are central** (~26 rooms in a `Ruangan` sheet; a manual "MERAH JIKA BENTROK" clash-check) → strong evidence for §0c#1 = rooms in scope (still the supervisor's call). New dimensions, `SKEMA` (Sidang Reguler/Terjadwal/Terjadwal Khusus) and `Prodi` (S1 Teknologi Informasi, S1 RPL). This workbook **is the manual baseline** (FR-J4-09) for success criterion #6.
5. The §0c items and the Group-A supervisor questions remain OPEN pending the supervisor's answers.

### v1.3: 15 July 2026 (Hermes correction: "Hermes" = Hermes Agent, not the model → qwen3:4b restored as default NLU)
1. **The conflation, corrected.** Every prior version read "Hermes" as `hermes3`, the Nous Research language model served via Ollama. That is wrong. **"Hermes" means Hermes Agent** (Nous Research): a self-hosted, self-improving agent platform, persistent memory, self-authored skills, a built-in cron system, a messaging gateway (Telegram/Discord/Slack/WhatsApp/Signal/Email), MCP support, and a pluggable LLM backend (the supervisor runs it on Claude Sonnet, ~$20/mo + ~$5 VPS ≈ $37/mo). It is a platform, not a model. Origin of the error (recorded, not trivia), Nous Research publishes both a model family named Hermes (`hermes3`) **and** Hermes Agent; the supervisor's own v1.0 document made the same conflation (`ollama pull hermes3`) and the team inherited it. Settling evidence (supervisor kickoff transcript): "hermes itu ada hermes cron ke telegram, ada hermes voice memo, ada hermes gmail skill... dia baca gmail terus ngasih report" · "hermes itu dilatih... sudah mulai pintar" · "ada hermes agent, ada claude sonnet-nya di dalam, ada monthly cost-nya... $37": cron, voice memo, Gmail skill, self-improvement, monthly cost = Hermes Agent, unambiguously. **Supervisor confirmation (15 Jul 2026, group chat): "pakai yang hermes ai agent bukan language model."**
2. **`hermes3` (the model) is removed entirely**: not default, not fallback, not standby, not pulled. It only ever entered the docs through the name conflation, and it also lost the M1 bake-off on its own merits (item 3).
3. **`qwen3:4b` (thinking ON) restored as the default NLU model.** v1.2 made `hermes3` default on three grounds; the load-bearing one: "(b) strategic alignment with the supervisor's agent direction (Hermes as post-KP foundation)", rested on the conflation and is now **void**. *(The v1.2 bake-off data was never in question: the data was fine; the strategic premise behind the override was false.)* With the override gone, the bake-off stands unopposed and qwen3:4b dominates hermes3 in every configuration: **thinking ON, field 81%, intent 52/61, exact 31/61, p50 45.6s, RAM 3.9 GB**; even thinking OFF: intent 47/61 vs hermes3's 40/61, at 3.7s vs 4.2s and 3.9 GB vs 5.6 GB. Default config = **thinking ON** (accuracy is the graded success criterion #2; rule-based handles common patterns, so the LLM only sees the hard tail).
4. **Latency trade-off (team decision, 15 Jul 2026).** Thinking ON costs p50 45.6s: the old LLM-fallback NFR (p50 ≤5s, calibrated on hermes3's 4.2s) now fails by an order of magnitude. Resolution, keep thinking ON, **relax the LLM-fallback-path NFR to p50 ≤60s** (SPEC NFR-03), and add a "sedang memproses" holding message so the lecturer never faces a silent wait (DEMO_CASES). Alternative considered and rejected: thinking OFF (3.7s) at intent 47/61: further from the ≥90% gate.
5. **The v1.2 revisit trigger is consumed.** It said "if hermes3 <90% at end of M1, switch to qwen3+thinking." qwen3+thinking is now the default from the start, so there is no pending model-flip: missing the ≥90% gate at end of M1 is an accuracy-gap problem closed by the M1 gap-closing work (prompt tuning + rule coverage), not an automatic model swap.
6. **Hermes Agent recorded as a supervisor-directed component: placement OPEN.** The directive is logged; the system is **not** re-architected around it yet. Its role vs n8n, LLM backend (must point at local Ollama for any lecturer/schedule data, its default Claude Sonnet backend is a cloud LLM and would violate principle #1), Telegram-surface ownership, cost/funding, and deployment are new open items: see §0c #6–#10 (added this version).
7. The bake-off harness (`apps/api/eval/`) remains the permanent regression gate: now for qwen3 + prompt changes; `dump_hermes3.jsonl` stays as the evidence that hermes3 was tested and rejected.

### v1.2: 15 July 2026 (NLU model bake-off + decision)
1. **Default NLU model = `hermes3` (8B) via Ollama.** Bake-off on the shared eval set (n=61, identical prompt & scorer): qwen3:4b+thinking, field 81%, intent 52/61, exact 31/61, p50 45.6s, RAM 3.9 GB · qwen3:4b no-think, field 75%, intent 47/61, exact 19/61, p50 3.7s · hermes3, field 75%, intent 40/61, exact 16/61, p50 4.2s, RAM 5.6 GB. **qwen3+thinking led on accuracy; hermes3 was chosen anyway** (team-lead decision) on these grounds: (a) ~10× lower latency than the accuracy-leading config, material for chat UX; (b) strategic alignment with the supervisor's agent direction (Hermes as post-KP foundation); (c) the design is model-agnostic, so the cost of being wrong is one line in `.env`.
2. **Guardrails attached to this decision:** `qwen3:4b` (thinking ON) is the **documented fallback**. **Revisit trigger:** if hermes3 does not reach the ≥90% extraction criterion on the eval set by end of M1 (after hermes-specific prompt tuning + rule-based coverage of common patterns), the default switches to qwen3+thinking: no re-litigation needed, the trigger is pre-agreed.
3. **Gap-closing plan (M1):** rule-based extraction handles common patterns BEFORE any LLM (so LLM accuracy only applies to the hard tail); hermes-specific prompt iteration (the bake-off used one shared prompt for fairness: prompt fixes alone lifted qwen3 from 50%→81%, similar headroom expected); eval-set cleanup (inconsistent `status` field, `NON_JADWAL` intent added late).
4. The bake-off harness (evalset.jsonl n=61, run.py, rescore.py, dumps) is committed under `apps/api/eval/` as a permanent regression gate.

### v1.1: 14 July 2026 (Q&A meeting outcomes + team curation)
1. **Telegram bot is back in scope** as 1 of 3 input paths (chat NLU + "staff-replacement" negotiation role; 3 time options). Reason: explicit supervisor decision in the Q&A meeting, supersedes the v1.0 pivot that removed the chatbot.
2. **Three official input paths (J8):** Telegram bot · crab.fit-style web form · calendar OAuth sync (per-lecturer opt-in). Reason: supervisor confirmed the diagram ("yes betul") + "there is also a Telegram bot".
3. **Official success criteria adopted** (see §0b). Reason: criteria document shown by the supervisor in the meeting.
4. **Internal funding proposals split into 2–3 (per judul)**, not one combined. Reason: one proposal ≈ Rp 10–15M < server cost ≈ Rp 20–30M.
5. **Dev/staging on Azure for Students** (VPS for n8n) while awaiting the server; **portability mandatory** (Docker). Reason: supervisor direction.
6. **Hermes is not a KP deliverable**: KP core = local models + n8n; `hermes3` stays pulled on the same Ollama instance as the post-KP agent foundation and tool-calling escalation path (supervisor direction, agent-based architecture because the system will be extended after KP). *(v1.2 note: hermes3 has since been promoted to default NLU model, see v1.2.)*
7. **SiPProp via the supervisor's PDF attachment** (OneDrive): no API, no scraping. Reason, data already provided.
8. **Rule-based = default classification/extraction, LLM as fallback.** Reason: consistent with v1.0 §5 + validation finding #10.
9. **Dev uses polling, not webhooks.** Reason: dev laptops have no public HTTPS (validation #6).

### v1.0: 14 July 2026 (supervisor's original document)
Three problems merged into one pipeline; Judul 8 pivoted to a Calendar OAuth connector; SiPProp confirmed as the data source; n8n + Qwen3 4B (Hermes3 pulled for other projects on the shared machine).

## 0b. Success Criteria (official, from the supervisor)
1. Lecturer availability captured automatically (Telegram / crab.fit-style / calendar sync)
2. Schedule-extraction accuracy ≥90% on common message patterns
3. Zero double booking
4. Examiner matching validated against SiPProp data
5. All AI components run on-premise
6. Structured scheduling significantly faster than the manual baseline (measure the baseline!)

## 0c. Open items: AWAITING SUPERVISOR DECISION (ask in the group chat)
| # | Item | Cost of deciding late |
|---|---|---|
| 1 | ✅ **RESOLVED (v1.6):** rooms **auto-assigned** (in solver scope) with chat-driven preference/override. *Storage aligned v1.8: the preference lands in `dosen_preferensi.room_id` via apps/api: not Hermes raw memory; preference path = post-MVP.* *Orig: rooms in solver scope or manual?* | Adding rooms later significantly reformulates the CP-SAT model |
| 2 | ✅ **RESOLVED (v1.6):** titles **readable** (official @telkomuniv email) + **encrypted** + **hidden by default**; used for classification (penelitian/kampus/abdimas); optional role-based visibility (Bu Florita). *Orig: free/busy-only vs titles?* | Adoption risk + lecturer privacy |
| 3 | ✅ **RESOLVED (v1.6):** 2 pembimbing + 2 penguji; supervisor ≠ examiner; examiner **same-KK as topic except when judul spans 2 KK**. *Orig: supervisor≠examiner + composition rules.* | Core J3 constraints wrong |
| 4 | ✅ **RESOLVED (v1.6):** **soft quota**, a warning threshold, dynamic/overridable (not a hard cap, not pure equalization). *Orig: quota vs equalization.* | Hard constraint vs objective |
| 5 | ✅ **RESOLVED (v1.5):** team repo first (`watchsss/SiTa`), easy migration to supervisor's later. *Orig: repo structure, team repo vs supervisor's GitHub.* |: |
| 6 | ✅ **RESOLVED (v1.5):** Hermes Agent **replaces** n8n entirely as the orchestrator. *Orig: Hermes Agent vs n8n, replace or complement?* | Rework of the orchestration layer + workflows/ (now being applied) |
| 7 | ✅ **RESOLVED (v1.5):** Hermes backend = **local Ollama** (on-premise kept; not cloud Sonnet). *Orig: Hermes Agent LLM backend, confirm local-backend constraint.* | On-premise principle violated if unconfirmed |
| 8 | ✅ **RESOLVED (v1.5):** **Hermes owns the Telegram surface** via its own gateway (it replaces n8n). *Orig: Hermes Agent Telegram overlap, which owns Telegram?* | Materially reworks FR-J8 + M1 |
| 9 | ✅ **RESOLVED (v1.6 → v2.5 → v3.0):** Student credit can't host GPU (v2.3). **M1–M4 = dev laptop; deploy = each member registers an Azure Ubuntu server (v3.0), team picks which/how-many.** With Hermes on a **4B model (v3.0)** the big GPU VM is likely unneeded. Production = on-prem server (funding TBD). *Orig: Hermes cost & ownership.* | Adoption blocked without a funded owner |
| 10 | ✅ **RESOLVED (v1.6 → v2.5 → v3.0):** **M1–M4 = dev laptop.** Hermes model **downsized 8B → 3–4B + tuning (v3.0)**, so the "one Azure PAYG GPU VM ~24 GB / gemma-31B" plan (v2.5) is **dropped**; deploy on member **Ubuntu servers** instead. Production = on-prem server. *Orig: Hermes deployment / hardware.* | Staging topology + RAM budget |

## 0d. Open items: team decisions (from the 14 Jul validation)
- Infeasibility fallback: formalize the relaxation ladder + coordinator override (half-answered by the negotiation loop) · Graph subscription renewal (~3 days) · agent handoff: status-in-DB + retry (queue = upgrade path) · embedding topic-match = stretch goal · NFR + testing/CI + minimal backup written into SPEC/repo · no LLM resident by default on dev laptops (RAM).
- ~~NLU model bake-off~~ → RESOLVED in v1.2 (hermes3 default) → **CORRECTED in v1.3** (qwen3:4b+thinking default; hermes3 removed, the v1.2 strategic premise was void).
- qwen3-specific prompt tuning for extraction (the bake-off prompt was shared for fairness): part of the gap-closing plan (v1.2/v1.3).

### v4.3, CLAUDE.md and README.md brought in line with reality (4 August 2026)

Principle 8 requires every changed decision to be recorded, and this is the change: two
guidance documents stated things that were no longer true, and people were deciding on the
basis of both. Myself included, having written "needs J4 review" many times for code J4
never touched.

**The per-group split never happened.** Of 102 commits, 100 are Iqbal's and 2 are Hafid's
website architecture documents on an unmerged branch. Not one commit from another group
exists in `apps/solver` or `apps/web`. The v1.8 cross-app rule is marked LAMA and replaced
by the per-person split Pak Rifki assigned verbally at the 30 July meeting.

`apps/solver` still needs care, but not for reasons of group ownership: it is the one place
where a mistake produces a schedule that looks right and is not.

**Principle 1 is violated and that is written down plainly.** Both bots use cloud models
through OpenRouter. The measurements are recorded alongside so it can be weighed: the rules
handle 94 percent of lecturer answers, only the sentence is sent with no name and no NIM,
and `NLU_OFFLINE=1` stops all of it. Pak Rifki's question about where OpenRouter's servers
sit is still open, so this is a knowing deviation rather than a decision.

**Not one command in either document was correct.** Docker, Ollama, and Alembic are not
actually run. Replaced with what really executes, plus how to test without touching
Telegram.
### v4.4, C13 and C16 connected to data (5 August 2026)

Two rules that had been in the solver for a while finally have a data source. Both come
from the 4 August meeting, and both change the schedule produced, so they are recorded here.

**C13, Capstone two sessions.** The source is the `Topik TA Capstone/Wrap Entre` column in
the SEAL sheet, 6 of 70 rows filled. The old code looked for it through a `jenis_ta` header
alias requiring an exact match, then matched the cell against a word list; the real header
is long and the cell is free text, so not one row ever matched. The column is now found by
substring and **anything present means Capstone**, per Bu Lathifah's answer (TANYA-26). A
sheet without that column means nobody is Capstone, which is the safe default.

**C16, special requests are binding.** In Bu Lathifah's words: "wajib itu permintaan dia,
kalau enggak ya sama aja bohong" (19:23). So it is a **hard constraint**, not a weight in
the objective: a request that only nudges the objective is a request that gets ignored in a
busy week, and the lecturer finds out on the day.

The consequences were taken at the same time, because a hard rule with no way out is
dangerous:

- A request that cannot be met is named before the solver runs, rather than emerging as a
  bare INFEASIBLE. Two forms of it: the date falls outside the period, and the supervisor
  has closed that very date.
- The admin can **reject** one request through `permintaan_dosen`, and a rejected request
  stops binding. This is the only way out when a lecturer's request and reality collide,
  and that decision does belong to the admin (TANYA-30).
- Conflicts between requests resolve by latest wins, with nothing needing deletion, so a
  lecturer who corrects themselves does not need help removing the old one.
- "Schedule me at the end" and "waiting on a LoA" both mean the last two working days of
  the period.

The independent checker checks C16 too, because a checker that does not know the new rule
would pass a schedule that breaks it.
### v4.5, plotting history enters the system, and an old number turns out to be wrong (5 August 2026)

**The route in (TANYA-23).** Bu Lathifah answered two things at once: the Excel file is
loaded before scheduling, and a finished period becomes history by itself (18:35, 18:49).
Both are satisfied without two mechanisms: imported history sits in the `riwayat` table,
past periods are read straight from `jadwal`, and every question reads both. No process has
to remember to copy anything.

**Measured on the real data:** of 483 student rows, the number ready to schedule rose from
**240 to 454**. 214 rows previously rejected for an empty candidate-examiner column now get
a fallback from history. This is the largest improvement so far in how many students can
actually be scheduled.

**The C2 fallback stays strictly inside the KK.** Widening to the whole faculty when one KK
has no history was deliberately NOT written: it would quietly hand a student an examiner
from an unrelated field, and it would look exactly like a rule working. A KK with no
history is still refused with a clear reason, and that is the admin's decision, not a gap
for us to paper over.

**A corrected number, and this is the important part.** Our documents said "651 historical
defences, 370 distinct pairs, 51 percent recurring at least twice", and that figure was the
justification for building C6. Re-measured: `2526-1_Proses Penjadwalan Sidang.xlsx` keeps
**three tabs holding the same schedule** at different stages of editing, and all three were
summed. After deduplicating by NIM: **456 defences, 370 distinct pairs, 18 percent
recurring**. NIK+RFU 4 times, not 8.

C2 is unaffected and already proven. C6 is the one affected: four pairs in five happened
only once, so it has to be a weak preference and must not outweigh anything real. The
unique key `(sumber, nim)` on the `riwayat` table exists so the same mistake cannot recur
through an import.

`scripts/buat_riwayat.py` was deleted. It was a stand-in until the real file existed, the
file exists now, and the statistical texture it imitated is that wrong number.

**One side fix:** `scripts/impor_xlsx.py` had been dead since the tab-name constants became
prefixes, and nobody noticed. Fixed with explicit tab names, because that working file
holds `Penguji2223-2` alongside `PENGUJI 2526-1` and prefix search is ambiguous there. The
`app/models.py` self-test had also been failing for a while, because the `verifikasi` table
was never added to the expected list.
### v4.6, C6 installed as a tie-breaker, and the solver tested on full data (5 August 2026)

**C6 (TANYA-24).** The examiner-pairing preference sits in the objective function, and its
scaling makes "tie-breaker" literal: C7 is multiplied by more than the entire C6 reward can
ever be worth, so no arrangement of past partners can buy a single extra sitting on the
busiest lecturer. Both directions were tested: on a tie the past pair is chosen, and when
the past pair costs load balance it loses. Deliberately weak, because the evidence is weak
(18 percent, see v4.5).

The recency weight is computed in `app/riwayat.py` rather than in the solver: which
semester counts for more is faculty policy, and the solver should not need re-reading when
it changes. Imported history gets weight 1, periods the system ran itself get 2, 3, and so
on by id order. Today it produces the same result as a plain count: there is only one
source and it carries no dates at all. The `TGL` column in the original file turned out to
hold only day numbers (14, 10, 9) with no month and no year.

**Two solver fixes, both found while measuring.**

`AddMultiplicationEquality` for every (student, candidate, slot) was replaced by a single
inequality `z >= y + e - 1`. Not a simplification that sacrifices meaning: z appears only in
constraints that push it DOWN, so the lower half is the whole meaning in use. On a 60-sitting
instance: 0.63 seconds to 0.24, and re-solve stability rose from 36/40 to 40/40.

C7 was counting Pembimbing 2, who since 4 August is not required to attend. The objective
was steering by a load nobody carries. It now counts only supervisors who actually occupy a
slot.

The feasibility check was corrected too: it counted only students without a Pembimbing 2,
on the grounds that C4 lets Pembimbing 2 stand in. C4 substitution had not been built (item
2.17); what had been built was Pembimbing 2 not being required, which actually means EVERY
student's Pembimbing 1 must attend. The lower bound had been too generous.

**The most important finding, and it is for Bu Lathifah rather than for the code.** After
C2 rescued 214 students, the real instance was solved whole for the first time: 437
students, 184 lecturers, not one lecturer availability entry filled in yet.

| Range | Result |
|---|---|
| 19 days (76 sessions) | UNKNOWN, gave up after 90 seconds |
| 30 days (120 sessions) | OPTIMAL in 30 seconds |

Not room capacity: 19 days already offers 1,900 seats for 437 defences. What binds is the
lecturers, one of whom supervises 36 students and must attend all of them. This will get
worse, not better, once real lecturer availability arrives. So the question is not "the
solver is too slow" but "how many days is the period", and that is Bu Lathifah's decision.

### v4.7, stage 7 has an end: the SIPETA export sets status final (5 August 2026)

Until today the flow stopped at stage 6 and nobody ever set the `final` status. Something
sets it now, and its meaning is deliberately narrow.

The format comes from `Template_Jadwal_Sidang.xlsx`, eleven columns, and the admin's
`publish-s1if` tab uses the same eleven. That match is evidence the format was not invented.
One deliberate difference: supervisors and examiners are written as **full names, not
codes**, because this file leaves our hands and is read by people who do not know the
three-letter codes.

**The export refuses to run while any sitting is still unanswered by its lecturers.** A
SIPETA file is read as a settled schedule, and exporting one that is half unanswered
produces a file that looks official and is not, which then gets uploaded. There is a force
path for cases the admin has genuinely decided, and its output names what went out in an
unfinished state.

**The meaning of `final` is bounded, and the bot says so on every export:** the file has
been produced, not that SIPETA has it. There is no API and none is planned (45:06), so the
last step is manual and outside our view. A status that quietly claims to know more than it
does is how an admin ends up believing a semester was submitted when it was not.

`scripts/uji_alur.py` now closes the whole chain from stage 1 to stage 7, including the
export refusing while objections remain.

**One open item: the Skema column.** In the publish tab it holds two different kinds of
word mixed together, `TERJADWAL` on 313 rows and `REGULER` on 119. One is a status and the
other is a scheme, so the column means two things and no reading of our own data can decide
which. Filled with `REGULER` for consistency with what already goes into her sheet, and
flagged as a question before the first real upload.
### v4.8, the fill deadline becomes a third period input, and the database accepts new columns (5 August 2026)

**TANYA-28.** Starting a period now asks for three things, not two: the sheet link, the
sidang date range, and **the deadline for lecturers to submit availability**. The third is a
direct consequence of Bu Lathifah's answer (22:33, 22:43): whoever has not answered by then
is listed and chased by the admin one at a time.

The date is nullable and can be skipped by answering **"tanpa batas"**. A bot that cannot be
started without a date nobody has decided is a bot nobody starts. But skipping it has to be
said out loud, so an absent deadline is always a choice and never an oversight.

**The deadline is read first, the range from what is left.** One message can now carry three
dates of which only two are the range. The deadline phrase is cut from the text before the
rest is parsed, so neither can steal a date from the other. A single date with no marker
word is never treated as a deadline.

One small trap that cost time: the filler between the marker word and the date has to be
`[a-z]+`, not `\w`. With `\w`, "batas pengisian 20 Juli" let the filler swallow the digit
"2" and the deadline read as **0 July**.

The deadline is then used where things had been waiting for it: the availability message and
the reminder message. An old comment in `_pesan_reminder` said a deadline must not be
invented because nothing set one. Something sets it now, and the rule is unchanged: the
deadline sentence appears only if the admin actually filled it in.

**The database can now take a new column without losing its contents.** `create_all` creates
TABLES that do not exist and never touches ones that do, so adding a field to a model breaks
every database that already exists with "no such column". That was not a theoretical worry,
it happened the moment `periode.batas_ketersediaan` was added.

The cheapest way out, deleting the file and re-importing, is safe today and will not be
safe mid-semester: the availability answers lecturers typed live only there and cannot be
re-imported from any sheet. So `init_db` now adds the missing columns. Deliberately as
small as possible: it only ADDS nullable columns, never drops, renames, or changes a type,
and it refuses with a clear message if the new column is not nullable. Everything beyond
that is Alembic's job at deploy time.
### v4.9, three reminders, and a chase list for the rest (5 August 2026)

Both depend on the fill deadline that arrived in v4.8, and both are answers that had been
around a while without a date to anchor them.

**TANYA-5, reminders.** The old H-14, H-7, H-3, H-1 proposal is cancelled: that is four
times and nobody ever confirmed it. What applies is Bu Lathifah's answer: three times, at
opening, midway, and on the deadline, "jangan seperti rentenir".

Three POINTS, not fixed intervals, so the dates derive from the fill deadline: the day
collection opens, its midpoint, and the deadline itself. Change the deadline and all three
move. Every semester has a different range, so a fixed interval would be wrong in one
semester or another.

No scheduler runs on its own and none was built: the admin still presses the button. What
the system guards is that pressing it early, or a fourth time, sends nothing, and the bot
says when the next one falls due. Refusing the fourth is the heart of the rule rather than
a side effect: after the deadline, answers are chased by a person who can ask why, not by
a bot repeating the same sentence.

**TANYA-28, the chase list.** Those who have not answered are exported to an Excel file
with email and phone number, the last two columns left blank for the admin to fill in
while making the calls. This is a worksheet for a person, not a report.

Two content decisions that are not trivial:

The list **includes lecturers who have never linked a Telegram account**, who are
deliberately excluded from the reminder list. The reasons are opposite: reminders exclude
them because the bot cannot reach them, this list exists precisely because a person can.
And they are the ones most likely to be missed entirely.

Sorted by **who supervises the most**. The admin will not get through 180 rows in one
sitting, and one lecturer supervising 36 students holds up far more of the schedule than
one supervising a single student. No other column on that row says so.
### v4.10, schedule changes are marked, and one objection stops disappearing quietly (5 August 2026)

**TANYA-21.** Bu Lathifah asked for this twice, and not for tidiness: one sitting that moves
changes the room booking, the catering order, and four lecturers' honorarium at once
(44:55, 45:06).

A sitting that **has already been sent to lecturers** and then changes now keeps its former
state in `jadwal.sebelumnya`. Two things flow from that: the admin gets the rows one by
one, from and to, not just a count; and the lecturer sees "BERUBAH dari ..." in their
schedule message. A lecturer who already put the old time in their calendar has no other
way to know, and without it they hold the wrong slot and then turn up at the wrong one.

One previous value, not a chain, and on the sitting's own row rather than in a history
table: what people actually ask is "this moved, from where", read at the same moment as the
sitting itself. AuditLog already keeps the coarse trail per re-solve.

What is **not** marked: a sitting that comes out identical, and a draft that shifts before
anyone has seen it. A shifted draft has changed nothing in the real world, and marking
everything would bury the handful of changes that matter among hundreds that do not.

**An old defect found while doing this.** The list of "what was already settled before the
old rows are discarded" held only `diblast` and `diterima`, not `dispute`. That broke both
halves. A disputed sitting is the one that moves MOST often, so the change marker would
never appear on the single case that always changes. And when the solver COULD not move it,
that sitting quietly reverted to `draft`: the objection was thrown away, the sitting looked
untouched, and the lecturer's complaint was still standing. The status now survives as
`dispute`, and `kendala.selesaikan`, which exists for exactly this, is what clears it.

**The `blast_jadwal` test was made self-contained.** It had been reading the database
currently in use, so its result depended on whatever happened to be in there: after one real
import it failed because no sitting was in the approved state any more, though not one line
of code was wrong. A test that can fail because of someone else's data is not a test.
### v4.11, C5 reaches the lecturer, with the case stated (5 August 2026)

The arithmetic had been in the solver's feasibility check for a while and only the admin
ever read it. It now reaches the person who can resolve it.

**The number is taken, not copied.** `periksa_kelayakan` was split: the arithmetic moved to
`kekurangan_ketersediaan(data)`, which returns `{code: (required, open sessions, NIMs)}`,
and the check itself only turns that into sentences. Two readers, one calculation. Two
copies of this arithmetic would drift sooner or later, and the drift would take the form of
a lecturer asked to open sessions nobody needs.

**The message states the case**, as Iqbal asked on 4 August: how many students they
supervise, how many sessions are still open, and the NAMES of the students being held up.
Without that the request reads like a fussy system, and a lecturer who believes they already
answered will ignore it. Naming the students is what turns this from an administrative
nuisance into a problem that is visibly theirs.

**It does not propose which sessions to open.** That is the lecturer's calendar, and
proposing a slot means the bot deciding (principle 5). It states how many are short, then
stops.

Still admin-triggered rather than automatic: the tool shows the list first, and sends only
after the admin approves.
### v4.12, C17: the lecturer names their replacement, the admin applies it (5 August 2026)

Bu Lathifah's own example (39:30): "Pak Rifki tidak bisa, minta tolong ke Pak Gama". This
already happens between colleagues; the system's job is to carry it, check it, and hand the
decision to the admin, not to pretend it never happens.

Two halves, and the second is the dangerous one.

**Reading the name is only a convenience.** The lecturer's sentence is stored verbatim, so a
name that fails to parse costs the admin a read rather than a fact. Matching strips titles
(our data holds "RIO GUNTUR UTOMO, S.T., M.T., Ph.D." while a colleague writes "Pak Rio"),
and returns EVERY match rather than the closest one. Two lecturers with similar names is not
something to resolve by guessing.

**Applying it changes who sits in the room.** So the path goes through every hard rule the
solver normally enforces: not the student's own supervisor (C11), not already in another
sitting at the same time (C10), not on a slot they declared closed (C1), and meeting the JFA
requirement if the seat being replaced is Examiner 1 (C3). The JFA ranking table is imported
from the solver rather than retyped: a second copy would drift, and the drift would seat
someone the solver itself would refuse.

**One seat is swapped, the schedule is not re-solved.** Re-solving to honour one personal
arrangement would move other people's sittings for no reason they could ever be told. The
time and room stay; only the seat moves, and the old lecturer's answer is deleted and
replaced by a waiting row for the new one, because nobody has actually asked the replacement
yet.

The replacement is often **not on the KK candidate list** (C2). That is not a defect in the
nomination, it is what "minta tolong ke" means. It is reported to the admin as the deviation
it is, and she decides.

System-side selection of a **same-topic** replacement stays deferred, waiting on TANYA-39:
we have no lecturer topic data at all.
### v4.13, a student withdraws without cancelling the whole schedule (5 August 2026)

TANYA-32, Bu Lathifah's answer (53:00). Until today the only route was cancelling the ENTIRE
schedule, which throws away every approval from every lecturer because one student is not
ready.

Two decisions shape it:

**Notifying the lecturers is the default.** Four people have been told to be in a room. A
sitting that vanishes without word means four people turn up for something that does not
exist, and that failure is felt far more than an untidy schedule. Not notifying is still
possible, but it has to be deliberate. The reason is required, because that sentence is what
gets sent.

**The row is deleted rather than marked "cancelled".** Almost every calculation, export, and
blast reads the `jadwal` table without asking about status. A cancelled row left behind
would keep appearing as a real sitting in all of them, and patching dozens of readers one at
a time is how you create a defect that surfaces months later. The record is kept whole in
the audit log: date, session, room, examiners, and its last status.

The freed slot is left empty. Filling it means scheduling again and shifting sittings other
people have already accepted, purely for tidiness.

Undoing the withdrawal exists, but narrowly: only for students marked as withdrawn. A
student the importer rejected over bad data cannot be restored this way, because the cause
is in the sheet and restoring from here would only hide it.
### v4.14, stage 2 emptied: admin reminders, measuring a deadlock, merging lecturer data, C4 (5 August 2026)

Four remaining items, and three findings larger than the items themselves.

**2.13, TANYA-22.** What gets reminded is the ADMIN, never a lecturer. The value is not in
the sending but in the filtering: only what can be acted on today, ordered by what goes
overdue soonest. The trigger was deliberately not built, because a scheduler on a laptop
that closes every night is a reminder that quietly stops. On GCP it is one line of
infrastructure.

**2.14, TANYA-25 option 1.** It turned out to be half done already: the solver is free to
choose any day and session, and the only thing pinning a student to one date is C16. So what
was added is not a search but a measurement: when stuck, solve once more without the pins,
purely to learn whether the pins are the cause. The result is not stored.

**2.15, Bu Lathifah's request (36:37).** Five files merged into **235 distinct codes**,
against an official headcount of 183. Three things only she can settle:

- **52 codes are used in the working sheets but do not appear in the official list.** This is
  also why student rows get rejected by the importer with "supervisor code not in the
  lecturer master".
- **9 codes have conflicting JFA between files.** JFA decides who may be Examiner 1, so two
  disagreeing files means one of them schedules someone who does not qualify.
- 1 code has a conflicting KK.

Differences are reported, not resolved unilaterally: guessing a winner buries the thing that
needs deciding. Names are compared after titles are stripped, because raw, 170 of 235
"differ" only because one file writes `S.ST.` and another `S.St.`

**The phone numbers of 183 lecturers had never been read.** The column was in `Dosen FIF
2025.xlsx` from the start and was never mapped, while a comment in the importer actually
claimed phone numbers no longer existed anywhere. It matters at exactly one moment: a
lecturer who never linked Telegram can only be reached by phone, and those are the ones the
admin has to chase one at a time (item 2.7).

**TANYA-39 turns out to have been misstated.** Our documents said we had no lecturer topic
data at all. We do, in `Data Sipprop.xlsx`, for **112 lecturers**, with descriptions. The
parser for it even exists, in `app/sipprop_import.py`. What is missing is somewhere to put
it: the `topik_proposal` table that file targets disappeared in the v4.0 pivot. So C17
option 2 (a same-KK, same-topic replacement) is blocked by one table, not by data.

**2.17, C4.** Pembimbing 2 steps up to Pembimbing 1. Moved out of the solver on 5 August, and
the reasoning proved right while doing it: what changes is not who sits in the room but who
is RECORDED as Pembimbing 1, and that shifts a person's formal role on the record. The two
are swapped rather than one overwritten, so the former supervisor stays on the student's
file. It refuses when Pembimbing 2 is also unavailable in that slot, since promoting them
only moves the problem to the next person.

**2.16, and our own notes turn out to be wrong.** The work list said the availability file we
hold is "from another period", so 2.16 was treated as waiting on Bu Lathifah. Iqbal asked why
not just use `Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx`, and the question
was right. That file holds **the current period**: answers filled in up to **12 July 2026**,
from **177 lecturer codes** (of roughly 183), covering both Ganjil and Genap 2526.

Measured per period, each against its own window: **about 92 percent of answers parse from
the rules alone**, and the newest period is no worse than the older ones.

That figure briefly read 83 percent, and the cause was a mistake ALREADY recorded in
CLAUDE.md that then recurred: measuring with a window that does not match, and calling the
parser without the `polaritas_bawaan=False` the real bot uses. Both measured the harness
rather than the parser.

**A finding far more important than the coverage number.** Of 597 answers that parsed
successfully, **45 silently lost two or more dates** the lecturer had plainly written. The
shape is always the same: a list of dates where only the LAST number sits next to the month
name.

    "20, 22, 27, 29, 30 agustus"   ->  read as the 30th only
    "26, 27, 28 Agustus"           ->  read as the 28th only

This is more dangerous than failing. A failure reaches a person; this schedules a lecturer on
four days they had just closed, and nobody finds out until they do not turn up. It is also
exactly the complaint from a real conversation: "tidak bisa di tanggal 14 dan 15" coming back
as the 14th only.

The cause is one line: the date pattern could only bind a month name to the number touching
it, and the bare-day-number path was then skipped because a result already existed. Fixed by
flattening the list first, before the sentence is split, because the sentence splitter breaks
on " dan " and discards the month. After the fix: **45 becomes 24**, and some of those 24 are
artefacts of how it is measured rather than real losses. Coverage dipped slightly from 92.1
to 91.7 percent because three answers now refuse to parse instead of recording half of
themselves, which is exactly what should happen.
### v4.15, the 25-tool ceiling does not apply to the model we use (5 August 2026)

Since TANYA-1 (27 July) the figure **25 tools** has been quoted as a hard limit: with 25
registered, Hermes ignored its task and created a Hello World file instead. That number was
measured on a **local model** at a 64K window, then cited for weeks as a constraint without
anyone checking whether it still held. Iqbal suspected it did not, and he was right.

Re-measured on the model actually in use, `google/gemini-3.1-flash-lite`, with **all 26
tools** taken by introspection so they cannot drift from the real ones, and 49 real admin
sentences run twice:

| | |
|---|---|
| correct tool chosen | **49 of 49** |
| unstable (different answer on repeat) | **0** |
| average time | **3.12 seconds** |
| cost of the whole run | **$0.126** |
| prompt size | ~5,700 tokens per turn |

Three sentences were counted wrong at first, and all three turned out to be a NEW tool
answering correctly where the corpus expected an older one. The expectations were relaxed
**after** seeing the results, and that is written down plainly in the corpus file with the
reason, because relaxing expectations after seeing results is the easiest way to build a
test that tests nothing. What made it legitimate: all three were genuinely answered by the
tool that was chosen, not merely excusable.

**The rule to carry forward is not a tool-count limit**, it is this: a new tool whose
description overlaps an older one WILL take some of the older one's sentences. That is fine
while both answer, and becomes a defect the moment only one does. So the question when
adding a tool is not "are we near 25" but "does this description promise something another
tool already promises".

A note on method: the hard cost cap in the code refused to run at an estimated $0.31 for two
models. What was cut was the models, not the cases, because today's question was only about
the model in use. The third run was also dropped once it emerged that the "unstable" count
only compares the first two runs, so the third had been paid for without counting toward
anything.

**M1 to M6 status was still blank in the README** although M1 to M4 are working. Updated,
and it now names what holds everything up: not one button has been pressed by a human on
real Telegram.

**The regression gate CLAUDE.md refers to is no longer in use.** `apps/api/eval/` holds the
M1 bake-off of three local models on 60 sentences we invented ourselves. The reference was
replaced with the three tools actually in use, plus two lessons that have already cost time:
measure with a period that matches the sentence, and re-measure a number about behaviour
rather than quoting it.
### v4.16, lecturer topics imported, automatic matching struck out (10 August 2026)

**The `topik_dosen` table now holds 110 lecturers**, from `Data Sipprop.xlsx` through
`scripts/impor_topik.py`. Principle 6 names SiPProp as the single source for topic data, but
no route in ever existed. Columns are found by header name rather than position: the CITI
tab puts contact before topic and DSIS does the reverse, so reading by position would swap
the topic for a phone number without a single error.

**And using it is struck out of this KP's scope**, on Iqbal's decision, after measuring:

| What was measured | Result |
|---|---|
| History predicting the examiner (leave-one-out, 176 sittings) | **no better than chance**, and worse than chance in the top 2 |
| The candidate list the **admin** writes herself | fixes only **23%** of pairs; in 35% of sittings the examiner is not on that student's list at all |
| "Has examined before" as a sign of expertise | **86%** of the titles a lecturer examines share no word with the topic they declared |
| Topic data coverage | **110 of 183** official lecturers, so any method has a 60% ceiling |

The conclusion is not "history failed" but that **the target is not determined by any data
we hold**: real assignments are decided by the admin for reasons that were never recorded.
Building a matcher and then measuring it against this benchmark would produce a low number
that means nothing. Replacement examiners stay the admin's job, with `ganti_penguji` doing
the validation. Reproduce with `scripts/ukur_cadangan.py`.

**Files:** `apps/api/app/models.py`, `apps/api/scripts/impor_topik.py`,
`apps/api/scripts/ukur_cadangan.py`, `alur-jadwal.md`
### v4.17, a student asks to move, and the dispute flow audited (10 August 2026)

**`pindah_jadwal` (`app/pindah.py`).** Students see their schedule in SIPETA, not through
our bot, so a student who cannot attend contacts the prodi and the admin does the moving.
Before this the admin had three routes and all three were wrong: `mahasiswa_mundur` takes
the student out of the period, `susun_jadwal` tears up the whole schedule, and
`kendala_dosen` is the lecturer's path. It is the mirror of `ganti_penguji`: the time moves,
the people stay.

**An audit of the dispute flow found 15 holes, all closed.** Three destroyed data silently
and not one was caught by an existing test:

| | What | Consequence |
|---|---|---|
| C1 | Status written without reading the current one | Examiner A objects, examiner B presses Accept, A's objection is erased from the status. The sitting is trapped: gone from `kendala_dosen`, refused by `selesaikan`, no withdraw button, blocking a re-solve, while `status jadwal` still reports it |
| C3 | Re-solve did not preserve `final` status | One objection demoted every SIPETA-exported sitting to draft, deleted the lecturers' answers, and left no marker. The uploaded file becomes fiction |
| C4 | `versi` not raised in `pindah` and `ganti_penguji` | `.ics` uses `versi` as SEQUENCE, so the lecturer's calendar **discards** the update and they arrive at the old time |

The rest: silent mutations with no tool to send them (C2), a dead pagination button whose
data was `jadwal` while the recognised token is `/jadwal` (C8), a lecturer's suggestion
quietly binding the solver while the bot said otherwise (C12), and sitting ids reused after
a re-solve so an old button could hit another student's sitting (C10).

**C12 was decided by Iqbal: the behaviour is right, the bot's wording was fixed.** A date a
lecturer suggests does bind, and the admin can revoke it through `permintaan_dosen`.

**Files:** `apps/api/app/pindah.py`, `apps/api/app/status_jadwal.py`,
`apps/api/app/dosen_bot.py`, `apps/api/app/pengganti.py`, `apps/api/app/penjadwalan.py`,
`apps/api/app/blast_jadwal.py`, `apps/api/app/kendala.py`, `apps/api/app/permintaan.py`,
`apps/api/app/mcp_server.py`
### v4.18, numbers for the proposal and for GCP (10 August 2026)

Requested by the people writing the research proposal, and it closes one of the three
pre-deployment decisions.

| Students | Time | Peak RSS | Status |
|---:|---:|---:|:---|
| 100 | 9.6 s | 165 MB | OPTIMAL |
| **437** | **44 s** | **398 MB** | OPTIMAL |
| 600 | 51 s | 692 MB | OPTIMAL |

Growth is close to linear rather than exponential. **1 GB is enough**, reversing the
assumption that "0.25 vCPU and one gig will not fit".

**Corrected the same day, and this entry is deliberately not fixed quietly.** It originally
also claimed 8 workers bought only 2 percent over one worker, and advised lowering
`num_workers` and trimming vCPU. **That measurement was invalid.** `solver.py` sets
`num_workers` AFTER the solver object is built, so a patch from outside was overwritten
every time and all four figures were 8 workers measured four times; the 2 percent was noise.

After the worker count became an argument, `selesaikan(worker=...)`, so it could actually be
varied, the result reversed, on 437 students over 30 days:

| Workers | Time |
|---:|---:|
| 1 | **144.4 s** |
| 2 | 27.6 s |
| 4 | 44.3 s |
| 8 | 39.2 s |

At the real production limit of 120 seconds, one worker consumes **120.2 seconds, the entire
budget with no margin**, while eight finish in 38. So it is the memory that has room,
**not the processor**: do not trim vCPU and do not lower `num_workers`. The 2 and 4 worker
figures move around because the worker count changes the search order; the only firm result
is that one worker is far slower.

Reproduce from `apps/solver` with `python -m penjadwal.bench`.

An honesty note that belongs in the proposal: the test instance is synthetic and closes 15%
of slots **uniformly at random**, whereas real lecturers close dates in **clusters**. So
these numbers are valid as a measure of problem size but understate the real difficulty. The
more interesting finding is exactly that: what decides feasibility is not the student count
but the structure of lecturer availability.

**Files:** `apps/solver/penjadwal/solver.py`, `apps/solver/penjadwal/bench.py`,
`README.md`, `LANGKAH-BERIKUTNYA.md`
### v4.19, numbers that had only ever lived in code comments (10 August 2026)

Found during a documentation audit. Each one is the reason behind a decision, and without
being recorded here those decisions read as arbitrary to anyone revisiting them.

**31% of 538 request answers name a NIM** (`permintaan.py:82`). The rest identify the
student some other way, most often "semua mahasiswa bimbingan saya". This is why that
sentence is answered from the database through the `SEMUA_BIMBINGAN` regex rather than
handed to the model: who a lecturer supervises is something we know for certain, and
guessing it means putting somebody else's student on the requested date.

**Six runs on identical input produced three different schedules** (`solver.py:427`). Eight
parallel workers let CP-SAT return whichever optimum turns up first, and all of them are
valid. This **invalidates the S-06 claim in SPEC** that the solver is deterministic: what
makes a schedule stable is not a property of the solver but the hint of the previous
schedule. Measured: **2 of 60 sittings survive without the hint, 58 with it**
(`penjadwalan.py:140`).

**Charging Pembimbing 2 pushed the busiest lecturer's load to 66 when real maximum
attendance is 36** (`solver.py:373`). Since Pembimbing 2 stopped being required, counting
them made the C7 objective steer by a load nobody carries.

**UNKNOWN after 150 seconds became OPTIMAL** on 437 students once
`AddMultiplicationEquality` was replaced by `z >= y + e - 1` (`solver.py:354`). The earlier
changelog recorded only 0.63 seconds to 0.24 on a 60-sitting instance, which understates it
by an order of magnitude: on the real instance it is the difference between having a
schedule and having none.

**1 of 6 sittings kept its room** before the room-preservation fix (`solver.py:495`). A room
that moves invalidates approvals already collected, because accepting 10.00 in TULT 0501 is
not accepting 10.00 somewhere else.

**Files:** `docs/DEVELOPMENT_PLAN.md`, `docs/SPEC.md`

### v4.20, DOC_STANDARD enforced, starting with my own violations (11 August 2026)

Iqbal pointed out that everything written yesterday went into `docs/` in Indonesian, while
DOC_STANDARD section 1 puts `docs/` in English. Correct, and I had broken it repeatedly
without once opening the file that exists to be read first.

Checking the scope found something larger: **three rules in that document had never been
followed since the day it was written.**

| Rule | What was actually true |
|---|---|
| Section 1, `docs/` in English | The changelog had been Indonesian since v4.3, about 363 lines, plus 121 lines I added and a TOOLS.md written entirely in Indonesian |
| Rule 7, no em-dashes | 278 in `docs/`. Two hundred were already there on 27 July, the day the standard was written |
| Rule 2, entries list the files they touched | 0 of the last 8 entries did, including my own four |

All three are now enforced. Entries v4.3 to v4.19 are translated, 266 em-dashes are gone,
and v4.16 to v4.19 carry file lists.

**This entry exists because of rule 1**, which says entries are never edited after the
fact. Translating v4.3 to v4.19 is editing them. The rule protects decisions from silently
changing shape, and a translation changes the language rather than the decision, so its
spirit holds. Recording the sweep as its own entry is the form rule 1 actually asks for:
history grows rather than quietly differing. What was deliberately NOT done is adding file
lists to the old entries, because that adds new content to an old record.

**What stays Indonesian, on purpose:** `alur-jadwal.md`, the verbatim bot wording in
MESSAGE_CORPUS (rule 5), lecturer utterances quoted as parser examples, and the Function
column in TOOLS.md, lifted from tool docstrings that are Indonesian because the model
reads them.

**A guard so this does not rot again:** `apps/api/scripts/periksa_dokumen.py` checks the
four things this document promises. Three rules going unenforced for two weeks is not a
discipline problem, it is a rule nobody could check.

**Files:** `docs/DEVELOPMENT_PLAN.md`, `docs/BAKEOFF-NLU.md`, `docs/BASELINE_MANUAL.md`,
`docs/USER_JOURNEY.md`, `docs/TOOLS.md`, `docs/DOC_STANDARD.md`, `docs/ARCHITECTURE.md`,
`docs/SCHEDULING_RULES.md`, `docs/SPEC.md`, `docs/TECH_STACK.md`,
`docs/MESSAGE_CORPUS.md`, `README.md`, `CLAUDE.md`,
`apps/api/scripts/buat_katalog_alat.py`, `apps/api/scripts/periksa_dokumen.py`

### v4.21, the dispute flow rebuilt, and four bugs that corrupted data (11-12 August 2026)

Iqbal ran a full demo on real Telegram, both bots, and wrote up 20 findings. It is the
first time the system was used consecutively by a person, and it was worth more than any
automated test: most of what follows passed every test we had.

His own verdict on the worst of it: the dispute stage was "sangat jelek", and it is the
most complex stage in the system.

**One finding explains why it felt broken.** He pressed Ada kendala and wrote "Ganti ke
hari jumat sesi 2 ada acara", meaning move it there. The bot recorded "TIDAK BISA
dijadwalkan Jumat 28: sesi 2", the exact inversion, and stored it as his availability for
the whole period. It recorded him as unavailable at the time he was asking for.

**D1. A dated sentence in dispute mode means MOVE THIS SITTING.** The lecturer pressed a
button on one defence, and that context is stronger evidence than any verb in the
sentence. The first attempt was too broad and an existing test caught it: "ada rapat
prodi, saya tidak bisa hari Senin" names the day they CANNOT do, and reading it as a
destination moves the sitting onto it. So a date becomes a target only when a move marker
introduces it. Nothing else in the sentence separates "move it to X" from "not X".

**D2. Session or whole day is asked, not guessed.** Rule TANYA-18 is right that a lecturer
who cannot do Wednesday cannot do any of their Wednesday sittings, but that is
indistinguishable from "move this one to Friday session 2", where sweeping Friday closes a
day nobody closed. Guessing is wrong in both directions, so the bot echoes what it
understood and asks once, with two buttons.

**D3 and D4. An objection is honoured by MOVING one sitting.** Until now the only way was
`susun_jadwal`, which replaces every sitting in the period, so lecturers who had already
accepted were asked again and the blast went to everyone. `pindah_jadwal` existed but
demanded a destination the admin does not have: they know which sitting is in trouble, not
which slot is free. Leaving the time empty now means find one, and the lecturer's own
proposal is tried first, read from the audit entry `usul_waktu` already writes. Re-solving
is offered only when nothing fits, and it says so. Notifying only the affected people
follows from moving one row rather than needing its own mechanism.

**D5. Accepting one sitting no longer closes the list.** A button press edits the message
being read, so the confirmation overwrote the schedule list, and the reply carried no
buttons at all. A lecturer with 36 sittings had to know to type /jadwal, 35 times. The
list is now re-sent below, and a Terima semua button exists at last: the function has been
there for weeks but only reachable by typing a phrase nobody guesses.

**B1. Periods never reset, and the cause was not the date range.** `periode.py` and
`mcp_server.py` looked periods up by `sheet_id`, so the same spreadsheet meant the same
period row. Availability, requests, and schedules from last semester stayed attached.
Starting a period now creates a new row and archives the old one, with a preview first
because getting this wrong destroys data.

**B2 and B3 turned out to be one bug with three symptoms.** Three answers carry nothing
and mean a great deal: "bebas", and "tidak ada" for each of the two request questions.
None of them produces a row, because `Ketersediaan` and `Permintaan` store obstacles and
these people have none, so none could be told apart from a lecturer who never opened the
message. The lecturer bot said "Belum ada", the admin bot counted them as not filled in,
and the sheet was written blank. Recorded in the audit trail that already held "bebas",
through one shared reader in the new `jawaban.py`.

**And that shared reader mattered more than the feature.** The trail carries no period
unless filtered, and only one of the four readers filtered. B1 had just made a new period
per semester normal, so the other three would have reported last semester's "bebas" as an
answer for a period the lecturer has not seen.

**B4 is not a data bug.** The tool reads from the database and is correct; the model
answered from conversation memory without calling it. The persona now forbids that, and
`jelaskan` stamps every answer with the last import time. Stated plainly because it
matters: a rule in a prompt is a weaker guarantee than code, and the stamp is what makes a
stale answer visible as stale without depending on an obedient model.

**Two bugs found while reading, neither reported.** `pindah.periksa` never refused
weekends, which the solver never chooses, so the admin path could park a defence on a
Saturday. And Terima semua selected every waiting row for that lecturer with no period
filter, so one press would accept last semester's leftovers.

**Files:** `apps/api/app/jawaban.py` (new), `apps/api/app/pindah.py`,
`apps/api/app/dosen_bot.py`, `apps/api/app/kendala.py`, `apps/api/app/periode.py`,
`apps/api/app/permintaan.py`, `apps/api/app/blast.py`, `apps/api/app/tulis_sheet.py`,
`apps/api/app/baca_ketersediaan.py`, `apps/api/app/jelaskan.py`,
`apps/api/app/mcp_server.py`, `docs/TOOLS.md`, `LANGKAH-BERIKUTNYA.md`

### v4.22, the last seven demo findings, and two bugs nobody reported (12 August 2026)

Iqbal asked for all seven remaining findings at once. All are closed. Two of them are
worth reading even by someone who never saw the demo.

**Finding 12 arrived with no measurement, so it got one first.** Our own handling is 3 to
11 ms. The model call is 2.1 to 2.7 s, measured on the model actually in use. The
timeouts in the log are read timeouts on a 50-second long poll, which is ordinary rather
than a fault.

So the slowness was structural. Updates were handled one at a time, so one lecturer's
sentence held everyone for three seconds; after a blast, 183 lecturers answer inside the
same window and the last waits nine minutes for three seconds of work. Four queues now,
one thread each, lecturer mapped by id. **Not a plain thread pool**, because two messages
from the same person must stay in order: the conversation has state, and "isi" followed
by the sentence must not interleave. Four rather than twenty because SQLite has one
writer and more queues only move the queue.

**Finding 15, the solver.** Iqbal's read was that the schedules looked fine, and they do,
but observation is not verification: a wrong solver does not raise, it produces a
plausible schedule that seats one lecturer in two rooms at once. `periksa_solver` runs
the independent checker over real data and a 437-student instance: OPTIMAL in 25.1 s,
every student scheduled, zero hard-rule violations, and the checker still catches all 10
injected violations.

It also prints what it does NOT check, with each rule's keeper. Eleven of eighteen are in
the model; the other seven live in the bot, the importer, or the data. Reading "0
violations" as "C1 to C18 are safe" is the mistake that list exists to prevent.

**Finding 1, deep link.** One tap in an email links the account and opens the menu.
Stated plainly because it is a real loosening: the token IS a key, one factor where the
old path needed two. Iqbal chose it deliberately, fenced by single use and seven days,
and the code-plus-OTP path stays because closing the only fallback is how people end up
locked out.

**Finding 2, admin access.** It lived in one line of a Hermes .env outside the repo. The
table is the truth now and the .env is written from it, in place, so the bot token beside
it survives. **There is no tool for adding an admin, deliberately**: a tool that grants
access is a tool the bot can be talked into using on itself.

**Findings 5, 14 and 3** are smaller: the lecturer menu now follows the period's phase
and shows the deadline through `blast._batas`, which still refuses to invent one; and the
Skema column, which the importer and the export have supported since 10 August, is
finally produced by the dummy fixture, so `uji_alur` proves it survives to the SIPETA
file instead of every row reading REGULER.

**Two bugs found while reading, neither reported.** The Menu utama button was DEAD after
the schedule went out, because its handler sat inside the availability flow: every Menu
utama button in the dispute stage answered "I only handle availability filling", in the
phase that has the most buttons. And Terima semua selected every waiting row for that
lecturer with no period filter, so one press would have accepted last semester's
leftovers, invisible while a period lasted forever and live the moment B1 made new
periods normal.

**Tool-choice gate after all of it: 52/52 at 29 tools, zero instability, $0.15.** Above
the 51/52 baseline rather than merely holding it, and the two new tools cost nothing.

**Files:** `apps/api/app/tautan.py` (new), `apps/api/scripts/admin.py` (new),
`apps/api/scripts/periksa_solver.py` (new), `apps/api/app/dosen_bot.py`,
`apps/api/app/bot_dosen.py`, `apps/api/app/models.py`, `apps/api/app/blast.py`,
`apps/api/app/config.py`, `apps/api/app/mcp_server.py`,
`apps/api/scripts/buat_dummy.py`, `apps/api/scripts/uji_alur.py`, `docs/TOOLS.md`,
`docs/bukti/periksa-solver-20260812-0343.json`

### v4.23, the solver memory figure was wrong, and the RAB is what caught it (12 August 2026)

Iqbal asked for a costing document for the GCP proposal. Building it meant re-running
every measured number, and one of them did not survive.

**v4.18 recorded 398 MB peak for 437 students and concluded "1 GB is enough".** That
conclusion was wrong, and the cause is visible the moment it is checked: `bench.ukur_memori`
reads RSS **after** `selesaikan` returns, when CP-SAT has already released its search
structures. Re-measured by sampling RSS **while** the solver runs, in a separate process per
size:

| Students | Workers | True peak | Time |
|---:|---:|---:|---:|
| 437 | 1 | 996 MB | 96.5 s |
| **437** | **2** | **1,520 MB** | **22.0 s** |
| 437 | 4 | 2,280 MB | 25.5 s |
| 437 | 8 | **3,510 MB** | 20.5 s |
| 600 | 2 | 2,067 MB | 31.2 s |
| 600 | 8 | 3,505 MB | 22.6 s |

Residual RSS after the solve finishes is 413 MB, which is almost exactly the 398 MB that
was recorded. So the old number was not noise: it was the right measurement of the wrong
moment.

**This one would have been expensive to find in production.** A 1 GB container does not
slow down when it runs out of memory, it gets killed, and the schedule never appears. The
cause would have been hard to guess from the symptom.

**A second finding falls out of the same table, and it saves money: two workers are as fast
as eight and use less than half the memory.** 22.0 s against 20.5 s, 1.5 GB against 3.5 GB.
The v4.18 warning still stands, do not drop to ONE worker, that costs 96.5 s. But the jump
from two to eight buys nothing here.

`bench.py` is left as it is for now, deliberately. Iqbal is still running demos against the
current build and asked for no code changes, so the measurement method is recorded here and
the RAB carries the corrected figures. **The fix belongs with the GCP migration**, together
with the OpenRouter to Vertex AI move.

**Files:** `docs/DEVELOPMENT_PLAN.md`, `LANGKAH-BERIKUTNYA.md`, `RAB-GCP.md` (outside repo)

### v4.24, the benchmark that lied is fixed, and one open question is closed (12 August 2026)

Three things done while Iqbal was testing the demo, all deliberately outside the bot path
so his run stays valid.

**`bench.ukur_memori` still used the method proven wrong the day before.** It read RSS
AFTER `selesaikan` returned, when CP-SAT had already released its search structures, so
437 students read as 398 MB when the true peak is 3,510 MB. Fixed by sampling during the
solve and running each case in its own process. The second half matters as much as the
first: RSS never falls back after it rises, so measured sequentially in one process the
100-student case read 930 MB, higher than the 600-student case, which is impossible and
was pure artefact.

Worker count is now an axis, because that is what memory tracks. 437 students take 1.5 GB
at two workers and 3.5 GB at eight, while 600 students at two workers take 2.1 GB. The
student count is not what fills the machine.

**Hermes supports webhooks, and that closes the largest open cost question.** Checked in
its own source, `plugins/platforms/telegram/adapter.py:3576`: `TELEGRAM_WEBHOOK_URL`,
`TELEGRAM_WEBHOOK_PORT`, `TELEGRAM_WEBHOOK_SECRET`, with a docstring that names cloud
deployments and waking a suspended machine as the reason it exists. That is exactly the
scale-to-zero the whole cost argument rests on, so the Rp 0 compute figure in the costing
stands on a capability that exists rather than on hope. Our own lecturer bot still polls
and still has to change, but that is work, not an unknown.

**Vertex AI in Jakarta is half answered.** Google's docs list `asia-southeast2` as a
Gemini Enterprise Agent Platform region, but the model-by-region table could not be
retrieved, and "the region is supported" is not "this model is served there". Recorded as
half answered rather than closed, with the one command that settles it.

Also written, not implemented: the per-prodi admin restriction from Pak Rifki's GCP
document. Five admins across four study programmes, `Mahasiswa.prodi` stored but used
nowhere, and three questions that have to be answered before any code is written. It
touches the approval path Iqbal is testing, so it stays a note.

**Measured twice, and the second run says something the first could not.** Memory is
stable across runs (1,515 against 1,520 MB for 437 students at two workers, three parts in
a thousand) but **time is not**: the same case took 22 s on an idle machine and 53 s while
this laptop was doing other things. The costing now carries ranges rather than the better
number, because a single figure taken from an idle laptop is a promise nobody can keep in
production.

Nothing in the conclusion moves. Every case still solves to OPTIMAL, and the slowest
(74.5 s) still sits under the 120 second production limit.

**Files:** `apps/solver/penjadwal/bench.py`, `RAB-GCP.md`, `LANGKAH-BERIKUTNYA.md`

### v4.25, four questions that were never in the question list (12 August 2026)

Iqbal asked for the unanswered questions to be put in TANYA and checked for duplicates.
Reading the eight open ones one by one found that **three of the four had been written
down somewhere else and never counted as open questions**, which is exactly how a question
stops being chased.

- **TANYA-42, who maintains this after the internship.** Bu Lathifah asked twice on 4
  August, forcefully, and it has sat in section 13 as prose ever since. Never in the table
- **TANYA-43, may the period range widen by itself.** Measured on 5 August: 437 students in
  19 days returns UNKNOWN after giving up at 90 seconds, in 30 days OPTIMAL in 30. It
  blocks scheduling at real scale, and it was recorded only in a planning file
- **TANYA-44, is Gemini served in the Jakarta region.** The single risk that can invalidate
  the reason for choosing GCP at all
- **TANYA-41, must each programme admin be restricted to their own students.** New, from
  Pak Rifki's GCP document

**Decision recorded with it: one pool of admins for now**, no per-programme split. The
question goes to the demo in front of the five admins who will actually use it. Building
the split before anyone asked for it means guessing at a shape and unpicking it later;
adding a restriction on top of one pool is far cheaper than removing the wrong one.

**TANYA-40 was narrowed rather than answered.** Traced properly, the SDM data is not
needed for anything: the system uses three columns, and all three come from the sheet the
admin fills. What is actually needed is much smaller and answerable the same day, 75
lecturers with a gap in one of those columns, and the file is already generated.

**Section 6 is now marked [LAMA]**, because it carries a second M1 to M6 that disagrees
with the README's. Two schemes sharing names is how a reader ends up confidently wrong.

**Files:** `alur-jadwal.md`, `LANGKAH-BERIKUTNYA.md`, `docs/DEVELOPMENT_PLAN.md`

### v4.26, the project is called SiTa (12 August 2026)

**SiTa, short for Sistem Sidang Akademik.** Decided at kickoff and voted on 30 July; done
now rather than later for a reason that is not impatience, see the calendar note below.

Iqbal set the boundary: **everything except the bot tokens.** Telegram tokens stay as they
are until the GCP migration, because `telegram_id` is bound to the old bot and swapping the
token forces every linked lecturer to link again. Doing that once, at migration, to the
final bots, is one interruption instead of two. So `@sijadwal_ai_bot` still appears in
`apps/api/README.md`, on purpose, with a note saying why.

**The inventory came before the replacement, and it earned its keep.** 36 files and 72
occurrences in the repo, 10 files and 46 outside it, in six different casings. Four things
had to KEEP the old name and a blind replace would have broken three of them: the running
bots' usernames, the `mcp__sijadwal_stub__echo` line in `infra/README.md` recording a 27
July experiment, everything under `hermes-test/`, and the filename of the archived v3
proposal. Rewriting a record of something that happened makes it stop matching the log it
came from.

**The calendar UID is the part worth remembering.** `kalender.py` builds an event UID
ending `@sijadwal.fif`, and that string is the event's identity in a lecturer's calendar.
Changing it means every `.ics` sent afterwards arrives as a NEW event rather than an update,
leaving the old one behind forever.

Today that costs nothing: one person has imported our `.ics`, with dummy data, in a demo.
After production starts, 183 lecturers hold events with the old UID and the same change
would quietly duplicate every one of them. **So the rename was cheap precisely because it
happened before real use, and the code now carries a note saying not to touch that domain
again.**

Also renamed: the database file (the existing one moved with it, row counts checked before
and after), `mcp_sijadwal.py`, the MCP server name so Hermes now sees `sita:*`, the Hermes
profile config, the Postgres database names in CI and Alembic, and every document in and
out of the repo.

**One mistake in the sweep, caught the same day and reverted.** `docs/archive/` was
rewritten along with everything else, and it should have been excluded exactly the way
`hermes-test/` was. Those ten files record what was true in July; renaming inside an
archive makes it stop matching the meeting notes and screenshots it came from.
`docs/archive/0-BACA-DULU.md` now says so at the top.

A second, smaller one: sentences that were ABOUT the old name got rewritten too, so
LANGKAH-BERIKUTNYA read "seluruh teks bot yang menyebut SiTa" where it meant SIJADWAL. A
blind replace cannot tell a name being used from a name being discussed.

**Files:** 36 in the repo, most of them one line. Notable: `apps/api/app/kalender.py`,
`apps/api/app/verifikasi.py`, `apps/api/app/tautan.py`, `apps/api/mcp_sita.py`,
`apps/api/app/config.py`, `CLAUDE.md`, `README.md`, `alur-jadwal.md`,
`docs/archive/0-BACA-DULU.md`

### v4.27, the first two GCP blockers, and who owns the schema (13 August 2026)

Iqbal is still demoing on the laptop, so the rule for this phase is that **nothing the
demo touches changes behaviour.** Both pieces below are second doors, not replacements.

**Webhook, because the whole cost argument rests on it.** Cloud Run bills per second the
container is alive and sleeps it when idle, which is impossible while the bot is the one
asking Telegram for updates. Polling holds the container up 24 hours a day. At our volume
that is the difference between Rp 0 and roughly Rp 35 million a year, so this is not a
tidiness change, it is the reason the RAB number is what it is.

**Polling is not removed and is still the default.** A laptop has no public HTTPS address,
so polling is the correct choice there. Both doors call the same `bot_dosen._kerjakan`,
which is deliberate: two copies of bot logic that must be kept identical is the easiest way
to let production quietly diverge from what was tested.

Two decisions inside `webhook.py` worth keeping:

- **The secret is required, and the service refuses to start without it.** The webhook URL
  is public. Without checking `X-Telegram-Bot-Api-Secret-Token`, anyone who guesses the
  address can post updates the bot treats as a real lecturer: accepting a defence, filing an
  objection, changing availability, in someone else's name. A wrong secret gets a bare 403,
  because the sender is not Telegram and telling a guesser which half was wrong helps them
  guess again
- **A malformed body gets 200, not 400.** Telegram retries anything not answered 2xx, and a
  body that would not parse will not parse better the second time

**The test was flaky and the flakiness was worth reading.** `do_POST` answers 200 *before*
dispatching, so when `urlopen` returns, the handler thread may not have reached `_kerjakan`
yet. Asserting immediately passed most runs and failed some. The misleading part is what a
failure did next: the `finally` put the real `_kerjakan` back while that thread was still
running, so the test update went into the real bot's queue, and the log then showed the real
handler running as if the patch had never applied. The fix is to wait for the dispatch; the
answer-before-work order is correct and stays.

**One image, with the solver inside**, because `penjadwalan.py` calls the solver through a
plain import. Splitting them adds a network boundary where there is now a function call,
which is an architecture decision, not packaging. The image carries the memory note: never
under 2 GiB, since a container that runs out mid-solve is killed rather than slowed, and the
symptom does not point at the cause.

**Requirements traced rather than trusted.** `fastapi`, `uvicorn` and `pydantic` were
kickoff leftovers that nothing imports, and fastapi was not even installed. Removed.
`psutil` added, which `bench.py` had needed all along. `alembic` and `psycopg2-binary`
uncommented, alembic inside the image so `alembic upgrade head` runs from the same container
as the bot.

**Who owns the schema, which is the part that would have bitten silently.** `init_db` called
`create_all` unconditionally. On Postgres that gives the schema two owners: `create_all`
builds whatever the models say right now, `alembic upgrade head` builds what the migrations
say, and nothing compares them. On a fresh database it also breaks loudly, because whichever
runs second finds the tables already there. `init_db` now creates tables **only on SQLite**
and refuses to start on Postgres against an empty database, naming the command to run.
SQLite keeps `create_all` plus `_tambal_kolom`, because a laptop has no deploy step to hang
a migration on.

**The baseline migration exists now**, 19 tables, generated and then checked rather than
trusted: a database built by `alembic upgrade head` and one built by `create_all` were
compared column by column. 144 columns each, zero differences. No dialect leakage, which the
portable-types-only rule in `models.py` earned.

**`scripts/periksa_migrasi.py` keeps it that way.** The failure it exists for is specific:
add a column to `models.py`, forget the migration. On SQLite `_tambal_kolom` adds it
silently and every test passes; on Postgres that function does nothing by design, so every
read of that table fails with "column does not exist" **after deploy**, and the people who
meet it are lecturers. The script builds both schemas and diffs them. It was verified by
adding a fake column and confirming it was caught, because a check nobody has seen fail is
not yet known to work.

Its own bug, kept as a note: `with sqlite3.connect(...)` closes the transaction, not the
file, and on Windows a file still held open cannot be deleted, so the temporary directory
failed to clean up and the script died right after its work succeeded.

**Files:** `apps/api/app/webhook.py` (new), `apps/api/scripts/periksa_migrasi.py` (new),
`apps/api/alembic/versions/68898a51c7be_baseline_skema.py` (new), `Dockerfile` (new),
`apps/api/app/db.py`, `apps/api/requirements.txt`, `.env.example`, `alur-jadwal.md`

### v4.28, three things the deploy would have broken quietly (13 August 2026)

Iqbal read Google's own documentation and found that **no managed Gemini endpoint exists
in Jakarta**, and that the whole flash-lite family is absent from every Asia Pacific
region. If that holds, it does not adjust R1 in the RAB, it answers it the other way: the
reason for choosing GCP at all was the Jakarta data center.

He asked the right follow-up: can this be confirmed from the CLI rather than from docs.
**It can, and the answer is stronger.** Documentation states intent, and a page that has
not been updated still reads convincingly; an API call states fact. `CEK-GCP.md` holds the
commands, to be run in Cloud Shell rather than installed locally, since neither gcloud nor
docker exists on this laptop. It closes R1, R2 and R3 in one session, including real prices
from the billing catalog instead of the current +30% assumption.

His decisions, taken from the three findings: app in Jakarta with the model called in
Singapore, since what leaves the country is one availability sentence carrying no name,
NIM or lecturer code; the GCP demo runs **beside** the laptop on `@sita_chatbot` rather
than replacing it; and the first deploy carries the lecturer bot only.

**Three problems found while tracing the code for that plan. None was on any list.**

**One: the export writes to a disk that Cloud Run throws away.** `ekspor.py` saves the
`.xlsx` to `keluaran/` and returns the filename as text. On a laptop the admin opens the
folder. On Cloud Run that folder dies when the container sleeps, and nobody can retrieve
it. What makes it dangerous is not the loss but the report: the tool still answers
"berhasil" and names a file that is already gone, and this is the **last step of the whole
process**. The schedule is finished, then the result evaporates.

Guarded rather than solved, deliberately. Both tools are only ever called from the admin
bot, and the admin bot is not being deployed yet, so uploading to Cloud Storage rides with
it. What is in now is the honest refusal: on Cloud Run both tools decline and say to run
the export from the laptop. The check sits at the very top of `sipeta`, before anything is
marked final, because marking sittings final and then failing to write leaves final
sittings with no file. `K_SERVICE` is set by Cloud Run itself, so it is not a guess.

The `.ics` path is **not** affected, checked rather than assumed: it is built in memory and
sent straight to Telegram as a document (`app/blast.py:58`).

**Two: without a `.dockerignore`, `COPY apps/api` puts the database inside the image.**
`apps/api` held `sita.db` and two `sijadwal-sebelum-reset-*.db` backups. The image goes to
Artifact Registry, so that ships lecturer and student data into a registry, the same
exposure the git history purge was done to remove, relocated. The older backup held **198
lecturers and 504 students**, real ones. Both were deleted; neither was tracked by git.

The ignore file also excludes `docs/` and every `.md`, which was verified rather than
assumed: every reference to `alur-jadwal.md` or `MESSAGE_CORPUS` in the runtime code is in
a comment.

**Three: the webhook aborted connections, and the test had been telling us so.** A run of
30 self-tests failed 3 times with `WinError 10053`, always on the request AFTER a rejected
one, which is exactly how such a bug hides.

The cause: `do_POST` answered 403 or 404 **without reading the request body**. Closing a
socket with unread incoming data makes Windows send RST instead of FIN, so the other side
sees a broken connection rather than the rejection that was in fact sent. In production the
other side is Telegram, and what it would see is not our 403 but a connection failure.
Answering without reading looks like the careful thing to do and is the opposite.

The body is now always read first, capped at 1 MB, and the test asserts the 403 body is
actually readable by the client rather than merely dispatched. 0 failures in 40 runs,
against 3 in 30 before. This is the second time this week that flakiness turned out to be
the finding rather than noise.

**Files:** `apps/api/app/webhook.py`, `apps/api/app/ekspor.py`, `.dockerignore` (new),
`CEK-GCP.md` (new, outside the repo)

### v4.29, the region question answered, and the answer is no (13 August 2026)

Iqbal ran the checks himself against the real project. Three of the RAB's seven risks are
now closed with evidence rather than reading, and one of them closed the wrong way.

**R1: Jakarta does not serve Gemini.** Same project, same token, same request body, same
minute: `us-central1` 200, `asia-northeast1` 200, `asia-southeast1` 200, `asia-southeast2`
**400 FAILED_PRECONDITION**. Three regions answer and one refuses, so the difference is the
region, not billing, not permissions, not the request. That matters because
FAILED_PRECONDITION usually means billing is off, and the controlled comparison is exactly
what rules that reading out: billing cannot be on in three regions and off in a fourth.

The proof to quote is the comparison, not the error text. The error names no region at all.

Also settled: **flash-lite does not exist anywhere in Southeast Asia.** All three versions
return 404 in Singapore. The NLU model we use today has no direct equivalent here, and the
nearest available is `gemini-2.5-flash`.

Iqbal's decision: app stays in Jakarta, model is called in Singapore. What crosses the
border is one availability sentence with no name, NIM or lecturer code in it, because that
is all the prompt ever contains. The RAB now states the residency claim in two halves,
**data stored in Indonesia, model processing in Singapore**, because claiming more than
that would not survive anyone checking.

**A wrong claim of mine, retracted the same hour.** I reported the billing catalog as a
third independent source, since it lists no Gemini SKU for Jakarta. It is not evidence:
every Gemini SKU is tagged `global` in the region field, including the ones serving
Singapore, so Jakarta's absence means nothing. Two sources, not three, and both hold. This
is the same failure mode this project keeps meeting, and this time I was the one who
produced it, three messages after warning about it.

**R2 was corrected, not closed.** Jakarta has `nvidia-rtx-pro-6000` in two zones alongside
T4. The documentation read on 11 August said T4 only, and on that basis we had both written
off running a model in Jakarta. The API list disagrees, which also means scheme C is now
the only way to process lecturer sentences inside Indonesia, rather than a purist's option.
Its numbers were computed for L4 and need redoing.

**R3 is answered with real rupiah.** Prices come from the Cloud Billing Catalog for
`asia-southeast2`, so the +30% Jakarta assumption and the exchange rate both disappear from
the document. Cloud Run is Rp 0,390366 per vCPU-second and Rp 0,043374 per GiB-second;
Cloud SQL micro is Rp 247,59 per hour. Required total moves from Rp 3.252.000 to
**Rp 3.100.263**, and only Rp 70.000 of it is still an unverified figure.

**A risk the real prices exposed.** Going one size up on Cloud SQL, from `db-f1-micro` to
`db-g1-small`, is not a small step but **3,3 times the cost**, Rp 2,9 juta to Rp 7,2 juta a
year. 614 MB is thin for Postgres. Our data is under 20 MB so it will probably hold, but
this is now the first thing to measure after the first period runs, not to assume.

**One correction in our favour:** there is no Vertex AI key to store. On Cloud Run the model
is called with the service's own identity, so that secret does not exist to leak or rotate.

The collection script itself is worth keeping: the first attempt fetched 500 services out
of 1.777 and stopped silently, so **Cloud SQL, the largest line in the document, was never
fetched at all**. `.gcp-cek/ambil_harga.py` follows `nextPageToken` to the end.

**Files:** `RAB-GCP.md`, `CEK-GCP.md`, `.gcp-cek/ambil_harga.py` (new, outside the repo)

### v4.30, the admin bot cannot live on Cloud Run, and why we missed it (14 August 2026)

Iqbal asked two things while waiting on the access grant: what the admin bot's plan is, and
whether GCP has cost anything yet, since Pak Rifki asked for spending to be watched.

**The money answer first, because it was a real worry.** Everything running today costs
**about Rp 2.200 a month**, and almost all of it is storing two bot tokens. Zero Cloud SQL,
zero Cloud Run, zero VMs, nothing billed by the hour. The image is 141 MB, comfortably
inside the 0,5 GB free tier, so it costs nothing; my earlier guess of ~2 GB was wrong in
the safe direction. The right control is not a promise to be careful but a **budget alert**,
which needs billing permission, so it is now part of the same request to Pak Rifki.

**The finding that changes the RAB: Hermes keeps all its state in a local SQLite.**
Checked against the installation on this machine rather than inferred:

- `state.db` is **26 MB**, holding 4.131 messages and 1.014 sessions with FTS5 indexes
- Other tables include `delivery_obligations` and `async_delegations`, meaning promised
  work in flight
- Hermes' own Dockerfile **compiles SQLite from source** to dodge a WAL corruption bug
- The whole `agent/` tree has **zero** Postgres support; the only match for `postgres` is a
  regex that redacts passwords out of logs

Three consequences, all of them against how Cloud Run works. A Cloud Run container has no
disk that survives, so `state.db` is recreated empty on every cold start and the bot forgets
every conversation whenever it sleeps. Two instances mean two different `state.db` files, so
one conversation can be served by two brains that do not know about each other. And putting
SQLite on a network volume like GCS FUSE invites exactly the corruption their Dockerfile
works so hard to avoid.

What would be lost is **not defence data**, which lives in our Postgres. It is the thread of
the conversation, plus whatever was pending in `delivery_obligations`: a promised reply that
never arrives.

So the admin bot goes on a small VM that can be switched off outside the defence season,
about **Rp 1,1 juta a year**. Cloud Run with `min-instances=1` would be Rp 15 juta and still
lose state, since instances are replaced whenever the platform decides to. Total required
budget moves from Rp 3,1 juta to **Rp 4,2 juta**. Packaging is not our work: Hermes ships a
Dockerfile.

**Why this was missed, which is the part worth keeping.** On 12 August I checked whether
Hermes supports webhooks, found that it does, and closed R5 with "the Rp 0 figure stands".
The check was correct and the conclusion was not. What I examined was how Hermes *receives*
messages; what I never asked was where it *stores* what it receives, and that is the thing
that decides where it is allowed to run. A capability that is proven present does not prove
the plan resting on it. R5 and section 8a now say so.

**Files:** `RAB-GCP.md` (sections 1, 4.2, 5.4 new, 8a, 8f new, 10), `LAPORAN-PROGRES.md`,
`PERTANYAAN-bu-lathifah-dan-pak-rifki.md`

### v4.31, the admin bot runs entirely on GCP (14 August 2026)

Iqbal chose to finish the admin bot before the lecturer bot, for a reason that turned out
to be correct: **the admin bot is not blocked by anyone.** A VM has a disk, so its secrets
live in a `.env` exactly as on the laptop. Secret Manager, and therefore Pak Rifki's
pending grant, is only needed by Cloud Run.

**It works, and the proof is not "no errors".** Sent from Telegram: *"siapa admin yang
terdaftar?"* The reply was the sentence our own code writes when the admin table is empty,
naming the exact script to run. That string can only appear if the MCP tool was really
called and really queried Cloud SQL:

```
Telegram -> Hermes (VM Jakarta) -> proxy -> Vertex AI Singapore
                                -> MCP sita -> Cloud SQL Jakarta
```

No OpenRouter anywhere, and the key is not merely unused: it is **absent from the machine**,
so a silent fallback is impossible.

**The proxy is required, not a nicety.** Hermes accepts `api_key` as a static string;
Vertex tokens last about an hour. Configured directly, the bot would work perfectly for one
hour and then go quiet mid-season with an error mentioning nothing about expiry. Hermes does
have a callable-key path, but it is Azure Entra ID only and unreachable from config, and
patching Hermes means maintaining that patch across every upstream release.
`infra/vertex_proxy.py` touches Hermes not at all and takes its credentials from the VM
metadata server, so **no key is stored anywhere**.

**Six things went wrong, and every one of them failed quietly.**

`--no-address` on the VM means no outbound internet at all: no apt, no Telegram, no Vertex.
Fixed with an external IP at Rp 90/hour, cheaper than Cloud NAT which needs a static IP at
Rp 199/hour plus gateway charges.

Cloud SQL now defaults to ENTERPRISE_PLUS, which **refuses `db-f1-micro`** and offers
`db-perf-optimized` instead. Without `--edition=ENTERPRISE` we would have created an
instance several times the RAB price without noticing.

The database password was generated with `python print` on Windows, so it carried a
carriage return. Postgres rejected it with "password authentication failed", saying nothing
about newlines. **This is exactly the trap I had warned Iqbal about the day before.**

The `mcp` SDK has to be pinned to **1.26.0**, the version Hermes uses. The newest fails with
`CallToolResult has no attribute isError`, and Hermes reports that to the user as "a
technical problem with the tool", pointing nowhere near a version.

Hermes **probes for the server type** when the provider is `custom`: `/api/tags` and
`/api/show` for Ollama, `/api/v1/models` for LM Studio, `/version`. Vertex answers 404 to
all of them, and 404 is the correct answer. One session produced **49 false warnings**, and
a log full of false warnings trains people to ignore warnings until a real one goes past.
Only a 404 on `/chat/completions` is a warning now, because there it means something real.

The gateway denies every sender until an allowlist exists, and says so once at startup and
never again. Without `TELEGRAM_ALLOWED_USERS` the bot would simply have stayed silent.

**And one of mine, worth keeping.** `gcloud compute ssh --command 'read -rs T'` allocates no
TTY, so `read` hits EOF instantly, writes an empty secret, and prints "tersimpan". Iqbal
spotted it: *"apaan orang langsung tersimpan"*. The file was 21 bytes where a real token
makes 66. Secrets have to be typed in an interactive session, and **the check is the byte
count**, not the absence of an error.

**Files:** `sita/infra/vertex_proxy.py` (new), `sita/infra/vm-admin-setup.sh` (new),
`apps/api/scripts/cek_biaya.py` (new), `RAB-GCP.md`

### v4.32, what the smoke test found, and two passwords that lied (14 August 2026)

Iqbal asked the question that mattered: *"apakah kamu sudah cek semua tool bisa jalan di
sini?"* The answer was no. Two things had been proven, `siapa_admin` through Telegram and
a Sheets handle opening, and I had been about to leave it there.

A smoke test of the 16 read-only tools, called directly with no model in the loop, **found
a hole immediately**: `No module named 'penjadwal'`. Only `apps/api` had been copied to the
VM, so the solver was absent and `susun_jadwal`, the point of the whole system, would have
failed. After copying `apps/solver`: **16 of 16, zero failures.**

The tools that send messages to lecturers were deliberately left out. A test that messages
183 people is not a test.

**Two password failures in one session, and both error messages pointed elsewhere.**

The first: the password was generated with `python print` on Windows, so it carried a
carriage return, and Postgres said *"password authentication failed"*. The second: the new
password contained `@`, which is the delimiter between password and host in a connection
URL, so psycopg2 read everything after it as a hostname and said *"could not translate host
name"*. **Neither message contains the word password in a useful sense**, and the second
does not mention it at all.

The first fix was mine to make. The second was a design error: my script told the user to
avoid `@ : /`, which is backwards, because a stronger password is *more* likely to contain
them. The script now percent-encodes before building the URL and writes the finished URL to
`~/.dburl`, so nothing downstream has to know the rule.

**Sheets works from the VM's own identity, with no key file**, but three conditions have to
hold at once and each fails differently: the sheet shared with the VM's service account
(symptom: sheet not found), the `spreadsheets` scope on the VM (symptom: 403 insufficient
scopes, and `cloud-platform` does **not** include it because Sheets is a Workspace API), and
the Sheets API enabled in the project (symptom: 403 has not been used).

**And the pattern of the day, stated once.** Three checks today could not fail: a `tar` that
errored read as a clean image, a `read -rs` with no TTY wrote an empty secret and printed
"tersimpan", and a token refresh that succeeded was reported as Sheets access working when
the token carried no Sheets scope. **A guard that cannot fail is worse than no guard**,
because it is trusted. Two of the three were caught by Iqbal asking, not by me checking.

Everything was stopped afterwards: **Rp 83/hour, disk only.** The session cost about
Rp 2.500 including Rp 320 of model calls.

**Files:** `apps/api/app/sheets.py`, `sita/infra/vm-admin-setup.sh`

### v4.33, the solver was on the wrong machine (14 August 2026)

Iqbal asked whether the solver was properly deployed. It was not, and the answer was worse
than a missing file.

Yesterday's smoke test had already found `apps/solver` missing from the VM, and copying it
made the import work. **Importing is not running.** Tracing `susun_jadwal` to the end:
it is an MCP tool, MCP lives beside Hermes on the VM, and `penjadwalan.py` called
`selesaikan()` **without naming a worker count**, so it took the solver's default of eight.

The numbers were already in our own documents and nobody had put them side by side:

| | |
|---|---:|
| `e2-small` RAM | 1.971 MB |
| Used by Hermes | 765 MB |
| Free | ~1.205 MB |
| Solver peak, 2 workers | 1.520 MB |
| Solver peak, 8 workers (the default) | **3.510 MB** |

So scheduling would have been **OOM-killed mid-solve**, and the symptom is not an error
message: the process disappears and the admin sees a bot that has gone quiet. Meanwhile the
Cloud Run service with its 4 GiB, sized for exactly this, never schedules anything.

Two changes, both small. `SOLVER_WORKER=2`, which our own 12 August measurement already
showed is **as fast as eight** (23,5 s against 20,5) for less than half the memory;
re-verified today at 437 students, OPTIMAL, zero violations. And the VM resized to
`e2-medium`, 4 GiB, done while it was stopped so it cost nothing.

Iqbal chose `e2-medium` over a Cloud Run Job after weighing them: **Rp 891.000 a year more,
against a Job that would be effectively free but is real work and adds a new way to fail
silently** ,  and we had met that failure mode three times in one session already. The Job
stays as the answer if real data proves heavier, and it now has a question of its own,
TANYA-46, rather than living in someone's head.

**What that question is, and why it is not closed.** Every memory figure we have was
measured on a **synthetic** instance with lecturer availability spread uniformly at random.
Real availability clusters: many lecturers are unavailable on the same days. A tight
instance can be far heavier, and 1,7 GB of headroom is not obviously enough. Measure before
the defence season, on data shaped like the real thing.

**Also corrected:** the RAB never included the VM's external IP, Rp 90/hour, which is not
optional because without it the VM has no outbound internet at all. With that and the
larger machine, required budget goes from Rp 4.200.263 to **Rp 4.189.721** ,  almost
unchanged, because the earlier figure had been quietly missing a line.

**Admin ids are no longer a blocker.** Iqbal, 14 August: they will not exist until
production. So `scripts/admin.py impor-env` is a production step, and until then the
allowlist comes from the gateway file. Removed from the waiting list in
`LAPORAN-PROGRES.md` rather than left looking overdue.

**Files:** `apps/api/app/penjadwalan.py`, `RAB-GCP.md`, `LANGKAH-BERIKUTNYA.md`,
`LAPORAN-PROGRES.md`, `alur-jadwal.md`

### v4.34, why the lecturer bot needs a permission, written for someone to read (14 August 2026)

Iqbal said plainly that he still did not understand why the lecturer bot is blocked on a
Secret Manager grant, and that he needs to explain it to Pak Rifki himself. That is a
documentation failure, not his: the reason had only ever been stated in fragments across
commit messages and chat.

`PENJELASAN-secret-manager.md` now explains it end to end, written for a reader who does
not know GCP. The chain is: the bot needs a token; the token is the bot, since whoever
holds it can message 183 lecturers as SiTa; on a laptop a file is enough because the
process runs as Iqbal on a disk he owns; **Cloud Run has none of those three**, because
containers are rebuilt per request, keep no disk, and run as a robot account.

Of the three places a token could live, two are worse rather than cheaper. Inside the image
it reaches everyone who can pull it and **cannot be taken back**. As a plain environment
variable it is readable by anyone with view access. Secret Manager encrypts it, logs each
read, and lets it be replaced without rebuilding anything.

The part that keeps confusing people is stated separately: **the thing asking for the
secret is the robot, not Iqbal.** And `Editor` deliberately excludes reading secrets,
because if it did not, everyone who can deploy could also read every database password and
bot token. That is Google's design and it is the right one. Changing IAM is likewise
outside Editor, so Iqbal cannot grant it to himself; the button is not missing, it is not
his to press.

Also written down so it stops living in chat: **`penjadwalan.py` was changed after the VM
had already been stopped**, so the copy on the VM still uses 8 workers. That is now step 0
of the next session in `LANGKAH-BERIKUTNYA.md`, with the reason attached, because forgetting
it means the solver is OOM-killed and the symptom is a bot that goes quiet.

**Files:** `PENJELASAN-secret-manager.md` (new, outside the repo), `LANGKAH-BERIKUTNYA.md`,
`RAB-GCP.md`

### v4.35, the admin bot finished, and a bug that had been silent since the feature shipped (14 August 2026)

Iqbal asked for the admin bot to be finished properly: every tool, the solver, every
feature. Doing that found four things, and the last one had been in the code since the
deep-link feature was written.

**The whole flow now runs on Postgres, and that had never been true before.** `uji_alur`
walks eight stages from an empty database to an accepted schedule, and it had only ever run
on SQLite. Pointed at Cloud SQL it passed, **and the proof is the data left behind**: 19
tables in `sita_uji` holding 6 lecturers, 8 students, 8 sittings, 19 audit rows.

Getting there required a fix worth keeping. `pakai_db_uji` **hardcoded SQLite** and ignored
the environment, so the first run against Cloud SQL tested SQLite on the VM and passed
convincingly with zero evidence. It now honours `DATABASE_URL_UJI`, deliberately a
different variable from `DATABASE_URL`, because the function drops every table first and
sharing the name means one typo wipes a live period. The database name must end `_uji` or
it refuses.

**Google Sheets works from the VM's own identity, through the tools rather than the
library.** Import brought 12 lecturers, 5 rooms and 13 students into Cloud SQL; the write
tools produced three tabs; `baca_jadwal_dari_sheet` then reported the sheet matches the
database, which closes the round trip.

**The solver runs on the VM, and the number is now measured rather than assumed.** 437
students, 2 workers: **peak 1.656 MB, OPTIMAL, zero violations, 58,8 seconds.** On the
laptop the same instance takes 23,5 s, so the VM is about 2,5 times slower and 58,8 s of a
120 s budget is a thinner margin than it looks.

That run also exposed the measuring tool: `periksa_solver` called `selesaikan(data)` with
no worker count, so it used the default 8 while production uses 2. It was **OOM-killed,
exit 137**, and that nearly read as "the machine is too small". A measurement of a path the
system never takes predicts nothing.

**All 29 MCP tools have now been exercised, and every data-changing one down to its
confirm path**, checked against database rows rather than against the sentence each tool
returns.

The count was briefly wrong in my own favour and then against it: a regex written as
`[a-z_]+` silently dropped the trailing digit, so `naikkan_pembimbing2` was listed as
`naikkan_pembimbing`, matched nothing, and reported as untested. It was genuinely
untested, so the conclusion held, but the reason was a broken pattern rather than a real
gap. Tested afterwards: preview shows the swap, confirm actually writes it, verified by
reading the row back.

**Tool choice recovered from 44/52 to 50/52 without changing model or region.** The eight
failures were never wrong-tool: the model called nothing and answered in words. `ATURAN`
had five prohibitions in a row and not one sentence telling it to act. Two short additions
fixed six of the eight. **The third round made it worse, 50 to 47**, exactly as `CLAUDE.md`
already warns, and was reverted and re-confirmed at 50/52.

**NLU moved to Vertex and is measurably better than what production used**: 29/36 against
27/36 for `gemini-2.5-flash-lite`, and it is the only one of nineteen models with zero
instability. Zero invented dates, zero inversions in both.

That move needed one discovery. `gemini-2.5-flash` spent **999 tokens thinking** out of a
1.200 budget, so the JSON was truncated and every answer discarded; the symptom was
`tertangani=False`, which reads as a model that cannot parse. `thinking_budget: 0` gives 0
thinking tokens, a complete answer in 425, and drops the per-call cost from about Rp 72 to
Rp 21. `reasoning_effort: none` is rejected by Vertex with a 400.

**The deep link needed the lecturer bot's name, and the old reasoning had quietly
expired.** `_nama_bot()` asks Telegram rather than storing the name, and its docstring
explains why. That is right with one bot. With two, the MCP server lives beside the ADMIN
bot, so the answer would be the admin bot's name and lecturers would be sent to the wrong
bot: **worse than failing, because it looks like it worked.** `NAMA_BOT_DOSEN` now
overrides it, and rejects anything shaped wrong rather than using it.

**And the one that had been silent all along.** After sending the email, `kirim()` ran a
`Query.update` to record who received the link. `SessionLocal` uses `autoflush=False`, so
the link row was still pending and the UPDATE matched **zero rows**, threw nothing, and
committed a link with no recipient. Proved by running it: without flush 0 rows, with flush
1. The email really goes, the token is valid, and the record of who got which link is lost,
so a lecturer saying "I never received it" cannot be checked. Fixed with a flush **and a
raise**, because the failure had been survivable in silence for weeks.

**Files:** `apps/api/app/db.py`, `app/tautan.py`, `app/mcp_server.py`, `app/nlu/model.py`,
`scripts/periksa_solver.py`, `scripts/bakeoff.py`, `scripts/bakeoff_admin.py`

### v4.36, TANYA-46 answered, and the answer is the opposite of the fear (14 August 2026)

Every memory and time figure for the solver came from an instance built by one line,
`bench.py:45`: `r.sample(slot, k=int(len(slot) * 0.15))`. Uniform random, 15% of slots,
independently per lecturer. Real availability is not shaped like that, and the worry was
that a realistic instance would be much heavier, with a failure mode that points nowhere:
killed for memory, or giving up on time while a schedule exists.

**Measured, not guessed.** `scripts/ukur_bentuk.py` derives the shape from the 951 real
lecturer answers we already have, through the same rules parser production uses.

| | Real corpus |
|---|---|
| Working days blocked | median **14,3%**, mean **31,7%**, p90 100% |
| Lecturers blocking nearly the whole month | **83 of 512** |
| Consecutive-run length | median 2, and **367 of 1.533 runs are exactly 5 days**, a full working week |
| Whole-day blocks | 30,6% |

So the median lecturer looks like the old 15% guess, but the distribution has a **tail the
old generator has no concept of**: a sixth of lecturers are barely available at all.

**One hypothesis of ours was refuted and is recorded as such.** We assumed blocks pile up
on the same weekday across lecturers, Fridays especially. They do not: 14% to 18% per
working day, near flat. The clustering is *within* a lecturer, not across them.

**The result, at 437 students with 2 workers:**

| Shape | Peak | Time | Result |
|---|---:|---:|---|
| Uniform random, the old way | 1.774 MB | 43,3 s | OPTIMAL, zero violations |
| **Realistic** | **1.714 MB** | **41,9 s** | OPTIMAL, zero violations |

**The realistic shape is slightly lighter**, and that is written down as it came out rather
than re-run until it looked frightening. The reason makes sense in hindsight: lecturers who
can barely attend anything *prune* the search space rather than enlarging it. `e2-medium`
holds, now on evidence rather than hope.

`bench.instans` takes `bentuk="asli"` as its **default**, because a measuring tool whose
default measures a situation that never happens will keep being quoted. `bentuk="acak"`
reproduces every figure recorded before today.

**Three of my own errors on the way, all caught by checking rather than by luck.**

The first run reported lecturers blocking **371 days out of a 30-day period**. `ukur_korpus`
uses a five-year window on purpose, because it measures whether the parser *can* read a
sentence; borrowed here it expands "setiap Senin" into 261 days. That is the error
`CLAUDE.md` already warns about: measure with a period that matches the sentence.

Narrowing to one month produced **30% of lecturers unavailable for the entire period**,
which is impossible: FIF publishes 195 sittings a semester. The corpus spans several
periods, so answers written for July were being forced into September. Each answer is now
scored against **the month its own dates fall in**.

And a regex written through a bash heredoc compiled to ``, a literal backspace, not a
word boundary, so the filter silently matched nothing and every number stayed unchanged.
`CLAUDE.md` warns about this too. It is now written with lookarounds and **no backslashes
at all**, which is the only reliable fix.

**Files:** `apps/api/scripts/ukur_bentuk.py` (new), `apps/solver/penjadwal/bench.py`,
`apps/api/scripts/periksa_solver.py`, `alur-jadwal.md`, `RAB-GCP.md`

### v4.37, the solver has never been given a real instance, and the real one refuses (15 August 2026)

v4.36 made the *availability* shape real. What stayed invented was the structure: who
supervises whom, and who may examine them. `bench.instans` draws supervisors uniformly and
hands every student **six** candidate examiners. `scripts/ukur_struktur.py` (new) runs the
production import path over the real `PENGUJI 2526-1` tab into a throwaway SQLite, attaches
availability through the *same* `bench.blokir`, and solves it.

| | Real, 240 students | `instans(240)` |
|---|---:|---:|
| Valid candidate examiners | **2** | 6 |
| **Possible examiner pairs** | **1** | **15** |
| Heaviest supervision load | 19 | 10 |
| An eligible Examiner 1 guaranteed | **no** | yes |
| Result | **TIDAK_LAYAK** | OPTIMAL 30,4 s / 1.084 MB |
| Result, minus the 17 impossible students | OPTIMAL **5,3 s / 300 MB** | not applicable |

**C2 picks exactly two examiners from the candidate list, so two candidates means the pair
is forced.** The search space collapses, which is why the real instance is five times faster
and three and a half times lighter. That is not good news: **17 of 240 students (7,1%) have
both candidates NJAD or with no JFA recorded**, C3 cannot be satisfied, and one impossible
student makes `selesaikan` refuse the entire period. Of 480 candidate seats, **119 are NJAD
and 32 have no JFA**, 31% ineligible to be Examiner 1. The lost flexibility never shows up
as a slow solve; it shows up as a refusal. Opened as **TANYA-47** for Bu Lathifah.

**The generator was deliberately NOT changed to match.** The plan said the default would be
decided by the numbers, and the numbers say to leave it: figures from `bench` are an *upper
bound*, a machine sized from them is too big rather than too small, and the sheet's columns
3–6 exist and are merely empty. A synthetic imitation of the real structure would also add
nothing `ukur_struktur.py` does not measure directly, while a default that returns
`TIDAK_LAYAK` would kill the `assert` at `bench.py:273` and every memory measurement after
it. The divergence is recorded as a table in `bench.py` instead, next to the constants.

The importer is also left alone on purpose: making it reject students whose candidates
cannot be Examiner 1 is the right fix *if* two candidates is the real intent, and patching
before Bu Lathifah answers means patching a problem that may not exist.

**A silent reproducibility bug, found while extracting `blokir()`.** The block builder
iterated a `set` of date strings, and Python randomises string hashing per process, so
`instans()` returned a **different instance in every process** despite its documented seed:
same seed, three processes, three fingerprints. True since `bentuk="asli"` shipped on 14
August, and invisible in any total because the count of full-day draws is unchanged; only
*which* days get them moves. Now `sorted()`, verified identical across three processes.

**Files:** `apps/api/scripts/ukur_struktur.py` (new), `apps/solver/penjadwal/bench.py`,
`docs/bukti/struktur-asli.json` (new), `alur-jadwal.md`, `LAPORAN-PROGRES.md`,
`LANGKAH-BERIKUTNYA.md`

### v4.39, the benchmark never resembled a real period, and two defects hid behind that (16 August 2026)

Iqbal's push: the xlsx files had been handed over and I had not read them. He was right,
and reading them properly moved almost every number in this changelog.

**The shape was wrong in three ways at once.** `bench.py` claimed to follow real 2526-1
data at 198 lecturers to 437 students over 30 calendar days. That ratio came from the
**semester-wide plotting pool** (`PENGUJI 2526-1`, 480 rows), not from a period. The list
of who actually sits in one period is `Proses Penjadwalan`: **227 processed, 201
scheduled, over 12 working days, with 184 lecturers**. Roughly one lecturer per student,
not one per 2.2.

| | as measured before | real period |
|---|---:|---:|
| 437 students, time | 41,9 s | **9,9 s** |
| 437 students, peak | 1.714 MB | **815 MB** |
| 201 students, peak | never measured | **422 MB** |

Machine sizing was based on a figure four times too large. `e2-medium` is not merely
enough, it is generous.

**Defect 1, and it would have reached production.** `bangun_input` handed the solver
**every calendar day**. Run against the real 22 December to 9 January period, the schedule
it produced put **16 sittings on Christmas Day, 19 on Saturday 3 January, and 17 on Sunday
4 January** ,  its four busiest days were two weekends and a public holiday. Nothing caught
it for months: `bench` started its period on 1 September and nobody checked which weekdays
were used, and the independent checker verifies C1 through C16, of which "no sittings on a
Sunday" is not one. The rule was never written down because no human needs telling.

Both `bangun_input` and `bench.instans` now filter to weekdays; the same filter already
existed in `tanggal_wajib`, used to compute C16's "last two working days", so the system
already assumed weekday-only sittings everywhere except where it mattered. **Public
holidays remain open**: FIF also skips 26 December and 1 January, which no calendar rule
yields. Opened as TANYA-48.

**Defect 2, still open.** On the 454-student instance the solver returns UNKNOWN with zero
sittings even after 1.805 seconds. Isolated by disabling one factor at a time: the cause is
availability, not structure: the same instance with no availability blocks solves in full,
and 150 and 250 student subsets are OPTIMAL. That instance shape never occurs, but the
behaviour is still wrong: 440 schedulable students are dropped along with the rest and the
message names nobody. Partial schedules with a named reason per excluded student are the
fix, and the independent checker has to move with it.

**What the published schedule says about our hard rules**, from the new
`scripts/periksa_sheet.py`: **54 of 167 published sittings use two examiners neither of
whom is on the candidate list**, and **10 have no examiner qualifying as Examiner 1**. We
enforce both as hard constraints. Possibly our rules are stricter than the faculty's
practice; that is Bu Lathifah's call, and it is TANYA-47.

Full measurement, including per-day room and session usage and a rule-by-rule reading of
the data, is in `bentuk-periode-sidang.md`.

**One process lesson, dearly bought.** The 15 August measurement ran without
`impor_riwayat`, so the C2 history fallback had nothing to draw on, and "17 students are
impossible" was an artefact of an incompletely populated database. The correct order is
recorded at the end of the new document.

**Files:** `apps/api/app/penjadwalan.py`, `apps/solver/penjadwal/bench.py`,
`apps/api/scripts/periksa_sheet.py`, `bentuk-periode-sidang.md` (new),
`alur-jadwal.md`

### v4.40, closed dates come from the admin, and a year the parser never tried (16 August 2026)

**TANYA-48 answered.** Weekends are now filtered from the solver's date list because a
calendar yields them. Public holidays it cannot: FIF skipped 26 December and 1 January in
2526-1, and no rule produces either. So the list comes from the admin.

Iqbal proposed asking at period start. Adjusted on one point: `periode.mulai` already
demands three things in one message and refuses until all three arrive, and holidays are
often not known when a period opens. The solver needs the list when it **schedules**, not
when the period opens. So it is a tool of its own, `tutup_tanggal` / `buka_tanggal`,
callable any time before scheduling, and the period confirmation names it as a next step
rather than a fourth requirement.

No new parsing code: `nlu.ketersediaan.urai` already turns "25 dan 26 Desember, 1 Januari"
into dates and already clips outside the period. It is the same problem with a different
subject. Storage is one nullable Text column of comma-separated ISO dates on `periode`,
not a table: a dozen dates at most, never queried in reverse, and a table means an Alembic
migration plus a relationship the next person has to read.

**A real defect surfaced while testing it: periods that cross the new year.** The parser
took the year from `mulai.year` whenever the lecturer did not write one. Correct for ten
of eleven real periods; wrong every time for Ganjil, which runs 22 December to 9 January.
A lecturer writing "5 Januari" got 5 January **2025**, which falls outside the period, so
the date was dropped and the sentence handed to the model as if it were unparseable.

`ukur_korpus` could not see it. That harness deliberately uses a wide 2023 to 2027 window
because it answers a different question, whether the sentence **can** be read; in a window
that wide, 5 January 2025 is still inside, so it counted as a success with the wrong year.
Found through a real period, not through the corpus. The parser now tries only the years
the period actually touches, first match wins, which is unambiguous because no sidang
period is longer than a month. Rules coverage unchanged at 81,8%.

**Also measured, and then not built.** The form column carrying examiner recommendations
was checked before wiring it up: 951 filled, but **540 are "tidak ada" or "-", and only 66
contain a three-letter code**, several of those false positives (one matched on "WIB").
The column belongs to the old form process that the bot's own request flow has replaced,
so it is not a live input. Its value is as a corpus for testing a request parser, and that
is recorded rather than acted on.

Tool count is now **31**. `bakeoff_admin` has NOT been re-run, and per CLAUDE.md it must be
before production: adding tools has degraded unrelated ones before. It costs money, so it
waits for Iqbal.

**Files:** `apps/api/app/libur.py` (new), `apps/api/app/models.py`,
`apps/api/app/penjadwalan.py`, `apps/api/app/periode.py`, `apps/api/app/mcp_server.py`,
`apps/api/app/nlu/ketersediaan.py`,
`apps/api/alembic/versions/b1f2c3d40001_periode_tanggal_tutup.py` (new), `alur-jadwal.md`

### v4.41, a partial schedule beats no schedule, and a flaky test that predates it (16 August 2026)

Until now a single impossible student cost the whole period. Measured on the 454-student
instance: `UNKNOWN`, zero sittings, even after 1.805 seconds, while 440-odd of them could
have been scheduled and the message named nobody. The admin held a failure with no address.

`selesaikan(..., sebagian=True)` relaxes exactly one thing: each student is scheduled **at
most** once rather than exactly once. Every other hard rule is untouched, and whoever misses
out is returned in `Hasil.tak_terjadwal` with a reason.

**Three decisions kept it from becoming a silent downgrade.**

It is **not the default**. If "everyone is scheduled" drops from an obligation to a goal,
the solver may quietly leave one student out to even the load. `jadwalkan()` runs the strict
path first, exactly as before, and only falls back when the alternative is nothing at all.

Inside the relaxed model it is not a goal either: an unscheduled student costs
`n * skala + batas_atas + 1`, computed to exceed the entire range of every other objective
combined, so no arrangement of load or pairing can buy back a lost sitting. A self-test
asserts the relaxed path still schedules **everyone** when everyone fits, which is where a
mis-scaled weight would show.

And the **independent checker had to be told**, not left to infer. `periksa` takes
`tak_terjadwal` as an explicit argument: a checker that treated "absent from the schedule"
as "deliberately excluded" would approve every student who silently vanished, which is the
one failure a second opinion exists to catch. Named students must be genuinely absent,
unnamed ones must still appear exactly once, and a name that is not a student of this period
is itself reported.

**One thing that was NOT a free rewrite.** The first version expressed all three per-student
constraints as linear equalities against the indicator, which is logically identical to
`AddExactlyOne`. CP-SAT treats `AddExactlyOne` as its own constraint with stronger
propagation, and the substitution showed up immediately in the re-solve test: sittings
preserved fell from 40 of 40 to 38. The strict path now keeps the original constraints
verbatim and only the relaxed path uses the indicator form.

**A pre-existing flaky test, found and fixed while here.** The re-solve preservation test
failed about one run in five, reporting figures as low as 18 of 40. Verified against the
unmodified file before blaming the change: it fails there too. The cause is eight parallel
workers, which the file's own comment already documents as returning whichever equally
optimal schedule turns up first, wall-clock dependent rather than seed dependent. That test
measures stability, so it now runs with one worker: 37 of 40, identical across six runs.
Production keeps `penjadwalan.WORKER`.

**Files:** `apps/solver/penjadwal/solver.py`, `apps/solver/penjadwal/pemeriksa.py`,
`apps/api/app/penjadwalan.py`, `apps/api/scripts/periksa_solver.py`

## 0e. Awaiting ratification at the 3-day meeting (opened v4.2)

Not questions for the supervisor. These are decisions already taken in code that the
governance rules say the team ratifies, listed so nobody has to reconstruct them from a
diff.

| # | Decision | Why it was taken without waiting | What ratifying costs if refused |
|---|---|---|---|
| 1 | `models.py`: new `verifikasi` table, `dosen.urutan` added, `dosen.status_kepegawaian` now in use, `StatusJadwal.disetujui` added, timestamps moved to the app clock | Building stages 1 to 6 required all five, and the alternative was stopping for three days at each one | Schema migration plus rework of approval, verification, and rule C8 |
| 2 | `StatusJadwal.disetujui` deviates from the state diagram in `alur-jadwal.md` section 11 | Approving and messaging every lecturer in one keystroke is not something to do by accident | Merge the two states, and approval then sends immediately |
| 3 | ~~One message per sitting for the schedule blast~~ **MOOT since 4 August** | TANYA-10 was answered by the admin on 31 July, after the recap form had been built | Nothing. Bu Lathifah reversed it at the 4 August meet (46:53) and the blast went back to one recap message per lecturer, which is what ships. Ratifying or refusing this changes nothing |
| 4 | `bangun_input` changed, which shapes the solver input contract | `apps/solver` was not edited, but J4 owns what feeds it | J4 review before merge, per the v1.8 cross-app rule |
| 5 | NLU fallback calls a cloud API, contradicting principle 1 | No decision exists; Pak Rifki deferred on 28 July pending a written document | Either a written exception or a local model, for 23 percent of lecturer answers |

---

## 1. Problem & Pipeline (v1.0, still valid + v1.1 corrections)
Three interlinked items: J8 (input layer, NOW 3 paths, see changelog v1.1) → shared calendar / availability pool (PostgreSQL) → J4 (CP-SAT scheduling engine) → J3 (sidang, + KK/topic matching from SiPProp + load balancing + 1–2 week window). Orchestration: **Hermes Agent** (replaces n8n, v1.5).

**Team (v1.9):** KP 10 Jul – 10 Sep 2026 · **J8** = Iqbal, Ridwan (lead), Fajri · **J3** = Fairuz (lead), Galuh · **J4** = Hafid (lead), Arya.

## 2. Data Source: SiPProp
Source file: **`Data Sipprop.xlsx`** (supervisor-provided; sheets CITI/DSIS/SEAL). Columns, `kode_dosen · nama_dosen · kontak · topik · deskripsi` (DSIS sheet reorders columns, map by header). **No supervision-count (PBB1) column**: load is derived from schedule assignments (v1.4; FR-J3-04), not imported. KK in the data: **CITI, DSIS, SEAL (3 only; no 4th present, confirm with supervisor)**. Import **xlsx → DB directly** (no PDF/CSV step, v1.4). Never re-enter manually: SiPProp remains the single source of truth. The manual workbook **`2526-1_Proses Penjadwalan Sidang.xlsx`** is the process reference + manual baseline (FR-J4-09).

## 3. Database (initial schema, lock in the joint schema session of all 3 groups)
dosen · topik_proposal · calendar_accounts (encrypted tokens) · calendar_events · availability · scheduling_requests · sidang_assignments · audit_log. Details: ARCHITECTURE.md §3.

## 4. Agent Breakdown
J8 Input/Sync (3 paths → pool; rule-based→LLM classification) · J4 Scheduling Engine (CP-SAT; ranking; negotiation loop; booking + ICS) · J3 Sidang (KK-match + fairness + window constraints; coordinator approval). The LLM never decides schedules.

## 5. LLM & Compute
Rule-based default → **qwen3:4b (thinking ON) via Ollama** as the LLM fallback for the ambiguous tail (see changelog v1.3 for the decision record; v1.2 holds the bake-off numbers). `hermes3` (the model) is **removed**; it only entered via the "Hermes" conflation and lost the bake-off. Thinking ON = higher accuracy (field 81%, intent 52/61) at p50 45.6s; the LLM-fallback NFR is relaxed to ≤60s with a holding message (v1.3). Model name lives only in `.env` (`OLLAMA_MODEL`): design stays model-agnostic. Register RAM of every resident model in infra/README. **Hermes Agent is now the orchestrator** (replaces n8n, v1.5), on a **local Ollama backend** (never cloud Sonnet, principle #1), running on an on-demand Azure GPU VM (~24 GB VRAM) for KP dev/demo (§0c#9/#10). It orchestrates + gateways (Telegram, calendar sync, handoff, cron) and **calls** the deterministic tools, `apps/api` extraction + `apps/solver` CP-SAT; it never schedules (principle #3).

## 6. Milestones (estimates; 3 groups in parallel)

> **[LAMA] as a plan, and worse, as a NUMBERING. Marked 12 August 2026.**
>
> This is the kickoff milestone scheme, written before the v4.0 pivot. **There is a second
> M1 to M6 in this project**, in `README.md`, describing what was actually built, and the
> two disagree about what every number means. M1 here is "availability form + Telegram bot
> extraction"; M1 there is "import, validation, lecturer onboarding".
>
> Two schemes with the same names is how a reader ends up confidently wrong, so **the
> README one is the live scheme** and this one is history. It survives because the group
> assignments and the reasoning behind the estimates are still worth reading.
>
> The collision also explains why the only git tag is `m0`. That tag belongs to THIS
> scheme, and its own message says "schema (20 tables) LOCKED" for a schema the pivot threw
> away; there are 19 tables now, in a different shape. Releases are tagged with the
> changelog version instead, `v4.x`, because that is the only numbering in this project
> anyone has actually maintained.

| # | Milestone | Group | Estimate | Target end (v1.9) |
|---|---|---|---|---|
| M0 | Repo scaffold + dev env + joint schema session | All | 1 wk | **19 Jul** |
| M1 | Availability form + Telegram bot extraction (eval set n=61; rule-based coverage + qwen3 prompt tuning; ≥90% gate) | J8 | 2–3 wks | **7 Aug** |
| M2 | SiPProp import (xlsx→DB) | J3 | 1 wk | **24 Jul** |
| M3 | Basic CP-SAT solver (mock availability first) + measure manual baseline | J4 | 2 wks | **31 Jul** |
| M4 | Sidang constraints (KK match, fairness, window) | J3 | 2 wks | **14 Aug** |
| M5 | **Google Sheet I/O (read/write Bu Mita's sheet)** + full Hermes orchestration + **Google Calendar invitations** (v3.0, replaces calendar sync + ICS) | J8 + all | 2 wks | **28 Aug** |
| M6 | E2E test vs success criteria + handover docs | All | 1–2 wks | **10 Sep (hard stop)** |

Ordering note: manual input (form) & mock data PRECEDE OAuth, de-risks without waiting on OAuth complexity (validation #5, adapted to 3 parallel groups).

**KP window & slack (v1.9):** 10 Jul – 10 Sep 2026; critical path (M0→M3→M4→M5→M6) ≈ 7–8 weeks against ~8 remaining → **slack ≈ 0–1 week**. **Pre-agreed cut ladder (review MJ4; C1 rewritten v3.0, Microsoft is OUT, Google is the ONLY provider now):** ~~C1 Google/MS OAuth~~ **void (v3.0):** calendar-read of dosen is dead (MS tenant blocked), availability = Telegram + form only; Google Calendar used only to SEND invitations. Remaining ladder: C2 FR-J8-12 event classification (moot, no calendar read) → C3 FR-J3-11 reminders → C4 FR-J4-08 recurrence → C5 negotiation re-solve loop (FR-J4-05/J8-13 degrade to "pick 1 of 3, else escalate to coordinator") → C6 Hermes scope narrowed to gateway + cron (handoff logic = plain Python worker behind the gateway; the gateway itself is mandatory, v1.9 #4). **Never cut:** zero double booking, HITL, audit log, SiPProp import, coordinator approval, **Google Sheet I/O for Bu Mita** (v3.0).

**M0 action items + owners (v1.9):** Azure GPU VM provision + **3-day Hermes spike** (verdict gates all M1 Telegram work; ✅/❌ per capability recorded in `infra/README.md`: review B3) = **Iqbal (J8) + Arya (J4)** · SMTP mailbox, Telegram bot token, Google/MS OAuth app registrations = same duo interim (redistribute at kickoff if overloaded) · nightly `pg_dump` + restore drill before M6 = **Fairuz** (v2.1) · joint schema session (lock `models.py`) + committed v0 `/solve` contract with one worked fixture (ARCHITECTURE §2 rule) = all 3 groups.

### Task detail per milestone (M1–M5)

FR IDs → SPEC §2; copy → DEMO_CASES; diagrams/schema → ARCHITECTURE. M0 and M6 stay as tabled.

**M1: J8, Availability form + Telegram bot extraction** *(depends on the M0 joint schema session, `availability`, `telegram_links`, `app_users`)*
1. One-time account linking: `telegram_links` + web linking page + link-first copy; web login = Google/MS OAuth + campus-email magic link (FR-J8-02; SPEC §6 OQ#1; DEMO §5). **Magic link requires email send at M1** (v1.8), J8 implements a minimal shared `send_email()` in apps/api (`SMTP_*` env); J4's M5 FR-J4-07 work extends this same function with ICS: one email path, never two. SMTP mailbox provisioning = M0 action item, owner **Iqbal + Arya interim** (v1.9 #3).
2. Rule-based extractor + intent classifier for common patterns, with the documented pattern list; deterministic date normalization, Asia/Jakarta (FR-J8-06, FR-J8-04).
3. qwen3:4b (thinking ON) fallback via `.env`-configured Ollama only (FR-P-03); ≤2 JSON retries then the degradation reply (NFR-06; DEMO §9); a "sedang memproses" holding message covers the p50 45.6s wait (v1.3).
4. Five-intent branching + inline-keyboard clarification + NON_JADWAL deflection (FR-J8-03, FR-J8-05; DEMO §6).
5. HITL confirmation in every branch + audit logging of writes and classifications (FR-J8-09, FR-P-04, FR-P-05; DEMO §1).
6. crab.fit-style availability form incl. the busy-override dialog (FR-J8-10; DEMO §7).
7. Gap-closing programme: eval-set cleanup + *common/hard* tagging, qwen3-specific prompt tuning, rule coverage growth (FR-J8-07; SPEC §6 OQ#2).
8. Hermes Agent skill/workflow (Telegram gateway → api, polling) committed to `workflows/` (Hermes skills/config, v1.5).
**Exit gate:** intent ≥90% AND slot-field ≥90% on the common-tagged eval subset (`apps/api/eval`). qwen3:4b+thinking is already the default (v1.3), so a miss is closed by more prompt tuning + rule coverage, not a model swap (the v1.2 flip trigger is consumed).

**M2: J3, SiPProp import (xlsx → DB)**
1. xlsx importer for `Data Sipprop.xlsx` (sheets CITI/DSIS/SEAL, map by header, v1.4) (FR-J3-02).
2. Reconciliation: per-sheet row counts (CITI 20 / DSIS 58 / SEAL 34); KK ∈ {CITI, DSIS, SEAL}, no 4th in the data (SPEC §6#6); `sipprop_imports` metadata row per run.
3. Rerunnable upsert into `dosen` + `topik_proposal` with `source_row` traceability (groundwork for FR-J3-01).
4. Import-validation UI copy per DEMO §4.
**Exit gate:** re-running the import produces zero duplicates and a reconciled row count.

**M3: J4, Basic CP-SAT solver (mock availability first) + manual baseline**
1. **First task, before any solver code:** manual-baseline measurement, interview the current scheduling staff, commit a dated method+numbers note to `docs/` (FR-J4-09; success criterion #6 needs this number before the system changes behavior).
2. Stateless `POST /solve` FastAPI service with the J3-extendable request schema; seeded determinism (FR-J4-03).
3. Zero-double-booking hard constraint + automated overlap test suite (FR-J4-01).
4. Availability aggregation (3 sources, busy-wins + explicit override): driven by mock fixtures per the ordering note (FR-J4-02).
5. Ranked top-3 with per-slot explanations; re-solve accepting preference payloads, ≤3 rounds (FR-J4-04, FR-J4-05).
6. Relaxation ladder: **one rung at a time**, order R1–R5 locked (v1.7) (FR-J4-06).
7. Weekly-recurrence support (FR-J4-08, Should; drop first if the estimate slips).
**Exit gate:** solver test suite green incl. overlap proofs; baseline note committed.

**M4: J3, Sidang constraints (KK match, fairness, window)**
1. J3 constraint blocks added to `/solve` without forking J4 (FR-J4-03): KK match, examiner same-KK except dual-KK judul (FR-J3-01, v1.6), 1–2 week window batch (FR-J3-03), **soft-quota load warning** (FR-J3-04, v1.6), supervisor ≠ examiner default on (FR-J3-05), **rooms in scope, auto-assign + chat override** (FR-J3-06, v1.6). `sidang_examiners` join table (ARCHITECTURE §3).
2. Reference fixture (real 2526-1 scale ≈ 236 sidang; smaller subset for dev): NFR-04 timing test + zero double booking per lecturer AND per (date, session, room) + soft-quota warning demonstrated.
3. Coordinator flow: student-CSV upload at request creation (ARCHITECTURE §7#2), review screen with load/conflict views, approval + scoped re-approval (FR-J3-07; DEMO §4).
4. Stretch, never blocking: bge-m3 topic similarity as advisory re-ranking (FR-J3-08).
**Exit gate:** reference fixture solves within target; every assignment traceable to a SiPProp row; nothing notified before approval.

**M5: J8 + all, Calendar OAuth sync + full Hermes Agent orchestration + ICS notifications**
- **J8:** OAuth connect for Google + Microsoft; **reads event titles (encrypted, hidden by default) for classification** (FR-J8-11/12; §0c#2 resolved v1.6), Fernet-encrypted tokens, trust-line copy (DEMO §8) · periodic sync → pool · disconnect-deletion semantics (DEMO §8 decision) · negotiation front-end relay over the Hermes Telegram gateway (FR-J8-13; DEMO §2) · **event classification active** (penelitian/kampus/abdimas/lainnya, FR-J8-12, v1.6).
- **J4:** email + ICS sender, `SMTP_*` env-configured (FR-J4-07; ARCHITECTURE §7#4); booking-commit path wired to the gates (FR-P-04).
- **All (Hermes Agent):** full J8→J4→J3 handoff with status-in-DB retry + the kill-a-worker integration test (FR-P-06) · Graph-subscription-renewal **Hermes cron**, ≤3-day cycle, when webhooks replace polling · **Hermes runs on an on-demand Azure GPU VM (~24 GB VRAM, Spot)** with the local tool-calling model (§0c#9/#10, reverses the earlier "no LLM on VPS" assumption); the deterministic stack stays laptop-runnable (**hybrid dev**); doubles as the NFR-07 portability exercise.
**Exit gate:** end-to-end DEMO §2 (negotiation) and DEMO §3 (structural incl. INFEASIBLE ladder) runnable on staging with rule-based phrasings; ICS imports cleanly into Google Calendar and Outlook.

## 7. Dev specs (laptops)
Min 8GB RAM (tight), comfortable 16GB; AVX2 CPU; GPU optional (qwen3:4b measured at p50 45.6s thinking ON / 3.7s thinking OFF, RAM 3.9 GB, on an RTX 4060 laptop). Ollama unloads models by default on laptops.

## 8. Infra / shared machine
Any other project sharing the machine/Ollama instance must register in infra/README.md (model, RAM, usage hours).

### v4.42, four suspects for the 22 seconds and all four missed (19 August 2026)

Iqbal's log: the lecturer bot answers in 1,5 seconds normally, and then repeatedly takes
**22,5 / 22,7 / 22,6 / 29,1 / 43,6 / 43,6** seconds. A number that repeats to the tenth is
a timeout, and 43,6 is twice 22.

Four suspects were measured directly rather than argued about, and **all four missed**:

| Suspect | Measured |
|---|---|
| NLU model, OpenRouter `gemini-2.5-flash-lite` | 3,34 / 3,12 / 0,94 s |
| SMTP Gmail, connect + TLS + login | 4,85 / 4,56 s |
| Telegram `getMe` | 0,56 - 0,59 s |
| solver | the lecturer bot never calls it |

Guessing a fifth would cost the same as measuring it, so: **`app/jejak.py`**, a thread-local
per-step tracer. `bot_dosen._jalankan_aman` now clears it before each update and appends
`ringkas()` to the line it already logged, so the next slow answer says where the time went.
Probes sit on all five network call sites (`blast`, `nlu.model`, `verifikasi`, `tautan`,
`bot_dosen._panggil`). `getUpdates` is deliberately labelled `polling` and not `telegram`,
because long polling is *supposed* to wait 50 seconds. The residual is printed as `lain`,
and that is the useful number: if `lain` is the big one, the probes are in the wrong places.

Nothing but step names, counts, and seconds is recorded. No message text, no email, no NIM,
because this goes to a log anyone with the terminal can read.

**One real cause found while looking, and fixed.** `create_engine` was called with no
`connect_args` at all, so SQLite ran in its default **DELETE** journal mode, where one
writer locks the whole file and readers are locked out too. Two bots run as separate
processes against the same file, and the lecturer bot has four threaded queues of its own.
Now `journal_mode=WAL` plus `busy_timeout=5000` on connect. Whether that is the 22 seconds
is not yet claimed: the tracer will say.

Open: Iqbal reproduces the slow case and reads the breakdown back.

### v4.43, Bu Lathifah menjawab enam pertanyaan dan membalik satu aturan (19 Agustus 2026)

Meet 29 menit, transkrip lengkap. Enam TANYA tertutup, dua lahir, satu aturan berubah arah.

| | Jawaban |
|---|---|
| **TANYA-47** calon penguji 3–6 | Memang cuma dua. **Tapi daftarnya tidak mengikat** |
| **TANYA-41** admin per prodi | Ketat per prodi + satu **super admin**. Satu sheet = satu prodi |
| **TANYA-37** 24 blok jam | **Empat sesi saja.** 24 blok tidak dipakai |
| **TANYA-12** kapan .ics keluar | **Setelah final**, bukan saat Terima, plus validasi "sudah fix?" |
| C3 | Tetap mengikat. 10 sidang dua-duanya NJAD itu aturan **lama** |
| C7 pemerataan beban | Kebutuhan sungguhan, bukan kenyamanan: 10 sesi lawan 5 harus jadi 7–8 |

**Yang membalik arah: C2 turun dari keras jadi lunak.** Rencana yang sudah tertulis di
TANYA-47, yaitu importir menolak baris yang kedua calonnya tak layak Penguji 1, **dibatalkan
sebelum ditulis satu baris pun.** Baris itu sah; solvernya yang salah karena memperlakukan
usulan sebagai ikatan. Kata beliau: kalau kedua calon tidak bisa, ambil dari **riwayat
penjadwalan**, yang variasinya lebih banyak. Dua pagarnya tetap keras: kedekatan KK/topik,
dan pemerataan beban.

Cadangan riwayat sudah ada sejak 5 Agustus, tapi pemicunya cuma "kolomnya kosong". Pemicu
kedua (daftarnya ADA tapi tidak ada yang bisa) belum terpasang, dan itulah yang membuat
17 dari 240 mahasiswa menjatuhkan seluruh periode ke `TIDAK_LAYAK`.

**Arahannya soal cakupan, dua kali, dan sebaiknya dipegang.** *"Yang penting jalan saja
dulu, nanti kalau ada perbaikan versioning aja"*, dan *"daripada jadi tapi error, mending
jadi tapi ada pembatasan"*. Penyelarasan jam antar prodi (TANYA-49) masuk kategori itu:
ditulis sebagai batasan masalah, tidak dibangun.

**Satu jawaban Iqbal di meet yang keliru dan perlu diralat.** Ditanya apakah acara lama
terhapus dari kalender saat sidang dipindah, jawabannya "enggak, harus hapus manual".
`kalender.py` sudah memakai UID stabil dan menaikkan `SEQUENCE`, dan `_uji()` membuktikan
keduanya, jadi kalender **memindahkan** acaranya, tidak menambah yang kedua. Syaratnya
dosen membuka berkas .ics yang baru.

**Permintaan beliau yang belum dikerjakan:** kirimkan **`DAFTAR-UJI.md`** untuk dibaca
sendiri. *"Enggak usah presentasi, cuma saya ngelihat skema testing yang kalian bikin,
barulah saya kasih feedback."*

### v4.44, WAL yang saya nyalakan kemarin ternyata merusak, dan satu VM yang sudah ada (19 Agustus 2026)

Iqbal bertanya satu kalimat: *"kenapa masih pakai openrouter key?"* Jawabannya tidak
seharusnya, dan pertanyaan itu membongkar tiga hal.

**Satu, jalur Vertex sudah ada sejak 13 Agustus.** VM punya scope `cloud-platform`, jadi
tokennya diambil dari identitas mesin sendiri dan tidak ada kunci model yang perlu
disimpan. Lebih buruk, `infra/vm-admin-setup.sh` sudah menulis peringatannya: kunci
OpenRouter yang ada di mesin membuat Hermes bisa diam-diam jatuh kembali ke OpenRouter
saat Vertex gagal, sehingga kita mengira Vertex berhasil padahal tidak. Skrip
`tarik-rahasia.sh` yang saya tulis dan push hari itu menulis kunci tersebut.

**Dua, VM `sita-admin` sudah ada sejak 13 Agustus, terbukti jalan, dan cuma dimatikan.**
Saya menjalankan `gcloud run services list` dan `gcloud sql instances list`, tapi tidak
pernah `gcloud compute instances list`, lalu membuat VM kedua dari nol. Mesin yang
dimatikan tidak muncul di daftar mana pun kecuali daftar instance, dan itulah satu perintah
yang tidak dijalankan.

**Tiga, dan ini yang paling berbahaya.** Log Hermes di VM menolak memakai WAL untuk
`state.db` miliknya sendiri dengan alasan yang jelas: SQLite di bawah 3.50.7 punya bug
WAL-reset yang MERUSAK basis data. Diperiksa: laptop membawa **3.45.3**, VM membawa
**3.46.1**, keduanya di dalam rentang rentan. `journal_mode=WAL` yang dinyalakan 18
Agustus untuk mengatasi kunci-mengunci antar bot menukar satu masalah kecepatan dengan
satu masalah kehilangan data.

Sekarang WAL digerbangi versi runtime, dan mode DELETE **ditulis aktif** kalau versinya
rentan. Sekadar tidak menyalakan WAL tidak cukup: mode jurnal tersimpan di dalam berkas,
jadi basis data yang sempat dijadikan WAL tetap WAL sampai ada yang mengembalikannya.
Kegagalan perubahan itu ditelan, karena keluar dari WAL menuntut akses eksklusif dan
sambungan kedua dari kolam yang sama pasti gagal selagi yang pertama memegangnya.

`busy_timeout=5000` tetap, dan itu yang sebenarnya menutupi masalah asalnya.

**Satu temuan keamanan di VM produksi.** Hermes memberi Telegram `terminal`, `file`,
`code_execution`, `computer_use`, dan `browser` secara bawaan, dan itu tidak pernah
dimatikan di mesin ini sejak dipasang: bot yang menghadapi admin prodi punya akses penuh
ke mesin yang memegang kredensial basis data. `tool_search` juga masih `auto`, bukan
`false`. Keduanya diperbaiki.

**Yang jalan sekarang, dengan buktinya:** bot dosen `@sita_chatbot` lewat systemd
`sita-dosen`; bot admin `@AdmSita_chatbot` lewat user unit `hermes-gateway` dengan
lingering menyala; basis data `postgresql` 20 tabel; model Vertex `asia-southeast1`
menjawab dua kalimat sungguhan dalam 0,9 dan 0,5 detik; tabel `admin` berisi dua orang
dan allowlist Hermes dihasilkan dari tabel itu, bukan ditulis tangan.

Bot lama di laptop (`@sijadwal_ai_bot`, `@sijadwal_ai_admin_bot`) memakai token berbeda,
jadi tidak berebut dengan yang di VM.

**Ditunda atas keputusan Iqbal:** rotasi sandi basis data, yang tersimpan terbaca di
`~/.hermes/config.yaml`.

### v4.45, delapan perintah Pak Rifki yang belum pernah masuk daftar mana pun (19 Agustus 2026)

Transkrip meeting Pak Rifki baru diproses 19 Agustus malam, beberapa jam sesudah meeting
Bu Lathifah. Isinya delapan perintah konkret, dan tiga di antaranya membalik anggapan yang
sudah lama dipegang.

**Akun sistem: beliau yang meminta, bukan kita.** Dokumen kita selama ini menulis "akun SiTa
tersendiri" sebagai hal kecil untuk DIMINTA ke beliau. Di 44:49 beliau justru menyuruh kita
membuatnya dan mengirim kredensialnya ke dia. Itu sekalian menyelesaikan SMTP yang sekarang
memakai Gmail pribadi Iqbal.

**`SKEMA-DEMO.md` harus di-commit.** Iqbal menjawab *"itu buat saya sendiri"* dan beliau
menolak jawaban itu: Ridwan tidak bisa membantu menyusun test case kalau bahannya cuma ada
di satu laptop. Berlaku juga untuk `DAFTAR-UJI.md`, yang Bu Lathifah minta di hari yang sama.

**Data uji 13 mahasiswa bukan uji, itu demo.** *"Bikin dummy-nya sesuai jumlah yang asli,
kode dosennya yang benar dibuat jadi benar, mahasiswanya berapa ratus. Jadi beneran
ngetesnya dengan data yang mendekati data aslinya."* Generatornya sudah ada di
`bench.instans()` dan bentuk sungguhannya sudah terukur, jadi ini pekerjaan menyiapkan.

**JFA bisa diambil dari PDDIKTI**, per dosen, dan beliau menawarkan Arya membuat agent-nya.
Itu menyelesaikan TANYA-40 yang menggantung dua minggu, yaitu 75 dosen bolong di kolom JFA,
KK, atau email. Satu peringatan dicatat: hasil PDDIKTI belum tentu sama dengan sheet Bu
Lathifah, dan mana yang benar belum diputuskan.

**Apps Script menjawab keberatan Iqbal sendiri.** Iqbal bertanya *"berarti botnya harus
ngecek terus dong, itu mahal enggak?"* dan beliau menjawab dengan mekanisme yang berbeda:
bukan bot yang memeriksa sheet berulang, melainkan sheet yang melapor sendiri saat berubah,
lewat Apps Script.

**Kolom email kedua** di data dosen, Telkom University dan Google, diperlukan Fairuz untuk
menyambungkan login Google ke `telegram_id` dan kode dosen.

**Enam perbaikan bot yang beliau temukan langsung**, seluruhnya masuk test case: dosen yang
sudah Terima tidak bisa dispute; blast ke satu orang belum jalan; berkas `.ics` dikirim satu
per satu padahal bisa digabung; panduan dan menu bot dosen perlu dirapikan; "susun jadwal dan
tulis ke sheet" dalam satu perintah; dan akhir pekan serta hari libur jangan diplot, yang
sudah diperbaiki 16 Agustus dan tinggal dibuktikan ujinya.

**Satu permintaan besar yang sengaja ditunda:** dispute yang menanyakan dosen lain sendiri,
lalu mengubah jadwal otomatis kalau semuanya setuju dan ruangannya kosong. Ia menyentuh
solver, notifikasi ke banyak dosen sekaligus, dan status sidang yang menggantung menunggu
jawaban. Tenggat 10 September, jadi ini sesudah pengujian, bukan sebelum.

**Satu angka yang harus diralat ke Arya.** Iqbal menyebut solver makan **22 detik** untuk
ratusan mahasiswa. Itu angka lama dari instans uji yang bentuknya terbukti salah (v4.39).
Bentuk periode sungguhan terukur **2,1 detik dan 422 MB**. Arya akan mengukur ulang solver
untuk papernya, dan kalau 22 detik masuk paper, itu angka yang tidak pernah terjadi.

**Aturan paper dari beliau:** tidak boleh menyebut merek. Bukan "Hermes", bukan "GCP".
Tulis generik.

**Dokumen yang diperbarui bersamaan:** `LAPORAN-PROGRES.md` ditulis ulang untuk 5 sampai 19
Agustus, `README.md` bagian Status, dan `LANGKAH-BERIKUTNYA.md` disusun ulang jadi R1 sampai
R8 (Pak Rifki), L1 sampai L5 (Bu Lathifah), plus apa yang tiap orang butuh dari Iqbal.

### v4.46, semua dokumen ke docs/, dan memori yang tiga minggu tidak ditulis (19 Agustus 2026)

Iqbal menyampaikan tiga hal yang ternyata satu masalah: *"aku mulai merasa kamu sudah
gampang lupa"*, dokumen tersebar di tiga tempat, dan cara kerja perlu diperbaiki.

**Diperiksa, dan akarnya lebih buruk dari dugaannya.** Memori asisten terakhir ditulis 29
Juli. Tiga minggu kerja, nol tulisan. Dan dua dari empat berkas yang tersimpan sudah berubah
jadi **salah**, yang terburuk berbunyi *"hanya alur-jadwal.md yang mutakhir, semua .md lain
lawas"*. Itu benar 27 Juli, sebelum `docs/` ditulis ulang di v4.0, lalu selama tiga minggu ia
membuat asisten mengabaikan dokumen yang justru paling mutakhir.

**21 berkas dipindah.** Dua belas ke `docs/`, sembilan ke `docs/archive/`. Yang selama ini di
luar git ikut masuk git, termasuk `SKEMA-DEMO.md` yang Pak Rifki minta di-commit supaya
Ridwan bisa membantu menyusun test case (R2). Di root `sita/` tersisa `README.md` dan
`CLAUDE.md`, karena alatnya memang hanya membaca di sana.

`docs/README.md` baru: satu tabel, pertanyaan di kiri dan berkas yang menjawabnya di kanan.
Penataan folder tidak menyelesaikan masalah mencari; indeks yang menyelesaikannya.

**`CLAUDE.md` dapat enam aturan cara kerja**, dan itu bagian yang sebenarnya penting. Tiap
aturan lahir dari kegagalan yang benar-benar terjadi hari itu, bukan dari nasihat umum:

1. awal sesi keadaan dimuat sendiri lewat hook
2. tiga gerbang sebelum membuat apa pun: **sudah ada belum** (VM kedua dibuat padahal
   `sita-admin` cuma dimatikan), **ada yang melarang** (`infra/vm-admin-setup.sh:83` sudah
   melarang kunci OpenRouter di mesin itu, dan skrip yang melakukannya tetap ditulis dan
   di-push), **angkanya diukur pada bentuk yang benar** (WAL dinyalakan tanpa memeriksa versi
   SQLite)
3. keputusan supervisor punya jalur tetap, dan langkah cascade yang paling sering terlewat
4. tiga tulisan wajib di akhir sesi
5. batas antara yang diputuskan sendiri dan yang ditanyakan
6. satu rekomendasi, bukan daftar opsi

Ketiga gerbang di nomor 2 bukan kesalahan pengetahuan. Ketiganya **satu pemeriksaan yang
tidak dijalankan**, dan itulah yang bisa dijadikan aturan.

**Pembagian memori dan repo ditulis eksplisit:** memori berisi siapa Iqbal, cara kita
bekerja, dan jebakan; fakta proyek tetap di repo dan memori cuma menunjuk ke sana. Memori
yang menyalin fakta proyek basi begitu proyeknya bergerak, dan itu persis yang terjadi.

**Kerangka yang dipakai** datang dari video enam level sistem memori yang Iqbal tonton.
Posisi kita: level 1 yang rusak, dengan bagian level 3 yang justru bagus karena
`DEVELOPMENT_PLAN.md` ini sendiri adalah lapisan catatan harian yang bertanggal dan tidak
pernah disunting, tapi **level 2 bolong sama sekali**: tidak ada satu pun hook, jadi tidak
ada yang menyuntik keadaan terkini di awal sesi. Itu yang ditutup. Level 4 sampai 6 sengaja
ditolak: yang pertama menyelesaikan masalah yang sudah kita selesaikan dengan transkrip dan
kutipan TANYA, dua sisanya tidak relevan untuk satu alat dan tenggat tiga minggu.

**`scripts/cek_tautan_dokumen.py` baru.** Memindahkan 21 berkas dengan puluhan rujukan silang
adalah pekerjaan yang gagalnya senyap: tautan patah tidak menggagalkan satu uji pun. Angka
dasar sebelum pindah **1 patah**, sesudah **0**.

**Berkas:** seluruh `docs/`, `CLAUDE.md`, `README.md`, `docs/DOC_STANDARD.md` bagian 1 dan 2,
`apps/api/MENJALANKAN.md`, empat berkas memori di luar repo, dan
`repo/.claude/settings.json` yang baru.

### v4.47, Pak Rifki membatalkan super admin, dan tiga aturan domain baru (19 Agustus 2026)

Meet kedua hari itu, Pak Rifki bersama Ridwan, membahas ulang apa yang pagi tadi dijawab Bu
Lathifah. Enam hal keluar, dan salah satunya membatalkan keputusan yang baru saja kami tutup
sepuluh jam sebelumnya.

**TANYA-42 tertutup sesudah dua minggu, dan ini kendala terlama yang akhirnya bergerak.**
Siapa yang merawat sistem sesudah KP: **Iqbal dan Ridwan, dibayar Pak Rifki dari dana
pengabdian masyarakat**, sampai *"testingnya benar-benar diulang-ulang, di-look-nya berkali-kali"*
(1:13). Bu Lathifah menanyakannya dua kali di meet 4 Agustus dan agak keras (*"jangan membuat
aplikasi yang tidak ada operasionalnya, itu malah bikin ribet"*), dan sejak itu tidak ada
jawaban sama sekali. Sekarang ada orangnya sekaligus sumber dananya. Yang masih kosong:
tanggal berakhirnya, dan siapa sesudah keduanya lulus.

**TANYA-41 DIBUKA LAGI, sepuluh jam sesudah ditutup.** Pagi itu ditutup atas jawaban Bu
Lathifah, *"dibuat strik aja, masing-masing prodi RPL, DS, IF, PJJ, cuma ada tambahan super
admin yang bisa menjadwalkan semuanya"*. Sorenya Pak Rifki, sesudah diberi tahu jawaban itu,
menolak dasarnya: *"itu mikirnya masih cara lama, kalau super admin admin itu kan kayak di
web ... enggak, enggak gitu. Kita satu orang yang ngurusin itu semua"* (8:37).

Yang penting: **keduanya tidak bertengkar soal pembagian per prodi, cuma soal peran di
atasnya.** Pak Rifki justru menegaskan pembagiannya nyata, dan menyebut kegunaannya dua kali
dengan konkret: dispute yang tidak selesai dinaikkan ke admin prodi yang bersangkutan (7:58),
dan pemindahan jadwal yang disepakati dikonfirmasi ke admin prodi itu juga (9:13). Jadi
pembagian per prodi gunanya **penyaluran pesan, bukan hak akses**.

Itu memecah L5 jadi dua bagian yang nasibnya berbeda: **kolom prodi di `Admin` dan penyaluran
boleh dikerjakan**, **peran super admin ditahan**. Menebak di sini akan salah dengan cara yang
mahal, karena hak akses yang salah baru ketahuan saat orang yang tidak berhak sudah mengubah
jadwal orang lain.

**C19, ambang 30 menit.** Di bawah 30 menit jam mulai tidak diubah; lebih dari 30 menit
langsung ke plot 2 (4:39 sampai 5:05). Ini melengkapi C12, yang selama ini hanya mencatat
permintaan jam tanpa aturan apa yang dilakukan terhadapnya. **Sengaja belum dipasang**, karena
konteks layarnya ada di bagian meet yang tidak terekam dan dua bacaannya menghasilkan jadwal
berbeda: sidangnya PINDAH ke plot 2, atau MEMAKAN plot 1 dan 2 seperti C12 yang sudah jalan.
Lihat TANYA-51.

**C20, izin belajar lawan tugas belajar.** *"Izin belajar masih ngajar, masih dikenai kewajiban
[meng]uji. Kalau tugas belajar enggak ngajar"* (18:11). Ini menjawab C8 dari sisi sebaliknya:
C8 menyuruh memeriksa dosen berbeban nol dengan pertanyaan "sedang sekolah?", dan C20 yang
memberi tahu bahwa "sedang sekolah" ada dua macam dengan perlakuan berlawanan.

Yang membuatnya rapi: **jalurnya sudah dibangun tujuh minggu lalu untuk alasan yang sama.**
Kolom `status` di sheet dibuat admin 31 Juli persis supaya C8 punya bahan, komentarnya di
`sheet_format.py` bahkan menulis *"they may be studying"*. `Dosen.status_kepegawaian` ada,
impor membacanya, lima tempat menampilkannya. Diperiksa 19 Agustus: **kosong untuk seluruh 184
dosen, dan tidak pernah dipakai menyaring.** Jadi yang kurang bukan kode, melainkan isinya, dan
Pak Rifki sudah mengirim berkasnya (18:20).

**C21, kolam penguji dari data pegawai, bukan SIPROP.** *"Yang di SIPROP itu membimbing ...
kalau ini menguji, yang data pegawai"* (13:43, 13:49), meneruskan jawaban Bu Lathifah atas
pertanyaan kenapa isi SIPROP lebih sedikit: *"tidak semua dosen bisa di plot sebagai
pembimbing, tetapi siap untuk menguji"*. Seluruh isi data pegawai boleh jadi penguji,
*"karena yang lebih banyak kan jadi nggak ada masalah"* (16:37).

**Diperiksa, dan kodenya sudah benar tanpa perubahan apa pun**: impor membaca tab `DATA DOSEN`
yang kolomnya kolom kepegawaian (`nama pegawai full gelar`, `status kepegawaian`), dan 184
dosen berasal dari sana. Angkanya cocok dengan yang beliau sebut di layar, sekitar 180 lawan
seratus belasan. **Yang salah cuma dokumennya:** prinsip 6 di `CLAUDE.md` masih menulis SiPProp
sebagai satu-satunya sumber kebenaran data dosen, sejak kickoff. `DATA_SOURCES.md` sudah benar
sejak lama. Prinsip 6 diperbaiki di entri ini.

**TANYA-49 dijawab sebagian, dan beliau sendiri yang memagarinya.** Semua prodi memakai musim
sidang, slot, dan tenggat yang sama, jadi blast berjalan serentak (6:19). Kalau benar,
penyelarasan antar prodi sebagian besar hilang dengan sendirinya. Tapi beliau menempelkan
*"saya ingat saya ya"*, *"seingat saya"*, dan *"sambil ditanya ya"* pada jawabannya sendiri,
jadi ini belum boleh jadi dasar membangun. Dicatat sebagai jawaban bertanda, bukan keputusan.

**Satu pertanyaan yang saya buat lalu saya tutup sendiri di sesi yang sama.** TANYA-52,
*"tanggal 10 itu tanggal apa"* (4:30). Ditulis sebagai pertanyaan terbuka, lalu repo diperiksa
dan ternyata jawabannya ada di **enam tempat**, termasuk baris keenam `LANGKAH-BERIKUTNYA.md`:
10 September 2026, batas keras KP. Dicatat justru karena memalukan: gerbang pertama, "sudah ada
belum", ternyata berlaku untuk pertanyaan juga, bukan cuma untuk kode dan infrastruktur.

**Perintah kerja yang bukan aturan domain:** commit dan push tiap selesai, dan Ridwan juga
(2:20 sampai 3:35); susun test case bareng Ridwan secepatnya (3:35); bagi tugas dengan Ridwan
dan Fajri (18:50). Yang terakhir sudah jalan, uji mereka besok.

**Yang TIDAK dibahas dan tetap terbuka:** TANYA-45 (batas bot sesudah web Hafid digabung) dan
TANYA-50 (kapan .ics dianggap final). Bagian akhir meet membahas jurnal OJS dan Galuh, di luar
lingkup SiTa, jadi tidak masuk dokumen ini.

**Berkas:** `docs/alur-jadwal.md` (C19, C20, C21, dan enam baris TANYA), `CLAUDE.md` prinsip 6,
`docs/LANGKAH-BERIKUTNYA.md`, `docs/LAPORAN-PROGRES.md`, `README.md`.

### v4.48, koreksi v4.47: tidak ada pertentangan, saya yang salah baca (19 Agustus 2026)

Entri sebelumnya ditulis beberapa menit sebelum ini, dan bagian terbesarnya salah. Iqbal
mengoreksinya langsung: *"sebenernya sesuai sama yang dijelaskan Pak Rifki, coba cek transkrip
lagi di menit 7"*. Dia ada di kedua ruangan, saya cuma punya transkripnya.

**Yang saya lewatkan ada di 7:28**, dan itu satu kata: *"padahal"*.

> *"Itu yang ngurusin tuh ya setiap admin prodi ini ... maksudnya dia tuh cara berpikirnya gitu,
> **padahal** kan kita ya udah kan memang nanti setiap admin itu ngechat ke ID masing-masing, ada
> ID admin masing-masing"* (7:28), lalu *"itu kan sudah clear harusnya"* (7:58).

"Dia" itu Bu Lathifah. Pak Rifki **tidak menolak permintaannya**, beliau bilang permintaan itu
**sudah terpenuhi dengan sendirinya**: di bot, pemisahan per prodi datang gratis dari ID admin
yang memang sudah berbeda-beda. Yang beliau tolak cuma **pemodelannya**, yaitu menyalin tingkatan
hak akses gaya web ke dalam bot.

Jadi **super admin bukan peran berhak-lebih, melainkan admin yang tidak dibatasi satu prodi**.
Satu kolom yang boleh kosong, bukan sistem peran. TANYA-41 ditutup lagi, L5 tidak jadi terbelah,
dan pekerjaannya justru lebih kecil dari yang tertulis kemarin.

**Kenapa saya salah, dan ini yang perlu diingat.** Saya membaca 8:37 (*"itu mikirnya masih cara
lama"*) lebih dulu, memutuskan itu penolakan, lalu membaca 7:09 sampai 7:58 sebagai basa-basi
menuju penolakan itu. Urutannya terbalik: 7:28 yang memberi bingkainya, dan 8:37 cuma
menegaskannya. **Kalimat yang terdengar seperti penolakan sering ternyata penolakan terhadap
BINGKAINYA, bukan terhadap permintaannya.** Sebelum menyimpulkan dua supervisor bertentangan,
periksa apakah yang kedua sedang menggambarkan hal yang sama dengan cara lain.

Biayanya nyata: v4.47 menulis L5 sebagai terbelah dua dengan separuhnya ditahan, dan itu akan
menahan pekerjaan yang sebenarnya boleh jalan.

**C19 sekalian dipastikan.** Iqbal, yang melihat layarnya di ruangan, memastikan bacaan
**memakai plot 1 dan 2 sekaligus**, bukan pindah ke plot 2. Konsisten dengan C12 dan C13 yang
sudah terpasang, dan mekanismenya sudah ada karena itu persis cara Capstone ditangani. Batas
tepat 30 menit terjawab dari kalimat Pak Rifki sendiri: beliau memasukkan 08.30 ke dalam
*"range 8 sampai 8.30"* yang jam mulainya tidak diubah. TANYA-51 ditutup di hari yang sama ia
dibuat.

**Berkas:** `docs/alur-jadwal.md` (C19, TANYA-41, TANYA-51), `docs/LANGKAH-BERIKUTNYA.md` (L5
ditulis ulang, L7), `docs/LAPORAN-PROGRES.md`, `README.md`.

### v4.49, L5 ternyata jauh lebih kecil, dan data SDM akhirnya datang (19 Agustus 2026)

Dua hal, dan yang pertama koreksi atas tulisan saya sendiri di v4.47 dan v4.48.

**L5 saya tulis kebesaran, dan Iqbal yang menangkapnya.** Dia bilang tidak paham L5 itu apa dan
bagaimana menyelesaikannya. Ditelusuri, dan sebagian besar kebingungan itu memang salah saya.

Saya menulis L5 sebagai **pembatasan akses**: tiap admin prodi cuma boleh melihat dan mengubah
mahasiswa prodinya. Dari situ saya menyimpulkan ada prasyarat besar, karena ke-25 alat di
`app/mcp_server.py` memanggil dengan `aktor="hermes"` dan tidak ada satu pun `telegram_id` di
sana, jadi alat tidak tahu siapa pemanggilnya.

**Temuannya benar, relevansinya tidak.** Iqbal membaca ulang transkripnya dan dia benar: setiap
kali Pak Rifki menyebut admin prodi, **arahnya keluar**. *"Dia harus dikasih tau kan ke admin
prodinya"* (7:58), *"perlu dikasih ke admin itu"* (9:09), *"pasti dimention ke admin prodi"*
(9:13). Tidak sekali pun beliau meminta pembatasan akses.

Yang diminta cuma: bot tahu harus memberi tahu admin yang mana. **Satu kolom `Admin.prodi`, satu
token bot admin, dua kaitan di `dosen_bot.py`.** Turun dari "menyentuh hampir semua alat".

Ini kesalahan kedua dengan bentuk yang sama dalam satu hari. Yang pertama membaca penolakan
bingkai sebagai penolakan permintaan; yang kedua membaca kebutuhan pemberitahuan sebagai
kebutuhan hak akses. **Keduanya menambah pekerjaan yang tidak diminta ke permintaan yang
sebenarnya sederhana**, dan keduanya ketahuan bukan oleh saya melainkan oleh orang yang ada di
ruangannya.

Temuan `aktor="hermes"` tidak dibuang, dipindahkan jadi **TANYA-54**, karena ia nyata dan sudah
berlaku sekarang: kalau ada jadwal berubah dan tidak ada yang mengaku, kolom `aktor` menjawab
"hermes" untuk kelima admin.

**Peta prodi ke admin disimpan di tabel `Admin`, bukan variabel `.env`.** Iqbal mengusulkan
`.env` dan saya usulkan tabel; dia setuju. Alasannya satu: tabel `Admin` sudah jadi sumber
kebenaran daftar whitelist dan `scripts/admin.py` sudah menulis ulang berkas Hermes dari sana.
Menaruh peta di `.env` berarti siapa admin sekarang tersimpan di dua tempat yang bisa berselisih
tanpa ada yang memberi tahu.

**Data SDM datang malam itu juga**, dan menutup lebih dari yang diminta. `Data Pegawai FIF per
19 Agustus 2026.xlsx`, 190 dosen, diperiksa dan bukan dikira:

| Kolom | Isi |
|---|---|
| **JFA** | **lengkap, nol bolong.** 70 Lektor, 50 NJAD, 45 Asisten Ahli, 21 Lektor Kepala, 4 Guru Besar |
| **STATUS SAAT INI** | 152 Aktif, **27 Tugas Belajar**, 4 Aktif (ijin belajar), 7 kosong |
| KODE | 7 kosong |
| e-mail Tel-U | 7 kosong |

**JFA lengkap menutup masalah yang berumur dua minggu.** Dokumen kita menulis 74 dosen JFA-nya
hilang, dan C3 tidak bisa dievaluasi untuk mereka. Sekarang nol.

**Kolom `STATUS SAAT INI` itu persis data C20**, aturan yang baru masuk beberapa jam sebelumnya,
dan kolom tujuannya sudah disiapkan admin **31 Juli**. Tujuh minggu kolom kosong, lalu aturan dan
datanya datang di hari yang sama.

**27 dosen tugas belajar keluar dari kolam penguji, 14 persen.** Dan Iqbal menegaskan bunyinya
sekali lagi: *izin belajar masih ngajar, masih dikenai kewajiban nguji; tugas belajar ga ngajar*.
Kata **kewajiban** itu yang mengubah cakupannya: dosen izin belajar bukan sekadar boleh dipilih,
melainkan memikul beban normal, jadi **C7 ikut tersentuh**. 27 tugas belajar harus keluar dari
penyebut pemerataan, bukan sekadar tidak dijadwalkan. Kalau ditinggal di dalam, C7 melihat 27
orang berbeban nol, menyimpulkan bebannya timpang, lalu menumpuk beban ke dosen yang justru
sudah penuh, dan jadwalnya tetap terlihat sah.

**TANYA-40 hampir tertutup.** 7 kode kosong itu bukan data hilang: dipastikan Iqbal ke sumbernya,
mereka memang dosen baru atau belum dapat kode. Jadi 75 baris bolong yang lama sudah terjawab.

**Satu jebakan yang saya lihat di datanya sebelum ada yang tersandung.** Nilai statusnya tidak
konsisten spasi: ada `"Aktif"` dan `"Aktif "`, `"Tugas Belajar"` dan `"Tugas Belajar "`. Tanpa
`.strip()`, penyaring C20 meleset diam-diam, tidak menimbulkan galat, dan jadwalnya tetap
terlihat benar. Angka pemeriksanya sudah ditulis di daftar kerja: dosen aktif sesudah impor harus
**163**, bukan 156.

**Impornya sengaja ditunda sampai uji Ridwan dan Fajri selesai**, atas keputusan Iqbal, supaya
laporan mereka tidak tercampur dengan perubahan data. Satu variabel berubah pada satu waktu.

**Berkas:** `docs/LANGKAH-BERIKUTNYA.md` (L5 ditulis ulang, L6 diperbarui), `docs/alur-jadwal.md`
(C3, C20, C21, TANYA-40, TANYA-54).

### v4.50, daftar uji yang mengesahkan bug-nya sendiri (19 Agustus 2026)

Iqbal bertanya apa lagi yang bisa dikerjakan sebelum uji besok. Sesudah daftar kerja diperiksa
baris demi baris, jawabannya bukan "tinggal menunggu", melainkan satu hal yang justru mendesak.

**Enam bug yang Pak Rifki temukan sendiri di demo belum masuk daftar uji**, padahal beliau
meminta persis itu. Diperiksa satu per satu, dan hasilnya lebih buruk dari sekadar bolong:

| | Temuan | Keadaan |
|---|---|---|
| a | sudah Terima tidak bisa dispute | tidak ada |
| b | blast ke satu orang belum jalan | tidak ada |
| c | `.ics` dikirim satu per satu | **ada, dan terbalik** |
| d | menu bot dosen perlu dirapikan | tidak ada, dan memang bukan bentuk uji |
| e | `susun jadwal dan tulis ke sheet` satu perintah | tidak ada |
| f | Sabtu, Minggu, libur | sudah ada di I16 dan J1 |

**Yang (c) adalah temuan sebenarnya di entri ini.** Baris I21 berbunyi *"Satu berkas per
sidang, jumlahnya disebut"* sebagai hasil yang **diharapkan**. Itu persis perilaku yang Pak
Rifki keberatan (01:09:20). Jadi daftar uji kita tidak sekadar melewatkan bug itu, **ia
mengesahkannya sebagai perilaku yang benar**, dan Ridwan besok akan menandainya lulus lalu
melapor bahwa semuanya beres.

Itu bentuk kegagalan yang paling mahal di seluruh proyek ini: bukan uji yang gagal, melainkan
uji yang **lulus atas hal yang salah**. Ia menghasilkan rasa aman, dan rasa aman menghentikan
orang mencari.

**Bagian K ditambahkan** dengan empat baris uji, masing-masing membawa cap waktu transkripnya
supaya penguji tahu ini permintaan supervisor dan bukan karangan kami. Ditulis terang-terangan
bahwa **keempatnya diperkirakan gagal**, karena uji yang diperkirakan gagal tetap uji, dan yang
kami butuh dari penguji adalah langkah reproduksinya.

Temuan (d) sengaja **tidak** dijadikan baris uji. Kejelasan menu tidak punya hasil yang bisa
ditandai lulus atau gagal, dan memaksanya jadi baris uji cuma menghasilkan centang kosong. Ia
jadi salah satu dari dua pertanyaan terbuka yang dijawab dengan kalimat.

**R4 batal.** Agent pengambil JFA dari PDDIKTI (50:09) ada semata-mata untuk menutup 75 dosen
bolong, dan data SDM yang datang malam itu JFA-nya nol bolong. Pak Rifki menawarkan pekerjaan
itu ke Arya, jadi Arya perlu diberi tahu sebelum mulai. Membangun sesuatu yang tidak dibutuhkan
lagi adalah kerugian yang bisa dicegah dengan satu pesan.

**Enam belas em-dash lama dibersihkan dari `DAFTAR-UJI.md`.** Bukan kosmetik: berkas ini akan
dikirim ke Bu Lathifah, dan aturan gaya yang cuma berlaku untuk tulisan baru bukan aturan.

**Yang sengaja TIDAK dikerjakan malam ini**, dan alasannya: data dummy berukuran sungguhan
(R3). Basis data produksi berisi 13 mahasiswa sementara bentuk sungguhan 201 sampai 227, jadi
menggoda untuk dibangkitkan sekarang. Tapi ronde pertama menguji **alur percakapan**, dan
keenam temuan Pak Rifki semuanya soal alur, bukan skala. Tiga belas cukup untuk itu. Skala baru
menentukan saat menguji solver, dan generatornya sudah ada di `bench.py` fungsi `instans()`.

**Berkas:** `docs/DAFTAR-UJI.md` (bagian K, I21, dua pertanyaan terbuka, em-dash),
`docs/LANGKAH-BERIKUTNYA.md` (R4 batal, R7 menunjuk ke K), `docs/alur-jadwal.md` (TANYA-40).

### v4.51, `telegram_id` meluap di PostgreSQL, dan Fajri yang menemukannya (20 Agustus 2026)

Iqbal mengirim ID Telegram Fajri untuk didaftarkan sebelum uji. Penambahannya gagal, dan
sebabnya bukan salah ketik.

**`telegram_id` disimpan sebagai `Integer`, yang di PostgreSQL 32-bit dan berhenti di
2.147.483.647.** ID Fajri **di atas 8 miliar**, hampir empat kali lipatnya. Angka persisnya
sengaja tidak ditulis di sini: itu pengenal orang sungguhan, dan tempatnya basis data
produksi, bukan dokumen yang dibaca satu tim. Basis datanya menolak
dengan `NumericValueOutOfRange: integer out of range`.

Tiga kolom terkena, dan yang pertama jauh lebih serius daripada yang memicunya:

| Tabel | Akibatnya |
|---|---|
| **`dosen`** | **dosen dengan akun Telegram baru tidak bisa menaut sama sekali** |
| `verifikasi` | kunci utama tabel klaim OTP, jadi jalur verifikasi email ikut putus |
| `admin` | admin baru tidak bisa ditambahkan, ini yang memicu penemuannya |

Telegram melewati batas 32-bit sekitar 2021. Artinya **siapa pun yang membuat akun beberapa
tahun terakhir tidak bisa memakai kedua bot ini di produksi**, dan itu bukan kasus pinggiran
melainkan setengah pengguna yang akan datang.

**Kenapa tidak ketahuan berbulan-bulan.** SQLite menyimpan integer secara dinamis dan menerima
angka sebesar apa pun tanpa mengeluh. Setiap uji di laptop lolos. Batas 32-bit itu hanya ada di
PostgreSQL, dan PostgreSQL cuma dipakai di produksi. Ini persis jebakan yang sudah tertulis di
catatan kami dengan kalimat lain: **angka yang diukur pada bentuk yang salah**. Bedanya kali ini
bukan angka hasil pengukuran, melainkan seluruh basis datanya.

Dan yang menemukannya bukan uji, melainkan **satu orang sungguhan dengan akun sungguhan**. Dua
belas dosen dummy tidak akan pernah menemukannya, karena ID-nya kami yang mengarang.

**Diperbaiki:** ketiga kolom jadi `BigInteger`, dan produksi dilebarkan dengan tiga
`ALTER TABLE ... TYPE BIGINT`. Pelebaran tipe tidak menghilangkan data dan tidak mengubah
perilaku baris yang sudah ada. `_tambal_kolom()` di `app/db.py` sengaja tidak menangani ini:
ia hanya MENAMBAH kolom nullable dan tidak pernah mengubah tipe, dan itu memang batas yang
benar untuk alat sekecil itu.

**Bug kedua, ketahuan di menit yang sama.** `berkas_hermes()` di `scripts/admin.py` mencari
jalur Windows `%LOCALAPPDATA%/hermes/profiles/admin/.env`, sementara di VM Linux berkasnya di
`~/.hermes/.env`. Jadi di produksi fungsi itu **selalu** mengembalikan None, `terapkan` diam-diam
tidak menulis apa pun, dan `daftar` mencetak *"Berkas Hermes: TIDAK KETEMU"* di baris terakhir
yang mudah terlewat.

Akibatnya berbahaya justru karena halus: menambah admin ke tabel terasa berhasil, sementara
pintunya tidak pernah ikut dibuka. Ridwan lolos karena `terapkan` waktu itu dijalankan dengan
`HERMES_ADMIN_ENV` disetel manual, dan tidak ada yang mencatat bahwa itu wajib. Sekarang kedua
jalur dicoba, dan diuji di VM tanpa env var.

**Keadaan sesudahnya:** tiga admin di tabel dan di allowlist, empat layanan `active`, nol galat
di log bot dosen. ID Telegram mereka tidak ditulis di dokumen mana pun, karena itu data pribadi
orang sungguhan dan tempatnya di basis data produksi.

**Berkas:** `apps/api/app/models.py` (tiga kolom), `apps/api/scripts/admin.py`
(`berkas_hermes()`), `docs/LANGKAH-BERIKUTNYA.md` bagian 1.

### v4.52, dua bug yang cuma muncul di produksi, dan satu yang muncul di mana saja (20 Agustus 2026)

Iqbal mencoba bot admin di produksi dan mengirim transkripnya. Empat balasan, tiga di
antaranya salah, dan sebabnya ternyata **tiga bug yang berbeda**. Dia menduga penyebabnya
perbedaan produksi dan lokal. Satu benar, satu justru sebaliknya.

**Bug 1: `periode.tanggal_tutup` tidak ada di produksi.** Bot menjawab *"kolom tanggal_tutup
tidak ditemukan di database"* ke admin, dua kali.

Akarnya `_tambal_kolom()` di `app/db.py`, yang **keluar lebih dulu untuk dialek apa pun selain
sqlite**. Alasan aslinya masuk akal di atas kertas: migrasi itu urusan Alembic saat deploy.
Alasan itu runtuh di kenyataan, karena **deploy ke VM dilakukan dengan menyalin berkas** dan
tidak ada langkah migrasi sama sekali. Jadi tiap kolom yang ditambahkan ke model sesudah basis
data produksi lahir tidak pernah sampai ke sana, diam-diam, sampai ada yang menyentuhnya.

Diperiksa menyeluruh, bukan cuma kolom yang mengeluh: seluruh model dibandingkan dengan
`information_schema`. **Nol tabel hilang, satu kolom hilang.** Lebih kecil dari dugaan, tapi
kalau tidak diperiksa kita tidak akan pernah tahu itu satu-satunya.

`ALTER TABLE ... ADD COLUMN` bentuknya sama di sqlite dan PostgreSQL, jadi yang perlu diganti
cuma cara membaca kolom yang sudah ada: `inspect()` menggantikan `PRAGMA table_info` yang khas
sqlite. Pagarnya tetap: hanya MENAMBAH kolom nullable, tidak pernah menghapus, mengganti nama,
atau mengubah tipe. Sesudah dipasang, produksi menambal kolomnya sendiri saat start.

**Bug 2: `deadline pengisian` tidak terbaca, dan ini justru SAMA di lokal.** Iqbal menulis
*"mulai tanggal 24 sampai 29 agustus dengan deadline pengisian 23 agustus"*, dan bot meminta
ulang batas yang sudah ada di kalimat yang sama.

Dugaannya perbedaan produksi. **Dijalankan di laptop dengan kalimat yang sama persis, hasilnya
identik**, jadi ini bug kode kita, bukan perbedaan lingkungan. `BATAS_KATA` memberi jatah dua
kata pengisi hanya kepada `batas`, sementara `deadline`, `tenggat`, dan `terakhir` tidak dapat
sama sekali. Maka `batas pengisian 23 Agustus` terbaca dan `deadline pengisian 23 Agustus`
tidak.

Jatahnya dipindah supaya berlaku untuk semua kata kunci. Sembilan bentuk kalimat diuji, dan
**jebakan yang sudah tertulis di komentarnya sendiri ikut diuji ulang**: kata pengisi harus
huruf saja, karena `\w` pernah menelan angka pertama tanggal dan membuat *"batas pengisian 20
Juli"* terbaca sebagai 0 Juli. Keempat kalimat yang gagal sekarang jadi uji regresi di
`__main__`, karena tidak satu pun kasus uji lama memakai kata "deadline" bersama kata pengisi.

**Bug 3, jawaban untuk pertanyaan Iqbal: apakah produksi sama dengan lokal?** Tidak, dan itu
disengaja serta sudah tertulis. Bot admin di lokal memakai `gemini-3.1-flash-lite` lewat
OpenRouter, terukur 51/52; produksi memakai `gemini-2.5-flash` lewat Vertex Singapura, terukur
50/52. **Jakarta tidak melayani Gemini sama sekali dan Singapura tidak melayani flash-lite**,
jadi modelnya memang tidak bisa disamakan. Dua kasus masih gagal dan sudah bernama.

Setelan Hermes-nya sendiri diperiksa dan benar: `tool_search.enabled` `false`, bukan `auto`.

**Dua hal yang belum diperbaiki dan sengaja dicatat saja.** Sapaan `halo` memicu pemanggilan
alat `perlu_diingatkan`, yang untuk satu kata sapaan terasa berlebihan. Dan waktu alat itu
gagal, **galat internal mentah bocor ke admin** lengkap dengan nama kolom. Keduanya soal
perilaku, bukan kebenaran, dan keduanya lebih baik masuk umpan balik penguji hari ini daripada
ditambal tergesa di tengah uji.

**Berkas:** `apps/api/app/db.py`, `apps/api/app/periode.py` (regex dan uji regresi).

### v4.53, bot melaporkan bug yang sudah diperbaiki, dan tidak mencobanya sama sekali (20 Agustus 2026)

Sesudah `periode.tanggal_tutup` ditambahkan dan layanan dijalankan ulang, Iqbal mencoba lagi
dan bot menjawab hal yang sama: *"masih mengalami masalah internal yang sama terkait kolom
tanggal_tutup"*. Pertanyaannya wajar: apakah Hermes-nya sudah direstart.

Sudah, 14 menit sebelum pesan itu. Jadi jawabannya harus dicari, bukan ditebak, dan tiga hal
diperiksa berurutan: kolomnya benar-benar ada, prosesnya memakai kode baru, atau modelnya
mengarang dari ingatan.

**Yang ketiga.** Log giliran itu: `reason=text_response(finish_reason=stop)`, `api_calls=1`,
**tidak satu alat pun dipanggil**, konteks masuk **13.857 token**, dan `session` bertanggal
**13 Agustus**. Kolomnya sendiri sudah ada (`tanggal_tutup, text`), dan galat itu tidak muncul
lagi di log sama sekali sesudah perbaikan.

Jadi bot tidak mencoba dan gagal. **Dia mengulang kegagalan lama dari ingatan percakapan**,
karena sesi Telegram-nya berjalan tanpa reset sejak 13 Agustus dan setiap galat sepanjang
minggu itu masih ada di konteksnya.

**Ini kelas kegagalan yang berbahaya untuk pengujian**, dan bukan cuma untuk kami. Penguji yang
menemui bug, menunggu perbaikan, lalu mengetik ulang di percakapan yang sama akan melihat pesan
galat yang sama dan melaporkannya sebagai belum beres. Kami lalu mengejar sesuatu yang sudah
tidak ada. Tanda bahasanya cukup khas: bot memakai kata **"masih"** atau **"yang sama"**, dan
jawabannya datang lebih cepat dari biasanya karena tidak ada alat yang dipanggil.

Sudah masuk `DAFTAR-UJI.md` sebagai catatan tersendiri, karena Ridwan dan Fajri akan menumpuk
konteks sepanjang hari ini dan berpeluang besar mengalaminya.

**Sebelas sesi lama dihapus** atas keputusan Iqbal, sepuluh dari CLI waktu pemasangan 13 dan 14
Agustus dan satu Telegram miliknya. Yang hilang hanya riwayat obrolan: seluruh keadaan sungguhan
sistem ada di Postgres dan tidak tersentuh. Alasannya bukan sekadar membuang pesan galat,
melainkan **menyetarakan**: selama sesi itu ada, perilaku bot di chat Iqbal akan terus berbeda
dari yang dialami Ridwan dan Fajri yang chat-nya masih bersih.

Gateway dimatikan lebih dulu supaya sesi aktif tidak sedang dipegang, lalu dinyalakan lagi. **35
alat MCP terdaftar ulang**, keempat layanan `active`, nol sesi tersisa.

**Satu hal yang ikut terlihat dan bukan masalah kita.** Hermes sendiri mendeteksi SQLite 3.46.1
yang rentan bug WAL-reset dan turun ke `journal_mode=DELETE` untuk ketiga basis datanya. Itu bug
yang sama yang kami gerbangi sendiri di `app/db.py` pada 19 Agustus, dan Hermes menanganinya
dengan cara yang sama.

**Berkas:** `docs/DAFTAR-UJI.md`, dan satu jebakan baru di memori asisten.

### v4.54, bot produksi memperkenalkan diri sebagai Hermes, dan personanya memang tidak pernah ada di sana (20 Agustus 2026)

Sesudah sesi lama dihapus, bot menjawab sapaan dengan *"Halo! Saya Hermes, asisten AI Anda"*
lalu menawarkan membuatkan profil pengguna. Iqbal bertanya kenapa dia menjawab sebagai Hermes,
apakah karena modelnya atau ada salah konfigurasi, dan meminta lokal ditelusuri lalu
dibandingkan dengan GCP.

**Bukan model, dan bukan salah setelan keamanan. Satu berkas tertinggal.**

Hermes memuat `SOUL.md` sebagai system prompt. Laptop punya persona SiTa sepanjang 2.609 byte
di `profiles/admin/SOUL.md`. VM punya 513 byte, dan isinya persona bawaan Hermes verbatim:
*"You are Hermes Agent, an intelligent AI assistant created by Nous Research."*

**Yang hilang bukan sekadar nama.** Persona itu tempat aturan yang menanggung beban: *"jangan
menjawab sebab dari kepala sendiri"*, *"sampaikan angka dari alat apa adanya, jangan
menjumlahkan"*, *"panggil dulu tanpa konfirmasi lalu tunggu jawaban admin"* untuk enam alat
yang mengubah atau mengirim, dan urutan tahap yang tidak boleh dilompati. Semuanya persona,
bukan program. **Selama sebulan di produksi, tidak satu pun dari aturan itu berlaku.**

Dan tidak ada yang gagal. Tidak ada galat, tidak ada layanan mati, bot tetap menjawab. Itu
sebabnya ia bertahan sampai ada yang menyapanya dan memperhatikan namanya.

**Perbandingan lokal lawan VM, yang Iqbal minta, dan hasilnya sebagian besar melegakan:**

| | Lokal | VM | |
|---|---|---|---|
| `platform_toolsets.telegram` | `clarify, kanban` | `clarify, kanban` | sama, dan ini yang paling penting |
| `tools.tool_search.enabled` | `false` | `false` | sama |
| MCP server `sita` | aktif | aktif, plus `SHEET_ID` | sama |
| **`SOUL.md`** | **persona SiTa** | **bawaan Hermes** | **berbeda, ini bug-nya** |
| `memory.memory_enabled` | `false` | tidak ada, jadi bawaan | berbeda |
| `memory.user_profile_enabled` | `false` | tidak ada, jadi bawaan | berbeda, ini yang menawarkan profil |
| model | `gemini-3.1-flash-lite` | `gemini-2.5-flash` | berbeda, disengaja, sudah tertulis |

Kekhawatiran terbesar justru tidak terbukti: toolset Telegram di VM **sudah** dibatasi, jadi
bot tidak pernah punya akses terminal. Yang sudah dicatat di memori asisten sebagai jebakan
Hermes ternyata memang sudah ditangani waktu pemasangan.

**Dan inilah bagian yang paling memalukan, ditemukan waktu memeriksa `git status`.**
Persona itu **sudah ada di repo sejak 14 Agustus**, di-commit bersama pekerjaan deploy VM
(`8fd18b2`), dengan nama berkas `deploy/SOUL-admin.md`. Satu-satunya perubahan hari ini cuma
satu baris nama.

Jadi ceritanya bukan "persona cuma hidup di laptop". Ceritanya: **berkasnya duduk di folder
yang namanya `deploy`, dan deploy-nya tidak pernah menyalinnya.** Diperiksa, dan sebelum hari
ini **tidak satu pun skrip atau dokumen menyebut berkas itu**. Ia dibuat, di-commit, lalu
yatim.

Itu bentuk kegagalan yang lebih licin daripada berkas yang hilang. Berkas yang tidak ada
membuat orang mencari. Berkas yang ada di tempat yang benar, dengan nama yang benar, membuat
orang berhenti mencari, dan itu persis yang terjadi selama enam hari.

**Diperbaiki:** disalin ke VM, dan dipastikan **identik byte per byte lewat sha256**, bukan
lewat mata. Berkasnya sengaja
tidak memuat komentar apa pun: komentar di SOUL.md akan ikut masuk ke system prompt model, dan
menyimpannya di luar berkas membuat repo dan VM benar-benar sama.

Tiga setelan disamakan: `memory.memory_enabled`, `memory.user_profile_enabled`, dan
`onboarding.seen.busy_input_prompt`. Langkah penyalinan dan ketiga setelan itu masuk
`DEPLOY-GCP.md` sebagai bagian deploy, bukan catatan kaki.

**Satu hal ikut terkoreksi.** Persona lokal masih menulis *"bot SIJADWAL"*, nama sebelum 12
Agustus. Versi di repo memakai SiTa. Nama bot Telegram sendiri tetap tidak diubah, sesuai
keputusan yang sudah tertulis di `CLAUDE.md`.

**Dan satu tuduhan yang saya cabut.** Kemarin saya mencatat bahwa sapaan `halo` memicu
pemanggilan alat sebagai perilaku yang berlebihan. Persona ini justru **memerintahkannya**:
*"SAAT DISAPA ATAU /start: panggil alat status lebih dulu ... jangan menyapa balik dengan
tangan kosong, admin membuka bot ini beberapa bulan sekali dan tidak ingat sudah sampai
mana."* Yang saya kira bug ternyata rancangan, dan saya menilainya tanpa membaca personanya
lebih dulu.

**Berkas:** `deploy/SOUL-admin.md` (satu baris nama, berkasnya sudah ada sejak 14 Agustus), `docs/DEPLOY-GCP.md` (langkah salin dan tiga setelan).

### v4.55, personanya benar dan tetap menyebut diri Hermes, dan sebagian itu ulah saya sendiri (20 Agustus 2026)

SOUL.md sudah terpasang, gateway sudah dijalankan ulang, dan bot **tetap** menjawab *"Saya
Hermes, asisten AI Anda"* lalu menawarkan membuat profil pengguna. Iqbal melaporkannya lagi
beserta satu pertanyaan kedua: kenapa `status` menyebut periode 1 sampai 30 September padahal
dia baru memasukkan 24 sampai 29 Agustus.

**Pertanyaan kedua dijawab lebih dulu, dan itu bukan bug.** Basis data produksi berisi tepat
satu periode: `Test Sijadwal`, 1 sampai 30 September, batas 25 Agustus, sisa uji 13 Agustus.
**Periode baru Iqbal tidak pernah jadi**, karena percobaan pertamanya mati di galat
`tanggal_tutup` dan tidak pernah diselesaikan sesudah itu. Jadi `status` melaporkan
satu-satunya periode yang ada, dan angkanya dari Postgres, bukan dari ingatan sesi yang sudah
dihapus.

**Pertanyaan pertama perlu masuk ke kode Hermes.** Diuji langsung di VM: `load_soul_md()`
mengembalikan 2.554 karakter yang diawali *"Anda adalah bot SiTa"*. Jadi personanya **memang
termuat**, dan dugaan bahwa berkasnya tidak terbaca salah.

Penyebabnya dua, menumpuk, dan yang pertama ulah saya sendiri kemarin.

**Satu: menghapus SELURUH sesi menyalakan alur pengguna baru.** `gateway/run.py` menyuntik
catatan sistem ketika `not history and not has_any_sessions()`:

> *"[System note: This is the user's very first message ever. **Briefly introduce yourself**
> and mention that /help shows available commands.]"*

Menghapus sebelas sesi membuat `has_any_sessions()` bernilai False, jadi gateway menganggap
Iqbal pengguna yang belum pernah menyapa dan **memerintahkan bot memperkenalkan diri**. Efek
samping yang tidak saya perkirakan waktu membersihkan sesi basi.

**Dua: Hermes menempelkan identitasnya sendiri tepat sesudah persona kita, tanpa bisa
dimatikan.** `agent/system_prompt.py` baris 204 menambahkan `HERMES_AGENT_HELP_GUIDANCE` tanpa
syarat apa pun:

> *"You run on Hermes Agent (by Nous Research)..."*

Jadi system prompt-nya berbunyi *"Anda adalah bot SiTa"*, lalu langsung disusul *"You run on
Hermes Agent"*. Ditambah perintah "perkenalkan dirimu", model sekelas flash wajar memilih nama
yang salah. Tidak ada kunci config untuk mematikannya.

**Diperbaiki dari berkas kita sendiri, bukan dengan menambal Hermes.** Menyunting dependensi
yang dipasang dari sumber berarti perbaikan itu hilang di pembaruan berikutnya dan tidak ada
yang tahu kenapa. Persona diberi satu bagian yang melawannya langsung: nama Anda SiTa, jangan
pernah menyebut diri Hermes atau Nous Research, dan jangan menawarkan membuat profil pengguna.
Ditambah `onboarding.profile_build: off`.

Alur pengguna baru sendiri **tidak akan menyala lagi** tanpa perlu diapa-apakan, karena
sekarang sudah ada sesi lagi. Itu justru menunjukkan bentuk bug-nya: ia hanya muncul pada
percakapan pertama sesudah penghapusan total, jadi kalau tidak dikejar hari itu juga ia akan
hilang sendiri dan menyisakan kebingungan tanpa jejak.

**Pelajaran yang saya bawa:** membersihkan keadaan bukan tindakan netral. Menghapus sesi
memang menyelesaikan masalah ingatan basi, dan sekaligus menyalakan jalur yang belum pernah
dilewati sistem ini sejak dipasang.

**Berkas:** `deploy/SOUL-admin.md`, dipastikan identik dengan VM lewat sha256.

### v4.56, letak aturan di dalam persona menentukan apakah ia dipatuhi (20 Agustus 2026)

Identitas sudah benar, tawaran profil hilang, tapi bot menjawab sapaan dengan *"Halo! Ada yang
bisa saya bantu hari ini?"*. Itu persis yang persona larang:

> *"Panggil alat status lebih dulu ... jangan menyapa balik dengan tangan kosong: admin
> membuka bot ini beberapa bulan sekali dan tidak ingat sudah sampai mana."*

**Dan penyebabnya perbaikan saya sendiri satu jam sebelumnya.** Bagian identitas yang saya
sisipkan di atas mendorong aturan sapaan turun ke sekitar 60 persen ke bawah dokumen. Aturan
itu sudah ada sejak 31 Juli dan sebelumnya dipatuhi; yang berubah cuma letaknya.

Jadi diperbaiki dengan memindahkannya ke atas, tepat sesudah identitas, dengan judul yang
menyebut frekuensinya (*"ATURAN PALING SERING TERPAKAI"*) dan larangan yang menyebut kalimat
terlarangnya secara harfiah, bukan sekadar "jangan bertanya balik".

**Diuji sendiri lewat `hermes chat -q`, bukan dengan meminta Iqbal mencoba lagi.** Perintah itu
memuat MCP server, tidak seperti `hermes -z`, jadi alatnya benar-benar tersedia. Hasilnya:
menyapa *"Selamat pagi, Bapak/Ibu"*, memanggil alat status, melaporkan periode berjalan, lalu
menawarkan satu langkah berikutnya. Sesuai persona di keempat halnya.

**Yang perlu dicatat sebagai batasan uji ini:** ia berjalan di platform `cli`, sementara
produksi memakai `telegram`, dan `platform_toolsets` di config hanya membatasi telegram. Jadi
daftar alat keduanya tidak identik. Persona dan modelnya sama, dan itu yang sedang diuji, tapi
uji ini bukan pengganti mencoba di Telegram sungguhan.

**Pelajarannya, dan ini yang saya bawa:** dalam prompt untuk model kecil, **letak sebuah aturan
adalah bagian dari aturan itu**. Menambahkan bagian baru di atas bukan tindakan aditif; ia
memindahkan semua yang di bawahnya. Kalau menyisipkan sesuatu ke persona, periksa apa yang
terdorong turun, terutama aturan yang paling sering terpakai.

**Berkas:** `deploy/SOUL-admin.md`, dipastikan identik dengan VM lewat sha256.

### v4.57, system prompt dibekukan per sesi, jadi tidak satu pun perbaikan sampai ke chat (20 Agustus 2026)

Iqbal bertanya *"siapa kamu"* dan bot menjawab *"Saya adalah Hermes Agent, sebuah model bahasa
besar yang dilatih oleh Google"*, lalu mendaftar kemampuan generik: menjawab pertanyaan,
menulis kode, menganalisis informasi, pekerjaan kreatif. Itu **terjemahan harfiah
`DEFAULT_AGENT_IDENTITY`**, bukan persona kita.

Dia menduga masalah model dan meminta diuji dengan model yang sama seperti lokal. Dugaan itu
masuk akal, dan ternyata salah, tapi cara membuktikannya yang penting.

**Uji pemisah:** pertanyaan yang sama persis, mesin yang sama, model yang sama
(`gemini-2.5-flash` lewat Vertex), berkas SOUL.md yang sama, cuma platformnya berbeda.

| Jalur | Jawaban |
|---|---|
| CLI | *"Saya adalah bot penjadwalan sidang SiTa milik Fakultas Informatika."* |
| Telegram | *"Saya adalah Hermes Agent ... dilatih oleh Google"* |

Satu variabel berbeda, dua hasil berlawanan. **Bukan model.**

**Penyebabnya ada di `state.db`.** Hermes menyimpan system prompt di tabel `system_prompts`,
dikunci per hash, dan tabel `sessions` memegang `system_prompt_hash` per sesi. Isinya waktu
diperiksa:

| Hash | Ukuran | Mengandung "bot SiTa" |
|---|---|---|
| `14e163f6` | 6.121 karakter | **tidak**, dan mengandung *"created by Nous Research"* |
| `298204a8` | 20.358 karakter | ya |

Sesi Telegram Iqbal memegang `14e163f6`, kedua sesi CLI memegang `298204a8`. Dan `started_at`
sesi Telegram itu **11:54**, empat menit sebelum SOUL.md dipasang.

Jadi **prompt itu dibekukan pada 11:54 dan setiap pesan sesudahnya memakai salinan yang sama**.
Restart gateway tidak menyentuhnya, karena prompt dipulihkan dari disk, bukan dibangun ulang.
Selama tiga jam saya memasang perbaikan, memindahkan aturan, dan menegaskan identitas, dan
tidak satu pun pernah sampai ke chat yang sedang dipakai menguji.

**Kesalahan cara saya menguji, dan ini yang paling perlu diingat.** Saya menguji lewat
`hermes chat -q` supaya tidak bolak-balik merepotkan Iqbal, lalu melaporkan bahwa perbaikannya
berhasil. Uji itu **selalu lulus**, karena tiap pemanggilan CLI membuat sesi baru, dan sesi
baru membangun prompt baru dari SOUL.md yang sudah benar. Uji saya mengukur jalur yang tidak
sedang rusak, lalu saya pakai untuk menyatakan yang rusak sudah sembuh.

Yang membuatnya berbahaya: uji itu terasa lebih teliti daripada meminta orang mencoba. Ia
otomatis, cepat, dan reprodusibel, dan tetap salah sasaran.

**Diperbaiki:** sesi Telegram itu saja yang dihapus, bukan semuanya. Dua sesi CLI sengaja
disisakan supaya `has_any_sessions()` tetap benar dan alur "pengguna pertama kali" tidak
menyala lagi, kesalahan yang saya buat pagi tadi waktu menghapus sebelas sesi sekaligus.

**Yang belum ditutup dan perlu diputuskan nanti:** prompt beku itu fitur, bukan cacat. Ia ada
supaya cache prompt di sisi model tetap kena dan biayanya turun. Konsekuensinya, **setiap
perubahan SOUL.md tidak akan pernah sampai ke percakapan yang sedang berjalan**, dan ini akan
mengenai Ridwan dan Fajri juga. Sampai ada cara yang lebih halus, aturannya: **sesudah mengubah
persona, hapus sesi orang yang sedang menguji, dan sisakan minimal satu sesi lain.**

**Berkas:** tidak ada perubahan kode. Seluruhnya keadaan di VM.

### v4.58, email tidak pernah dikirim, dan bot menawarkan tindakan yang tidak mengenai siapa pun (20 Agustus 2026)

Iqbal melapor tautan masuk tidak sampai ke emailnya, dan bahwa produksi terasa lebih jelek
daripada lokal, lalu minta alasannya.

**Emailnya tidak pernah dikirim.** Dihitung dari log Hermes, seluruh pemanggilan alat hari itu:
`mulai_periode` 6 kali, `status` 4, `batalkan_jadwal` 2, `perlu_diingatkan` 1, `jelaskan` 1,
`buka_ketersediaan` 1. **`kirim_tautan_masuk` nol kali.** Jadi bukan SMTP dan bukan deep link.

Diperiksa juga supaya tidak menuduh yang salah: `_nama_bot()` di produksi mengembalikan
`sita_chatbot`, bot yang benar, karena username diambil dinamis lewat `getMe` dan bukan
ditulis di kode. SMTP `smtp.gmail.com:587` tersambung dari VM. Keduanya sehat.

**Yang salah keluaran alatnya sendiri.** `buka_ketersediaan` melapor *"0 dosen sudah
menghubungkan akun"* lalu menawarkan mengirim pesan, padahal pengiriman itu lewat Telegram dan
hanya sampai ke dosen yang tertaut. Dengan nol tertaut, tawaran itu **pasti tidak mengenai
siapa pun**, dan alat yang benar tidak disebut sama sekali.

Diperbaiki **di keluaran alat, bukan di persona**. Kalau nol dosen tertaut, alat itu sekarang
mengatakan terus terang bahwa mengirim tidak akan sampai ke siapa pun, lalu menyebut langkah
yang benar: kirim tautan masuk lewat email lebih dulu. Kalau sebagian tertaut, ia menambahkan
catatan berapa yang tidak akan menerima apa pun. Alasan memilih tempat ini: **teks alat sampai
apa adanya ke admin, sementara aturan di persona bisa terlewat**, dan hari ini sudah terbukti
dua kali bahwa persona tidak selalu dipatuhi.

**Aturan sapaan dipersempit, dan ini regresi yang saya buat sendiri satu jam sebelumnya.**
Iqbal mengetik `help` dan dibalas laporan status. Sebabnya judul yang saya beri, *"ATURAN
PALING SERING TERPAKAI"*, membuat aturan sapaan menelan masukan yang bukan sapaan. Sekarang
sapaan didaftar eksplisit (/start, halo, hai, pagi, dan sejenisnya), ditambah kalimat yang
menyuruh menjawab yang ditanyakan untuk selain itu, dengan `help` disebut khusus.

Dua kali hari ini saya mengubah persona dan menimbulkan masalah baru: menaikkan aturan
membuatnya terlalu keras, dan sebelumnya menyisipkan bagian membuat aturan lain tenggelam.
**Persona bukan tempat menumpuk penegasan.** Yang bisa ditaruh di keluaran alat, taruh di sana.

**Soal "produksi lebih jelek", saya menolak menjawab dengan kesan.** Yang tercatat: pemilihan
alat 50/52 di produksi lawan 51/52 di lokal, dan NLU 29/36 lawan 27/36, yaitu **produksi lebih
baik** di yang kedua. Angka itu tidak mendukung "jauh lebih jelek". Iqbal memilih memperbaiki
yang sudah jelas dulu dan mengukur sesudah uji selesai, supaya angkanya tidak tercampur
perubahan persona di tengah jalan.

**Satu jebakan lama kena lagi, keempat kalinya:** heredoc merusak `\n` di dalam string
pengganti Python. Memori asisten sudah mencatatnya dan tetap terulang. Diperbaiki dengan alat
Edit, yang memang yang diperintahkan catatan itu.

**Berkas:** `apps/api/app/blast.py`, `deploy/SOUL-admin.md`.

### v4.59, README menakuti orang yang seharusnya tinggal memakai (22 Agustus 2026)

Iqbal melapor beberapa anggota tim bingung membaca bagian GCP di README, dan **takut melihat
angka rupiah di dalamnya**, seakan mereka yang akan ditagih.

Tiga sebabnya, dan ketiganya salah tulisan, bukan salah pembaca.

**Halaman itu dibuka dengan cara memasang dari nol**, padahal seluruh tim memakai satu proyek
GCP yang sama dan pemasangannya sudah selesai. Orang yang cuma perlu menguji bot lewat Telegram
membaca enam langkah provisioning dan menyimpulkan semua itu prasyarat. Sekarang bagian itu
dibuka dengan kalimat bahwa proyeknya sudah jadi, ditambah tabel peranan yang menunjuk ke mana
harus lompat. **Memasang dari nol** diberi peringatan bahwa ia sudah dikerjakan dan menjalankan
langkah 1 justru membuat VM kedua yang sia-sia, yang memang pernah terjadi 19 Agustus.

**Angka biaya ditulis tanpa menyebut siapa yang ditagih.** Rp 900rb per bulan tanpa konteks
terbaca sebagai tagihan pribadi. Sekarang disebut dua kali, di pembuka bagian dan di tempat
angkanya muncul, bahwa itu ditagih ke akun billing proyek dan bukan ke orang yang mengetik
perintahnya.

**Tidak ada satu baris pun tentang cara memasang `gcloud`**, padahal seluruh halaman berisi
perintah `gcloud`. Pembaca tidak tahu perintah itu diketik di mana. Ditambahkan bagian baru
berisi `winget install Google.CloudSDK`, tautan pemasang untuk yang lain, `gcloud auth login`,
`gcloud config set project`, dan satu cara memastikan berhasil. Ditambahkan juga dua hal yang
kelihatan seperti kerusakan padahal bukan: **daftar mesin kosong berarti akun belum masuk
proyek**, dan `gcloud compute ssh` menanyakan host key tiap kali VM dinyalakan ulang karena IP
eksternalnya berganti.

**Temuan terpisah hari itu: daftar admin di laptop dan di produksi sudah berbeda, dan tidak ada
apa pun di Git yang bisa memberi tahu.** Waktu satu ID baru dimasukkan, ketahuan laptop punya
satu orang yang tidak ada di produksi dan sebaliknya, dan selisih itu bertahan dua hari tanpa
terdeteksi. Itu konsekuensi yang memang dipilih: daftar siapa yang boleh masuk hidup di tabel
basis data, bukan di repo, supaya tidak ada ID orang sungguhan yang ter-commit. Harganya,
tidak ada riwayat yang bisa dibandingkan. **Waktu menambah admin, jalankan `scripts/admin
daftar` di kedua tempat**, bukan cuma di tempat yang sedang dipakai.

**Berkas:** `README.md`.

### v4.60, cabang website ternyata sejarah yang sama sekali terpisah (22 Agustus 2026)

Hafid mengusulkan sinkronisasi login antara website dan Telegram, dengan rancangan login
challenge dan polling, dan Iqbal minta ditelaah sebelum dicoba di laptop.

**Yang ditemukan lebih dulu, dan ini mengubah arti pertanyaannya.**
`git merge-base --all origin/main origin/website-sita` mengembalikan **kosong**. Kedua cabang
tidak punya satu pun leluhur bersama: `main` berakar di `f12d066` 15 Juli dengan 239 commit,
`website-sita` berakar di `0b6357d` 17 Juli dengan 7 commit. Keduanya dua sejarah terpisah di
dalam satu repositori. **`git merge` bukan pilihan yang akan konflik, ia pilihan yang tidak
punya arti**, dan yang mungkin cuma port yang dipilih dengan sadar.

**Keduanya juga memodelkan produk yang berbeda.** Sisi Hafid memodelkan meeting umum gaya
crab.fit: `users`, `meetings`, `meeting_participants`, `availability_rules`. Sisi kita
memodelkan sidang: `dosen`, `mahasiswa`, `periode`, `ketersediaan`, `jadwal`, plus solver
CP-SAT. Tidak ada `periode` atau `mahasiswa` di sana, tidak ada `users` atau endpoint HTTP di
sini. Itu bukan kesalahan siapa pun: pembagian 30 Juli memang menugaskan Hafid membuat
website gaya crab.fit. Yang belum pernah diputuskan adalah apakah keduanya satu produk, dan
itu pertanyaan untuk Pak Rifki.

**Rancangan login-nya sendiri sudah benar dan sudah ada kodenya**, bukan rencana:
`telegram_login.py` plus tiga endpoint. Ketiga rahasianya disimpan sebagai hash, ada
`browser_token` terpisah sehingga session hanya diberikan ke browser yang memulai,
kedaluwarsa 5 menit, percobaan OTP dibatasi 5 kali, challenge bekas ditandai `consumed`.
Arah OTP-nya juga benar, tampil di browser dan diketik ke bot. Tidak ada yang perlu diubah.

**Satu jebakan yang akan merusak produksi kalau tidak disebut.** Kedua `.env.example` di
cabang itu menunjuk `sita_chatbot`, **bot dosen produksi kita**. Menjalankan
`telegram_polling.py` miliknya dengan token itu membuat dua proses memanggil `getUpdates`
pada bot yang sama: 409 bergantian dan pesan dosen dicuri bergantian. Lebih halus lagi,
skrip itu memanggil **`deleteWebhook`** sebelum mulai, jadi begitu bot dosen pindah ke webhook
di Cloud Run, sekali menjalankannya dengan token produksi akan melepas webhook tanpa memberi
tahu siapa pun. Jalan keluarnya bot sendiri dari BotFather.

**Rekomendasi yang ditulis: web memakai basis data kita, dan login-nya tidak perlu OTP baru.**
`dosen.telegram_id` sudah terisi begitu dosen lulus verifikasi email, dan itu bukti yang lebih
kuat daripada kode dosen tiga huruf yang bukan rahasia. Jadi challenge di sisi kita cukup
mencari `Dosen` berdasarkan `telegram_id` pengirim: **sekali ketuk untuk yang sudah tertaut**,
dan alur verifikasi lama dipakai hanya kalau belum. Yang perlu dibangun tinggal satu tabel,
tiga endpoint, dan satu cabang di deep link yang `dosen_bot.py` sudah tangani.

Endpoint-nya **ditambahkan ke `app/webhook.py` yang memakai `http.server`, bukan dengan
memasang FastAPI lagi.** FastAPI dibuang dari `requirements.txt` pada 13 Agustus justru karena
tidak ada yang mengimpornya, dan tiga endpoint bukan alasan yang cukup untuk mengembalikannya.

Tidak ada kode yang disentuh. Yang ditulis satu dokumen telaah plus cara menjalankan cabang
itu di laptop dengan worktree terpisah, karena `git checkout` akan mengganti seluruh
`apps/api` kita dengan milik cabang itu.

**Berkas:** `docs/WEB-TELEGRAM-SINKRON.md`, `docs/README.md`.

### v4.61, dua aplikasi yang berbagi login, dan enam pertanyaan yang ditunda (22 Agustus 2026)

Iqbal memastikan web Hafid memang akan digabung, dengan rencana satu lapis menu di atasnya
untuk memilih penjadwalan rapat atau penjadwalan sidang. Diminta menelaah rencana itu lebih
dulu, lalu diminta mendaftar pertanyaan yang akan muncul.

**Telaahnya menemukan satu titik tabrak, dan cuma satu: ketersediaan dosen.** Kedua sistem
punya, namanya mirip, tapi menjawab pertanyaan berbeda. Punya kita
`ketersediaan(periode_id, dosen_kode, tanggal, sesi, bisa)`, terikat ke satu periode sidang,
dan **tidak sah sampai `dikonfirmasi_at` terisi**. Punya Hafid `availability_rules(weekday,
hour)` yang berulang tiap minggu plus `availability_overrides` per tanggal, berlaku terus
tanpa periode. Itu bukan dua versi dari satu data.

Enam pertanyaan dicatat sebagai **TANYA-55 sampai TANYA-60**, masing-masing dengan jawaban
yang kami pilih dan implementasinya: rapat memblokir sidang dan sebaliknya (55), profil
mingguan bukan jawaban ketersediaan otomatis (56), undangan yang belum diterima tidak
memblokir apa pun (57), peserta rapat hanya dosen FIF di v1 (58), satu bot tanpa menu mode
(59), admin prodi tidak mengurus rapat (60). TANYA-45 dari 13 Agustus dipertajam oleh 59,
bukan digantikan.

**Iqbal membaca keenamnya lalu memutuskan mundur satu langkah, dan itu keputusan yang benar:
dua aplikasi terpisah yang berbagi login saja, menunya sekadar peluncur.** Alasannya beliau
sebut sendiri, tiap jawaban menambah kerumitan dan belum tentu itu yang diminta. Keenam TANYA
tetap ditanyakan ke Pak Rifki, tapi tidak menahan pekerjaan, karena yang dikerjakan sekarang
cuma berbagi identitas.

**Harganya nyata dan sengaja ditulis besar di dokumennya:** selama dua aplikasi terpisah,
**seorang dosen bisa punya rapat dan sidang di jam yang sama dan tidak ada bagian sistem yang
mencegahnya.** Prinsip 4 tetap dijaga dalam makna lamanya, tidak ada dosen di dua sidang
sekaligus. Bentrok dengan rapat berada di luar jangkauan, dan itu harus disebut sendiri ke
Pak Rifki, bukan ditemukan beliau di demo.

**Satu temuan yang menghapus pekerjaan:** peluncur dua pilihan itu belum perlu dibuat sama
sekali, karena **sisi sidang tidak punya antarmuka web**. Ia dua bot Telegram dan satu Google
Sheet. Tombol "Sidang" tidak punya tujuan, jadi peluncurnya menunggu sampai ada yang kedua
untuk diluncurkan.

Yang tersisa dikerjakan tinggal satu tabel `login_web`, tiga endpoint di `app/webhook.py`, dan
satu cabang deep link `web_<token>` di `dosen_bot.py`.

**Berkas:** `docs/alur-jadwal.md`, `docs/WEB-TELEGRAM-SINKRON.md`.

### v4.62, login website memakai bukti yang sudah ada, dan dua kegagalan yang diam (22 Agustus 2026)

Iqbal minta implementasinya dikerjakan sampai bisa dijalankan di laptop, dengan syarat
hasilnya diperiksa sendiri lebih dulu.

**Rancangan di v4.60 ternyata salah arah, dan itu ketahuan waktu kodenya dibaca sungguhan.**
Rencananya satu tabel `login_web` plus tiga endpoint di sisi sidang. Web sudah punya semua
itu: tabel challenge, endpoint status, penukaran session, `/me`, dan dashboard yang berdiri
di atasnya. Menaruh session kedua di sisi sidang berarti satu dosen punya dua session, dan
halaman rapat tetap tidak terbuka karena datanya memang ada di web.

Arahnya dibalik, dan hasilnya jauh lebih kecil. Web tetap memiliki login dan session; bot
sidang cuma memberi tahu siapa yang mengetuk. **Nol tabel baru, nol endpoint baru di sisi
sidang**, dan FastAPI tidak jadi dipasang lagi. Yang ditambahkan `app/login_web.py`, satu
cabang deep link `web_<token>` di `dosen_bot.py`, dan di sisi web satu endpoint server ke
server yang dijaga rahasia bersama.

**Tidak ada OTP baru.** `dosen.telegram_id` sudah terisi hanya sesudah dosen membuka kode
yang dikirim ke email resminya, jadi buktinya sudah ada dan tidak perlu diulang. Kode dosen
tiga huruf yang dipakai alur lama bukan rahasia. Alur lama tidak dihapus: ia mati sendiri
kalau `SITA_SERVICE_TOKEN` diisi dan hidup lagi kalau dikosongkan.

**Dua kegagalan yang diam, dan keduanya lolos dari uji satuan di kedua sisi.** Ini yang
membenarkan menjalankan dua proses sungguhan alih-alih puas dengan tiruan.

Pertama, **`env_prefix` menelan nama field**. Setelan web memakai prefiks `SITA_`, jadi
field bernama `sita_service_token` dicari sebagai `SITA_SITA_SERVICE_TOKEN` dan selamanya
kosong tanpa satu pun galat. Seluruh jalur baru mati sambil terlihat terpasang, dan 21 uji
tetap hijau karena semuanya menguji jalur lama.

Kedua, **pembuatan challenge menuntut token bot**. Di jalur ini botnya milik sistem sidang
dan berjalan di proses lain, jadi web memang tidak memegang tokennya dan tidak boleh.
Gejalanya 503 dengan pesan yang menuduh hal yang salah.

**Satu bug lama ikut tertutup.** `Tautan.dipakai_oleh` masih `Integer` padahal isinya ID
Telegram, terlewat waktu tiga kolom lain diperbaiki 20 Agustus. Di PostgreSQL ia gagal
tepat di detik dosen mengetuk tautan emailnya. Selain kolomnya, `_tambal_kolom` sekarang
**melebarkan sendiri INTEGER jadi BIGINT** di PostgreSQL untuk tiap kolom yang modelnya
menyebut BigInteger, supaya kelas kesalahan ini tidak bisa terlewat lagi.

**Yang membuktikan, dan angkanya:** 6 kasus di `app/login_web.py` dengan server tiruan,
2 kasus baru di uji web termasuk penolakan tanpa rahasia, 10 langkah berurutan di
`scripts/uji_login_web.py` dengan dua proses sungguhan sampai `/me` menjawab nama dosen
yang benar. Ditambah yang sudah ada dan tetap hijau: 23 uji web, 58 uji frontend, seluruh
`uji_alur`, `dosen_bot`, dan `periksa_migrasi`.

Dua uji lama dibuat berhenti bergantung pada isi `.env` mesin yang menjalankannya, satu di
tiap sisi. Keduanya gagal bukan karena yang diuji rusak, melainkan karena laptop ini punya
berkas konfigurasi yang laptop lain tidak punya.

**Berkas:** `apps/api/app/login_web.py`, `apps/api/scripts/uji_login_web.py`,
`apps/api/app/dosen_bot.py`, `apps/api/app/config.py`, `apps/api/app/db.py`,
`apps/api/app/models.py`, `docs/WEB-TELEGRAM-SINKRON.md`. Sisi web di cabang
`web-login-sita`.

### v4.63, empat berkas .env yang tidak bisa disatukan, dan lima kegagalan yang diam (22 Agustus 2026)

Iqbal bertanya `.env` mana yang berlaku, menyadari token bot di sana cuma satu, dan
mengusulkan keempatnya disatukan supaya rapi.

**Jawabannya tidak bisa disatukan, dan alasannya bukan selera.** Diperiksa isinya:
`sita/.env` 27 kunci, profil admin Hermes 17, `sita-web/.env` 8, `sita-web/apps/web/.env`
19. **Dua yang pertama sama-sama memakai nama `TELEGRAM_BOT_TOKEN` dengan nilai berbeda**,
satu bot dosen satu bot admin, dan satu berkas tidak bisa memegang dua nilai untuk satu
nama. Itu juga jawaban kenapa tokennya terasa cuma satu.

Dua alasan lain. **Dua dari empat berkas milik program lain**, Hermes dan Vite, yang
menentukan sendiri letak berkas dan nama variabelnya, jadi menyatukan berarti tetap
menaruh salinan di tempat mereka dan jumlahnya justru bertambah jadi lima. Dan
**`apps/web/.env` ikut terkompilasi ke dalam bundel browser**, jadi menyatukan berkas
berisi `SMTP_PASSWORD` dan token bot dengan berkas yang dikirim ke browser adalah cara
paling cepat membocorkan semuanya, tanpa ada yang memberi tahu.

**Yang salah bukan jumlah berkasnya melainkan tidak adanya satu tempat untuk MELIHAT
keempatnya.** Jadi `python -m app.config` diperluas: ia melaporkan keempat berkas, jumlah
kuncinya, mana yang wajib tapi kosong, dan lima pemeriksaan silang yang gagalnya tidak
pernah bersuara. Rahasia bersama tidak cocok, kedua bot memakai token yang sama, web ikut
memegang token bot, nama bot berbeda antara API dan browser, dan alamat API berbeda
dilihat dari bot dan dari browser. Nilai tidak pernah dicetak.

Berkasnya **dibaca sendiri, bukan lewat `load_dotenv`**: memuat berkas milik Hermes ke
dalam proses ini akan menimpa `TELEGRAM_BOT_TOKEN` kita dengan token bot admin, dan
perintah pemeriksa yang mengubah keadaan yang diperiksanya adalah perangkap.

**`--uji` membuktikan tiap pemeriksaan bisa gagal**, dengan merusak satu hal pada satu
waktu dan memastikan baris ITU yang jatuh, bukan baris lain. Laporan yang selalu menjawab
OK lebih berbahaya daripada tidak ada laporan, dan jebakan pengukuran nomor 7 di memori
sudah persis soal itu. Uji itu sendiri sempat salah menuduh waktu urutan pemeriksaan
berubah, jadi ia sekarang mencocokkan lewat isi kalimat, bukan nomor urut.

Di mesin yang tidak memasang website, pemeriksaan yang menyangkut web **dilewati dan
disebut dilewati**, bukan ditandai salah. Alarm palsu yang rutin adalah cara paling cepat
membuat orang berhenti membaca alarm, dan VM produksi memang tidak memasang web.

**Berkas:** `apps/api/app/config.py`, `docs/WEB-TELEGRAM-SINKRON.md`.

### v4.64, C20 terpasang, dan rancangan pertamanya melanggar aturan yang mau dijaga (23 Agustus 2026)

Iqbal minta L6 dikerjakan, lalu bertanya: kenapa perlu impor data asli, bukankah admin yang
memberi data lewat sheet? **Pertanyaannya benar dan menemukan cacat di cara L6 ditulis.**
Data dosen memang masuk lewat `impor_dari_sheet` lalu `impor`, dan itu satu-satunya jalan.
Tidak ada impor yang perlu dikerjakan siapa pun, dan tidak ada yang dilakukan. Judul
*"Impor data SDM"* diganti.

**Yang benar-benar kurang: kodenya belum sanggup memakai data itu waktu ia datang.** Dua hal,
keduanya dibuktikan dengan menjalankan pengurai kita ke berkas aslinya, bukan diduga.

**Dua kolom tidak terbaca.** `F.extract()` pada header sungguhan berkas SDM mengembalikan
`nama = None` dan `status = None`, karena `F.pick()` mencocokkan judul secara persis dan
berkasnya menulis `NAMA FULL GELAR DOSEN` serta `STATUS SAAT INI`. Kalau kolom itu ditempel ke
sheet admin sebelum ini diperbaiki, **183 dosen tersimpan bernama kode tiga hurufnya sendiri**
dan C20 tidak punya bahan. Tanpa satu pun galat.

**C20 belum ada sama sekali.** `status_kepegawaian` dibaca, disimpan, lalu cuma ditampilkan di
enam tempat. Ia tidak pernah menyaring apa pun.

**Rancangan pertama saya salah, dan ujinya yang menangkap, bukan telaah.** Percobaan pertama
mengeluarkan dosen tugas belajar dari kolam `dosen`. Uji langsung menunjukkan dua kerusakan.
Satu, **mereka tetap terjadwal**, karena solver membaca `calon_penguji` apa adanya dan tidak
pernah memeriksa keanggotaan kolam. Dua, dan ini lebih berbahaya: dosen tugas belajar yang
menjadi **pembimbing** hilang dari kolam, sehingga bentrok jam dan beban C7-nya berhenti
dihitung, dan solver bebas menaruh dua sidang di jam yang sama untuk orang yang sama. Aturan
yang dimaksudkan menjaga malah membuka jalan melanggar **prinsip 4**.

Yang benar: semuanya tetap di kolam supaya bentrok dan beban tetap terhitung, dan yang dipotong
cuma **kelayakan menguji**, yaitu daftar calon penguji. Pembimbing tugas belajar tetap wajib
hadir di sidang bimbingannya sendiri; C20 melarang menambahkan tugas menguji orang lain, bukan
menghapus kewajiban yang sudah ada.

**Angka terukur, dan tiga di antaranya mengoreksi daftar kerja:** berkas SDM 191 baris bukan
190, status kosong 8 bukan 7 dan kedelapannya juga tanpa KODE, dosen aktif sesudah impor **184
bukan 163**, kolam penguji sesudah C20 **157**, JFA bolong **1 bukan nol** dan yang satu itu
datang dari berkas kontak bukan dari SDM. Angka 163 lahir dari mengurangi baris, bukan
menghitung kode dosen unik.

**Harganya nyata dan harus disebut sendiri ke Bu Lathifah:** pada data sungguhan, mahasiswa yang
calon pengujinya kurang dari dua naik dari **0 menjadi 25**, seluruhnya karena calonnya tugas
belajar. Itu bukan kemunduran melainkan kesalahan senyap yang kini terlihat: sebelum ini
kedua puluh lima sidang itu akan dijadwalkan dengan penguji yang sedang sekolah. Yang
menyelesaikannya L3, dan L6 memberi L3 angka konkret alih-alih "sebaiknya dilonggarkan".

**Satu uji lama ternyata sudah merah sebelum hari ini.** `python -m app.penjadwalan` gagal di
`assert "tidak bisa disusun" in pesan`, dan diperiksa dengan menjalankan versi yang ada di
commit terakhir: gagal sama persis, jadi bukan akibat pekerjaan ini. Sebabnya jadwal sebagian:
skenario enam permintaan khusus yang dulu berakhir gagal total sekarang menghasilkan jadwal
sebagian, dan **diagnosis "tanpa 6 permintaan khusus jadwal bisa disusun" ikut hilang** karena
ia cuma dipancarkan di jalur gagal total. Admin menerima jadwal sebagian tanpa pernah diberi
tahu penyebabnya. Tidak diperbaiki di sini karena itu keputusan rancangan tersendiri, dan
akibatnya uji C20 di berkas yang sama belum ikut jalan; ia diverifikasi terpisah dan hijau.

**Yang membuktikan:** uji alias memakai header berkas SDM apa adanya, uji C20 dengan tiga ejaan
berbeda plus izin belajar dan status kosong, jadwal sungguhan disusun dan diperiksa nol dosen
tugas belajar di dalamnya, lalu diulang pada data pegawai sungguhan: kolam 184, dikecualikan
27, calon penguji tugas belajar **nol**. Tetap hijau: `uji_alur`, `dosen_bot`, `login_web`,
`importer`, `sheet_format`, `periksa_migrasi`, dan `penjadwal.bench` dengan `pemeriksa.py`
tidak diubah sama sekali.

**Berkas:** `apps/api/app/sheet_format.py`, `apps/api/app/penjadwalan.py`,
`apps/api/scripts/impor_xlsx.py`, `docs/alur-jadwal.md`, `docs/LANGKAH-BERIKUTNYA.md`.

### v4.65, janji yang selama ini dilanggar, dan lampiran yang keluar terlalu cepat (23 Agustus 2026)

L5 dan L4, dikerjakan berurutan karena keduanya menyentuh `dosen_bot.py` di tempat yang sama.

**L5 ternyata lebih mendesak daripada yang tertulis, dan sebabnya ditemukan dengan membaca
kodenya.** Bot sudah mengatakan kepada dosen *"sudah saya catat dan teruskan ke admin prodi"*,
di **sepuluh tempat**. **Tidak ada apa pun yang diteruskan.** `ADMIN_TELEGRAM_IDS` di
`config.py` dibaca **nol berkas** di seluruh repo, dan satu-satunya cara admin melihat kendala
adalah `kendala.daftar()`, yaitu kalau admin kebetulan bertanya. Jadi ini bukan menambah fitur,
ini menutup janji yang dilanggar tiap kali seorang dosen menyampaikan kendala.

Yang dipasang: kolom `Admin.prodi` (kosong berarti tidak dibatasi, itulah super admin-nya),
`TELEGRAM_ADMIN_BOT_TOKEN` beserta `blast._kirim_admin()`, dan `app/lapor_admin.py` yang
memuat pemetaan prodi serta peruteannya. **Pembatasan aksesnya TIDAK dibangun**, sesuai
catatan yang sudah ada di daftar kerja: tiap kali Pak Rifki menyebut admin prodi arahnya
keluar, dan tidak ada yang pernah meminta pembatasan.

**Satu temuan mengubah rancangannya, dan ia hanya terlihat karena diukur pada data
sungguhan.** Kosakata prodi mahasiswa dan dosen tidak sama: mahasiswa menulis **`S1 RPL`**
sementara dosen menulis **`S1 Rekayasa Perangkat Lunak`**. Mencocokkan teks mentah gagal untuk
19 mahasiswa, dan gagalnya senyap, yaitu kendalanya jatuh ke admin cadangan tanpa ada yang tahu
ia salah alamat. Peruteannya karena itu memakai kunci pendek `IF DS TI RPL PJJ`, dan ujinya
memakai kelima ejaan sungguhan, bukan ejaan karangan.

**Kaitannya lima, bukan dua seperti rencana.** Dua yang direncanakan kendala dan usulan pindah.
Waktu kodenya dibaca ada dua cabang lagi yang menandai sidang jadi kendala: **sidang mahasiswa
LAIN yang ikut terdampak** karena dosen menutup seluruh harinya (TANYA-18). Mahasiswa itu
sangat mungkin prodi lain, dan tanpa kaitan itu admin prodinya melihat sidang mahasiswanya
berubah jadi kendala tanpa satu pun kabar tentang kenapa.

**Dua hal yang perlu ditanyakan, dan keduanya tidak menahan apa pun.** `S1 Teknologi Informasi`
punya **55 mahasiswa** dan tidak ada di daftar empat prodi Bu Lathifah (RPL, DS, IF, PJJ);
sementara ini mereka jatuh ke admin tak-terbatas, dan prodinya disebut di dalam pesan supaya
salah alamat terlihat. Satu mahasiswa berprodi `AJG`, kemungkinan salah ketik di sheet.

**L4** melepas `.ics` dari jalur Terima. Gerbangnya `StatusJadwal.final` per sidang, keadaan
yang sudah ditulis `ekspor.sipeta()` sendiri, jadi tidak ada bendera baru yang bisa berselisih
dan ekspor sebagian tertangani tanpa aturan tambahan. Pengirimnya alat ke-32,
`kirim_kalender`, berpola sama dengan blast jadwal.

**Yang berubah cuma dorongannya.** Tombol tarik milik dosen tetap terbuka kapan saja,
keputusan Iqbal: dosen yang sengaja meminta tahu apa yang dia minta, dan UID tetap membuat
perubahan jam menimpa acara lama. `_kirim_ics` untuk satu sidang **dihapus**, karena
satu-satunya pemanggilnya jalur Terima dan bundel berisi satu sidang bentuknya sama saja.

**`periksa_migrasi` menangkap satu yang terlewat**, yaitu `admin.prodi` yang belum punya
migrasi Alembic. Itu persis gunanya skrip itu ada: di SQLite kolomnya masuk sendiri lewat
`_tambal_kolom` sehingga laptop selalu lolos, dan selisihnya baru terlihat sesudah deploy.

**Yang membuktikan:** uji perutean dengan kelima ejaan prodi sungguhan, uji wiring di
`dosen_bot` yang memastikan kendala mahasiswa RPL sampai **hanya** ke admin RPL meski
ejaannya berbeda dan prodi tak dikenal jatuh ke admin tak-terbatas, uji `blast_kalender` yang
memastikan sebelum final ia menolak dengan sebabnya dan sesudah final satu dosen menerima
**satu** berkas berisi tiga acara. Tetap hijau: `uji_alur`, `dosen_bot`, `blast_jadwal`,
`kendala`, `importer`, `kalender`, `sheet_format`, `login_web`, `periksa_migrasi`.

**Sebelum ini berguna di produksi:** tabel `admin` berisi empat orang, semuanya tanpa prodi,
dan `TELEGRAM_ADMIN_BOT_TOKEN` belum diisi di mesin mana pun.

**Berkas:** `apps/api/app/lapor_admin.py`, `apps/api/app/blast_kalender.py`,
`apps/api/app/dosen_bot.py`, `apps/api/app/blast.py`, `apps/api/app/models.py`,
`apps/api/app/config.py`, `apps/api/app/mcp_server.py`, `apps/api/scripts/admin.py`,
`apps/api/alembic/versions/b1f2c3d40002_admin_prodi.py`, `.env.example`,
`docs/alur-jadwal.md`, `docs/LANGKAH-BERIKUTNYA.md`, `docs/TOOLS.md`.

### v4.66, tiga dari lima prodi tidak berfungsi, dan ujinya hijau (23 Agustus 2026)

Iqbal minta dicontohkan bagaimana bentuk L5 dipakai sehari-hari. Contohnya dijalankan
sungguhan dengan empat admin, dan hasilnya salah: kendala mahasiswa `S1 Informatika` jatuh ke
admin tak-terbatas, padahal ada admin ber-prodi `IF`.

**`prodi_kunci("IF")` mengembalikan None.** Pemetaannya mencari potongan kata, dan
`"informatika"` tidak ada di dalam `"if"`. Sama untuk `DS` dan `TI`. Jadi admin yang
didaftarkan `--prodi IF` seperti yang disuruh dokumen kita sendiri **tidak menerima satu pun
kendala**, tanpa galat di mana pun: kendalanya cuma diam-diam jatuh ke admin cadangan.

**`RPL` dan `PJJ` lolos karena kebetulan**, kunci pendeknya juga terdaftar sebagai potongan
kata. Dan uji yang ditulis bersama fiturnya kebetulan memakai `RPL`. Jadi **tiga dari lima
prodi tidak berfungsi sementara seluruh ujinya hijau**, dan yang menemukannya bukan uji mana
pun melainkan permintaan mencontohkan cara pakainya.

Pelajarannya bukan "tambah uji" melainkan **satu contoh tidak mewakili satu himpunan**. Uji
itu memilih satu dari lima nilai yang sah lalu memperlakukannya sebagai wakil, padahal yang
membedakan kelimanya ada di dalam datanya. Sekarang kelimanya didaftar satu per satu, plus
versi huruf kecilnya.

Diperbaiki dengan memeriksa kunci pendeknya lebih dulu dan **secara persis**, bukan sebagai
potongan: kunci sependek `ds` dan `ti` akan bertemu di tengah kata lain dan mencuri prodi yang
bukan miliknya.

**Berkas:** `apps/api/app/lapor_admin.py`.

### v4.67, keputusan final repo dan batas Web Scheduling (28 Agustus 2026)

Pak Rifki menjawab tiga keputusan: Web Scheduling memakai repo baru; database jadwal web
dan sidang tetap berbeda sementara daftar nama dosen boleh dibagi; admin web dibuat
lengkap. Keputusan ini menggantikan catatan 22 Agustus yang menyebut “berbagi login saja”.

Implementasinya memakai snapshot satu arah versi 1 dari `apps/api` ke `apps/web-api`.
Kontrak hanya menerima kode, nama, dan status aktif, memakai digest SHA-256 serta shared
service token, dan tidak membuat akun otomatis. Jadwal, availability, Telegram ID, email,
data mahasiswa, dan data kepegawaian tidak termasuk kontrak.

Admin web kini dapat mengelola akun dengan soft delete/restore, event web, availability
web, pencabutan integrasi, dan audit log. Admin tetap tidak dapat mengisi slot sebagai
dosen dan tidak mempunyai jalur apa pun ke jadwal sidang.

Repo tujuan belum dapat dibuat dari mesin ini karena autentikasi GitHub CLI akun
`hafidramadhan22-prog` tidak valid. Migrasi harus dilakukan dari fresh clone dengan
`git subtree split` untuk `apps/web` dan `apps/web-api`; workspace lokal ini bukan git
root mandiri dan tidak boleh dipakai untuk commit.

**Bukti:** 47 test web-api, 75 test frontend, build production frontend, dan
`python -m scripts.uji_direktori_web` lulus.
