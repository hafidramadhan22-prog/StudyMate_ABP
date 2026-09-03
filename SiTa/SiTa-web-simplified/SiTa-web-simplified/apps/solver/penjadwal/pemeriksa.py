"""
Independent checker for a produced schedule (SPEC N-04).

Plain code. No CP-SAT, no model, no shared helpers with solver.py beyond the rank
table. That separation is the whole point: if the checker imported the solver's logic
it would agree with the solver's mistakes, and we would learn nothing.

Every solver output runs through this before it reaches the admin. Zero hard-rule
violations, always, is a requirement rather than a target.

The checker is itself tested by injecting known violations (see __main__), because a
checker that never fires is indistinguishable from a checker that is broken.
"""
from __future__ import annotations

from collections import defaultdict

JFA_URUT = {"njad": 0, "asisten ahli": 1, "lektor": 2, "lektor kepala": 3,
            "guru besar": 4}


def periksa(data: dict, jadwal: list, tak_terjadwal: set | None = None) -> list[str]:
    """Return a list of violations. Empty list means the schedule is valid.

    `tak_terjadwal` adalah NIM yang memang SENGAJA tidak dijadwalkan, yaitu jadwal
    sebagian. Hanya C8 yang melonggar untuk mereka, dan hanya untuk yang disebut namanya.

    Bentuknya daftar yang harus diserahkan, bukan disimpulkan dari jadwalnya sendiri, dan
    itu inti dari kegunaannya. Pemeriksa yang menyimpulkan "yang tidak ada di jadwal
    berarti memang sengaja ditinggal" akan menyetujui setiap mahasiswa yang hilang, dan
    justru pemeriksaan itu yang paling dibutuhkan: solver yang keliru tidak menghasilkan
    error, ia menghasilkan jadwal yang kelihatan wajar dengan satu orang lenyap darinya.

    Jadi yang diperiksa di sini bergeser, bukan hilang: mahasiswa yang disebut harus
    benar-benar TIDAK ADA di jadwal, dan yang tidak disebut tetap wajib tepat sekali.
    """
    salah: list[str] = []
    dosen = data["dosen"]
    cfg = data.get("konfigurasi", {})
    min_p1 = JFA_URUT.get(str(cfg.get("min_jfa_penguji1", "asisten ahli")).lower(), 1)
    p2_wajib = bool(cfg.get("pemb2_wajib_hadir", True))
    per_nim = {m["nim"]: m for m in data["mahasiswa"]}

    def kunci(j):
        return (j["tanggal"], int(j["sesi"])) if isinstance(j, dict) else (j.tanggal, j.sesi)

    def amb(j, f):
        return j[f] if isinstance(j, dict) else getattr(j, f)

    def slot(j):
        """Every (date, session) this sitting occupies. C13: Capstone occupies two.

        The checker has to know this independently of the solver. If it only looked at
        the start session, a Capstone sitting running 08.00-11.30 and a normal one at
        10.00 would both pass while sharing a room and a panel for ninety minutes,
        which is the exact failure a second opinion exists to catch.
        """
        t, se = kunci(j)
        m = per_nim.get(amb(j, "nim")) or {}
        return [(t, se), (t, se + 1)] if m.get("dua_sesi") else [(t, se)]

    # C8-hard: everyone scheduled exactly once
    hitung = defaultdict(int)
    for j in jadwal:
        hitung[amb(j, "nim")] += 1
    lepas = set(tak_terjadwal or ())
    for nim in per_nim:
        harus = 0 if nim in lepas else 1
        if hitung[nim] != harus:
            salah.append(
                f"C8: {nim} dijadwalkan {hitung[nim]} kali, harus tepat {harus}"
                + (" karena disebut tidak terjadwal" if nim in lepas else ""))
    # Nama yang disebut tidak terjadwal tapi bukan mahasiswa periode ini berarti daftarnya
    # dan jadwalnya berasal dari dua penyusunan yang berbeda, dan membandingkan keduanya
    # tidak berarti apa-apa. Lebih baik berbunyi daripada meloloskan diam-diam.
    for nim in sorted(lepas - set(per_nim)):
        salah.append(f"C8: {nim} disebut tidak terjadwal tapi tidak ada di daftar mahasiswa")
    for nim in hitung:
        if nim not in per_nim:
            salah.append(f"C8: {nim} dijadwalkan tapi tidak ada di daftar mahasiswa")

    # C9: one defence per (date, session, room)
    dipakai = defaultdict(list)
    for j in jadwal:
        for ts in slot(j):
            dipakai[(*ts, amb(j, "ruang"))].append(amb(j, "nim"))
    for (t, s, r), isi in dipakai.items():
        if len(isi) > 1:
            salah.append(f"C9: ruang {r} pada {t} sesi {s} dipakai {len(isi)} sidang: {isi}")

    # C10 and C1: lecturer occupancy per slot, counting all four roles
    sibuk = defaultdict(list)
    for j in jadwal:
        m = per_nim.get(amb(j, "nim"), {})
        peran = list(m.get("pemb") or [])
        if not p2_wajib and len(peran) > 1:
            peran = peran[:1]
        for d in peran + [amb(j, "penguji1"), amb(j, "penguji2")]:
            for ts in slot(j):
                sibuk[(d, *ts)].append(amb(j, "nim"))
    for (d, t, s), isi in sibuk.items():
        if len(isi) > 1:
            salah.append(f"C10: dosen {d} pada {t} sesi {s} ada di {len(isi)} sidang: {isi}")

    for kode, info in dosen.items():
        for entri in info.get("tidak_bisa") or []:
            tgl, sesi = entri[0], entri[1]
            for (d, t, s), isi in sibuk.items():
                if d == kode and t == tgl and (sesi is None or int(sesi) == s):
                    salah.append(f"C1: dosen {kode} dijadwalkan {t} sesi {s} "
                                 f"padahal menyatakan tidak bisa")

    for j in jadwal:
        nim = amb(j, "nim")
        m = per_nim.get(nim)
        if not m:
            continue
        p1, p2 = amb(j, "penguji1"), amb(j, "penguji2")
        pemb = set(m.get("pemb") or [])
        calon = set(m.get("calon_penguji") or [])

        if p1 == p2:
            salah.append(f"C11: {nim} punya penguji 1 dan 2 orang yang sama ({p1})")
        for p in (p1, p2):
            if p in pemb:
                salah.append(f"C11: {nim} diuji pembimbingnya sendiri ({p})")
            if p not in calon:
                salah.append(f"C2: {nim} diuji {p} yang tidak ada di daftar calon")
        pk = JFA_URUT.get(str(dosen.get(p1, {}).get("jfa") or "").strip().lower())
        if pk is None:
            salah.append(f"C3: {nim} penguji 1 ({p1}) JFA-nya tidak diketahui, "
                         f"tidak bisa dipastikan memenuhi syarat")
        elif pk < min_p1:
            salah.append(f"C3: {nim} penguji 1 ({p1}) JFA-nya di bawah syarat")

    # C16: a special request the admin accepted is binding, so a schedule that ignores
    # one is wrong even when every other rule holds.
    for j in jadwal:
        boleh = set((per_nim.get(amb(j, "nim")) or {}).get("tanggal_wajib") or [])
        t, _ = kunci(j)
        if boleh and t not in boleh:
            salah.append(f"C16: {amb(j, 'nim')} dijadwalkan {t} padahal permintaan "
                         f"khususnya {', '.join(sorted(boleh))}")

    # C16 session pins. Checked separately because only a session the lecturer INSISTED
    # on binds; a suggested one never reaches this key, so its absence here is not a gap.
    for j in jadwal:
        se_wajib = (per_nim.get(amb(j, "nim")) or {}).get("sesi_wajib")
        _, se = kunci(j)
        if se_wajib and int(se) != int(se_wajib):
            salah.append(f"C16: {amb(j, 'nim')} dijadwalkan sesi {se} padahal "
                         f"permintaan khususnya sesi {se_wajib}")

    tanggal = set(data["periode"]["tanggal"])
    sesi_sah = set(int(x) for x in data["periode"]["sesi"])
    ruang_sah = set(data["ruang"])
    for j in jadwal:
        t, s = kunci(j)
        if t not in tanggal:
            salah.append(f"{amb(j, 'nim')}: tanggal {t} di luar periode")
        if s not in sesi_sah:
            salah.append(f"{amb(j, 'nim')}: sesi {s} tidak sah")
        if amb(j, "ruang") not in ruang_sah:
            salah.append(f"{amb(j, 'nim')}: ruang {amb(j, 'ruang')} tidak dikenal")
    return salah


if __name__ == "__main__":
    # Self-test the checker by injecting known violations. A checker that stays silent
    # is worthless, so we prove it speaks up.
    data = {
        "periode": {"tanggal": ["2026-08-03", "2026-08-04"], "sesi": [1, 2]},
        "ruang": ["R1", "R2"],
        "dosen": {
            "AAA": {"jfa": "Lektor", "tidak_bisa": []},
            "BBB": {"jfa": "Asisten Ahli", "tidak_bisa": [["2026-08-03", 1]]},
            "CCC": {"jfa": "NJAD", "tidak_bisa": []},
            "DDD": {"jfa": None, "tidak_bisa": []},
            "EEE": {"jfa": "Lektor", "tidak_bisa": []},
        },
        "mahasiswa": [
            {"nim": "1", "pemb": ["AAA"], "calon_penguji": ["BBB", "CCC", "EEE"]},
            {"nim": "2", "pemb": ["BBB"], "calon_penguji": ["AAA", "EEE"],
             "tanggal_wajib": ["2026-08-04"]},
        ],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    baik = [{"nim": "1", "tanggal": "2026-08-03", "sesi": 2, "ruang": "R1",
             "penguji1": "BBB", "penguji2": "EEE"},
            {"nim": "2", "tanggal": "2026-08-04", "sesi": 1, "ruang": "R1",
             "penguji1": "AAA", "penguji2": "EEE"}]
    assert periksa(data, baik) == [], periksa(data, baik)

    def sekali(ubah, tanda):
        j = [dict(x) for x in baik]
        ubah(j)
        hasil = periksa(data, j)
        assert any(h.startswith(tanda) for h in hasil), f"{tanda} tidak terdeteksi: {hasil}"

    sekali(lambda j: j[1].update(tanggal="2026-08-03", sesi=2, ruang="R2"), "C10")  # EEE bentrok
    sekali(lambda j: j[1].update(tanggal="2026-08-03", sesi=2, ruang="R1"), "C9")
    sekali(lambda j: j[0].update(penguji1="CCC"), "C3")     # NJAD di bawah syarat
    sekali(lambda j: j[0].update(penguji1="DDD"), "C3")     # JFA tidak diketahui
    sekali(lambda j: j[0].update(penguji2="AAA"), "C11")    # pembimbing sendiri
    sekali(lambda j: j[0].update(penguji2="BBB"), "C11")    # penguji 1 dan 2 sama
    sekali(lambda j: j[0].update(sesi=1), "C1")             # BBB tidak bisa sesi 1
    sekali(lambda j: j.pop(), "C8")
    sekali(lambda j: j[0].update(ruang="R9"), "1: ruang")

    # JADWAL SEBAGIAN. Kelonggarannya harus SEMPIT, dan tiga hal ini yang menjaganya.
    # Tanpa ketiganya, satu argumen tambahan berubah jadi pintu yang meloloskan mahasiswa
    # hilang begitu saja, dan itu justru pelanggaran yang paling sulit terlihat mata.
    sebagian = [x for x in baik if x["nim"] != "2"]
    assert periksa(data, sebagian, tak_terjadwal={"2"}) == [], \
        periksa(data, sebagian, tak_terjadwal={"2"})
    # yang hilang tapi TIDAK disebut tetap melanggar
    assert any(h.startswith("C8") for h in periksa(data, sebagian)), "C8 lolos tanpa daftar"
    # yang disebut tidak terjadwal tapi ternyata ADA di jadwal juga melanggar
    assert any(h.startswith("C8") for h in periksa(data, baik, tak_terjadwal={"2"})), \
        "disebut tidak terjadwal tapi terjadwal harus tertangkap"
    # dan menyebut nama yang bukan mahasiswa periode ini berbunyi, bukan diam
    assert any(h.startswith("C8") for h in periksa(data, baik, tak_terjadwal={"999"})), \
        "nim asing di daftar tak terjadwal harus tertangkap"
    # NIM 2 diminta di 4 Agustus; 3 Agustus melanggar C16 walau slotnya sendiri sah.
    sekali(lambda j: j[1].update(tanggal="2026-08-03", sesi=2, ruang="R2"), "C16")
    print("OK, pemeriksa menangkap 10 pelanggaran yang disuntikkan")
