# Cek langsung ke GCP, bukan ke dokumentasi

Untuk Iqbal. Berkas ini dari nol: gcloud belum ada di laptop ini, jadi dimulai dari
memasangnya.

---

## 0. Pasang gcloud

**Docker tidak perlu dipasang**, sekarang maupun nanti waktu deploy. `gcloud builds
submit` membangun image di server Google, bukan di laptop, jadi satu-satunya yang perlu
ada di sini gcloud.

winget sudah ada di laptop ini (v1.29.280), jadi ini cara yang paling sedikit langkahnya.
Jalankan di **PowerShell**:

```powershell
winget install --id Google.CloudSDK --accept-package-agreements --accept-source-agreements
```

Sesudah selesai, **tutup semua terminal lalu buka yang baru.** PATH cuma dibaca saat
terminal dibuka, jadi di jendela yang sudah terbuka `gcloud` akan tetap dianggap tidak ada
walaupun pemasangannya berhasil. Ini penyebab paling sering orang mengira instalasinya
gagal.

Kalau winget bermasalah, pemasang manualnya ada di
<https://cloud.google.com/sdk/docs/install> (Windows 64-bit, laptop ini AMD64). Python
tidak perlu dipasang terpisah, pemasangnya sudah membawa sendiri.

### Pastikan sudah terpasang

```powershell
gcloud version
```

Harus menyebut `Google Cloud SDK` dengan nomor versinya. Kalau yang keluar
`'gcloud' is not recognized`, terminalnya belum dibuka ulang.

### Pakai Git Bash, bukan PowerShell, untuk langkah selanjutnya

Perintah di bawah memakai loop dan `$(...)` gaya bash, dan itu **error di PowerShell**.
Git Bash sudah ada di laptop ini, dan gcloud bisa dipanggil dari sana. Klik kanan di folder
mana pun, **Git Bash Here**, lalu lanjutkan.

### Dari folder mana

Untuk pengecekan di berkas ini **tidak berpengaruh**: tidak satu pun perintahnya menyentuh
berkas di folder tempat kamu berdiri. Tapi berdiri di folder repo sejak awal supaya tidak
pindah-pindah nanti:

```bash
cd /c/KPINTERNAL/paket/repo/sita
```

Alasannya baru muncul di tahap deploy. `gcloud builds submit` mengirim **isi folder tempat
kamu berdiri** ke server Google, dan `.dockerignore` yang menyaringnya ada di dalam `sita`.
Dijalankan dari `repo` yang satu tingkat di atas, penyaring itu tidak berlaku dan yang
terkirim termasuk `Dosen FIF 2025.xlsx`, `Test Sijadwal.xlsx`, dan `hermes-test/`.

---

## 1. Masuk pakai akun yang mana

```bash
gcloud auth login          # membuka browser, pilih akunnya di sana
```

**Bukan akun Telkom.** Telkom memakai Microsoft, jadi `@student.telkomuniversity.ac.id`
bukan identitas Google dan tidak bisa dipakai masuk ke GCP kecuali ada yang sengaja
mendaftarkannya sebagai akun Google.

Yang dipakai **akun Google yang alamatnya dimasukkan Pak Rifki ke IAM project itu**,
kemungkinan besar Gmail pribadi. Tanyakan alamat persisnya, jangan ditebak: kalau masuk
dengan akun yang salah, gejalanya bukan penolakan melainkan project-nya **tidak muncul
sama sekali**, dan itu mudah sekali dibaca sebagai project-nya belum dibuat.

Sesudah browsernya selesai, pastikan:

```bash
gcloud auth list                 # akun yang aktif, harus yang diberi role
gcloud projects list             # project-nya harus kelihatan di sini
```

Kalau daftarnya kosong, yang kurang perannya, bukan perintahnya.

Yang dijawab berkas ini tiga risiko di `RAB-GCP.md`: R1 (model mana yang benar-benar ada
di region mana), R2 (akselerator di Jakarta), dan R3 (harga sungguhan, bukan asumsi +30%).

**Kenapa ini lebih kuat daripada dokumentasi.** Dokumentasi menjelaskan niat, dan halaman
yang belum diperbarui tetap terbaca meyakinkan. Panggilan API menjawab keadaan: `200`
berarti model itu betul-betul melayani permintaan dari project kamu di region itu, hari
ini. Itu bukti yang bisa ditaruh di proposal.

---

## 2. Pilih project dan nyalakan API-nya

**Tidak perlu menunggu Pak Rifki menyebutkan id-nya.** Kalau akunmu sudah diberi peran,
id-nya bisa dilihat sendiri:

```bash
gcloud projects list
```

Hasilnya tiga kolom. Yang dipakai **`PROJECT_ID`**, bukan `NAME`:

```
PROJECT_ID              NAME                          PROJECT_NUMBER
gov-business-fif-4821   Government and Business FIF   482100000000
```

Ini yang paling sering keliru: "Government and Business FIF" itu **nama**, dan
`gcloud config set project` dengan nama akan ditolak. Yang disalin kolom paling kiri.

Lalu, satu baris satu-satu, tekan Enter tiap baris:

```bash
gcloud config set project gov-business-fif-4821    # ganti dengan PROJECT_ID milikmu
gcloud services enable aiplatform.googleapis.com   # agak lama, tunggu sampai selesai
P=$(gcloud config get-value project)
echo "project: $P"
```

Baris ketiga dan keempat berpasangan: yang ketiga menyimpan id-nya ke variabel `P`, yang
keempat memastikan isinya benar. `P` dipakai perintah-perintah berikutnya, jadi kalau
`echo` menampilkan kosong, jangan diteruskan.

**`P` hilang kalau Git Bash ditutup.** Kalau jendelanya sempat tertutup di tengah jalan,
jalankan ulang baris ketiga saja sebelum melanjutkan.

Menempel ke Git Bash: **klik kanan**, atau `Shift + Insert`. `Ctrl + V` tidak jalan di
sana.

`gcloud services enable` perlu karena **403 bukan jawaban**. 403 artinya API-nya belum
dinyalakan di project itu, bukan modelnya tidak ada, dan membaca 403 sebagai "tidak ada"
akan menutup pertanyaan dengan kesimpulan yang salah.

---

## 3. R1, model mana yang dilayani di region mana

Ini yang paling menentukan. Kalau hasilnya membenarkan bacaanmu, seluruh alasan memilih
Jakarta harus ditulis ulang, bukan sekadar diberi catatan kaki.

```bash
for LOK in asia-southeast2 asia-southeast1; do
  for M in gemini-2.5-flash-lite gemini-3.5-flash-lite gemini-3.1-flash-lite \
           gemini-2.5-flash gemini-3.5-flash; do
    K=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
      -H "Authorization: Bearer $(gcloud auth print-access-token)" \
      -H "Content-Type: application/json" \
      "https://$LOK-aiplatform.googleapis.com/v1/projects/$P/locations/$LOK/publishers/google/models/$M:generateContent" \
      -d '{"contents":[{"role":"user","parts":[{"text":"halo"}]}]}')
    printf "%-18s %-24s %s\n" "$LOK" "$M" "$K"
  done
done
```

Cara membacanya:

| Kode | Artinya |
|---|---|
| `200` | Ada, dan melayani project kamu di region itu. Pertanyaannya tertutup |
| `404` | Tidak ada di region itu. Ini jawaban yang sah, bukan kegagalan perintah |
| `403` | API belum dinyalakan atau izinmu kurang. **Bukan jawaban**, ulangi langkah 0 |
| `429` | Kuota. Tunggu sebentar lalu ulangi baris itu saja |

Yang dicari: adakah **satu saja** `200` di baris `asia-southeast2`.

---

## 4. R2, akselerator di Jakarta

Menentukan apakah jalur "jalankan model sendiri di Jakarta" masih hidup.

```bash
gcloud compute accelerator-types list \
  --filter="zone~asia-southeast2" --format="table(name,zone)"
```

Kalau yang keluar cuma T4, jalur itu tutup untuk model 31B: T4 16 GB tidak cukup, dan
memaksakannya berarti model yang jauh lebih kecil dengan mutu yang belum diukur sama
sekali.

---

## 5. Layanan lain memang ada di Jakarta

```bash
gcloud run regions list --filter="name~asia-southeast2"
gcloud sql tiers list --format="table(tier,RAM,Disk)" | head
```

Kalau Cloud Run tidak ada di Jakarta, seluruh rencana deploy pindah region, jadi ini
diperiksa sebelum apa pun dibangun, bukan sesudah.

---

## 6. R3, harga sungguhan

Angka di RAB sekarang harga daftar ditambah **asumsi** +30% untuk Jakarta. Ini
menggantikannya dengan angka dari Google sendiri.

> **Bagian ini kemungkinan gagal, dan itu wajar.** Role Editor berlaku di *project*,
> sedangkan billing itu obyek terpisah dengan izinnya sendiri. Jadi langkah 3 sampai 5
> jalan dengan Editor, sementara `gcloud billing accounts list` bisa menjawab kosong atau
> ditolak. Kalau begitu, lewati saja dan bilang ke saya; harga tetap bisa diambil dari
> Pricing Calculator, cuma tidak sekuat angka dari katalog.

```bash
gcloud billing accounts list

curl -s -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://cloudbilling.googleapis.com/v1/services?pageSize=200" \
  | grep -B2 -i "Cloud SQL\|Cloud Run"
```

Ambil `serviceId` Cloud SQL dari hasil di atas, lalu:

```bash
curl -s -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://cloudbilling.googleapis.com/v1/services/SERVICE_ID/skus?currencyCode=IDR&pageSize=500" \
  | grep -i -A6 "asia-southeast2"
```

Lebih repot daripada perintah-perintah sebelumnya, dan boleh dilewati kalau sedang buru-buru.
Bedanya cuma antara angka bertanda **[HARGA]** yang belum diverifikasi dan angka yang bisa
dipertahankan kalau ada yang bertanya dari mana.

---

## Kalau macet

| Yang muncul | Artinya | Yang dilakukan |
|---|---|---|
| `'gcloud' is not recognized` | Terminalnya dibuka sebelum gcloud terpasang | Tutup semua terminal, buka baru |
| `syntax error near unexpected token` atau `for : The term...` | Perintah bash dijalankan di PowerShell | Pindah ke Git Bash |
| `gcloud projects list` kosong | Akunnya belum diberi peran, atau salah akun | `gcloud auth list`, cocokkan dengan alamat yang diberi Pak Rifki |
| `403` waktu memanggil model | API belum dinyalakan atau peran kurang | Ulangi langkah 2, lalu coba satu baris saja |
| `404` waktu memanggil model | **Ini jawaban, bukan kegagalan** | Catat, lanjut ke baris berikutnya |
| `429` | Kena kuota | Tunggu sebentar, ulangi baris itu saja |
| `PERMISSION_DENIED` di billing | Editor tidak mencakup billing | Lewati langkah 6, bilang ke saya |
| Browser tidak terbuka saat `auth login` | Biasa di sebagian mesin | Pakai `gcloud auth login --no-launch-browser`, salin tautannya sendiri |

Yang perlu ditekankan satu: **`404` itu hasil yang sah.** Kalau seluruh baris
`asia-southeast2` menjawab 404, bukan berarti perintahnya salah, melainkan pertanyaannya
sudah terjawab dan jawabannya tidak seperti yang kita harapkan.

---

## Sesudah dijalankan

Tempel hasilnya apa adanya, termasuk yang `404`. Yang saya kerjakan dari situ:

- `RAB-GCP.md` bagian 8b diisi jawaban, dan R1 sampai R3 ditutup atau diubah
- Kalau Jakarta memang kosong, bagian 5.2 ditulis ulang: aplikasi tetap Jakarta, model
  dipanggil ke Singapura, dan batas klaim residensinya ditulis terang. Yang dikirim ke
  model kalimat dosen apa adanya. **Kami TIDAK menambahkan nama, kode, maupun NIM**,
  tapi diukur 14 Agustus dari 3.905 jawaban sungguhan, **4,3% di antaranya memang
  memuat NIM dan nama mahasiswa karena dosennya sendiri menuliskannya**. Itu yang
  harus disebut, bukan versi yang lebih enak didengar
- Model NLU berganti ke yang benar-benar ada, dan **angkanya diukur ulang**. Patokan
  sekarang, termasuk 52/52 pilihan alat, diukur pada flash-lite lewat OpenRouter.
  Mengutipnya untuk model lain persis kesalahan yang dokumen proyek ini berkali-kali
  peringatkan
