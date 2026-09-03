# TECH STACK

> Status: current as of DEVELOPMENT_PLAN **v4.0**. The previous version is archived in `docs/archive/v3-pra-pivot/TECH_STACK.md`.
>
> Format: one table per layer with what it is used for and why, plus an explicit list of rejected technologies so the same debates do not repeat.

> ## Reality check, 10 August 2026
>
> Three rows below describe a stack that is not the one running. They are kept because
> the reasoning still holds for deployment, but do not act on them as descriptions of
> today.
>
> | Written below | What actually runs |
> |---|---|
> | qwen3:4b via Ollama, local | **OpenRouter**, cloud. `google/gemini-2.5-flash-lite` for the availability parser, `google/gemini-3.1-flash-lite` behind the admin bot. Principle 1 is knowingly violated and awaiting a written decision: see CLAUDE.md |
> | PostgreSQL via Docker Compose | **SQLite**, a file, created on first run. Neither Docker nor Postgres is started. `models.py` uses portable types so the move is a `DATABASE_URL` change |
> | 25-tool ceiling | **Disproven.** Re-measured 5 August on the cloud model with 26 tools: 49/49 correct. Now 27 tools, 51/52. The ceiling was a property of the local model at 64K context, not of tool lists |
>
> The real toolset rule replaced it, and it is stricter in a different direction: a tool
> description that is long, or that names another tool, degrades tools it has nothing to
> do with. Measured 10 August: see CLAUDE.md, tool-choice section.

---

## 1. Orchestration and messaging

| Technology | Used for | Why |
|---|---|---|
| **Hermes Agent** (Nous Research, self-hosted) | Telegram gateway, blast, reminders, cron, buttons, admin conversation | Supervisor's direction and the intended post-project foundation. Verified working during the M0 spike: polling gateway with inline keyboards and callbacks, local HTTP tool calls, cron, and status polling all passed |
| **Telegram Bot API**, long polling | The channel everyone already uses | Free, no public HTTPS needed on a laptop. Constraint accepted: a bot cannot message a user first, so lecturers link once by sending their code |

**Configuration warning.** Hermes currently runs `qwen3-8b-64k` with a 65536 context, which does not fit in 8 GB of VRAM. It spills to CPU and timed out at 30 minutes on a task the 4B model finished in 96 seconds. Reduce to a 3B to 4B model before any Telegram work, since this determines how fast lecturers get replies.

**Toolset discipline.** Register the minimum tools per skill. With 25 tools registered, Hermes ignored a scheduling task and created a Hello World file instead; cutting to one tool produced correct output with no prompt change. Measured during TANYA-1.

---

## 2. Scheduling

| Technology | Used for | Why |
|---|---|---|
| **OR-Tools CP-SAT** | Building the schedule, proving infeasibility | Measured: 120 of 120 students correct in 2 seconds, and 273 students in 11.5 seconds, both OPTIMAL with zero violations. Provides backtracking, constraint propagation, and full memory of decisions, which token generation does not |
| **Plain Python checker** | Independent verification of solver output | The solver's own claim of validity does not count. The checker was itself tested with 15 injected violations |

Why not an LLM here, in one line: given the exact list of rules it broke, no model configuration ever converged to a correct schedule, and one got progressively worse across attempts. Full evidence in DEVELOPMENT_PLAN v4.0 and `hermes-test/`.

---

## 3. AI, used only for language

| Technology | Used for | Why |
|---|---|---|
| **Rule-based parsing**, runs first | Common availability phrasings | Instant, deterministic, no hallucination risk. Most replies never need a model |
| **qwen3:4b via Ollama**, fallback only | Free-text availability replies the rules miss | Won the earlier bake-off on this task. Model name lives only in `.env`, so swapping is a one-line change |

The boundary is firm: models read language, they never decide or verify a schedule.

---

## 4. Backend and data

| Technology | Used for | Why |
|---|---|---|
| **Python 3.12 with FastAPI** | Sole database writer, validation, audit, integrations | One language shared with the solver and the parsing layer |
| **PostgreSQL with SQLAlchemy and Alembic** | Source of truth for schedule state, responses, audit | Schema will keep changing across cohorts, so versioned migrations are mandatory |
| **Google Sheets API with a service account** | Reading the admin's input sheet, writing the schedule back | The sheet is where the admin already works. Microsoft Excel online cannot be connected because the campus tenant blocks it |
| **openpyxl** | Reading uploaded xlsx files and writing the SIPETA export | Already in use and proven against the real files |
| **icalendar or equivalent** | Calendar invites sent by email on Accept | Lands in the lecturer's own calendar with no account connection and no permission grant |

---

## 5. Infrastructure

| Technology | Used for | Why |
|---|---|---|
| **Docker Compose** | Postgres and services | Portable from laptop to Ubuntu server without rework |
| **Dev laptop**, then an **Azure Ubuntu server** | Running everything | With a 3B to 4B model there is no need for a 24 GB GPU. Each team member registers a server and the team picks which to deploy on |

---

## 6. Rejected, and why

| Technology | Reason |
|---|---|
| **LLM as the scheduler** | Measured failure: 1 of 120 students correct versus 120 of 120 for CP-SAT. Repair loops never converged |
| **LLM as schedule verifier** | A component cannot be trusted to grade itself. Verification is plain code |
| **Microsoft Graph and Outlook calendar integration** | The campus tenant blocks the connection, confirmed with IT and reproduced with our own multi-tenant app |
| **Reading lecturer calendars for availability** | Blocked by the above. Availability comes from Telegram and, when needed, manual admin contact |
| **Userbot for blasting to phone numbers** | Violates Telegram terms, risks account suspension, and privacy settings would block many numbers anyway. Lecturers press Start instead |
| **React web dashboard** | Replaced by the Google Sheet, which the admin already uses. Building a second surface she must learn is work that makes her slower, not faster |
| **crab.fit style availability form as the primary path** | Telegram is the primary channel now. A form may return later as a fallback |
| **Per-lecturer calendar OAuth** | Blocked by the tenant, and unnecessary once invites are sent by email |
| **gemma-31B and a 24 GB GPU VM** | An 8B model was already too slow. A 3B to 4B model with tuning is the direction, so a large GPU is not needed |
| **BERT or encoder-only models for parsing** | Needs fine-tuning data we do not have, and would break the model-agnostic Ollama setup. Generative qwen3:4b already wins this task zero-shot |
| **n8n** | Replaced by Hermes Agent at the supervisor's direction |
| **hermes3 the model** | Lost the bake-off. It only ever entered the discussion because "Hermes" was misread as a model rather than the agent platform |
| **Cloud LLM APIs** | Violates principle 1. All lecturer and student data stays local |

---

## 7. What we keep from earlier work

Not everything from the pre-pivot system was wasted.

| Asset | Still used for |
|---|---|
| NLU rules plus qwen3:4b, and the n=61 eval harness | Parsing free-text availability replies, which is still a graded success criterion |
| Hermes Agent, spike-verified | The bot itself |
| `dosen`, `sessions`, `rooms`, `audit_log` table designs | Carried into the new schema |
| Telegram linking concept | Lecturer onboarding by lecturer code |
| CP-SAT prototype in `hermes-test/solver_ortools.py` | The starting point for the production solver |
| Verification scripts in `hermes-test/` | Permanent regression tests |
