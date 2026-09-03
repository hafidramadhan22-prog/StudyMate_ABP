"""Jembatan Hermes ke Vertex AI, karena token Google mati tiap jam.

Masalahnya satu kalimat. Hermes menerima `api_key` berupa **teks statis**, sedangkan
Vertex menuntut token OAuth yang berumur sekitar satu jam. Jadi bot yang dikonfigurasi
langsung ke Vertex akan bekerja sempurna selama satu jam lalu diam, di tengah musim
sidang, dengan pesan kesalahan yang tidak menyebut kata "kedaluwarsa" sama sekali.

Hermes punya jalur `api_key` berupa callable, tapi itu khusus Azure Entra ID dan tidak
bisa dicapai dari konfigurasi. Menambal Hermes berarti memelihara tambalan itu setiap
kali upstream merilis versi baru.

Yang ini tidak menyentuh Hermes sama sekali:

    Hermes  ->  http://127.0.0.1:8787/v1  ->  proxy ini  ->  Vertex AI Singapura
                                              (menempel token segar)

Kredensialnya dari server metadata VM, jadi tidak ada kunci yang disimpan di mana pun.
Itu sekaligus alasan bot admin tidak butuh Secret Manager untuk modelnya.

Jalankan:  python -m infra.vertex_proxy      (atau langsung: python vertex_proxy.py)
Uji:       python vertex_proxy.py --uji
"""
from __future__ import annotations

import json
import logging
import os
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger("vertex-proxy")

# Satu kunci untuk penyegaran token. Lihat alasannya di `token()`.
_kunci = threading.Lock()

PORT = int(os.environ.get("VERTEX_PROXY_PORT") or 8787)
PROYEK = os.environ.get("VERTEX_PROJECT") or ""
# Singapura, bukan Jakarta. Diperiksa 13 Agustus: Jakarta tidak melayani Gemini sama
# sekali, tiga region lain menjawab dan Jakarta menolak dengan FAILED_PRECONDITION.
# Lihat RAB-GCP.md bagian 8b.
LOKASI = os.environ.get("VERTEX_LOCATION") or "asia-southeast1"

# Satu-satunya model yang dilayani. Flash-lite tidak ada di seluruh Asia Tenggara,
# diperiksa 13 Agustus, jadi ini yang tersedia paling dekat dan paling murah.
MODEL = os.environ.get("VERTEX_MODEL") or "google/gemini-2.5-flash"

# 1 MB. Permintaan chat terbesar kita jauh di bawah ini, dan batasnya menahan satu
# permintaan besar memakan memori VM yang cuma 2 GiB.
BATAS_BADAN = 1024 * 1024


def _tujuan() -> str:
    # Endpoint `global` alamatnya berbeda: tanpa awalan region. Diperiksa 14 Agustus,
    # dan bedanya bukan sekadar teknis. Di global, SELURUH keluarga flash-lite tersedia,
    # termasuk `gemini-3.1-flash-lite` yang mendapat 52/52 pada pemilihan alat,
    # sedangkan endpoint regional Singapura menolak ketiganya dengan 404.
    #
    # Yang ditukar lokasi pemrosesan. Endpoint regional menjamin pemrosesan tetap di
    # region itu; endpoint global tidak menjamin di mana pun. Itu persis pertanyaan
    # yang Pak Rifki ajukan 30 Juli, jadi pilihannya keputusan orang, bukan bawaan kode.
    induk = ("aiplatform.googleapis.com" if LOKASI == "global"
             else f"{LOKASI}-aiplatform.googleapis.com")
    return (f"https://{induk}/v1/projects/{PROYEK}"
            f"/locations/{LOKASI}/endpoints/openapi")


def token() -> str:
    """Token segar dari server metadata VM.

    `google.auth` menyimpan tokennya sendiri dan hanya menghubungi jaringan waktu yang
    lama hampir habis, jadi memanggil ini tiap permintaan tidak menambah latensi yang
    terukur. Itu juga alasan tokennya TIDAK disimpan di variabel modul: yang disimpan
    akan tetap dipakai sesudah mati.
    """
    import google.auth
    import google.auth.transport.requests

    global _kredensial
    # Dikunci, dan ini bukan kehati-hatian berlebihan. Proxy ini melayani banyak
    # permintaan sekaligus, dan `refresh()` MENIMPA token di objek yang sama. Dua thread
    # yang menyegarkan bersamaan bisa membuat thread ketiga membaca token yang sedang
    # setengah ditulis, dan Google menjawabnya 401 UNAUTHENTICATED.
    #
    # Terlihat 14 Agustus waktu bakeoff_admin menembak 104 panggilan paralel: satu
    # permintaan berurutan 200, enam bersamaan 200, tapi jalan panjangnya 401. Beban
    # kecil tidak pernah menemukannya, dan itu justru yang membuatnya berbahaya.
    with _kunci:
        try:
            _kredensial
        except NameError:
            _kredensial, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"])
        if not _kredensial.valid:
            _kredensial.refresh(google.auth.transport.requests.Request())
        return _kredensial.token


class _Penangan(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_a):
        pass

    def _teruskan(self) -> None:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        badan = self.rfile.read(n) if 0 < n <= BATAS_BADAN else b""

        # Hermes memanggil {base_url}/chat/completions, dan base_url berakhiran /v1.
        jalur = self.path.split("?", 1)[0]
        if jalur.startswith("/v1"):
            jalur = jalur[3:]

        # Vertex tidak menyediakan /models, jadi permintaannya dijawab di sini. Kalau
        # diteruskan, Vertex membalas 404 berupa halaman HTML yang mendarat di log
        # sebagai kegagalan, padahal chatnya baik-baik saja. Umpan merah permanen buat
        # siapa pun yang membaca log itu bulan depan.
        if jalur == "/models":
            isi = json.dumps({"object": "list", "data": [
                {"id": MODEL, "object": "model", "owned_by": "google"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(isi)))
            self.end_headers()
            self.wfile.write(isi)
            return

        req = urllib.request.Request(
            _tujuan() + jalur, data=badan or None, method=self.command,
            headers={"Authorization": f"Bearer {token()}",
                     "Content-Type": "application/json"})
        try:
            r = urllib.request.urlopen(req, timeout=300)
        except urllib.error.HTTPError as e:
            isi = e.read()
            # Jalurnya ikut dicatat. Versi pertama cuma menulis kode dan potongan
            # badannya, dan waktu Vertex menjawab 404 dengan halaman HTML, lognya
            # berbunyi "vertex menolak 404: <!DOCTYPE html>" tanpa satu pun petunjuk
            # permintaan mana yang ditolak.
            #
            # Tingkatnya dibedakan, dan ini bukan kerapian. Hermes MENEBAK jenis
            # server di belakangnya waktu providernya `custom`: ia mencoba
            # `/api/tags` dan `/api/show` (Ollama), `/api/v1/models` (LM Studio), dan
            # `/version`. Vertex menjawab 404 untuk semuanya, dan 404 itu jawaban yang
            # BENAR: memang bukan Ollama. Dicatat sebagai peringatan, satu sesi
            # menghasilkan 49 peringatan palsu, dan log yang penuh peringatan palsu
            # melatih orang mengabaikan peringatan sampai yang sungguhan ikut terlewat.
            #
            # Yang tetap peringatan cuma `/chat/completions`, karena di situ 404
            # berarti sesuatu yang nyata, misalnya nama model yang salah.
            penting = e.code != 404 or jalur.endswith("/chat/completions")
            (log.warning if penting else log.info)(
                "vertex menjawab %s untuk %s %s: %s", e.code, self.command, jalur,
                isi[:160].decode(errors="replace").replace("\n", " "))
            self.send_response(e.code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(isi)))
            self.end_headers()
            self.wfile.write(isi)
            return
        except Exception as e:
            pesan = json.dumps({"error": {"message": f"proxy gagal menghubungi Vertex: {e}"}}).encode()
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(pesan)))
            self.end_headers()
            self.wfile.write(pesan)
            return

        # Dialirkan potongan demi potongan, TIDAK ditampung dulu. Jawaban model dikirim
        # sebagai aliran, dan proxy yang menampungnya sampai penuh membuat bot terlihat
        # membeku beberapa detik lalu menyemburkan seluruh jawaban sekaligus.
        self.send_response(r.status)
        for k, v in r.headers.items():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        try:
            while True:
                potong = r.read(8192)
                if not potong:
                    break
                self.wfile.write(f"{len(potong):X}\r\n".encode() + potong + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass          # Hermes menutup sambungan lebih dulu, bukan kesalahan
        finally:
            r.close()

    do_POST = _teruskan
    do_GET = _teruskan


def jalan() -> None:
    if not PROYEK:
        raise SystemExit("VERTEX_PROJECT belum diisi.")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), _Penangan)
    print(f"Jembatan Vertex mendengarkan di 127.0.0.1:{PORT} -> {LOKASI}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nberhenti.")


def _uji() -> None:
    """Uji sendiri: satu percakapan sungguhan lewat proxy, seperti yang Hermes lakukan."""
    import threading

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Penangan)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    badan = json.dumps({
        "model": "google/gemini-2.5-flash",
        "messages": [{"role": "user", "content": "Jawab persis satu kata: SIAP"}],
        # Model ini berpikir dulu sebelum menjawab, dan pikirannya memakan jatah
        # keluaran. Diberi 20 token, seluruhnya habis untuk berpikir dan jawabannya
        # kosong. Itu terjadi 14 Agustus dan sempat terbaca seperti proxy yang rusak.
        "max_tokens": 500,
    }).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                                 data=badan, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read())
    isi = d["choices"][0]["message"]["content"]
    assert isi.strip(), f"jawaban kosong: {d}"
    print(f"OK, Vertex menjawab lewat proxy: {isi.strip()[:40]!r}")
    print(f"   token: {d.get('usage')}")
    srv.shutdown()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if "--uji" in sys.argv:
        _uji()
    else:
        jalan()
