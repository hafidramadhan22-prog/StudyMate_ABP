# MESSAGE CORPUS

> Status: current as of DEVELOPMENT_PLAN **v4.0**. The previous version covered a different product and is archived in `docs/archive/v3-pra-pivot/MESSAGE_CORPUS.md`.
>
> This is the wording corpus for everything the bot says. Messages are written **verbatim in Indonesian** with an English gloss explaining the intent, because the users are Indonesian lecturers and staff while the development notes are English.
>
> **Owner of the wording: Bu Florita**, who raised this at the meeting and offered to handle it, including a bilingual version for foreign lecturers or students. Everything below is a draft for her to refine. Developers implement what she settles on rather than inventing copy inline.
>
> Placeholders use `{curly braces}`.

---

## 1. Voice rules

These hold across every message.

**Formal and polite toward lecturers.** Address them as Bapak/Ibu. They are senior staff being asked for time, and a bot that sounds casual will be ignored or resented.

**Say what happened, then what is needed.** Lecturers read on phones between activities. Put the decision first, details after.

**Never guess identity, dates, or intent.** When something is ambiguous, ask one targeted question rather than assuming. The one place a language model touches this system is parsing replies, and a wrong parse that goes unconfirmed silently corrupts the schedule.

**Every message that leads to a database write ends in a confirmation.** No exceptions.

**Blame the system, never the user.** If parsing fails, the message is "saya belum berhasil memahami", not "format Anda salah".

---

## 2. Onboarding

### 2.1 First contact, after Start

> "Selamat datang, Bapak/Ibu. Saya asisten penjadwalan sidang TA Fakultas Informatika.
>
> Agar saya dapat mengirimkan informasi jadwal kepada Bapak/Ibu, mohon kirimkan **kode dosen** Anda. Cukup sekali saja.
>
> Contoh: `ABK`"

Gloss: explains who the bot is and why the code is needed, in one screen. The code is the only thing standing between the lecturer and being reachable, so nothing else is asked here.

### 2.2 Confirming identity

> "Kode `{kode}` terdaftar atas nama **{nama_lengkap}** ({kk}).
>
> Benar Bapak/Ibu?"
> `[ Ya, benar ]` `[ Bukan ]`

Gloss: full name shown for confirmation. Identity is never inferred from a Telegram display name.

### 2.3 Linked

> "Terima kasih, {sapaan} {nama_pendek}. Akun Anda sudah tertaut.
>
> Saya akan menghubungi Anda bila ada permintaan ketersediaan atau jadwal sidang. Anda tidak perlu melakukan apa pun sekarang."

### 2.4 Unknown code

> "Maaf, kode `{kode}` tidak saya temukan di data dosen FIF.
>
> Mohon periksa kembali, atau hubungi admin prodi bila kode Anda memang belum terdaftar."

### 2.5 Code already linked to another account

> "Kode `{kode}` sudah tertaut dengan akun Telegram lain.
>
> Bila Anda berganti akun Telegram, mohon hubungi admin prodi untuk memutus tautan yang lama."

Gloss: refuse and route to a human. Silently relinking would let anyone claim another lecturer's identity.

---

## 3. Availability request

### 3.1 The blast

> "Selamat pagi, Bapak/Ibu.
>
> Periode sidang TA akan dilaksanakan **{tanggal_mulai} sampai {tanggal_selesai}**.
>
> Mohon informasikan **tanggal atau jam Bapak/Ibu TIDAK dapat hadir** pada rentang tersebut. Bila ada mahasiswa tertentu yang ingin Bapak/Ibu uji, silakan sebutkan nama atau NIM-nya.
>
> Contoh jawaban:
> _"Senin 4 Agustus tidak bisa seharian, Jumat hanya bisa sebelum jam 11. Saya ingin menguji 1301220001."_
>
> Mohon dijawab paling lambat **{batas_waktu}**. Terima kasih."

Gloss: asks for unavailability rather than availability, matching the existing manual form so lecturers answer the way they already think. The example does the work of a format specification without sounding like one.

### 3.2 Holding message, only when the model is called

> "Sebentar ya, Bapak/Ibu, saya sedang membaca jawaban Anda."

Gloss: sent only when parsing falls through to the model, so silence never looks like a broken bot.

### 3.3 Confirming what was parsed

> "Baik, {sapaan} {nama_pendek}. Saya catat Bapak/Ibu **tidak dapat hadir** pada:
>
> {daftar_ketidakbisaan}
>
> {baris_permintaan_menguji}
>
> Sudah benar?"
> `[ Ya, benar ]` `[ Ubah ]`

Gloss: the human-in-the-loop gate. Nothing is stored until Ya. `{baris_permintaan_menguji}` is omitted when no request was made.

### 3.4 Saved

> "Tersimpan. Terima kasih, {sapaan} {nama_pendek}.
>
> Jadwal sidang akan saya kirimkan setelah disusun dan disetujui admin prodi."

### 3.5 Could not parse

> "Mohon maaf, saya belum berhasil memahami jawaban Bapak/Ibu.
>
> Boleh dituliskan per tanggal? Contoh:
> _"4 Agustus tidak bisa, 5 Agustus hanya bisa pagi"_"

Gloss: teaches the format by example, and takes the blame.

### 3.6 Reminder to non-responders

> "Mohon maaf mengingatkan kembali, {sapaan} {nama_pendek}.
>
> Kami masih menunggu informasi ketersediaan Bapak/Ibu untuk periode sidang **{tanggal_mulai} sampai {tanggal_selesai}**. Batas waktu **{batas_waktu}**.
>
> Bila Bapak/Ibu tidak ada halangan pada rentang tersebut, cukup balas: _"tidak ada halangan"_."

Gloss: gives an easy exit for lecturers with nothing to report, which is a common reason for silence.

---

## 4. Schedule notification

### 4.1 The blast, summary format

**This is what ships.** Decided 31 Jul as one message per sitting, then reversed 4 Aug back to this recap form (TANYA-10). One message per lecturer rather than one per defence, because a lecturer with 8 defences receiving 8 messages will mute the bot.

> "{sapaan} {nama_pendek}, jadwal sidang Bapak/Ibu sudah ditetapkan.
>
> Total **{jumlah}** sidang:
>
> **1. {tanggal_1}, Sesi {sesi_1} ({jam_1})**
> Mahasiswa: {nama_mhs_1} ({nim_1})
> Peran: {peran_1} | Ruang: {ruang_1}
>
> **2. {tanggal_2}, Sesi {sesi_2} ({jam_2})**
> Mahasiswa: {nama_mhs_2} ({nim_2})
> Peran: {peran_2} | Ruang: {ruang_2}
>
> Mohon konfirmasi tiap jadwal di bawah ini."
> `[ Terima no. 1 ]` `[ Ada kendala no. 1 ]`
> `[ Terima no. 2 ]` `[ Ada kendala no. 2 ]`
> `[ Terima semua ]`

Gloss: "Ada kendala" is used instead of a literal translation of Dispute, which would sound adversarial.

### 4.2 Accepted

> "Terima kasih, {sapaan} {nama_pendek}.
>
> Undangan kalender sudah dikirim ke **{email}**. Silakan diterima agar jadwal masuk ke kalender Bapak/Ibu."

### 4.3 Asking for the reason and for new availability

Sent immediately after a dispute, before any re-solve. The system needs to know **when the lecturer can** be rescheduled, not only that the current slot is wrong.

> "Baik, {sapaan} {nama_pendek}. Untuk jadwal **{tanggal}, Sesi {sesi}** ({jam}), boleh saya tahu:
>
> 1. Apa kendalanya?
> 2. Kapan Bapak/Ibu bisa sebagai gantinya?
>
> Contoh: _"Ada rapat di jam itu. Bisa Rabu atau Kamis, tapi jangan sesi pertama."_
>
> Saya carikan penggantinya, lalu sampaikan ke admin prodi."

Gloss: asks both questions in one message so the lecturer replies once. The example shows the expected shape without sounding like a form. Asking when they can is what turns rescheduling from guesswork into a solvable problem.

### 4.3b Confirming the new availability

The reply is parsed by the same parser used for stage 3 availability, and confirmed the same way. Nothing is stored before confirmation.

> "Terima kasih, {sapaan} {nama_pendek}. Saya catat:
>
> Kendala: {alasan}
> Bapak/Ibu **tidak bisa**: {daftar_tidak_bisa}
> Bapak/Ibu **bisa**: {daftar_bisa}
>
> Sudah benar? Setelah ini saya carikan jadwal penggantinya."
> `[ Ya, benar ]` `[ Ubah ]`

Gloss: same human-in-the-loop gate as stage 3. A dispute reply is a small availability collection scoped to one lecturer, so it gets the same treatment.

### 4.3c Could not parse the dispute reply

> "Mohon maaf, saya belum berhasil memahami jawaban Bapak/Ibu.
>
> Boleh disebutkan tanggal yang bisa? Contoh: _"Rabu atau Kamis bisa, sesi 2 atau 3"_"

### 4.4 Replacement found and approved

> "{sapaan} {nama_pendek}, jadwal sidang **{nama_mhs}** telah diperbarui:
>
> Semula: {jadwal_lama}
> Menjadi: **{jadwal_baru}**
>
> Mohon konfirmasi."
> `[ Terima ]` `[ Ada kendala ]`

### 4.5 No replacement found

> "{sapaan} {nama_pendek}, mohon maaf, untuk sementara saya belum menemukan jadwal pengganti yang cocok.
>
> Admin prodi akan menghubungi Bapak/Ibu secara langsung."

Gloss: hands off to a human instead of looping. Some situations need a person.

---

## 5. Admin messages

The admin is a daily power user, so the register is efficient rather than ceremonial.

### 5.1 Import summary

> "Data periode **{nama_periode}** sudah masuk.
>
> Mahasiswa: {n_mhs} ({n_layak} siap dijadwalkan, {n_ditolak} perlu dicek)
> Dosen: {n_dosen} ({n_tanpa_jfa} belum ada data JAD)
> Ruang: {n_ruang}
> Rentang: {tanggal_mulai} sampai {tanggal_selesai}
>
> Baris yang perlu dicek:
> {daftar_ditolak}
>
> Lanjut blast ketersediaan?"
> `[ Ya, blast ]` `[ Nanti ]`

Gloss: rejected rows come with reasons and appear before any action, because fixing them later costs far more.

### 5.2 Availability collection status

> "Ketersediaan periode **{nama_periode}**:
>
> Sudah menjawab: {n_jawab} dari {n_total}
> Belum menjawab: {n_belum} (sudah diingatkan {n_reminder} kali)
> Belum pernah tertaut: {n_belum_tertaut}
>
> {daftar_belum_tertaut}
>
> Dosen yang belum tertaut tidak dapat saya hubungi. Nomor mereka ada di atas, dan saya bisa siapkan draf pesannya."
> `[ Buatkan draf pesan ]` `[ Jadwalkan sekarang ]`

Gloss: the three-way split is the admin's real question. The last line is honest about a platform limit instead of hiding it.

### 5.3 Schedule ready

> "Jadwal periode **{nama_periode}** selesai disusun.
>
> {n_terjadwal} dari {n_mhs} mahasiswa terjadwal
> Bentrok: 0
> Beban dosen: minimum {min}, maksimum {max}
>
> Sudah saya tulis ke sheet, termasuk sheet distribusi beban.
> {link_sheet}
>
> Silakan diperiksa. Belum ada dosen yang dihubungi."
> `[ Setujui dan kirim ke dosen ]` `[ Saya periksa dulu ]`

Gloss: the last line is the reassurance that matters most, since approval is irreversible in practice.

### 5.4 Cannot schedule

> "Jadwal belum dapat disusun untuk periode **{nama_periode}**.
>
> Penyebab: {penyebab}
>
> Saran: {saran}"

Gloss: never a bare "tidak bisa dijadwalkan". A cause without a remedy leaves the admin stuck, and during testing a bare INFEASIBLE was returned for a single malformed row.

### 5.5 Confirmation matrix

> "Status konfirmasi **{nama_periode}**:
>
> Diterima: {n_terima} dari {n_total}
> Menunggu: {n_menunggu}
> Ada kendala: {n_dispute}
>
> {daftar_dispute}"

### 5.6 Dispute needing approval

> "{nama_dosen} menyampaikan kendala untuk sidang **{nama_mhs}** ({tanggal_lama}, Sesi {sesi_lama}).
>
> Alasan: {alasan}
>
> Usulan pengganti: **{tanggal_baru}, Sesi {sesi_baru}, Ruang {ruang_baru}**
> Terdampak: {daftar_dosen_terdampak}
>
> Setujui perubahan?"
> `[ Setujui ]` `[ Ubah manual ]` `[ Tolak ]`

Gloss: naming exactly who is affected matters, because only they will be re-notified.

### 5.7 Sheet edited outside the system

> "Saya mendeteksi perubahan manual di sheet pada baris {baris}:
>
> Di sistem: {nilai_sistem}
> Di sheet: {nilai_sheet}
>
> Mana yang benar?"
> `[ Pakai versi sheet ]` `[ Pakai versi sistem ]`

Gloss: the reconciliation rule made visible. Silent overwrite in either direction is a defect.

### 5.8 A lecturer complained

> "{nama_dosen} ({kode}) menyampaikan keberatan:
>
> _"{pesan_asli}"_
>
> Saya sudah membalas dan mengarahkan ke Ibu. Tidak ada perubahan jadwal yang saya lakukan."

Gloss: the admin sees the lecturer's own words, not a summary, so she can judge the tone herself. The last line is a template constant and states plainly that the bot did not act, which is what makes 8.1 safe.

---

## 6. Student notification

**DO NOT SEND. Decided 4 August (TANYA-11): students receive no notification in version 1**, so nothing below is wired to anything and none of it may be sent without a new decision. Kept only so the wording is not lost if student messaging is ever approved. Draft text:

> "Yth. {nama_mahasiswa} ({nim}),
>
> Jadwal sidang Tugas Akhir Anda:
>
> Hari, tanggal: **{hari}, {tanggal}**
> Waktu: **{jam}** (Sesi {sesi})
> Ruang: **{ruang}**
>
> Pembimbing: {pemb}
> Penguji: {penguji}
>
> Mohon hadir tepat waktu dan mempersiapkan berkas yang diperlukan."

---

## 7. Errors and degradation

### 7.1 Model unavailable

> "Mohon maaf, sistem sedang tidak dapat membaca kalimat bebas.
>
> Boleh dituliskan dengan format sederhana? Contoh: _"4 Agustus tidak bisa"_"

Gloss: the rule-based path still works when the model is down, so the bot degrades instead of failing.

### 7.2 Unrecognised message

Use this **only** when the message genuinely carries no usable intent. Before falling back here, check section 8 first, because complaints and emotional messages usually do contain an intent.

> "Maaf, saya belum memahami maksud pesan tersebut.
>
> Saya dapat membantu untuk: konfirmasi ketersediaan, konfirmasi jadwal sidang, dan pertanyaan seputar jadwal Anda.
>
> Untuk urusan lain, silakan hubungi admin prodi."

### 7.3 Message from an unlinked user

> "Halo. Agar saya dapat membantu, mohon kirimkan **kode dosen** Anda terlebih dahulu.
>
> Contoh: `ABK`"

---

## 8. Off-script messages

Lecturers will not stay inside the flow. They will complain, ask unrelated things, reply hours late to the wrong message, or vent. This section exists because the generic fallback in 7.2 handles those badly, and handling them badly is how a bot loses an entire faculty.

### 8.1 Three rules

**Find the intent inside the noise.** Take a real example: _"ah ini jadwalnya jelek saya gabisa, ngapain sih pakai bot segala"_. That sentence contains **"saya gabisa"**, which is a dispute. Answering it with "maaf, saya belum memahami" throws away the one piece of information that mattered and confirms the lecturer's opinion of the bot. Frustration is packaging, not content. Unwrap it first.

**Never argue and never defend the system.** The bot does not explain why it exists, does not justify the schedule, and does not push back. A bot that talks back to a senior lecturer is a social failure regardless of how correct it is. Acknowledge, act on the intent, move on.

**Never claim that something happened.** This is the hard one. The bot may generate free text for acknowledgement and empathy, but every sentence asserting system state ("sudah saya ubah", "jadwal Bapak sudah diganti", "sudah saya teruskan") must come from a template filled with real API data, never from the model. A model that soothes an annoyed lecturer by inventing a completed action produces someone who does not show up to a defence. Warmth may be generated; claims may not.

### 8.2 Complaint that carries an intent

For the example above, where the lecturer is unhappy **and** unavailable:

> "Mohon maaf atas ketidaknyamanannya, {sapaan} {nama_pendek}. Saya catat Bapak/Ibu berhalangan untuk jadwal **{tanggal}, Sesi {sesi}**.
>
> Agar bisa dicarikan pengganti, boleh saya tahu kapan Bapak/Ibu bisa?
>
> Bila lebih nyaman disampaikan langsung, Bapak/Ibu juga dapat menghubungi {nama_admin} di {kontak_admin}."

Gloss: apologise once, restate the dispute as understood, ask the one question the solver needs, and leave the human door open. This drops the lecturer into the normal dispute conversation from 4.3, so nothing new is built for it.

### 8.3 Complaint with no intent

When the message is dissatisfaction only, with nothing to act on:

> "Mohon maaf atas ketidaknyamanannya, {sapaan} {nama_pendek}. Masukan Bapak/Ibu saya sampaikan ke {nama_admin}.
>
> Bila ada yang terkait jadwal sidang yang bisa saya bantu, silakan sampaikan."

The bot then notifies the admin (5.8). Complaints are routed to a person, not absorbed.

### 8.4 Off topic but legitimate

Questions about matters the system does not own, for example berkas, honorarium, or SIPETA problems:

> "Mohon maaf, untuk hal tersebut saya belum dapat membantu. Saya hanya menangani ketersediaan dan jadwal sidang.
>
> Untuk {topik}, silakan menghubungi {nama_admin} di {kontak_admin}."

### 8.5 What the router must distinguish

The classification behind these replies, ordered by how often it will be wrong:

| Intent | Example | Goes to |
|---|---|---|
| `KETERSEDIAAN` | "Senin Selasa saya tidak bisa" | Parser, section 3 |
| `DISPUTE` | "saya gabisa", "bentrok", "tolong diganti" | Dispute conversation, section 4.3 |
| `TERIMA` | "siap", "oke", "baik" | Accept, section 4.2 |
| `TANYA_JADWAL` | "sidang saya kapan ya?" | Read own schedule from API |
| `KELUHAN` | "ngapain sih pakai bot" | Section 8.3 plus admin notice |
| `LUAR_TOPIK` | "honorarium kapan cair?" | Section 8.4 |
| `TIDAK_JELAS` | anything else | Section 7.2 |

`DISPUTE` beats `KELUHAN` when both are present, which is the case in the worked example. That ordering is the whole point of this section.

**Not yet decided (TANYA-19):** whether `KELUHAN` classification runs on rules, on the model, or is skipped entirely in the first release by treating every unmatched message as `TIDAK_JELAS`. Skipping is defensible for M5, since the cost of a missed complaint is lower than the cost of a model improvising at a lecturer.

---

## 9. Still to be written

| Message | Blocked by |
|---|---|
| Bilingual versions for foreign lecturers or students | Bu Florita, raised at the meeting |
| ~~Wording for the remaining dispute scenarios~~ | ~~TANYA-13~~ | **Partly answered 4 Aug.** Two scenarios settled and C17 built; the full list is still incomplete |
| ~~Final blast format, summary or per entry~~ | ~~TANYA-10~~ | **Answered twice.** Per-entry 31 Jul, then reversed 4 Aug back to one recap per lecturer, which ships |
| ~~Student notification channel and wording~~ | ~~TANYA-11~~ | **Answered 4 Aug:** students get no access and no notification in v1 |
| ~~Reminder cadence wording~~ | ~~TANYA-5~~ **Answered 4 Aug: three times**, at publish, midway, and on the deadline. Shipped |
| ~~Admin free conversation, both queries and commands~~ | ~~TANYA-20~~ | **Partly answered:** five prodi admins confirmed. Chat scope still open |
| ~~Confirmation wording for admin write commands~~ | ~~TANYA-21~~ | **Answered:** per command. Every mutating tool previews first |
