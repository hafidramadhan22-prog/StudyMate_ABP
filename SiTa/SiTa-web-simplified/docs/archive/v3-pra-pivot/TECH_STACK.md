# TECH_STACK.md — SIJADWAL-AI

> Format per DOC_STANDARD: table per layer ("used for" + "why") + an explicit rejected-technologies table. Updated through **v3.0** (Pak Rifki 22 Jul). Key v3.0 shifts: **Microsoft OUT → Google** (Sheet + Calendar), **Hermes model 8B → 3–4B + tuning** (no 24 GB GPU VM), **deploy on member Ubuntu servers**, **notification = Google Calendar invitation** (not ICS).

## Frontend
| Technology | Used for | Why |
|---|---|---|
| React + Vite + TypeScript + Tailwind | crab.fit-style availability form (no-match fallback) + thin approval view + linking page | Most common skill among Tel-U students (ratified v1.9). **v3.0: the coordinator "dashboard" is largely replaced by Bu Mita's Google Sheet surface; the OAuth calendar-connect page is dropped** |
| **Google Sheets API** (v3.0) | Read Bu Mita's student/candidate sheet + write the schedule back (output schema = `publish-s1if`) | The sheet IS Bu Mita's workflow; Microsoft/Excel can't be API-connected (tenant blocked), Google Sheet links can be edited by the agent |

## Backend
| Technology | Used for | Why |
|---|---|---|
| Python FastAPI | OAuth flow, availability API, NLU extraction service | One backend language shared with the solver; lightweight |
| OR-Tools CP-SAT | Scheduling engine (J4) + sidang constraints (J3) | Deterministic, reproducible, auditable — every schedule must be explainable |
| PostgreSQL + SQLAlchemy/Alembic | Availability pool, all tables | Schema evolves across rotating teams → versioned migrations mandatory (ratified v1.9) |
| Pydantic v2 | API contracts/validation | Ships with FastAPI; contract rule in ARCHITECTURE §2 (ratified v1.9) |

## AI
| Technology | Used for | Why |
|---|---|---|
| Rule-based/regex (default, runs FIRST) | Classification & predictable schedule patterns ("Senin 10:00") | Resource-cheap; the LLM only sees the ambiguous tail |
| **qwen3:4b (thinking ON) via Ollama — default LLM** | NLU fallback: schedule extraction from chat, event classification | **M1 bake-off winner in every configuration** (n=61: field 81%, intent 52/61, exact 31/61, RAM 3.9 GB — vs hermes3's 75%/40/16 at 5.6 GB). Default config = thinking ON: accuracy is the graded success criterion #2, and rule-based handles common patterns so the LLM only sees the hard tail. Latency cost p50 45.6s is absorbed by a relaxed LLM-fallback NFR (≤60s) + a holding message. Model name lives only in `.env` — design stays model-agnostic (DEVELOPMENT_PLAN v1.3) |
| bge-m3 via Ollama (stretch) | Topic-similarity matching for J3 | Multilingual; stretch goal, never a milestone blocker (ratified v1.9) |
| Hermes backend model = **qwen3 3–4B + tuning** (local, tool-calling) | Hermes Agent's reasoning/tool-calling backend | Must be local/self-hosted (principle #1). **v3.0: downsized from 8B (too slow — ~45 s–2 min/msg); use 3–4B + prompt/hyperparameter tuning** (Pak Rifki). The gemma-31B/24 GB VM plan (v2.5) is dropped. Distinct from the qwen3:4b NLU model |

## Infra
| Technology | Used for | Why |
|---|---|---|
| **Hermes Agent (Nous Research) — orchestrator** (replaces n8n, v1.5) | Orchestration (J8→J4→J3), Telegram gateway, cron, status-in-DB handoff, **Google Sheet read/write (v3.0)**; **calls** the deterministic tools (extraction, CP-SAT) — never schedules | Self-hosted agent platform (persistent memory, skills, cron, messaging gateway, MCP). **Backend = local Ollama, qwen3 3–4B** (never cloud Sonnet — principle #1); dev laptop → member **Ubuntu servers** (v3.0) |
| Docker Compose | All services | Portability laptop → Azure Ubuntu server → on-prem server |
| **Azure Ubuntu servers (per member, v3.0)** | Deploy target — each member registers one; team picks which/how-many | Replaces "one big GPU VM" (v2.5) — with a 3–4B Hermes model no 24 GB GPU is needed; use plain Ubuntu servers (not Windows) |
| Fernet / cryptography | OAuth token encryption (NFR-02) | Satisfies the encrypted-token principle with no extra infra (ratified v1.9) |
| **Google Calendar invitation** (v3.0 — replaces email+ICS) | Booking notifications | Invitation lands directly in the dosen's calendar ("lebih humanly" — Pak Rifki), cross-platform to Outlook; sent from a dedicated Google account. ⚠️ verify invitation-vs-ICS |

## Rejected — and why
| Technology | Rejection reason |
|---|---|
| MCP as the primary integration protocol | Was superseded by n8n workflows (v1.0); n8n is now replaced by Hermes Agent (v1.5), which **supports MCP natively** — so MCP may return as a Hermes tool-integration path (revisit if needed) |
| n8n | Chosen as orchestrator in v1.0/v1.1, then **replaced by Hermes Agent** (supervisor decision, v1.5) — Hermes is the post-KP agent foundation. Trade-off recorded: lost n8n's visual, hand-over-friendly workflows (the original v1.0 rationale) |
| Gemma 4B | Replaced by Qwen3 4B in v1.0 (better instruction-following + multilingual fit) — Qwen3 is now the default NLU model (v1.3) |
| hermes3 (8B) | Lost the M1 bake-off in every configuration (field 75% / intent 40/61 / exact 16/61, RAM 5.6 GB — vs qwen3's 81% / 52/61 / 31/61 at 3.9 GB). Only ever considered because "Hermes" was misread as this model instead of Hermes Agent — see DEVELOPMENT_PLAN v1.3 |
| TypeScript backend (Drizzle+Zod) | Solver & NLU are all Python; two backend languages with no benefit |
| WhatsApp Business API | Paid; unofficial/WA Web path later (ban risk) — Telegram first |
| LangGraph/CrewAI etc. | Code-based orchestration is hard to hand over between cohorts |
| Calendar webhooks in dev | Require public HTTPS; dev laptops use periodic polling |
| LLM for scheduling decisions | Not reproducible/auditable — violates principle #3 |
| **Microsoft OAuth / Outlook calendar (v3.0)** | Campus MS tenant **blocks** the connection (IT-confirmed — "reads all email/calendar"). Dropped; can't read dosen calendars → availability = Telegram + form. Was briefly "primary" in v2.1; reversed v3.0 |
| **Reading dosen calendars for availability (v3.0)** | Blocked by the above; availability now comes only from Telegram + crab.fit form |
| **gemma-31B / 24 GB GPU VM for Hermes (v3.0)** | 8B was already too slow; downsized to 3–4B + tuning → no big GPU needed. `hermes3` and Gemma 4B remain rejected (above) |
| **BERT / encoder-only for NLU** | Task = intent + structured slot extraction over messy ID/EN; needs fine-tuning data we don't have (only n=61) and breaks the Ollama/model-agnostic/eval-harness setup. Generative qwen3:4b won the bake-off zero-shot |
