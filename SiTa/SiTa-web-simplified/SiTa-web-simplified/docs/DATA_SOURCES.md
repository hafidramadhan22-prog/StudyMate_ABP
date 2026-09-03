# DATA SOURCES

> Status: current as of DEVELOPMENT_PLAN **v4.0**. Replaces `RAG_CORPUS_SOURCES.md`, archived in `docs/archive/v3-pra-pivot/`.
>
> Every number here was verified by reading the actual files, not inferred. Verification scripts live in `hermes-test/`, mainly `cek_master_dosen.py`, `cek_isi_kolom_calon.py`, and `pasangan_penguji.py`. The raw findings are in `hermes-test/CATATAN-DATA.md`.
>
> **The data files themselves are never committed.** They contain lecturer phone numbers and student names. They are gitignored and shared out of band. This file describes them so the code can be written without needing them open.

---

## 1. Why this file exists

The scheduling logic is only as good as the data feeding it. During the TANYA-1 test we discovered that a third of the lecturer codes in active use have no recorded academic rank anywhere, which makes one of the hard rules unevaluable for them. That is not a tidiness problem, it is a blocker, and it was invisible until someone tried to compute with the data.

This file records what each file contains, which one wins when they disagree, and which problems must be fixed before the system can run correctly.

---

## 2. Files and what they hold

| File | Contains | Role in the system |
|---|---|---|
| `Dosen FIF 2025.xlsx` | 183 lecturers: full name with titles, `KODE`, Tel-U email, primary and alternate phone | **The contact master.** Email is needed for calendar invites, phone for chasing lecturers who never linked Telegram |
| `2526-1_Proses Penjadwalan Sidang.xlsx` | Multiple sheets, see section 3 | The richest file. Output format, rooms, workload example, historical pairings, and the most complete rank data |
| `Data Plotting Calon Dosen Penguji Mahasiswa TA Ganjil 2425.xlsx` | Per-KK sheets (CITI, DSIS, SEAL) with students and candidate examiners, plus a `Data Dosen` sheet with ranks | Previous semester's plotting. Used as the historical fallback for candidate examiners, and as a test dataset |
| `Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx` | Microsoft Forms export, 894 rows | Shows what the manual availability collection asked for. The template for what our Telegram blast must capture |
| `Data Sipprop.xlsx` | 112 lecturers with topics per KK | Legacy. Superseded for lecturer master purposes. Only 10 of 112 rows contain an email |
| SIPETA export format | **Received 4 Aug**, `Template_Jadwal_Sidang.xlsx`, 11 columns | Final export target. Tracked as TANYA-2 |
| Official rank and employment status files | **Answered 31 Jul (TANYA-14):** the DATA DOSEN tab is the master; no separate file is coming | Tracked as TANYA-14 |

---

## 3. Sheets that matter inside `2526-1_Proses Penjadwalan Sidang.xlsx`

| Sheet | Contents | Used for |
|---|---|---|
| `publish-s1if` | 197 rows of a real finished schedule | **The output column format.** NIM, Nama, Judul, Pembimbing 1, Pembimbing 2, Penguji 1, Penguji 2, Tanggal Sidang, Waktu Sidang, Ruang Sidang, Skema |
| `PENGUJI 2526-1` | Current-semester SKTA with `Calon Penguji 1` through `6` plus two cross-KK columns | Candidate examiner input. TANYA-17 answered 4 Aug: the existing SK TA format is the one to import from |
| `Ruangan` | 26 rows, 25 distinct rooms | Room master. `TULT 1701` appears twice, deduplicate on import |
| `Distribusi Dosen` | Columns `Pemb`, `Penguji`, `Total` per lecturer | The workload sheet the admin expects us to produce. Real example: AJG has 10 supervising, 1 examining, 11 total |
| `Dosen FIF25725` | 161 lecturers with `Prodi` and `JFA` | **The most complete rank source we have.** Still missing 74 codes that appear elsewhere |
| `Plotting Ruangan`, `Plotting Ruangan NEW` | Historical schedules, 231 and 225 defences | Historical examiner pairings, combined with `publish-s1if` gives 651 defences |

---

## 4. Which source wins

When two files disagree, this is the order of authority. It is a working decision, not a confirmed one, and TANYA-15 became moot on 31 Jul: only one source remains.

| Data | Authoritative source | Reason |
|---|---|---|
| Lecturer email and phone | `Dosen FIF 2025.xlsx` | Only file with contact details |
| Lecturer academic rank (JFA) | `Dosen FIF25725` sheet | 161 codes with rank versus 71 in `Data Dosen` |
| Rooms | `Ruangan` sheet | Only room list, deduplicated |
| Students and candidate examiners | `PENGUJI 2526-1` for the live period | Current semester. Pending TANYA-17 |
| Historical pairings | All three plotting sheets combined | 651 defences gives a usable frequency signal |
| Output format | `publish-s1if` | It is literally what the admin publishes |
| Session times | `sesi` table seeded from `publish-s1if` | 195 real rows agree; the meeting notes disagreed for session 3; settled 31 Jul in favour of this file, 13.00-14.30 |

---

## 5. Data problems that block correct operation

Ordered by severity. The first three prevent the system from working correctly, not just neatly.

### 5.1 Rank master is incomplete: 74 of 242 lecturer codes have no rank anywhere

Combining every source gives 242 distinct lecturer codes. Only 168 have a recorded academic rank.

| Source | Codes | Has rank |
|---|---|---|
| `Dosen ALL KK` | 193 | no |
| `Sheet3` | 184 | no |
| `Dosen FIF 2025.xlsx` | 183 | no |
| `Dosen FIF25725` | 161 | yes |
| `Data Dosen` | 71 | yes |
| **Combined** | **242** | **168 only** |

This is not limited to obscure lecturers. `SYJ`, `ZKP`, `DEC`, `OGO`, and `ENY` are all actively used as supervisors and candidate examiners in the CITI plotting, appear in the code lists, and have no rank recorded in any file.

**Consequence:** rule C3 (Examiner 1 must be at least Asisten Ahli) cannot be evaluated for 74 lecturers. In the TANYA-1 test this caused 64 student rows to be dropped.

**Interim behaviour:** treat unknown rank as ineligible for the Examiner 1 slot, keep the lecturer eligible for Examiner 2, and report the gap to the admin. Never guess a rank.

**Fix:** one lecturer master containing all 242 codes with ranks. **Answered 31 Jul (TANYA-14):** no separate master is coming; the DATA DOSEN tab is it, and the gap is permanent until SDM supplies data (TANYA-40, in progress).

### 5.2 Two rank sources conflict for 9 lecturers

| Lecturer | `Dosen FIF25725` | `Data Dosen` |
|---|---|---|
| FFT, EDF | `NJAD` | `Lektor` |
| NKN, ACK, FVE | `Asisten Ahli` | `Lektor` |
| DAY, UNW, WRH, YLS | `Lektor` | `Lektor Kepala` |

FFT and EDF matter most: one source makes them ineligible as Examiner 1, the other makes them eligible. Tracked as TANYA-15.

### 5.3 Candidate examiner columns contain student status text

In the CITI sheet, the `Calon Penguji` columns are partly used as a notes field.

| Cell content | Count |
|---|---|
| `pengganti sidang` or `PENGGANTI SIDANG` | 36 |
| `sks kurang` | 1 |
| `Sudah sidang` | 1 |
| `-` | 1 |

Any naive parser reads `pengganti sidang` as a lecturer code. This is a CITI habit rather than a general problem: DSIS has 1 bad cell out of 171 rows, SEAL has none.

**Handling:** validation moves these values into `mahasiswa.status_khusus`. Answered 4 Aug (TANYA-16): such students do not defend at all and are rejected at import.

### 5.4 One row makes the whole instance unsolvable

Student NIM `1301229003` has the same person listed as both Pembimbing 1 and Pembimbing 2. That asks one human to attend the same defence twice, which is impossible, and the solver correctly returns INFEASIBLE in 0.6 seconds without saying which row caused it.

**Handling:** validation rejects this row before the solver runs. This is exactly why input validation is a hard requirement and not a polish item.

### 5.5 SEAL sheet columns are shifted

SEAL has an extra column, `Topik TA Capstone/Wrap Entre`, before `Judul Tugas Akhir`. So `Pemb 1` sits in column I rather than column H as in CITI and DSIS.

**Handling:** read every column by header name, never by position. This applies to all sheets, permanently.

### 5.6 Smaller corrections

- Rooms: 26 rows, 25 distinct. `TULT 1701` is duplicated.
- The lowest rank value in the files is `NJAD`. Our earlier documents wrote `NJFA`, which matches nothing.
- Candidate examiner columns go up to 6, plus 2 cross-KK columns. Earlier documents said 1 to 5.
- `publish-s1if` has 197 filled rows, not 195 as previously written.

---

## 6. Historical pairing data

The fallback rule for empty candidate lists relies on history, and there is enough of it.

| Source sheet | Defences with a complete examiner pair |
|---|---|
| `publish-s1if` | 195 |
| `Plotting Ruangan NEW` | 225 |
| `Plotting Ruangan` | 231 |
| **Total** | **651 defences, 370 distinct pairs, 152 lecturers** |

51 percent of pairs recur at least twice. The strongest: NIK+RFU 8 times, GMO+HHN 7 times, END+FAZ 6 times. That is a usable signal for suggesting examiners when the KK head leaves the candidate list blank.

One caution: pair ALH+VRA appears 4 times, but ALH has rank `NJAD`. The pair is only legal with VRA as Examiner 1. Historical pairing must always be filtered through rule C3.

---

## 7. Availability form: what the manual process collected

`Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx` is the Microsoft Forms export from the manual process, 894 responses. It tells us what our Telegram blast must capture.

Fields that matter: lecturer code, KK, and two free-text fields where lecturers state **when they cannot attend** and optionally **which student they want to examine**.

Two design implications:

**Lecturers state unavailability, not availability.** A real answer reads "Senin-Kamis: all day. Jumat, ...". Our parser and our blast wording must follow this convention, because it is what lecturers are used to.

**Examiner requests arrive through the same channel.** Lecturers sometimes ask to examine a particular student because the topic suits them. The meeting confirmed this stays in the availability blast rather than becoming a separate flow.

---

## 8. Test dataset

For reproducible testing, `hermes-test/build_cases.py` builds three cases from the real files. Only synthetic unavailability is generated, using a fixed seed, at 30 percent of lecturers with 1 to 3 blocked days each. No student or lecturer data is invented.

| Case | Students | Lecturers | Days | Rooms | Slots |
|---|---|---|---|---|---|
| A | 10 | 9 | 3 | 3 | 36 |
| B | 40 | 31 | 5 | 6 | 120 |
| C | 120 | 65 | 10 | 25 | 1000 |

Of 344 student rows across the three KK sheets, 273 pass validation. Rejections: 64 rows using lecturer codes absent from the master (the section 5.1 problem), 6 with a missing supervisor, 1 with no sufficiently ranked candidate.

Keep these cases as regression tests. Any change to the solver or the rules should be checked against them before it lands.

---

## 9. Privacy and handling

These files contain lecturer phone numbers, personal emails, and student names with thesis titles.

- Never commit them. `*.xlsx` is gitignored and stays that way.
- Never send them to a cloud LLM. All processing is local, per principle 1.
- Database dumps inherit the same rules and are also gitignored.
- When sharing a sample for testing, strip contact details first.
