> ⚠️ DRAFT ANGGOTA J8 — bagus di intent branching (INFO_KETERSEDIAAN/MEET_SPESIFIK/SIDANG_TA/AMBIGU) & anti-halusinasi, TAPI ada 4 hal yang harus diperbaiki sebelum diadopsi: (1) LLM harus Qwen3 lokal, bukan Hermes/OpenRouter (on-prem non-negotiable); (2) bot TIDAK boleh slot-check/booking/verifikasi KK sendiri — itu wilayah Judul 4/3, bot cuma ekstrak+konfirmasi+teruskan via n8n; (3) HITL hilang di cabang MEET_SPESIFIK — wajib di semua cabang; (4) identitas = one-time account linking (telegram_user_id ↔ dosen_id via web), bukan login per session. Poin-poin ini sudah dimasukkan ke prompts/prompt-judul8.md.

# Workflow Sistem Penjadwalan Meeting Dosen via Telegram
### Menggunakan Hermes (Nous Research) + n8n

---

## 1. Ringkasan Sistem

Sistem ini menerima pesan bebas (natural language) dari Telegram, misalnya:

> "Saya bisa meet besok jam 11-15 dengan dosen FKI"

lalu memprosesnya melalui **3 agen** yang saling terhubung dalam satu pipeline **n8n**, dengan **Hermes** (model Nous Research, dijalankan via Ollama/vLLM/OpenRouter) berperan sebagai "otak" NLU, klasifikasi intent, dan reasoning di Agen 1 & Agen 3, sedangkan Agen 2 lebih banyak berupa logika deterministik (crab fit style) yang dieksekusi oleh node Code di n8n.

Sistem juga menangani:
- **Banyak hari & banyak rentang waktu** dalam satu pesan (lihat Bagian 4).
- **Tiga jenis intent berbeda** — info ketersediaan, meet dengan orang spesifik, dan sidang Tugas Akhir — yang masing-masing punya alur cabang sendiri (lihat Bagian 5).

### Tools yang Digunakan

| Kebutuhan | Tools |
|---|---|
| Orkestrasi workflow | **n8n** (self-hosted / n8n cloud) |
| LLM ekstraksi, klasifikasi & reasoning | **Hermes 3/4 (Nous Research)** via Ollama / vLLM / OpenRouter API |
| Chat interface | **Telegram Bot API** (Telegram Trigger + Inline Keyboard untuk klarifikasi) |
| Cek jadwal | **Google Calendar API** (Free/Busy) + logika **Crab Fit-style** (interval overlap) |
| Penyimpanan data dosen, KK, ketersediaan, dan histori | **Google Sheets** / **PostgreSQL** / **Airtable** |
| Autentikasi/login dosen | **Google Workspace OAuth2** (n8n Google OAuth2 credential) |
| Validasi kode KK | Lookup table di Sheets/DB |
| Notifikasi hasil | Telegram Bot (Send Message / Inline Keyboard node) |

---

## 2. Diagram Alur Umum (High-Level)

```mermaid
flowchart TD
    A[User kirim pesan Telegram] --> B[Telegram Trigger - n8n]
    B --> C{Login Google Workspace valid?}
    C -- Tidak --> C1[Kirim link OAuth2 Google Login] --> END1[Stop]
    C -- Ya --> D[AGEN 1: Hermes - Ekstraksi Multi-Slot + Klasifikasi Intent]
    D --> S{Switch: intent}
    S -- INFO_KETERSEDIAAN --> R1[Cabang 1: Simpan Ketersediaan]
    S -- MEET_SPESIFIK --> R2[Cabang 2: Meet Orang Spesifik]
    S -- SIDANG_TA --> R3[Cabang 3: Sidang TA - Full Pipeline]
    S -- AMBIGU --> R4[Minta Klarifikasi via Inline Keyboard]
```

Detail tiap cabang ada di **Bagian 5**. Detail struktur data multi-slot ada di **Bagian 4**.

---

## 3. Detail Setiap Agen dalam n8n

### AGEN 1 — Ekstraksi, Multi-Slot Parsing & Klasifikasi Intent

**Tujuan:** Mengubah kalimat bebas (yang bisa memuat banyak hari/rentang waktu, dan tujuan berbeda-beda) menjadi data terstruktur (JSON), sekaligus menentukan intent user.

**Node n8n:**
1. `Telegram Trigger` — menangkap pesan masuk.
2. `HTTP Request (Hermes API)` — memanggil endpoint Hermes (Ollama `/api/chat` atau OpenRouter `/v1/chat/completions`) dengan *system prompt* ekstraksi + klasifikasi intent, output dipaksa JSON.
3. `Code (JavaScript)` — parsing output Hermes, menghitung tanggal absolut untuk tiap `hari_relatif` yang disebut (lihat Bagian 4).
4. `Switch Node` — mem-branch alur berdasarkan `intent` (lihat Bagian 5).

**System Prompt Hermes (Agen 1 — gabungan ekstraksi multi-slot + klasifikasi intent):**
```
Kamu adalah asisten ekstraksi jadwal & klasifikasi intent. Dari kalimat user:

1. Ekstrak SEMUA hari dan rentang waktu yang disebutkan, meskipun lebih dari satu
   hari atau lebih dari satu rentang waktu per hari.
2. Klasifikasikan intent ke salah satu dari:
   - "INFO_KETERSEDIAAN": user hanya memberi tahu jadwal kosongnya, tanpa
     menyebut ingin meeting dengan siapa/tujuan apa.
   - "MEET_SPESIFIK": user ingin bertemu dengan orang/dosen tertentu, bukan
     untuk keperluan sidang/Tugas Akhir (biasanya menyebut nama orang).
   - "SIDANG_TA": user ingin membuat janji terkait Tugas Akhir/sidang,
     biasanya menyebut kelompok keahlian (KK), topik TA, "sidang", atau
     "bimbingan TA".
   - "AMBIGU": jika intent tidak jelas.

Keluarkan HANYA JSON dengan format:
{
  "intent": "...",
  "slots": [
    {
      "hari_relatif": "...",
      "rentang_waktu": [{"mulai": "HH:MM", "selesai": "HH:MM"}]
    }
  ],
  "target_person": "... atau null",
  "tujuan_meeting": "... atau null",
  "kode_kk_terduga": "... atau null"
}

Jika ada waktu ambigu (misal "jam 1-2" tanpa AM/PM), tambahkan field
"catatan_ambigu" pada rentang tersebut dan asumsikan jam kerja (08.00-17.00)
kecuali konteks menyatakan malam. Jangan menebak target_person/tujuan_meeting/
kode_kk_terduga jika tidak disebut user — isi null.
```

**Contoh Output (untuk "Saya bisa meet besok jam 11-15 dengan dosen FKI"):**
```json
{
  "intent": "SIDANG_TA",
  "slots": [
    {
      "hari_relatif": "besok",
      "rentang_waktu": [{ "mulai": "11:00", "selesai": "15:00" }]
    }
  ],
  "target_person": null,
  "tujuan_meeting": "FKI",
  "kode_kk_terduga": "KK-FKI"
}
```

**Node Code (hitung tanggal absolut per slot, mendukung hari & "besok/lusa"):**
```javascript
const hariMap = { minggu: 0, senin: 1, selasa: 2, rabu: 3, kamis: 4, jumat: 5, sabtu: 6 };
const relatifMap = { "hari ini": 0, "besok": 1, "lusa": 2 };
const today = new Date();

const slotsWithDate = $json.slots.map(slot => {
  const key = slot.hari_relatif.toLowerCase();
  let d = new Date(today);

  if (key in relatifMap) {
    d.setDate(d.getDate() + relatifMap[key]);
  } else if (key in hariMap) {
    const targetDay = hariMap[key];
    const currentDay = today.getDay();
    let diff = (targetDay - currentDay + 7) % 7;
    if (diff === 0) diff = 7; // asumsikan minggu depan jika hari yang sama sudah lewat
    d.setDate(d.getDate() + diff);
  }

  return { ...slot, tanggal_absolut: d.toISOString().split('T')[0] };
});

return [{ json: { ...$json, slots: slotsWithDate } }];
```

Setelah itu, `tujuan_meeting`/`target_person`/`kode_kk_terduga` dicocokkan ke tabel dosen (Google Sheets/DB) sesuai kebutuhan tiap cabang — lihat Bagian 5.

---

### AGEN 2 — Pengecekan Jadwal Kosong (Crab Fit Style, Multi-Slot)

**Tujuan:** Menentukan slot mana saja (dari kemungkinan banyak hari & rentang waktu) yang bentrok dengan jadwal pihak terkait — bisa dosen tunggal (Cabang 2) atau seluruh anggota KK (Cabang 3).

**Node n8n:**
1. `Google Calendar - Get Free/Busy` (atau query tabel `jadwal_dosen`) untuk pihak terkait pada setiap `tanggal_absolut` yang muncul di `slots`.
2. `Code (JavaScript)` — loop per hari, per rentang waktu:
   ```javascript
   function overlap(aS, aE, bS, bE) { return aS < bE && bS < aE; }

   const results = [];
   for (const slot of $json.slots) {
     const busySlots = getJadwal(slot.tanggal_absolut); // dari Calendar/DB
     for (const rentang of slot.rentang_waktu) {
       const conflicts = busySlots.filter(b =>
         overlap(rentang.mulai, rentang.selesai, b.start, b.end)
       );
       results.push({
         tanggal: slot.tanggal_absolut,
         rentang,
         bentrok: conflicts.length > 0,
         detail_bentrok: conflicts
       });
     }
   }

   return [{ json: { ...$json, hasil_pengecekan: results } }];
   ```
3. `IF Node` — jika **semua** slot bentrok, panggil Hermes untuk menyusun slot alternatif dan kirim ke Telegram (hentikan alur). Jika **ada minimal satu** slot yang `bentrok: false`, lanjutkan ke langkah berikutnya sesuai cabang (langsung booking, atau ke Agen 3 khusus Cabang 3), atau kirim daftar slot kosong via Telegram Inline Keyboard agar user memilih salah satu jika lebih dari satu slot tersedia.

> Catatan: Reimplementasi logika Crab Fit secara internal (bukan integrasi API resmi Crab Fit) dikombinasikan dengan Google Calendar Free/Busy sebagai sumber data riil terbukti lebih stabil untuk dijalankan di n8n.

---

### AGEN 3 — Verifikasi Jadwal Sidang & Validasi Kode KK

**Hanya dijalankan untuk intent `SIDANG_TA`** (lihat Bagian 5, Cabang 3). Untuk `MEET_SPESIFIK`, agen ini **dilewati sepenuhnya** karena tidak ada urusan kode KK/sidang.

**Tujuan:** Verifikasi akhir sebelum jadwal disimpan permanen — memastikan tidak ada bentrok dari hasil Agen 2, dan memastikan kode KK benar.

**Node n8n:**
1. `Code` — re-check final: bandingkan ulang hasil Agen 2 (double-check race condition, misal ada booking lain masuk di antara proses).
2. `HTTP Request (Hermes API)` — Hermes memverifikasi konsistensi semantik (misalnya: apakah "FKI" yang dimaksud user memang cocok dengan `kode_kk_valid` hasil lookup, atau ada ambiguitas nama KK yang mirip).

**System Prompt Hermes (Agen 3):**
```
Kamu adalah verifikator jadwal sidang. Diberikan data berikut, periksa:
1. Apakah kode_kk_terduga cocok dengan kode_kk_valid di database (izinkan sedikit variasi penulisan)?
2. Apakah ada minimal satu slot dengan status bentrok = false?
Jika semua valid, balas JSON: {"status": "APPROVED", "slot_terpilih": {...}}
Jika tidak, balas JSON: {"status": "REJECTED", "alasan": "..."}
```
3. `IF Node` —
   - `APPROVED` → lanjut ke node `Google Calendar - Create Event` + `Insert row ke DB jadwal` + `Telegram Send Message` (konfirmasi ke dosen & mahasiswa).
   - `REJECTED` → `Telegram Send Message` (jelaskan alasan penolakan, misal kode KK tidak ditemukan atau ambigu).

---

## 4. Struktur JSON untuk Banyak Hari & Banyak Rentang Waktu

Contoh input: *"saya bisa senin jam 9-12, 15-17 lalu selasa jam 1-2, jam 19-22"*.

Output Agen 1 menggunakan struktur **nested per hari**, karena lebih mudah divalidasi/dijelaskan ke user via Telegram, dan memudahkan Agen 2 melakukan crab fit **per hari**:

```json
{
  "intent": "SIDANG_TA",
  "slots": [
    {
      "hari_relatif": "senin",
      "tanggal_absolut": "2026-07-20",
      "rentang_waktu": [
        { "mulai": "09:00", "selesai": "12:00" },
        { "mulai": "15:00", "selesai": "17:00" }
      ]
    },
    {
      "hari_relatif": "selasa",
      "tanggal_absolut": "2026-07-21",
      "rentang_waktu": [
        { "mulai": "13:00", "selesai": "14:00", "catatan_ambigu": "user menulis 'jam 1-2', diasumsikan siang" },
        { "mulai": "19:00", "selesai": "22:00" }
      ]
    }
  ],
  "target_person": null,
  "tujuan_meeting": "FKI",
  "kode_kk_terduga": "KK-FKI"
}
```

**Alternatif format** (flat ISO datetime ranges) — lebih portable ke Google Calendar API dan mudah di-sort/merge, cocok dipakai sebagai representasi internal setelah konversi dari format nested di atas:

```json
{
  "availability": [
    { "start": "2026-07-20T09:00:00+07:00", "end": "2026-07-20T12:00:00+07:00" },
    { "start": "2026-07-20T15:00:00+07:00", "end": "2026-07-20T17:00:00+07:00" },
    { "start": "2026-07-21T13:00:00+07:00", "end": "2026-07-21T14:00:00+07:00" },
    { "start": "2026-07-21T19:00:00+07:00", "end": "2026-07-21T22:00:00+07:00" }
  ]
}
```

**Rekomendasi:** pakai struktur *nested per hari* sebagai output Agen 1, lalu konversi ke *ISO datetime ranges* di satu node Code sebelum masuk ke Agen 2 — mendapat manfaat dari kedua format tanpa harus memilih salah satu.

---

## 5. Penanganan Perbedaan Intent (Percabangan Alur)

Bukan semua pesan butuh pipeline penuh sampai Agen 3. Field `intent` dari Agen 1 menentukan cabang mana yang dijalankan.

```mermaid
flowchart TD
    D[AGEN 1: Hermes Ekstraksi Multi-Slot + Klasifikasi Intent] --> S{Switch: intent}

    S -- INFO_KETERSEDIAAN --> P1[Simpan slots ke DB ketersediaan_dosen]
    P1 --> P1a[Balas: 'Jadwal kosong dicatat'] --> ENDA[Selesai]

    S -- MEET_SPESIFIK --> P2[Lookup target_person ke DB dosen/pegawai]
    P2 --> AG2A[AGEN 2: Cek Bentrok vs jadwal target_person saja]
    AG2A --> IF1{Ada slot tidak bentrok?}
    IF1 -- Tidak --> P2b[Tawarkan alternatif slot] --> ENDB[Selesai]
    IF1 -- Ya --> P2c[Create Calendar Event + Konfirmasi] --> ENDC[Selesai]

    S -- SIDANG_TA --> P3[Lookup kode_kk_terduga -> daftar dosen KK terkait]
    P3 --> AG2B[AGEN 2: Cek Bentrok vs semua dosen di KK]
    AG2B --> IF2{Ada slot tidak bentrok?}
    IF2 -- Tidak --> P3b[Alternatif slot] --> ENDD[Selesai]
    IF2 -- Ya --> AG3[AGEN 3: Verifikasi Sidang + Validasi Kode KK]
    AG3 --> IF3{Approved?}
    IF3 -- Ya --> P3c[Create Event + Simpan DB + Konfirmasi] --> ENDE[Selesai]
    IF3 -- Tidak --> P3d[Tolak + jelaskan alasan] --> ENDF[Selesai]

    S -- AMBIGU --> Q[Kirim Inline Keyboard: Sidang TA / Ketemu Dosen / Cuma Info Jadwal] --> ENDG[Selesai]
```

| Intent | Contoh Kalimat | Agen 2 (cek bentrok) | Agen 3 (verifikasi + KK) | Aksi Akhir |
|---|---|---|---|---|
| `INFO_KETERSEDIAAN` | "saya kosong senin jam 9-12" | Tidak perlu | Tidak perlu | Simpan ke tabel `ketersediaan_dosen`, tanpa membuat event kalender |
| `MEET_SPESIFIK` | "saya bisa ketemu Pak Budi besok jam 10" | Perlu, hanya vs jadwal 1 orang (`target_person`) | **Dilewati** | Langsung buat event kalender jika ada slot tidak bentrok |
| `SIDANG_TA` | "saya bisa meet besok jam 11-15 dengan dosen FKI" | Perlu, vs semua dosen di KK terkait | **Wajib** | Buat event + simpan histori sidang setelah approved |
| `AMBIGU` | "besok jam 10 ya" (tanpa konteks jelas) | - | - | Minta klarifikasi via Inline Keyboard, jangan menebak |

### Detail Tiap Cabang

**Cabang 1 — `INFO_KETERSEDIAAN`:**
- Node `Insert Row` ke tabel `ketersediaan_dosen` (kolom: dosen_id, tanggal, mulai, selesai).
- Tidak memanggil Google Calendar Create Event, karena belum tentu ada meeting — data ini jadi referensi untuk pengecekan bentrok di masa depan.
- Balasan Telegram singkat, misal: "Oke, jadwal kosongmu Senin 09.00–12.00 & 15.00–17.00 sudah dicatat."

**Cabang 2 — `MEET_SPESIFIK`:**
- Node `Lookup Person`: cari `target_person` di tabel dosen/pegawai (fuzzy match nama, karena user bisa menulis "Pak Budi" vs nama lengkap).
- Jika match ganda/ambigu → kirim Telegram Inline Keyboard berisi kandidat nama agar user memilih, alih-alih Hermes menebak.
- Agen 2 cukup cek bentrok terhadap **satu** kalender (`target_person`).
- Tidak ada pengecekan kode KK → **Agen 3 di-skip sepenuhnya**, langsung buat event jika ada slot yang tidak bentrok.

**Cabang 3 — `SIDANG_TA`:**
- Alur penuh Agen 1 → 2 → 3 seperti dijelaskan di Bagian 3.
- Tambahan validasi di Agen 3: pastikan `tujuan_meeting`/`kode_kk_terduga` benar-benar terkait KK yang valid, bukan sekadar nama orang biasa.

**Cabang `AMBIGU`:**
- Tidak diteruskan ke Agen 2/3 sama sekali.
- Kirim Telegram Inline Keyboard, contoh tombol: `[Sidang TA]` `[Ketemu Dosen]` `[Cuma Info Jadwal]`, supaya user tinggal klik tanpa mengetik ulang, dan hasil klik dipakai untuk mengisi `intent` secara manual sebelum melanjutkan alur.

### Saran Tambahan untuk Intent Handling
- **Validasi field wajib per intent** sebelum lanjut node berikutnya: kalau `intent = SIDANG_TA` tapi `kode_kk_terduga` kosong/null, jangan lanjut ke Agen 2 — minta klarifikasi kode KK dulu. Ini mencegah Hermes "mengarang" data yang tidak disebut user.
- **Log semua `intent` yang dihasilkan** ke tabel audit terpisah, berguna untuk evaluasi/fine-tuning prompt Hermes jika ditemukan salah klasifikasi.

---

## 6. Tabel Ringkasan Node n8n End-to-End

| # | Node | Jenis Node | Fungsi |
|---|---|---|---|
| 1 | Telegram Trigger | Trigger | Terima pesan masuk |
| 2 | Google OAuth2 Check | IF / HTTP Request | Verifikasi login Google Workspace dosen |
| 3 | Hermes - Ekstraksi + Klasifikasi Intent (Agen 1) | HTTP Request | Ekstrak multi-slot tanggal/waktu + tentukan intent |
| 4 | Hitung Tanggal per Slot | Code | Konversi "besok/senin/dst" ke tanggal absolut untuk tiap slot |
| 5 | Switch Intent | Switch | Percabangan ke Cabang 1/2/3/Ambigu |
| 6a | Insert Ketersediaan (Cabang 1) | Sheets/DB | Simpan slot kosong tanpa booking |
| 6b | Lookup Person (Cabang 2) | Sheets/DB Query | Cocokkan `target_person` |
| 6c | Lookup Tujuan Meeting (Cabang 3) | Sheets/DB Query | Cocokkan tujuan meeting → kode KK & dosen terkait |
| 7 | Get Free/Busy | Google Calendar | Ambil jadwal pihak terkait |
| 8 | Crab Fit Logic Multi-Slot (Agen 2) | Code | Deteksi bentrok per hari & per rentang waktu |
| 9 | IF Ada Slot Kosong? | IF | Percabangan alur |
| 10 | Hermes - Saran Alternatif | HTTP Request | Susun slot alternatif jika semua bentrok |
| 11 | Hermes - Verifikasi (Agen 3, khusus Cabang 3) | HTTP Request | Validasi akhir + cek kode KK |
| 12 | IF Approved? | IF | Percabangan alur (khusus Cabang 3) |
| 13 | Create Google Calendar Event | Google Calendar | Simpan jadwal final (Cabang 2 & 3) |
| 14 | Insert DB Jadwal | Postgres/Sheets | Simpan histori jadwal |
| 15 | Telegram Send Message / Inline Keyboard | Telegram | Kirim konfirmasi, klarifikasi, atau penolakan |

---

## 7. Contoh Payload Antar-Agen (End-to-End, Kasus SIDANG_TA)

```json
{
  "input_mentah": "Saya bisa meet besok jam 11-15 dengan dosen FKI",
  "agen1_output": {
    "intent": "SIDANG_TA",
    "slots": [
      {
        "hari_relatif": "besok",
        "tanggal_absolut": "2026-07-15",
        "rentang_waktu": [{ "mulai": "11:00", "selesai": "15:00" }]
      }
    ],
    "target_person": null,
    "tujuan_meeting": "FKI",
    "kode_kk_terduga": "KK-FKI",
    "dosen_id": ["D001", "D004"]
  },
  "agen2_output": {
    "hasil_pengecekan": [
      {
        "tanggal": "2026-07-15",
        "rentang": { "mulai": "11:00", "selesai": "15:00" },
        "bentrok": false,
        "detail_bentrok": []
      }
    ]
  },
  "agen3_output": {
    "status": "APPROVED",
    "kode_kk_valid": "KK-FKI",
    "slot_terpilih": { "tanggal": "2026-07-15", "mulai": "11:00", "selesai": "15:00" }
  }
}
```

---

## 8. Penanganan Error & Fallback

- **Login gagal / token Google Workspace expired** → n8n redirect ke ulang OAuth2, workflow berhenti sementara.
- **Hermes gagal mengembalikan JSON valid** → node `Code` melakukan retry dengan prompt "ulangi dalam format JSON murni", maksimal 2x percobaan sebelum fallback ke pesan error ke user.
- **Intent = AMBIGU** → jangan diteruskan ke Agen 2/3, kirim Inline Keyboard untuk klarifikasi.
- **Tidak ditemukan kode KK yang cocok (Cabang 3)** → Agen 3 mengembalikan `REJECTED`, sistem meminta user klarifikasi nama KK.
- **`target_person` ambigu/ganda (Cabang 2)** → kirim Inline Keyboard berisi kandidat nama, jangan menebak otomatis.
- **Semua slot bentrok** → Agen 2 memicu Hermes menyusun 2–3 alternatif slot terdekat sebelum mengembalikan ke user.

---

## 9. Catatan Deployment

- **Hermes**: dijalankan lokal via **Ollama** (`ollama run hermes3`) atau **vLLM**, diekspos sebagai endpoint HTTP yang dipanggil node `HTTP Request` di n8n. Alternatif: pakai **OpenRouter** dengan model Hermes jika tidak ingin hosting sendiri.
- **n8n**: disarankan self-hosted (Docker) agar bisa mengakses credential Google Workspace dan Telegram Bot Token secara aman, serta menjalankan node `Code` custom untuk logika crab fit multi-slot dan penghitungan tanggal.
- **Keamanan**: simpan token Telegram Bot dan Google OAuth2 credential di *n8n Credentials Store* (terenkripsi), bukan hardcode di node.
