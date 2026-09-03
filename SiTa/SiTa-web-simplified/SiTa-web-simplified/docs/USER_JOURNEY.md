# USER JOURNEY

> Status: current as of DEVELOPMENT_PLAN **v4.0**. The previous version described a different product and is archived in `docs/archive/v3-pra-pivot/USER_JOURNEY.md`.
>
> Source of truth: `alur-jadwal.md` (Indonesian, same folder).
>
> Purpose: what each person actually experiences, step by step, with the requirement IDs behind each step. Message wording lives in MESSAGE_CORPUS, rules live in SCHEDULING_RULES.

---

## 1. Admin: running a full sidang period

The admin is the primary user, and this is the journey the whole system exists to serve. Today it takes about a week of scheduling plus three days of validation.

```mermaid
journey
  title Admin, one sidang period
  section Preparation
    Send sheet link and data to bot: 4, Admin
    Read import summary, fix rejected rows: 3, Admin
  section Collection
    Ask bot to blast availability: 5, Admin
    Watch who has replied, chase the unlinked: 3, Admin
  section Scheduling
    Ask bot to schedule: 5, Admin
    Review schedule and workload in the sheet: 4, Admin
    Edit by chat or in the sheet: 4, Admin
    Approve: 5, Admin
  section Confirmation
    Watch Accept and Dispute come in: 4, Admin
    Approve replacements for disputes: 3, Admin
  section Close
    Export SIPETA: 5, Admin
```

### Step by step

**1. Send the data.** The admin opens Telegram and sends the bot her Google Sheet link plus any supporting files, and states the date range. She does not fill in a form or open a new application. (D-01, D-02)

**2. Read the summary.** The bot replies with what it understood: how many students, lecturers, rooms, which rows were rejected and why. Rejected rows are the important part. If a student has the same person as both supervisors, or uses a lecturer code that is not in the master, she needs to know now rather than after scheduling fails. (D-04, D-08)

**3. Trigger the blast.** She tells the bot to ask lecturers for availability. She does not send any messages herself. (A-02)

**4. Watch responses arrive.** She can ask the bot who has not replied. Two groups appear: lecturers who are linked but silent, whom the bot will remind automatically, and lecturers who never linked at all, whom only she can reach. For the second group the bot gives her a list with phone numbers and a draft message to copy. (A-07, A-08)

**5. Ask for the schedule.** When enough responses are in, she tells the bot to schedule. Within a minute the schedule appears in her own sheet, in her own column layout, with a workload distribution sheet beside it. Her existing clash-detection formulas still work because the bot wrote only data cells. (S-01, W-01, W-02, W-03)

**6. Review and adjust.** She reads the schedule the way she always has, in the sheet. If something is wrong she can either tell the bot ("swap examiner 2 for this student") or edit the sheet directly. Direct edits are read back and confirmed rather than silently overwritten. (W-05, W-06)

**7. Approve.** Nothing has reached a single lecturer until this moment. (W-07, P-04)

**8. Watch confirmations.** Lecturers Accept or Dispute. She can ask the bot for the completion matrix at any time. (B-02)

**9. Handle disputes.** When a lecturer disputes, the system proposes a replacement and asks her to approve it. Only affected lecturers are told about the change. (X-02, X-03, X-04)

**10. Export.** When everything is settled, she exports in SIPETA format and uploads it, with no retyping. (E-01, E-02)

### What changed for her

She still works in her spreadsheet, still approves everything, still decides. What disappears is the manual labour: sending forms one by one, chasing non-responders, checking four lecturers' calendars per defence by hand, and retyping the result. That manual checking is where the week goes.

---

## 2. Lecturer: first contact and linking

This journey exists because of a platform constraint. A Telegram bot cannot message someone who has never contacted it. Everything downstream depends on this step succeeding.

1. The lecturer hears about the bot, through socialisation from the prodi, an announcement, or the admin's own message.
2. They open the bot and press Start.
3. The bot asks for their lecturer code and explains why in one sentence.
4. They send their code, for example `ABK`.
5. The bot confirms the identity it matched, showing the full name, and asks them to confirm. Identity is never inferred from a Telegram display name.
6. Linked. From now on the bot can reach them.

(A-01)

### The lecturer who never links

This is not an edge case, it is an expected outcome for part of the faculty, and the system is designed around it rather than pretending it away.

Such a lecturer is invisible to the bot. They receive no availability question, no reminder, no schedule, and no invite. The system's response is to surface them to the admin with contact details and a ready-made message, so the admin can reach them by WhatsApp or email as she does today.

The practical consequence for the project: **socialisation is a dependency, not a nice-to-have.** A launch plan without it produces a system that works perfectly for the lecturers who need it least.

---

## 3. Lecturer: stating availability

1. The bot asks when they **cannot** attend during the period, and mentions they may also request to examine a particular student. Asking for unavailability rather than availability follows the existing manual form, which is what lecturers are used to.
2. The lecturer replies in ordinary language, for example "Senin sampai Kamis saya tidak bisa, Jumat cuma pagi".
3. The system parses it, rules first and the model only when the rules miss.
4. The bot echoes back what it understood as a plain list of dates and sessions, and asks for confirmation.
5. On confirmation the availability is stored, along with the original sentence so a wrong parse can be traced later.
6. If they do not reply, reminders arrive on a schedule until they do.

(A-03, A-04, A-05, A-06, A-07)

The echo step matters more than it looks. Parsing free text is the one place an LLM touches this system, and a wrong parse silently corrupts the schedule. Confirmation converts a probabilistic step into a human-checked one.

---

## 4. Lecturer: receiving and confirming a schedule

1. After the admin approves, the bot sends the lecturer their defences: student, date, session, time, room, and their role.
2. Each entry carries Accept and Dispute buttons.
3. **Accept** produces a calendar invite by email, which lands in their own calendar with no permission granted to us and no account connected.
4. **Dispute**, optionally with a reason, sends the entry back for a replacement search. The lecturer is told when the outcome is settled.

(B-01, B-03, X-01)

A lecturer with many defences should not receive one message per defence. The current proposal is a single summary with per-entry buttons plus an accept-all option, but the format was settled twice: per-sitting on 31 July, then reversed back to one recap message per lecturer on 4 August, which is what ships (TANYA-10, B-05).

---

## 5. Dispute, end to end

```mermaid
stateDiagram-v2
    [*] --> DIBLAST: admin approved, lecturers notified
    DIBLAST --> DITERIMA: all involved lecturers accept
    DIBLAST --> TANYA_KENDALA: a lecturer disputes, by button or by chat
    TANYA_KENDALA --> TUNGGU_JAWABAN: bot asks why and when they can
    TUNGGU_JAWABAN --> KONFIRMASI: lecturer replies, bot parses it
    KONFIRMASI --> TUNGGU_JAWABAN: lecturer says the parse is wrong
    KONFIRMASI --> DICARIKAN: lecturer confirms, new availability stored
    DICARIKAN --> MENUNGGU_APPROVAL: replacement found
    DICARIKAN --> BUNTU: no replacement satisfies the constraints
    BUNTU --> MENUNGGU_APPROVAL: admin decides manually
    MENUNGGU_APPROVAL --> DIBLAST: admin approves, re-blast to affected only
    DITERIMA --> FINAL: period closed
    FINAL --> [*]: SIPETA export
```

### The conversation in the middle

The three states between the dispute and the re-solve are the part that makes rescheduling work. A dispute on its own only tells the system that the current slot is wrong; it says nothing about which slot would be right. Re-solving on that alone is guessing, and a guess is likely to be rejected again.

So the bot asks back before it re-solves:

1. The lecturer presses **Ada kendala** on one of their defences, or simply chats the bot asking to be rescheduled.
2. The bot asks two things in one message: what the problem is, and when they could do it instead.
3. The lecturer answers in ordinary language, for example "Saya ada rapat di jam itu. Bisa hari Rabu atau Kamis, jangan sesi pertama."
4. The bot parses it with **the same parser used in stage 3**, echoes back what it understood, and waits for confirmation. Nothing is stored until the lecturer confirms.
5. Only then does the solver run again, now with a real constraint instead of a blank.

The useful way to see this: **a dispute reply is a small availability collection, scoped to one lecturer.** It is not new machinery, it is the stage 3 flow reused.

One consequence, **confirmed 3 August by Bu Mita and shipped** (TANYA-18): if a lecturer says "Rabu saya tidak bisa", that most likely applies to every defence they have on a Wednesday, not just the disputed one. Otherwise the system can move the defence to a different Wednesday slot, on the very day the lecturer just ruled out.

The rule that keeps this from becoming chaos: **a change never reaches lecturers without the admin approving it, and only lecturers affected by the change are told.** Re-blasting everyone on every dispute would train people to ignore the bot.

The known case from the meeting is a student who does not attend, which forces rescheduling and may require a fresh availability request for the lecturers involved (X-06).

**This journey is incomplete.** Several specific dispute scenarios were discussed at the offline meeting and not captured. Until they are collected, this section is a sketch rather than a specification. See TANYA-13, which is the highest-value open question in the project.

---

## 6. Student

Students receive their schedule confirmation and nothing else. They have no account, no bot interaction, and no access to the system. **Decided 4 August (TANYA-11): students get no access and no notification in version 1.** They learn their schedule from SIPETA and from their supervisor.

---

## 7. Where each journey can break

Written down because these are the failure modes worth designing against, not hypothetical risks.

| Failure | Effect | Mitigation |
|---|---|---|
| Lecturers never link | Bot cannot reach them at all | Unlinked list plus draft messages for the admin; socialisation before launch |
| Lecturers ignore the availability blast | Scheduling starts with incomplete data | Automatic reminders; admin can see exactly who is missing |
| A wrong parse is confirmed by a distracted lecturer | Schedule built on wrong availability | Original message stored; admin can correct and re-solve |
| Admin edits the sheet while the bot writes | Two versions of the truth | Reconciliation reports the difference instead of overwriting |
| Solver returns infeasible | Admin is stuck with no next step | Infeasibility must name a cause and suggest a remedy (S-07) |
| Bot replies slowly | Lecturers stop engaging | Model must be downsized from the current 8B at 64K context (N-02) |
| Too many messages per lecturer | People mute the bot | Summary format instead of one message per entry (B-05) |
| A lecturer complains instead of using the buttons | The dispute is thrown away as an unrecognised message | Route on the intent inside the complaint, not on its tone (K-02) |
| The bot soothes an unhappy lecturer by claiming it fixed the schedule | Nobody attends the defence, and it is invisible until the day | Only templates filled from API data may assert system state (K-01) |


---

## Things users ask that this document did not answer

Added 10 August. All of it had been in the code for a while.

**The lecturer verification code.** Valid for **15 minutes**. After **5 wrong attempts**
the account locks. A new code is only issued **90 seconds** after the last one. A lecturer
whose email is missing from the database receives their code through the admin, and the
bot says so plainly rather than going quiet.

**`final` means the file was produced, not that SIPETA has it.** There is no SIPETA API
and none is planned, so uploading stays the admin's job and only she knows it is done.
Every guard around `final` protects that narrow meaning.

**`lepas_final`** is the only way to overwrite a schedule whose file has already been
exported. Tools refuse to touch a `final` sitting by default; the flag lifts the refusal,
and the export has to be redone afterwards.

**When the admin sets an objection aside**, the sitting returns to *awaiting an answer*,
**not** accepted. An admin dismissing an objection is not the lecturer agreeing, so the
lecturer still has to answer, and they are told, with the admin's reason.

**A replacement the lecturer names is usually NOT on the KK candidate list.** That is not
a defect, it is what "minta tolong ke" means. The bot reports it to the admin as a
deviation to be aware of rather than refusing it.

**A student who withdraws:** their lecturers are notified by default, suppressing that
takes a deliberate flag, and the freed slot is deliberately left empty so nobody else's
sitting shifts.

**Admin reminders never reach a lecturer.** `pantau.py` only assembles what can be acted
on today, with a three-day threshold before a deadline.
