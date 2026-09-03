> ⚠️ DOKUMEN ASLI PEMBIMBING (v1.0) — arsip. Versi HIDUP dengan changelog v1.1 ada di repo/docs/DEVELOPMENT_PLAN.md. Baca kritis (pesan pembimbing sendiri).

# SIJADWAL-AI — Development Plan

**Integrasi Judul 3, 4, 8 (List Problem & Solution — AI Mapped)** · v1.0 · 14 Juli 2026 · Basis: diskusi perencanaan + data SiPProp (Sistem Penilaian Proposal) + list KK resmi Informatika Tel-U.

> **Project context:** implementasi di Fakultas Informatika (FIF), Telkom University. Dikerjakan mahasiswa Kerja Praktik (KP) saat ini; dilanjutkan mahasiswa Computing Project atau maintainer yang di-hire per bulan (dibiayai proposal dana internal kampus). Server produksi **belum dibeli** — development awal berjalan di laptop masing-masing kontributor. Setiap keputusan di bawah harus tetap masuk akal untuk tim yang berganti-ganti tiap semester, bukan cuma untuk tim saat ini.
>
> **Changelog v1.0:** dokumen awal, hasil sintesis diskusi 14 Jul 2026 — scope 3 problem digabung jadi 1 pipeline, Judul 8 dipivot dari chatbot WA/Telegram ke Calendar OAuth connector, sumber data dosen-topik dikonfirmasi sebagai SiPProp, orchestrator n8n + model Qwen3 4B (Hermes3 disiapkan untuk project lain di mesin yang sama).

---

## 0. Key Decisions (Summary)

| Decision | Choice | Rationale |
|---|---|---|
| Scope | Gabung Judul 3 + 4 + 8 jadi satu pipeline, bukan 3 sistem terpisah | Diagram awal sudah menunjukkan dependency: input kalender → mesin penjadwalan umum → penjadwalan sidang |
| Sumber data dosen/topik/KK | **SiPProp** (Sistem Penilaian Proposal, existing system tim IKN) — bukan build baru | Data sudah ada & terkelola; MVP = import manual/berkala, API jadi open item (§8) |
| Input layer (Judul 8) | **Calendar OAuth connector** (Google Calendar / Microsoft Outlook), dosen konek manual via web | Keputusan eksplisit 14 Jul 2026 — mengganti rencana awal chatbot WA/Telegram (n8n/Hermes sebagai NLU chat) |
| Orchestrator | **n8n** (self-hosted, low-code) | Maintainability lintas mahasiswa KP/CP yang bergantian > fleksibilitas framework agentic berbasis kode |
| Logic penjadwalan | **OR-Tools CP-SAT** (deterministik), bukan LLM | Jadwal harus reproducible & auditable, tidak boleh berbasis generasi teks |
| LLM default | **Qwen3 4B** via Ollama | Tool-calling capable, multilingual (Indonesia cukup baik), ringan — jalan di laptop 8–16GB RAM tanpa GPU |
| LLM tambahan | **Hermes3** tetap di-pull di Ollama instance yang sama | Permintaan eksplisit: mesin ini akan dipakai lintas project lain ke depan, bukan didedikasikan SIJADWAL-AI saja |
| Infra saat ini | Dev di laptop masing-masing; server on-prem belum dibeli/ditentukan | Spek server final = open item (§8); rekomendasi spek dev laptop di §7 |
| Database | PostgreSQL, single instance | Cukup untuk skala fakultas (puluhan dosen, event kalender + jadwal sidang) |

---

## 1. Problem & Pipeline

Tiga item saling berhubungan, bukan sistem independen:

- **No 8 — AI Assistant monitoring notifikasi calendar (event, meeting, deadline):** dosen belum punya cara otomatis menyalurkan ketersediaan mereka ke sistem penjadwalan fakultas; semua masih manual per-kegiatan.
- **No 4 — Scheduling struktural:** belum ada availability pool terpusat; jadwal rapat/kegiatan struktural bentrok karena tidak ada single source of truth.
- **No 3 — Scheduling + topik dosen sidang:** penjadwalan sidang manual, matching penguji ke bidang/KK & topik rawan bentrok dan rawan numpuk ke dosen tertentu.

**Pipeline:**

```mermaid
flowchart TD
    subgraph J8["Judul 8 — Calendar Sync Agent"]
        G[Google Calendar API]
        O[Microsoft Graph / Outlook API]
        WEB[Web connector — dosen opt-in OAuth]
        CLS["Klasifikasi event (Qwen3 4B)<br/>event / meeting / deadline"]
    end

    subgraph KAL["Kalender Bersama"]
        DB[(PostgreSQL<br/>availability pool)]
    end

    subgraph J4["Judul 4 — Mesin Penjadwalan Agent"]
        SOLVE1["OR-Tools CP-SAT<br/>cari slot, rekomendasi, booking"]
    end

    subgraph J3["Judul 3 — Penjadwalan Sidang Agent"]
        SOLVE2["OR-Tools CP-SAT + constraint KK/topik<br/>+ load balancing (jumlah bimbingan)"]
    end

    SIPPROP[("SiPProp<br/>dosen · topik proposal · KK · jumlah bimbingan<br/>(import manual/berkala)")]

    WEB --> G
    WEB --> O
    G --> CLS
    O --> CLS
    CLS --> DB
    DB --> SOLVE1
    SOLVE1 --> SOLVE2
    SIPPROP --> SOLVE2
    SOLVE2 --> RESULT[Jadwal sidang + notifikasi]
```

Orchestrasi handoff antar 3 agent (n8n): Agent Judul 8 update kalender bersama → trigger Agent Judul 4 mencari slot kosong → begitu ada permintaan sidang, trigger Agent Judul 3 untuk constraint tambahan (KK, topik, beban bimbingan) → hasil booking + notifikasi ke dosen terkait.

---

## 2. Sumber Data — SiPProp

**SiPProp** (Sistem Penilaian Proposal, dikembangkan tim IKN, live untuk TA 2025/2026) punya halaman "Topik Proposal" per Kelompok Keahlian (KK) berisi data yang persis dibutuhkan Judul 3:

| Kolom | Isi |
|---|---|
| Kode Dosen | 3 huruf, unik per dosen |
| Nama | Nama lengkap dosen |
| Topik Proposal | Teks bebas, bisa multi-topik per dosen |
| Deskripsi | Detail topik (icon "eye" di UI asli) |
| Jumlah Bimbingan (PBB1) | Angka — dipakai untuk load balancing constraint |

**Kelompok Keahlian (KK) resmi — 4 kelompok:**
1. Communication and Information Technology Infrastructure (CITI)
2. Data Science and Intelligent Systems (DSIS)
3. Integrated System, Intelligence, and Human Oriented Technologies *(singkatan resmi belum dikonfirmasi — lihat §8)*
4. Software Engineering and Algorithm (SEAL)

**Status integrasi:** belum ada API terkonfirmasi dari SiPProp. MVP = import manual/berkala (export dari UI SiPProp → CSV → load ke DB SIJADWAL-AI). Jangan re-entry data dosen secara manual — SiPProp tetap single source of truth.

---

## 3. Database (skema awal, PostgreSQL)

| Tabel | Isi | Sumber |
|---|---|---|
| `dosen` | kode, nama, kk, email | Import dari SiPProp |
| `topik_proposal` | dosen_id, topik, deskripsi, jumlah_bimbingan | Import dari SiPProp |
| `calendar_accounts` | dosen_id, provider (google/outlook), oauth_token (terenkripsi), scope, connected_at | Web connector (Judul 8) |
| `calendar_events` | account_id, judul, deskripsi, start, end, jenis (event/meeting/deadline — hasil klasifikasi LLM), busy_status | Sync dari Google/Outlook API |
| `availability` | dosen_id, slot_start, slot_end, status | Turunan dari `calendar_events`, dipakai solver |
| `scheduling_requests` | jenis (sidang/rapat_struktural), requester, constraint_json, status | Trigger dari koordinator sidang / admin |
| `sidang_assignments` | request_id, mahasiswa, dosen_penguji[], kk_match, slot | Output Agent Judul 3 |
| `audit_log` | siapa akses apa, kapan | Semua akses data dosen/jadwal |

---

## 4. Agent Breakdown

| Agent | Trigger | Input | Processing | Output | Handoff |
|---|---|---|---|---|---|
| **Judul 8 — Calendar Sync** | Dosen connect calendar (one-time) + sync berkala (webhook/poll) | Event Google/Outlook Calendar | LLM (Qwen3 4B): klasifikasi jenis event dari judul/deskripsi. Deterministik: parse waktu, busy/free | `availability` table terupdate + notifikasi deadline/meeting mendatang | → trigger Judul 4 saat availability berubah |
| **Judul 4 — Mesin Penjadwalan** | Ada `scheduling_request` baru (rapat struktural / permintaan umum) | `availability` semua dosen terkait, durasi & constraint kegiatan | Deterministik: OR-Tools CP-SAT cari slot bebas dari semua peserta, rank rekomendasi | Slot direkomendasikan / booking terkonfirmasi | → jika jenis = sidang, trigger Judul 3 |
| **Judul 3 — Penjadwalan Sidang** | Handoff dari Judul 4 untuk request jenis sidang | `availability` + `topik_proposal` (KK, jumlah_bimbingan) + topik mahasiswa | Deterministik: constraint hard (KK cocok) + soft (load balancing by jumlah_bimbingan) + opsional embedding similarity topik (bukan LLM generatif) | `sidang_assignments` + notifikasi ke penguji & mahasiswa | Selesai — log ke audit |

**Prinsip pembagian kerja LLM vs deterministik:** LLM cuma dipanggil untuk NLU (klasifikasi teks event, opsional embedding topik). Keputusan penjadwalan (siapa dapat slot apa, siapa jadi penguji) selalu lewat solver deterministik supaya hasilnya bisa dijelaskan & diulang persis.

---

## 5. LLM & Compute Strategy

**Kebutuhan AI di sistem ini ringan** — bukan chatbot Q&A generatif, cuma klasifikasi teks pendek + opsional embedding. Karena itu:

- **Model default: Qwen3 4B** via Ollama — multilingual (Indonesia cukup baik), mendukung tool-calling/function-calling terstruktur (dibutuhkan agent untuk memanggil solver/DB sebagai "tool"), quantized jalan di ~4-6GB RAM, CPU-only cukup untuk beban rendah (puluhan dosen, bukan ribuan user).
- **Hermes3** tetap disiapkan di instance Ollama yang sama (bukan dipakai di core logic SIJADWAL-AI) — permintaan eksplisit karena mesin akan dipakai project lain ke depan. Perlu dicatat di §9 supaya alokasi RAM/resource dua model ini tidak bentrok saat server produksi ditentukan.
- **Escalation path** kalau Qwen3 kurang reliable di tool-calling saat testing: swap ke Hermes3 di node n8n terkait — tidak perlu ubah arsitektur karena akses model selalu lewat Ollama API yang model-agnostic.
- Pertimbangkan mulai dari **rule-based/regex** untuk klasifikasi event sebelum pakai LLM sama sekali, kalau pola judul event cukup predictable (mis. "Rapat", "Deadline", "Sidang") — lebih hemat resource, sesuai constraint waktu 1–2 jam/hari.

---

## 6. Milestones

Estimasi durasi mengasumsikan mahasiswa KP bekerja mendekati full-time pada project ini; checkpoint keputusan dari Rifki dianggarkan ~1–2 jam/hari (sesuai constraint workstream-nya).

| # | Milestone | Isi | Estimasi |
|---|---|---|---|
| M0 | Setup | Scaffold repo, environment dev per laptop (Ollama + `ollama pull qwen3:4b` + `ollama pull hermes3`, n8n, PostgreSQL lokal), skema DB awal | 1 mgg |
| M1 | Calendar Connector (Judul 8) | Web OAuth connect (Google + Outlook), fetch event, klasifikasi jenis event, tulis ke `availability` | 2–3 mgg |
| M2 | Import data SiPProp | Script/admin upload CSV Topik Proposal per KK → tabel `dosen` + `topik_proposal` | 1 mgg |
| M3 | Mesin Penjadwalan (Judul 4) | Constraint solver dasar (CP-SAT): cari slot kosong, rekomendasi, booking; dibungkus sebagai service yang dipanggil n8n | 2 mgg |
| M4 | Penjadwalan Sidang (Judul 3) | Tambah constraint KK-match + load balancing (jumlah_bimbingan) + opsional embedding topik | 2 mgg |
| M5 | Orkestrasi n8n | Wire up handoff Judul8 → Judul4 → Judul3, notifikasi (email/push) | 1 mgg |
| M6 | Testing & handover docs | End-to-end test, ukur akurasi klasifikasi & zero-conflict scheduling, tulis dokumentasi handover untuk maintainer berikutnya | 1–2 mgg |

Total ≈ **10–12 minggu**, realistis untuk durasi KP (biasanya 1 semester).

---

## 7. Rekomendasi Spek Dev (laptop, sebelum server dibeli)

| Kebutuhan | Minimum | Nyaman |
|---|---|---|
| RAM | 8GB (Qwen3 4B jalan, agak mepet kalau bareng Postgres + n8n + browser) | 16GB |
| CPU | 64-bit modern, dukung AVX2 | 8-core+ |
| GPU | Tidak wajib — CPU-only cukup untuk model 3-4B beban rendah | 6-8GB VRAM (RTX 3050/4060) kalau mau respons lebih cepat |
| Storage | SSD 256GB free | NVMe SSD 512GB+ |

---

## 8. Open Items

| # | Item | Status |
|---|---|---|
| 1 | Akses API SiPProp (bukan cuma export manual) — perlu konfirmasi ke tim IKN | Belum dikonfirmasi |
| 2 | Singkatan resmi KK ke-3: "Integrated System, Intelligence, and Human Oriented Technologies" | Belum dikonfirmasi (3 KK lain sudah punya singkatan: CITI, DSIS, SEAL) |
| 3 | Spek & budget server produksi on-premise | Belum ditentukan/dibeli — §7 hanya rekomendasi utk dev laptop |
| 4 | Siapa admin/koordinator sidang yang trigger `scheduling_request` — perlu role & akses dashboard | Belum didesain |
| 5 | Kebijakan resource-sharing Ollama (Qwen3 + Hermes3) kalau ada project lain jalan bersamaan di server yang sama | Perlu dokumentasi RAM budget begitu spek server final (mengikuti pola TabrieTech §5 RAM budget) |
| 6 | SOP handover formal antar mahasiswa KP/CP/hired maintainer | Belum ada — sebaiknya jadi bagian dari M6 |
| 7 | Notifikasi channel final (email vs push vs in-app) untuk hasil penjadwalan | Belum diputuskan |

---

## 9. Infra / Shared Machine Notes

Server produksi belum ada — bagian ini akan diisi begitu spek/lokasi server ditentukan (ikut pola `docs/ARCHITECTURE.md` §RAM budget di project TabrieTech sebagai referensi format). Yang sudah pasti sebagai kebijakan: setiap project baru yang numpang di mesin/Ollama instance yang sama **wajib didaftarkan di sini** (model yang dipakai, estimasi RAM, jam pemakaian) supaya tidak bentrok resource dengan SIJADWAL-AI.

---

*Next step: M0 — scaffold repo & environment dev.*
