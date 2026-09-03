# BASELINE_MANUAL.md, measurement of the manual scheduling process (FR-J4-09)

> The comparison basis for **success criterion 6** ("structured scheduling saves at least
> 50 percent of the staff hours the manual process takes").
> Measured BEFORE the system changed anyone's habits. Source: interview with
> **Bu Hasmita (Mita)**, the prodi staff member who does the manual scheduling,
> **21 July 2026** (transcript kept). This closes FR-J4-09, the M3 exit gate.

## 1. The numbers, which are what M6 compares against

| Metric | Manual value (baseline) | Note |
|---|---|---|
| **Scheduling time** (one sidang period) | **~1 week (maximum)** | The scheduling itself only, validation not included |
| **Document validation** (before scheduling) | **~3 working days** | A separate phase that precedes scheduling |
| **Staff count** | **1 person** (scheduling) | Two people this semester, but one of them is validating |
| **Nature of the hours** | Part-time (~half a day per day) | Prodi staff do not only handle final projects |
| **Volume** | **~100 students** (S1 IF per period) | Can be 100 to 200; all FIF programmes together is larger |
| **Clash or rework frequency** | **Rare, close to none** | Already prevented by hand, see section 3 |

**Total manual person-hours, to be recalculated by J4:**
[TO FILL, for example 1 week x ~4 hours/day x 5 days x 1 person is about 20 person-hours
for scheduling, plus 3 days of validation.]
This is the figure the system has to beat by at least 50 percent at M6.

## 2. The manual process, step by step

1. Students register for their defence in **iGracias** and **SiPETA** (the faculty app), and staff take the data from SiPETA.
2. Staff compile the **student list with topic and supervisors 1 and 2**, then send it to **the head of each KK** (CITI, DSIS, SEAL).
3. Each KK head returns **1 to 5 recommended examiners per student** (the "PENGUJI" Excel, columns P and K, and it may cross KK).
4. Lecturers fill in an **availability form** stating the dates they CANNOT attend, and may also **request to examine a particular student**.
5. Staff **check by hand** the schedules of the 4 lecturers in each defence (P1, P2, PENG1, PENG2), looking for a date and session with no clash, and balance the load.
6. The Excel has a **clash detection formula** as the final check.
7. Structural meetings (rapim, every Wednesday) block time, so lecturers with structural roles must not be scheduled on Wednesdays.

## 3. It is slow because it is manual, not because it goes wrong

Clashes are **rare**, because the availability form and the Excel formula already prevent
them. What consumes the time is checking each lecturer's schedule one at a time, and
chasing the lecturers who forgot or missed the availability form.

**So the value of our system is speed and automation, not fewer mistakes.** In Bu Mita's
own words: *"harapannya enggak usah manual, cukup lihat otomatis."*

## 4. Confirmed constants, used by the solver

- A session is **90 minutes**. Session 1 = 08.00 to 09.30, 2 = 10.00 to 11.30, 3 = 13.00 to 14.30, 4 = 15.00 to 16.30.
- Composition: 2 examiners (always), supervisor 1 required, supervisor 2 optional. A supervisor never examines their own student, and that is **absolute**.
- Skema (Reguler, Terjadwal, Terjadwal Khusus) makes no difference to scheduling, except HMS across programmes.
- Every FIF programme is scheduled in one run.

## 5. Still to verify or request

- [ ] A more precise total person-hours figure (section 1), to confirm with Bu Mita at the next consultation.
- [ ] Files from Bu Mita: the final project guide, the process document, **a sample Excel of student data plus examiner recommendations**, and the defence counting process.
- [ ] Whether `Data Sipprop.xlsx` (112 lecturers) covers all FIF programmes or only IF.

---
*Filled in by J4 (Hafid, Arya). Update the section 1 figures once the final person-hours
calculation is done.*
