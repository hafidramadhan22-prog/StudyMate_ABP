# Struktur Project Frontend SiTa

Dokumen ini menjelaskan struktur aktual `apps/web`, batas tanggung jawab setiap modul, dan aturan penambahan source baru. Struktur menggunakan pendekatan **feature-first** agar domain meeting, availability, satu bot Telegram, profil, dan administrasi tidak tercampur di folder umum.

## Struktur aktual

```text
apps/web/
|-- docs/                              # Keputusan produk dan arsitektur frontend
|-- public/brand/                      # Aset brand yang boleh disajikan publik
|-- src/
|   |-- app/
|   |   |-- App.tsx                    # Router, route guard, dan komposisi halaman
|   |   `-- AppShell.tsx               # Navigasi dan layout setelah login
|   |-- features/
|   |   |-- admin/
|   |   |   `-- AdminPages.tsx         # Monitoring meeting, dosen, dan integrasi
|   |   |-- auth/
|   |   |   |-- AuthContext.tsx        # Session frontend
|   |   |   |-- RequireAccess.tsx      # Guard role dan permission
|   |   |   `-- auth.service.ts        # Adapter auth mock/API
|   |   |-- availability/
|   |   |   |-- AvailabilityBoard.tsx  # Pencarian, gabungan, tanggal, dan slot
|   |   |   |-- AvailabilityPages.tsx  # Halaman dosen dan admin
|   |   |   `-- availability.repository.ts
|   |   |-- integrations/
|   |   |   |-- calendar/
|   |   |   |   `-- calendar.service.ts # Adapter kalender mock/API
|   |   |   `-- telegram/
|   |   |       |-- TelegramLinkPage.tsx
|   |   |       `-- telegram.service.ts  # Satu bot untuk seluruh dosen
|   |   |-- meetings/
|   |   |   |-- MeetingCards.tsx       # Presentasi meeting dan status peserta
|   |   |   |-- MeetingPages.tsx       # Dashboard, pembuatan, detail, undangan
|   |   |   `-- meeting.repository.ts
|   |   |-- profile/
|   |   |   `-- LecturerProfilePage.tsx # Identitas dan koneksi kanal dosen
|   |   `-- public/
|   |       |-- LoginPage.tsx
|   |       |-- ForbiddenPage.tsx
|   |       `-- NotFoundPage.tsx
|   |-- mocks/
|   |   `-- fixtures.ts                 # Data awal khusus mode demo
|   |-- shared/
|   |   |-- api/client.ts               # HTTP client dan bentuk error
|   |   |-- components/                 # UI yang dipakai beberapa feature
|   |   |-- config/                     # Produk, akses, navigasi, endpoint
|   |   |-- lib/                        # Utilitas tanpa pengetahuan feature
|   |   `-- types/domain.ts             # Model domain bersama pada fase M1
|   |-- test/                            # Test lintas route, role, dan alur
|   |-- index.css                        # Token visual dan style global
|   `-- main.tsx                         # Bootstrap React
|-- .env.example
|-- package.json
`-- README.md
```

## Makna setiap lapisan

### `app`

Lapisan komposisi. `App.tsx` mengetahui seluruh halaman karena di sinilah route disusun. `AppShell.tsx` boleh memakai auth, navigasi, dan komponen bersama. Kode bisnis tidak diletakkan di sini.

### `features`

Setiap folder mewakili kemampuan pengguna, bukan jenis file teknis. Komponen, halaman, dan adapter data yang hanya dipakai satu kemampuan harus berada di feature tersebut.

- `auth`: masuk, session, role, permission, dan guard.
- `availability`: jadwal tersedia dosen, gabungan beberapa dosen, rentang tanggal, dan durasi.
- `meetings`: membuat meeting, peserta, undangan, respons, tracking status, dan presentasi detail meeting.
- `integrations/telegram`: penautan satu akun dosen ke satu bot Telegram SiTa.
- `integrations/calendar`: adapter mock dan client endpoint Google/Microsoft Calendar backend.
- `profile`: identitas dosen, penautan Telegram, serta koneksi Google atau Microsoft Teams Calendar.
- `admin`: tampilan baca/monitoring untuk seluruh data yang memang diizinkan.
- `public`: halaman yang tidak membutuhkan session.

### `shared`

Kode netral yang dipakai lebih dari satu feature. Folder ini tidak boleh mengimpor dari `features` atau mengetahui alur meeting tertentu. Jika sebuah komponen hanya dipakai availability, komponen itu tetap berada di feature availability.

### `mocks`

Data dan adapter demo frontend. Folder ini bukan rancangan database production. Ketika backend tersedia, repository mock dan repository HTTP harus memiliki keluaran domain yang sama agar UI tidak perlu ditulis ulang.

### `test`

Test lintas fitur disimpan terpusat selama M1. Test unit yang sangat spesifik dapat diletakkan di dekat source feature saat jumlah test meningkat.

## Arah dependensi

```text
main.tsx
   |
   v
app ---------------> features
 |                      |
 |                      v
 `------------------> shared
                        ^
                        |
                      mocks
```

Aturan wajib:

1. `shared` tidak mengimpor `app` atau `features`.
2. `features` tidak mengimpor `app`.
3. `app` hanya menyusun route, provider, layout, dan guard.
4. Komponen React tidak memanggil `fetch` secara langsung; akses data melewati service/repository.
5. Repository tidak mengimpor React atau komponen UI.
6. `localStorage` hanya boleh berada di adapter demo atau utilitas storage.
7. Token bot, secret webhook, secret OAuth, dan key enkripsi tidak boleh berada di source atau environment Vite.
8. Akses lintas feature dilakukan melalui service/repository publik yang jelas. Jika alurnya semakin kompleks, pindahkan orkestrasi ke use case backend, bukan ke komponen.

### Pengecualian dan utang teknis M1

- `AvailabilityPages.tsx` masih mengimpor `calendar.service.ts` dan memuatnya bersama repository availability.
- `MeetingPages.tsx` mengimpor repository availability untuk menampilkan ringkasan jumlah pola waktu peserta.
- `MeetingPages.tsx` dan `AdminPages.tsx` masih menggabungkan beberapa halaman dalam satu file besar.
- Model lintas feature masih terkumpul di `shared/types/domain.ts`.

Pengecualian ini didokumentasikan agar struktur aktual tidak dianggap sudah sama dengan struktur target. Refaktor dilakukan bertahap tanpa mengubah perilaku demo.

## Penempatan file baru

Gunakan pertanyaan berikut sebelum membuat file:

1. Apakah file hanya berguna untuk satu kemampuan? Letakkan di `features/<nama-feature>`.
2. Apakah file benar-benar dipakai dua atau lebih feature dan tidak mengandung aturan bisnis? Letakkan di `shared`.
3. Apakah file menyusun beberapa feature menjadi route atau layout? Letakkan di `app`.
4. Apakah file hanya berisi data contoh? Letakkan di `mocks`.

Contoh:

| Kebutuhan | Lokasi |
|---|---|
| Komponen pemilih dosen | `features/availability/` atau `features/meetings/`, sesuai alurnya |
| Penautan dan status Telegram | `features/integrations/telegram/` |
| Ekstensi status/OAuth kalender | `features/integrations/calendar/calendar.service.ts` |
| Tombol dan card generik | `shared/components/` |
| Konfigurasi item navbar per role | `shared/config/navigation.ts` |
| Route baru admin | `app/App.tsx`, halamannya tetap di `features/admin/` |

## Konvensi nama

- Komponen dan halaman React: `PascalCase.tsx`.
- Context React: `NamaContext.tsx`.
- Service integrasi: `nama.service.ts`.
- Repository data domain: `nama.repository.ts`.
- Hook: `useNamaFitur.ts`.
- Model domain: `nama.types.ts`; tipe lintas feature sementara berada di `shared/types/domain.ts`.
- Test: `nama-alur.test.tsx` untuk alur pengguna dan `nama-unit.test.ts` untuk logika murni.

## Refaktor lanjutan saat backend dimulai

Struktur saat ini sengaja tidak memecah setiap halaman menjadi banyak file kecil. Pemecahan berikut dilakukan ketika kontrak API production sudah stabil:

1. Pecah `MeetingPages.tsx` per halaman dan ekstrak form meeting menjadi komponen tersendiri.
2. Pecah `AdminPages.tsx` per area monitoring.
3. Pisahkan model besar `shared/types/domain.ts` ke tipe publik masing-masing feature.
4. Prioritaskan adapter HTTP meeting, availability, dan Telegram.
5. Ganti repository demo dengan repository HTTP tanpa mengubah komponen presentasi.
6. Pisahkan pemuatan kalender dari availability; error kalender tidak boleh membuat availability gagal dimuat.
7. Jadikan status kalender sebagai data opsional yang dapat dimuat terpisah setelah data inti tersedia.

Refaktor tidak boleh mengubah istilah UI, warna Telkom University, role, route publik, atau perilaku demo tanpa keputusan produk baru.
