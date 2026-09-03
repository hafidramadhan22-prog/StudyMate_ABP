#!/usr/bin/env bash
# Pasang bot admin di VM Jakarta. Dijalankan DI DALAM VM, sekali.
#
#   gcloud compute ssh sita-admin --zone=asia-southeast2-a --command="bash -s" < infra/vm-admin-setup.sh
#
# Yang dipasang: Hermes Agent, Cloud SQL Auth Proxy, dan tempat untuk kode SiTa.
# Yang TIDAK dipasang di sini: rahasia. Itu diketik Iqbal sendiri sesudahnya, lihat
# bagian akhir berkas ini.
#
# Kenapa bot admin di VM dan bukan Cloud Run: Hermes menyimpan seluruh percakapannya
# di SQLite lokal (`state.db`, 26 MB berisi 4.131 pesan di laptop Iqbal). Kontainer
# Cloud Run tidak punya disk yang bertahan, jadi bot akan lupa semuanya tiap kali
# tidur. Lihat RAB-GCP.md bagian 8f.
set -euo pipefail

PROYEK="government-and-bussiness-fif"
WILAYAH="asia-southeast2"
INSTANS="sita-db"

echo "== 1. Paket dasar =="
sudo apt-get update -qq
# python3-venv terpisah dari python3 di Debian, dan tanpa itu `python -m venv` gagal
# dengan pesan yang menyarankan memasang paket yang namanya berbeda tiap versi.
sudo apt-get install -y -qq git python3 python3-venv python3-dev build-essential curl

python3 --version   # Hermes butuh >=3.11 dan <3.14. Debian 13 membawa 3.13.

echo "== 2. Cloud SQL Auth Proxy =="
# Lewat proxy, bukan IP publik. Basis datanya tidak perlu terbuka ke internet sama
# sekali: proxy menyambung lewat API Google memakai identitas VM-nya sendiri, jadi
# tidak ada sandi yang melintas jaringan dan tidak ada daftar IP yang harus diurus.
curl -sSL -o /tmp/cloud-sql-proxy \
  https://storage.googleapis.com/cloud-sql-connectors/cloud-sql-proxy/v2.14.1/cloud-sql-proxy.linux.amd64
sudo install -m 0755 /tmp/cloud-sql-proxy /usr/local/bin/cloud-sql-proxy

sudo tee /etc/systemd/system/cloudsql.service >/dev/null <<UNIT
[Unit]
Description=Cloud SQL Auth Proxy
After=network-online.target

[Service]
ExecStart=/usr/local/bin/cloud-sql-proxy --port 5432 ${PROYEK}:${WILAYAH}:${INSTANS}
Restart=always
RestartSec=5
User=$(whoami)

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now cloudsql
sleep 3
systemctl is-active cloudsql || { echo "proxy gagal start"; journalctl -u cloudsql -n 20 --no-pager; exit 1; }

echo "== 3. Hermes Agent =="
# Repo publik. Versi dipatok, bukan main, supaya VM ini tidak diam-diam berubah
# perilakunya waktu upstream merilis sesuatu di tengah musim sidang.
[ -d ~/hermes-agent ] || git clone -q --depth 1 --branch v0.19.0 \
  https://github.com/NousResearch/hermes-agent.git ~/hermes-agent
python3 -m venv ~/hermes-venv
~/hermes-venv/bin/pip install -q --upgrade pip
~/hermes-venv/bin/pip install -q -e ~/hermes-agent

echo "== 4. Tempat kode SiTa =="
# Kodenya TIDAK di-clone dari GitHub, karena repo itu privat dan menaruh kredensial
# GitHub di VM menambah satu rahasia yang tidak perlu ada di sini. Disalin dari laptop:
#
#   gcloud compute scp --recurse apps/api sita-admin:~/sita/ --zone=asia-southeast2-a
#
mkdir -p ~/sita
python3 -m venv ~/sita-venv
echo "  (kode SiTa disalin dari laptop dengan gcloud compute scp)"

echo
echo "SELESAI. Yang tersisa dan HARUS diketik Iqbal sendiri, bukan lewat skrip:"
echo
echo "  1. Salin kode SiTa dari laptop, lalu:"
echo "       ~/sita-venv/bin/pip install -r ~/sita/api/requirements.txt"
echo
echo "  2. Buat ~/sita/.env berisi token bot admin dan sambungan basis data:"
echo "       DATABASE_URL=postgresql+psycopg2://sita:SANDI@127.0.0.1:5432/sita"
echo "       TELEGRAM_BOT_TOKEN=<token @admsita_chatbot>"
echo
echo "  3. Pastikan TIDAK ada OPENROUTER_API_KEY di mesin ini. Kalau kuncinya ada,"
echo "     Hermes bisa diam-diam jatuh kembali ke OpenRouter saat Vertex gagal, dan"
echo "     kita akan mengira Vertex berhasil padahal tidak."
echo
echo "  Periksa proxy-nya hidup:  systemctl status cloudsql"
