# eval — NLU extraction regression gate

The acceptance instrument for the ≥90% extraction criterion (success criterion #2 · SPEC NFR-05 / FR-J8-07). Runs the shared prompt over a fixed eval set and scores intent + slot fields. **Any prompt or model change is re-run here before merge** (CLAUDE conventions).

## Files
| File | What |
|---|---|
| `evalset.jsonl` | n=61 labeled cases, mixed ID/EN (`input` + `expected` {intent, slots}) |
| `prompt.txt` | shared system prompt — one prompt for every model, so the bake-off is fair |
| `run.py` | calls Ollama `/api/chat` per row (JSON schema forced, temp 0), writes a dump, prints field/intent/exact + p50/p95 + RAM |
| `rescore.py` | re-scores existing dumps without re-running the models |
| `dump_qwen3_4b.jsonl` · `dump_qwen3_4b_nothink.jsonl` · `dump_hermes3.jsonl` | saved model outputs from the M1 bake-off |

## Run
```bash
ollama pull qwen3:4b
python run.py        # choose model(s) via MODELS in run.py
python rescore.py    # score the committed dumps, no model calls
```
Scoring: `field` = intent + 4 fields/slot (hari, mulai, selesai, status), positional after sort · `intent` = intent-only match · `exact` = intent AND all slots.

Note: `run.py` sets `think=False` for qwen3 (the no-think config). To score the **default** config (qwen3:4b thinking ON — DEVELOPMENT_PLAN v1.3), set `think=True`.

## M1 bake-off result (n=61; identical prompt & scorer)
| Model | field | intent | exact | p50 | RAM |
|---|---|---|---|---|---|
| **qwen3:4b thinking ON — DEFAULT** | 81% | 52/61 | 31/61 | 45.6s | 3.9 GB |
| qwen3:4b no-think | 75% | 47/61 | 19/61 | 3.7s | 3.9 GB |
| ~~hermes3 (8B)~~ — **REJECTED** | 75% | 40/61 | 16/61 | 4.2s | 5.6 GB |

**hermes3 was tested and rejected** — it lost in every configuration and was only ever a candidate because "Hermes" was misread as this model instead of **Hermes Agent** (the platform); see DEVELOPMENT_PLAN v1.3. `dump_hermes3.jsonl` is kept as the evidence, and `rescore.py` still reads it.

No model clears 90% alone (best: field 81%). Closing that gap — qwen3-specific prompt tuning + rule-based coverage of common patterns — is M1 work (FR-J8-07). The gate = intent ≥90% AND slot-field ≥90% on the *common*-tagged subset, exact match secondary (SPEC §6 OQ#2).
