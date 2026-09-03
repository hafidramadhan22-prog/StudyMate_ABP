# REVIEW — SiTa spec package · v2 (cross-check, 17 Jul 2026)

**v1** (17 Jul, morning): reviewed the docs-only repo through DEVELOPMENT_PLAN v1.7 — 22 findings (8 Blockers / 10 Major / 4 Minor), verdict "not ready to code against."
**v2** (this version): cross-check after the team's response — DEVELOPMENT_PLAN **v1.8** (review-driven alignment pass) and **v1.9** (timeline/roster/owners locked), doc updates across SPEC / ARCHITECTURE / DEMO_CASES / USER_JOURNEY / CLAUDE / README / TECH_STACK / DOC_STANDARD / infra, plus first code artifacts: `apps/api/app/models.py` (17-table schema draft), `sipprop_import.py`, the eval harness + bake-off dumps, `.env.example`, `docker-compose.yml`, `.github/workflows/ci.yml`, and both supervisor data workbooks committed.

Everything below was re-verified against the files on disk, not the changelog's claims. Where I could check a claim mechanically, I did (noted per item).

## 1. Updated verdict

The document set has moved from "not ready" to **conditionally ready to code against**: 15 of 22 findings are fully resolved, 4 partially, 3 untouched, and the fixes are real — I verified the SESI session times against the actual workbook (exactly the four claimed bands across all 195 rows), ran the schema self-check (17 tables pass), and confirmed the eval harness and data files now exist in-repo. Two conditions gate the "ready": the **v0 `/solve` contract in `packages/shared/schemas/`** (the rule exists, the artifact does not — due at the M0 exit gate, 19 Jul) and the **Hermes spike verdict** (owners named, but v1.9 removed the fallback for the one capability most likely to fail — see N1). The sharpest new finding is about the graded criterion: the ≥90% gate as operationalized **already passes today** on the 16-row *common* subset — including for the rejected hermes3 model — while overall accuracy sits at 81%, so the gate as tagged cannot measure the M1 gap-closing work and invites a grading-time dispute (N2). Fresh doc drift also crept in with v1.9, ironically violating the team's own new "files-touched" rule (N4). Fix N1/N2 with one supervisor touchpoint and commit the contract v0, and this package is safe to build on.

## 2. Status of all v1 findings

| ID | Was | Status | Where fixed / what remains |
|---|---|---|---|
| B1 | Cross-app ownership conflicts | ✅ **Resolved** | Module map + dual-approval rule in CLAUDE.md + ARCHITECTURE §1 (v1.8 #6) |
| B2 | No API contract / error format / shared-types owner | ◐ **Partial** | Rule + error format + M0 exit gate written into ARCHITECTURE §2; `packages/shared/schemas/` and the v0 `/solve` schema **still don't exist** (due 19 Jul) |
| B3 | Hermes Agent unverified/unowned | ◐ **Partial** | Spike defined, owners = Iqbal + Arya, results template in infra/README; model still unnamed (`HERMES_MODEL=` empty), VM unprovisioned, and the fallback was **narrowed** — see N1 |
| B4 | SESI→time mapping absent | ✅ **Resolved & verified** | `sessions` table in ARCHITECTURE §3 + models.py; I checked `publish-s1if`: 195 rows, exactly 08.00–09.30 / 10.00–11.30 / 13.00–14.30 / 15.00–16.30 — matches. `slot_model` discriminator specified |
| B5 | Room-preference contradiction | ✅ **Resolved** | SPEC FR-J3-06, DEMO §4, §0c#1 all aligned to `dosen_preferensi.room_id`, M4 = auto-assign only (v1.8 #1) |
| B6 | Referenced artifacts not in repo | ✅ **Resolved & verified** | models.py / db.py / eval harness / dumps / `.env.example` / both xlsx committed; `python -m app.db` passes (17 tables); SiPProp row counts match FR-J3-02 (CITI 20 / DSIS 58 / SEAL 34) |
| B7 | Authorization missing | ✅ **Resolved** | FR-P-07 added (M1 Must, wrong-role→403 test, seeded roles); traceability row added |
| B8 | Magic link needs email at M1 | ✅ **Resolved** | Shared `send_email()` pulled into M1 task 1; one email path (v1.8 #5). Small owner drift remains — see N4 |
| MJ1 | Staging-LLM contradiction | ✅ **Resolved** | NFR-06 + DEMO §9 corrected to "whenever no Ollama is reachable"; qwen3-on-VM = tracked open decision with a deadline (before M5). Machine-count wording still slightly fuzzy — downgraded to cosmetic |
| MJ2 | CI/deploy/backups/env unowned | ◐ **Partial** | CI exists and is honest (schema check = hard gate; eval = informational, and `rescore.py` indeed always exits 0); compose (postgres) + `.env.example` exist; M0 owner list added. **Backups/restore drill still say "assign at kickoff"** — the one ops item still unowned |
| MJ3 | No email data source | ✅ **Resolved (docs)** | v1.9 #7: student email = required upload column (username-based, not NIM-derivable — good catch by the team); `dosen.email` + `email_mahasiswa` columns added. Importer doesn't implement the kontak→email parse yet — see N3 |
| MJ4 | Duration unstated / M5 overload | ✅ **Resolved** | KP = 10 Jul–10 Sep; per-milestone target dates; slack computed at 0–1 wk; cut ladder C1–C6 locked. See recommendation R3 — with that slack, C1 should probably be taken now |
| MJ5 | "(proposal)" vs finalized stack | ✅ **Resolved (caveat)** | Ratified 17 Jul and markers cleared — but by team self-delegation; supervisor veto explicitly reserved. Acceptable and honestly recorded |
| MJ6 | Stale cross-doc drift | ✅ **Resolved** | All four v1 instances fixed (README M2, `scope` comment, DEMO §4 columns/min-gap, one-rung ladder propagated); DOC_STANDARD rule #6 added. New v1.9 drift appeared — see N4 |
| MJ7 | ≥90% gate self-graded | ❌ **Unresolved — sharpened** | Tagging now exists (16 common / 45 hard) but supervisor sign-off is still "at reporting time", and new evidence makes this urgent — see N2 |
| MJ8 | Latency measured on GPU only | ❌ **Unresolved** | No CPU-laptop measurement, no per-machine-class plan; NFR-03 unchanged |
| MJ9 | Testing strategy fragmentary | ❌ **Unresolved** | No framework/conventions/fixture-location decision recorded; FR-P-06 integration test still ownerless (CI TODOs partially acknowledge) |
| MJ10 | Hermes/api boundary interpretable | ✅ **Resolved** | Thinness rule in ARCHITECTURE §1 |
| MN1 | Roster unstated | ✅ **Resolved** | v1.9 #2: J8 = Iqbal, Ridwan (lead), Fajri · J3 = Fairuz (lead), Galuh · J4 = Hafid (lead), Arya — J8 correctly got 3 people |
| MN2 | Azure credit runway | ◐ **Partial** | Subscription owner named (Iqbal), depletion plan stated; SKU/$-per-hr/burn projection deferred to the spike (template ready in infra/README) |
| MN3 | OAuth provisioning lead time | ◐ **Partial** | Owners assigned (Iqbal + Arya, M0); MS-tenant admin-consent verification not explicitly on the list — it decides cut C1, so add it to the spike checklist |
| MN4 | Governance archive-only; app logging | ❌ **Unresolved** | 3-day meeting/daily report still defined only in `docs/archive/0-BACA-DULU.md`; no operational-logging line (the FR-J8-06 "rules never call Ollama" proof needs a defined log) |

**Score: 15 resolved · 4 partial · 3 unresolved · 5 new (below).**

## 3. New issues introduced by the changes

### N1 — Major — The Hermes **gateway** itself no longer has a fallback

**Location:** DEVELOPMENT_PLAN v1.9 #4: "any capability that fails the spike is implemented as a plain Python worker **behind the Hermes gateway** — the gateway itself is non-negotiable." Spike capability list (infra/README): (1) Telegram polling gateway + inline keyboard/callback, (2) local HTTP tool call, (3) cron, (4) status-in-DB loop.

**Problem:** v1.8 adopted the spike-with-fallback; v1.9 then carved the gateway out of the fallback. But capability (1) is precisely the highest-risk assumption — FR-J8-05's inline keyboards and callback taps are a specific Telegram Bot API feature that a general-purpose agent platform's messaging gateway may not expose. If the spike returns ❌ on (1), the pre-agreed plan now says... nothing. The escape hatch was closed by a **team relay** of the supervisor's direction, not by a fresh supervisor answer to the specific question "what if the gateway can't do inline keyboards?"

**Blow-up scenario:** spike day 2, inline-keyboard callbacks don't round-trip through Hermes; the team is contractually (by their own changelog) barred from the python-telegram-bot fallback and loses M1 weeks re-litigating what v1.9 froze.

**Fix (paste into v1.9 #4 or a v2.0 entry):** "Spike ❌ on capability (1) specifically = escalate to the supervisor within 24h with the evidence, asking: (a) Hermes gateway in pass-through mode + plain bot for keyboards, or (b) defer the Hermes gateway to M5 and run python-telegram-bot for M1. Pre-agreed default if he doesn't answer within 3 days: (a)." **Effort:** minutes.

### N2 — Major — The M1 exit gate already passes today, so it can't measure the M1 work (MJ7, now with proof)

**Evidence (I ran `rescore.py` on the committed dumps):**

| Dump | all n=61 | common n=16 | Gate |
|---|---|---|---|
| qwen3:4b thinking ON (default) | field 81%, intent 52/61 | field 94%, intent 15/16 | **PASS** |
| hermes3 (rejected) | field 75%, intent 40/61 | field 95%, intent 16/16 | **PASS** |
| qwen3:4b no-think | field 75%, intent 47/61 | field 92%, intent 14/16 | FAIL |

**Problems this exposes:**
1. **The gate is already green** with zero rule-based coverage and zero prompt tuning — the entire FR-J8-07 gap-closing programme (an M1 Must) has no gate that can detect whether it happened.
2. **The rejected model passes it too** (and outscores the default on the common subset) — the gate as tagged doesn't discriminate anything the project decisions were based on.
3. **n=16 with a 90% threshold means the margin is one row** (15/16 = 93.75%, 14/16 = 87.5%). One flaky row flips PASS↔FAIL.
4. Only 26% of the eval set counts toward the graded criterion, while the headline number a supervisor would naturally look at (overall field accuracy) is **81%**. FR-J8-07 also still describes the tagging as future M1 work, though `evalset.jsonl` is already tagged — the docs and the artifact disagree about whether this exists.

**Fix:** one supervisor conversation, before M1 work starts, showing exactly this table: "operationalized this way, the criterion passes today at 16 rows; read as overall accuracy it's 81%. Which do you grade?" Then (a) freeze the tags in a supervisor-acknowledged PR (the v1 recommendation, still not adopted — SPEC still says "pending supervisor confirmation at reporting time"), (b) grow the common subset (n=16 → 30+, e.g. by adding the rule-covered patterns as they're implemented, which also makes the gate sensitive to rule coverage), and (c) make CI's eval step a hard gate at M1 exit as the ci.yml TODO already plans. **Effort:** hours + one supervisor touchpoint. Without it, success criterion #2 is a coin-flip at grading time.

### N3 — Minor — `sipprop_import.py` gaps (pre-M2 scaffold, flag before J3 inherits it)

Verified against the real `Data Sipprop.xlsx`: no duplicate `kode_dosen` within or across sheets, so nothing below bites **today** — these are latent.
1. **Multi-topic clobber:** the per-row `DELETE topik_proposal WHERE dosen_id=…` + insert means a dosen with 2+ topic rows would keep only the last one, silently. The v1.0 archive explicitly says multi-topik per dosen is possible in SiPProp. Move the delete to once-per-dosen (or delete by `import_id`).
2. **No audit-log writes:** FR-P-05 requires an audit entry for every write of lecturer data; the importer writes `dosen` rows with none (only the `sipprop_imports` metadata row). M2 acceptance should catch this — cheaper to note now.
3. **`dosen.email` never populated:** v1.9 #7 and ARCHITECTURE §3 say email is "parsed from `kontak` at import"; the importer has no such parse and no "email missing" reporting. (v1.9's files-touched list honestly omits sipprop_import.py — the code simply predates the decision. Still a gap on M2's path.)
4. Cosmetic: rows without a topic create `TopikProposal(topik="")` rows; the cross-sheet-duplicate note says "multiple sheets" even for a same-sheet duplicate.
**Effort:** an hour, best done as the first M2 task.

### N4 — Minor — Fresh drift introduced by v1.9 (violates the team's own new DOC_STANDARD rule #6)

1. SPEC and ARCHITECTURE headers still say "Status: DRAFT (through DEVELOPMENT_PLAN **v1.8**)" while both contain v1.9 content (email columns, quantified criterion #6). USER_JOURNEY/DEMO ditto if v1.9 touched them.
2. DEVELOPMENT_PLAN §6 M1 task 1 still says SMTP mailbox owner "= M0 action item, owner **[FILL at kickoff]**" while v1.9 #3 already assigned it (Iqbal + Arya interim). Two answers to "who owns SMTP" in the same file.
3. DEMO §4 trigger still lists the upload columns as "NIM, nama, judul, skema, prodi, KK, P1, P2" — **missing the `email` column that v1.9 made required** (FR-J3-03). The demo's import-validation copy also has no "email missing" line, though ARCHITECTURE §3 promises one.
**Fix:** one cleanup commit; minutes. Worth doing promptly — rule #6 is new and this is its first test.

### N5 — Minor — models.py exists before the session that's supposed to lock it

The 17-table schema is committed, labeled DRAFT, with the joint schema session (due 19 Jul) as the lock point — the right way to do it, **provided the session actually happens and J3/J4 sign off** rather than treating the committed file as a fait accompli by J8. The M0 exit gate covers this; just don't let it slip. Also note `magic_link_tokens` was added beyond the documented ARCHITECTURE §3 list (sensible; ARCHITECTURE calls it a "child table, detail at the joint session" — fine).

## 4. Remaining work, in priority order

1. **R1 (blocking, due 19 Jul):** commit `packages/shared/schemas/` with the v0 `/solve` request/response models + one worked fixture (structural + sidang, `slot_model` discriminator) and `errors.py` — the B2 rule without the artifact protects nothing. This is the single riskiest unwritten file in the project.
2. **R2 (blocking, before M1 work):** the N2 supervisor conversation (gate semantics + freeze tags) and the N1 one-line fallback amendment. Both are one touchpoint; batch them.
3. **R3 (recommendation):** with slack ≈ 0–1 week by the team's own math, don't wait for the "≥1 week behind" trigger — take cut **C1 (Microsoft/Outlook OAuth)** now, at the planning stage, and bank the week. Google-only covers the demo; MS returns post-KP. Record it as a changelog entry per the ladder's own rule.
4. **R4:** name the backups owner and put nightly `pg_dump` into docker-compose (MJ2's last unowned piece); schedule the NFR-08 restore drill on a date.
5. **R5:** measure qwen3:4b thinking-ON p50 on one CPU-only team laptop in M1 week 1 (MJ8) — if it blows 60s, the documented thinking-OFF lever gets decided early instead of mid-demo.
6. **R6:** one paragraph of test conventions (pytest / Vitest / `packages/shared/fixtures/` / FR-P-06 owner = J4) into SPEC §3 (MJ9), and lift the governance paragraph out of `docs/archive/0-BACA-DULU.md` into CLAUDE.md (MN4).
7. **R7:** the N3 importer fixes as M2 task 0, and the N4 drift-cleanup commit.
8. **R8:** add MS-tenant admin-consent verification to the spike checklist (MN3) — its answer decides whether cut C1 is even optional.

## 5. Questions a human must still answer

Answered since v1 (recorded in v1.9): KP dates ✅ · roster ✅ · stack ratification ✅ (team, veto reserved) · student-email source ✅ · pilot = whole team ✅ · 4th KK ✅ · Azure owner ✅ · Hermes-in-M1 ✅ (team relay — see N1 caveat).

Still open — **supervisor**:
1. **Gate semantics for success criterion #2** (N2): common-subset (passes today) vs overall (81%) — which is graded? Sign off the tag list before M1 exit, not at reporting time.
2. **Criterion #6 = ≥50% fewer staff-hours** — team proposal awaiting his confirmation (chat drafted per v1.9 #6).
3. **Stack veto window** — confirm or veto the six ratified rows at the next touchpoint so apps/web work is safe.
4. **N1 contingency** — pre-approve the gateway-failure plan (only matters if the spike fails, but pre-agreeing costs one message).
5. Residual SPEC §6 items 8/9 (composition detail rules; explicit examiner attendance confirmation vs ICS accept/decline) and the official student-list source system (non-blocking).

Still open — **team, with dates already implied**:
6. Joint schema session + models.py lock + v0 `/solve` contract — M0 exit gate, 19 Jul.
7. Whether the GPU VM also hosts qwen3:4b for staging (NFR-06 note, v1.8) — decide before the M5 staging exercise.
8. Backups owner (R4) — kickoff.

---
*Verification notes for this pass: `python -m app.db` → 17 tables OK · `rescore.py` output as tabled in N2 (and confirmed it always exits 0, so the CI "informational" label is accurate) · `publish-s1if` 195 rows → exactly the 4 session bands in the `sessions` seed · `Data Sipprop.xlsx` → 20/58/34 rows, headers as documented, no duplicate `kode_dosen` anywhere · all quoted doc changes read from the files, not the changelog.*
