# MESSAGE_CORPUS.md — SIJADWAL-AI (renamed from MESSAGE_CORPUS, v3.0)

> Status: DRAFT (through DEVELOPMENT_PLAN v3.0). **This is the bot & UI COPY CORPUS** — every user-facing message in **verbatim Indonesian (+ EN gloss)**, grouped by feature. Owner of the wording: **Bu Florita** (v3.0/D2; bilingual ID+EN). Written BEFORE coding.
>
> **Why renamed (v3.0, Pak Rifki):** the "demo" framing is dropped (we build the real system directly), but the verbatim copy stays — it is the "corpus kata-kata" Rifki + Florita called essential. Read each block as *"here is the exact wording the bot uses in this situation"*, not as a demo script.
>
> **⚠️ v3.0 changes to the copy below (not yet fully rewritten):**
> - **ICS attachment → Google Calendar invitation** everywhere (verify first).
> - **§8 (calendar OAuth connect) is DROPPED** — FR-J8-11 gone (can't read dosen MS calendars).
> - Sidang I/O is via **Bu Mita's Google Sheet**; the bot notifies her, and she chats as a "Manager".
> - Primary sidang flow is **propose-first** (system proposes → dosen confirm), crab.fit only on no-match.

## 1. J8 — Availability extraction from chat (FR-J8-01)
**Trigger:** lecturer replies on Telegram: "Saya bisa Senin jam 10 sampai 12"
**Interaction (verbatim copy):**
- Bot (only when the message falls through to the LLM — rule miss; qwen3:4b thinking ON can take ~45s): "Sebentar ya, Pak/Bu — saya sedang memproses jadwalnya… ⏳" — EN gloss: holding message so the LLM-fallback wait is never silent (NFR-03; §5 latency decision, DEVELOPMENT_PLAN v1.3).
- Bot: "Baik, Pak/Bu. Saya catat: *Senin, 20 Juli, 10.00–12.00* sebagai waktu tersedia. Benar? (Ya/Ubah)" — EN gloss: confirm the extracted slot before committing.
**Resolution:** after "Ya" → availability written to the pool; audit log recorded.
**Mandatory edge cases:** ambiguous date ("besok" without context), time without a day, mixed-EN messages.
**Design note:** NEVER plot without confirmation (HITL); formal-polite register toward lecturers.

## 2. J8 — Negotiation: two lecturers with no overlapping slot
Serves FR-J8-13, FR-J4-04/05, FR-J8-09, FR-J4-07.
**Trigger:** Dr. Ani (linked, FR-J8-02) messages the bot: "Saya mau ketemu Pak Budi minggu ini, kira-kira 1 jam, kamis atau jumat" (intent MEET_SPESIFIK).
**Interaction (verbatim copy):**
- Bot → Ani (HITL restate, FR-J8-09): "Baik, Bu. Saya pahami: *meeting dengan Pak Budi Santoso, durasi 1 jam, Kamis 16 Juli atau Jumat 17 Juli*. Saya carikan slotnya? (Ya/Ubah)" — EN gloss: restate the parsed request before any search.
- Ani: "Ya" → forwarded via Hermes Agent to J4 (FR-J8-08); no common slot Thu/Fri.
- Bot → Ani (3 ranked options, FR-J4-04): "Mohon maaf, tidak ada slot kosong bersama pada Kamis/Jumat ini. Tiga opsi terdekat: (1) *Senin, 20 Juli, 10.00–11.00* · (2) *Senin, 20 Juli, 15.00–16.00* · (3) *Selasa, 21 Juli, 09.00–10.00*. Silakan pilih nomor, atau tulis preferensi lain." — EN gloss: infeasible in the asked window → three ranked alternatives; free-text preference allowed.
- Ani (free-text preference): "Kamis depan 8-11 saya free" → re-solve round 1 (FR-J4-05).
- Bot → Ani: "Siap, Bu. Kamis, 23 Juli antara 08.00–11.00, Pak Budi kosong pada *09.00–10.00*. Ambil slot ini? (Ya/Tidak)" — EN gloss: preference honored; single re-solve result confirmed.
- Ani: "Ya" → counterpart confirmation.
- Bot → Budi (counterpart HITL): "Halo, Pak Budi. Bu Ani mengusulkan meeting *Kamis, 23 Juli, 09.00–10.00* (1 jam). Setuju? (Setuju/Tolak/Usul waktu lain)" — EN gloss: the other lecturer confirms before anything is booked.
- Budi: "Setuju" → booking committed.
- Bot → both: "Meeting terjadwal: *Kamis, 23 Juli, 09.00–10.00*. Undangan kalender (ICS) sudah dikirim ke email Bapak/Ibu." — EN gloss: booked; email + ICS sent (FR-J4-07).
**Resolution:** booking committed + audit log; both calendars get the event via ICS (no write scope needed).
**Mandatory edge cases:** Budi not linked → proposal via email with an accept link; Budi silent for 24 h → one reminder; still silent → the proposal **expires with NO write**. Bot → Ani: "Usulan meeting dengan Pak Budi kedaluwarsa (belum ada respons). Tidak ada yang dijadwalkan — Anda bisa memulai lagi kapan saja." — EN gloss: expired ≠ declined; nothing booked; restartable anytime. Ambiguous "Pak Budi" (2 matches) → candidate inline keyboard (FR-J8-05); more than 3 negotiation rounds → escalate per FR-J4-06.
**Design note:** the bot is the "staff-replacement mediator" (Q&A D1): BOTH lecturers confirm (FR-P-04). Timeout = 24 h + one reminder, then expiry with no write (team decision — see Open Questions).

## 3. J4 — Structural meeting, 6 lecturers, 2-hour slot this week
Serves FR-J4-01/02/04/06/07/08, FR-P-04.
**Trigger:** the coordinator creates a request on the dashboard: "Rapat Kurikulum", 6 named lecturers, 120 minutes, window Wed 15 – Fri 17 Jul.
**Interaction (verbatim copy):**
- Dashboard confirm: "Buat permintaan jadwal: *Rapat Kurikulum* — 6 dosen, 120 menit, 15–17 Juli?" (Buat / Batal) — EN gloss: confirm before creating the request.
- Solver returns INFEASIBLE (no common 2-hour block). Dashboard proposes **one relaxation at a time** (FR-J4-06, locked v1.7): "Tidak ditemukan slot 120 menit yang cocok untuk 6 dosen pada 15–17 Juli. Saran relaksasi (1 dari maks. 4): **R1** — perluas rentang ke 20–24 Juli: *3 slot ditemukan*. *Aturan tanpa-bentrok tidak pernah dilonggarkan.* [Terapkan R1] [Tolak — lihat saran berikutnya] [R5: Override koordinator]" — EN gloss: ONE rung proposed at a time (v1.7); reject → the next rung is proposed (R2 non-preferred hours → R3 optional participants → R4 shorten/split); zero double booking is never relaxed; the coordinator chooses.
- Coordinator applies R1 → options appear (e.g., *Senin, 20 Juli, 13.00–15.00* — 6/6 available) → coordinator approves (this approval = the FR-P-04 gate for coordinator-initiated meetings).
- Notification to the 6 lecturers (Telegram if linked + email): "Meeting struktural *Rapat Kurikulum* dijadwalkan: *Senin, 20 Juli, 13.00–15.00* (diatur oleh Koordinator). Undangan kalender (ICS) telah dikirim ke email Anda." — EN gloss: scheduled by the coordinator; ICS attached.
**Resolution:** booked with zero double booking guaranteed; approver + rung applied recorded in the audit log.
**Mandatory edge cases:** still INFEASIBLE at R4 → R5 coordinator override: "Override koordinator: pilih slot secara manual. Alasan wajib diisi dan dicatat. Slot yang menyebabkan bentrok jadwal tetap tidak dapat dipilih." — EN gloss: manual pick, typed reason, logged; even override cannot create a double booking. Recurring variant (FR-J4-08): weekly checkbox; occurrences with exceptions listed per date.
**Design note:** coordinator approval satisfies HITL for coordinator-initiated structural meetings (FR-P-04 allows "lecturer confirmation OR coordinator approval") — mirrors current manual practice; participants are informed, not asked. Lecturers retain agency via the ICS invitation's accept/decline. Team interpretation — flag at the 3-day meeting if contested.

## 4. J3 — Sidang window of 2 weeks, 40 defenses, 20 lecturers
Serves FR-J3-01..07, FR-J3-10/11, FR-J4-01/06/07.
**Trigger:** the coordinator creates a sidang-window request: window Mon 3 – Fri 14 August, uploads the student CSV/XLSX (40 rows — real columns per FR-J3-03: NIM, nama, judul, skema, prodi, KK, P1, P2, **email** — v1.9) — ARCHITECTURE §7#2.
**Interaction (verbatim copy):**
- Import validation: "40 mahasiswa terbaca. 38 cocok dengan topik SiPProp; 2 baris perlu dicek: [lihat detail]. 3 dosen penguji belum punya email — isi manual: [lihat]." — EN gloss: rows validated against SiPProp (FR-J3-01/02); mismatches surfaced, never silently guessed; lecturers whose SiPProp `kontak` had no parseable email are listed for manual fill (v1.9/v2.0 — measured: only 10/112 kontak values contain an email).
- Proposal view after solve: "Usulan jadwal: 40 sidang, 3–14 Agustus. Bentrok: *0* (uji tumpang-tindih otomatis: LULUS). Beban penguji: min 2 / maks 5 / median 3." — EN gloss: the zero-double-booking proof is surfaced on screen (success criterion #3), with load statistics.
- Load-balancing display — active mode = **soft quota / warning** (FR-J3-04; §0c#4 resolved v1.6): "Peringatan: RYJ sudah 5 sidang (kuota anjuran 4). Tetap tambahkan?" (Ya/Tidak) — non-blocking; koordinator boleh melampaui. Mode kuota-keras & pemerataan tetap tersedia di balik satu flag. — EN gloss: soft warning threshold, overridable; the hard-cap and equalization modes stay switchable.
- Rule banner: "Aturan aktif: pembimbing tidak menjadi penguji mahasiswanya sendiri; penguji dari KK yang sama dengan topik (lintas KK hanya jika judul ada di 2 KK)." — EN gloss: supervisor ≠ examiner + same-KK examiner rule, both confirmed (§0c#3 resolved v1.6; FR-J3-01/05).
- Rooms line (FR-J3-06): "Ruangan: 26 ruangan — dijadwalkan otomatis, tidak ada ruangan bentrok (per tanggal & sesi). Preferensi ruangan dari chat dosen diingat." — EN gloss: rooms auto-assigned (§0c#1 resolved v1.6); the chat-stated room preference is stored structured in `dosen_preferensi.room_id` via apps/api — never Hermes raw memory (storage aligned v1.8); the preference sentence appears only once the post-MVP preference path ships (MVP = auto-assign only).
- Min-gap line (FR-J3-10): "Jeda antar-sidang untuk dosen yang sama minimal 30 menit — terpenuhi." — EN gloss: minimum buffer between a lecturer's back-to-back sidang (default 30 min — locked v1.7, configurable).
- Coordinator approves (FR-J3-07) → notifications: examiner (Telegram + email + ICS): "Anda dijadwalkan sebagai penguji sidang: *Rabu, 5 Agustus, Sesi 2 (10.00–11.30)* — mahasiswa: Rizky Pratama. Undangan kalender terlampir." · student (email + ICS only — passive recipient): "Jadwal sidang Anda: *Rabu, 5 Agustus 2026, Sesi 2 (10.00–11.30)*. Penguji: [names]. Ruangan: [room / menyusul]." — EN gloss: nothing is sent before approval; sidang copy always shows the discrete session + its real clock time (`sessions` table, v1.8 — not free-form times).
- Reminders after approval (FR-J3-11) — examiner (Telegram + email): "Pengingat H-7: sidang Anda *Rabu, 5 Agustus, Sesi 2 (10.00–11.30)*, mahasiswa Rizky Pratama, ruang [ruang]." (template sama untuk H-3 dan H-1) · student (email): "Pengingat: sidang Anda *Rabu, 5 Agustus, Sesi 2 (10.00–11.30)* tinggal 7 hari lagi." — EN gloss: H-7/H-3/H-1 nudges over the FR-J4-07 channel, fired by a Hermes cron; cadence configurable.
**Resolution:** approved schedule; every assignment traceable to its SiPProp row (FR-J3-01); approval in the audit log.
**Mandatory edge cases:**
- *Too few matching examiners:* "PERHATIAN: 7 dari 40 sidang (KK CITI) belum terjadwal — kapasitas penguji CITI pada rentang ini tidak mencukupi. Saran relaksasi (satu per satu): R1 — perluas rentang ke 17–21 Agustus. [Terapkan R1] [Tolak — saran berikutnya] [R5: Override koordinator (alasan wajib, dicatat)]. Aturan tanpa-bentrok dan kecocokan KK tetap berlaku." — EN gloss: contention shortfall reported through the FR-J4-06 ladder, one rung at a time (v1.7); KK match and zero double booking are not relaxed — cross-KK assignment only via logged coordinator override.
- *Unbalanced-load detection:* "Beban tidak merata: ADT 9 sidang vs median 3. Aktifkan pemerataan atau sesuaikan kuota." — EN gloss: warning when spread is high, pointing at the FR-J3-04 modes.
- *Zero-double-booking proof:* overlap-test badge on screen + downloadable report per lecturer per slot.
- *CSV rows that don't match SiPProp:* manual-resolution screen; import never guesses.
- *Change after approval:* scoped re-approval — only the affected assignments return to *proposed*; window-level constraint changes send the whole schedule back for full re-approval. No silent mutation of an approved schedule (team decision — see Open Questions).
**Design note:** the schedule is a proposal until approved (FR-J3-07); students receive but never interact (SPEC §1); quota value shown is a demo config example — real value pending §0c#4.

## 5. J8 — One-time account linking & the unlinked user (FR-J8-02)
**Trigger:** an unlinked lecturer sends anything to the bot.
**Interaction (verbatim copy):**
- Bot: "Halo! Saya asisten penjadwalan FIF. Agar saya dapat mencatat jadwal Anda, tautkan dulu akun Telegram dengan akun dosen Anda (cukup sekali): [Tautkan Akun]. Setelah tertaut, Anda tidak perlu login lagi." — EN gloss: polite link-first message; one-time, never per-session.
- Web, after login (SPEC §6 OQ#1 — Google/MS OAuth or campus-email magic link): "Tautkan Telegram *@aniwidya* dengan akun dosen *Dr. Ani Widya (ANW)*?" (Tautkan / Batal) — EN gloss: explicit identity confirmation before linking.
- Web success: "Berhasil! Akun Telegram Anda kini tertaut." · Bot: "Akun Anda sudah tertaut, Bu Ani. Silakan kirim ketersediaan kapan saja — contoh: 'Saya bisa Senin jam 10-12'." — EN gloss: confirmation on both channels + an example affordance.
**Resolution:** `telegram_links` row written; linking event audit-logged (FR-P-05).
**Mandatory edge cases:** Telegram account already linked to another dosen → refuse + admin contact; dosen already linked to a different Telegram account → offer revoke + relink with confirmation; expired magic link: "Tautan sudah kedaluwarsa. Kirim ulang tautan baru?" ; revocation (unlink) flow with confirmation.
**Design note:** deep-link token is single-use and short-lived; identity is NEVER inferred from the Telegram display name.

## 6. J8 — Intent branching & clarification (FR-J8-03, FR-J8-05; edge cases from §1)
**Trigger/interaction per case (verbatim copy):**
- *AMBIGU:* "besok jam 10 ya" → Bot: "Maaf, saya kurang yakin maksud pesan ini. Pilih salah satu, ya:" [Info Jadwal Kosong] [Meeting dengan Dosen] [Sidang TA] [Batal] — EN gloss: never guess (FR-J8-05); the tap fills the intent and the branch continues with the extracted slot prefilled.
- *Time without a day (§1 edge):* "saya bisa jam 13-15" → Bot: "Baik. Untuk hari apa, ya? (contoh: Kamis ini, atau 24 Juli)" — EN gloss: one targeted question; context kept.
- *Ambiguous clock:* "jam 1-2" → Bot: "Saya catat *13.00–14.00* (siang). Benar? (Ya/Ubah)" — EN gloss: working-hours assumption made explicit and confirmed, never silently applied (FR-J8-04).
- *Mixed-EN input (§1 edge):* "I can do Monday 10am" → Bot: "Baik, Pak/Bu. Saya catat: *Senin, 20 Juli, 10.00* sebagai waktu tersedia. Benar? (Ya/Ubah)" — EN gloss: EN input accepted, reply stays formal Indonesian (SPEC §6 OQ#5).
- *NON_JADWAL:* "bisa kirim template surat KP?" → Bot: "Maaf, saya khusus membantu penjadwalan: mencatat ketersediaan, mengatur meeting, dan penjadwalan sidang. Untuk hal lain, silakan hubungi admin prodi." — EN gloss: polite deflection; nothing written (FR-J8-03).
**Resolution:** every clarification tap is audit-logged and feeds the eval set (v1.2 gap-closing plan).
**Design note:** ask ONE targeted question per turn; buttons over free-text re-asking.

## 7. J8 — Web availability form (FR-J8-10, FR-J3-09)
**Trigger:** lecturer opens the form (link from bot or email) for the week of 20–24 July and paints slots on the grid.
**Interaction (verbatim copy):**
- Header: "Tandai waktu KOSONG Anda — klik dan seret pada kisi." — EN gloss: paint your FREE time.
- Time-of-day preference (FR-J3-09, optional): "Kapan Anda paling nyaman disidangkan? (opsional) — Pagi / Siang / Sore" — EN gloss: soft preference input, offered but never required.
- Confirm modal: "Simpan 6 slot ketersediaan untuk pekan 20–24 Juli?" (Simpan / Batal) — EN gloss: confirm before saving (FR-P-04).
- Saved: "Tersimpan. Preferensi *pagi* dicatat sebagai pertimbangan (bukan keharusan). Terima kasih — ketersediaan Anda membantu penjadwalan lebih cepat." — EN gloss: saved; preference recorded as a soft factor, honored when feasible, never a hard rule (FR-J3-09).
**Resolution:** slots written to the pool with `source=form`, attributed to the logged-in dosen_id (FR-P-01); audit-logged.
**Mandatory edge cases:** painted slot overlaps a synced busy block → "2 slot bertabrakan dengan jadwal kalender Anda yang berstatus sibuk. Simpan sebagai *tetap tersedia* (mengesampingkan status sibuk)?" (Ya, tetap tersedia / Lewati slot itu) — EN gloss: the explicit lecturer override from SPEC §6 OQ#3, made concrete; empty submission; editing previously saved slots.
**Design note:** busy-wins is the default (FR-J4-02); override is always explicit and audit-logged — the form shows the conflict rather than hiding it (transparency).

## 8. J8 — Calendar OAuth connect (FR-J8-11)
**Trigger:** lecturer opts in on the web.
**Interaction (verbatim copy):**
- Scope explanation: "Hubungkan kalender Anda (Google / Outlook). SIJADWAL-AI membaca status *sibuk/kosong* dan *judul acara* — **judul disimpan terenkripsi, tidak ditampilkan**, dan hanya dipakai untuk mengelompokkan kegiatan (penelitian / kampus / pengabdian). Karena ini email dinas @telkomuniversity, judul boleh dibaca untuk keperluan ini. Jika tautan diputus, semua data kalender Anda dihapus dari sistem; yang tersimpan hanya catatan *bahwa* sinkronisasi pernah terjadi, bukan isinya." (Hubungkan Google / Hubungkan Outlook) — EN gloss: titles ARE read (official campus email) but stored encrypted + never displayed, used only for classification; deletion-on-disconnect promise kept — adoption-trust line (NFR-01/02; §0c#2 resolved v1.6).
- Connected: "Kalender Google tersambung. Sinkronisasi berkala aktif. Anda dapat memutuskan tautan kapan saja." — EN gloss: connected; periodic sync; revocable.
- Disconnect confirm: "Putuskan kalender? Data sibuk/kosong yang sudah tersinkron akan dihapus dari sistem. Catatan audit (tanpa isi jadwal) tetap tersimpan." — EN gloss: disconnect deletes that source's synced events + derived availability; audit log keeps only the fact that sync happened (team decision — see Open Questions).
**Resolution:** `calendar_accounts` row with Fernet-encrypted tokens (NFR-02); busy blocks appear in the pool within one polling cycle.
**Mandatory edge cases:** token expired → `sync_status=expired` + message via bot/email: "Sinkronisasi kalender terhenti (izin kedaluwarsa). Sambungkan ulang di: [link]" ; Graph subscription renewal handled by the scheduled M5 Hermes cron (ARCHITECTURE §7#5).
**Design note:** titles are now in scope but stored encrypted + hidden by default (NFR-01/02, §0c#2 resolved v1.6); consent language must match the actually requested scope exactly. Role-based visibility ("visibility to whom" — Bu Florita) is a possible future enhancement, not in the default copy.

## 9. J8 — LLM degradation (NFR-06; staging mode per ARCHITECTURE §7#1)
**Trigger:** no Ollama is reachable (down on the laptop, or the GPU VM is deallocated — the old "staging hosts no LLM" was reversed by v1.5; see NFR-06, v1.8) and the message misses every rule-based pattern.
**Interaction (verbatim copy):**
- Rule-based hit → normal §1 flow, unaffected (FR-J8-06).
- Rule-based miss: "Maaf, pemahaman kalimat bebas sedang tidak tersedia. Coba format sederhana, contoh: *Senin 10:00-12:00* atau *besok 13.00-15.00* — atau coba lagi nanti." — EN gloss: degradation reply that teaches the rule-based format instead of failing dry.
**Resolution:** no data written; incident visible in logs; the lecturer always gets a usable answer.
**Design note:** staging is in this mode whenever the GPU VM is deallocated (whether staging hosts qwen3:4b on the VM = open team decision, v1.8) — demo scripts must use rule-based-covered phrasings unless the VM is up; full-LLM demos run on a dev laptop or with the VM running. The reply never blames the user.

## Open questions
All three items below = ✅ RESOLVED as team decisions (15 Jul 2026); ratify at the 3-day meeting together with the FR-J4-06 relaxation ladder:

1. ✅ **Counterpart-confirmation timeout** (§2): 24 h + one reminder, then the proposal expires with NO write. Expired ≠ declined — restartable anytime.
2. ✅ **OAuth disconnect** (§8): deletes that source's `calendar_events` + derived `availability`; audit-log entries persist (they record that sync happened, never the contents). Plain-language line added to the §8 connect-screen copy — it directly serves adoption trust.
3. ✅ **Post-approval changes** (§4): scoped re-approval — only affected assignments return to *proposed*; window-level constraint changes trigger full re-approval.
