"""
Run stage 1 against a real Google Sheet from the command line.

This is the same code path Hermes will call later. Running it here first means that
when the bot fails, you already know whether the import half works.

Run:  SHEET_ID=<id> python -m scripts.impor_sheet
"""
from __future__ import annotations

import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.config import need  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.importer import impor_dari_sheet  # noqa: E402
from app.models import Periode  # noqa: E402


def main() -> None:
    sid = need("SHEET_ID")
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).where(Periode.sheet_id == sid))
        if not p:
            p = Periode(nama="Sidang Uji", sheet_id=sid,
                        tanggal_mulai=date(2026, 8, 3), tanggal_selesai=date(2026, 8, 7))
            s.add(p)
            s.commit()
        p = s.get(Periode, p.id)

        t0 = time.time()
        r = impor_dari_sheet(sid, p, aktor="cli")
        dtk = time.time() - t0

    print(r.pesan())
    print(f"\n[{dtk:.2f} detik]")


if __name__ == "__main__":
    main()
