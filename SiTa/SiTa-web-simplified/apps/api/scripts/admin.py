"""
Siapa yang boleh memakai bot admin. Satu-satunya cara daftar itu berubah.

Temuan demo butir 2: admin prodi bertambah, berganti, dan berkurang, dan sampai sekarang
satu-satunya daftarnya `TELEGRAM_ALLOWED_USERS` di berkas .env profil Hermes. Berkas itu
di luar repo, tidak ada catatan siapa dan kenapa, dan menambah orang berarti menyunting
angka dengan tangan lalu menyalakan ulang gateway.

Pembagian tugasnya begini, dan arahnya satu:

    tabel `admin`   sumber kebenaran, punya nama, peran, dan kapan ditambahkan
    berkas .env     turunan, ditulis ulang dari tabel, dan itulah yang menjaga pintu

Hermes yang menerima pesan Telegram, jadi Hermes yang harus menolak orang asing. Kita
tidak bisa memindahkan gerbang itu ke dalam repo tanpa menulis ulang gateway-nya. Yang
bisa dilakukan, dan yang dilakukan di sini, adalah memastikan isinya selalu berasal dari
satu tempat yang tercatat.

SKRIP, BUKAN ALAT BOT, dan itu bukan kebetulan. Alat yang bisa menambah admin adalah
alat yang bisa memperluas akses bot itu sendiri: siapa pun yang sudah masuk tinggal
meminta dengan kalimat yang meyakinkan, dan modelnya yang memutuskan. Menambah admin
menuntut akses ke server, sama seperti menambah kunci menuntut akses ke gedung. Bot
hanya boleh MELIHAT, lewat alat `siapa_admin`.

Pakai:

    python -m scripts.admin daftar
    python -m scripts.admin tambah 1292626394 "Rifki Wijaya" --peran "dosen pembimbing KP"
    python -m scripts.admin nonaktif 1292626394 --alasan "sudah tidak menangani sidang"
    python -m scripts.admin terapkan          # tulis ulang .env Hermes dari tabel

`terapkan` dijalankan sendiri oleh tiap perintah yang mengubah data, jadi biasanya tidak
perlu diketik. Ia ada terpisah untuk keadaan yang pasti terjadi: berkas .env-nya hilang,
tertimpa, atau profil Hermes-nya dipasang ulang di mesin baru.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Admin, AuditLog  # noqa: E402

KUNCI = "TELEGRAM_ALLOWED_USERS"


def berkas_hermes() -> Path | None:
    """Berkas .env profil admin Hermes, atau None bila tidak ketemu.

    Letaknya bisa disebut lewat HERMES_ADMIN_ENV supaya mesin lain tidak perlu menebak.
    Tebakannya dua, karena laptop dan server menaruhnya di tempat berbeda.

    Sampai 20 Agustus 2026 tebakannya cuma jalur Windows, jadi di VM produksi fungsi ini
    SELALU mengembalikan None. Akibatnya `terapkan` diam-diam tidak menulis apa pun dan
    `daftar` mencetak "Berkas Hermes: TIDAK KETEMU" di baris yang mudah terlewat. Menambah
    admin ke tabel terasa berhasil sementara pintunya tidak pernah ikut dibuka.
    """
    sebut = os.environ.get("HERMES_ADMIN_ENV")
    if sebut:
        return Path(sebut)
    lokal = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    for p in (Path(lokal) / "hermes" / "profiles" / "admin" / ".env",
              Path.home() / ".hermes" / ".env"):
        if p.exists():
            return p
    return None


def terapkan(diam: bool = False) -> str:
    """Tulis ulang TELEGRAM_ALLOWED_USERS di .env Hermes dari isi tabel.

    Barisnya diganti di tempat, bukan berkasnya ditulis ulang: berkas itu milik Hermes
    dan memuat token bot beserta kunci API. Menyusunnya ulang dari yang kita tahu berarti
    membuang yang tidak kita tahu.
    """
    with SessionLocal() as s:
        aktif = [a for a in s.scalars(select(Admin).where(Admin.aktif.is_(True))
                                      .order_by(Admin.created_at))]
        nilai = ",".join(str(a.telegram_id) for a in aktif)
        nama = ", ".join(a.nama for a in aktif)

    berkas = berkas_hermes()
    if not berkas:
        return ("Berkas .env profil Hermes tidak ketemu, jadi daftarnya belum berlaku. "
                "Sebutkan letaknya lewat HERMES_ADMIN_ENV lalu jalankan: "
                "python -m scripts.admin terapkan")
    if not nilai:
        # Menulis daftar kosong berarti mengunci semua orang di luar, termasuk yang
        # menjalankan skrip ini. Ditolak, karena memperbaikinya menuntut akses server
        # yang mungkin justru sedang dipakai lewat bot itu.
        return ("Tidak ada admin aktif. Saya TIDAK menulis daftar kosong, karena itu "
                "akan mengunci semua orang di luar bot. Tambahkan minimal satu admin "
                "lebih dulu.")

    isi = berkas.read_text(encoding="utf-8").splitlines()
    baris = f"{KUNCI}={nilai}        # {nama}"
    ketemu = False
    for i, b in enumerate(isi):
        if b.strip().startswith(f"{KUNCI}="):
            isi[i], ketemu = baris, True
            break
    if not ketemu:
        isi.append(baris)
    berkas.write_text("\n".join(isi) + "\n", encoding="utf-8")
    pesan = (f"{len(aktif)} admin ditulis ke {berkas}.\n"
             "Gateway Hermes perlu dijalankan ulang supaya daftarnya berlaku.")
    if not diam:
        print(pesan)
    return pesan


def _catat(aksi: str, tid: int, detail: dict) -> None:
    with SessionLocal() as s:
        s.add(AuditLog(aktor=f"skrip:{os.environ.get('USERNAME') or 'lokal'}",
                       aksi=aksi, entitas="admin", entitas_id=str(tid), detail=detail))
        s.commit()


def daftar() -> str:
    init_db()
    with SessionLocal() as s:
        rows = list(s.scalars(select(Admin).order_by(Admin.aktif.desc(),
                                                     Admin.created_at)))
    if not rows:
        return "Belum ada admin terdaftar."
    b = [f"{len(rows)} admin terdaftar:"]
    for a in rows:
        b.append(f"  {'aktif ' if a.aktif else 'NONAKTIF'} {a.telegram_id}  {a.nama}"
                 # Prodi ditampilkan SELALU, termasuk waktu kosong. Kosong berarti admin
                 # ini menerima pemberitahuan prodi mana pun yang tidak punya admin
                 # sendiri, dan itu keadaan yang perlu terlihat, bukan disembunyikan
                 # sebagai ketiadaan.
                 + f"  prodi={a.prodi or 'SEMUA'}"
                 + (f"  ({a.peran})" if a.peran else "")
                 + (f"  [{a.catatan}]" if a.catatan else ""))
    b.append(f"\nBerkas Hermes: {berkas_hermes() or 'TIDAK KETEMU'}")
    return "\n".join(b)


def tambah(telegram_id: int, nama: str, peran: str = "", catatan: str = "",
           prodi: str = "") -> str:
    init_db()
    with SessionLocal() as s:
        a = s.get(Admin, telegram_id)
        baru = a is None
        if baru:
            a = Admin(telegram_id=telegram_id, nama=nama, peran=peran or None,
                      catatan=catatan or None, prodi=prodi or None,
                      ditambah_oleh=os.environ.get("USERNAME") or "lokal")
            s.add(a)
        else:
            a.nama, a.aktif = nama, True
            a.peran = peran or a.peran
            a.catatan = catatan or a.catatan
            # Prodi TIDAK ditimpa kalau yang datang kosong. Menjalankan `tambah` lagi
            # untuk memperbaiki ejaan nama tidak boleh diam-diam mengubah admin prodi
            # jadi admin tak-terbatas, dan itulah yang terjadi kalau `or` dipakai
            # terbalik. Mengosongkannya dilakukan sadar lewat --prodi "".
            if prodi:
                a.prodi = prodi
        s.commit()
    _catat("admin_ditambah" if baru else "admin_diaktifkan", telegram_id,
           {"nama": nama, "peran": peran, "prodi": prodi})
    return (f"{nama} ({telegram_id}) {'ditambahkan' if baru else 'diaktifkan lagi'}.\n"
            + terapkan(diam=True))


def nonaktif(telegram_id: int, alasan: str = "") -> str:
    init_db()
    with SessionLocal() as s:
        a = s.get(Admin, telegram_id)
        if not a:
            return f"{telegram_id} tidak ada di daftar admin."
        # Dinonaktifkan, bukan dihapus. Siapa yang pernah punya akses dan kapan
        # dicabutnya adalah pertanyaan yang muncul justru setelah ada masalah.
        a.aktif = False
        a.catatan = alasan or a.catatan
        nama = a.nama
        s.commit()
    _catat("admin_dinonaktifkan", telegram_id, {"nama": nama, "alasan": alasan})
    return f"{nama} ({telegram_id}) dinonaktifkan.\n" + terapkan(diam=True)


def impor_dari_env() -> str:
    """Sekali jalan: isi tabel dari daftar yang sudah ada di .env Hermes.

    Tanpa ini langkah pertamanya adalah daftar kosong, dan `terapkan` yang pertama akan
    menolak jalan atau mengunci semua orang.
    """
    init_db()
    berkas = berkas_hermes()
    if not berkas:
        return "Berkas .env profil Hermes tidak ketemu."
    ada = []
    for b in berkas.read_text(encoding="utf-8").splitlines():
        if b.strip().startswith(f"{KUNCI}="):
            nilai = b.split("=", 1)[1].split("#")[0]
            ada = [x.strip() for x in nilai.split(",") if x.strip().isdigit()]
            break
    if not ada:
        return f"{KUNCI} tidak ada isinya di {berkas}."
    n = 0
    with SessionLocal() as s:
        for x in ada:
            if not s.get(Admin, int(x)):
                s.add(Admin(telegram_id=int(x), nama=f"admin {x}",
                            catatan="diimpor dari .env Hermes", ditambah_oleh="impor"))
                n += 1
        s.commit()
    return (f"{n} admin diimpor dari {berkas}. Mohon namanya dibetulkan lewat "
            "'python -m scripts.admin tambah <id> \"<nama>\"'.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = p.add_subparsers(dest="perintah", required=True)
    sub.add_parser("daftar")
    sub.add_parser("terapkan")
    sub.add_parser("impor-env")
    t = sub.add_parser("tambah")
    t.add_argument("telegram_id", type=int)
    t.add_argument("nama")
    t.add_argument("--peran", default="")
    t.add_argument("--catatan", default="")
    t.add_argument("--prodi", default="",
                   help="prodi yang diurus, misalnya IF, DS, TI, RPL, PJJ. "
                        "Kosong berarti menerima prodi mana pun yang belum ada adminnya")
    n = sub.add_parser("nonaktif")
    n.add_argument("telegram_id", type=int)
    n.add_argument("--alasan", default="")

    a = p.parse_args()
    if a.perintah == "daftar":
        print(daftar())
    elif a.perintah == "terapkan":
        terapkan()
    elif a.perintah == "impor-env":
        print(impor_dari_env())
    elif a.perintah == "tambah":
        print(tambah(a.telegram_id, a.nama, a.peran, a.catatan, a.prodi))
    elif a.perintah == "nonaktif":
        print(nonaktif(a.telegram_id, a.alasan))


def _uji() -> None:
    """Uji sendiri, dengan .env tiruan supaya berkas Hermes yang asli tidak tersentuh."""
    import tempfile

    from app.db import pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('admin')}")
    init_db()

    tiruan = Path(tempfile.gettempdir()) / "uji-hermes.env"
    tiruan.write_text(
        "TELEGRAM_BOT_TOKEN=rahasia-yang-tidak-boleh-hilang\n"
        "TELEGRAM_ALLOWED_USERS=111,222        # lama\n"
        "OPENROUTER_API_KEY=juga-rahasia\n", encoding="utf-8")
    os.environ["HERMES_ADMIN_ENV"] = str(tiruan)

    assert "2 admin diimpor" in impor_dari_env()
    tambah(111, "Orang Satu", peran="admin prodi")
    tambah(333, "Orang Tiga")
    isi = tiruan.read_text(encoding="utf-8")
    assert "TELEGRAM_ALLOWED_USERS=111,222,333" in isi, isi
    # Baris lain berkas itu HARUS utuh. Berkas ini milik Hermes dan memuat token bot;
    # menyusunnya ulang dari yang kita tahu berarti membuang yang tidak kita tahu.
    assert "rahasia-yang-tidak-boleh-hilang" in isi and "juga-rahasia" in isi, \
        "menulis daftar admin tidak boleh menghapus isi lain berkas .env"

    nonaktif(222, alasan="pindah unit")
    isi = tiruan.read_text(encoding="utf-8")
    assert "TELEGRAM_ALLOWED_USERS=111,333" in isi, isi
    assert "NONAKTIF 222" in daftar().replace("  ", " "), daftar()

    # Daftar kosong menutup pintu untuk semua orang, termasuk yang bisa membetulkannya.
    nonaktif(111)
    nonaktif(333)
    r = terapkan(diam=True)
    assert "TIDAK menulis daftar kosong" in r, r
    # Yang tertulis tetap keadaan terakhir yang sah, yaitu sesudah 111 dicabut dan
    # sebelum 333 dicabut. Penolakan tidak boleh meninggalkan berkas setengah jalan.
    assert "TELEGRAM_ALLOWED_USERS=333" in tiruan.read_text(encoding="utf-8"), \
        "berkas berubah padahal penulisan ditolak"

    tiruan.unlink()
    print("OK, daftar admin di basis data, .env Hermes ikut ditulis, isinya utuh")


if __name__ == "__main__":
    if "--uji" in sys.argv:
        _uji()
    else:
        main()
