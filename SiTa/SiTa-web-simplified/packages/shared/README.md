# packages/shared

Skema & fixture lintas app — **contracts are code, not prose** (ARCHITECTURE §2, v1.8).

| Isi | Owner | Status |
|---|---|---|
| `schemas/solve.py` — kontrak v0 `POST /solve` (request/response, `slot_model` continuous/discrete, blok J3 opsional) | J4 (blok J3 di-extend J3) | **DRAFT v0 — sign-off semua kelompok di sesi skema M0 (19 Jul)**; sesudah itu perubahan hanya via PR + meeting 3-harian |
| `schemas/errors.py` — format error semua service (`{"error": {code, message, detail}}`) + enum kode | J8 | sama |
| `fixtures/*.json` — worked example (structural + sidang), divalidasi CI | bersama | versi mengikuti skema |

Validasi tanpa server: `cd schemas && python solve.py` (dipakai juga oleh CI sebagai hard gate).
`apps/web` memakai TS types hasil generate dari OpenAPI export FastAPI — tidak pernah tulis-tangan.
