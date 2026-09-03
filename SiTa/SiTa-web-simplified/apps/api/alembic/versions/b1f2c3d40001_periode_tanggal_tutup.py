"""periode.tanggal_tutup: tanggal merah yang tidak dipakai sidang

Akhir pekan tidak disimpan di sini, itu dihitung dari kalender oleh `bangun_input`.
Yang di sini yang tidak bisa dihitung: FIF melewati 26 Desember dan 1 Januari pada
periode 2526-1, dan tidak ada aturan kalender yang menghasilkan keduanya.

Nullable, jadi periode yang sudah ada tidak perlu disentuh dan tidak ada yang rusak
bila migrasi ini jalan di tengah semester.

Revision ID: b1f2c3d40001
Revises: 68898a51c7be
Create Date: 2026-08-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1f2c3d40001"
down_revision: Union[str, Sequence[str], None] = "68898a51c7be"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("periode", sa.Column("tanggal_tutup", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("periode", "tanggal_tutup")
