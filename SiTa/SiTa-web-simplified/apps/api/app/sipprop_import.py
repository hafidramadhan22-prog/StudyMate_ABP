"""
SiPProp xlsx → DB import (FR-J3-02). Rerunnable upsert into `dosen` + `topik_proposal`.

Maps columns BY HEADER (the DSIS sheet reorders them), sheet name = KK (CITI/DSIS/SEAL).
Parsing is separated from the DB write so it can be validated without a database:

    python -m app.sipprop_import --dry-run "Data Sipprop.xlsx"   # parse + report, no DB
    python -m app.sipprop_import "Data Sipprop.xlsx"             # import into the DB
"""
from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import openpyxl

SHEETS = ("CITI", "DSIS", "SEAL")          # sheet name IS the KK (no 4th KK — v1.6)
REQUIRED = ("kode_dosen", "nama_dosen")     # topik/deskripsi/kontak are optional per row
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")  # dosen.email parsed from kontak (v1.9)


@dataclass
class Record:
    kode: str
    nama: str
    kk: str
    kontak: str | None
    topik: str | None
    deskripsi: str | None
    source_row: int


def _header_index(ws) -> dict[str, int]:
    first = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    return {str(h).strip().lower(): i for i, h in enumerate(first) if h is not None and str(h).strip()}


def parse_sipprop(path: str | Path) -> tuple[list[Record], list[str], dict[str, int]]:
    """Pure parse — no DB. Returns (records, notes, per-sheet counts)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    records: list[Record] = []
    notes: list[str] = []
    counts: dict[str, int] = {}
    for sheet in SHEETS:
        if sheet not in wb.sheetnames:
            notes.append(f"missing sheet {sheet}")
            counts[sheet] = 0
            continue
        ws = wb[sheet]
        hdr = _header_index(ws)
        missing = [c for c in REQUIRED if c not in hdr]
        if missing:
            notes.append(f"{sheet}: missing required columns {missing} (headers were {sorted(hdr)})")
            counts[sheet] = 0
            continue

        def cell(row, name):  # header-mapped cell, None if column absent
            return row[hdr[name]] if name in hdr and hdr[name] < len(row) else None

        n = 0
        for r, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            kode, nama = cell(row, "kode_dosen"), cell(row, "nama_dosen")
            if not kode or not nama:
                continue  # skip blank/trailing rows
            records.append(Record(
                kode=str(kode).strip(),
                nama=str(nama).strip(),
                kk=sheet,
                kontak=(str(cell(row, "kontak")).strip() if cell(row, "kontak") else None),
                topik=(str(cell(row, "topik")).strip() if cell(row, "topik") else None),
                deskripsi=(str(cell(row, "deskripsi")).strip() if cell(row, "deskripsi") else None),
                source_row=r,
            ))
            n += 1
        counts[sheet] = n
    wb.close()
    return records, notes, counts


def import_file(path: str | Path) -> None:
    # DB imports are local to avoid needing SQLAlchemy/psycopg for --dry-run.
    from sqlalchemy import delete, select
    from .db import SessionLocal
    from .models import KK, ActorType, AuditLog, Dosen, SippropImport, TopikProposal

    path = Path(path)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    records, notes, counts = parse_sipprop(path)

    with SessionLocal() as s:
        imp = SippropImport(filename=path.name, sha256=sha, row_count=len(records), notes="; ".join(notes) or None)
        s.add(imp)
        s.flush()  # get imp.id
        seen_kode: set[str] = set()
        cleared: set[int] = set()  # dosen whose topik rows were already replaced THIS run (multi-topic safe)
        no_email = 0
        for rec in records:
            kk = KK(rec.kk)
            m = EMAIL_RE.search(rec.kontak or "")
            email = m.group(0) if m else None
            d = s.scalar(select(Dosen).where(Dosen.kode == rec.kode))
            if d is None:
                d = Dosen(kode=rec.kode, nama=rec.nama, kk=kk, kontak=rec.kontak, email=email)
                s.add(d)
                s.flush()
            else:
                d.nama, d.kk, d.kontak, d.email = rec.nama, kk, rec.kontak, email
                if rec.kode in seen_kode:
                    notes.append(f"dosen {rec.kode} appears again (sheet {rec.kk}) — last row wins")
            if rec.kode not in seen_kode and email is None:
                no_email += 1
            seen_kode.add(rec.kode)
            # every write of lecturer data is audit-logged (FR-P-05); one row per dosen upsert
            s.add(AuditLog(actor_type=ActorType.system, actor_id=None, action="sipprop.import.upsert_dosen",
                           entity="dosen", entity_id=str(d.id),
                           detail={"kode": rec.kode, "import_id": imp.id, "email_parsed": email is not None}))
            # replace this dosen's topik rows ONCE per run → idempotent AND multi-topic safe
            if d.id not in cleared:
                s.execute(delete(TopikProposal).where(TopikProposal.dosen_id == d.id))
                cleared.add(d.id)
            if rec.topik:  # rows without a topic add no empty topik row
                s.add(TopikProposal(dosen_id=d.id, topik=rec.topik, deskripsi=rec.deskripsi,
                                    kk=kk, import_id=imp.id, source_row=rec.source_row))
        if no_email:
            notes.append(f"{no_email} dosen without a parseable email in kontak — fill manually (v1.9)")
        imp.notes = "; ".join(notes) or None
        s.commit()
    print(f"OK — imported {len(records)} dosen from {path.name} (sha256 {sha[:8]})")
    for sheet, c in counts.items():
        print(f"  {sheet}: {c}")
    if notes:
        print("notes:", "; ".join(notes))


def _dry_run(path: str) -> None:
    records, notes, counts = parse_sipprop(path)
    print(f"DRY RUN — {path}")
    for sheet, c in counts.items():
        print(f"  {sheet}: {c} rows")
    print(f"  total: {len(records)}")
    no_email = sum(1 for r in records if not EMAIL_RE.search(r.kontak or ""))
    print(f"  email parseable from kontak: {len(records) - no_email}/{len(records)} (missing -> fill manually, v1.9)")
    if notes:
        print("  notes:", "; ".join(notes))
    if records:
        r = records[0]
        print(f"  sample [{r.kk} row {r.source_row}]: {r.kode} — {r.nama} | kontak={r.kontak} | topik[:60]={(r.topik or '')[:60]!r}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--dry-run" and len(args) == 2:
        _dry_run(args[1])
    elif len(args) == 1:
        import_file(args[0])
    else:
        print('usage: python -m app.sipprop_import [--dry-run] "Data Sipprop.xlsx"')
        sys.exit(1)
