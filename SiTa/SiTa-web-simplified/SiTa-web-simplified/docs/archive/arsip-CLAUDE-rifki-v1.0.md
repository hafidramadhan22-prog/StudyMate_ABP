> ⚠️ DOKUMEN ASLI PEMBIMBING (v1.0). Sebagian sudah TERTIMPA hasil meeting Q&A 14 Jul (Telegram bot kembali masuk scope, proposal dipecah per judul, Azure dev, Hermes out). Versi HIDUP = repo/docs/DEVELOPMENT_PLAN.md (changelog v1.1). Disimpan di sini sebagai arsip sumber.

# CLAUDE.md — SIJADWAL-AI

Sistem penjadwalan terintegrasi untuk Fakultas Informatika, Telkom University. Menggabungkan 3 problem dari list "AI Mapped" (No 3 — Scheduling + topik dosen sidang, No 4 — Scheduling struktural, No 8 — AI Assistant monitoring notifikasi calendar) jadi satu pipeline. Nama kerja **SIJADWAL-AI** — placeholder, ganti kalau sudah ada nama resmi.

**Konteks tim:** dikerjakan mahasiswa Kerja Praktik (KP) saat ini, dilanjutkan mahasiswa Computing Project atau maintainer yang di-hire bulanan (dibiayai proposal dana internal kampus). Tim akan berganti-ganti — dokumen ini dan `docs/DEVELOPMENT_PLAN.md` WAJIB dibaca & di-update sebelum ubah arsitektur, jangan diam-diam menyimpang.

## Non-negotiable principles

1. **On-premise wajib untuk semua komponen AI.** LLM = Ollama lokal saja. Tidak ada data dosen/mahasiswa/jadwal yang dikirim ke LLM API cloud (OpenAI, Anthropic, Gemini API, dst).
2. **Satu-satunya exception eksternal yang diizinkan: OAuth ke Google Calendar API / Microsoft Graph (Outlook).** Ini calendar sync standar (bukan AI cloud), read-only scope (free/busy + judul event) saja — jangan minta scope lebih luas dari yang perlu.
3. **Constraint matching & pencarian slot = solver deterministik (OR-Tools / CP-SAT), BUKAN LLM.** Jadwal harus reproducible & bisa diaudit ("kenapa dosen A dijadwalkan begini" harus punya jawaban pasti). LLM hanya dipakai untuk tugas NLU: klasifikasi jenis event kalender (event/meeting/deadline) dan opsional topic-similarity embedding untuk matching topik sidang. Jangan taruh logic penjadwalan di dalam prompt.
4. **SiPProp adalah single source of truth** untuk data dosen, topik proposal, Kelompok Keahlian (KK), dan jumlah bimbingan. MVP: import manual/berkala (belum ada API terkonfirmasi — lihat open items). Jangan re-entry data dosen secara manual di sistem ini.
5. **Mesin ini akan dipakai lintas project ke depan** (server di-share, bukan didedikasikan untuk SIJADWAL-AI saja). Jaga modularitas: tiap agent (Judul 8 / 4 / 3) harus bisa jalan independen dan dipanggil via n8n workflow — jangan dibangun sebagai satu monolith yang saling hardcode.
6. **Fairness/beban kerja dosen jadi pertimbangan eksplisit** di constraint Judul 3 — pakai kolom "jumlah bimbingan" dari SiPProp supaya penguji tidak numpuk ke dosen yang sama terus-menerus.

## Stack

- **Orchestrator:** n8n (self-hosted, workflow visual) — dipilih karena maintainability lintas mahasiswa lebih penting daripada fleksibilitas framework agentic berbasis kode (LangGraph/CrewAI dkk).
- **Backend / constraint solver:** Python (FastAPI) + Google OR-Tools (CP-SAT).
- **Database:** PostgreSQL.
- **LLM serving:** Ollama.
  - **Qwen3 4B** — default untuk klasifikasi event kalender & tugas NLU lain. Tool-calling capable, multilingual (Bahasa Indonesia cukup baik), ringan (jalan di laptop 8–16GB RAM tanpa GPU).
  - **Hermes3** — tetap di-`ollama pull` di instance yang sama untuk project lain ke depan (server dishare lintas project). Tidak dipakai di core logic SIJADWAL-AI kecuali Qwen3 terbukti kurang reliable di tool-calling saat testing.
- **Calendar integration:** Google Calendar API + Microsoft Graph API (OAuth2), via web connector — dosen menyambungkan kalender secara manual/opt-in.

## Commands

_Placeholder — isi setelah repo di-scaffold (M0)._

## Git workflow

- Kerja di `develop` / feature branch (`feature/m1-calendar-connector`, dst), jangan commit langsung ke `main`.
- PR per milestone, reference ID milestone (M0–M6, lihat `docs/DEVELOPMENT_PLAN.md` §6) di commit message.
- Serah terima antar mahasiswa = wajib update dokumen ini + DEVELOPMENT_PLAN §8 (open items) sebelum handover, bukan cuma serah terima kode.

## Conventions

- OAuth token dosen disimpan terenkripsi; scope read-only saja.
- Setiap project baru yang numpang di mesin/Ollama instance ini harus didaftarkan di `docs/DEVELOPMENT_PLAN.md` §9 (resource/model pool) supaya tidak bentrok RAM.
- Semua keputusan & perubahan scope dicatat sebagai changelog di puncak `docs/DEVELOPMENT_PLAN.md`, bukan ditimpa diam-diam.

## Key docs

`docs/DEVELOPMENT_PLAN.md` — plan lengkap: keputusan, arsitektur, skema data, milestone, risiko, open items.
