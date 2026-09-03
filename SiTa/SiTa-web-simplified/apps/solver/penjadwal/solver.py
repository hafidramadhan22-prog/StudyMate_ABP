"""
CP-SAT scheduler for sidang (stage 3, SCHEDULING_RULES section 6).

A pure function. Same input plus same seed gives the same output. No database, no
network, no state between runs, and it never learns a lecturer's name.

What we build here is the PROBLEM, not the search. Variables and constraints go in,
CP-SAT finds the assignment. There is no algorithm in this file on purpose: writing our
own search would mean proving our own correctness, while CP-SAT has been proven by
everyone else. Our job is to translate the faculty's rules faithfully, and a separate
checker verifies that translation independently.

Why a solver and not an LLM: measured in TANYA-1, Hermes got 1 of 120 correct in
4.6 minutes, CP-SAT got 120 of 120 in 2.7 seconds.

Modelling note. A slot is (date, session, room), but rooms are interchangeable, so the
model works on (date, session) with a capacity equal to the room count and rooms are
handed out afterwards. That removes a whole index from the model at no cost in
correctness, which is what keeps 273 students at 11 seconds.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

# NJAD is the lowest, Guru Besar the highest (SCHEDULING_RULES C3).
JFA_URUT = {"njad": 0, "asisten ahli": 1, "lektor": 2, "lektor kepala": 3,
            "guru besar": 4}


@dataclass
class Jadwal:
    nim: str
    tanggal: str
    sesi: int
    ruang: str
    penguji1: str
    penguji2: str


@dataclass
class Hasil:
    ok: bool
    jadwal: list[Jadwal] = field(default_factory=list)
    beban: dict[str, int] = field(default_factory=dict)
    detik: float = 0.0
    status: str = ""
    sebab: list[str] = field(default_factory=list)   # why INFEASIBLE, in plain words
    # Mahasiswa yang TIDAK masuk jadwal, nim -> alasannya. Selalu kosong pada jalur
    # ketat; hanya terisi bila `sebagian=True` dipakai. Ada di Hasil dan bukan dihitung
    # ulang pemanggil, karena alasannya cuma diketahui di sini.
    tak_terjadwal: dict[str, list[str]] = field(default_factory=dict)


def _peringkat(jfa: str | None) -> int | None:
    """None means unknown, which is NOT the same as lowest (see C3 note in the docs)."""
    return JFA_URUT.get((jfa or "").strip().lower()) if jfa else None


def _kelayakan(data: dict) -> list[tuple[str | None, str]]:
    """Cheap pre-flight checks that name a cause before the solver returns INFEASIBLE.

    Worth doing because a bare INFEASIBLE is useless to the admin: in testing, a single
    bad row made the whole instance unsolvable in 0.6 s with no indication of which row.
    """
    keluhan: list[tuple[str | None, str]] = []
    dosen = data["dosen"]
    slot = [(t, s) for t in data["periode"]["tanggal"] for s in data["periode"]["sesi"]]
    kapasitas = len(slot) * len(data["ruang"])
    if len(data["mahasiswa"]) > kapasitas:
        keluhan.append((
            None,
            f"{len(data['mahasiswa'])} mahasiswa tapi kapasitas cuma {kapasitas} "
            f"({len(data['periode']['tanggal'])} hari x {len(data['periode']['sesi'])} sesi "
            f"x {len(data['ruang'])} ruang). Tambah hari atau ruang."))

    min_p1 = JFA_URUT.get(str(data.get("konfigurasi", {})
                              .get("min_jfa_penguji1", "asisten ahli")).lower(), 1)
    for m in data["mahasiswa"]:
        pemb = set(m.get("pemb") or [])
        calon = [d for d in (m.get("calon_penguji") or []) if d not in pemb]
        if len(calon) < 2:
            keluhan.append((m["nim"], f"{m['nim']}: calon penguji sah cuma {len(calon)}, butuh 2"))
            continue
        layak_p1 = [d for d in calon
                    if (_peringkat(dosen.get(d, {}).get("jfa")) or -1) >= min_p1]
        if not layak_p1:
            keluhan.append((m["nim"],
                f"{m['nim']}: tidak ada calon penguji yang memenuhi syarat Penguji 1 "
                f"(minimal {data.get('konfigurasi', {}).get('min_jfa_penguji1', 'Asisten Ahli')})"))

    # C16. A special request is binding (TANYA-33), so a request that cannot be met is a
    # refusal to schedule, not a preference quietly dropped. Named here for the same
    # reason as everything else in this function: the solver would otherwise return a
    # bare INFEASIBLE and the admin would have no way to know one request caused it.
    tanggal_periode = set(data["periode"]["tanggal"])
    for m in data["mahasiswa"]:
        boleh = set(m.get("tanggal_wajib") or [])
        if not boleh:
            continue
        di_periode = boleh & tanggal_periode
        if not di_periode:
            keluhan.append((m["nim"],
                f"{m['nim']}: ada permintaan khusus untuk tanggal "
                f"{', '.join(sorted(boleh))}, tapi tanggal itu di luar periode. "
                "Perlebar periodenya, atau tolak permintaan itu supaya tidak mengikat"))
            continue
        # Only the first supervisor is checked. Pembimbing 2 may be absent (C4), so a
        # complaint about anyone else could be wrong; about this one it never is.
        pemb = [d for d in (m.get("pemb") or []) if d]
        if not pemb:
            continue
        tutup = {tuple(x) if isinstance(x, list) else x
                 for x in dosen.get(pemb[0], {}).get("tidak_bisa", [])}
        hari_penuh = {t for t, s in tutup if s is None}
        if not any(t in di_periode and t not in hari_penuh and (t, s) not in tutup
                   for t, s in slot):
            keluhan.append((m["nim"],
                f"{m['nim']}: permintaan khusus menempatkannya di "
                f"{', '.join(sorted(di_periode))}, tapi pembimbingnya {pemb[0]} "
                "menutup seluruh tanggal itu. Salah satu dari keduanya harus mengalah"))

    # C16 session pins, same treatment as the dates: an impossible one is named here
    # rather than left to come back as a bare INFEASIBLE, because a hard rule with no
    # explanation is a hard rule the admin cannot act on.
    sesi_periode = set(data["periode"]["sesi"])
    for m in data["mahasiswa"]:
        se_wajib = m.get("sesi_wajib")
        if not se_wajib:
            continue
        if se_wajib not in sesi_periode:
            keluhan.append((m["nim"],
                f"{m['nim']}: ada permintaan khusus untuk sesi {se_wajib}, tapi sesi itu "
                f"tidak ada. Yang tersedia sesi {', '.join(map(str, sorted(sesi_periode)))}"))
            continue
        # A Capstone sitting occupies two sessions (C13), so it can only START on an odd
        # one. Pinning it to an even session is impossible, and saying so beats a silent
        # INFEASIBLE the admin has to guess at.
        if m.get("dua_sesi") and se_wajib % 2 == 0:
            keluhan.append((m["nim"],
                f"{m['nim']}: sidang Capstone memakai dua sesi bersambung, jadi hanya "
                f"bisa mulai di sesi ganjil. Permintaan sesi {se_wajib} tidak mungkin "
                "dipenuhi"))

    # A supervisor with fewer free slots than students who need them (rule C5).
    #
    # Worth naming here rather than letting the solver return INFEASIBLE, because a bare
    # "semua aturan tidak bisa dipenuhi bersamaan" tells the admin nothing about which of
    # 183 lecturers caused it. This became reachable the moment the parser learned to
    # read "mohon tidak dijadwalkan karena cuti": before that such answers were dropped
    # and the lecturer stayed wrongly available, so the schedule always found a way.
    #
    # Which supervisors provably have to be in the room decides what this may count, and
    # that changed on 4 August. It used to count only students with no second supervisor,
    # on the reasoning that C4 lets Pembimbing 2 stand in elsewhere. But C4 substitution
    # is not built (item 2.17); what was built is Pembimbing 2 no longer having to
    # attend, which means Pembimbing 1 of EVERY student does. Counting only the
    # single-supervisor students therefore understated the floor and let real dead ends
    # through as a bare INFEASIBLE.
    #
    # It stays a floor that cannot be argued with, so a complaint here is never a false
    # alarm. When 2.17 lands this has to loosen again, in step with it.
    for d, (butuh, luang, nims) in sorted(kekurangan_ketersediaan(data).items()):
        keluhan.append((
            None,
            f"{d}: wajib hadir di {butuh} sidang sebagai Pembimbing 1 "
            f"tapi hanya menyisakan {luang} sesi kosong. "
            f"Minta {d} membuka setidaknya {butuh - luang} sesi lagi, atau isi "
            f"ketersediaannya lewat sheet. NIM terdampak: {', '.join(nims[:5])}"))

    # Mahasiswa yang tidak punya SATU PUN waktu di mana pembimbing dan dua calon
    # pengujinya sama-sama bisa. Ini pemeriksaan yang paling sering dibutuhkan dan
    # paling lama tidak ada: pemeriksaan lain melihat satu dosen atau satu baris data,
    # sementara kebuntuan yang sebenarnya lahir dari IRISAN ketersediaan beberapa orang.
    #
    # Tanpa ini solver mengembalikan "semua aturan tidak bisa dipenuhi bersamaan", admin
    # tidak tahu harus berbuat apa, dan model mengisi kekosongan itu dengan tebakan yang
    # terdengar masuk akal. Terjadi 6 Agustus: bot menyebut "ketersediaan dosen yang
    # ketat pada sesi tertentu" padahal sebabnya satu mahasiswa dengan nol slot.
    #
    # Batas bawah yang tidak bisa dibantah: ini hanya melihat orang-orang milik mahasiswa
    # itu sendiri, tanpa ruang dan tanpa persaingan dengan mahasiswa lain. Keduanya hanya
    # memperketat. Jadi nol di sini berarti nol sungguhan.
    for m in data["mahasiswa"]:
        pemb = [d for d in (m.get("pemb") or []) if d]
        calon = [c for c in (m.get("calon_penguji") or []) if c not in set(pemb)]
        if not pemb or len(calon) < 2:
            continue                      # sudah dikeluhkan di atas
        wajib_hadir = pemb[0]
        mungkin = []
        for ts in slot:
            if wajib_hadir and ts in _tutup(dosen, wajib_hadir, data):
                continue
            luang = [c for c in calon if ts not in _tutup(dosen, c, data)]
            if len(luang) < 2:
                continue
            if any((_peringkat(dosen.get(c, {}).get("jfa")) or -1) >= min_p1
                   for c in luang):
                mungkin.append(ts)
        if not mungkin:
            sibuk = [f"{c} ({len(_tutup(dosen, c, data))} sesi tertutup)"
                     for c in ([pemb[0]] + calon)]
            keluhan.append((m["nim"],
                f"{m['nim']}: tidak ada satu pun waktu di seluruh periode yang "
                f"pembimbing dan dua calon pengujinya sama-sama bisa. "
                f"Yang terlibat: {', '.join(sibuk)}. "
                "Selama irisan ini kosong, jadwalnya mustahil disusun berapa kali pun "
                "dicoba. Yang bisa menolong: salah satu dari mereka membuka satu sesi "
                "lagi, atau mahasiswa ini diberi calon penguji tambahan."))

    return keluhan


def periksa_kelayakan(data: dict) -> list[str]:
    """Cheap pre-flight checks that name a cause before the solver returns INFEASIBLE.

    Worth doing because a bare INFEASIBLE is useless to the admin: in testing, a single
    bad row made the whole instance unsolvable in 0.6 s with no indication of which row.

    Kalimatnya saja. Yang butuh tahu keluhan itu MILIK SIAPA memakai `_kelayakan`, dan
    itu satu-satunya alasan keduanya dipisah: menebak NIM dengan memotong teks di depan
    titik dua pernah ditulis di sebuah alat ukur, dan bentuk seperti itu diam-diam ikut
    membuang mahasiswa yang keluhannya sebenarnya milik seorang dosen.
    """
    return [pesan for _, pesan in _kelayakan(data)]


def _tutup(dosen: dict, kode: str, data: dict) -> set:
    """Setiap (tanggal, sesi) yang dosen ini nyatakan tidak bisa.

    Tanggal tanpa nomor sesi menutup seluruh sesi di hari itu, dan itu bentuk yang
    paling sering: dari empat belas jawaban di data uji, semuanya sehari penuh.
    """
    mentah = {tuple(x) if isinstance(x, list) else x
              for x in dosen.get(kode, {}).get("tidak_bisa", [])}
    hari_penuh = {t for t, s in mentah if s is None}
    return ({(t, s) for t in hari_penuh for s in data["periode"]["sesi"]}
            | {(t, int(s)) for t, s in mentah if s is not None})


def kekurangan_ketersediaan(data: dict) -> dict[str, tuple[int, int, list[str]]]:
    """C5. Supervisors with fewer free sessions than sittings they must attend.

    Returns {kode: (sittings required, sessions still open, the NIMs)}. The numbers come
    back rather than a sentence because two different readers need them: the pre-flight
    check above turns them into a complaint for the admin, and the bot turns them into a
    request to the lecturer that names the actual students. Two copies of this arithmetic
    would eventually disagree, and the disagreement would be a lecturer asked to open
    sessions they do not owe.
    """
    dosen = data["dosen"]
    slot = [(t, s) for t in data["periode"]["tanggal"] for s in data["periode"]["sesi"]]
    p2_ikut = bool(data.get("konfigurasi", {}).get("pemb2_wajib_hadir", True))

    wajib: dict[str, list[str]] = {}
    for m in data["mahasiswa"]:
        pemb = [d for d in (m.get("pemb") or []) if d]
        if pemb and (len(pemb) == 1 or not p2_ikut):
            wajib.setdefault(pemb[0], []).append(m["nim"])

    kurang: dict[str, tuple[int, int, list[str]]] = {}
    for d, nims in wajib.items():
        tutup = {tuple(x) if isinstance(x, list) else x
                 for x in dosen.get(d, {}).get("tidak_bisa", [])}
        # A closed date with no session closes every session on that date.
        hari_penuh = {t for t, s in tutup if s is None}
        luang = sum(1 for t, s in slot
                    if t not in hari_penuh and (t, s) not in tutup)
        if luang < len(nims):
            kurang[d] = (len(nims), luang, nims)
    return kurang


def selesaikan(data: dict, detik_maks: int = 120,
               sebelumnya: list | None = None, worker: int = 8,
               sebagian: bool = False) -> Hasil:
    """Build the model and solve. See SCHEDULING_RULES section 6 for the input shape.

    `sebagian` melonggarkan SATU hal: setiap mahasiswa dijadwalkan **paling banyak**
    sekali, bukan tepat sekali. Aturan keras lainnya tidak disentuh sama sekali, dan
    mahasiswa yang tidak kebagian dilaporkan di `Hasil.tak_terjadwal`.

    Kenapa ada, dan kenapa BUKAN bawaan. Tanpa ini, satu mahasiswa yang mustahil membuat
    seluruh periode gagal: pada instans 454 mahasiswa hasilnya `UNKNOWN` tanpa satu pun
    sidang bahkan setelah 1.805 detik, sementara 440-an di antaranya sebenarnya bisa
    dijadwalkan, dan pesannya tidak menunjuk siapa pun.

    Tapi menjadikannya bawaan berbahaya dengan cara yang sunyi: kalau "semua terjadwal"
    turun dari kewajiban jadi sekadar tujuan, solver boleh diam-diam meninggalkan satu
    mahasiswa demi meratakan beban. Karena itu jalur ketat tetap yang pertama dan tidak
    berubah sebaris pun; yang longgar hanya dijalankan `jadwalkan()` SESUDAH yang ketat
    gagal, yaitu ketika hasil hari ini adalah tidak ada jadwal sama sekali.

    Dan di dalam model longgar pun ia bukan sekadar tujuan: bobotnya dibuat lebih besar
    daripada seluruh jangkauan tujuan lain digabung, sehingga menjadwalkan satu mahasiswa
    lagi selalu menang atas perbaikan pemerataan atau pasangan sebesar apa pun.
    """
    import time as _t

    mhs = data["mahasiswa"]
    dosen = data["dosen"]
    ruang = list(dict.fromkeys(data["ruang"]))          # dedupe, 26 rows but 25 rooms
    slot = [(t, s) for t in data["periode"]["tanggal"] for s in data["periode"]["sesi"]]
    cfg = data.get("konfigurasi", {})
    min_p1 = JFA_URUT.get(str(cfg.get("min_jfa_penguji1", "asisten ahli")).lower(), 1)
    p2_wajib = bool(cfg.get("pemb2_wajib_hadir", True))

    keluhan = _kelayakan(data)
    dibuang: dict[str, list[str]] = {}
    if keluhan and not sebagian:
        return Hasil(ok=False, status="TIDAK_LAYAK",
                     sebab=[pesan for _, pesan in keluhan])
    if keluhan:
        # Hanya keluhan yang MILIK seorang mahasiswa yang membuang mahasiswanya. Keluhan
        # tanpa pemilik, yaitu kapasitas periode dan dosen yang sesinya kurang, adalah
        # kesempitan menyeluruh: yang mana yang harus mengalah bukan urusan pra-periksa,
        # itu justru yang dicari model longgar di bawah.
        for nim, pesan in keluhan:
            if nim:
                dibuang.setdefault(nim, []).append(pesan)
        mhs = [m for m in mhs if m["nim"] not in dibuang]
        data = {**data, "mahasiswa": mhs}
        if not mhs:
            return Hasil(ok=False, status="TIDAK_LAYAK", tak_terjadwal=dibuang,
                         sebab=[pesan for _, pesan in keluhan])

    tidak_bisa: dict[str, set] = {}
    for kode, d in dosen.items():
        s = set()
        for entri in d.get("tidak_bisa") or []:
            tgl, sesi = entri[0], entri[1]
            if sesi is None:                            # whole day
                s.update((tgl, x) for x in data["periode"]["sesi"])
            else:
                s.add((tgl, int(sesi)))
        tidak_bisa[kode] = s

    mdl = cp_model.CpModel()
    n, k = len(mhs), len(slot)

    # C13. A Capstone sitting runs 08.00-11.30 or 13.00-16.30, which is sessions 1+2 or
    # 3+4 together. That is not a label on a slot, it is a sitting that OCCUPIES TWO of
    # them: the room is held for both, and so is every lecturer in the panel. Modelling
    # it as a longer label would let the solver put another sitting on top of it.
    #
    # y[i, j] stays the START slot. Everything that counts occupancy asks _dipakai
    # instead of using j directly.
    indeks = {ts: j for j, ts in enumerate(slot)}

    def _dipakai(i: int, j: int) -> list[int]:
        """Slot indices a sitting starting at j occupies. One, or two for Capstone."""
        if not mhs[i].get("dua_sesi"):
            return [j]
        t, se = slot[j]
        lanjut = indeks.get((t, se + 1))
        return [j] if lanjut is None else [j, lanjut]

    y = {(i, j): mdl.NewBoolVar(f"y{i}_{j}") for i in range(n) for j in range(k)}

    # A two-session sitting can only start on an odd session, and only when its partner
    # session exists on the same day. Starting on session 2 would run 10.00-14.30 across
    # the lunch break, which is not one of the two windows Bu Mita named.
    for i, m in enumerate(mhs):
        if not m.get("dua_sesi"):
            continue
        for j, (t, se) in enumerate(slot):
            if se % 2 == 0 or (t, se + 1) not in indeks:
                mdl.Add(y[i, j] == 0)
    # C16. Kept as a hard constraint on the admin's own instruction (TANYA-33): a
    # request that only nudges the objective is a request that gets ignored on a busy
    # week, and then the lecturer finds out at the sitting.
    for i, m in enumerate(mhs):
        boleh = set(m.get("tanggal_wajib") or [])
        if not boleh:
            continue
        for j, (t, se) in enumerate(slot):
            if t not in boleh:
                mdl.Add(y[i, j] == 0)

    # C16, the session half (Iqbal, 11 August). Only a session the lecturer INSISTED on
    # arrives in this key: "harus sesi 2" binds, "usul sesi 2" does not. Pinning a
    # suggestion would hand the solver a constraint nobody asked for, and the week could
    # go infeasible over a preference. The distinction is drawn in
    # `permintaan.sesi_diwajibkan`, which defaults to not binding.
    for i, m in enumerate(mhs):
        se_wajib = m.get("sesi_wajib")
        if not se_wajib:
            continue
        for j, (t, se) in enumerate(slot):
            if se != se_wajib:
                mdl.Add(y[i, j] == 0)

    calon: dict[int, list[str]] = {}
    e, p1 = {}, {}
    for i, m in enumerate(mhs):
        pemb = set(m.get("pemb") or [])
        # C11 applied here, at build time: a supervisor is never a candidate for their
        # own student, so the variable simply never exists.
        calon[i] = [d for d in dict.fromkeys(m.get("calon_penguji") or []) if d not in pemb]
        for d in calon[i]:
            e[i, d] = mdl.NewBoolVar(f"e{i}_{d}")
            p1[i, d] = mdl.NewBoolVar(f"p{i}_{d}")

    # Satu indikator per mahasiswa: 1 kalau dia dapat tempat. Pada jalur ketat nilainya
    # dipaku 1, sehingga modelnya sama persis dengan sebelum jadwal sebagian ada, dan
    # solver menyederhanakannya habis. Yang longgar membiarkannya bebas.
    jadi = {i: mdl.NewBoolVar(f"jadi{i}") for i in range(n)} if sebagian else {}

    for i, m in enumerate(mhs):
        if not sebagian:
            # PERSIS seperti sebelum jadwal sebagian ada, dan bukan karena kehati-hatian
            # berlebihan. Percobaan pertama menulis ketiganya sebagai persamaan linear
            # terhadap `jadi[i]` yang dipaku 1, yang secara logika sama. CP-SAT menangani
            # AddExactlyOne sebagai kendala tersendiri dengan propagasi yang lebih kuat,
            # dan penggantian itu langsung terlihat di uji penyusunan ulang: sidang yang
            # bertahan turun dari 40 dari 40 jadi 38. Dua dosen dikirimi pesan lagi tanpa
            # ada yang berubah bagi mereka.
            mdl.AddExactlyOne(y[i, j] for j in range(k))            # C8-hard
            mdl.Add(sum(e[i, d] for d in calon[i]) == 2)            # C2, exactly two
            mdl.AddExactlyOne(p1[i, d] for d in calon[i])           # exactly one Examiner 1
        else:
            # Dikaitkan ke `jadi` supaya mahasiswa yang tidak kebagian tempat juga tidak
            # dipaksa punya penguji; memaksanya berarti dia tetap memakan kuota dosen
            # tanpa pernah muncul di jadwal.
            mdl.Add(sum(y[i, j] for j in range(k)) == jadi[i])
            mdl.Add(sum(e[i, d] for d in calon[i]) == 2 * jadi[i])
            mdl.Add(sum(p1[i, d] for d in calon[i]) == jadi[i])
        for d in calon[i]:
            mdl.Add(p1[i, d] <= e[i, d])
            # C3. Unknown rank is excluded from Examiner 1 rather than assumed eligible,
            # because 74 of 242 codes have no rank and guessing would be silent.
            if (_peringkat(dosen.get(d, {}).get("jfa")) or -1) < min_p1:
                mdl.Add(p1[i, d] == 0)

    # C9 via room capacity, counted over occupied slots rather than start slots, so a
    # Capstone sitting consumes a room in both halves of its window.
    for jj in range(k):
        mdl.Add(sum(y[i, j] for i in range(n) for j in range(k)
                    if jj in _dipakai(i, j)) <= len(ruang))

    # C10 and C1. Every role a lecturer holds occupies them in that slot.
    pakai: dict[str, list[tuple[int, object]]] = defaultdict(list)
    for i, m in enumerate(mhs):
        hadir = list(m.get("pemb") or [])
        if not p2_wajib and len(hadir) > 1:
            hadir = hadir[:1]                                   # C4, P2 optional
        for d in hadir:
            for j in range(k):
                for jj in _dipakai(i, j):
                    pakai[d].append((jj, y[i, j]))
        for d in calon[i]:
            for j in range(k):
                z = mdl.NewBoolVar(f"z{i}_{d}_{j}")
                # Only the lower half of "z = y AND e", and that is not a shortcut, it is
                # all the meaning we use. z appears solely in constraints that push it
                # DOWN: at most one sitting per lecturer per slot, and zero on a slot the
                # lecturer closed. So the solver never wants z to be 1 unnecessarily, and
                # forcing it up when both parts are 1 is the whole job.
                #
                # It replaced AddMultiplicationEquality, which builds a full product
                # relation for every (student, candidate, slot). At 437 students that is
                # roughly two hundred thousand of them, and it was the reason the real
                # instance stopped solving at all. Measured on the same input: UNKNOWN
                # after 150 seconds before, OPTIMAL after this.
                mdl.Add(z >= y[i, j] + e[i, d] - 1)
                for jj in _dipakai(i, j):
                    pakai[d].append((jj, z))

    for d, pasangan in pakai.items():
        per_slot = defaultdict(list)
        for j, lit in pasangan:
            per_slot[j].append(lit)
        for j, lits in per_slot.items():
            mdl.Add(sum(lits) <= 1)                             # C10
            if slot[j] in tidak_bisa.get(d, ()):                # C1
                mdl.Add(sum(lits) == 0)

    # C7 soft: squeeze the busiest lecturer's combined load (supervising + examining).
    #
    # Counts only the supervising that actually costs the lecturer a slot. Since
    # Pembimbing 2 stopped being required to attend (4 August), charging them for those
    # sittings measured a duty nobody performs: it put the busiest lecturer at 66 on real
    # data when the most anyone truly attends is 36, and the objective was steering by
    # that inflated number.
    beban_maks = mdl.NewIntVar(0, max(n, 1), "beban_maks")
    for d in dosen:
        tetap = sum(1 for m in mhs
                    if d in ((m.get("pemb") or []) if p2_wajib
                             else (m.get("pemb") or [])[:1]))
        var = [e[i, d] for i in range(n) if (i, d) in e]
        if tetap or var:
            mdl.Add(tetap + sum(var) <= beban_maks)

    # C6 soft: prefer examiner pairs who have sat together before.
    #
    # A TIE-BREAKER, and the scaling below is what makes that literal rather than a hope.
    # C7 is multiplied by more than the entire pairing bonus can ever be worth, so no
    # arrangement of past partners can buy even one extra sitting on the busiest
    # lecturer. Fairness first, familiarity only among equals.
    #
    # Kept deliberately weak because the evidence is weak. The 51 percent repeat rate this
    # rule was justified by turned out to be one schedule counted three times; the real
    # figure is 18 percent, so four pairs in five have no history to prefer at all. A rule
    # standing on that should not be allowed to move anything that matters.
    #
    # Only pairs that actually appear in the history get a variable. That is what keeps it
    # cheap: on the real data most of the pairs a student could form have never happened,
    # and a variable for each would be tens of thousands of them for nothing.
    riwayat = {tuple(sorted(k.split("|"))): int(v)
               for k, v in (data.get("pasangan") or {}).items()}
    hadiah, batas_atas = [], 0
    for i in range(n):
        milik = []
        for x, a in enumerate(calon[i]):
            for b in calon[i][x + 1:]:
                w = riwayat.get(tuple(sorted((a, b))), 0)
                if not w:
                    continue
                # Upper bounds only. The objective pushes z up, so z reaches 1 exactly
                # when both examiners are chosen, and the equality constraint a product
                # would need is dead weight here.
                z = mdl.NewBoolVar(f"c6_{i}_{a}_{b}")
                mdl.Add(z <= e[i, a])
                mdl.Add(z <= e[i, b])
                milik.append((w, z))
        if milik:
            hadiah += milik
            batas_atas += max(w for w, _ in milik)   # one pair per student, at most

    skala = batas_atas + 1
    tujuan = beban_maks * skala - sum(w * z for w, z in hadiah)
    if sebagian:
        # Bobot satu mahasiswa yang gagal dijadwalkan dibuat lebih besar daripada SELURUH
        # jangkauan sisa tujuan: `beban_maks * skala` paling besar `n * skala`, dan bonus
        # pasangan paling besar `batas_atas`. Jadi tidak ada susunan beban atau pasangan
        # yang bisa membeli satu pun sidang yang hilang.
        #
        # Ini yang membuat "sebagian" tetap berarti "sebanyak mungkin", bukan "seadanya".
        # Bobot yang sekadar besar tapi tidak dihitung akan bekerja pada data uji lalu
        # meninggalkan satu mahasiswa pada data sungguhan, dan tidak ada yang tahu.
        bobot = n * skala + batas_atas + 1
        tujuan = sum((1 - jadi[i]) * bobot for i in range(n)) + tujuan
    mdl.Minimize(tujuan)

    # Start from last time's answer when there is one.
    #
    # This model has many equally optimal schedules, and with eight parallel workers
    # CP-SAT returns whichever one it happens to find first. Measured: six runs on
    # identical input produced three different schedules. So re-solving after a single
    # objection reshuffled sittings nobody had complained about, and every lecturer whose
    # sitting moved got messaged again for no reason. The carry-over added yesterday
    # could not help, because almost nothing came out identical to compare against.
    #
    # A hint is the cheap fix. CP-SAT begins at the previous schedule, and since that
    # schedule is still feasible wherever nothing changed, it usually stays. What moves is
    # what had to move.
    #
    # Deliberately NOT solved by dropping to one worker: that is genuinely deterministic
    # but takes 117 seconds on 483 students against 11.7 with eight, and the time limit
    # is 120.
    if sebelumnya:
        posisi = {(m["nim"]): i for i, m in enumerate(mhs)}
        titik = {ts: j for j, ts in enumerate(slot)}
        for lama in sebelumnya:
            i = posisi.get(lama.get("nim"))
            j = titik.get((lama.get("tanggal"), lama.get("sesi")))
            if i is None or j is None:
                continue
            mdl.AddHint(y[i, j], 1)
            for d in (lama.get("penguji1"), lama.get("penguji2")):
                if (i, d) in e:
                    mdl.AddHint(e[i, d], 1)
            # Which of the two is Examiner 1 has to be hinted as well. Without it the
            # slot and the pair came back identical on all 60 sittings but the two labels
            # swapped on 39 of them, and a swap is a real change: the lecturer was told
            # "Peran: Penguji 1", it is written on their calendar entry, and the
            # carry-over compares the roles exactly, so all 39 would be messaged again.
            p1_lama = lama.get("penguji1")
            if (i, p1_lama) in p1:
                mdl.AddHint(p1[i, p1_lama], 1)

    slv = cp_model.CpSolver()
    slv.parameters.max_time_in_seconds = float(detik_maks)
    # Diambil dari argumen, bukan angka mati, supaya jumlah worker BISA diukur. Sebelumnya
    # baris ini menulis 8 tanpa syarat, dan sebuah pengukuran yang menambal CpSolver dari
    # luar dibatalkan di sini tanpa suara: keempat "hasil"-nya ternyata konfigurasi yang
    # sama diukur empat kali, lalu dipakai menyimpulkan bahwa 8 worker hampir tidak
    # berguna. Bawaannya tetap 8; yang berubah hanya bahwa angka itu kini bisa dilawan.
    slv.parameters.num_workers = int(worker)
    slv.parameters.random_seed = 42                             # reproducible
    t0 = _t.time()
    status = slv.Solve(mdl)
    detik = _t.time() - t0

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Hasil(ok=False, detik=detik, status=slv.StatusName(status),
                     tak_terjadwal=dibuang,
                     sebab=["Semua aturan tidak bisa dipenuhi bersamaan. "
                            "Longgarkan ketersediaan, tambah hari, atau tambah ruang."])

    # Yang tidak kebagian tempat, dicatat sebelum jadwalnya dirakit. Pada jalur ketat ini
    # selalu kosong karena `jadi[i]` dipaku 1.
    for i, m in enumerate(mhs):
        if sebagian and not slv.Value(jadi[i]):
            dibuang.setdefault(m["nim"], []).append(
                "tidak ada slot tersisa yang memenuhi seluruh aturan untuk mahasiswa ini "
                "tanpa menggeser sidang orang lain keluar")

    # Rooms are handed out here: interchangeable, so any distinct assignment per slot
    # satisfies C9 by construction.
    # Rooms are handed out per OCCUPIED slot, not per start slot, or a Capstone sitting
    # and a normal one could be given the same room in the second half of the window.
    isi_slot: dict[int, list[int]] = defaultdict(list)
    mulai_di: dict[int, int] = {}
    for i in range(n):
        for j in range(k):
            if slv.Value(y[i, j]):
                mulai_di[i] = j
                for jj in _dipakai(i, j):
                    isi_slot[jj].append(i)

    # Ruang lama dipertahankan bila masih kosong di slot itu.
    #
    # Tanpa ini ruang dibagikan urut nomor mahasiswa, jadi sidang yang tanggal, sesi, dan
    # pengujinya sama persis tetap bisa berpindah ruang hanya karena tetangganya di slot
    # itu berganti. Penyusunan ulang membandingkan ruang juga, jadi sidang seperti itu
    # dihitung BERUBAH: persetujuan dosennya hangus, ia dikirimi pesan lagi, dan yang
    # berubah cuma nomor ruang yang tidak seorang pun minta ubah.
    #
    # Diukur pada enam sidang dengan satu slot ditutup: 1 dari 6 bertahan sebelum
    # perbaikan ini.
    ruang_lama = {m["nim"]: m.get("ruang") for m in (sebelumnya or []) if m.get("ruang")}
    ruang_untuk: dict[int, str] = {}
    for jj in sorted(isi_slot):
        dipakai = {ruang_untuk[i] for i in isi_slot[jj] if i in ruang_untuk}
        # Dua lintasan: yang punya ruang lama dilayani lebih dulu, baru sisanya mengisi
        # yang tersisa. Kebalikannya membuat pendatang baru menempati ruang orang lain.
        for i in isi_slot[jj]:
            lama = ruang_lama.get(mhs[i]["nim"])
            if i not in ruang_untuk and lama in ruang and lama not in dipakai:
                ruang_untuk[i] = lama
                dipakai.add(lama)
        bebas = [r for r in ruang if r not in dipakai]
        for i in isi_slot[jj]:
            if i not in ruang_untuk:
                ruang_untuk[i] = bebas.pop(0)

    jadwal, beban = [], defaultdict(int)
    for j, murid in sorted({mulai_di[i]: None for i in mulai_di}.items()):
        murid = [i for i in mulai_di if mulai_di[i] == j]
        tgl, sesi = slot[j]
        for urut, i in enumerate(murid):
            terpilih = [d for d in calon[i] if slv.Value(e[i, d])]
            satu = next(d for d in terpilih if slv.Value(p1[i, d]))
            dua = next(d for d in terpilih if d != satu)
            jadwal.append(Jadwal(mhs[i]["nim"], tgl, sesi, ruang_untuk[i], satu, dua))
    for m in mhs:
        for d in (m.get("pemb") or []):
            beban[d] += 1
    for j in jadwal:
        beban[j.penguji1] += 1
        beban[j.penguji2] += 1

    jadwal.sort(key=lambda x: (x.tanggal, x.sesi, x.ruang))
    # `ok` tetap True walau ada yang tidak terjadwal: jadwalnya sah dan boleh dipakai.
    # Yang membedakan status "SEBAGIAN", supaya pemanggil yang cuma melihat `ok` tidak
    # bisa mengira semua orang sudah kebagian. Dan itu bukan kekhawatiran teoretis:
    # `jadwalkan()` menulis hasilnya ke basis data lalu ke sheet, dan jadwal sebagian
    # yang lolos tanpa disebut akan terbaca admin sebagai jadwal yang lengkap.
    return Hasil(ok=True, jadwal=jadwal, beban=dict(beban), detik=detik,
                 tak_terjadwal=dibuang,
                 status="SEBAGIAN" if dibuang else slv.StatusName(status))


if __name__ == "__main__":
    # Solve a synthetic case, then verify with the INDEPENDENT checker. The solver
    # claiming success is not evidence; the checker agreeing is.
    import random

    from .pemeriksa import periksa

    random.seed(1)
    kode = [f"D{i:02d}" for i in range(24)]
    jfa = ["Lektor", "Asisten Ahli", "Lektor Kepala", "Guru Besar", "NJAD", None]
    data = {
        "periode": {"tanggal": [f"2026-08-{d:02d}" for d in range(3, 8)], "sesi": [1, 2, 3, 4]},
        "ruang": [f"TULT 05{i:02d}" for i in range(1, 6)],
        "dosen": {k: {"jfa": jfa[i % len(jfa)], "tidak_bisa": []} for i, k in enumerate(kode)},
        "mahasiswa": [],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    # A few lecturers declare unavailability, so C1 is actually exercised.
    for k in kode[:6]:
        data["dosen"][k]["tidak_bisa"] = [["2026-08-03", None], ["2026-08-05", 2]]
    for i in range(60):
        pemb = random.sample(kode, 2)
        calon = random.sample([k for k in kode if k not in pemb], 5)
        data["mahasiswa"].append({"nim": f"13012200{i:02d}", "pemb": pemb,
                                  "calon_penguji": calon})

    h = selesaikan(data, detik_maks=60)
    print(f"status {h.status} dalam {h.detik:.2f} detik, {len(h.jadwal)} sidang")
    assert h.ok, h.sebab
    salah = periksa(data, h.jadwal)
    assert not salah, salah[:5]
    print(f"pemeriksa independen: 0 pelanggaran dari {len(h.jadwal)} sidang")
    if h.beban:
        print(f"beban dosen: min {min(h.beban.values())}, maks {max(h.beban.values())}, "
              f"rata {sum(h.beban.values())/len(h.beban):.1f}")

    # JADWAL SEBAGIAN. Satu mahasiswa dibuat mustahil, lalu ketiga hal ini harus benar:
    # jalur ketat tetap menolak seluruhnya, jalur sebagian menjadwalkan sisanya, dan
    # pemeriksa MANDIRI tetap tidak menemukan satu pun pelanggaran pada jadwal sebagian
    # itu. Yang ketiga yang menentukan: jadwal sebagian yang melanggar aturan jauh lebih
    # buruk daripada tidak ada jadwal, karena ia terlihat seperti hasil.
    import copy
    rusak = copy.deepcopy(data)
    rusak["mahasiswa"][0]["calon_penguji"] = rusak["mahasiswa"][0]["calon_penguji"][:1]
    korban = rusak["mahasiswa"][0]["nim"]

    ketat = selesaikan(rusak, detik_maks=60)
    assert not ketat.ok and ketat.status == "TIDAK_LAYAK", ketat.status
    assert not ketat.jadwal, "jalur ketat tidak boleh mengembalikan jadwal separuh"

    sisa = selesaikan(rusak, detik_maks=60, sebagian=True)
    assert sisa.ok, sisa.sebab
    assert sisa.status == "SEBAGIAN", sisa.status
    assert korban in sisa.tak_terjadwal, sisa.tak_terjadwal
    assert len(sisa.jadwal) == len(rusak["mahasiswa"]) - 1, len(sisa.jadwal)
    salah = periksa(rusak, sisa.jadwal, tak_terjadwal=set(sisa.tak_terjadwal))
    assert not salah, salah[:5]
    print(f"OK, jadwal sebagian: {len(sisa.jadwal)} sidang tersusun, 1 disebut sebabnya, "
          "0 pelanggaran menurut pemeriksa mandiri")

    # Dan yang tidak boleh terjadi: `sebagian` meninggalkan orang padahal semuanya muat.
    # Bobotnya dihitung supaya menjadwalkan satu orang lagi selalu mengalahkan perbaikan
    # pemerataan beban; kalau perhitungan itu salah, di sinilah ketahuannya.
    utuh = selesaikan(data, detik_maks=60, sebagian=True)
    assert utuh.ok and not utuh.tak_terjadwal, utuh.tak_terjadwal
    assert len(utuh.jadwal) == len(data["mahasiswa"]), len(utuh.jadwal)
    print("OK, jalur sebagian tetap menjadwalkan SEMUA orang saat semuanya muat")

    # A supervisor who closes the whole period must be NAMED, not left to surface as a
    # bare INFEASIBLE. This case only became reachable once the parser learned to read
    # "mohon tidak dijadwalkan karena cuti"; before that such answers were dropped and
    # the lecturer stayed wrongly available, so the schedule always found a way.
    buntu = {
        "periode": {"tanggal": ["2026-08-03", "2026-08-04"], "sesi": [1, 2]},
        "ruang": ["R1"],
        "dosen": {k: {"jfa": "Lektor", "tidak_bisa": []} for k in ("AAA", "BBB", "CCC")},
        "mahasiswa": [{"nim": "1301220001", "pemb": ["AAA"],
                       "calon_penguji": ["BBB", "CCC"]}],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    buntu["dosen"]["AAA"]["tidak_bisa"] = [["2026-08-03", None], ["2026-08-04", None]]
    keluhan = periksa_kelayakan(buntu)
    assert any("AAA" in k and "wajib hadir" in k for k in keluhan), keluhan
    print("OK, pembimbing yang menutup seluruh periode disebut namanya")

    # Irisan yang kosong. Tiap orangnya sendiri masih longgar, tapi tidak ada satu waktu
    # pun yang mereka bertiga sama-sama bisa. Ini bentuk kebuntuan yang paling sering
    # terjadi dan paling lama tidak punya penjelasan: 6 Agustus solver cuma bilang
    # "semua aturan tidak bisa dipenuhi bersamaan", lalu model mengarang sebabnya.
    iris = {
        "periode": {"tanggal": ["2026-08-24", "2026-08-25"], "sesi": [1, 2]},
        "ruang": ["R1", "R2"],
        "dosen": {k: {"jfa": "Lektor", "tidak_bisa": []}
                  for k in ("PMB", "CA1", "CA2")},
        "mahasiswa": [{"nim": "1301220010", "pemb": ["PMB"],
                       "calon_penguji": ["CA1", "CA2"]}],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli", "pemb2_wajib_hadir": False},
    }
    # Masing-masing cuma menutup satu hari, dan sisa harinya masih ada. Tapi hari yang
    # tersisa untuk pembimbing selalu hari yang salah satu pengujinya tutup.
    iris["dosen"]["PMB"]["tidak_bisa"] = [["2026-08-24", None]]
    iris["dosen"]["CA1"]["tidak_bisa"] = [["2026-08-25", None]]
    keluhan = periksa_kelayakan(iris)
    assert any("tidak ada satu pun waktu" in k and "1301220010" in k for k in keluhan), \
        keluhan
    assert any("PMB" in k and "CA1" in k and "CA2" in k for k in keluhan), \
        "orang yang terlibat harus disebut namanya, bukan cuma dikeluhkan"
    # Dan begitu satu di antaranya membuka harinya lagi, keluhannya hilang.
    iris["dosen"]["CA1"]["tidak_bisa"] = []
    assert not any("tidak ada satu pun waktu" in k for k in periksa_kelayakan(iris))
    assert selesaikan(iris, detik_maks=10).ok
    print("OK, irisan ketersediaan yang kosong disebut beserta siapa saja yang terlibat")

    # C16. Sebuah permintaan yang mustahil dipenuhi harus disebut sebabnya, bukan keluar
    # sebagai INFEASIBLE polos. Dua bentuk mustahilnya berbeda dan keduanya nyata:
    # tanggalnya di luar periode, dan pembimbingnya justru menutup tanggal itu.
    minta = {
        "periode": {"tanggal": ["2026-08-03", "2026-08-04"], "sesi": [1, 2]},
        "ruang": ["R1"],
        "dosen": {k: {"jfa": "Lektor", "tidak_bisa": []} for k in ("AAA", "BBB", "CCC")},
        "mahasiswa": [{"nim": "1301220001", "pemb": ["AAA"],
                       "calon_penguji": ["BBB", "CCC"],
                       "tanggal_wajib": ["2026-08-20"]}],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    assert any("di luar periode" in k for k in periksa_kelayakan(minta)), \
        periksa_kelayakan(minta)
    minta["mahasiswa"][0]["tanggal_wajib"] = ["2026-08-03"]
    minta["dosen"]["AAA"]["tidak_bisa"] = [["2026-08-03", None]]
    assert any("menutup seluruh tanggal itu" in k for k in periksa_kelayakan(minta)), \
        periksa_kelayakan(minta)
    print("OK, permintaan khusus yang mustahil disebut sebabnya")

    # Dan yang mungkin dipenuhi memang dipenuhi, tidak sekadar tidak mengeluh.
    minta["dosen"]["AAA"]["tidak_bisa"] = []
    minta["mahasiswa"][0]["tanggal_wajib"] = ["2026-08-04"]
    hm = selesaikan(minta, detik_maks=10)
    assert hm.ok and hm.jadwal[0].tanggal == "2026-08-04", (hm.status, hm.jadwal)
    assert not periksa(minta, hm.jadwal)
    print("OK, permintaan khusus yang bisa dipenuhi memang dipatuhi")

    # C16, sesi. Hanya sesi yang dosennya TEGAS minta yang sampai ke kunci ini, jadi yang
    # diuji di sini perilaku solvernya, bukan cara membedakan tegas dari usulan.
    minta["mahasiswa"][0]["sesi_wajib"] = 2
    hs = selesaikan(minta, detik_maks=10)
    assert hs.ok and hs.jadwal[0].sesi == 2, (hs.status, hs.jadwal)
    assert not periksa(minta, hs.jadwal)

    # Dan pemeriksa independen harus menangkapnya kalau dilanggar. Tanpa uji ini,
    # pemeriksa yang tidak tahu aturan barunya akan meloloskan jadwal yang melanggarnya,
    # dan pelanggarannya tersimpan seolah sah.
    palsu = [Jadwal(**{**hs.jadwal[0].__dict__, "sesi": 1})]
    assert any("sesi 1 padahal" in x for x in periksa(minta, palsu)), periksa(minta, palsu)

    # Sesi yang tidak ada, dan Capstone yang dipatok ke sesi genap: keduanya mustahil dan
    # harus disebut sebabnya sebelum solver jalan.
    minta["mahasiswa"][0]["sesi_wajib"] = 9
    assert any("tidak ada" in k for k in periksa_kelayakan(minta)), periksa_kelayakan(minta)
    minta["mahasiswa"][0]["sesi_wajib"] = 2
    minta["mahasiswa"][0]["dua_sesi"] = True
    assert any("sesi ganjil" in k for k in periksa_kelayakan(minta)), periksa_kelayakan(minta)
    minta["mahasiswa"][0]["dua_sesi"] = False
    minta["mahasiswa"][0]["sesi_wajib"] = None
    print("OK, permintaan sesi dipatuhi, dilanggar tertangkap, mustahil disebut sebabnya")

    # C6. Dua hal yang harus dibuktikan sekaligus, dan yang kedua lebih penting daripada
    # yang pertama: pasangan lama dipilih saat imbang, dan TIDAK dipilih begitu ia
    # merugikan keadilan beban. Aturan preferensi yang diam-diam mengalahkan aturan yang
    # nyata adalah cara paling halus menghasilkan jadwal yang buruk.
    c6 = {
        "periode": {"tanggal": ["2026-08-03", "2026-08-04"], "sesi": [1, 2]},
        "ruang": ["R1"],
        "dosen": {k: {"jfa": "Lektor", "tidak_bisa": []}
                  for k in ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF")},
        "mahasiswa": [{"nim": "1", "pemb": ["AAA"],
                       "calon_penguji": ["BBB", "CCC", "DDD"]}],
        "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    tanpa = selesaikan(c6, detik_maks=10)
    assert tanpa.ok, tanpa.sebab
    c6["pasangan"] = {"CCC|DDD": 5}
    h6 = selesaikan(c6, detik_maks=10)
    assert h6.ok and {h6.jadwal[0].penguji1, h6.jadwal[0].penguji2} == {"CCC", "DDD"}, \
        h6.jadwal
    print("OK, saat imbang C6 memilih pasangan yang pernah bersama")

    # Mahasiswa 1 hanya punya BBB dan CCC, jadi keduanya pasti terpakai. Kalau mahasiswa 2
    # ikut mengambil BBB+CCC demi riwayat, beban keduanya jadi 2 sementara DDD+EEE
    # menganggur. C7 harus menang, seberapa pun kuatnya riwayat itu.
    c6["mahasiswa"] = [{"nim": "1", "pemb": ["AAA"], "calon_penguji": ["BBB", "CCC"]},
                       {"nim": "2", "pemb": ["FFF"],
                        "calon_penguji": ["BBB", "CCC", "DDD", "EEE"]}]
    c6["pasangan"] = {"BBB|CCC": 999}
    h7 = selesaikan(c6, detik_maks=10)
    assert h7.ok, h7.sebab
    dua = next(j for j in h7.jadwal if j.nim == "2")
    assert {dua.penguji1, dua.penguji2} == {"DDD", "EEE"}, \
        f"C6 mengalahkan C7, seharusnya tidak pernah bisa: {dua}"
    assert max(h7.beban.values()) == 1, h7.beban
    print("OK, C6 tidak pernah bisa mengalahkan keadilan beban C7")

    # And it must stay quiet when the lecturer has room, or the admin learns to ignore it.
    buntu["dosen"]["AAA"]["tidak_bisa"] = [["2026-08-03", None]]
    assert not [k for k in periksa_kelayakan(buntu) if "wajib hadir" in k]
    print("OK, tidak mengeluh saat sesinya masih cukup")

    # Stability across a re-solve. The model has many equally optimal schedules and eight
    # parallel workers return whichever appears first, so identical input produced three
    # different schedules in six runs. That made every re-solve after an objection
    # reshuffle sittings nobody had complained about, and every lecturer whose sitting
    # moved was messaged again for nothing.
    ulang = {
        "periode": {"tanggal": [f"2026-08-{d:02d}" for d in range(3, 8)],
                    "sesi": [1, 2, 3, 4]},
        "ruang": [f"R{i}" for i in range(1, 6)],
        # Only ranks that can serve as Examiner 1. The fixture above deliberately mixes
        # in NJAD and unknown to exercise C3, which is right there and wrong here: this
        # test is about stability, and an infeasible instance would never reach it.
        "dosen": {k: {"jfa": "Lektor", "tidak_bisa": []} for k in kode},
        "mahasiswa": [], "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli"},
    }
    r2 = random.Random(7)
    for i in range(40):
        o = r2.sample(kode, 5)
        ulang["mahasiswa"].append({"nim": f"M{i:03d}", "pemb": o[:2],
                                   "calon_penguji": o[2:]})
    # SATU worker, dan hanya di uji ini. Yang diukur di sini justru KESTABILAN hasil
    # antar penyusunan, sementara delapan worker paralel membuat CP-SAT mengembalikan
    # jadwal mana pun yang kebetulan ketemu lebih dulu, dan itu bergantung waktu dinding,
    # bukan benih. Ujinya karena itu berayun: diukur lima kali sebelum perubahan apa pun
    # hari ini, satu dari lima sudah gagal di 18 dari 40, dan angka 18 itu bukan gejala
    # petunjuk yang rusak melainkan uji yang mengukur beban mesin.
    #
    # Satu worker deterministik, dan 40 sidang cukup cepat untuk itu. Produksi tetap
    # memakai jumlah worker dari `penjadwalan.WORKER`; yang dipaksa di sini cuma ujinya.
    h1 = selesaikan(ulang, detik_maks=60, worker=1)
    assert h1.ok
    riwayat = [{"nim": j.nim, "tanggal": j.tanggal, "sesi": j.sesi,
                "penguji1": j.penguji1, "penguji2": j.penguji2} for j in h1.jadwal]
    kunci = {j.nim: (j.tanggal, j.sesi, j.penguji1, j.penguji2) for j in h1.jadwal}

    # One lecturer closes one day, the way a real objection arrives.
    ulang["dosen"][kode[5]]["tidak_bisa"] = [["2026-08-05", None]]
    h2 = selesaikan(ulang, detik_maks=60, sebelumnya=riwayat, worker=1)
    assert h2.ok, h2.sebab
    tetap = sum(1 for j in h2.jadwal
                if kunci.get(j.nim) == (j.tanggal, j.sesi, j.penguji1, j.penguji2))
    # Without the hint this lands in the low single digits; the bar is deliberately well
    # below what we measure so a slower machine does not turn this into a flaky test.
    assert tetap >= len(h2.jadwal) * 0.7, f"cuma {tetap}/{len(h2.jadwal)} sidang bertahan"
    print(f"OK, susun ulang mempertahankan {tetap}/{len(h2.jadwal)} sidang "
          "yang tidak terdampak")
