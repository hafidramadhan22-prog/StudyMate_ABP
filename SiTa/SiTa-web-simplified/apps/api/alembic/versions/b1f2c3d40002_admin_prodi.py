"""admin.prodi: prodi mana yang diberi tahu bot, dan kosong berarti semua

Jawaban TANYA-41. Dipakai HANYA untuk menentukan ke mana bot memberi tahu, bukan untuk
membatasi apa yang boleh dilihat atau diubah tiap admin: tidak ada yang pernah meminta
pembatasan itu, dan tiap kali Pak Rifki menyebut admin prodi arahnya keluar.

Nullable, dan kosong berarti TIDAK DIBATASI. Itulah super admin-nya, tanpa peran dan
tanpa tingkatan. Berarti pula migrasi ini aman dijalankan di tengah periode: empat admin
yang sudah terdaftar tetap menerima segalanya seperti sebelumnya, sampai ada yang
memberi mereka prodi.

Isinya kunci pendek, IF DS TI RPL PJJ, bukan nama panjang. Sebabnya diukur: mahasiswa
menuliskan prodinya "S1 RPL" sementara dosen menuliskannya "S1 Rekayasa Perangkat Lunak",
jadi pencocokan teks mentah gagal diam-diam. Pemetaannya di `app/lapor_admin.py`, dan
kolom ini pun dibaca lewat pemetaan itu, jadi ejaan panjang di sini tetap sampai.

Revision ID: b1f2c3d40002
Revises: b1f2c3d40001
Create Date: 2026-08-23

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1f2c3d40002"
down_revision: Union[str, Sequence[str], None] = "b1f2c3d40001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("admin", sa.Column("prodi", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("admin", "prodi")
