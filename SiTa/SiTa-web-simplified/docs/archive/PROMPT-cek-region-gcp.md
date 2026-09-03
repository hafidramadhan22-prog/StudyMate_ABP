# Prompt untuk mengecek region GCP

Salin **seluruh blok di bawah** ke chat lain (atau ke Gemini di konsol GCP), lalu tempel
jawabannya balik ke sini. Yang saya butuhkan cuma tabelnya.

Ini menutup **TANYA-44** dan **risiko R1 di RAB-GCP.md**, satu-satunya risiko yang bisa
membatalkan alasan memilih Jakarta.

---

## Prompt

```
Saya perlu memastikan model mana saja yang benar-benar DILAYANI di region GCP tertentu,
untuk keputusan deployment yang datanya wajib tinggal di Indonesia.

Region yang ditanyakan, urut kepentingan:
  1. asia-southeast2   (Jakarta)   <- ini yang menentukan
  2. asia-southeast1   (Singapura) <- cadangan kalau Jakarta tidak ada

Model yang ditanyakan:
  A. gemini-2.5-flash-lite
  B. gemini-3.1-flash-lite
  C. gemini-3.5-flash-lite
  D. gemma-4-31b-it        (atau Gemma 4 apa pun yang tersedia)

Untuk tiap kombinasi model x region, saya perlu tahu:
  - Tersedia sebagai API terkelola (serverless, tinggal panggil generateContent)?
  - Atau cuma bisa lewat self-deploy ke endpoint sendiri (bayar GPU per jam)?
  - Atau tidak tersedia sama sekali?

Bedanya penting buat saya: API terkelola dibayar per token dan nyaris gratis di volume
saya (72 panggilan setahun), sementara self-deploy berarti GPU menyala terus dan biayanya
puluhan juta rupiah setahun untuk pekerjaan yang sama.

TOLONG JANGAN MENJAWAB DARI INGATAN. Saya butuh jawaban yang bisa saya pertanggungjawabkan
di proposal, jadi:
  - Sebutkan sumbernya, idealnya halaman dokumentasi resmi Google beserta tautannya
  - Sebutkan tanggal informasinya kalau ada
  - Kalau tidak yakin, tulis "TIDAK PASTI" untuk sel itu, jangan ditebak

Balas dalam bentuk tabel ini persis, supaya mudah saya pakai:

| Model | asia-southeast2 (Jakarta) | asia-southeast1 (Singapura) | Sumber |
|---|---|---|---|
| gemini-2.5-flash-lite | terkelola / self-deploy / tidak ada / TIDAK PASTI | ... | tautan |
| gemini-3.1-flash-lite | | | |
| gemini-3.5-flash-lite | | | |
| gemma-4-31b-it | | | |

Lalu tambahkan tiga kalimat di bawah tabelnya:
  1. Kalau SEMUA model di atas tidak ada di Jakarta, apa pilihan terdekat supaya data
     tetap di Indonesia?
  2. Apakah Vertex AI menjamin data yang diproses di region tertentu TIDAK keluar dari
     region itu? Sebutkan halaman kebijakannya kalau ada.
  3. Untuk Gemma di Vertex AI, apakah ada opsi serverless atau memang selalu self-deploy?
```

---

## Kalau kamu mau memastikannya sendiri, ini yang paling pasti

Jawaban dari chat mana pun tetap jawaban dari dokumentasi. Yang benar-benar memutus cuma
mencoba memanggilnya di project sendiri. Buka **Cloud Shell** lewat ikon `>_` di kanan
atas konsol GCP, lalu:

```bash
PROJECT=$(gcloud config get-value project)

for M in gemini-2.5-flash-lite gemini-3.1-flash-lite gemini-3.5-flash-lite; do
  for R in asia-southeast2 asia-southeast1; do
    KODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
      -H "Authorization: Bearer $(gcloud auth print-access-token)" \
      -H "Content-Type: application/json" \
      "https://$R-aiplatform.googleapis.com/v1/projects/$PROJECT/locations/$R/publishers/google/models/$M:generateContent" \
      -d '{"contents":[{"role":"user","parts":[{"text":"halo"}]}]}')
    printf "%-24s %-18s %s\n" "$M" "$R" "$KODE"
  done
done
```

Cara membacanya:

| Kode | Artinya |
|---|---|
| **200** | Dilayani di region itu. Selesai, pertanyaannya tertutup |
| **404** | Model tidak ada di region itu |
| **403** | Ada, tapi izin atau API-nya belum diaktifkan. Bukan jawaban "tidak ada" |
| **400** | Biasanya soal bentuk permintaan, bukan soal region |

**403 jangan dibaca sebagai tidak tersedia.** Kalau muncul, aktifkan dulu
`aiplatform.googleapis.com` di project itu lalu ulangi.

Gemma tidak ikut di skrip ini karena jalurnya berbeda: model terbuka biasanya dipasang ke
endpoint sendiri, bukan dipanggil lewat `publishers/google`. Itu justru bagian yang perlu
dipastikan dari pertanyaan nomor 3 di prompt.

---

## Kenapa ini penting, supaya jawabannya tidak salah dipakai

**Kalau Jakarta ADA:** argumen residensi data berdiri, RAB-GCP.md bagian 5.2 berlaku apa
adanya, biaya model Rp 7.037 setahun.

**Kalau Jakarta TIDAK ADA:** ada tiga jalan, dan ketiganya perlu diputuskan orang, bukan
oleh saya:

1. **Singapura** dengan penjelasan tertulis kenapa data keluar Indonesia
2. **Self-deploy model terbuka di Jakarta**, sekitar Rp 32 juta setahun untuk GPU yang
   menganggur 99,99% waktunya
3. **`NLU_OFFLINE=1`**, Rp 0, tidak ada apa pun yang keluar dari mesin. 81,8% jawaban
   dosen tetap terurai penuh oleh parser aturan, sisanya diminta menulis ulang dengan
   tanggal yang jelas

**Soal Gemma yang kamu sebut lebih murah**, satu hal yang perlu dipastikan lebih dulu dan
itu sebabnya pertanyaan nomor 3 ada di prompt: **Gemma lebih murah per token, tapi kalau
di Vertex AI ia hanya bisa self-deploy, "lebih murah" itu berbalik total.** Rp 32 juta
setahun untuk GPU menyala lawan Rp 7 ribu untuk API terkelola, dan pekerjaannya sama
persis. Harga per token cuma berarti kalau modelnya memang dibayar per token.

Ini juga sebabnya `gemma-4-31b-it` menarik di bake-off (menyamai 52/52, nol karangan, 2,5x
lebih murah per token) tapi **belum tentu menang di dunia nyata.**
