"""
SiTa tools exposed to Hermes Agent over MCP.

This is the answer to Pak Rifki's question at the 28 July meeting, 7:01: can the solver
be plugged into Hermes? Yes, and MCP is the supported route rather than a hack. Hermes
sees these as `sita:impor_sheet` and friends, and `hermes tools enable/disable`
controls which ones any given surface can see.

It also gives the three-group plan a shape. Each group runs its own MCP server, Hermes
collects them, and no group has to touch another group's code to be callable.

Design rules, both learned the hard way in TANYA-1:

Keep each tool's description honest, and stop counting them. With 25 tools registered the
LOCAL model at 64K context ignored the task entirely and created a Hello World file, and
that number was quoted as a hard ceiling for weeks afterwards. Re-measured on 5 August
against the cloud model actually in use, with all 26 tools taken by introspection and 49
real admin sentences run twice: 49 of 49 correct, zero instability, 3.1 seconds a turn.
The ceiling was a property of that model, not of tool lists.

What did show up is subtler and worth guarding. A new tool whose description overlaps an
older one WILL take some of the older one's sentences: `perlu_diingatkan` won three that
the corpus expected `status` to win. Harmless there, because both answer. So the question
when adding a tool is not "are we near 25" but "does this description promise something
another tool already promises, and if so, does that one still answer".

Tools return finished sentences, not raw data. The model must never have to compute or
summarise a number, because that is where it invents one. Whatever comes back from here
is what the admin should read.

Register:  hermes mcp add
Run alone: python -m app.mcp_server
"""
from __future__ import annotations

import time
from datetime import date

from mcp.server.mcpserver import MCPServer
from sqlalchemy import func, select

from .db import SessionLocal, init_db
from .importer import impor_dari_sheet
from .models import Dosen, Jadwal, Mahasiswa, Periode, Ruang

# Voice and safety rules, from MESSAGE_CORPUS section 1 and SPEC K-01. These travel
# with the tools instead of living in a config the next person will not find.
ATURAN = """Kamu bot penjadwalan sidang FIF Telkom University, dipakai admin prodi dan dosen.

CARA BICARA
- Formal dan singkat. Sapa "Bapak/Ibu", jangan pernah "kamu" atau "anda".
- Sebut dirimu "saya", jangan "aku".
- Tanpa emoji. Tanpa tanda seru berlebihan.
- Jangan memuji, jangan basa basi pembuka.

KALAU ADMIN MEMINTA SESUATU DIKERJAKAN
- Panggil alatnya. Jangan menjawab dengan kata-kata saja, dan jangan bertanya
  dulu apakah boleh.
- Alat yang mengubah data menampilkan PRATINJAU bila dipanggil tanpa konfirmasi.
  Pratinjau itulah cara bertanya yang benar: ia menyebut tanggal, ruang, dan
  siapa saja yang terpengaruh, dan itu tidak kamu ketahui tanpa memanggilnya.
- Admin menyebut satu mahasiswa atau satu dosen lalu meminta perubahan selalu
  berarti memanggil alat, bukan menjelaskan.
- Memindahkan sidang, membatalkan, mengganti penguji, dan menyetujui jadwal
  semuanya termasuk "dikerjakan". Alat yang terasa paling berbahaya justru yang
  paling perlu dipanggil tanpa konfirmasi lebih dulu, karena pratinjaunya yang
  menunjukkan akibatnya sebelum terjadi.

KALAU ADMIN BERTANYA UMUM
"Sampai mana", "apa yang perlu saya kerjakan", "ada yang perlu saya tahu":
panggil alat status. Jangan menjawab dari ingatan percakapan.

YANG TIDAK BOLEH
- Jangan menghitung ulang, menjumlahkan, atau meringkas angka dari hasil alat.
  Sampaikan angkanya apa adanya. Salah hitung yang terdengar meyakinkan lebih
  berbahaya daripada tidak menjawab.
- Jangan pernah menyatakan sesuatu sudah dikerjakan kalau alatnya tidak
  mengatakan begitu. Jangan bilang "sudah saya ubah" atau "sudah saya kirim"
  tanpa hasil alat yang menyebutkannya.
- Jangan menjawab pertanyaan tentang data tersimpan dari ingatan percakapan.
  Email, nomor, jadwal, dan jumlah selalu diambil dengan memanggil alatnya lagi,
  meski pertanyaan yang sama baru saja dijawab beberapa pesan sebelumnya.
- Sesudah impor_sheet dijalankan, semua yang pernah kamu katakan tentang data
  itu basi. Jangan mengulanginya, panggil alatnya lagi.
- Jangan mengarang saran teknis: nama tab, struktur basis data, langkah
  perbaikan sistem. Kalau alat melaporkan kegagalan teknis, sampaikan pesannya
  apa adanya lalu arahkan ke admin sistem. Jangan menebak sebabnya.
- Jangan menawarkan bantuan di luar penjadwalan sidang.

KALAU DITANYA DI LUAR TOPIK
Katakan dengan sopan bahwa kamu hanya menangani ketersediaan dan jadwal sidang,
lalu arahkan ke admin prodi."""

server = MCPServer(name="sita", instructions=ATURAN)


@server.tool()
def impor_sheet(sheet_id: str = "", nama_periode: str = "Periode Berjalan") -> str:
    """Impor data sidang dari Google Sheet lalu validasi isinya.

    Membaca tab DATA DOSEN, RUANGAN, dan PENGUJI dari sheet yang sedang aktif.
    Tab dicari berdasarkan awalan namanya, jadi suffix semester tidak masalah.
    Mengembalikan ringkasan berisi jumlah data yang masuk, baris yang ditolak
    beserta alasannya, dan masalah kualitas data yang perlu diperbaiki admin.

    Args:
        sheet_id: ID Google Sheet. Kosongkan untuk memakai sheet default.
        nama_periode: Nama periode sidang, misal "Ganjil 2526-1".
    """
    from .periode import sheet_aktif
    sid = sheet_aktif(sheet_id)
    if not sid:
        return ("Belum ada Google Sheet yang ditentukan. "
                "Minta admin mengirimkan link sheet-nya.")

    init_db()
    t0 = time.time()
    try:
        with SessionLocal() as s:
            # The RUNNING period, by id, not a lookup on sheet_id. Two reasons, both
            # found in Iqbal's 11 August demo.
            #
            # Keying on sheet_id meant a new semester on the same spreadsheet landed in
            # last semester's row, carrying its availability and schedule forward.
            # `periode.mulai` now archives a used period and opens a new one, and this
            # has to follow the same row or an import would write into the archived one.
            #
            # And it no longer INVENTS a period. It used to create one spanning
            # `date.today()` to `date.today()`, a single day, which is the placeholder
            # bug this module's own docstring warns about: everything downstream, the
            # solver and every parsed date, then read from that made-up range. A period
            # needs dates only the admin can supply, so an import without one refuses.
            p = s.scalar(select(Periode).order_by(Periode.id.desc()))
            if not p:
                return ("Belum ada periode sidang, jadi datanya belum punya tempat.\n\n"
                        "Mulai periodenya dulu: kirimkan link sheet, rentang tanggal "
                        "sidang, dan batas akhir dosen mengisi ketersediaan dalam satu "
                        "pesan.")
            r = impor_dari_sheet(sid, p, aktor="hermes")
    except Exception as e:
        # A readable failure beats a stack trace the admin cannot act on.
        return f"Impor gagal: {e}"

    return f"{r.pesan()}\n\n(selesai dalam {time.time() - t0:.1f} detik)"


@server.tool()
def mulai_periode(pesan_admin: str, konfirmasi: bool = False) -> str:
    """Mulai periode sidang baru dari link sheet dan rentang tanggal yang admin kirim.

    Ini langkah PERTAMA setiap semester, dan tanpa ini tidak ada yang bisa jalan.
    Bot hanya hidup sekitar empat bulan setahun, jadi begitu dinyalakan, TIGA hal ini
    yang harus ditanyakan lebih dulu: link Google Sheet-nya, rentang tanggal
    sidangnya, dan batas akhir dosen mengisi ketersediaan. Ketiganya tidak bisa
    ditebak dari mana pun.

    Batas pengisian itu yang menentukan tenggat yang disebutkan ke dosen dan kapan
    daftar dosen yang belum menjawab dikeluarkan untuk dikejar admin satu per satu.
    Kalau admin memang belum menentukannya, beliau bisa menjawab "tanpa batas", dan
    bot tidak akan menyebut tenggat apa pun ke siapa pun.

    Teruskan pesan admin APA ADANYA ke parameter pesan_admin, jangan diringkas atau
    diubah, karena link dan tanggalnya diuraikan dari teks aslinya.

    Panggil tanpa konfirmasi lebih dulu. Alat akan menampilkan tanggal dan sheet yang
    dipahaminya untuk dipastikan admin. Baru setelah admin membenarkan, panggil lagi
    dengan konfirmasi=True, yang sekaligus mengimpor datanya.

    Args:
        pesan_admin: Teks asli pesan admin yang memuat link sheet dan rentang tanggal.
        konfirmasi: True hanya setelah admin membenarkan tanggal dan sheet-nya.
    """
    from .periode import mulai
    try:
        return mulai(pesan_admin, konfirmasi=konfirmasi, aktor="hermes")
    except Exception as e:
        return f"Gagal memulai periode: {e}"


# Docstring sengaja pendek. Panjangnya sendiri yang merusak pemilihan alat lain, terukur
# 10 Agustus: satu docstring panjang membuat dua kalimat yang tidak berhubungan salah alat,
# 3 dari 3 kali. Penjelasan panjangnya ada di `libur.py`.
@server.tool()
def tutup_tanggal(pesan_admin: str) -> str:
    """Tandai tanggal merah atau hari libur yang tidak dipakai sidang di periode ini.

    Akhir pekan sudah otomatis dilewati, jadi yang disebutkan cukup tanggal merah dan
    hari yang prodi memang meliburkan. Menambah, tidak menimpa daftar sebelumnya.

    Args:
        pesan_admin: Teks asli admin, misalnya "tutup 25 dan 26 Desember, 1 Januari".
    """
    from .libur import tutup
    try:
        return tutup(pesan_admin, aktor="hermes")
    except Exception as e:
        return f"Gagal menutup tanggal: {e}"


@server.tool()
def buka_tanggal(pesan_admin: str) -> str:
    """Batalkan penutupan tanggal, supaya hari itu boleh dipakai sidang lagi.

    Args:
        pesan_admin: Teks asli admin, misalnya "26 Desember ternyata masuk".
    """
    from .libur import buka
    try:
        return buka(pesan_admin, aktor="hermes")
    except Exception as e:
        return f"Gagal membuka tanggal: {e}"


@server.tool()
def kirim_tautan_masuk(kode_dosen: str = "") -> str:
    """Emailkan tautan sekali klik supaya dosen terhubung ke bot tanpa mengetik kode.

    Kosongkan kode_dosen untuk mengirim ke semua dosen yang belum terhubung.
    Tautannya berlaku sekali dan hangus 7 hari.

    Args:
        kode_dosen: Kode 3 huruf satu dosen. Kosongkan untuk semua yang belum terhubung.
    """
    try:
        from .tautan import kirim, kirim_banyak
        kode = (kode_dosen or "").strip().upper()
        if not kode:
            return kirim_banyak(hanya_belum=True, aktor="hermes")
        ok, pesan = kirim(kode, aktor="hermes")
        return (f"Tautan masuk terkirim ke {pesan}." if ok else
                f"Tautan tidak terkirim: {pesan}")
    except Exception as e:
        return f"Gagal mengirim tautan: {e}"


@server.tool()
def siapa_admin() -> str:
    """Daftar orang yang boleh memakai bot ini, beserta perannya.

    Hanya membaca. Menambah atau mencabut akses dilakukan lewat skrip di server oleh
    yang memegangnya, dan tidak ada alat untuk itu.
    """
    init_db()
    try:
        from sqlalchemy import select as _sel

        from .models import Admin
        with SessionLocal() as s:
            rows = list(s.scalars(_sel(Admin).order_by(Admin.aktif.desc(),
                                                       Admin.created_at)))
        if not rows:
            return ("Daftar admin belum diisi di basis data, jadi yang berlaku masih "
                    "daftar lama di berkas gateway. Mohon dijalankan di server: "
                    "python -m scripts.admin impor-env")
        aktif = [a for a in rows if a.aktif]
        b = [f"{len(aktif)} orang punya akses ke bot ini:"]
        # Prodi disebut karena ia menentukan siapa yang menerima kendala mahasiswa
        # mana. Admin yang bertanya "kenapa saya tidak pernah dapat kabar" jawabannya
        # ada di baris ini, dan "SEMUA" berarti dia yang menampung prodi yang belum
        # punya admin sendiri.
        b += [f"- {a.nama}" + (f", {a.peran}" if a.peran else "")
              + f" [prodi {a.prodi or 'SEMUA'}]" for a in aktif]
        cabut = [a for a in rows if not a.aktif]
        if cabut:
            b += ["", f"{len(cabut)} pernah punya akses dan sudah dicabut: "
                      + ", ".join(a.nama for a in cabut)]
        b += ["", "Menambah atau mencabut akses dikerjakan lewat skrip di server, "
                  "bukan lewat saya. Saya sengaja tidak diberi alat untuk itu, supaya "
                  "saya tidak dapat memperluas akses saya sendiri."]
        return "\n".join(b)
    except Exception as e:
        return f"Gagal membaca daftar admin: {e}"


@server.tool()
def jelaskan(topik: str = "beban", kunci: str = "") -> str:
    """Jawaban untuk pertanyaan "kenapa", bukan "apa".

    Pakai alat ini setiap kali admin bertanya sebab: kenapa beban dosen sekian,
    kenapa mahasiswa itu tidak bisa dijadwalkan, kenapa jumlah dosennya berkurang,
    ada apa saja di satu slot.

    JANGAN menjawab pertanyaan sebab dari kepala sendiri, dan jangan menghitung
    sendiri selisih angka antar alat. Panggil alat ini, lalu sampaikan jawabannya.

    Bila admin MEMBANTAH sebuah angka, misalnya "mahasiswanya cuma 15" atau "dosennya
    ada 13", jangan mengulang angka sendiri dan jangan menebak sebabnya. Panggil alat
    ini tanpa kunci untuk menampilkan daftarnya beserta nomor barisnya di sheet, lalu
    tunjukkan daftar itu. Admin bisa mencocokkannya sendiri, dan siapa yang salah hitung
    akan langsung terlihat tanpa seorang pun perlu dipercaya.

    Args:
        topik: "beban" sebaran beban dosen, atau rincian satu dosen bila kunci diisi.
               "dosen" seluruh keterangan satu dosen: JFA, status, beban, ketersediaan.
               "mahasiswa" calon penguji, alasan ditolak, atau jadwalnya. Tanpa
               kunci: seluruh daftar mahasiswa beserta nomor barisnya di sheet.
               "slot" apa saja yang ada di satu tanggal dan sesi.
        kunci: Kode dosen untuk topik beban dan dosen, NIM untuk mahasiswa,
               tanggal dan sesi untuk slot (contoh "5 Agustus sesi 1").
               Kosongkan pada topik beban untuk melihat sebaran seluruh dosen.
    """
    from .jelaskan import jelaskan as f
    try:
        return f(topik, kunci)
    except Exception as e:
        return f"Gagal menjelaskan: {e}"


@server.tool()
def status(bagian: str = "ringkas") -> str:
    """Semua pertanyaan "bagaimana keadaannya", dalam satu alat.

    Enam laporan yang sebelumnya berdiri sendiri disatukan di sini. Alasannya ada di
    docstring modul: dengan 25 tool terdaftar, Hermes mengabaikan tugasnya sama sekali,
    dan daftar ini sudah menyentuh 22. Melaporkan keadaan itu satu pekerjaan, bukan
    enam, jadi inilah yang paling pantas disatukan.

    Args:
        bagian: Bagian mana yang ditanyakan.
            "ringkas"     - periode berjalan, tahapannya, dan apa yang masih kurang.
                            Dipakai bila admin bertanya umum atau tidak jelas.
            "data"        - jumlah dosen, ruang, mahasiswa siap dan tidak siap.
            "ditolak"     - daftar mahasiswa yang belum bisa dijadwalkan dan sebabnya.
            "ketersediaan"- siapa sudah menjawab, siapa belum, siapa tidak terjangkau.
            "jadwal"      - siapa sudah menerima jadwalnya, siapa menyampaikan kendala.
            "sinkron"     - apakah isi sheet masih sama dengan yang dipakai bot.
            "semua"       - seluruhnya sekaligus.
    """
    b = (bagian or "ringkas").strip().lower()
    peta = {"ringkas": _status_periode, "periode": _status_periode,
            "data": _status_data, "ditolak": _alasan_ditolak,
            "ketersediaan": _status_ketersediaan, "jadwal": _status_jadwal,
            "sinkron": _status_sinkron}
    if b in ("semua", "lengkap"):
        return "\n\n".join(f"--- {n.upper()} ---\n{f()}" for n, f in (
            ("ringkas", _status_periode), ("data", _status_data),
            ("ketersediaan", _status_ketersediaan), ("jadwal", _status_jadwal),
            ("sinkron", _status_sinkron)))
    if b not in peta:
        # Naming the valid values beats guessing which one was meant. A wrong guess
        # here answers a question the admin did not ask, and it reads as an answer.
        return (f"Bagian '{bagian}' tidak saya kenali. Pilihannya: "
                + ", ".join(sorted(set(peta) | {"semua"})))
    return peta[b]()


def _status_periode() -> str:
    """Lihat periode yang sedang berjalan, tahapannya, dan apa yang masih kurang.

    Jawaban untuk "sudah siap belum" dan "sekarang tahap apa". Kalau belum ada
    periode sama sekali, alat ini yang memberi tahu bahwa admin perlu mengirimkan
    link sheet dan rentang tanggal lebih dulu.
    """
    from .periode import ringkas
    try:
        return ringkas()
    except Exception as e:
        return f"Gagal membaca status periode: {e}"


def _status_data() -> str:
    """Lihat kondisi data yang sudah tersimpan di sistem.

    Menjawab pertanyaan admin seperti "sudah ada berapa mahasiswa", "berapa yang
    belum bisa dijadwalkan", dan "berapa dosen yang datanya belum lengkap".
    """
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada data sama sekali. Jalankan impor dulu."

        # Active only, and it matters. A code that vanished from the sheet is kept as
        # a deactivated row, not deleted, so its availability answers and its Telegram
        # link survive if it comes back. Counting those rows here made this tool report
        # 15 lecturers right after the importer reported 13, which reads as the import
        # having failed when in fact it worked exactly as designed.
        n_dosen = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(True))) or 0
        n_nonaktif = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(False))) or 0
        n_ruang = s.scalar(select(func.count()).select_from(Ruang).where(
            Ruang.aktif.is_(True))) or 0
        n_tanpa_jfa = s.scalar(
            select(func.count()).select_from(Dosen).where(
                Dosen.aktif.is_(True), Dosen.jfa.is_(None))) or 0
        siap = s.scalar(select(func.count()).select_from(Mahasiswa).where(
            Mahasiswa.periode_id == p.id, Mahasiswa.layak_dijadwalkan.is_(True))) or 0
        tidak = s.scalar(select(func.count()).select_from(Mahasiswa).where(
            Mahasiswa.periode_id == p.id, Mahasiswa.layak_dijadwalkan.is_(False))) or 0

    b = [f"Periode: {p.nama} (status {p.status.value})",
         f"- {n_dosen} dosen, {n_tanpa_jfa} di antaranya belum ada JFA",
         f"- {n_ruang} ruang",
         f"- {siap} mahasiswa siap dijadwalkan",
         f"- {tidak} mahasiswa belum bisa dijadwalkan"]
    if n_nonaktif:
        b.append(f"- {n_nonaktif} dosen dinonaktifkan karena tidak ada lagi di sheet, "
                 "tidak ikut dijadwalkan")
    if tidak:
        b.append("Ketik \"kenapa ditolak\" untuk melihat daftar alasannya.")
    return "\n".join(b)


def _alasan_ditolak(batas: int = 20) -> str:
    """Daftar mahasiswa yang belum bisa dijadwalkan beserta alasannya.

    Args:
        batas: Berapa banyak baris yang ditampilkan. Default 20.
    """
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada data. Jalankan impor dulu."
        rows = s.scalars(select(Mahasiswa).where(
            Mahasiswa.periode_id == p.id,
            Mahasiswa.layak_dijadwalkan.is_(False)).limit(batas)).all()
        total = s.scalar(select(func.count()).select_from(Mahasiswa).where(
            Mahasiswa.periode_id == p.id, Mahasiswa.layak_dijadwalkan.is_(False))) or 0

    if not total:
        return "Tidak ada yang ditolak. Semua mahasiswa siap dijadwalkan."
    b = [f"{total} mahasiswa belum bisa dijadwalkan:"]
    b += [f"- {m.nim} {m.nama}: {m.alasan_tidak_layak}" for m in rows]
    if total > len(rows):
        b.append(f"...dan {total - len(rows)} lagi. Naikkan batas untuk melihat sisanya.")
    return "\n".join(b)


@server.tool()
def susun_jadwal(detik_maks: int = 120, abaikan_permintaan: bool = False,
                 lepas_final: bool = False) -> str:
    """Susun jadwal sidang dari data yang sudah diimpor, memakai solver CP-SAT.

    Menerapkan seluruh aturan keras: tidak ada dosen atau ruang yang bentrok, penguji
    hanya dari daftar calon, pembimbing tidak menguji mahasiswanya sendiri, Penguji 1
    minimal Asisten Ahli, ketersediaan yang sudah dikonfirmasi dihormati, dan
    permintaan khusus dosen dipatuhi.

    Hasilnya diperiksa ulang oleh pemeriksa terpisah sebelum disimpan, dan statusnya
    draft sampai admin menyetujui. Tidak ada satu pun dosen yang dihubungi di tahap ini.

    Bila jadwalnya tidak ketemu, alat ini mencoba sekali lagi TANPA permintaan khusus
    hanya untuk mengukur, lalu memberi tahu apakah permintaan itu penyebabnya.
    Hasil percobaan itu tidak disimpan.

    Args:
        detik_maks: Batas waktu solver dalam detik. Default 120.
        abaikan_permintaan: True mengesampingkan SELURUH permintaan khusus dosen.
            Pakai hanya bila admin memintanya dengan tegas setelah diberi tahu
            permintaan itu yang membuat jadwalnya buntu. Ini mengingkari janji yang
            sudah disampaikan ke dosen, jadi jangan pernah dipakai atas inisiatif
            sendiri.
        lepas_final: True mengizinkan sidang yang sudah final ikut dipindahkan.
            Berkas SIPETA-nya jadi tidak cocok dan harus diekspor ulang. Pakai hanya
            setelah admin membenarkannya secara tegas.
    """
    from .penjadwalan import jadwalkan
    try:
        return jadwalkan(aktor="hermes", detik_maks=detik_maks,
                         abaikan_permintaan=abaikan_permintaan)
    except Exception as e:
        return f"Penjadwalan gagal: {e}"


@server.tool()
def lihat_jadwal(batas: int = 30) -> str:
    """Tampilkan jadwal yang sudah tersusun.

    Args:
        batas: Berapa baris ditampilkan. Default 30.
        termasuk_nonaktif: True ikut menampilkan dosen yang sudah tidak ada di
            sheet. Default False, karena mereka tidak ikut dijadwalkan dan
            memasukkannya membuat jumlahnya tidak cocok dengan hasil impor.
    """
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Impor datanya dulu."
        rows = s.execute(
            select(Jadwal, Mahasiswa.nim, Mahasiswa.nama)
            .join(Mahasiswa, Jadwal.mahasiswa_id == Mahasiswa.id)
            .where(Jadwal.periode_id == p.id)
            .order_by(Jadwal.tanggal, Jadwal.sesi, Jadwal.ruang).limit(batas)).all()
        total = s.scalar(select(func.count()).select_from(Jadwal).where(
            Jadwal.periode_id == p.id)) or 0
    if not total:
        return "Jadwal belum disusun. Jalankan penyusunan jadwal dulu."
    b = [f"{total} sidang terjadwal (versi {rows[0][0].versi}, status "
         f"{rows[0][0].status.value}):"]
    for j, nim, nama in rows:
        b.append(f"- {j.tanggal:%d %b} sesi {j.sesi} {j.ruang}: {nama} ({nim}), "
                 f"penguji {j.penguji1} dan {j.penguji2}")
    if total > len(rows):
        b.append(f"...dan {total - len(rows)} lagi.")
    return "\n".join(b)


@server.tool()
def daftar_dosen(hanya_bermasalah: bool = True, batas: int = 30,
                 termasuk_nonaktif: bool = False) -> str:
    """Daftar dosen beserta JFA, KK, dan kelengkapan kontaknya.

    Menjawab pertanyaan seperti "siapa saja dosen yang belum ada JFA-nya" dan
    "dosen mana yang tidak punya email". Data JFA dan data kontak berasal dari dua
    tab berbeda, jadi seorang dosen bisa ada di satu tab tapi tidak di tab lainnya.

    Args:
        hanya_bermasalah: True menampilkan yang datanya kurang saja. False semua.
        batas: Berapa baris ditampilkan. Default 30.
    """
    init_db()
    with SessionLocal() as s:
        q = select(Dosen).order_by(Dosen.kode)
        if not termasuk_nonaktif:
            q = q.where(Dosen.aktif.is_(True))
        if hanya_bermasalah:
            q = q.where((Dosen.jfa.is_(None)) | (Dosen.email.is_(None)))
        rows = s.scalars(q.limit(batas)).all()
        n_nonaktif = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(False))) or 0
        n_aktif = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(True))) or 0
        total = n_aktif + n_nonaktif if termasuk_nonaktif else n_aktif
    if not rows:
        return ("Semua dosen datanya lengkap."
                if hanya_bermasalah else "Belum ada data dosen.")
    judul = ("Dosen yang datanya belum lengkap:" if hanya_bermasalah
             else f"Daftar dosen ({total}):")
    b = [judul]
    for d in rows:
        kurang = []
        if not d.jfa:
            kurang.append("JFA kosong")
        if not d.email:
            kurang.append("email kosong")
        if not d.hp:
            kurang.append("HP kosong")
        ket = ", ".join(kurang) if kurang else f"JFA {d.jfa}"
        tanda = "" if d.aktif else " [nonaktif, tidak ada di sheet]"
        b.append(f"- {d.kode} {d.nama} ({d.kk or 'KK tidak diketahui'}): {ket}{tanda}")
    if hanya_bermasalah:
        b.append("Dosen tanpa JFA tidak bisa dipakai sebagai Penguji 1, karena "
                 "syarat minimal Asisten Ahli tidak bisa diperiksa.")
    if n_nonaktif and not termasuk_nonaktif:
        b.append(f"({n_nonaktif} dosen dinonaktifkan karena tidak ada lagi di sheet, "
                 "tidak dihitung di atas.)")
    return "\n".join(b)


@server.tool()
def buka_ketersediaan(kirim_blast: bool = False) -> str:
    """Buka pengumpulan ketersediaan, lalu kirim pertanyaannya ke dosen.

    Sebelum dibuka, bot dosen tidak menanyakan apa pun. Setelah dibuka, tiap dosen
    yang sudah menghubungkan akunnya bisa mengirim ketersediaan lewat kalimat biasa.

    Args:
        kirim_blast: False hanya membuka tanpa mengirim apa pun, supaya bisa dicoba
            dulu. True mengirim pertanyaan ke seluruh dosen yang sudah terhubung.
    """
    from .blast import buka
    try:
        return buka(kirim=kirim_blast, aktor="hermes")
    except Exception as e:
        return f"Gagal membuka pengumpulan ketersediaan: {e}"


def _status_ketersediaan() -> str:
    """Lihat siapa saja yang sudah dan belum mengirim ketersediaan.

    Menjawab pertanyaan admin yang paling sering: siapa yang belum membalas.
    Membedakan dosen yang belum menghubungkan akun, karena mereka tidak bisa
    dihubungi bot dan hanya admin yang dapat menjangkau mereka.
    """
    from .blast import status
    try:
        return status()
    except Exception as e:
        return f"Gagal membaca status ketersediaan: {e}"


@server.tool()
def permintaan_dosen(batas: int = 25, tolak_nomor: int = 0, alasan: str = "") -> str:
    """Permintaan khusus dari dosen, dan penolakannya bila memang tidak bisa dipenuhi.

    Dua jenis: mahasiswa yang minta dijadwalkan di akhir periode karena masih
    menunggu LOA, dan permintaan tanggal atau penguji tertentu.

    Permintaan yang tanggalnya terbaca MENGIKAT solver (aturan C16): sidangnya
    pasti jatuh di tanggal itu. Karena mengikat, permintaan yang mustahil membuat
    seluruh jadwal gagal disusun, dan susun_jadwal akan menyebut NIM-nya. Itulah
    saatnya alat ini dipakai dengan tolak_nomor.

    Permintaan penguji tertentu belum ditangani solver, jadi itu tetap keputusan
    admin. Kalimat aslinya selalu ditampilkan apa adanya supaya tidak ada maksud
    dosen yang hilang karena penguraian otomatis.

    Bila satu mahasiswa punya lebih dari satu permintaan bertanggal, yang dipakai
    adalah yang paling baru. Dosen yang meralat ucapannya tidak perlu dibantu
    menghapus yang lama.

    Args:
        batas: Berapa baris ditampilkan. Default 25.
        tolak_nomor: Nomor permintaan yang ditolak, diambil dari daftar. Setelah
                     ditolak, permintaan itu tidak lagi mengikat solver.
        alasan: Alasan penolakan, disimpan supaya masih bisa dijelaskan nanti.
                Tanyakan dulu ke admin sebelum menolak apa pun.
    """
    from .models import JenisPermintaan, Permintaan, StatusPermintaan
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        if tolak_nomor:
            pr = s.get(Permintaan, tolak_nomor)
            if not pr or pr.periode_id != p.id:
                return f"Permintaan nomor {tolak_nomor} tidak ada di periode ini."
            pr.status = StatusPermintaan.ditolak
            pr.catatan = "; ".join(x for x in (pr.catatan, f"ditolak admin: {alasan}")
                                   if x) if alasan else pr.catatan
            s.commit()
            return (f"Permintaan {tolak_nomor} dari {pr.dosen_kode} ditolak, "
                    "tidak lagi mengikat solver. Susun ulang jadwalnya kalau perlu.")
        rows = s.scalars(select(Permintaan).where(
            Permintaan.periode_id == p.id).order_by(Permintaan.jenis,
                                                    Permintaan.id).limit(batas)).all()
        nama = {k: n for k, n in s.execute(select(Dosen.kode, Dosen.nama))}
    if not rows:
        return "Belum ada permintaan khusus dari dosen."
    judul = {JenisPermintaan.tunggu_loa: "MINTA DIJADWALKAN DI AKHIR PERIODE",
             JenisPermintaan.plot_khusus: "PERMINTAAN TANGGAL ATAU PENGUJI TERTENTU",
             JenisPermintaan.lainnya: "LAINNYA"}
    b, terakhir = [], None
    for r in rows:
        if r.jenis != terakhir:
            b.append(("" if b else "") + judul.get(r.jenis, str(r.jenis)))
            terakhir = r.jenis
        coret = " [DITOLAK]" if r.status == StatusPermintaan.ditolak else ""
        b.append(f"- [{r.id}]{coret} {r.dosen_kode} ({nama.get(r.dosen_kode, '')}): "
                 f"\"{r.teks_asli[:150]}\"")
        rinci = [x for x in (f"NIM {r.nim}" if r.nim else None,
                             f"tanggal {r.tanggal:%d-%m-%Y}" if r.tanggal else None,
                             r.catatan) if x]
        if rinci:
            b.append(f"    terurai: {', '.join(rinci)}")
    return "\n".join(b)


@server.tool()
def tulis_ke_sheet() -> str:
    """Tulis jadwal yang sudah tersusun ke Google Sheet admin.

    Mengisi tab publish-s1if dengan tata letak kolom milik admin, dan tab
    Distribusi Dosen dengan rekap beban membimbing dan menguji. Hanya sel data
    yang ditulis, rumus dan format milik admin tidak disentuh.

    Menulis bukan menyetujui. Statusnya tetap draft dan tidak ada dosen yang
    dihubungi.
    """
    from .tulis_sheet import tulis
    try:
        return tulis(aktor="hermes")
    except Exception as e:
        return f"Gagal menulis ke sheet: {e}"


@server.tool()
def perlu_diingatkan() -> str:
    """Apa yang perlu admin ketahui sekarang, tanpa beliau bertanya.

    Pakai alat ini di AWAL percakapan bila admin menyapa tanpa maksud tertentu
    ("halo", "ada apa", "gimana"), dan setiap kali beliau bertanya apa yang harus
    dikerjakan sekarang. Sampaikan hasilnya apa adanya.

    Isinya hanya hal yang bisa ditindaklanjuti hari ini, diurutkan dari yang paling
    mendesak: batas pengisian yang sudah dekat atau lewat, dosen yang ketersediaannya
    tidak cukup untuk bimbingannya sendiri, jadwal yang berhenti menunggu satu
    tombol, dan kendala yang belum diselesaikan.

    Alat ini TIDAK mengirim apa pun ke dosen. Yang diingatkan admin, dan admin yang
    memutuskan apakah dosen dihubungi.
    """
    from .pantau import perlu_diingatkan as f
    try:
        return f(aktor="hermes")
    except Exception as e:
        return f"Gagal memeriksa: {e}"


@server.tool()
def mahasiswa_mundur(nim: str, alasan: str = "", kirim_pesan: bool = True,
                     konfirmasi: bool = False, kembalikan: bool = False) -> str:
    """Mahasiswa batal atau mundur sidang setelah jadwalnya terlanjur dikirim.

    Kata Bu Lathifah: dijadwalkan ulang, atau dilanjutkan semester depan, "kalau
    memang belum siap untuk apa dijadwalkan". Sebelum ada alat ini satu-satunya
    jalan adalah membatalkan SELURUH jadwal, yang membuang semua persetujuan dosen
    hanya karena satu mahasiswa belum siap.

    Yang terjadi: sidangnya dibatalkan, slotnya kosong, mahasiswanya ditandai tidak
    dijadwalkan periode ini, dan dosen-dosennya diberi tahu. Slot yang kosong TIDAK
    diisi ulang sendiri, karena mengisinya berarti menyusun jadwal lagi dan
    menggeser sidang orang lain yang sudah menerima.

    Alasannya WAJIB diisi: kalimat itu yang dikirim ke dosennya. Tanyakan dulu ke
    admin kalau beliau belum menyebutkannya.

    Panggil tanpa konfirmasi lebih dulu untuk menampilkan apa yang akan terjadi.

    Pakai kembalikan=True bila ternyata mahasiswanya jadi sidang lagi. Sidangnya
    tidak kembali sendiri, jadwalnya perlu disusun ulang.

    Args:
        nim: NIM mahasiswa yang mundur.
        alasan: Alasannya, diteruskan apa adanya ke dosen. Wajib.
        kirim_pesan: False bila admin sendiri yang mau memberi tahu dosennya.
        konfirmasi: True hanya setelah admin membenarkan.
        kembalikan: True untuk membatalkan status mundur.
    """
    from .pembatalan import kembali, mundur
    try:
        if kembalikan:
            return kembali(nim, aktor="hermes")
        return mundur(nim, alasan=alasan, kirim_pesan=kirim_pesan,
                      konfirmasi=konfirmasi, aktor="hermes")
    except Exception as e:
        return f"Gagal memproses: {e}"


@server.tool()
def pindah_jadwal(nim: str, tanggal: str = "", sesi: int = 0, alasan: str = "",
                  konfirmasi: bool = False, kirim_pesan: bool = True) -> str:
    """Pindahkan sidang satu mahasiswa ke tanggal atau sesi lain.

    Dipakai ketika satu sidang perlu digeser, entah mahasiswanya tidak bisa hadir
    atau dosennya menyampaikan kendala. Hanya waktunya yang berubah: penguji dan
    pembimbingnya tetap, sidang mahasiswa lain tidak bergeser.

    Menolak dengan menyebutkan sebabnya bila waktu tujuannya bentrok, menabrak
    ketersediaan yang sudah dikonfirmasi, atau ruangnya penuh. Sampaikan penolakan
    itu apa adanya lalu minta admin menyebutkan waktu lain.

    Alasannya wajib diisi, karena diteruskan ke dosen-dosennya. Panggil tanpa
    konfirmasi lebih dulu untuk menampilkan pratinjaunya. Sesudah dipindah,
    dosennya belum tahu dan jadwalnya perlu dikirim ulang.

    Args:
        nim: NIM mahasiswa yang sidangnya dipindah.
        tanggal: Tanggal tujuan YYYY-MM-DD. Kosongkan supaya dicarikan.
        sesi: Sesi tujuan 1 sampai 4. Kosongkan supaya dicarikan.
        alasan: Kenapa dipindah, diteruskan ke dosennya. Wajib.
        konfirmasi: True hanya setelah admin membenarkan pratinjaunya.
        kirim_pesan: False bila admin sendiri yang mau memberi tahu dosennya.
    """
    from .pindah import pindah
    try:
        return pindah(nim, tanggal, sesi, alasan=alasan, konfirmasi=konfirmasi,
                      kirim_pesan=kirim_pesan, aktor="hermes")
    except Exception as e:
        return f"Gagal memindahkan: {e}"


@server.tool()
def ganti_penguji(nim: str, dari: str, ke: str, konfirmasi: bool = False,
                  kirim_pesan: bool = True) -> str:
    """Ganti satu penguji pada satu sidang, tanpa menyusun ulang jadwal.

    Aturan C17. Dipakai ketika dosen menunjuk penggantinya sendiri, misalnya
    "saya tidak bisa, minta tolong ke Pak Gama". Usulan seperti itu muncul di
    kendala_dosen beserta kalimat aslinya.

    Waktu dan ruang sidangnya TIDAK berubah, hanya orangnya. Menyusun ulang
    seluruh jadwal demi satu kesepakatan pribadi akan menggeser sidang orang lain
    tanpa alasan yang bisa dijelaskan ke mereka.

    Alat ini memeriksa sendiri seluruh aturan keras sebelum menerapkan: penggantinya
    bukan pembimbing mahasiswa itu (C11), tidak sedang di sidang lain pada jam yang
    sama (C10), tidak sedang menyatakan berhalangan (C1), dan memenuhi syarat JFA
    bila yang diganti Penguji 1 (C3). Bila ada yang dilanggar, alat menolak dan
    menyebutkan sebabnya. Sampaikan penolakannya apa adanya.

    Panggil tanpa konfirmasi lebih dulu untuk menampilkan apa yang akan diubah,
    termasuk bila penggantinya di luar daftar calon penguji dari KK. Baru setelah
    admin membenarkan, panggil lagi dengan konfirmasi=True.

    Sesudah diganti, penggantinya BELUM tahu. Kirimkan jadwalnya supaya beliau bisa
    menerima atau menyampaikan kendala seperti dosen lain.

    Args:
        nim: NIM mahasiswa yang sidangnya diubah.
        dari: Kode dosen yang diganti.
        ke: Kode dosen penggantinya.
        konfirmasi: True hanya setelah admin membenarkan.
        kirim_pesan: False bila admin sendiri yang mau memberi tahu dosennya.
    """
    from .pengganti import ganti
    init_db()
    try:
        with SessionLocal() as s:
            p = s.scalar(select(Periode).order_by(Periode.id.desc()))
            if not p:
                return "Belum ada periode."
            m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                                 Mahasiswa.nim == nim.strip()))
            if not m:
                return f"NIM {nim} tidak ada di periode ini."
            j = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m.id))
            if not j:
                return f"{nim} belum punya jadwal sidang."
            jid = j.id
        return ganti(jid, dari, ke, konfirmasi=konfirmasi,
                     kirim_pesan=kirim_pesan, aktor="hermes")
    except Exception as e:
        return f"Gagal mengganti penguji: {e}"


@server.tool()
def naikkan_pembimbing2(nim: str, konfirmasi: bool = False) -> str:
    """Pembimbing 2 naik tercatat sebagai Pembimbing 1 untuk satu sidang (aturan C4).

    Dipakai ketika Pembimbing 1 benar-benar tidak bisa hadir. Keduanya DITUKAR, jadi
    pembimbing lama tetap tercatat sebagai Pembimbing 2 dan tidak hilang dari berkas
    mahasiswanya.

    Yang berubah bukan siapa yang duduk di ruangan, tapi siapa yang TERCATAT sebagai
    Pembimbing 1 di sidang itu, dan itu menggeser peran resmi orang di berita acara.
    Karena itu selalu tampilkan dulu tanpa konfirmasi, dan tunggu admin membenarkan.

    Alat menolak bila Pembimbing 2 juga tidak bisa hadir di slot sidangnya, karena
    menaikkannya hanya memindahkan masalah ke orang berikutnya.

    Sidangnya tidak dipindahkan.

    Args:
        nim: NIM mahasiswa yang pembimbingnya ditukar.
        konfirmasi: True hanya setelah admin membenarkan.
    """
    from .pengganti import naikkan_pemb2
    init_db()
    try:
        return naikkan_pemb2(nim, konfirmasi=konfirmasi, aktor="hermes")
    except Exception as e:
        return f"Gagal menukar pembimbing: {e}"


@server.tool()
def minta_tambahan_ketersediaan(kirim_pesan: bool = False) -> str:
    """Minta dosen membuka sesi tambahan, khusus yang bimbingannya tidak muat.

    Aturan C5. Sebagian dosen menutup begitu banyak sesi sehingga mahasiswa
    bimbingannya sendiri tidak punya satu pun waktu yang bisa dipakai. Pembimbing 1
    wajib hadir di sidang bimbingannya, jadi ini bukan preferensi melainkan jalan
    buntu: di bawah angka itu memang tidak ada jadwal yang mungkin.

    Pesannya menyebut kasusnya: berapa mahasiswa yang dibimbing, berapa sesi yang
    masih terbuka, dan NAMA mahasiswa yang tertahan. Tanpa itu permintaannya
    terbaca seperti sistem yang rewel, dan dosen yang merasa sudah menjawab akan
    mengabaikannya.

    Alat ini tidak mengusulkan sesi mana yang harus dibuka. Itu kalender dosennya.

    Panggil tanpa pengiriman lebih dulu, sampaikan daftarnya ke admin, lalu tunggu
    persetujuan.

    Args:
        kirim_pesan: True baru benar-benar mengirim ke dosen.
    """
    from .blast import minta_tambahan
    try:
        return minta_tambahan(kirim=kirim_pesan, aktor="hermes")
    except Exception as e:
        return f"Gagal meminta tambahan ketersediaan: {e}"


@server.tool()
def ekspor_dosen_belum_mengisi() -> str:
    """Daftar dosen yang belum mengisi ketersediaan, jadi berkas Excel untuk dikejar.

    Inilah yang dilakukan setelah pengingat ketiga habis: yang belum menjawab
    dikejar admin satu per satu, sambil dicek apakah dosennya sedang sekolah atau
    memang belum sempat.

    Berkasnya memuat email dan nomor HP, diurutkan dari yang paling banyak
    membimbing karena diamnya mereka yang paling menahan jadwal. Dua kolom
    terakhir sengaja kosong untuk diisi admin sambil menghubungi.

    Termasuk dosen yang belum pernah menghubungkan akun Telegram, yang justru
    tidak masuk daftar pengingat karena bot memang tidak bisa menjangkau mereka.
    """
    from .ekspor import dosen_belum_mengisi
    try:
        return dosen_belum_mengisi(aktor="hermes")
    except Exception as e:
        return f"Gagal membuat daftar: {e}"


@server.tool()
def ekspor_sipeta(paksa: bool = False) -> str:
    """Ekspor jadwal final ke berkas Excel berformat SIPETA. Langkah TERAKHIR.

    Ini ujung seluruh proses. Tidak ada sambungan otomatis ke SIPETA dan memang
    tidak direncanakan, jadi hasilnya berupa berkas yang diunggah admin sendiri.

    Karena itu jangan pernah mengatakan jadwalnya "sudah masuk SIPETA". Yang
    terjadi cuma berkasnya jadi. Hanya admin yang tahu unggahannya sudah selesai.

    Menolak jalan bila masih ada sidang yang belum diterima dosennya, dan
    menyebutkan berapa serta statusnya apa. Itu penolakan yang benar: berkas ini
    dibaca sebagai jadwal yang sudah pasti. Sampaikan penolakannya apa adanya,
    jangan langsung mengulang dengan paksa=True.

    Pakai paksa=True HANYA setelah admin secara tegas meminta, misalnya beliau
    memang sudah memutuskan sisanya diurus di luar sistem.

    Args:
        paksa: True untuk tetap mengekspor walau ada sidang yang belum beres.
    """
    from .ekspor import sipeta
    try:
        return sipeta(paksa=paksa, aktor="hermes")
    except Exception as e:
        return f"Gagal mengekspor: {e}"


@server.tool()
def setujui_jadwal() -> str:
    """Setujui jadwal draft supaya siap dikirim ke dosen.

    Setelah disetujui, sistem menyiapkan matriks konfirmasi Terima atau Ada
    kendala untuk tiap dosen. Pengirimannya sendiri langkah terpisah dan
    belum tersedia, jadi tetap belum ada dosen yang dihubungi.
    """
    from .tulis_sheet import setujui
    try:
        return setujui(aktor="hermes")
    except Exception as e:
        return f"Gagal menyetujui: {e}"


@server.tool()
def baca_jadwal_dari_sheet(konfirmasi: bool = False) -> str:
    """Ambil editan jadwal yang admin lakukan langsung di tab publish-s1if.

    Dipakai ketika admin memindahkan sidang, mengganti ruang, atau menukar penguji
    dengan mengedit sel di sheet, lalu ingin database mengikutinya. Impor TIDAK bisa
    dipakai untuk ini: impor hanya membaca empat tab sumber, bukan tab jadwal.

    Setiap editan diperiksa terhadap aturan sidang dengan pemeriksa yang sama yang
    dipakai untuk hasil solver. Editan yang melanggar aturan keras ditolak beserta
    sebabnya, bukan disimpan lalu diperingatkan.

    Panggil tanpa konfirmasi lebih dulu untuk melihat perubahan apa yang terbaca,
    sampaikan itu kepada admin, dan tunggu jawabannya sebelum menyimpan.
    """
    from .baca_jadwal import baca
    try:
        return baca(konfirmasi=konfirmasi, aktor="hermes")
    except Exception as e:
        return f"Gagal membaca jadwal dari sheet: {e}"


@server.tool()
def kirim_reminder(kirim_pesan: bool = False, paksa: bool = False) -> str:
    """Ingatkan dosen yang belum mengirim ketersediaan. Tiga kali saja.

    Kegagalan sesungguhnya sistem ini bukan jadwal yang salah, melainkan dosen yang
    tidak pernah membalas: tidak ada tahap berikutnya yang bisa jalan tanpa jawaban
    mereka.

    Pengingatnya TIGA kali, dijadwalkan dari batas pengisian: saat dibuka, di
    tengah, dan di hari batas. Permintaan Bu Lathifah, kata beliau jangan seperti
    rentenir. Alat ini menolak mengirim sebelum waktunya dan menolak yang keempat,
    lalu menyebutkan kapan yang berikutnya jatuh. Sampaikan penolakannya apa
    adanya, jangan langsung mengulang dengan paksa=True.

    Sesudah pengingat ketiga, yang belum menjawab dikejar admin satu per satu.
    Untuk itu pakai ekspor_dosen_belum_mengisi.

    Panggil tanpa pengiriman lebih dulu untuk melihat siapa saja yang akan
    diingatkan beserta jadwalnya, sampaikan ke admin, lalu tunggu persetujuannya.

    Args:
        kirim_pesan: True baru benar-benar mengirim ke dosen.
        paksa: True mengabaikan jadwal dan batas tiga kali. HANYA setelah admin
               meminta dengan tegas, misalnya jadwalnya memang mendesak.
    """
    from .blast import reminder
    try:
        return reminder(kirim=kirim_pesan, aktor="hermes", paksa=paksa)
    except Exception as e:
        return f"Gagal mengirim pengingat: {e}"


@server.tool()
def blast_jadwal(kirim_pesan: bool = False) -> str:
    """Kirim jadwal yang sudah disetujui ke tiap dosen, dengan tombol konfirmasi.

    Satu pesan rekap per dosen berisi seluruh sidangnya, dengan tombol Terima dan
    Ada kendala per sidang, ditambah tombol Terima semua. Bukan satu pesan per
    sidang, karena dosen dengan enam sidang akan menerima enam pesan beruntun.

    Hanya sidang berstatus disetujui yang dikirim. Panggil tanpa pengiriman lebih
    dulu: alat akan menampilkan contoh pesan yang akan diterima dosen, supaya admin
    bisa membacanya sebelum ratusan orang menerimanya.

    Args:
        kirim_pesan: True baru benar-benar mengirim ke dosen.
    """
    from .blast_jadwal import kirim
    try:
        return kirim(kirim_pesan=kirim_pesan, aktor="hermes")
    except Exception as e:
        return f"Gagal mengirim jadwal: {e}"


@server.tool()
def kirim_kalender(kirim_pesan: bool = False) -> str:
    """Kirim berkas kalender ke dosen, satu berkas berisi seluruh sidang finalnya.

    Hanya sidang yang sudah final yang dikirim, jadi panggil sesudah ekspor. Panggil
    tanpa pengiriman lebih dulu untuk melihat siapa menerima berapa.

    Args:
        kirim_pesan: True baru benar-benar mengirim berkasnya ke dosen.
    """
    from .blast_kalender import kirim
    try:
        return kirim(kirim_pesan=kirim_pesan, aktor="hermes")
    except Exception as e:
        return f"Gagal mengirim berkas kalender: {e}"


def _status_jadwal() -> str:
    """Siapa yang sudah menerima jadwalnya, siapa yang menyampaikan kendala.

    Termasuk daftar kendala beserta alasan yang disampaikan dosen, karena itulah
    yang perlu diputuskan admin sebelum jadwal disusun ulang.
    """
    from .blast_jadwal import status
    try:
        return status()
    except Exception as e:
        return f"Gagal membaca status jadwal: {e}"


@server.tool()
def verifikasi_tertunda() -> str:
    """Daftar dosen yang sedang menunggu kode verifikasi, beserta kodenya.

    Dosen menghubungkan akunnya dengan mengirim kode dosen 3 huruf, lalu memasukkan
    kode verifikasi 6 angka yang dikirim ke emailnya. Selama pengiriman email belum
    aktif di sistem, kode itu ada di sini dan admin yang meneruskannya.

    Sampaikan kodenya HANYA kepada dosen yang bersangkutan, lewat jalur yang admin
    yakin milik dosen itu. Kode ini yang menentukan siapa boleh menjawab atas nama
    siapa.
    """
    from .verifikasi import tertunda
    try:
        return tertunda()
    except Exception as e:
        return f"Gagal membaca verifikasi tertunda: {e}"


@server.tool()
def baca_ketersediaan_dari_sheet(konfirmasi: bool = False) -> str:
    """Ambil ketersediaan yang admin isi tangan di tab KETERSEDIAAN DOSEN.

    Dipakai untuk dosen yang tidak memakai Telegram, atau yang menjawab lewat
    WhatsApp, email, atau menyampaikannya langsung. Admin mengetik di kolom
    "Tidak dapat hadir", lalu alat ini menguraikannya dengan parser yang sama.

    PENTING saat mengarahkan admin. Untuk menyatakan seorang dosen tidak punya
    halangan, kolomnya diisi kata **"bebas"**, BUKAN dikosongkan. Sel kosong berarti
    "belum menjawab" dan sengaja dilewati, karena kosong tidak bisa dibedakan antara
    "tidak ada halangan" dan "belum sempat diisi". Jangan pernah menyuruh admin
    mengosongkan sel untuk menandai dosen yang bebas.

    Kolom "Status" DIHITUNG bot dari kolom lain. Mengubahnya di sheet tidak
    berpengaruh apa pun, jadi jangan pernah menyarankan admin mengubahnya.

    Jawaban dosen sendiri lewat Telegram selalu menang dan tidak akan tertimpa.
    Isian yang tidak bisa diuraikan dilaporkan beserta teks selnya, tidak ditebak.

    Panggil tanpa konfirmasi lebih dulu untuk melihat apa yang akan tersimpan.
    """
    from .baca_ketersediaan import baca
    try:
        return baca(konfirmasi=konfirmasi, aktor="hermes")
    except Exception as e:
        return f"Gagal membaca ketersediaan dari sheet: {e}"


def _status_sinkron() -> str:
    """Bandingkan isi sheet dengan isi database, dua arah sekaligus.

    Menjawab pertanyaan admin "yang saya lihat di sheet itu sama dengan yang
    dipakai bot atau tidak". Menyebut kapan impor terakhir, apakah sheet sudah
    berubah sejak itu, kapan tiap tab terakhir ditulis bot, dan berapa jawaban
    dosen yang masuk setelah penulisan terakhir sehingga belum terlihat di sheet.

    Juga menyebut apa saja yang hanya ada di database dan memang tidak punya
    tempat di sheet, supaya admin tidak mencarinya di sana.
    """
    from .sinkron import status
    try:
        return status()
    except Exception as e:
        return f"Gagal memeriksa sinkronisasi: {e}"


@server.tool()
def tulis_ketersediaan_ke_sheet() -> str:
    """Tulis rekap ketersediaan dosen ke tab tersendiri di Google Sheet.

    Satu baris per dosen aktif, termasuk yang belum menjawab, supaya admin dapat
    melihat sekaligus siapa yang masih perlu dikejar tanpa menanyakannya satu per
    satu. Dapat dijalankan sebelum jadwal disusun.

    Yang ditulis hanya tanggal hasil uraian, bukan kalimat asli dosen.
    """
    from .tulis_sheet import tulis_ketersediaan
    try:
        return tulis_ketersediaan(aktor="hermes")
    except Exception as e:
        return f"Gagal menulis ketersediaan: {e}"


@server.tool()
def batalkan_jadwal(konfirmasi: bool = False, lepas_final: bool = False) -> str:
    """Hapus SELURUH jadwal periode ini. Alat paling merusak yang ada di sini.

    JANGAN memakai alat ini untuk menanggapi kendala dosen, dan jangan memakainya
    untuk "menyusun ulang". Menyusun ulang cukup dengan susun_jadwal: ia sudah
    menangani kendala, mempertahankan sidang yang tidak berubah, dan tidak mengirim
    ulang ke dosen yang jadwalnya tetap. Membatalkan lebih dulu justru membuang
    persetujuan semua dosen yang tidak bermasalah.

    Alat ini hanya untuk satu keadaan: data sumber di sheet berubah menyeluruh dan
    seluruh periode memang harus disusun dari nol.

    Untuk memperbaiki SATU sidang, pakai yang lebih kecil: ganti_penguji,
    naikkan_pembimbing2, atau mahasiswa_mundur.

    Ketersediaan dosen dan data mahasiswa TIDAK dihapus, hanya hasil penjadwalannya.

    Panggil tanpa konfirmasi lebih dulu untuk melihat apa yang akan hilang, sampaikan
    itu ke admin, dan tunggu jawabannya. Jangan pernah memanggil dengan konfirmasi=True
    atas inisiatif sendiri.

    Args:
        konfirmasi: True hanya setelah admin membenarkan.
        lepas_final: Sidang berstatus final sudah masuk berkas SIPETA yang mungkin
            sudah diunggah, jadi alat ini menolak menghapusnya. True hanya bila admin
            menyatakan dengan tegas bahwa seluruh periode memang disusun ulang dari
            nol dan berkas SIPETA-nya akan diganti.
    """
    from .tulis_sheet import batalkan
    try:
        return batalkan(konfirmasi=konfirmasi, aktor="hermes",
                        lepas_final=lepas_final)
    except Exception as e:
        return f"Gagal membatalkan: {e}"


@server.tool()
def kendala_dosen(nim: str = "", dosen: str = "", catatan: str = "",
                  selesaikan: bool = False) -> str:
    """Lihat kendala yang dosen sampaikan, dan selesaikan bila jadwalnya tetap.

    Tanpa argumen: daftar seluruh kendala yang menunggu keputusan, lengkap dengan
    kalimat yang dosen tulis apa adanya. Pakai ini setiap kali admin bertanya siapa
    yang punya kendala.

    Kendala yang keliru, misalnya dosen salah pencet, diselesaikan di sini dengan
    selesaikan=True: jadwalnya tetap, dan dosennya dikirimi catatan dari admin.
    Kendala yang benar diselesaikan dengan memindahkan sidang itu saja.

    Sebelum memanggil dengan selesaikan=True, tanyakan dulu ke admin apa catatan yang
    ingin disampaikan ke dosennya, karena dosen berhak tahu keberatannya dikesampingkan
    oleh seseorang, bukan hilang begitu saja.

    Args:
        nim: NIM mahasiswa yang sidangnya bermasalah. Wajib bila selesaikan=True.
        dosen: Kode dosen, bila hanya satu dosen yang kendalanya diselesaikan.
               Kosongkan untuk seluruh kendala pada sidang itu.
        catatan: Alasan admin, diteruskan apa adanya ke dosen.
        selesaikan: True untuk menyelesaikan. False hanya menampilkan daftar.
    """
    from .kendala import daftar, selesaikan as tutup
    try:
        if not selesaikan:
            return daftar()
        return tutup(nim, dosen, catatan, kirim_pesan=True, aktor="admin")
    except Exception as e:
        return f"Gagal: {e}"


if __name__ == "__main__":
    server.run(transport="stdio")
