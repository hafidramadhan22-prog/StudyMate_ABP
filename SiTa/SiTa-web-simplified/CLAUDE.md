# CLAUDE.md: SiTa

Integrated scheduling system for FIF Tel-U. Judul 3 (sidang) + 4 (structural) + 8 (input layer & calendar sync) = ONE system for lecturers. Team context: KP 2026 (3 groups), continued by future cohorts. This file + `docs/DEVELOPMENT_PLAN.md` MUST be read & updated before any architecture change.

> **Reality check, 4 August 2026.** Several statements below were written at kickoff and
> are no longer true. They are marked **[LAMA]** where they survive for the record, and
> corrected in place where a reader would otherwise act on them. Three worth knowing
> before anything else:
>
> - **The scope narrowed.** What is being built is the sidang scheduling bot, nothing
>   else. Judul 4 and 8 are not in this repo.
> - **The group split never happened.** Nearly all of the 130+ commits are one person's; the
>   other two are website architecture documents on an unmerged branch. See
>   *Who actually works where*.
> - **Principle 1 is currently violated and the team knows.** Both bots run cloud models
>   through OpenRouter, not local Ollama. Measured, deliberate, and awaiting a written
>   decision: see the principle itself.

> **The project is called SiTa, short for Sistem Sidang Akademik.** Renamed from
> SIJADWAL on 12 August 2026, voted 30 July. The rules did not change, only the name.
> Two places still carry the old one, both on purpose:
>
> - **`docs/archive/`**, because those files record what was true at the time.
>   Renaming inside an archive makes it stop matching the meeting notes and
>   screenshots it came from
> - **Both Telegram bot usernames**, because `telegram_id` is bound to the old bot and
>   swapping tokens forces every linked lecturer to link again. That happens once, at
>   the GCP migration, to `@sita_chatbot` and `@admsita_chatbot`
>
> **One thing not to undo.** `kalender.py` builds `.ics` UIDs ending `@sita.fif`, and
> that string is the event's identity in a lecturer's calendar. It was changed on 12
> August while exactly one person held any of our events. **If the name changes again,
> leave that domain alone**, or 183 lecturers each get a duplicate event and the old
> one never goes away.

## Non-negotiable principles

1. **On-premise for all AI components.** LLM = local Ollama. No lecturer/schedule data to cloud LLM APIs. **Hermes Agent (the orchestrator, v1.5) points at the local Ollama backend for all lecturer/schedule data: never its default Claude Sonnet (cloud), which would violate this principle.** Self-hosted Ollama on hardware you control (the dev laptop in M1–M4, an Azure PAYG VM in M5+, v2.5) still counts as on-premise.
   > **CURRENTLY VIOLATED, deliberately, and not yet ratified.** Both bots run cloud
   > models through OpenRouter: `google/gemini-2.5-flash-lite` for the availability
   > parser and `google/gemini-3.1-flash-lite` behind the admin bot. Chosen by
   > measurement, written up in `docs/BAKEOFF-NLU.md`.
   >
   > What actually leaves the machine is smaller than it sounds and was measured: the
   > rules parser handles most lecturer answers, so only the remainder reaches a model,
   > and only the sentence goes, with nothing added by us: no name, no code, no NIM.
   > **Measured 14 August, that claim is weaker than it reads:** of 3.905 real
   > free-text answers, **168, which is 4.3%, contain a 10-digit NIM** and 3.8% name
   > a student, because lecturers write them themselves. We add nothing; their own
   > words carry it. Set `NLU_OFFLINE=1` and
   > nothing leaves at all.
   >
   > **The coverage figure depends on how it is measured, and three documents used to
   > disagree.** Re-measured 10 August: **81.8%** across all 951 answers with a window wide
   > enough that no real date is clipped (`python -m scripts.ukur_korpus`), and **92%** when
   > each period is measured against its own window: the latter is what predicts
   > production. The 94% that stood here had no method recorded. Quote a coverage figure
   > with its method, or do not quote it.
   >
   > Pak Rifki raised the matching question at the 30 July meeting and it is still open:
   > where do OpenRouter's servers physically sit, given the requirement to keep data in
   > Indonesia. Until that has a written answer this stays a knowing deviation, not a
   > decision. Local models are installed on the dev laptop and have never been measured
   > against the corpus.
2. **Only allowed external exception: OAuth to Google Calendar / Microsoft Graph** (standard calendar sync, not cloud AI). Minimal scope; tokens encrypted (Fernet).
3. **Scheduling = deterministic solver (OR-Tools CP-SAT), NEVER the LLM.** LLM does NLU only: chat schedule extraction & event classification, **rule-based first for predictable patterns, LLM fallback for ambiguous text.**
4. **Zero double booking = hard constraint.** No relaxation may violate it.
5. **Human-in-the-loop** before the system commits anything on a lecturer's behalf (booking, plotting availability from chat).
6. **SiPProp = single source of truth** for lecturer/topic/KK data (import from `Data Sipprop.xlsx`, v1.4; no manual re-entry).
   > **[LAMA] for the lecturer master, corrected 19 August 2026.** Pak Rifki drew the line
   > that was never written down: **SiPProp is the SUPERVISING data, `data pegawai` is the
   > EXAMINING data** (*"yang di SIPROP itu membimbing ... kalau ini menguji, yang data
   > pegawai"*, 13:43). Since this system schedules examiners, the pool comes from the
   > `DATA DOSEN` tab, whose columns are the pegawai columns, and **all of it may be
   > plotted as examiners**. That is already what the code does, so nothing changes but
   > this line: the 184 lecturers were never imported from SiPProp. `DATA_SOURCES.md` has
   > said so for a while. **SiPProp remains the source for TOPIC data only** (`topik_dosen`,
   > 110 lecturers), which is deliberately connected to nothing. See rule C21.
7. **Examiner load fairness** = explicit J3 constraint consideration (load **derived from schedule assignments**: SiPProp has no supervision-count column, v1.4).
8. **Every decision/scope change = a changelog entry in `docs/DEVELOPMENT_PLAN.md` (vX.X + reason).** Supervisor decisions have flipped between days: the changelog is how the team survives.

## Condensed stack

> **[LAMA] as a description of today, 10 August 2026.** The paragraph below is the kickoff
> stack, and three load-bearing parts of it never happened: the model runs on
> **OpenRouter** not Ollama, the database is **SQLite** not PostgreSQL, and there is no
> FastAPI server and no React web app. What actually runs is two Telegram processes plus
> an MCP server Hermes spawns over stdio. Kept because deployment will need the reasoning
> again; `docs/TECH_STACK.md` carries the same correction in table form.

**Hermes Agent** (Nous Research, agent orchestrator, self-hosted: **replaces n8n**, v1.5; local Ollama backend, M1–M4 on the dev laptop (qwen3:8b @64K), M5+ on an Azure PAYG GPU VM ~24 GB (gemma-31B-class), v2.5; on-prem server in prod) · **qwen3:4b via Ollama, thinking ON (default NLU, M1 bake-off winner: field 81%, intent 52/61; hermes3 the model is OUT; it only entered via the "Hermes" conflation and lost the bake-off; see DEVELOPMENT_PLAN v1.3)** · Python FastAPI (api + CP-SAT solver) · PostgreSQL (+SQLAlchemy/Alembic) · React+Vite+TS+Tailwind (web, crab.fit-style form, OAuth connect, dashboard) · Telegram via the Hermes gateway (WA later) · Docker Compose (portability laptop → Azure → on-prem). Design MUST stay model-agnostic: the model name lives only in `.env`. Hermes orchestrates + gateways and **calls** the deterministic tools (extraction, CP-SAT); it never schedules (principle #3). Hermes Agent is NOT the hermes3 model.

## Commands

What actually runs today. SQLite, no Docker, no Ollama; both are still in the repo but
neither is started. Full notes and the three traps in `apps/api/README.md`.

```bash
cd apps/api
python -u -m app.bot_dosen      # lecturer bot, our own polling loop
hermes -p admin gateway run     # admin bot, through the Hermes gateway

python -m scripts.uji_alur      # whole flow, stage 1 to 7, offline, touches nothing
python -m app.nlu.ketersediaan  # rules parser against 951 real answers
python -m app.dosen_bot         # the lecturer conversation
```

Every module has a self-test in its `__main__`; run the file to run it. `uji_alur` is the
one that matters, because each module passing proves nothing about the seams between
them, and the seams are where the expensive bugs have all been.

**[LAMA]** the kickoff commands, kept because deployment will need them again:

```bash
docker compose up -d        # postgres + nightly backup
ollama pull qwen3:4b        # local NLU
```

## Git workflow

Feature branches (`feature/m1-availability-form`) → PR to `develop`; `main` = releases. **Release rhythm (v2.6): at every milestone exit, `develop` is merged to `main` and tagged (`m0`, `m1`, …), so `main` always answers "what is definitely done", and lagging behind `develop` between milestones is normal.** Reference milestones (M0–M6) in commits. Doc sections are owned per group via FR prefixes (J8/J4/J3); shared parts (DB schema, FR-P, changelog) change only via PR + the 3-day meeting. Handover = update CLAUDE.md + DEVELOPMENT_PLAN open items, not just code.

**[LAMA] Cross-app work rule (v1.8):** every app has ONE owning group, `apps/api` = J8, `apps/solver` = J4, `apps/web` = J8. Code for another group's FR inside an app is written by the FR's group in a dedicated module, and the PR requires one approval from the app-owning group AND one from the FR-owning group.

> **Never used, and citing it wastes people's time.** Checked 4 August: of 102 commits,
> 100 are Iqbal's and 2 are Hafid's website architecture documents on an unmerged
> branch. Nobody outside has touched `apps/solver` or `apps/web`. Asking for "J4 review"
> means asking a group that has never opened the file.

**Who actually works where (4 August 2026).** Assigned by person, verbally, by Pak Rifki
at the 30 July meeting and confirmed by what is in the repo:

| Person | Doing |
|---|---|
| Iqbal | both bots, `apps/api`, `apps/solver`, the documents |
| Ridwan | testing, and the manual test list (`DAFTAR-UJI.md`) |
| Galuh, Arya | research proposal, not code |
| Hafid, Fairuz | crab.fit-style website: `apps/web`, still only documents |

`apps/solver` still deserves care, but for a reason that has nothing to do with group
ownership: it is the one place where a mistake produces a schedule that looks right and
is not. Change it with the independent checker in `apps/solver/penjadwal/pemeriksa.py`
watching, and never change both at once.

## Team governance (lifted from the kickoff package, v2.0)

Daily report every night per group (Done/Next/Blocker, collected by the group lead) · **3-day meeting = the merge/ratification point** for everything shared (DB schema, FR-P, changelog, `packages/shared` contracts) · questions to the supervisor go to the group chat, never DM · success criteria (DEVELOPMENT_PLAN §0b) = the definition of done: design backwards from them.

## Conventions

OAuth tokens encrypted, minimal scope · dev uses polling (no public HTTPS on laptops) · bot copywriting written in DEMO_CASES before coding (verbatim ID + EN gloss) · any other project sharing the machine/Ollama registers in infra/README (RAM budget).

**[LAMA]** "the eval harness in `apps/api/eval/` is the regression gate for any prompt or model change". That harness holds the M1 bake-off of three LOCAL models on 60 sentences we invented ourselves. It has not been the gate for anything since. What replaced it, and what any model change must now go through:

- `python -m app.nlu.ketersediaan`: the rules parser against **951 real lecturer answers**, with the coverage figure printed
- `apps/api/scripts/bakeoff.py`: model comparison on the sentences the rules cannot parse, cost capped in code
- `apps/api/scripts/bakeoff_admin.py`: tool-choice comparison using our real tool definitions, taken by introspection so it cannot drift

Two things that cost real time and are easy to repeat:

**Measure with a period that matches the sentence.** Coverage was reported as 68.8% for weeks because it was measured with a window the dates could not fall inside; the real figure was 78%. A bare day number outside the period is correctly refused, and counting that as a parse failure measures the harness, not the parser.

**A number this file states about behaviour should be re-measured, not quoted.** The 25-tool ceiling in TANYA-1 was measured on a local model at 64K context, and it was cited as a constraint for weeks without anyone checking whether it still applied.

**It does not.** Measured 5 August on the model actually in use, `google/gemini-3.1-flash-lite`, with all **26** tools taken by introspection and 49 real admin sentences run twice: **49/49 correct tool chosen, zero instability, 3.1 s per turn, $0.13 for the whole run.** The prompt costs about 5,700 tokens per turn at that tool count, which is the real price of a long toolset and is small.

So the rule to carry forward is not a tool-count limit. It is that each tool must earn its description: the three sentences that looked wrong all turned out to be a NEW tool answering correctly where the corpus expected an older one, and the corpus, not the model, was out of date.

**A second rule, measured 10 August when `pindah_jadwal` was added as the 27th tool.
Description LENGTH degrades other tools, with no overlap needed.** The first version had a
long docstring that enumerated the hard rules and named two sibling tools to disambiguate
against. It cost two sentences that had nothing to do with it: `susun jadwal` and
`buka pengisian ketersediaan` both went to `perlu_diingatkan`, 3 runs out of 3. Isolated
with the same toolset minus that one tool, both were correct 3 out of 3.

Cutting the docstring to a third of its length fixed both without touching any other tool,
and the new tool still won its own sentences 3 out of 3. Full corpus after the cut: 51/52,
re-confirmed at 51/52 after the dispute-audit changes touched three tool signatures.

**Every tool-choice number above is measured on `gemini-3.1-flash-lite` through
OpenRouter, and that model is no longer in use.** Jakarta serves no Gemini at all, and
Singapore serves no flash-lite, so production moved to `gemini-2.5-flash` on the
Singapore regional endpoint. Re-measured there on 14 August: **44/52 at first, then
50/52** once `ATURAN` was given something to do rather than only things to avoid. The
older figures stay because they record what was true then; **do not quote them for the
model in use.** Two cases still fail and are named in `LANGKAH-BERIKUTNYA.md`.

Same for the NLU: `gemini-2.5-flash` scores **29/36** against 27/36 for the
`gemini-2.5-flash-lite` production actually used, with zero invented dates, zero
inversions, and it is the only one of nineteen models measured with zero instability.

One more trap, and it wasted the most time of any of them. `bakeoff_admin` used to swallow
transport failures in a bare `except Exception` and return the same `None` it returns when
a model declines to call a tool. An OpenRouter key that had hit its spending cap therefore
read as the model collapsing from 51/52 to **5/52**: a precise, plausible number that was
entirely an artefact, and it was very nearly believed. The harness now stops with the HTTP
error instead of reporting a score. **A measurement harness must never be able to report a
number it did not measure.**

Two things follow. **Never name another tool inside a tool description**, it competes
instead of disambiguating. And **a tool that needs paragraphs to explain itself is a
design smell, not a documentation problem**: the long explanation belongs in the module's
own docstring, where `pindah.py` now keeps it, and the tool gets the short version.

## Key docs

**Everything lives in `docs/`. Start at [docs/README.md](docs/README.md)**, which maps
questions to files. Consolidated 19 August 2026: documents used to be spread across the
repo root, the parent directory outside git, and `docs/`, and the cost was not tidiness.
It was that this assistant kept reading whichever copy it happened to remember.

The three you will need most: **`docs/alur-jadwal.md`** (rules C1 to C18 and the TANYA
open-question list, Indonesian, source of truth), **`docs/DEVELOPMENT_PLAN.md`** (the
changelog, why anything is the way it is), and **`docs/LANGKAH-BERIKUTNYA.md`** (what to
do next).

Where `alur-jadwal.md` disagrees with anything else, it wins. `docs/archive/` is history,
never specification.

## How we work

Six rules, agreed 19 August. Each one exists because of a failure that actually happened,
named next to it so it stays concrete rather than becoming decoration.

**1. Session start loads the state.** A `SessionStart` hook prints the current work order
and the latest changelog entry. So do not ask "what should I do next" and do not answer it
from memory: it is already in front of you.

**2. Three gates before building anything.** All three failed on 19 August, once each.

- **Does it already exist?** A second VM was created while `sita-admin` sat stopped since
  13 August. The unrun command was `gcloud compute instances list`. Search the repo and the
  infrastructure before creating anything.
- **Does something forbid this?** `infra/vm-admin-setup.sh` line 83 already carried a
  written warning against putting an OpenRouter key on that machine, with its reason. A
  script doing exactly that was written and pushed. Grep for warnings that touch what you
  are about to touch.
- **Was the number measured on the right shape?** WAL was enabled without checking the
  SQLite version, and the installed version has a bug that corrupts the database. Settings
  that touch data get their environment checked first.

**3. A supervisor decision has a fixed route**, and no step is skipped: close or update the
TANYA in `alur-jadwal.md` with the quote and timestamp, write the changelog entry, **cascade
to every document stating the old decision**, update the work order, and only then write a
memory if it changes how we work. The cascade is the step most often missed, and rule 2 of
`docs/DOC_STANDARD.md` already says a decision without it is unfinished work.

**4. Three writes are mandatory at the end of a session**: the changelog if a decision was
made, a memory if a trap cost more than fifteen minutes or a convention changed, and the
work order if the ordering changed. Three weeks passed with no memory written because
nothing triggered it, not because the tool was missing.

**5. Decide alone, or ask.** Alone: reversible technical choices, work ordering, how to
test, naming. Ask first: **anything that costs money**, anything that **deletes**, anything
that **contradicts a written document**, and anything touching the domain rules C1 to C18.
Never: inventing a supervisor's answer. The admin bot did it on 19 August (*"28 mungkin
penuh"*), and so did this assistant when it guessed at four suspects instead of measuring.

**6. One recommendation, not a list of options**, plus what makes it reversible. A list of
options only when a comparison was actually asked for.

## Memory, and what belongs where

The assistant has a file-based memory outside this repo. The split that keeps it from going
stale:

| Goes in memory | Goes in the repo |
|---|---|
| who Iqbal is, and his preferences | every project fact |
| how we work, the six rules above | every measured number |
| traps that have cost time more than once | every decision and its reason |
| **pointers** to where project facts live | |

Memory that copies project facts goes stale the moment the project moves. That is exactly
what happened: a memory written 27 July said "only `alur-jadwal.md` is current, every other
.md is outdated", which was true then and actively misleading three weeks later.

