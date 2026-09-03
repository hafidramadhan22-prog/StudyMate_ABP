import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderApp } from "./renderApp";
import { calendarService } from "../features/integrations/calendar/calendar.service";
import {
  EVENTS_STORAGE_KEY,
  SLOTS_STORAGE_KEY,
} from "../features/meetings/meeting.repository";

afterEach(() => vi.restoreAllMocks());
beforeEach(() => {
  window.localStorage.removeItem(EVENTS_STORAGE_KEY);
  window.localStorage.removeItem(SLOTS_STORAGE_KEY);
});

describe("alur event frontend", () => {
  it("Profile menampilkan identitas serta status Google dan Telegram", async () => {
    renderApp("/profile", "lecturer");

    expect(await screen.findByRole("heading", { name: /^Profile$/i, level: 1 })).toBeInTheDocument();
    expect(screen.getByText("Dosen Demo")).toBeInTheDocument();

    // Belum tertaut: tombol alur baru, bukan lagi tautan t.me langsung.
    expect(
      screen.getByRole("button", { name: /Sambungkan ke SiTa Bot Telegram/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Hubungkan Akun Google/i })).toBeInTheDocument();
  });

  it("Dosen membuat event lalu melihat grid ketersediaan peserta", async () => {
    const user = userEvent.setup();
    renderApp("/events/new", "lecturer");

    await user.type(await screen.findByPlaceholderText(/Review Progres TA/i), "Koordinasi Demo Baru");
    await user.type(screen.getByPlaceholderText(/Tuliskan tujuan/i), "Membahas agenda demo, progres tim, dan pekerjaan berikutnya.");
    await user.type(screen.getByPlaceholderText(/Ruang rapat/i), "Ruang Rapat Demo");
    fireEvent.change(screen.getByRole("textbox", { name: /Cari nama atau kode dosen/i }), { target: { value: "Dosen 02" } });
    await user.click(screen.getByRole("button", { name: /Dosen 02/i }));
    await user.click(screen.getByRole("button", { name: /Buat & Undang 1 Peserta/i }));

    expect(await screen.findByRole("heading", { name: "Koordinasi Demo Baru", level: 1 })).toBeInTheDocument();
    expect(screen.getByText("Membahas agenda demo, progres tim, dan pekerjaan berikutnya.")).toBeInTheDocument();
    expect(screen.getByText("Dosen 02")).toBeInTheDocument();
    expect(await screen.findByText(/Poll masih terbuka/i)).toBeInTheDocument();
  });

  it("memfilter peserta hanya berdasarkan nama atau kode dosen", async () => {
    renderApp("/events/new", "lecturer");

    const search = await screen.findByRole("textbox", { name: /Cari nama atau kode dosen/i });
    expect(screen.queryByRole("button", { name: /Dosen 02/i })).not.toBeInTheDocument();

    fireEvent.change(search, { target: { value: "DSB" } });
    expect(screen.getByRole("button", { name: /Dosen 03.*DSB/i })).toBeInTheDocument();
    expect(await screen.findByText(/DSB.*pola slot/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Dosen 02/i })).not.toBeInTheDocument();

    fireEvent.change(search, { target: { value: "DSB9" } });
    expect(screen.getByText(/Dosen tidak ditemukan/i)).toBeInTheDocument();

    fireEvent.change(search, { target: { value: "dosen 04" } });
    expect(screen.getByRole("button", { name: /Dosen 04.*DSC/i })).toBeInTheDocument();
    expect(screen.queryByLabelText(/Nama peserta tambahan/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Email peserta tambahan/i)).not.toBeInTheDocument();
  });

  it("peserta mengisi slot pada grid poll dan melihat jumlah dosen tersedia", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    const title = await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    expect(title).toBeInTheDocument();
    expect(screen.getByText(/Poll masih terbuka/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Import dari Google Calendar/i })).toBeInTheDocument();

    const slot = screen.getByRole("button", { name: /Rabu, 26 Agustus 2026 pukul 08:00/i });
    fireEvent.mouseEnter(slot);
    expect(screen.getByText(/0 dari 4 dosen tersedia/i)).toBeInTheDocument();
    expect(slot).toHaveAttribute("aria-pressed", "false");

    await user.click(slot);
    expect(slot).toHaveAttribute("aria-pressed", "true");
    fireEvent.mouseEnter(slot);
    expect(screen.getByText(/1 dari 4 dosen tersedia/i)).toBeInTheDocument();
  });

  it("jika kalender belum terhubung, tombol import mengarahkan ke dialog sambungkan Google", async () => {
    const user = userEvent.setup();
    vi.spyOn(calendarService, "getStatus").mockResolvedValue({
      lecturerId: "demo-lecturer",
      provider: null,
      status: "not_connected",
    });
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    const action = await screen.findByRole("button", { name: /Hubungkan & Import dari Google Calendar/i });
    await user.click(action);
    const dialog = await screen.findByRole("dialog", { name: /Sambungkan Google Calendar/i });
    expect(dialog).toHaveTextContent(/persetujuan Google/i);
    await user.click(screen.getByRole("button", { name: /Sambungkan Google Calendar/i }));
    expect(await screen.findByText(/tersambung/i)).toBeInTheDocument();
  });

  it("import dari kalender mengisi slot luang dan mengosongkan slot sibuk", async () => {
    const user = userEvent.setup();
    vi.spyOn(calendarService, "getStatus").mockResolvedValue({
      lecturerId: "demo-lecturer",
      provider: "google",
      status: "connected",
    });
    vi.spyOn(calendarService, "freeBusy").mockImplementation(
      async (lecturerId, from, to) => ({
        lecturerId,
        from,
        to,
        busy: [{ start: "2026-08-26T09:00:00+07:00", end: "2026-08-26T10:00:00+07:00" }],
      }),
    );
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    await user.click(await screen.findByRole("button", { name: /Import dari Google Calendar/i }));
    const dialog = await screen.findByRole("dialog", { name: /Impor ketersediaan dari kalender/i });
    expect(dialog).toHaveTextContent(/Pengisian manual kamu hari ini akan diganti/i);
    await user.click(screen.getByRole("button", { name: /Ganti & Impor/i }));

    const busyCell = await screen.findByRole("button", { name: /Rabu, 26 Agustus 2026 pukul 09:00/i });
    expect(busyCell).toHaveAttribute("aria-pressed", "false");
    const freeCell = screen.getByRole("button", { name: /Rabu, 26 Agustus 2026 pukul 08:00/i });
    expect(freeCell).toHaveAttribute("aria-pressed", "true");
    expect(await screen.findByText(/Slot dari kalender diimpor/i)).toBeInTheDocument();
  });

  it("pembuat event memilih slot final lalu mengunci lewat konfirmasi", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    expect(screen.queryByRole("button", { name: /Kunci Event/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Pilih slot final/i }));
    const slot = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i });
    await user.click(slot);
    expect(slot).toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));

    await user.click(screen.getByRole("button", { name: /Kunci Event/i }));
    const dialog = await screen.findByRole("dialog", { name: /Yakin\? Kunci event ini\?/i });
    expect(dialog).toHaveTextContent(/slot tidak bisa diisi lagi/i);
    await user.click(screen.getByRole("button", { name: /Ya, kunci/i }));

    expect(await screen.findByText(/Event sudah dikunci/i)).toBeInTheDocument();
    expect(await screen.findByText("Preview Kalender")).toBeInTheDocument();
    expect(screen.getByText("Terkunci")).toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: /Mode Pengisian \(Filling\)/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: /Mode Intip \(Peek\)/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Slot final ditetapkan: Selasa, 25 Agustus 2026, 11:00-11:30/i)).toBeInTheDocument();
    const lockedSlot = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i });
    expect(lockedSlot).toHaveAttribute("aria-disabled", "true");
    expect(lockedSlot).toHaveTextContent("✓✓");
    expect(screen.queryByRole("button", { name: /Import dari Google Calendar/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Kunci Event/i })).not.toBeInTheDocument();
  });

  it("slot final yang sudah dikunci tetap ditandai pada grid", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    await user.click(await screen.findByRole("button", { name: /Pilih slot final/i }));
    const start = await screen.findByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:00/i });
    const end = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i });
    await user.click(start);
    await user.click(end);
    await user.click(screen.getByRole("button", { name: /Kunci Event/i }));
    await user.click(await screen.findByRole("button", { name: /Ya, kunci/i }));

    expect(await screen.findByText(/Slot final ditetapkan: Selasa, 25 Agustus 2026, 10:00-11:30/i)).toBeInTheDocument();
    const startStar = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:00/i });
    const midStar = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:30/i });
    await screen.findByText(/Event sudah dikunci/i);
    expect(startStar).toHaveTextContent("✓✓");
    expect(startStar).toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));
    expect(midStar).toHaveTextContent("✓✓");
    expect(screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i })).toHaveTextContent("✓✓");
  });

  it("tidak bisa memilih slot yang semua dosen tidak tersedia sebagai slot final", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    await user.click(await screen.findByRole("button", { name: /Pilih slot final/i }));

    const busy = screen.getByRole("button", { name: /Kamis, 27 Agustus 2026 pukul 10:00/i });
    await user.click(busy);
    expect(await screen.findByRole("alert")).toHaveTextContent(/semua dosen tidak tersedia/i);
    expect(busy).not.toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));
    expect(screen.queryByRole("button", { name: /Kunci Event/i })).not.toBeInTheDocument();
  });

  it("tidak bisa melebarkan blok slot final melewati slot yang tidak tersedia", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    await user.click(await screen.findByRole("button", { name: /Pilih slot final/i }));

    const start = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 08:00/i });
    await user.click(start);
    expect(start).toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));

    const farEnd = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i });
    await user.click(farEnd);
    expect(await screen.findByRole("alert")).toHaveTextContent(/tidak boleh melewati slot yang tidak tersedia/i);
    expect(screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:00/i })).not.toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));
  });

  it("pembuat event memilih blok slot final berurutan dan mengunci sesuai durasi blok", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    await user.click(await screen.findByRole("button", { name: /Pilih slot final/i }));

    const start = await screen.findByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:00/i });
    const end = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 11:00/i });
    await user.click(start);
    await user.click(end);

    expect(start).toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));
    expect(screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:30/i })).toHaveAttribute("aria-label", expect.stringContaining("slot final terpilih"));
    expect(screen.getByText(/10:00-11:30 \(3 slot berurutan\)/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Kunci Event/i }));
    const dialog = await screen.findByRole("dialog", { name: /Yakin\? Kunci event ini\?/i });
    expect(dialog).toHaveTextContent(/10:00-11:30 \(3 slot berurutan\)/i);
    await user.click(screen.getByRole("button", { name: /Ya, kunci/i }));

    expect(await screen.findByText(/Event sudah dikunci/i)).toBeInTheDocument();
    const lockedStart = screen.getByRole("button", { name: /Selasa, 25 Agustus 2026 pukul 10:00/i });
    expect(lockedStart).toHaveAttribute("aria-disabled", "true");
  });

  it("daftar peserta di /events/:id menyertakan pembuat dengan penanda (Anda)", async () => {
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    const participantsList = screen.getByRole("list", { name: /Daftar peserta event/i });
    expect(participantsList).toBeInTheDocument();

    // Pembuat (Dosen Demo) harus ada di list dan memiliki tag (Anda) & badge Pembuat
    expect(within(participantsList).getByText(/Dosen Demo/i)).toBeInTheDocument();
    expect(within(participantsList).getByText(/\(Anda\)/i)).toBeInTheDocument();
    expect(within(participantsList).getByText(/Pembuat/i)).toBeInTheDocument();

    // Peserta lain juga ada
    expect(within(participantsList).getByText(/Dosen 02/i)).toBeInTheDocument();
    expect(within(participantsList).getByText(/Dosen 03/i)).toBeInTheDocument();
    expect(within(participantsList).getByText(/Dosen 04/i)).toBeInTheDocument();
  });

  it("beralih ke Mode Peek menampilkan checkbox peserta dan menonaktifkan pengisian slot", async () => {
    const user = userEvent.setup();
    renderApp("/events/event-004", "lecturer");

    await screen.findByRole("heading", { name: "Penjadwalan Sidang Periode M2", level: 1 });
    const peekModeBtn = screen.getByRole("radio", { name: /Mode Intip \(Peek\)/i });
    expect(peekModeBtn).toBeInTheDocument();

    // Beralih ke mode Peek
    await user.click(peekModeBtn);
    expect(await screen.findByText(/Mode Peek aktif/i)).toBeInTheDocument();

    // Checkbox peserta tersedia di daftar samping
    const checkboxDosen02 = screen.getByRole("checkbox", { name: /Pilih Dosen 02/i });
    expect(checkboxDosen02).toBeInTheDocument();
    expect(checkboxDosen02).toBeChecked();

    // Pada mode Peek, klik sel tidak mengubah tanda slot (tidak bisa ngisi)
    const slot = screen.getByRole("button", { name: /Rabu, 26 Agustus 2026 pukul 08:00/i });
    expect(slot).toHaveAttribute("aria-disabled", "true");
    await user.click(slot);
    expect(slot).toHaveAttribute("aria-pressed", "false");

    // Uncheck Dosen 02 dan Dosen 03
    await user.click(checkboxDosen02);
    expect(checkboxDosen02).not.toBeChecked();
    const checkboxDosen03 = screen.getByRole("checkbox", { name: /Pilih Dosen 03/i });
    await user.click(checkboxDosen03);
    expect(checkboxDosen03).not.toBeChecked();

    // Grid mengkalkulasi ketersediaan berdasarkan 2 peserta yang tersisa
    expect(screen.getByText(/Dosen Demo, Dosen 04 bisa di slot mana aja/i)).toBeInTheDocument();
    expect(screen.getByText(/2 dari 4 peserta dipilih/i)).toBeInTheDocument();

    // Peek satu peserta hanya menampilkan ketersediaan peserta tersebut
    const checkboxDosen04 = screen.getByRole("checkbox", { name: /Pilih Dosen 04/i });
    await user.click(checkboxDosen04);
    expect(screen.getByText(/Dosen Demo bisa di slot mana aja/i)).toBeInTheDocument();
    expect(screen.getByText(/1 dari 4 peserta dipilih/i)).toBeInTheDocument();

    // Kembalikan ke mode Filling
    const fillingModeBtn = screen.getByRole("radio", { name: /Mode Pengisian \(Filling\)/i });
    await user.click(fillingModeBtn);
    expect(screen.getByText(/Poll masih terbuka/i)).toBeInTheDocument();
  });
});
