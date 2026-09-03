# RAG_CORPUS_SOURCES.md — SIJADWAL-AI

The current phase uses **no RAG** — the LLM only performs short-text extraction/classification, never corpus-grounded answering.

| Source | Used for | Validation status | Usage rules |
|---|---|---|---|
| `Data Sipprop.xlsx` (supervisor-provided) | Import of lecturer/topic/KK data — sheets CITI/DSIS/SEAL (not RAG) | ✅ received 16 Jul (v1.4); 112 dosen; columns `kode_dosen, nama_dosen, kontak, topik, deskripsi`; **no PBB1, no email** | Topic/KK source |
| `2526-1_Proses Penjadwalan Sidang.xlsx` (supervisor-provided) | Real sidang model + manual baseline (FR-J4-09). Key sheets: `publish-s1if` (**output schema** — NIM·Nama·Judul·Pemb1·Pemb2·Penguji1·Penguji2·Tanggal·Waktu·Ruang·Skema), `PENGUJI 2526-1` (**candidate examiners** — `Calon Penguji 1..6` + 2 cross-KK cols), `Distribusi Dosen` (Pemb/Penguji/Total load), `Dosen FIF25725` (**161 dosen, 8 prodi, Prodi + JFA**), `Ruangan` (26 TULT rooms) | ✅ received & inspected 16–22 Jul (v1.4/v2.8/v3.0) | **`Dosen FIF25725` = the faculty-wide dosen master (v3.0/H2)**, broader than `Data Sipprop` (112) — reconcile which is authoritative for the all-prodi run; `publish-s1if` = the Google-Sheet output schema; no email in either file |
| **Bu Mita's Google Sheet (v3.0)** | Live I/O surface: input (students + candidate examiners) AND output (schedule written back) | 🔄 mechanism confirmed by Pak Rifki 22 Jul; example = `publish-s1if` | The system reads/writes THIS sheet; Bu Mita never re-enters into a new app (Google Sheets API) |
| Panduan TA · proses bisnis · proses penghitungan sidang (Bu Mita, pending) | J3 rule detail | ⏳ promised, not yet received | Chase for J3 completeness |

Still no RAG — the LLM only does short-text extraction/classification + agentic doc-reading (FR-J3-08 S2). If a corpus-grounded feature is added later, register its sources here.
