# workflows/ — Hermes Agent skills & config

Hermes Agent (the orchestrator — **replaces n8n**, v1.5) skills/config are version-controlled here, in Hermes's export format. Naming: `j8-telegram-intake`, `j4-scheduling-trigger`, etc. Hermes owns the Telegram gateway + cron and **calls** `apps/api` and `apps/solver` as tools — it never schedules (principle #3).

_(Previously n8n workflow JSON exports; n8n was replaced by Hermes Agent — see DEVELOPMENT_PLAN v1.5.)_
