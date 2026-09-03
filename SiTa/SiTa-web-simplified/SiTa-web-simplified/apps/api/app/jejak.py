"""Ke mana waktu satu balasan bot habis, diukur per langkah.

Kenapa ini ada, dan kenapa baru sekarang. `bot_dosen` sudah lama mencatat berapa lama
satu update dikerjakan, dan komentarnya sendiri berbunyi "diukur, bukan ditebak". Tapi
yang diukur cuma TOTALNYA, dan total tanpa rincian menghasilkan tebakan yang kelihatan
sibuk.

Terbukti 18 Agustus. Log Iqbal memperlihatkan balasan yang berulang kali makan **22,5
detik** sementara yang biasa 1,5 detik. Empat tersangka diperiksa satu per satu dengan
mengukur langsung, dan **keempatnya meleset**:

    model NLU        3,1 detik
    SMTP Gmail       4,8 detik, sambung sampai login
    Telegram         0,57 detik per panggilan
    solver           tidak dipakai bot dosen sama sekali

Jadi 22,5 detik itu bukan salah satu dari keempatnya, dan menebak yang kelima akan
memakan waktu yang sama dengan mengukurnya. Berkas ini yang mengukurnya.

Yang dicatat cuma nama langkah, jumlah panggilan, dan totalnya. **Tidak ada isi pesan,
tidak ada alamat email, tidak ada NIM**, karena keluarannya masuk log yang dibaca siapa
pun yang membuka terminal.

Pemakaian:

    from .jejak import jejak
    with jejak("telegram"):
        ...

Thread-local, karena tiap antrean di `bot_dosen` punya utasnya sendiri dan dua dosen yang
dilayani bersamaan tidak boleh saling menambahkan angka.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager

_lokal = threading.local()


def mulai() -> None:
    """Kosongkan catatan. Dipanggil di awal tiap update."""
    _lokal.catat = {}


@contextmanager
def jejak(nama: str):
    """Catat lama satu langkah. Aman dipanggil di luar update, tinggal tidak mencatat."""
    t0 = time.time()
    try:
        yield
    finally:
        catat = getattr(_lokal, "catat", None)
        if catat is not None:
            n, total = catat.get(nama, (0, 0.0))
            catat[nama] = (n + 1, total + time.time() - t0)


def ringkas(total_detik: float) -> str:
    """Rincian untuk satu baris log, terurut dari yang paling lama.

    `lain` adalah sisa yang tidak tertutup satu pun probe, dan justru itu angka paling
    berguna: kalau ia yang besar, probenya dipasang di tempat yang salah.
    """
    catat = getattr(_lokal, "catat", None) or {}
    if not catat:
        return ""
    bagian = [f"{nama} {n}x={total:.1f}"
              for nama, (n, total) in sorted(catat.items(), key=lambda x: -x[1][1])]
    lain = total_detik - sum(total for _, total in catat.values())
    if lain > 0.3:
        bagian.append(f"lain={lain:.1f}")
    return "  " + " ".join(bagian)


if __name__ == "__main__":
    mulai()
    with jejak("a"):
        time.sleep(0.05)
    with jejak("a"):
        time.sleep(0.05)
    with jejak("b"):
        time.sleep(0.02)
    r = ringkas(0.5)
    assert "a 2x=0.1" in r, r
    assert "b 1x=0.0" in r, r
    assert "lain=0.4" in r, r
    # Di luar update tidak mencatat apa pun dan tidak meledak.
    _lokal.catat = None
    with jejak("c"):
        pass
    assert ringkas(1.0) == ""
    print("OK, jejak mencatat per langkah dan menghitung sisanya:", r.strip())
