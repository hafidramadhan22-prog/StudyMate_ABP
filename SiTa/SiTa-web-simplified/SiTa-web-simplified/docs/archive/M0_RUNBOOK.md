# M0_RUNBOOK.md — step-by-step guides (schema session · Hermes spike · CPU latency)

> Guides, not decisions (decisions live in DEVELOPMENT_PLAN). Written 17 Jul 2026 (v2.2). Tick the boxes as you go.

## 1. Joint schema session (all 7 people, ~90 min, target 19 Jul)

**Goal:** walk out with `apps/api/app/models.py` (17 tables) and the `/solve` contract v0 (`packages/shared/schemas/`) declared **LOCKED**. After the session, changes = PR + 3-day meeting, no exceptions.

**Prep (each person, BEFORE the call — 20 min):**
- [ ] `git pull`, then run both self-checks locally:
  ```bash
  cd apps/api && pip install -r requirements.txt && python -m app.db      # "OK — 17 tables"
  cd ../../packages/shared/schemas && python solve.py                     # "OK — fixtures validate"
  ```
- [ ] Read ARCHITECTURE §3 (your group's tables) + both fixtures in `packages/shared/fixtures/`.
- [ ] Write down every objection: a column you need that's missing, a type that's wrong, a constraint you can't live with. Leads collect their group's list.

**Agenda:**
1. **(10 min) Table walk-through** — screen-share `models.py`, grouped by main writer:
   J8: `app_users, magic_link_tokens, telegram_links, calendar_accounts, calendar_events, availability` ·
   J3: `sipprop_imports, dosen, topik_proposal, sidang_assignments, sidang_examiners, rooms, sessions` ·
   J4: `scheduling_requests, slot_proposals` · shared: `dosen_preferensi, audit_log`.
2. **(30 min) Objections round.** The acid test per group: *say out loud the first INSERT/SELECT your milestone will run.* If a needed column doesn't exist, that's a real objection; fix it live in `models.py`.
3. **(20 min) `/solve` contract walk-through** — open both fixtures:
   - `structural_example.json`: 6 dosen, 120 min, INFEASIBLE → exactly ONE `next_relaxation` (R1).
   - `sidang_example.json`: discrete tanggal×sesi×room, dual-KK student, min-gap 30.
   J4 confirms: "we can implement request→response as typed." J3 confirms: "the `j3` block carries every M4 constraint we need (KK, window, quota, supervisor≠examiner, rooms, sessions, min-gap)." J8 confirms: "apps/api can build this request from the DB tables."
4. **(10 min) Apply edits live** (or assign with a same-day deadline), rerun both self-checks, then say the words: **"schema and contract v0 are LOCKED."**
5. **(10 min) Leftover kickoff items:** confirm SMTP/bot/OAuth registrations stay with Iqbal+Arya or redistribute · pick the restore-drill date (owner: Fairuz) · fill the reference GPU machine in `infra/README.md` (NFR-03).
6. **(10 min) Exit check:** all 7 laptops show both self-checks green.

**After the call (same day):**
- [ ] Commit as `M0: schema + /solve v0 locked at joint session` + one changelog entry ("v2.x — schema & contract locked, list any edits made").
- [ ] J8: create the initial Alembic migration per `apps/api/README.md` (init → `target_metadata` → `alembic revision --autogenerate -m "initial schema"` → **review the generated file** → commit).

## 2. Hermes Agent spike (Iqbal + Arya, 3 days) — gates ALL M1 Telegram work

**Goal:** ✅/❌ on the 5 capabilities in `infra/README.md`, plus SKU + $/hr + burn projection. Any ❌ → the pre-agreed fallback applies (v1.9 #4 / v2.0 #2) — no re-litigation.

**Day 0 (before touching Azure — 30 min):**
- [ ] Create the Telegram bot: chat @BotFather → `/newbot` → name it (this token is the real one later; store in `.env`, never commit).
- [ ] Azure portal → Subscriptions → check remaining credit. Then **Quotas → Compute**: check GPU vCPU quota for the target family (see Day 1). ⚠️ **Azure for Students often has ZERO GPU quota by default.** If quota = 0, file the quota-increase request NOW (it can take ~a day) — this is exactly the kind of thing the spike exists to discover early. If the request is denied outright: record it as a ❌-level finding and escalate to the supervisor immediately (his VPS? other funding?) — don't burn the 3 days waiting.

**Day 1 — VM + Ollama + model:**
- [ ] Create VM: **Standard_NV36ads_A10_v5** (24 GB A10 — the cheapest 24 GB class) · **Spot** with eviction policy = *Deallocate* · Ubuntu 22.04 LTS · disk ≥128 GB (models are big) · region with A10 Spot capacity (try Southeast Asia first; else Japan East / East US). Record **SKU + Spot $/hr** in `infra/README.md` the moment you see the price.
- [ ] SSH in → install NVIDIA driver (`sudo ubuntu-drivers autoinstall`, reboot, `nvidia-smi` shows the A10) → install Ollama (official curl script).
- [ ] Pick the tool-calling model **from Hermes Agent's own docs** (their recommended local models list): the strongest tool-caller that fits 24 GB (a ~30B-class at Q4 quant ≈ 18–20 GB). `ollama pull` it; record the exact `name:tag` as `HERMES_MODEL` in `.env` (TECH_STACK says "verify before sizing" — this is that verification).
- [ ] Smoke-test Ollama alone: one `/api/chat` call with a tool-schema prompt; confirm it returns a well-formed tool call.
- [ ] **Deallocate the VM before you stop for the day** (Spot billing stops only on deallocate).

**Day 2 — Hermes Agent + the make-or-break test:**
- [ ] Install Hermes Agent per its docs; point its LLM backend at the **local Ollama URL + HERMES_MODEL**. Verify NO cloud key anywhere in its config (principle #1 — its default is cloud Claude Sonnet; that default must be off).
- [ ] Wire the Telegram gateway with the BotFather token, **polling mode**.
- [ ] **Check (1) — the critical one:** message the bot → reply arrives → now the real test: make Hermes present an **inline keyboard** (two buttons) and verify a button **tap round-trips** (Hermes receives the callback and acts on it). FR-J8-05 depends on exactly this.
  - ❌ here → screenshot/log the evidence, message the supervisor **within 24h** (v2.0 #2); pre-agreed default after 3 silent days = gateway pass-through + plain bot for keyboards.
- [ ] **Check (5), parallel (no VM needed):** register a **multi-tenant** app in your own Azure AD (Entra), request `Calendars.Read` + `offline_access`, then sign in with a real `@telkomuniversity` account. Record verbatim what happens: consent granted, or the "Need admin approval" screen (screenshot it). Admin-approval screen → escalation path via supervisor/IT (v2.1 — MS is primary and NOT cuttable).

**Day 3 — tools, cron, polling, verdict:**
- [ ] Stub FastAPI (on the VM or your laptop): one `POST /echo` returning its input. Register it as a Hermes tool. **Check (2):** Hermes calls it with a correct payload on request.
- [ ] **Check (3):** schedule a Hermes cron 2 minutes out → it fires.
- [ ] **Check (4):** a Hermes loop polls the stub every N seconds and reacts when it returns a "pending" item (the status-in-DB pattern, FR-P-06).
- [ ] Fill the ✅/❌ table + SKU + $/hr + projected burn (hrs/day × $/hr × remaining weeks) in `infra/README.md`. Commit it — **the verdict being committed is the M1 start condition.**
- [ ] Deallocate.

**Cost hygiene:** deallocate every evening; Spot eviction mid-work is normal — restart and continue; never leave it running overnight "to save setup time" (the disk persists across deallocation; setup does NOT need redoing).

## 3. CPU-only latency measurement (Ridwan or Fajri, ~1 hour, M1 week 1)

**Goal:** the 45.6 s p50 was measured on an RTX 4060. NFR-03 (v2.0) needs the CPU-only number before someone's demo dies mid-sidang.

- [ ] On a laptop **without** a dedicated GPU: install Ollama → `ollama pull qwen3:4b`.
- [ ] `git pull`, then `cd apps/api/eval`. Open `run.py`: set `MODELS` to qwen3:4b only and `think=True` (the default config — see the README note; the file ships with `think=False`).
- [ ] To keep it under an hour, run a subset: copy the 16 `"tag":"common"` rows from `evalset.jsonl` into a temp file and point `run.py` at it (or just let the full n=61 run while doing something else — thinking-ON on CPU may take a while; that's the data point).
- [ ] `python run.py` → note the printed **p50/p95**. Repeat with `think=False` (fast — minutes).
- [ ] Record in `infra/README.md`: CPU model, RAM, p50 thinking-ON, p50 thinking-OFF.
- [ ] **Decision rule (already in NFR-03, no discussion needed):** CPU p50 ON > 60 s → CPU-only machines run thinking OFF for live demos; the accuracy gate runs only on the reference GPU machine (fill "mesin referensi" in infra/README — it's the RTX 4060 laptop).
