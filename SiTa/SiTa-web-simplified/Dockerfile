# Satu image untuk bot dosen, berisi solver sekalian.
#
# Kenapa satu, bukan dipisah seperti skeleton Pak Rifki: di kode kita `penjadwalan.py`
# memanggil solver lewat import biasa, bukan lewat HTTP atau antrean. Memisahkannya jadi
# dua layanan berarti menambah batas jaringan di tempat yang sekarang cuma pemanggilan
# fungsi, dan itu perubahan arsitektur, bukan pekerjaan pengemasan. Kalau nanti memang
# perlu dipisah, itu keputusan tersendiri dengan alasannya sendiri.
#
# Ukuran mesinnya ditentukan solver, bukan bot. Diukur 12 Agustus: 437 mahasiswa dengan
# 2 worker memuncak di 1,5 GB, dengan 8 worker 3,5 GB. RAB memilih 2 vCPU dan 4 GiB.
# JANGAN memberi kurang dari 2 GiB: kontainer yang kehabisan memori di tengah penyusunan
# DIBUNUH, bukan melambat, dan gejalanya tidak menunjuk sebabnya.
FROM python:3.12-slim

# Tidak menulis .pyc dan tidak menahan keluaran di buffer. Yang kedua penting di Cloud
# Run: log yang tertahan di buffer tidak muncul waktu kontainernya mati, yaitu justru
# saat log paling dibutuhkan.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependensi disalin sendiri lebih dulu supaya lapisan ini tidak dibangun ulang tiap kali
# kodenya berubah. ortools yang paling besar dan paling lama dipasang.
COPY apps/api/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Dua app, karena bot mengimpor solver lewat sys.path relatif terhadap struktur ini.
COPY apps/api ./apps/api
COPY apps/solver ./apps/solver

WORKDIR /app/apps/api

# Cloud Run memberi tahu portnya lewat $PORT. Nilai di sini cuma untuk dijalankan lokal.
ENV PORT=8443
EXPOSE 8443

# Webhook, bukan polling. Polling menahan kontainer hidup 24 jam dan membatalkan
# seluruh alasan memakai Cloud Run. Lihat `app/webhook.py`.
CMD ["python", "-m", "app.webhook"]
