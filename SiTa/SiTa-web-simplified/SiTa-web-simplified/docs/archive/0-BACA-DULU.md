# PAKET SOURCE OF TRUTH — SIJADWAL-AI (14 Jul 2026)

> **Sistemnya sekarang bernama SiTa (Sistem Sidang Akademik), berganti 12 Agustus
> 2026.** Nama lama SIJADWAL sengaja DIBIARKAN di seluruh `docs/archive/`, karena
> berkas di sini catatan keadaan pada waktunya. Mengganti nama di dalam arsip membuat
> ia tidak lagi cocok dengan notulen, tangkapan layar, dan pesan yang benar-benar
> ditulis saat itu.

Untuk semua kelompok (Judul 3, 4, 8). Baca file ini dulu sebelum buka yang lain.

## Hierarki kebenaran (kalau ada konflik, yang atas menang)

1. **Keputusan pembimbing terbaru** (meeting/grup) — begitu ada yang baru, WAJIB dicatat sebagai changelog di `repo/docs/DEVELOPMENT_PLAN.md` (vX.X + alasan), jangan cuma diingat.
2. **`repo/` — repo SIJADWAL-AI** = source of truth hidup. Semua dokumen di `repo/docs/` versi terbaru ada di sini (changelog v1.1 sudah memuat hasil meeting Q&A 14 Jul).
3. **`prompts/`** — alat kerja per kelompok (lihat workflow di bawah).
4. **`konteks/`** — arsip & referensi. Dokumen berlabel "arsip" SEBAGIAN SUDAH TERTIMPA — jangan dipakai sebagai acuan tanpa cek changelog.

## Isi paket

```
repo/sijadwal-ai/        ← push ini ke GitHub; rumah semua dokumen & kode
prompts/
  DOC-STANDARD.md        ← standar isi tiap dokumen (paste bareng prompt)
  prompt-judul8.md       ← kelompok 8 (v3)
  prompt-judul4.md       ← kelompok 4 (v3)
  prompt-judul3.md       ← kelompok 3 (v3)
konteks/
  kurasi-meeting-qna-14jul.md          ← jawaban pembimbing per pertanyaan (✅/◐/❌)
  arsip-CLAUDE-rifki-v1.0.md           ← dokumen asli pembimbing (arsip)
  arsip-DEVELOPMENT_PLAN-rifki-v1.0.md ← dokumen asli pembimbing (arsip)
  draft-workflow-j8-anggota.md         ← draft anggota + catatan review
```

## Workflow tiap kelompok

1. **Baca** (urutan): `repo/README.md` → `repo/CLAUDE.md` → `repo/docs/DEVELOPMENT_PLAN.md` (terutama changelog + open items) → `repo/docs/SPEC.md` bagian modulmu → `konteks/kurasi-meeting-qna-14jul.md`.
2. **Kerjakan** dokumen modulmu: buka chat AI baru → paste `prompts/prompt-judulX.md` milikmu + lampirkan `DOC-STANDARD.md` + 4 dokumen repo yang disebut di header prompt → review output SATU PER SATU (AI diminta berhenti tiap item).
3. **Setor** hasil sebagai PR ke repo (branch `feature/...`) — bukan file lepas di WA/OneDrive. Kepemilikan section: prefix `FR-J8` / `FR-J4` / `FR-J3` = milik kelompok masing-masing; **`FR-P`, skema DB, dan changelog = bersama** → hanya lewat PR + dibahas di meeting 3-harian.
4. **Sinkron**: daily report tiap malam (Done/Next/Blocker per kelompok, dikumpulkan ketua); meeting 3-harian = titik merge; **sesi skema bersama** = prioritas minggu ini (skema availability/event masih draft — blocker M1 semua kelompok).

## Aturan yang berlaku untuk semua

- Jangan japri pembimbing — pertanyaan di grup. Open items yang menunggu beliau ada di `repo/docs/DEVELOPMENT_PLAN.md` §0c.
- Baca semua dokumen dengan KRITIS (pesan pembimbing sendiri) — termasuk output AI dari prompt di paket ini.
- Success criteria (§0b DEVELOPMENT_PLAN) = definisi lulus; semua desain diukur mundur dari sana.
