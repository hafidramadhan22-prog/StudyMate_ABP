#!/usr/bin/env bash
# Susun ~/sita/.env untuk bot dosen di VM sita-admin. Dijalankan DI DALAM VM.
#
#   bash ~/sita/deploy/env-bot-dosen.sh
#
# TIDAK ADA OPENROUTER_API_KEY di sini, dan itu bukan kelalaian.
# `infra/vm-admin-setup.sh` menuliskannya sebagai syarat: kalau kuncinya ada,
# Hermes maupun app/nlu/model.py bisa diam-diam jatuh kembali ke OpenRouter saat
# Vertex gagal, dan kita akan mengira Vertex berhasil padahal tidak. Model
# dipanggil lewat Vertex AI Singapura memakai identitas VM ini sendiri
# (`--scopes=cloud-platform`), jadi tidak ada kunci model yang disimpan di mana
# pun di mesin ini.
#
# Sandi basis data TIDAK diketik ulang di sini. Ia sudah ada di
# ~/.hermes/config.yaml milik bot admin, dan menyalinnya ke tempat kedua berarti
# dua tempat yang harus diganti saat sandinya dirotasi. Diambil dari sana.
set -euo pipefail

TUJUAN=~/sita/.env
HERMES_CFG=~/.hermes/config.yaml

[ -f "$HERMES_CFG" ] || { echo "GAGAL: $HERMES_CFG tidak ada." >&2; exit 1; }

# Diambil dari blok mcp_servers.sita.env, satu-satunya tempat keduanya tercatat.
DB=$(grep -oP '(?<=DATABASE_URL: ).*' "$HERMES_CFG" | head -1)
SHEET=$(grep -oP '(?<=SHEET_ID: ).*' "$HERMES_CFG" | head -1)
[ -n "$DB" ] || { echo "GAGAL: DATABASE_URL tidak ketemu di $HERMES_CFG." >&2; exit 1; }

TOKEN=$(gcloud secrets versions access latest --secret=sita-token-dosen 2>/dev/null) || {
  echo "GAGAL: secret sita-token-dosen belum ada." >&2; exit 1; }

# SMTP opsional: tanpa itu bot tetap jalan, cuma verifikasi email yang mati.
# Dibiarkan kosong daripada menggagalkan seluruh start karena satu fitur.
SMTP=$(gcloud secrets versions access latest --secret=sita-smtp-password 2>/dev/null || echo "")
[ -n "$SMTP" ] || echo "CATATAN: sita-smtp-password belum ada, verifikasi email akan gagal." >&2

# Akun pengirim. Akun SMTP terpisah milik Iqbal, BUKAN email utamanya, sampai
# SiTa punya akunnya sendiri,
# yang sudah diminta ke Pak Rifki. Bukan rahasia, jadi tidak lewat Secret Manager.
SMTP_AKUN="${SMTP_AKUN:-smtpiqbal@gmail.com}"

# Nilai dikutip. systemd melepas kutipnya sendiri, dan tanpa kutip baris yang
# berisi spasi meledak begitu ada yang menjalankan `. ~/sita/.env` di shell.
umask 077
cat > "$TUJUAN" <<ENV
TELEGRAM_BOT_TOKEN="$TOKEN"
DATABASE_URL="$DB"
SHEET_ID="$SHEET"

# Vertex AI Singapura. Jakarta tidak melayani satu pun model Gemini, diperiksa
# langsung ke API 13 Agustus, dan flash-lite juga tidak ada di Singapura, jadi
# modelnya 2.5-flash yang BUKAN lite.
VERTEX_PROJECT=government-and-bussiness-fif
VERTEX_LOCATION=asia-southeast1

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER="$SMTP_AKUN"
SMTP_FROM="$SMTP_AKUN"
SMTP_PASSWORD="$SMTP"
KONTAK_ADMIN="Admin prodi Fakultas Informatika"
ENV
chmod 600 "$TUJUAN"

echo "OK, $TUJUAN ditulis. Isinya tidak dicetak."
echo "Periksa tidak ada kunci OpenRouter di mesin ini:"
echo "  grep -rl OPENROUTER_API_KEY ~/sita ~/.hermes/config.yaml 2>/dev/null"
