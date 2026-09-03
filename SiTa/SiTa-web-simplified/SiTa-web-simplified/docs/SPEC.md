# SPEC

> Status: current as of DEVELOPMENT_PLAN **v4.0**. The previous SPEC described a different product and is archived in `docs/archive/v3-pra-pivot/SPEC.md`. None of its FR numbers carry over.
>
> Source of truth: `alur-jadwal.md` (Indonesian, same folder). This file is its requirement-level derivative.
>
> Requirement IDs are grouped by stage, not by team, because the team is now one unit with four work tracks. Format: ID, requirement, phase, priority, acceptance criteria. Priority uses MoSCoW.

---

## 1. Actors

| Actor | Who | What they do |
|---|---|---|
| **Admin** | Bu Mita, prodi scheduling staff | The primary user. Sends data, approves schedules, edits by chat or in the sheet, exports to SIPETA. The system exists to make her work faster |
| **Lecturer** | Supervisors and examiners | Link once, answer availability questions, Accept or Dispute their schedule, receive calendar invites |
| **Student** | Defence candidates | Receive their schedule confirmation. No system access |
| **Bot** | Hermes on Telegram | Talks to everyone, never decides anything |
| **Solver** | CP-SAT | Builds schedules, never talks to anyone |

The success measure is the admin's time. The manual process takes about one week of scheduling plus three days of validation, done by one part-time staff member for 100 to 200 students. Details in BASELINE_MANUAL.

---

## 2. Success criteria

Carried forward from the supervisor's original criteria, adjusted to the current product.

| # | Criterion | How it is measured |
|---|---|---|
| 1 | Lecturer availability collected automatically | Blast plus reminders replace the manual form |
| 2 | Availability parsing accuracy at least 90 percent on common phrasings | Existing eval harness in `apps/api/eval` |
| 3 | Zero double booking | Solver guarantees it, independent checker verifies it |
| 4 | Examiner assignment traceable to the candidate list | Every assignment names the candidate row it came from |
| 5 | All AI runs on premise | Local Ollama only, no cloud LLM. **VIOLATED since early August, knowingly:** both bots use OpenRouter. Only the sentence leaves: no name, no code, no NIM, and `NLU_OFFLINE=1` stops it. Awaiting a written decision; see CLAUDE.md |
| 6 | Materially faster than manual, target 50 percent fewer staff hours | Measured against BASELINE_MANUAL at the end |

---

## 3. Platform requirements

Rules that apply to the whole system rather than one stage.

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| P-01 | The API is the only component that writes to the database. Bot and scripts go through it | M1 | Must | Code review finds no direct SQL outside the API layer |
| P-02 | All AI is local. No lecturer or student data reaches a cloud LLM API | All | Must | **Not met today.** `.env` holds an OpenRouter key. The narrower claim that still holds and is worth verifying per release: no name, code, or NIM is ever sent, only the lecturer's own sentence |
| P-03 | LLMs never decide or verify a schedule. Scheduling is CP-SAT, verification is plain code | All | Must | Architecture review; the independent checker runs on every solver output |
| P-04 | Nothing is committed on a human's behalf without confirmation. Admin approves before any lecturer is contacted; lecturers confirm their own slots | M2 | Must | Every write path has a confirmation step, verified by test |
| P-05 | Every state change is audited with actor, time, and detail | M1 | Must | `audit_log` rows exist for import, availability confirmation, approval, dispute, and export |
| P-06 | Model names live only in `.env`. Swapping models needs no code change | M1 | Must | Changing `OLLAMA_MODEL` alters behaviour with zero code edits |
| P-07 | Hermes skills contain routing and message shaping only, with the minimum toolset registered | M1 | Must | No business logic in `workflows/`; each skill registers only the tools it needs |

P-07 had measured backing that **no longer applies**. With 25 tools the LOCAL model at
64K context ignored a scheduling task and created a Hello World file. Re-measured 5 August
on the cloud model actually in use, with 26 tools: 49/49 correct. Now 27 tools, 51/52.

The rule that replaced it is stricter in a different direction, measured 10 August: a tool
description that is **long**, or that **names another tool**, degrades tools it has nothing
to do with. One long docstring cost two unrelated admin commands, 3 runs out of 3, and
cutting it to a third fixed both. See CLAUDE.md.

---

## 4. Stage 1: Data import

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| D-01 | Admin sends data to the bot as Google Sheet links or file attachments in Telegram | M1 | Must | A shared sheet link and an uploaded xlsx both import successfully |
| D-02 | The system imports students, supervisors, candidate examiners, lecturers with rank, rooms, and the date range | M1 | Must | All six data types land in the database with counts reported back |
| D-03 | Columns are read by header name, never by position | M1 | Must | The SEAL sheet, whose columns are shifted by one, imports correctly |
| D-04 | Input validation rejects unusable rows with a reason the admin can act on, and never silently drops anything | M1 | Must | The full validation table in SCHEDULING_RULES section 7 is implemented; rejected rows appear in a report |
| D-05 | Lecturers with no recorded academic rank are kept but flagged, and excluded from the Examiner 1 slot | M1 | Must | The 74 rank-less codes are reported to the admin, not guessed at |
| D-06 | Status text found in candidate columns is extracted to a student status field rather than read as a lecturer code | M1 | Must | The 36 `pengganti sidang` cells in CITI do not appear as examiners |
| D-07 | Import is repeatable. Re-importing the same period updates rather than duplicating | M1 | Should | Running an import twice leaves the same row counts |
| D-08 | Bot reports the import summary: counts per type, rejected rows with reasons, and warnings | M1 | Must | Admin sees the summary in Telegram without opening the database |

---

## 5. Stage 2: Availability collection

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| A-01 | Lecturers link once by pressing Start and sending their lecturer code | M1 | Must | One active link per lecturer and per Telegram account; relinking after revoke works |
| A-02 | The bot blasts an availability question to all linked lecturers for a given period | M2 | Must | Every linked lecturer receives it; sends are recorded in `blast` |
| A-03 | Lecturers reply in free text stating when they **cannot** attend, following the existing form convention | M2 | Must | Real phrasings such as "Senin sampai Kamis tidak bisa, Jumat pagi saja" parse correctly |
| A-04 | Parsing is rule-based first, LLM only on rule miss | M2 | Must | Logs show common patterns never call the model |
| A-05 | Parsed availability is echoed back for confirmation before it is stored | M2 | Must | Nothing is written until the lecturer confirms; original text is kept for tracing |
| A-06 | Lecturers may request to examine a specific student through the same reply | M2 | Should | The request is captured and reaches the solver as a preference |
| A-07 | Non-responders are reminded automatically on a configurable schedule | M2 | Must | Cron re-sends only to lecturers with no reply recorded |
| A-08 | Lecturers who never linked are listed for the admin to chase manually, with a draft message the admin can copy | M2 | Must | The list is retrievable by admin command; phone numbers come from the contact master |

A-08 exists because the platform makes it necessary. A Telegram bot cannot message a user first, so an unlinked lecturer is unreachable by design. Socialisation is a project dependency, not a feature.

---

## 6. Stage 3: Scheduling

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| S-01 | Schedules are built by CP-SAT, never by an LLM | M3 | Must | Architecture review; solver is a pure function |
| S-02 | All hard rules hold with zero violations: C10, C9, C2, C11, C3, C1, C4, and complete coverage | M3 | Must | Independent checker reports zero hard violations on the regression cases |
| S-03 | Soft rules are optimised: workload balance and historical pairing | M3 | Must | Workload spread reported; regression cases show improvement over a naive assignment |
| S-04 | Examiners are chosen only from the candidate list, falling back to historical pairing when the list is empty | M3 | Must | No examiner appears outside the candidate list; the fallback is exercised by a test case |
| S-05 | Reference load of 273 students solves in under 60 seconds on the dev laptop | M3 | Must | Currently 11.5 seconds, so there is headroom |
| S-06 | **CORRECTED 10 Aug.** The solver is NOT deterministic on its own: eight parallel workers return whichever optimum turns up first, and six runs on identical input produced three different schedules. What the requirement actually needs is schedule STABILITY, and that is achieved by hinting the previous schedule: measured 2 of 60 sittings surviving without the hint, 58 with. Dropping to one worker would give true determinism and takes 144 s against a 120 s limit, so it is not an option | M3 | Must | A re-solve after a small change leaves untouched sittings in place, verified in `penjadwalan` self-test |
| S-07 | Infeasibility is reported with a cause and a suggested remedy, never as a bare INFEASIBLE | M3 | Must | Removing a room until the instance is impossible produces a capacity explanation |
| S-08 | Solver output is re-verified by an independent checker before the admin sees it | M3 | Must | The checker runs in the pipeline, not just in tests |

---

## 7. Stage 4: Sheet write and approval

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| W-01 | The schedule is written into the admin's own Google Sheet, in her existing column layout | M4 | Must | Output matches the `publish-s1if` column order |
| W-02 | A workload distribution sheet is produced: supervising count, examining count, total per lecturer | M4 | Must | Matches the shape of the existing `Distribusi Dosen` sheet |
| W-03 | Only data cells are written. Formulas and conditional formatting are never touched | M4 | Must | The admin's clash-detection formulas still work after a write |
| W-04 | The bot notifies the admin when the schedule is ready for review | M4 | Must | Notification arrives with a summary and a link |
| W-05 | The admin can change the schedule by chat command | M4 | Must | Commands such as replacing an examiner for one student work and are audited |
| W-06 | The admin can edit the sheet directly, and edits are read back | M4 | Must | A manual edit is detected and reported rather than silently overwritten |
| W-07 | Nothing reaches lecturers before the admin approves | M4 | Must | Test proves no outbound message before approval |

W-06 is the one place where two sources of truth touch. The rule is that the database wins and manual sheet edits are treated as proposals for the admin to confirm. Silent overwrite in either direction is a defect.

---

## 8. Stage 5: Schedule blast and confirmation

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| B-01 | After approval, each lecturer receives their own schedule with Accept and Dispute buttons | M4 | Must | Every involved lecturer receives every entry that concerns them |
| B-02 | Responses are recorded per lecturer per entry, giving the admin a completion matrix | M4 | Must | Admin can ask who has not responded and get a usable answer |
| B-03 | Accept triggers a calendar invite to the lecturer's email | M5 | Must | The invite lands in the lecturer's calendar with correct time, room, and student |
| B-04 | Students receive their schedule confirmation | M5 | Must | **Answered 4 Aug (TANYA-11): no student notification in v1.** They learn it from SIPETA and their supervisor |
| B-05 | A lecturer with many entries is not spammed with one message per entry | M4 | Should | **Format settled (TANYA-10): one recap message per lecturer, buttons per sitting, five per page.** A summary message with per-entry buttons is the current proposal |

B-05 is a real usability question, not a detail. A lecturer with 8 defences receiving 8 separate messages will find the system annoying, and annoyed lecturers stop replying, which breaks stage 2.

---

## 9. Stage 6: Dispute

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| X-01 | A lecturer can dispute an entry, either by button or by chatting the bot directly | M5 | Must | Dispute recorded, entry marked, admin notified |
| X-01b | **On dispute the bot asks back for the reason and for when the lecturer can be rescheduled, before any re-solve happens** | M5 | Must | Every dispute produces a follow-up question; no re-solve runs on a dispute with no new information |
| X-01c | The lecturer's free-text reply is parsed into structured availability using the same parser as stage 2, echoed back, and confirmed before it is stored | M5 | Must | Reuses A-03 through A-05 scoped to one lecturer; nothing stored without confirmation |
| X-02 | The system searches for a replacement slot or replacement examiner, using the newly collected availability as a constraint | M5 | Must | Re-solve touches only the affected entries, keeping the rest stable, and respects the new availability |
| X-03 | Proposed changes go to the admin for approval before anyone is told | M5 | Must | No re-blast without approval |
| X-04 | Re-blast reaches only lecturers affected by the change | M5 | Must | Unaffected lecturers receive nothing |
| X-05 | Schedule versions are preserved so dispute history is auditable | M5 | Must | Previous versions retrievable per entry |
| X-06 | A student who does not attend triggers rescheduling, including a fresh availability request if needed | M5 | Should | Flow exists end to end |
| X-07 | Remaining dispute scenarios are handled per the admin's rules | M5 | Must | **Blocked on TANYA-13.** The scenario list is incomplete |
| X-08 | Availability learned during a dispute updates the lecturer's availability for the whole period, not just the disputed entry | M5 | Should | **ANSWERED 3 Aug and shipped.** An objection to a day closes that day for ALL of that lecturer's sittings, not only the one whose button was pressed (`dosen_bot._sidang_ikut_terdampak`). Without it the system could move a defence to another slot on a day the lecturer had just closed |

X-07 is currently the largest specification gap in this document. Several specific dispute cases were discussed at the offline meeting and not captured. Until they are collected, the dispute stage cannot be considered specified.

---

## 10. Stage 7: Export

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| E-01 | The final schedule exports in SIPETA format | M5 | Must | **ANSWERED 4 Aug.** `Template_Jadwal_Sidang.xlsx` received, eleven columns, and the export shipped 5 Aug. There is no SIPETA API and none is planned, so the export is forever a file |
| E-02 | Export includes every field SIPETA requires, with no manual retyping | M5 | Must | Admin can upload the file to SIPETA without editing it |
| E-03 | Export is repeatable and records when it was produced | M5 | Should | Re-export after a change produces a fresh consistent file |

---

## 11. Non-functional requirements

| ID | Category | Target | Verification |
|---|---|---|---|
| N-01 | Solver performance | 273 students in under 60 seconds | Timed regression run, currently 11.5 seconds |
| N-02 | Bot responsiveness | Replies in seconds, not minutes | Requires downsizing the Hermes model from 8B at 64K context, which does not fit 8 GB VRAM |
| N-03 | Parsing accuracy | At least 90 percent on common phrasings | Eval harness, measured on the reference machine |
| N-04 | Correctness | Zero hard rule violations, always | Independent checker on every solver output |
| N-05 | Privacy | No personal data leaves the machine except email and Sheets traffic | Egress review; data files stay gitignored |
| N-06 | Auditability | Every state change reconstructable | `audit_log` covers all write paths |
| N-07 | Portability | Runs from Docker Compose on a laptop or an Ubuntu server | Deployment exercise before M5 |
| N-08 | Degradation | If the LLM is unavailable, rule-based parsing still works and the system says so plainly | Integration test with Ollama stopped |

---

## 12. Conversation layer

Cross-stage, because either party can send anything at any time. These two sub-sections pull in opposite directions on purpose, and the reason is in 12.3.

### 12.1 Lecturer messages outside the flow

Message wording is in MESSAGE_CORPUS section 8.

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| K-01 | **The bot never states that an action happened unless a template was filled from real API data** | M4 | Must | No free-text generation path can emit a claim about system state. Verified by prompt-level test: an annoyed message must not produce "sudah saya ubah" when nothing changed |
| K-02 | A message that mixes complaint with a real intent is routed on the intent, not the complaint | M5 | Must | The reference case "ah ini jadwalnya jelek saya gabisa" enters the dispute flow, not the fallback |
| K-03 | The bot does not argue, justify the system, or push back, and always offers the admin as an alternative route | M4 | Must | Reviewed against MESSAGE_CORPUS section 8 wording; every off-script reply names the admin |
| K-04 | Complaints are forwarded to the admin with the lecturer's original wording | M5 | Should | Admin receives 5.8 with `pesan_asli` intact |
| K-05 | Complaint detection strategy is decided before M5 | M5 | Should | **Pending TANYA-19.** Treating every unmatched message as unclear is an acceptable first release |

K-01 is the one requirement in this document that protects against the model rather than the users. A model that calms an unhappy lecturer by inventing a completed reschedule produces a defence nobody attends, and the failure is invisible until the day itself.

### 12.2 Admin free conversation

> **Draft, and still largely unbuilt, but TANYA-20 has been partly answered.** Confirmed 4 Aug: five prodi admins will use the bot. What remains unsettled is how much they want to do by chat rather than in the sheet, which is what governs the scope below. Written down now so the design is not accidentally foreclosed, not because it is ready.

This is where the agent earns its place. G-01 through G-03 extend W-05, which already covers chat commands during review.

| ID | Requirement | Phase | Priority | Acceptance |
|---|---|---|---|---|
| G-01 | The admin can query state in free language and get an answer grounded in database reads | M4 | Should | "Who has not replied", "when is student X", "how many defences does lecturer Y have" all answer correctly |
| G-02 | **A chat command that changes the schedule runs through the solver and the checker, never a direct write** | M4 | Must | Moving one defence by chat produces a checked solution, and a command creating a clash is refused with the clash named |
| G-03 | An impossible request is answered with the conflicting constraint, not a bare refusal | M4 | Should | Refusal messages name which rule blocks the request |
| G-04 | Write commands are confirmed before they take effect | M4 | Must | **ANSWERED (TANYA-21):** per command. Every mutating tool defaults to doing nothing and shows a preview; the caller passes the flag on a second call |
| G-05 | Whether the bot reports proactively, for example deadline reminders to the admin | M5 | Could | **ANSWERED 4 Aug and shipped as `pantau.py`:** proactive reports are allowed, addressed to the ADMIN only. The module never messages a lecturer |

G-02 is the load-bearing one. "Move this defence to Wednesday session 2" sounds like an edit to a single row, but a manual move can create a lecturer or room clash the admin cannot see.

> **Refined 10 August 2026, and the refinement matters.** This used to say the move must be
> routed *through the solver*. That turned out to be the wrong instrument: re-solving the
> period to honour one student's request moves other people's sittings, and those people
> have already accepted theirs. What actually protects C9 and C10 is not the solver, it is
> **checking them**, so `pindah.pindah` and `pengganti.ganti` change one sitting in place
> and re-check the hard rules themselves, in code that mirrors the solver's and refuses
> with the reason.
>
> The requirement is therefore: **no path may write a sitting without checking the hard
> rules.** Routing through the solver is one way to satisfy it, not the requirement itself.

### 12.3 Why the two halves differ

12.1 constrains the model tightly and 12.2 lets it work. The dividing question is not model capability, it is **who discovers an error, and when**.

| | Lecturer conversation | Admin conversation |
|---|---|---|
| Who catches a mistake | Often nobody | The admin, immediately |
| When it surfaces | The day of the defence | The same minute |
| Recovery cost | A defence nobody attends | Retype the sentence |
| Review before it matters | None | Admin approves before any lecturer is contacted (W-07) |

Cheap, immediately visible errors are the right place to spend model latitude. Silent, expensive ones are not. This is the reasoning behind both K-01 and G-01, and it does not change if the model gets better.

---

## 13. Out of scope

Recorded explicitly so it does not creep back in.

| Not building | Why |
|---|---|
| Structural meeting scheduling | Not discussed at the 23 July meeting. Formerly judul 4. Needs explicit confirmation from Pak Rifki, since it affects two team members academically |
| Web dashboard | Replaced by the Google Sheet, which is where the admin already works |
| Per-lecturer calendar OAuth and calendar reading | The campus tenant blocks it, and availability now comes from Telegram |
| A student-facing application | Students are passive recipients |
| Topic-to-examiner matching by AI | KK heads already do this by hand; the system only matches schedules |

---

## 14. Requirements blocked on open questions

| Requirement | Blocked by | Question |
|---|---|---|
| ~~E-01, E-02~~ | ~~TANYA-2~~ | **Answered 4 Aug**, template received, export shipped 5 Aug |
| ~~A-07~~ | ~~TANYA-5~~ | **Answered 4 Aug:** three reminders, publish, midway, deadline. Shipped |
| ~~S-02 (C3 threshold)~~ | ~~TANYA-6~~ | **Answered 3 Aug:** Asisten Ahli |
| ~~B-05~~ | ~~TANYA-10~~ | **Answered twice.** Per-entry 31 Jul, then reversed 4 Aug back to one recap per lecturer, which ships |
| ~~B-04~~ | ~~TANYA-11~~ | **Answered 4 Aug:** students get no access and no notification in v1 |
| B-03 sequencing | TANYA-12 | Invite on accept, or after SIPETA export |
| ~~X-07~~ | ~~TANYA-13~~ | **Partly answered 4 Aug.** Two scenarios settled and C17 built; the full list is still incomplete |
| ~~D-05~~ | ~~TANYA-14~~ | **Answered 31 Jul:** the DATA DOSEN tab is the master |
| ~~D-05 conflicts~~ | ~~TANYA-15~~ | **Moot since 31 Jul:** only one source remains |
| ~~D-06~~ | ~~TANYA-16~~ | **Answered 4 Aug:** excluded, they do not defend |
| ~~D-02~~ | ~~TANYA-17~~ | **Answered 4 Aug:** the existing SK TA format is the one to import |
| ~~X-08~~ | ~~TANYA-18~~ | **Answered 3 Aug:** yes, the whole day for that lecturer. Shipped |
| K-05 | TANYA-19 | Rules, model, or nothing for complaint detection |
| ~~G-01, G-02 scope~~ | ~~TANYA-20~~ | **Partly answered:** five prodi admins confirmed. Chat scope still open |
| ~~G-04~~ | ~~TANYA-21~~ | **Answered:** per command. Every mutating tool previews first |
| ~~G-05~~ | ~~TANYA-22~~ | **Answered 4 Aug and shipped** as `pantau.py`, admin-only |

Status of all questions: `alur-jadwal.md` section 14.
