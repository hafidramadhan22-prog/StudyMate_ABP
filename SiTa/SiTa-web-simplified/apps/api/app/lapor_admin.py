"""
Bot memberi tahu admin prodi yang benar. Jawaban TANYA-41.

KENAPA INI ADA. `dosen_bot.py` sudah mengatakan kepada dosen *"sudah saya catat dan
teruskan ke admin prodi"*, di sepuluh tempat. **Tidak ada apa pun yang diteruskan.**
`ADMIN_TELEGRAM_IDS` di `config.py` dibaca nol berkas di seluruh repo, dan satu-satunya
cara admin melihat kendala adalah `kendala.daftar()`, yaitu kalau admin kebetulan
bertanya. Jadi berkas ini bukan menambah fitur, ia menutup janji yang sekarang dilanggar
tiap kali seorang dosen menyampaikan kendala.

ARAHNYA KELUAR, DAN CUMA KELUAR. Tiap kali Pak Rifki menyebut admin prodi yang beliau
minta adalah bot memberi tahu: *"dia harus dikasih tau kan ke admin prodinya"* (7:58),
*"perlu dikasih ke admin itu"* (9:09), *"pasti dimention ke admin prodi"* (9:13). Tidak
ada satu pun permintaan membatasi apa yang boleh dilihat atau diubah tiap admin, dan
jangan menghidupkan pembatasan itu tanpa ada yang memintanya lebih dulu.

KENAPA PAKAI KUNCI PENDEK, BUKAN NAMA PRODINYA. Diukur pada data sungguhan, mahasiswa
dan dosen menuliskan prodi yang sama dengan kata yang berbeda:

    mahasiswa   S1 Informatika 337, S1 Sains Data 68, S1 Teknologi Informasi 55,
                S1 RPL 19, dan satu baris berbunyi AJG
    dosen       S1 Informatika 84, S1 Teknologi Informasi 31,
                S1 Rekayasa Perangkat Lunak 25, S1 Sains Data 14, S1 PJJ Informatika 12

`S1 RPL` lawan `S1 Rekayasa Perangkat Lunak`. Mencocokkan teks mentah akan gagal untuk
19 mahasiswa, dan gagalnya senyap: kendalanya jatuh ke admin cadangan dan tidak ada yang
tahu ia salah alamat.

SATU PRODI BELUM PUNYA ADMIN. Bu Lathifah menyebut empat, *"masing-masing prodi RPL, DS,
IF, PJJ"* (19 Agustus 17:59). **`S1 Teknologi Informasi` tidak ada di daftar itu, dan
mahasiswanya 55 orang.** Belum ditanyakan. Sampai terjawab mereka jatuh ke admin
tak-terbatas, dan pesannya menyebutkan prodinya supaya salah alamat terlihat.

YANG TIDAK BOLEH TERJADI: kendala yang tidak sampai ke siapa pun. Itu lebih buruk
daripada kendala yang sampai ke orang yang salah, karena yang salah alamat masih bisa
meneruskan sedangkan yang hilang tidak pernah muncul lagi.
"""
from __future__ import annotations

import logging

from sqlalchemy import select

from .db import SessionLocal
from .models import Admin

log = logging.getLogger("lapor_admin")

# Kunci pendek, dan urutan pemeriksaannya penting. "informatika" muncul juga di dalam
# "PJJ Informatika", jadi PJJ diperiksa lebih dulu atau seluruh prodi PJJ terbaca IF.
#
# Dicocokkan lewat potongan kata pada teks yang sudah dikecilkan hurufnya, bukan lewat
# kesamaan persis, karena yang datang berupa teks bebas dari dua sumber berbeda yang
# tidak pernah sepakat ejaannya.
PETA = [
    ("PJJ", ("pjj",)),
    ("RPL", ("rpl", "rekayasa perangkat lunak")),
    ("DS", ("sains data", "data science")),
    ("TI", ("teknologi informasi",)),
    ("IF", ("informatika",)),
]


def prodi_kunci(teks: str | None) -> str | None:
    """Petakan nama prodi apa pun ke kunci pendek. None kalau tidak dikenali.

    None bukan kegagalan yang perlu disembunyikan: ia yang membuat mahasiswa berprodi
    `AJG` tetap dilaporkan ke seseorang, bukan hilang.
    """
    t = " ".join((teks or "").strip().lower().split())
    if not t:
        return None

    # KUNCI PENDEKNYA SENDIRI DIPERIKSA LEBIH DULU, dan persis, bukan sebagai potongan.
    #
    # Tanpa blok ini `prodi_kunci("IF")` mengembalikan None, karena "informatika" tidak
    # ada di dalam "if". Akibatnya admin yang didaftarkan `--prodi IF` seperti yang
    # disuruh dokumen kita sendiri tidak menerima satu pun kendala, dan tidak ada galat
    # di mana pun: kendalanya cuma jatuh ke admin tak-terbatas.
    #
    # `RPL` dan `PJJ` kebetulan lolos karena kunci pendeknya juga terdaftar sebagai
    # potongan, dan uji yang pertama ditulis kebetulan memakai `RPL`. Jadi ujinya hijau
    # sementara tiga dari lima prodi tidak berfungsi. Ditemukan waktu Iqbal minta
    # dicontohkan bagaimana bentuknya, bukan oleh uji mana pun.
    #
    # Dicocokkan PERSIS, bukan sebagai potongan, karena kunci sependek "ds" dan "ti"
    # akan bertemu di tengah kata lain dan mencuri prodi yang bukan miliknya.
    tegak = t.upper()
    for kunci, _ in PETA:
        if tegak == kunci:
            return kunci

    for kunci, potongan in PETA:
        if any(x in t for x in potongan):
            return kunci
    return None


def penerima(s, prodi: str | None) -> list[Admin]:
    """Admin yang harus diberi tahu untuk prodi ini.

    Aturannya dua baris. Admin aktif yang prodinya cocok, dan kalau tidak ada satu pun,
    admin aktif yang prodinya KOSONG, yaitu yang tidak dibatasi. Bukan keduanya
    sekaligus: admin tak-terbatas ada untuk menangkap yang jatuh, bukan untuk menerima
    salinan segala hal dan berhenti membacanya.
    """
    kunci = prodi_kunci(prodi)
    aktif = list(s.scalars(select(Admin).where(Admin.aktif.is_(True))))
    if kunci:
        cocok = [a for a in aktif if prodi_kunci(a.prodi) == kunci]
        if cocok:
            return cocok
    return [a for a in aktif if not (a.prodi or "").strip()]


def beritahu(prodi: str | None, teks: str) -> int:
    """Kirim satu pemberitahuan ke admin prodi yang benar. Kembalikan berapa yang masuk.

    TIDAK PERNAH MELEMPAR PENGECUALIAN. Pemanggilnya adalah penangan pesan dosen, dan
    kegagalan di sini harus berupa admin yang tidak diberi tahu, bukan dosen yang tidak
    dibalas. Dosen sudah menekan tombolnya dan kendalanya sudah tersimpan; yang gagal
    cuma kabarnya.

    Yang gagal DICATAT ke log dengan prodinya, supaya "kenapa saya tidak dapat kabar"
    punya jawaban yang bisa dicari, bukan cuma hening.
    """
    try:
        from .blast import _kirim_admin
        with SessionLocal() as s:
            tujuan = penerima(s, prodi)
            if not tujuan:
                log.warning("tidak ada admin yang bisa diberi tahu untuk prodi %r", prodi)
                return 0
            masuk = sum(1 for a in tujuan if _kirim_admin(a.telegram_id, teks))
        if not masuk:
            log.warning("pemberitahuan ke %d admin prodi %r tidak satu pun terkirim",
                        len(tujuan), prodi)
        return masuk
    except Exception as e:
        log.warning("pemberitahuan admin gagal (%s): %s", type(e).__name__, e)
        return 0


def _uji() -> None:
    """Dijalankan dengan basis data buangan. Pengirimannya ditiru, bukan disentuh."""
    from .db import init_db, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('lapor_admin')}")
    init_db()

    # Kelima nilai prodi mahasiswa dan kelima nilai prodi dosen SUNGGUHAN, disalin dari
    # basis data hasil impor data pegawai. Bukan dikarang: seluruh gunanya berkas ini
    # adalah menjembatani dua kosakata yang berbeda, dan uji yang memakai ejaan karangan
    # sendiri akan lulus terhadap ejaan yang tidak pernah ada.
    assert prodi_kunci("S1 Informatika") == "IF"
    assert prodi_kunci("S1 Sains Data") == "DS"
    assert prodi_kunci("S1 Teknologi Informasi") == "TI"
    assert prodi_kunci("S1 RPL") == "RPL"
    assert prodi_kunci("AJG") is None
    assert prodi_kunci("S1 Rekayasa Perangkat Lunak") == "RPL"
    assert prodi_kunci("S1 PJJ Informatika") == "PJJ"
    assert prodi_kunci("S2 Informatika") == "IF"
    assert prodi_kunci(None) is None and prodi_kunci("   ") is None
    print("OK, S1 RPL dan S1 Rekayasa Perangkat Lunak sampai ke kunci yang sama")
    print("OK, PJJ tidak terbaca sebagai IF meski memuat kata Informatika")

    # KELIMA kunci pendeknya, dan ini yang dulu bolong. Uji versi pertama cuma memakai
    # RPL, satu-satunya yang kebetulan lolos, sehingga tiga dari lima prodi tidak
    # berfungsi sementara ujinya hijau. Didaftar satu per satu, bukan diwakili satu
    # contoh, karena yang membedakan kelimanya justru ada di dalam datanya.
    for kunci in ("IF", "DS", "TI", "RPL", "PJJ"):
        assert prodi_kunci(kunci) == kunci, f"kunci pendek {kunci} tidak dikenali"
        assert prodi_kunci(kunci.lower()) == kunci, f"{kunci} huruf kecil tidak dikenali"
    print("OK, kelima kunci pendek dikenali, termasuk yang ditulis huruf kecil")

    with SessionLocal() as s:
        s.add_all([
            Admin(telegram_id=9001, nama="Admin IF", prodi="S1 Informatika", aktif=True),
            Admin(telegram_id=9002, nama="Admin RPL", prodi="RPL", aktif=True),
            Admin(telegram_id=9003, nama="Super", prodi=None, aktif=True),
            Admin(telegram_id=9004, nama="Admin DS nonaktif", prodi="DS", aktif=False),
        ])
        s.commit()

        assert [a.telegram_id for a in penerima(s, "S1 Informatika")] == [9001]
        print("OK, kendala mahasiswa IF cuma sampai ke admin IF")

        # Admin menuliskan prodinya "RPL", mahasiswa menuliskannya "S1 RPL". Inilah
        # baris yang akan gagal kalau perbandingannya memakai teks mentah.
        assert [a.telegram_id for a in penerima(s, "S1 RPL")] == [9002]
        print("OK, ejaan admin dan ejaan mahasiswa yang berbeda tetap bertemu")

        # 55 mahasiswa TI dan satu mahasiswa AJG. Keduanya belum punya admin sendiri,
        # dan keduanya TIDAK BOLEH hilang.
        assert [a.telegram_id for a in penerima(s, "S1 Teknologi Informasi")] == [9003]
        assert [a.telegram_id for a in penerima(s, "AJG")] == [9003]
        assert [a.telegram_id for a in penerima(s, None)] == [9003]
        print("OK, prodi tanpa admin dan prodi tak dikenal jatuh ke admin tak-terbatas")

        assert 9004 not in [a.telegram_id for a in penerima(s, "S1 Sains Data")]
        print("OK, admin nonaktif tidak pernah jadi tujuan")

        # Prodi yang adminnya ada tapi sedang nonaktif tetap harus sampai ke seseorang.
        assert [a.telegram_id for a in penerima(s, "S1 Sains Data")] == [9003]
        print("OK, adminnya nonaktif pun kendalanya tetap sampai ke admin tak-terbatas")

    # Token bot admin memang kosong di laptop, jadi ini sekalian membuktikan hal yang
    # paling penting: tanpa token, fungsinya mengembalikan 0 dan TIDAK melempar apa pun.
    assert beritahu("S1 Informatika", "uji") == 0
    print("OK, tanpa token bot admin ia mengembalikan 0 dan tidak melempar pengecualian")

    with SessionLocal() as s:
        for a in s.scalars(select(Admin).where(Admin.telegram_id >= 9001)):
            s.delete(a)
        s.commit()
    print("\nSEMUA LULUS")


if __name__ == "__main__":
    _uji()
