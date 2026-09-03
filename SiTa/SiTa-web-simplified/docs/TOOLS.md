# TOOL CATALOGUE

> **Generated. Do not edit by hand.**
> `cd apps/api && python -m scripts.buat_katalog_alat`

> Language note (DOC_STANDARD section 1): this document is English, but the
> Function column is not. Those sentences are lifted verbatim from each tool's
> docstring in `mcp_server.py`, and those docstrings are Indonesian because they
> are the interface the model reads when it chooses a tool. Same principle as the
> verbatim bot wording in MESSAGE_CORPUS. Do not translate them here: the copy
> would drift from the thing that actually runs.

This is the entire surface the admin bot has. The model picks one of these from
the admin's free text, so every description below is an interface, not a comment.

**Read the Guard column first.** A guarded tool does nothing when called plainly:
it shows what WOULD happen, and acts only when the flag is set on a second call.
That is what keeps one misread sentence to a preview instead of a message to
hundreds of lecturers. `batalkan_jadwal` was guarded only after it deleted 13
sittings, 12 of which had already been exported to SIPETA.

Tool count: **32**.

| Tool | Function (Indonesian, verbatim) | Guard | Messages lecturers |
|---|---|---|---|
| `baca_jadwal_dari_sheet` | Ambil editan jadwal yang admin lakukan langsung di tab publish-s1if. | `konfirmasi` | no |
| `baca_ketersediaan_dari_sheet` | Ambil ketersediaan yang admin isi tangan di tab KETERSEDIAAN DOSEN. | `konfirmasi` | no |
| `batalkan_jadwal` | Hapus SELURUH jadwal periode ini. Alat paling merusak yang ada di sini. | `konfirmasi`, `lepas_final` | no |
| `blast_jadwal` | Kirim jadwal yang sudah disetujui ke tiap dosen, dengan tombol konfirmasi. | `kirim_pesan` | **yes** |
| `buka_ketersediaan` | Buka pengumpulan ketersediaan, lalu kirim pertanyaannya ke dosen. | `kirim_blast` | **yes** |
| `buka_tanggal` | Batalkan penutupan tanggal, supaya hari itu boleh dipakai sidang lagi. | none | no |
| `daftar_dosen` | Daftar dosen beserta JFA, KK, dan kelengkapan kontaknya. | none | no |
| `ekspor_dosen_belum_mengisi` | Daftar dosen yang belum mengisi ketersediaan, jadi berkas Excel untuk dikejar. | none | no |
| `ekspor_sipeta` | Ekspor jadwal final ke berkas Excel berformat SIPETA. Langkah TERAKHIR. | `paksa` | no |
| `ganti_penguji` | Ganti satu penguji pada satu sidang, tanpa menyusun ulang jadwal. | `konfirmasi`, `kirim_pesan` | **yes** |
| `impor_sheet` | Impor data sidang dari Google Sheet lalu validasi isinya. | none | no |
| `jelaskan` | Jawaban untuk pertanyaan "kenapa", bukan "apa". | none | no |
| `kendala_dosen` | Lihat kendala yang dosen sampaikan, dan selesaikan bila jadwalnya tetap. | `selesaikan` | **yes** |
| `kirim_kalender` | Kirim berkas kalender ke dosen, satu berkas berisi seluruh sidang finalnya. | `kirim_pesan` | no |
| `kirim_reminder` | Ingatkan dosen yang belum mengirim ketersediaan. Tiga kali saja. | `kirim_pesan`, `paksa` | **yes** |
| `kirim_tautan_masuk` | Emailkan tautan sekali klik supaya dosen terhubung ke bot tanpa mengetik kode. | none | no |
| `lihat_jadwal` | Tampilkan jadwal yang sudah tersusun. | none | no |
| `mahasiswa_mundur` | Mahasiswa batal atau mundur sidang setelah jadwalnya terlanjur dikirim. | `kirim_pesan`, `konfirmasi` | **yes** |
| `minta_tambahan_ketersediaan` | Minta dosen membuka sesi tambahan, khusus yang bimbingannya tidak muat. | `kirim_pesan` | **yes** |
| `mulai_periode` | Mulai periode sidang baru dari link sheet dan rentang tanggal yang admin kirim. | `konfirmasi` | no |
| `naikkan_pembimbing2` | Pembimbing 2 naik tercatat sebagai Pembimbing 1 untuk satu sidang (aturan C4). | `konfirmasi` | **yes** |
| `perlu_diingatkan` | Apa yang perlu admin ketahui sekarang, tanpa beliau bertanya. | none | no |
| `permintaan_dosen` | Permintaan khusus dari dosen, dan penolakannya bila memang tidak bisa dipenuhi. | none | no |
| `pindah_jadwal` | Pindahkan sidang satu mahasiswa ke tanggal atau sesi lain. | `konfirmasi`, `kirim_pesan` | **yes** |
| `setujui_jadwal` | Setujui jadwal draft supaya siap dikirim ke dosen. | none | no |
| `siapa_admin` | Daftar orang yang boleh memakai bot ini, beserta perannya. | none | no |
| `status` | Semua pertanyaan "bagaimana keadaannya", dalam satu alat. | none | no |
| `susun_jadwal` | Susun jadwal sidang dari data yang sudah diimpor, memakai solver CP-SAT. | `abaikan_permintaan`, `lepas_final` | no |
| `tulis_ke_sheet` | Tulis jadwal yang sudah tersusun ke Google Sheet admin. | none | no |
| `tulis_ketersediaan_ke_sheet` | Tulis rekap ketersediaan dosen ke tab tersendiri di Google Sheet. | none | no |
| `tutup_tanggal` | Tandai tanggal merah atau hari libur yang tidak dipakai sidang di periode ini. | none | no |
| `verifikasi_tertunda` | Daftar dosen yang sedang menunggu kode verifikasi, beserta kodenya. | none | **yes** |

## Adding a tool

Measured 10 August, and it cost real time: **a description that is long, or that
names another tool, degrades tools it has nothing to do with.** One long docstring
sent both `susun jadwal` and `buka pengisian ketersediaan` to `perlu_diingatkan`,
3 runs out of 3. Cutting it to a third of its length fixed both, and the new tool
still won its own sentences.

So: the long explanation belongs in the MODULE docstring, and the tool gets the
short version. After adding or changing a tool, run the gate
(`ULANG=2 python -m scripts.bakeoff_admin google/gemini-3.1-flash-lite`).
The benchmark is 51 of 52.
