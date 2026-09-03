import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AvailabilityBoard } from "../features/availability/AvailabilityBoard";
import { isCalendarSlotBusy } from "../features/availability/availability.repository";
import { calendarService } from "../features/integrations/calendar/calendar.service";
import { renderApp } from "./renderApp";

afterEach(() => vi.restoreAllMocks());

describe("jadwal sibuk kalender", () => {
  it("mengubah waktu UTC dari Google Calendar ke slot WIB", () => {
    const busy = [
      {
        start: "2026-08-21T03:30:00Z",
        end: "2026-08-21T04:30:00Z",
      },
    ];

    expect(isCalendarSlotBusy(busy, "2026-08-21", "10:00", "11:00")).toBe(true);
    expect(isCalendarSlotBusy(busy, "2026-08-21", "11:00", "12:00")).toBe(true);
    expect(isCalendarSlotBusy(busy, "2026-08-21", "09:00", "10:00")).toBe(false);
    expect(isCalendarSlotBusy(busy, "2026-08-21", "12:00", "13:00")).toBe(false);
  });

  it("tidak menganggap acara 10.30 UTC sebagai acara 10.30 WIB", () => {
    const busy = [
      {
        start: "2026-08-21T10:30:00Z",
        end: "2026-08-21T11:30:00Z",
      },
    ];

    expect(isCalendarSlotBusy(busy, "2026-08-21", "10:00", "12:00")).toBe(false);
  });
});

describe("availability dosen", () => {
  it("badge agenda pada mode gabungan membuka judul dan deskripsi kalender sendiri", async () => {
    const user = userEvent.setup();
    const current = new Date();
    const date = [
      current.getFullYear(),
      String(current.getMonth() + 1).padStart(2, "0"),
      String(current.getDate()).padStart(2, "0"),
    ].join("-");
    const eventStart = `${date}T08:15:00+07:00`;
    const eventEnd = `${date}T08:45:00+07:00`;

    vi.spyOn(calendarService, "freeBusy").mockImplementation(
      async (lecturerId, timeFrom, timeTo) => ({
        lecturerId,
        from: timeFrom,
        to: timeTo,
        busy: [{ start: eventStart, end: eventEnd }],
      }),
    );
    vi.spyOn(calendarService, "events").mockImplementation(
      async (timeFrom, timeTo) => ({
        lecturerId: "demo-lecturer",
        from: timeFrom,
        to: timeTo,
        timezone: "Asia/Jakarta",
        events: [{
          id: "calendar-event-1",
          title: "Rapat Kurikulum",
          description: "Membahas revisi mata kuliah semester ganjil.",
          location: "Ruang Rapat Fakultas",
          start: eventStart,
          end: eventEnd,
          allDay: false,
          htmlLink: "https://calendar.google.com/calendar/event?eid=demo",
        }],
      }),
    );

    render(
      <AvailabilityBoard
        rows={[{
          lecturerId: "demo-lecturer",
          lecturerName: "Dosen Demo",
          lecturerEmail: "dosen.demo@telkomuniversity.ac.id",
          lecturerCode: "DMD",
          recurringAvailableSlots: [],
          slotOverrides: {},
          updatedAt: new Date().toISOString(),
        }]}
        calendarConnections={[{
          lecturerId: "demo-lecturer",
          provider: "google",
          status: "connected",
        }]}
        editableLecturerId="demo-lecturer"
      />,
    );

    await user.click(await screen.findByRole("button", { name: /Buka detail agenda Rapat Kurikulum/i }));

    expect(screen.getByRole("dialog", { name: "Rapat Kurikulum" })).toBeInTheDocument();
    expect(screen.getByText("Membahas revisi mata kuliah semester ganjil.")).toBeInTheDocument();
    expect(screen.getByText("Ruang Rapat Fakultas")).toBeInTheDocument();
  });

  it("Dosen dapat mengubah availability pada tanggal tertentu", async () => {
    const user = userEvent.setup();
    renderApp("/availability", "lecturer");

    expect(await screen.findByText(/Cari dosen atau lihat gabungan/i)).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: /Lihat availability per dosen/i }), "demo-lecturer");

    const slot = screen.getAllByRole("button", { name: /Dosen Demo, .*: (tidak )?tersedia/i })[0];
    const previousValue = slot.getAttribute("aria-pressed");
    await user.click(slot);

    await waitFor(() => expect(slot).toHaveAttribute("aria-pressed", previousValue === "true" ? "false" : "true"));
    expect(screen.getByText(/Availability tanggal tersebut tersimpan/i)).toBeInTheDocument();
  });

  it("Gabungan dapat memilih dosen melalui pencarian nama atau kode", async () => {
    const user = userEvent.setup();
    renderApp("/availability", "lecturer");

    expect(await screen.findByText(/Dosen dalam gabungan/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Bersihkan" }));

    const search = screen.getByRole("textbox", { name: /Cari availability dosen/i });
    await user.type(search, "DSA");
    await user.click(screen.getByRole("button", { name: /Gabungkan Dosen 02.*DSA/i }));
    await user.clear(search);
    await user.type(search, "DSB");
    await user.click(screen.getByRole("button", { name: /Gabungkan Dosen 03.*DSB/i }));

    expect(screen.getByText("2 dosen dipilih")).toBeInTheDocument();
    expect(screen.getAllByLabelText(/dari 2 dosen tersedia/i).length).toBeGreaterThan(0);
  });

  it("Gabungan memuat 20 dosen dalam selector ringkas dan skala heatmap", async () => {
    renderApp("/availability", "lecturer");

    expect(await screen.findByText("20 dosen")).toBeInTheDocument();
    expect(screen.getByLabelText(/Skala availability 0 sampai 20 dosen/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Gabungkan Dosen 20.*DSS/i })).toBeInTheDocument();
  });

  it("Rentang tanggal, jam, dan durasi slot dapat dikustom", async () => {
    const user = userEvent.setup();
    renderApp("/availability", "lecturer");
    await screen.findByText(/Cari dosen atau lihat gabungan/i);

    const firstDate = new Date();
    firstDate.setDate(firstDate.getDate() + 2);
    const secondDate = new Date(firstDate);
    secondDate.setDate(secondDate.getDate() + 2);
    const fullDate = (date: Date) => new Intl.DateTimeFormat("id-ID", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(date);
    const longDate = (date: Date) => new Intl.DateTimeFormat("id-ID", {
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(date);

    const pickerButton = screen.getByRole("button", { name: /Pilih rentang tanggal/i });
    await user.click(pickerButton);
    expect(screen.getByRole("dialog", { name: /Pilih rentang tanggal availability/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: `Pilih ${fullDate(firstDate)}` }));
    await user.click(screen.getByRole("button", { name: `Pilih ${fullDate(secondDate)}` }));

    fireEvent.change(screen.getByLabelText(/Jam mulai availability/i), { target: { value: "09:00" } });
    fireEvent.change(screen.getByLabelText(/Jam selesai availability/i), { target: { value: "15:00" } });
    fireEvent.change(screen.getByLabelText(/Durasi slot availability/i), { target: { value: "360" } });

    expect(pickerButton).toHaveTextContent(longDate(firstDate));
    expect(pickerButton).toHaveTextContent(longDate(secondDate));
    expect(screen.getAllByText("09:00-15:00").length).toBeGreaterThan(0);
  });

  it("Koneksi kalender ditandai jelas sebagai simulasi frontend", async () => {
    const user = userEvent.setup();
    renderApp("/availability", "lecturer");

    await user.click(await screen.findByRole("button", { name: /Simulasikan Google/i }));
    expect(await screen.findByText(/Simulasi Google Calendar diaktifkan/i)).toBeInTheDocument();
    expect(screen.getByText(/Google · simulasi/i)).toBeInTheDocument();
  });

  it("Admin dapat melihat availability tetapi tidak mengubahnya", async () => {
    const user = userEvent.setup();
    renderApp("/admin/availability", "admin");

    expect(await screen.findByRole("heading", { name: /Availability seluruh dosen/i })).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: /Lihat availability per dosen/i }), "demo-lecturer");
    expect(screen.queryByRole("button", { name: /Dosen Demo, .*: (tidak )?tersedia/i })).not.toBeInTheDocument();
    expect(screen.getAllByLabelText(/Dosen Demo, .*: (tidak )?tersedia/i).length).toBeGreaterThan(0);
  });
});
