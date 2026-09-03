# SCHEDULING RULES

> Status: current as of DEVELOPMENT_PLAN **v4.0**. Derived from `alur-jadwal.md` section 6 (Indonesian, same folder), which is the human-facing source of truth.
>
> Audience: whoever builds the solver and whoever validates its output. This file is the complete rule specification, the solver input and output contract, and the list of rules that are still unclear.
>
> A working prototype exists at `hermes-test/solver_ortools.py`, roughly 90 lines, already implementing 8 hard rules and 1 soft rule with zero violations up to 273 students. Start from it rather than from scratch.

---

## 1. The scheduling problem, stated plainly

Given a set of students who must defend their thesis, a set of lecturers, a date range, four sessions per day, and a set of rooms, assign every student exactly one slot (date, session, room) and exactly two examiners, so that no hard rule is broken and the workload is spread as evenly as possible.

Four lecturers are involved in each defence: Supervisor 1, Supervisor 2 (optional), Examiner 1, and Examiner 2. All of them must be free at that slot. Supervisors are fixed by the input data; examiners are what the solver chooses.

**Scale from real data:** 273 schedulable students, 126 lecturers, 10 working days, 4 sessions, 25 rooms. The prototype solves this to OPTIMAL in 11.5 seconds.

---

## 2. Hard rules

A hard rule is never violated, not even by one entry, not even under admin override. If the input makes them impossible to satisfy together, the correct answer is INFEASIBLE with an explanation, not a schedule that bends a rule.

| ID | Rule | Precise meaning |
|---|---|---|
| **C10** | No lecturer clash | For any lecturer and any (date, session), at most one defence involves them, counting all four roles |
| **C9** | No room clash | For any (date, session, room), at most one defence |
| **C2** | Examiners come from the candidate list | Both examiners for a student must appear in that student's candidate list. See section 4 for the empty-list fallback |
| **C11** | A supervisor never examines their own student | Neither examiner may be that student's Pembimbing 1 or 2. Also, Examiner 1 and Examiner 2 must be different people |
| **C3** | Examiner 1 minimum academic rank | Examiner 1 must be at least Asisten Ahli. Ranking order: `NJAD` < `Asisten Ahli` < `Lektor` < `Lektor Kepala` < `Guru Besar` |
| **C1** | Respect stated unavailability | No lecturer is placed in a (date, session) they declared unavailable |
| **C4** | Supervisors attend | Supervisor 1 must attend. Supervisor 2 attends when present in the data. Both are subject to C10 and C1 |
| **C8-hard** | Everyone gets scheduled | Every schedulable student receives exactly one slot inside the date range |

> **Numbering collision, resolved 10 August 2026.** "C8-hard" here and "C8" in
> `alur-jadwal.md` are **not the same rule**. The authoritative document numbers C8 as
> *"beban 0 harus dicek"*: a report telling the admin which lecturers ended up with no
> load at all, and that is **not** in the solver. What the solver enforces, and what the
> code comment labels `# C8-hard`, is *every student gets exactly one slot*: a structural
> constraint `alur-jadwal.md` never numbered because nobody would think to state it.
>
> This matters when counting. Eleven of the eighteen **numbered** rules are in the CP-SAT
> model; the exactly-one-slot constraint is a twelfth constraint that carries no number.
> Where the two documents disagree, `alur-jadwal.md` wins.

### Added by the 3 and 4 August meetings (recorded 10 August 2026)

C12 to C18 did not exist when this section was written. Seven rules came out of two
meetings and none of them were added here, so this table was six weeks out of date on a
document whose whole job is to be the rule reference. The authoritative Indonesian text
is `alur-jadwal.md` section 9; this is the English summary.

| Rule | Statement | Where it lives |
|---|---|---|
| **C12** | Session times are fixed: 1 = 08.00-09.30, 2 = 10.00-11.30, 3 = **13.00-14.30**, 4 = 15.00-16.30 | `sesi` table, not solver code |
| **C13** | A Capstone defence occupies **two consecutive sessions** (1+2 or 3+4), holding the room and every panel member for both | Hard, in the solver: `_dipakai()` returns two slot indices |
| **C14** | `Skema` marks where a student's paperwork came from: SIPETA, a form (usually late), or HMS | **Not a scheduling input at all.** Passed through to the SIPETA export |
| **C15** | No further rules beyond these, confirmed by the admin 4 August |: |
| **C16** | A special request from a lecturer is **binding**, not best-effort | Hard, in the solver. An impossible request is named before the solve, and the admin can revoke one via `permintaan_dosen(tolak_nomor=…)` |
| **C17** | An unavailable examiner may name their own replacement | Outside the solver: `pengganti.ganti` swaps one seat in place and re-checks C11, C10, C1, C3 |
| **C18** | If the candidate list is empty and history finds nobody: change day or session first, then examiner, then ask the admin | Partly in the solver, partly `pengganti` |

**Eleven of the eighteen are in the CP-SAT model.** Nine hard (C1, C2, C3, C4, C9, C10,
C11, C13, C16), two soft in the objective (C6 pairing, C7 load). The other seven live in
the bot, the importer, or the data: a distinction worth keeping straight, because a
proposal that claims eighteen CP-SAT constraints will not survive being asked.

**One deliberate exception to "everything goes through the solver".** Two admin actions
change a stored sitting without re-solving: `pengganti.ganti` (swap one examiner, keep the
time) and `pindah.pindah` (move the time, keep the people). Both re-check the hard rules
themselves, in code that deliberately mirrors the solver's, because re-solving the whole
period to honour one person's request moves other people's sittings for no reason anyone
could explain to them. See section 6 and the modules' own docstrings.

Two notes that matter when encoding these.

**C3 depends on data we do not fully have.** 74 of 242 lecturer codes have no rank in any source file. The solver must not silently treat unknown rank as eligible or ineligible. Recommended behaviour: exclude unknown-rank lecturers from the Examiner 1 position, and report them to the admin as a data gap. See DATA_SOURCES. TANYA-14 was answered 31 July, the DATA DOSEN tab is the single master.

**C4's exact strength is softer in reality than in the test.** The meeting notes say "Pembimbing 2 tidak prioritas", meaning Supervisor 2 is not a priority. The TANYA-1 test deliberately treated both supervisors as mandatory, which makes the problem harder than reality, and the solver still finished in seconds. Whether P2 becomes a soft rule is a configuration flag, not a code change.

---

## 3. Soft rules

Soft rules shape the objective function. They are optimised, not enforced, and the solver must still return a valid schedule when it cannot satisfy them fully.

| ID | Rule | How to encode |
|---|---|---|
| **C7** | Balanced workload | Minimise the spread between the busiest and least busy lecturer, counting supervising plus examining together. The meeting was explicit: what matters is total load, not examining alone, and a lecturer who supervises many students should examine fewer |
| **C6** | Historical pairing | Prefer examiner pairs that have worked together before. Verified as computable: 651 historical defences yield 370 distinct pairs, 51 percent recurring at least twice (NIK+RFU 8 times, GMO+HHN 7 times, END+FAZ 6 times) |
| **C5** | Confirm busy supervisors early | A supervisor with many students but little declared availability gets confirmed by the bot before their students enter the plot. This is a workflow rule, handled before the solver runs, not inside it |
| **C8-soft** | Zero-load lecturers get checked | A lecturer with zero total load must be verified against their employment status, since they may be studying abroad or otherwise unavailable. Workflow rule, not a solver constraint |

C6 has a subtlety worth stating. Historical pairing cannot stand alone: the pair ALH+VRA appears 4 times in history, but ALH has rank `NJAD`, so that pair is only legal when VRA takes the Examiner 1 slot. **Always apply C3 on top of C6.**

---

## 4. Choosing examiners

This is the part most likely to be misunderstood, so it is spelled out.

**The system does not match examiners to topics.** The heads of each Kelompok Keahlian already did that, by hand, before the data reaches us. Their output is the candidate list per student. The solver's job is narrower and purely combinatorial: from that candidate list, pick two who are free at the same time, respect ranks, avoid the supervisors, and keep the workload even.

**Candidate list shape.** Up to 6 candidates per student, plus up to 2 additional candidates marked as coming from another KK. Cross-KK candidates conventionally fill the Examiner 2 slot. Never hardcode the column count; read by header name.

**When the candidate list is empty.** The KK head sometimes leaves it blank. The fallback agreed at the meeting is to draw candidates from historical plotting data: look at who has examined this supervisor's students before (C6). This is a frequency count over past defences, roughly 15 lines of code, run as preprocessing before the solver. It is not an LLM task.

**When the candidate list contains junk.** The CITI sheet uses candidate columns to record student status, with 36 cells reading `pengganti sidang` and others reading `sks kurang` or `Sudah sidang`. These are not lecturer codes. Validation extracts them into `mahasiswa.status_khusus` and, for now, marks those students as not schedulable. **Decided 4 August (TANYA-16):** they do not defend at all; they use a paper, HKI, or another product, so they are rejected at import WITH a reason, never silently dropped.

---

## 5. Time and slots

A slot is the triple (date, session, room).

| Session | Time |
|---|---|
| 1 | 08:00 to 09:30 |
| 2 | 10:00 to 11:30 |
| 3 | 13:00 to 14:30 |
| 4 | 15:00 to 16:30 |

Session 3 is contested. The meeting notes read "11 - 13 40" while the source spreadsheet consistently shows 13:00 to 14:30 across 195 real defences. TANYA-7 was answered 31 July in favour of the spreadsheet: session 3 is 13.00-14.30, meeting notes disregarded. Because sessions live in a database table, correcting this later is a data edit.

The solver works with session numbers, not clock times. Times only matter for display and for calendar invites.

**RPL/Capstone, RESOLVED 3 August (TANYA-8).** The notes say "khusus RPL dua sesi", which could mean an RPL defence occupies two sessions, or that RPL is restricted to two specific sessions. These have very different encodings. Tracked as TANYA-8. The answer: TA Capstone occupies TWO consecutive sessions (1+2 or 3+4), holding the room and the whole panel for both. Implemented in the solver AND in the independent checker; see C13.

**Scheme has no scheduling effect.** Reguler, Terjadwal, and Terjadwal Khusus differ in paperwork, not in scheduling. Carry the value through to the output because SIPETA wants it, but do not branch on it.

---

## 6. Solver contract

The solver is a pure function: same input plus same seed produces the same output. No database access, no network calls, no state between runs.

### Input

```json
{
  "periode": {"tanggal", ["2026-08-03", "2026-08-04"], "sesi": [1, 2, 3, 4]},
  "ruang": ["TULT 0501", "TULT 0502"],
  "dosen": {
    "ABK": {"jfa", "Lektor", "tidak_bisa": [["2026-08-03", 1], ["2026-08-04", null]]},
    "ZKP": {"jfa", null, "tidak_bisa": []}
  },
  "mahasiswa": [
    {
      "nim": "1301213039",
      "pemb": ["ADE"],
      "calon_penguji": ["HUI", "DWF", "BMG", "DRI"],
      "prodi": "S1 Informatika"
    }
  ],
  "konfigurasi": {
    "min_jfa_penguji1": "Asisten Ahli",
    "pemb2_wajib_hadir": true,
    "bobot_pemerataan": 1.0,
    "bobot_pasangan_historis": 0.3,
    "seed": 42,
    "batas_detik": 60
  }
}
```

`tidak_bisa` entries use `null` for the session to mean the whole day. `jfa` may be `null`, meaning unknown, which excludes that lecturer from the Examiner 1 slot.

### Output, success

```json
{
  "status": "OPTIMAL",
  "detik": 11.5,
  "jadwal": [
    {
      "nim": "1301213039",
      "tanggal": "2026-08-03",
      "sesi": 1,
      "ruang": "TULT 0501",
      "penguji1": "HUI",
      "penguji2": "DWF"
    }
  ],
  "beban": {"HUI", {"membimbing": 3, "menguji": 5, "total": 8}},
  "sebaran_beban": {"min", 1, "max": 12, "selisih": 11}
}
```

### Output, infeasible

```json
{
  "status": "INFEASIBLE",
  "detik": 0.6,
  "penyebab": [
    {
      "jenis": "kapasitas",
      "pesan": "273 students need slots but only 250 (date, session, room) combinations exist",
      "saran": "add days or rooms"
    }
  ]
}
```

A bare INFEASIBLE is not acceptable output. During testing, one malformed row made the entire instance unsolvable and the solver reported INFEASIBLE in 0.6 seconds without indicating which row, which is useless to an admin. Narrowing the cause is part of the solver's job, not an optional extra.

Suggested narrowing strategy: run cheap capacity checks first (slots versus students, candidate availability per student), then relax constraint groups one at a time to find which group is responsible.

---

## 7. Validation before the solver

The solver assumes clean input. Validation runs first and rejects rows with an explanation the admin can act on. Every rejection is reported, never silently dropped.

| Check | Action on failure |
|---|---|
| Supervisor 1 and 2 are the same person | Reject the row. This single condition makes the entire instance infeasible. Real example: NIM 1301229003 |
| Supervisor missing | Reject the row |
| Lecturer code not in master data | Reject the row and list the unknown codes. This affected 64 rows in the test data |
| Fewer than 2 usable candidates after removing supervisors | Reject the row, suggest the historical fallback |
| No candidate with rank at least Asisten Ahli | Reject the row, since C3 cannot be satisfied |
| Candidate cell contains status text | Move the value to `status_khusus`, do not treat it as a lecturer code |
| Room list contains duplicates | Deduplicate silently, the source sheet genuinely has 26 rows and 25 rooms |
| Lecturer has no rank recorded | Keep the row, but exclude that lecturer from Examiner 1 and warn the admin |

For reference, on the real dataset 273 of 344 student rows passed validation. The dominant cause of rejection was unknown lecturer codes, which traces back to the incomplete rank master documented in DATA_SOURCES.

---

## 8. Independent verification

The solver's own claim that a schedule is valid does not count. A separate checker re-verifies the output against every hard rule.

This already exists as `hermes-test/cek_jadwal.py`, plain Python, no LLM, and it was itself tested with 15 injected violations plus one clean schedule to confirm it does not raise false alarms. Keep it in the pipeline permanently, not just during testing, because it is the cheapest possible guard against a solver bug reaching an admin.

The checker reports per rule: lecturer clashes, room clashes, examiners outside the candidate list, supervisors examining their own students, Examiner 1 rank violations, unavailability violations, unscheduled students, invented values, invalid rows, and the workload spread.

---

## 9. Why a solver and not an LLM

Recorded here so the question does not resurface after everyone forgets the measurement.

Scheduling needs three things a token-by-token generator does not have: backtracking to undo a choice when it hits a dead end, constraint propagation so that fixing one lecturer into one slot automatically eliminates conflicting options, and complete memory of every decision made so far. CP-SAT has all three by construction.

The measured consequence, from TANYA-1: Hermes scheduled 1 student correctly out of 120 while CP-SAT scheduled 120 out of 120 in 2 seconds. Model size was not the issue, since the 4B model beat the 8B model on 2 of 3 cases. The decisive finding was that repair loops never converged, given the exact list of violations, no configuration improved to zero, and one got progressively worse.

One result is worth remembering for its own sake. Rule C3, checkable one row at a time, had **zero violations across every model and configuration tested**. Rules requiring a whole-schedule view collapsed. That line is where LLM usefulness ends in this system.

---

## 10. Open questions affecting these rules

| ID | Question | Effect if answered differently |
|---|---|---|
| ~~TANYA-6~~ | ~~Is Examiner 1's minimum rank Asisten Ahli or Lektor? Notes say "minimal AA lektor", which is ambiguous~~ | **Answered 3 Aug: Asisten Ahli.** The notes' "minimal AA lektor" was disregarded |
| ~~TANYA-7~~ | ~~Session 3 timing: 11:00 to 13:40 per the notes, or 13:00 to 14:30 per the file~~ | **Answered 31 Jul: 13.00-14.30**, following the source file |
| ~~TANYA-8~~ | ~~"Khusus RPL dua sesi": does an RPL defence take two sessions, or is RPL limited to two specific sessions?~~ | **Answered 3 Aug:** it is TA Capstone, not RPL, and it takes two consecutive sessions. Shipped |
| TANYA-9 | ~~Rules mentioned at the meeting but not captured~~ | **Partly answered 4 Aug:** asked, and three rules surfaced, they became C16, C17, C18. Left open for the next round |
| ~~TANYA-14~~ | ~~Complete lecturer master with rank for all 242 codes~~ | **Answered 31 Jul:** the DATA DOSEN tab is the master; no separate file is coming |
| ~~TANYA-15~~ | ~~Which of the two conflicting rank sources is authoritative~~ | **Moot since 31 Jul:** only one source remains |
| ~~TANYA-16~~ | ~~Are students marked `pengganti sidang` scheduled or excluded~~ | **Answered 4 Aug: excluded.** They do not defend |

Full list and status: `alur-jadwal.md` section 14.
