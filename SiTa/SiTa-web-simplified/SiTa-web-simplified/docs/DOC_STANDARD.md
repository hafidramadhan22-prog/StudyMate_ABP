# DOC STANDARD

> Status: current as of DEVELOPMENT_PLAN **v4.0**. Rewritten when the document set changed after the 23 July pivot.
>
> What this file is for: the rules about our documents, so nobody has to guess where something belongs or what happens when a decision changes.

---

## 1. One folder

**Every project document lives in `docs/`.** Nothing at the repo root, nothing outside git.
This changed on 19 August 2026: documents used to be spread across three places, and the
cost was not tidiness. It was that the assistant kept reading whichever one it happened to
remember, and one of those was months out of date.

Two files stay at the repo root because their tools only look there: `README.md` (GitHub)
and `CLAUDE.md` (Claude Code). Both are signposts, not content.

**Start at [README.md](README.md) in this folder.** It maps questions to files, which is
what people actually need. A folder listing is not an index.

## 2. The two sources of truth

**`alur-jadwal.md`**, in Indonesian, is the human-facing foundation. It is what Iqbal walks
the team and the supervisor through, and it holds the numbered open-question list (TANYA-1
onward). It changes faster than the rest, and that is expected.

**The English UPPERCASE files** are its development-facing derivatives. English because
development is largely AI-assisted and produces better results in English.

If the two disagree, `alur-jadwal.md` wins and the derivative gets corrected. Never the
reverse, and never silently.

**The Indonesian lowercase and mixed-case files are operational**, not specifications:
`LANGKAH-BERIKUTNYA.md` (work order), `LAPORAN-PROGRES.md` (supervisor-facing progress),
`DAFTAR-UJI.md` and `JALAN-UJI.md` (testing), `SKEMA-DEMO.md` (demo script), and the GCP set
(`RAB-GCP.md`, `DEPLOY-GCP.md`, `CEK-GCP.md`, `PENJELASAN-secret-manager.md`). They change
weekly. Do not derive a design decision from them; derive it from `alur-jadwal.md` and the
changelog.

## 2b. The document set

| File | Contains | Read it when |
|---|---|---|
| `README.md` | Index: question on the left, file on the right | You do not know where to look |
| `alur-jadwal.md` | Rules C1 to C18, and the TANYA open-question list. Indonesian, source of truth | You need to know a scheduling rule, or whether something is decided |
| `DEVELOPMENT_PLAN.md` | The changelog. Every decision, with its reason and date. Immutable history | You need to know why something is the way it is |
| `LANGKAH-BERIKUTNYA.md` | What to do next, ordered, with who is blocked on what | You are starting a session |
| `LAPORAN-PROGRES.md` | Progress for supervisors, in Indonesian | You are reporting upward |
| `SPEC.md` | Requirements by stage, with acceptance criteria | You are building a feature |
| `ARCHITECTURE.md` | Components, topology, database schema | You are writing code that touches more than one component |
| `SCHEDULING_RULES.md` | Solver contract, validation, infeasibility handling | You are working on the solver |
| `DATA_SOURCES.md` | What each data file holds, which source wins | You are reading or importing data |
| `USER_JOURNEY.md` | What each person experiences, step by step | You want to know why a feature exists |
| `MESSAGE_CORPUS.md` | Verbatim Indonesian wording for every bot message | You are writing anything a user will read |
| `TECH_STACK.md` | Technology per layer, and what was rejected with reasons | You are considering adding a dependency |
| `BASELINE_MANUAL.md` | Measurement of the manual process | You are evaluating whether the project succeeded |
| `TOOLS.md` | Catalogue of the admin bot's MCP tools. **Generated**, never hand-edited | You are adding a tool |
| `BAKEOFF-NLU.md` | Model comparison, with the method behind each coverage figure | You are changing the NLU model, or quoting a coverage number |
| `bentuk-periode-sidang.md` | The measured shape of a real sitting period | You are sizing anything, or quoting a solver number |
| `DAFTAR-UJI.md`, `JALAN-UJI.md`, `SKEMA-DEMO.md` | Manual testing and demo | You are testing, or presenting |
| `RAB-GCP.md`, `DEPLOY-GCP.md`, `CEK-GCP.md`, `PENJELASAN-secret-manager.md` | Cloud cost and deployment | You are touching infrastructure |
| `DOC_STANDARD.md` | This file | You are unsure where something belongs |

Archived documents live in `archive/`. The pre-pivot set is in `archive/v3-pra-pivot/`.
**Archived documents are history, never specifications.** If you find yourself citing one to
justify a design choice, stop.

## 3. Rules

**1. Every decision goes into the DEVELOPMENT_PLAN changelog as a new version entry, with its reason.** Entries are never edited after the fact. A later decision supersedes an earlier one by adding a new entry that says so. The reason for this rule is lived experience: decisions on this project have reversed more than once, and the changelog is how anyone reconstructs why.

**2. A changelog entry lists the files it touched.** An entry that changes a decision without updating every document stating the old decision is incomplete work, not a partial win.

**3. Open questions are numbered and tracked in one place.** The TANYA list in `alur-jadwal.md` section 14. Documents reference the number rather than restating the question, so there is one status per question.

**4. Never invent a decision.** If the supervisor or the admin has not decided something, it is written as an open question, not as a plausible-sounding answer. This applies with equal force to anything that looks like a domain rule.

**5. User-facing wording is verbatim Indonesian with an English gloss**, and lives in MESSAGE_CORPUS rather than being scattered inline. Wording has an owner (Bu Florita).

**6. Diagrams are mermaid**, so they render in GitHub and in editors and stay diffable.

**7. No em-dashes.** Use commas, colons, or parentheses. Team preference, applied to all new writing.

**8. Numbers come with their source.** Write "273 students solved in 11.5 seconds, measured in `hermes-test/`" rather than "solves quickly". A number without provenance cannot be checked later, and several of ours were later found wrong.

---

## 4. When a decision changes

This is the sequence, and skipping steps is how documents rot.

1. Record it in the DEVELOPMENT_PLAN changelog with a new version number and the reason.
2. Update `alur-jadwal.md` if it affects the flow the team and supervisor work from.
3. Cascade to every document that stated the old decision. Search for it rather than trusting memory.
4. List the touched files in the changelog entry.
5. If the change invalidates a whole document, archive it rather than leaving a half-corrected file. A document that is 80 percent right is more dangerous than one clearly marked obsolete.

---

## 5. Writing style

Match `alur-jadwal.md`: detailed enough that a reader does not have to ask a follow-up question, but plainly worded.

Concretely, this means preferring the real example over the abstract description, stating what is unknown instead of writing around it, and explaining why a rule exists when the reason is not obvious. Tables for anything with more than three parallel items. Short paragraphs, since most of this gets read on a laptop between other work.

Assume the reader is a capable teammate who was not in the meeting.
