# infra/
Catatan deploy & migrasi server (laptop → Azure PAYG (M5+) → on-prem FIF).

## ⭐ KEPUTUSAN INFRA (v2.5, 19 Jul 2026)
- **M1–M4: semua di laptop Iqbal** (RTX 4060 8 GB, i9-13900HX, 16 GB) — deterministic stack + qwen3:4b NLU + Hermes dengan qwen3:8b @64K (config spike). Tanpa cloud sama sekali.
- **M5+: Azure PAYG GPU VM (~24 GB)** untuk Hermes + model gemma-31B-class + staging 24/7 — **dana pribadi Iqbal interim** (simpan bukti bayar; reimburse via proposal dana). SKU + $/jam diisi saat provisioning M5.
- **ACTION SEKARANG: ajukan request quota GPU di subscription PAYG** — approval-nya yang lama, bukan setup-nya; harus beres sebelum M5 (±14 Agt).
- Prasyarat M1 di laptop: **install Docker Desktop** (compose postgres + backup service; verifikasi `alembic upgrade head` lokal).

## Azure (v1.9)
- **⚠️ Finding spike Day 0 (17 Jul 2026): Azure for Students TIDAK bisa dipakai untuk GPU VM.** Quota family NVADSA10v5 = 0 (SEA / Japan East / East US, semua "high demand"), auto-approval ditolak, dan support ticket diblokir: *"Your subscription isn't eligible for a quota increase — upgrade to Pay-As-You-Go"*. Berlaku untuk semua family GPU, bukan cuma A10. Alternatif infra sedang dieksplorasi; keputusan final = pembimbing/tim.
- Subscription: **Azure Student credit milik Iqbal (~$100)** — pindah ke akun anggota lain jika kredit habis (DEVELOPMENT_PLAN §0c#9).
- GPU VM (Hermes Agent + model tool-calling ~24 GB, Spot, deallocate saat idle): provisioning + **Hermes spike 3 hari** = **Iqbal (J8) + Arya (J4)**.
- Hasil spike dicatat DI SINI per kapabilitas (✅/❌): (1) Telegram polling gateway + inline keyboard/callback · (2) call local HTTP tool · (3) cron · (4) status-in-DB polling loop · (5) verifikasi consent OAuth Microsoft di tenant @telkomuniversity — perlu admin consent atau tidak. **Microsoft = provider utama (kampus pakai tenant MS — CeLOE MS SSO; v2.1), TIDAK boleh di-cut: kalau consent terblokir, eskalasi minta tenant admin consent via pembimbing/IT.** Google = sekunder (cut ladder C1). Catat juga SKU VM + $/jam + proyeksi burn (REVIEW MN2). ❌ → kapabilitas itu dibangun sebagai Python worker di apps/api DI BELAKANG gateway Hermes (gateway wajib — v1.9 #4). **Khusus ❌ pada (1): eskalasi ke pembimbing ≤24 jam dengan bukti; default pra-sepakat jika 3 hari tak dijawab = gateway mode pass-through + bot polos untuk keyboard (v2.0 #2).**

### Verdict spike (18 Jul 2026 — Iqbal + Arya)
Kapabilitas platform Hermes dites fungsional di **laptop RTX 4060 (8 GB VRAM)** — VM Azure GPU diblokir (lihat finding di atas). Model spike: **qwen3:8b @ num_ctx 64K** (Hermes wajib ≥64K context) via Ollama lokal. Config: Hermes v0.18.2, `provider: custom` → `http://localhost:11434/v1`, **nol cloud key** (prinsip #1 terverifikasi — `.env` Hermes hanya `OPENAI_API_KEY=ollama` dummy).

| # | Kapabilitas | Verdict | Bukti |
|---|---|---|---|
| 1 | Telegram polling gateway + inline keyboard/callback | ✅ | Tool `clarify` render 2 tombol, tap "Teh" → `clarify button resolved (choice='Teh')` → bot lanjut sesuai pilihan. FR-J8-05 OK. |
| 2 | Call local HTTP tool | ✅ | Stub FastAPI `/echo` didaftarkan via MCP stdio; bot panggil `mcp__sijadwal_stub__echo` payload benar → `POST /echo 200 OK`, respons mentah tampil di chat. |
| 3 | Cron | ✅ | Cron 1×-2-menit dibuat 00:45, fire otomatis 00:48 kirim pesan tanpa trigger user. Bonus: cron job bisa panggil tool saat fire. |
| 4 | Status-in-DB polling loop | ✅ | Bot poll `check_status` berulang; stub di-flip `empty`→`pending` di tengah; bot deteksi `pending` → kirim "ADA REQUEST PENDING". FR-P-06 OK. |
| 5 | Consent OAuth Microsoft @telkomuniversity | ⚠️ **ADMIN CONSENT WAJIB** | Tes 18 Jul via Graph Explorer, login `iqbaltsanyp@student.telkomuniversity.ac.id` → layar **"Perlu persetujuan — Aplikasi ini memerlukan persetujuan admin Anda"** untuk *Read user calendars* (`Calendars.Read`), *View users' basic profile*, *Maintain access* (`offline_access`) — persis scope yang SiTa butuhkan. User consent DIMATIKAN di tenant Telkom (Directory ID `90affe0f-c2a3-4108-bb98-6ceb4e94ef15`, domain `telkomuniversity.ac.id`; student & staff satu tenant). **Ada admin consent workflow** (kolom alasan + tombol "Minta persetujuan") → jalur resmi tersedia. |

**Implikasi Check 5 (v2.1 — MS provider utama, TIDAK di-cut):**
- Dosen **tidak akan bisa** connect kalender MS sampai app SiTa di-approve admin IT Telkom. Ini blocker demo/produksi, **bukan** blocker development (dev bisa jalan pakai Google Calendar atau akun MS pribadi).
- **Eskalasi harus dimulai awal** — approval birokrasi kampus lama. Jalur: pembimbing → IT Telkom (grup, bukan DM — v2.0).
- Yang diminta ke IT nanti: admin consent untuk app SiTa (delegated `Calendars.Read` + `offline_access`). Pertimbangkan menawarkan app didaftarkan **single-tenant di tenant Telkom & dikelola IT** — biasanya lebih mudah di-approve daripada app multi-tenant eksternal.
- **KONFIRMASI FINAL dengan app sendiri (18 Jul malam):** app multi-tenant `SiTa Spike` (client ID `06b39406-c356-4cd2-bfc7-2baf057629d4`, tenant pribadi Iqbal via Azure PAYG) + delegated `Calendars.Read`/`offline_access`/`User.Read` → sign-in akun student → layar **"Perlu persetujuan — memerlukan persetujuan admin"** yang sama. Bukan artefak Graph Explorer; kebijakan tenant memblokir SEMUA app eksternal. Detail tambahan: (a) app berstatus **"belum diverifikasi"** (no publisher verification) — kemungkinan kebijakan tenant menarget unverified publishers; opsi termudah untuk produksi = IT mendaftarkan app **single-tenant di dalam tenant Telkom** (tanpa butuh publisher verification); (b) footer login mengonfirmasi staff (`@telkomuniversity.ac.id`) & mahasiswa (`@student.`) **satu tenant** → hasil tes student berlaku untuk akun dosen.

**Kendala tenant (18 Jul, RESOLVED):** Akun student = user biasa di tenant Telkom → blade Entra ID 401; akun MS pribadi tanpa tenant. Diselesaikan dengan sign-up Azure PAYG pribadi Iqbal (tenant `iqbal1232004gmail.onmicrosoft.com`, Entra Free — **$0 selama tidak ada resource dibuat**; hanya App registration).

**Catatan model (verifikasi TECH_STACK):** qwen3:8b LOLOS semua single-step tool call, tapi **nyasar di alur multi-step otonom** (check 4 gagal 2× dulu: subagent coba `execute_code` [diblokir kebijakan keamanan Hermes — fitur, bagus] lalu ketik nama tool sbg command bash). Baru lolos setelah instruksi eksplisit "jangan delegate/execute_code/terminal" + reset sesi. → **Produksi WAJIB model tool-calling kelas 24 GB** (`gemma4:31b` Q4 ≈ 19–21 GB, rekomendasi docs Hermes untuk full agentic + tool). qwen3:8b hanya untuk buktikan platform.
- **SKU VM + $/jam + proyeksi burn: TERTUNDA** — bergantung keputusan infra (Azure PAYG / VPS pembimbing / cloud GPU lain spt RunPod/Vast). Sizing 24 GB belum bisa diukur sampai ada GPU 24 GB.

## Backup & restore (NFR-08)
- Nightly `pg_dump` = service `backup` di docker-compose (retensi 7 hari, folder `backups/` — gitignored, isinya data dosen).
- Restore: `docker compose exec -T postgres psql -U $POSTGRES_USER $POSTGRES_DB < backups/sita-YYYY-MM-DD.sql` — **latihan restore 1× sebelum M6** (owner: **Fairuz** — v2.1).
- Mesin referensi gate akurasi (NFR-03 v2.0): **laptop Iqbal — RTX 4060 Laptop 8 GB VRAM, i9-13900HX (24C/32T), RAM 16 GB.** Semua pengukuran gate akurasi (NFR-05) dijalankan di sini.

## Pengukuran CPU-only (NFR-03 — diukur 18 Jul 2026, Iqbal)
Mesin: **i9-13900HX (24C/32T), RAM 16 GB**, GPU dipaksa mati (`options.num_gpu=0`, VRAM terpakai 0.0 GB — diverifikasi via `/api/ps`). Model qwen3:4b, subset **16 baris tag `common`** dari `evalset.jsonl`.

| Kondisi | p50 | p95 | Baris selesai | field acc | intent |
|---|---|---|---|---|---|
| GPU RTX 4060, thinking ON (baseline lama, n=61) | 45,6 s | — | — | 81% | — |
| **CPU, thinking ON** | **250,7 s** | 302,1 s | 11/16 (5 timeout >300 s) | 96%* | 11/11* |
| **CPU, thinking OFF** | **6,1 s** | 10,5 s | 16/16 | 92% | 14/16 |

\* hanya dihitung pada baris yang tidak timeout → **bias survivorship**: 5 baris yang timeout justru yang butuh reasoning terpanjang, jadi angka ON ini terlalu optimistis. Jangan dipakai sebagai angka akurasi resmi — gate akurasi tetap hanya di mesin referensi GPU.

**Kesimpulan (decision rule NFR-03 v2.0 terpicu, tidak perlu dibahas ulang):** CPU p50 thinking-ON = 250,7 s ≫ ambang 60 s → **mesin tanpa GPU WAJIB thinking OFF untuk demo langsung**; gate akurasi hanya di mesin referensi GPU. Thinking OFF = **41× lebih cepat** dengan akurasi masih layak (field 92% pada subset common).

⚠️ Angka ini **batas optimistis**: i9-13900HX termasuk CPU laptop tercepat. Laptop dosen/mahasiswa dengan i5/i7 kelas biasa akan lebih lambat — jangan jadikan 6,1 s sebagai janji.
## RAM/resource budget mesin bersama
| Project | Model | RAM | Jam pakai |
|---|---|---|---|
| SiTa | qwen3:4b | ~4–6GB | jam kerja |
| (project lain wajib daftar di sini) | | | |
