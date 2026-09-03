# Deploy bot dosen ke Cloud Run

Lanjutan dari `CEK-GCP.md`. Yang dideploy **bot dosen saja**; bot admin berjalan di atas
Hermes dan cara mengemasnya belum diselidiki, jadi dikerjakan terpisah sesudah yang ini
terbukti hidup.

Semua di Git Bash, dari folder repo:

```bash
cd /c/KPINTERNAL/paket/repo/sita
P=$(gcloud config get-value project)
R=asia-southeast2
```

`P` dan `R` dipakai hampir semua perintah di bawah. Keduanya **hilang kalau Git Bash
ditutup**, jadi kalau jendelanya sempat tertutup, jalankan ulang dua baris itu.

---

## 1. Nyalakan API, lalu mulai Cloud SQL

Cloud SQL dibuat **lebih dulu** karena paling lama, sekitar 10 menit, dan langkah 2 bisa
dikerjakan sambil menunggu.

```bash
gcloud services enable \
  sqladmin.googleapis.com run.googleapis.com \
  artifactregistry.googleapis.com cloudbuild.googleapis.com \
  secretmanager.googleapis.com

# Sandi basis data, dibuat acak dan tidak pernah diketik manusia
python -c "import secrets;print(secrets.token_urlsafe(24))" > /tmp/dbpass
gcloud sql instances create sita-db \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region=$R \
  --storage-size=10GB \
  --storage-type=SSD \
  --backup-start-time=19:00 \
  --root-password="$(cat /tmp/dbpass)"
```

`--backup-start-time=19:00` itu **UTC**, jadi jam 2 pagi WIB. Cadangan yang berjalan di
jam sibuk membebani instans terkecil justru saat sedang dipakai.

Sesudah selesai:

```bash
gcloud sql databases create sita --instance=sita-db
gcloud sql users create sita --instance=sita-db --password="$(cat /tmp/dbpass)"
```

---

## 2. Rahasia yang tersisa

Dua token bot sudah masuk. Yang belum: secret webhook, sandi basis data, sandi SMTP, dan
`service_account.json`.

```bash
# Secret webhook: dibuat acak, tidak perlu diingat siapa pun
python -c "import secrets;print(secrets.token_urlsafe(32))" \
  | tr -d '\n' | gcloud secrets create sita-webhook-dosen --data-file=-

# Sandi basis data yang barusan dipakai
tr -d '\n' < /tmp/dbpass | gcloud secrets create sita-db-password --data-file=-
rm /tmp/dbpass

# Sandi SMTP, tempel lalu Enter. Tidak terlihat di layar dan tidak masuk riwayat
read -rs T; printf '%s' "$T" | gcloud secrets create sita-smtp-password --data-file=-
unset T

# Kredensial Google Sheets, berupa berkas
gcloud secrets create sita-service-account --data-file=service_account.json

gcloud secrets list
```

`tr -d '\n'` bukan hiasan. Rahasia yang tersimpan dengan baris baru di ujungnya tetap
terbaca "ada", tapi setiap perbandingan gagal, dan **tidak satu pun pesan kesalahan
menyebut baris baru**. Untuk secret webhook akibatnya setiap update dari Telegram ditolak
403 dan bot terlihat mati tanpa sebab.

---

## 3. Izin: layanan boleh membaca rahasianya

Cloud Run berjalan sebagai service account, dan bawaannya **tidak** boleh membaca Secret
Manager. Tanpa langkah ini kontainernya gagal start dengan pesan tentang izin, bukan
tentang rahasia.

```bash
SA=$(gcloud projects describe $P --format='value(projectNumber)')-compute@developer.gserviceaccount.com

for S in sita-token-dosen sita-webhook-dosen sita-db-password \
         sita-smtp-password sita-service-account; do
  gcloud secrets add-iam-policy-binding $S \
    --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
done

# Memanggil Gemini di Singapura, dan menyambung ke Cloud SQL
for ROLE in roles/aiplatform.user roles/cloudsql.client; do
  gcloud projects add-iam-policy-binding $P --member="serviceAccount:$SA" --role=$ROLE
done
```

Ini yang menggantikan kunci API Vertex AI. Tidak ada kunci untuk disimpan karena identitas
layanannya sendiri yang jadi izinnya.

---

## 4. Bangun image

```bash
gcloud artifacts repositories create sita --repository-format=docker --location=$R
gcloud builds submit --tag $R-docker.pkg.dev/$P/sita/dosen:v1
```

**Perhatikan folder tempat menjalankannya.** `gcloud builds submit` mengirim isi folder
tempat kamu berdiri. Harus dari `repo/sita`, karena `.dockerignore` ada di sana; dari
`repo` yang satu tingkat di atas, penyaring itu tidak berlaku dan yang terkirim termasuk
`Dosen FIF 2025.xlsx` dan `Test Sijadwal.xlsx`.

Buktikan, jangan percaya begitu saja:

```bash
gcloud builds log $(gcloud builds list --limit=1 --format='value(id)') | grep -ci "\.db\|\.xlsx" 
```

Harus `0`.

---

## 5. Bangun skema lewat Cloud Run Job

Skemanya dibangun Alembic, bukan oleh bot saat start. `init_db` sekarang menolak jalan di
Postgres kosong dan menyebutkan perintah ini, supaya urutannya tidak bisa terbalik diam
diam.

```bash
SOKET="/cloudsql/$P:$R:sita-db"

gcloud run jobs create sita-migrasi \
  --image=$R-docker.pkg.dev/$P/sita/dosen:v1 \
  --region=$R \
  --set-cloudsql-instances=$P:$R:sita-db \
  --set-secrets=DBPASS=sita-db-password:latest \
  --command=sh \
  --args=-c,'python -m alembic upgrade head' \
  --set-env-vars="^|^DATABASE_URL=postgresql+psycopg2://sita:PLACEHOLDER@/sita?host=$SOKET"

gcloud run jobs execute sita-migrasi --region=$R --wait
```

Job memakai **image yang sama** dengan botnya, bukan alembic dari laptop, supaya versi
yang membangun skema persis versi yang nanti membacanya.

---

## 6. Deploy

```bash
gcloud run deploy sita-dosen \
  --image=$R-docker.pkg.dev/$P/sita/dosen:v1 \
  --region=$R \
  --allow-unauthenticated \
  --min-instances=0 \
  --memory=4Gi --cpu=2 \
  --timeout=300 \
  --set-cloudsql-instances=$P:$R:sita-db \
  --set-secrets=TELEGRAM_BOT_TOKEN=sita-token-dosen:latest \
  --set-secrets=TELEGRAM_WEBHOOK_SECRET=sita-webhook-dosen:latest \
  --set-secrets=SMTP_PASSWORD=sita-smtp-password:latest \
  --set-secrets=/kredensial/service_account.json=sita-service-account:latest
```

`--allow-unauthenticated` memang disengaja: Telegram harus bisa memanggilnya, dan yang
menjaga pintunya secret di header, bukan IAM.

`--min-instances=0` itu **seluruh alasan webhook dibuat**. Diisi 1, tagihannya kembali ke
angka polling, sekitar Rp 15 juta setahun.

Sisanya variabel biasa:

```bash
gcloud run services update sita-dosen --region=$R \
  --update-env-vars=GOOGLE_CREDENTIALS=/kredensial/service_account.json,\
SHEET_ID=ISI_SENDIRI,SMTP_HOST=smtp.gmail.com,SMTP_PORT=587,SMTP_USER=ISI_SENDIRI,\
NLU_MODEL=gemini-2.5-flash,KONTAK_ADMIN=Admin\ prodi\ Fakultas\ Informatika
```

---

## 7. Sambungkan ke Telegram

```bash
ALAMAT=$(gcloud run services describe sita-dosen --region=$R --format='value(status.url)')
curl -s "$ALAMAT/health"      # harus menjawab: ok
```

Baru sesudah `/health` menjawab, daftarkan webhooknya. Mendaftarkan lebih dulu berarti
Telegram mengirim ke alamat yang belum siap, dan update pertama dosen hilang di antaranya.

```bash
TOKEN=$(gcloud secrets versions access latest --secret=sita-token-dosen)
SECRET=$(gcloud secrets versions access latest --secret=sita-webhook-dosen)
curl -s -X POST "https://api.telegram.org/bot$TOKEN/setWebhook" \
  -d "url=$ALAMAT/webhook/telegram" \
  -d "secret_token=$SECRET" \
  -d "drop_pending_updates=false"
unset TOKEN SECRET
```

Kalau perlu dibatalkan, kembalikan ke polling:

```bash
TOKEN=$(gcloud secrets versions access latest --secret=sita-token-dosen)
curl -s -X POST "https://api.telegram.org/bot$TOKEN/deleteWebhook"; unset TOKEN
```

---

## 8. Isi datanya

```bash
gcloud run jobs create sita-impor \
  --image=$R-docker.pkg.dev/$P/sita/dosen:v1 --region=$R \
  --set-cloudsql-instances=$P:$R:sita-db \
  --command=sh --args=-c,'python -m scripts.impor_sheet'
gcloud run jobs execute sita-impor --region=$R --wait
```

Basis data SQLite di laptop **tidak** dipindahkan: isinya data demo bercampur percobaan.
Mengimpor ulang dari sheet lebih bersih daripada memindahkan sesuatu yang tidak ada yang
tahu persis isinya.

---

## Yang dibuktikan sebelum disebut selesai

| Bukti | Cara |
|---|---|
| Image tidak membawa data | langkah 4, harus `0` |
| Skema benar | job migrasi selesai tanpa galat |
| Layanan hidup | `/health` menjawab `ok` |
| Secret memang menjaga | POST tanpa header secret harus 403 |
| Bot melayani | satu percakapan penuh: hubungkan akun, isi ketersediaan, terima sidang, `.ics` sampai |
| Kontainer benar-benar tidur | diamkan 15 menit, `gcloud run services describe` menunjukkan nol instans |
| Demo laptop tidak tersentuh | bot lama masih menjawab seperti biasa |

Yang terakhir bukan formalitas. Seluruh alasan memakai token terpisah adalah supaya demo
yang sedang berjalan tidak jadi korban migrasi, dan satu-satunya cara membuktikannya
dengan mencobanya.


## Persona bot admin: `deploy/SOUL-admin.md`

Hermes memuat **`SOUL.md`** sebagai system prompt. Berkas itu bukan hiasan: aturan yang
menahan beban ada di sana, bukan di kode. *"Jangan menjawab sebab dari kepala sendiri"*,
*"panggil dulu tanpa konfirmasi lalu tunggu jawaban admin"*, dan urutan tahap yang tidak
boleh dilompati semuanya persona, bukan program.

**Letaknya berbeda antara laptop dan VM**, karena keduanya menjalankan profil yang berbeda:

| | Perintah | Letak SOUL.md |
|---|---|---|
| Laptop | `hermes -p admin gateway run` | `%LOCALAPPDATA%/hermes/profiles/admin/SOUL.md` |
| VM | `gateway run`, tanpa `-p`, dari unit systemd | `~/.hermes/SOUL.md` |

**Menyalinnya bagian dari deploy, bukan opsional:**

```bash
gcloud compute scp deploy/SOUL-admin.md   sita-admin:/home/LENOVO/.hermes/SOUL.md --zone=asia-southeast2-a
```

Sampai 20 Agustus 2026 langkah ini tidak ada, dan VM memakai SOUL.md bawaan Hermes. Bot
produksi memperkenalkan diri sebagai *"Hermes Agent, created by Nous Research"*, dan
seluruh aturan di atas **tidak berlaku sama sekali di sana**. Tidak ada yang gagal, tidak
ada galat, dan bot tetap menjawab. Itu sebabnya ia bertahan sampai ada yang menyapanya.

**Berkasnya sendiri sudah ada di repo sejak 14 Agustus**, di folder ini, dengan nama ini.
Yang tidak ada cuma langkah menyalinnya, dan tidak satu pun skrip atau dokumen menyebutnya.
Berkas yang hilang membuat orang mencari; berkas yang ada di tempat yang benar membuat orang
berhenti mencari. Kalau menambah berkas ke `deploy/`, tambahkan juga yang memanggilnya.

**Tiga setelan yang harus ikut disamakan**, karena bawaannya berbeda:

```bash
hermes config set memory.memory_enabled false
hermes config set memory.user_profile_enabled false
hermes config set onboarding.seen.busy_input_prompt true
```

Tanpa dua yang pertama, bot menawarkan membuatkan profil pengguna, yang tidak ada
hubungannya dengan penjadwalan sidang.

**Cara memastikan keduanya sama:**

```bash
sha256sum deploy/SOUL-admin.md
gcloud compute ssh sita-admin --zone=asia-southeast2-a   --command="sha256sum /home/LENOVO/.hermes/SOUL.md"
```

Berkasnya sengaja tidak memuat komentar apa pun, supaya repo dan VM identik byte per byte
dan seluruh isinya memang persona.
