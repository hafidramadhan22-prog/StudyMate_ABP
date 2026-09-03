import {
  CalendarDays,
  Check,
  ChevronDown,
  Clock3,
  ExternalLink,
  Link2,
  MapPin,
  Search,
  Users,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  DAY_MS_NUMBER,
  CalendarRangePicker,
  MAX_RANGE_DAYS,
  addDays,
  formatDateRange,
  localIsoDate,
} from "../../shared/components/CalendarRangePicker";
import { Badge, Card, TextInput } from "../../shared/components/ui";
import { heatStyle } from "../../shared/lib/heat";
import type {
  CalendarBusyInterval,
  CalendarConnection,
  CalendarEventDetail,
  LecturerAvailability,
} from "../../shared/types/domain";
import { calendarService } from "../integrations/calendar/calendar.service";
import {
  isCalendarSlotBusy,
  isLecturerAvailable,
} from "./availability.repository";

interface AvailabilityBoardProps {
  rows: LecturerAvailability[];
  calendarConnections?: CalendarConnection[];
  editableLecturerId?: string;
  onToggle?: (
    lecturerId: string,
    date: string,
    startTime: string,
    endTime: string,
  ) => void;
}

interface DateColumn {
  id: string;
  dayLabel: string;
  dateLabel: string;
}

interface TimeSlot {
  id: string;
  startTime: string;
  endTime: string;
  label: string;
}

function toMinutes(value: string): number {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
}

function toTime(value: number): string {
  return `${String(Math.floor(value / 60)).padStart(2, "0")}:${String(value % 60).padStart(2, "0")}`;
}

function makeDateColumns(startDate: string, endDate: string): DateColumn[] {
  if (!startDate || !endDate) return [];
  const start = new Date(`${startDate}T12:00:00`);
  const end = new Date(`${endDate}T12:00:00`);
  if (end < start || (end.getTime() - start.getTime()) / DAY_MS_NUMBER >= MAX_RANGE_DAYS) return [];

  const dates: DateColumn[] = [];
  for (const cursor = new Date(start); cursor <= end; cursor.setDate(cursor.getDate() + 1)) {
    dates.push({
      id: localIsoDate(cursor),
      dayLabel: new Intl.DateTimeFormat("id-ID", { weekday: "long" }).format(cursor),
      dateLabel: new Intl.DateTimeFormat("id-ID", {
        day: "numeric",
        month: "short",
        year: "numeric",
      }).format(cursor),
    });
  }
  return dates;
}

function makeTimeSlots(startTime: string, endTime: string, duration: number): TimeSlot[] {
  const start = toMinutes(startTime);
  const end = toMinutes(endTime);
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return [];

  const slots: TimeSlot[] = [];
  for (let cursor = start; cursor + duration <= end; cursor += duration) {
    const slotStart = toTime(cursor);
    const slotEnd = toTime(cursor + duration);
    slots.push({
      id: `${slotStart}-${slotEnd}`,
      startTime: slotStart,
      endTime: slotEnd,
      label: `${slotStart}-${slotEnd}`,
    });
  }
  return slots;
}

function providerName(connection?: CalendarConnection): string {
  if (connection?.status !== "connected" || !connection.provider) {
    return "Kalender belum terhubung";
  }
  return connection.provider === "google"
    ? "Google Calendar · terhubung"
    : "Microsoft Teams Calendar · terhubung";
}

function calendarEventTimeLabel(event: CalendarEventDetail): string {
  const start = new Date(event.start);
  const end = new Date(event.end);
  const dateLabel = new Intl.DateTimeFormat("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Jakarta",
  }).format(start);
  if (event.allDay) return `${dateLabel} · sepanjang hari`;
  const timeFormatter = new Intl.DateTimeFormat("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Jakarta",
  });
  return `${dateLabel} · ${timeFormatter.format(start)}-${timeFormatter.format(end)} WIB`;
}

export function AvailabilityBoard({
  rows,
  calendarConnections = [],
  editableLecturerId,
  onToggle,
}: AvailabilityBoardProps) {
  const today = localIsoDate(new Date());
  const [selectedLecturerId, setSelectedLecturerId] = useState<string>("all");
  const [comparisonIds, setComparisonIds] = useState<string[]>(() => rows.map((row) => row.lecturerId));
  const [search, setSearch] = useState("");
  const [startDate, setStartDate] = useState(today);
  const [endDate, setEndDate] = useState(() => addDays(today, 4));
  const [startTime, setStartTime] = useState("08:00");
  const [endTime, setEndTime] = useState("17:00");
  const [slotDuration, setSlotDuration] = useState(60);
  const [datePickerOpen, setDatePickerOpen] = useState(false);
  const [busyByLecturer, setBusyByLecturer] = useState<
    Record<string, CalendarBusyInterval[]>
  >({});
  const [calendarBusyLoading, setCalendarBusyLoading] = useState(false);
  const [calendarBusyError, setCalendarBusyError] = useState<string | null>(null);
  const [calendarEvents, setCalendarEvents] = useState<CalendarEventDetail[]>([]);
  const [calendarEventsLoading, setCalendarEventsLoading] = useState(false);
  const [calendarEventsError, setCalendarEventsError] = useState<string | null>(null);
  const [selectedCalendarEvent, setSelectedCalendarEvent] = useState<CalendarEventDetail | null>(null);
  const datePickerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!datePickerOpen) return;
    const closeOnOutsideClick = (event: MouseEvent) => {
      if (!datePickerRef.current?.contains(event.target as Node)) setDatePickerOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDatePickerOpen(false);
    };
    document.addEventListener("mousedown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [datePickerOpen]);

  const normalizedSearch = search.trim().toLowerCase();
  const filteredRows = rows.filter(
    (row) =>
      !normalizedSearch ||
      row.lecturerName.toLowerCase().includes(normalizedSearch) ||
      (normalizedSearch.length <= 3 && row.lecturerCode.toLowerCase().includes(normalizedSearch)),
  );
  const calendarByLecturer = useMemo(
    () =>
      new Map(
        calendarConnections.map((connection) => [
          connection.lecturerId,
          connection,
        ]),
      ),
    [calendarConnections],
  );
  const selectedLecturer = rows.find((row) => row.lecturerId === selectedLecturerId);
  const selectedCalendar = selectedLecturer
    ? calendarByLecturer.get(selectedLecturer.lecturerId)
    : undefined;
  const ownCalendar = editableLecturerId
    ? calendarByLecturer.get(editableLecturerId)
    : undefined;
  const ownCalendarIsVisible = Boolean(
    editableLecturerId &&
      (selectedLecturer
        ? selectedLecturer.lecturerId === editableLecturerId
        : comparisonIds.includes(editableLecturerId)),
  );
  const canReadVisibleCalendarDetails =
    ownCalendarIsVisible &&
    ownCalendar?.provider === "google" &&
    ownCalendar.status === "connected";
  const connectedCalendarCount = comparisonIds.filter(
    (lecturerId) => calendarByLecturer.get(lecturerId)?.status === "connected",
  ).length;
  const activeRows = useMemo(
    () =>
      selectedLecturer
        ? [selectedLecturer]
        : rows.filter((row) => comparisonIds.includes(row.lecturerId)),
    [comparisonIds, rows, selectedLecturer],
  );
  const activeConnectedCalendarCount = activeRows.filter(
    (row) => calendarByLecturer.get(row.lecturerId)?.status === "connected",
  ).length;

  const timeError = toMinutes(endTime) <= toMinutes(startTime)
    ? "Jam selesai harus lebih akhir dari jam mulai."
    : "";

  const dates = useMemo(
    () => makeDateColumns(startDate, endDate),
    [startDate, endDate],
  );
  const timeSlots = useMemo(
    () => makeTimeSlots(startTime, endTime, slotDuration),
    [startTime, endTime, slotDuration],
  );

  useEffect(() => {
    const connectedLecturerIds = activeRows
      .filter(
        (row) =>
          calendarByLecturer.get(row.lecturerId)?.status === "connected",
      )
      .map((row) => row.lecturerId);

    if (timeError || connectedLecturerIds.length === 0) {
      setBusyByLecturer({});
      setCalendarBusyError(null);
      setCalendarBusyLoading(false);
      return;
    }

    let active = true;
    setCalendarBusyLoading(true);
    setCalendarBusyError(null);

    const timeFrom = `${startDate}T${startTime}:00+07:00`;
    const timeTo = `${endDate}T${endTime}:00+07:00`;

    void Promise.allSettled(
      connectedLecturerIds.map(async (lecturerId) => ({
        lecturerId,
        result: await calendarService.freeBusy(lecturerId, timeFrom, timeTo),
      })),
    ).then((results) => {
      if (!active) return;
      const nextBusy: Record<string, CalendarBusyInterval[]> = {};
      let failed = 0;

      for (const result of results) {
        if (result.status === "fulfilled") {
          nextBusy[result.value.lecturerId] = result.value.result.busy;
        } else {
          failed += 1;
        }
      }

      setBusyByLecturer(nextBusy);
      setCalendarBusyLoading(false);
      setCalendarBusyError(
        failed > 0
          ? `${failed} kalender gagal dibaca. Coba muat ulang atau hubungkan ulang kalender.`
          : null,
      );
    });

    return () => {
      active = false;
    };
  }, [
    activeRows,
    calendarByLecturer,
    endDate,
    endTime,
    startDate,
    startTime,
    timeError,
  ]);

  useEffect(() => {
    if (!canReadVisibleCalendarDetails || timeError) {
      setCalendarEvents([]);
      setCalendarEventsError(null);
      setCalendarEventsLoading(false);
      setSelectedCalendarEvent(null);
      return;
    }

    let active = true;
    setCalendarEventsLoading(true);
    setCalendarEventsError(null);
    setSelectedCalendarEvent(null);
    const timeFrom = `${startDate}T${startTime}:00+07:00`;
    const timeTo = `${endDate}T${endTime}:00+07:00`;

    void calendarService.events(timeFrom, timeTo)
      .then((result) => {
        if (!active) return;
        setCalendarEvents(result.events);
        setCalendarEventsLoading(false);
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setCalendarEvents([]);
        setCalendarEventsLoading(false);
        setCalendarEventsError(
          caught instanceof Error
            ? caught.message
            : "Detail agenda Google Calendar gagal dibaca.",
        );
      });

    return () => {
      active = false;
    };
  }, [
    canReadVisibleCalendarDetails,
    endDate,
    endTime,
    startDate,
    startTime,
    timeError,
  ]);

  useEffect(() => {
    if (!selectedCalendarEvent) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setSelectedCalendarEvent(null);
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [selectedCalendarEvent]);

  const slotCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const date of dates) {
      for (const time of timeSlots) {
        counts.set(
          `${date.id}_${time.id}`,
          activeRows.filter((row) =>
            isLecturerAvailable(row, date.id, time.startTime, time.endTime) &&
            !isCalendarSlotBusy(
              busyByLecturer[row.lecturerId] ?? [],
              date.id,
              time.startTime,
              time.endTime,
            ),
          ).length,
        );
      }
    }
    return counts;
  }, [activeRows, busyByLecturer, dates, timeSlots]);

  const slotCalendarBusyCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const date of dates) {
      for (const time of timeSlots) {
        counts.set(
          `${date.id}_${time.id}`,
          activeRows.filter((row) =>
            isCalendarSlotBusy(
              busyByLecturer[row.lecturerId] ?? [],
              date.id,
              time.startTime,
              time.endTime,
            ),
          ).length,
        );
      }
    }
    return counts;
  }, [activeRows, busyByLecturer, dates, timeSlots]);

  const calendarBusyIntervalCount = Object.values(busyByLecturer).reduce(
    (total, intervals) => total + intervals.length,
    0,
  );

  const toggleComparedLecturer = (lecturerId: string) => {
    setComparisonIds((current) =>
      current.includes(lecturerId)
        ? current.filter((id) => id !== lecturerId)
        : [...current, lecturerId],
    );
  };

  return (
    <div className="mx-auto w-full max-w-[1180px] space-y-5">
      <Card className="overflow-hidden p-0">
        <div className="border-b border-line/50 p-5 sm:p-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.13em] text-primary">Availability dosen</p>
              <h2 className="mt-2 text-xl font-extrabold tracking-tight text-ink">Cari dosen atau lihat gabungan</h2>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">Gabungkan hanya dosen yang ingin dibandingkan. Warna lebih pekat berarti lebih banyak dosen tersedia.</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <div ref={datePickerRef} className="relative">
                <button
                  type="button"
                  aria-label="Pilih rentang tanggal"
                  aria-expanded={datePickerOpen}
                  onClick={() => setDatePickerOpen((current) => !current)}
                  className="inline-flex min-h-11 items-center gap-3 rounded-lg bg-primary px-4 py-2.5 text-left text-white shadow-sm transition-all duration-200 ease-out hover:scale-[0.98] hover:bg-primary/90 hover:shadow-md active:scale-[0.95] active:shadow-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                >
                  <CalendarDays size={18} aria-hidden="true" />
                  <span>
                    <span className="block text-[10px] font-bold uppercase tracking-[0.1em] text-white/70">Pilih tanggal</span>
                    <span className="mt-0.5 block text-xs font-black">{formatDateRange(startDate, endDate)}</span>
                  </span>
                  <ChevronDown size={16} aria-hidden="true" />
                </button>
                {datePickerOpen && (
                  <CalendarRangePicker
                    startDate={startDate}
                    endDate={endDate}
                    maxDays={MAX_RANGE_DAYS}
                    ariaLabel="Pilih rentang tanggal availability"
                    onChange={(start, end) => {
                      setStartDate(start);
                      setEndDate(end);
                    }}
                    onClose={() => setDatePickerOpen(false)}
                  />
                )}
              </div>
              <div className="flex items-center gap-2 text-xs font-semibold text-muted"><Users size={15} aria-hidden="true" /> {rows.length} dosen</div>
            </div>
          </div>

          <div className="mt-5 grid gap-3 md:grid-cols-[minmax(0,1fr)_260px]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" size={18} aria-hidden="true" />
              <TextInput aria-label="Cari availability dosen" className="input pl-11" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Cari nama atau kode dosen" />
            </div>
            <label className="text-xs font-bold text-muted">
              Lihat satu dosen
              <select
                aria-label="Lihat availability per dosen"
                className="input mt-2"
                value={selectedLecturerId === "all" ? "" : selectedLecturerId}
                onChange={(event) => setSelectedLecturerId(event.target.value || "all")}
              >
                <option value="">Mode gabungan</option>
                {rows.map((row) => <option key={row.lecturerId} value={row.lecturerId}>{row.lecturerCode}</option>)}
              </select>
            </label>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button type="button" onClick={() => setSelectedLecturerId("all")} aria-pressed={selectedLecturerId === "all"} className={`rounded-lg px-4 py-2 text-xs font-bold transition-all duration-200 ease-out shadow-sm hover:scale-[0.98] hover:shadow-md active:scale-[0.95] active:shadow-lg ${selectedLecturerId === "all" ? "bg-primary text-white" : "bg-black/[0.05] text-muted hover:bg-black/[0.08]"}`}>Gabungan</button>
            <span className="text-xs font-semibold text-muted">{selectedLecturerId === "all" ? `${comparisonIds.length} dosen dipilih` : selectedLecturer?.lecturerCode}</span>
          </div>

          {selectedLecturerId === "all" ? (
            <div className="mt-4 rounded-xl border border-line/50 bg-black/[0.02] p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-extrabold text-ink">Dosen dalam gabungan</p>
                  <p className="mt-1 text-xs text-muted">Klik kode untuk memasukkan atau mengeluarkan dosen. {connectedCalendarCount}/{comparisonIds.length} kalender terhubung.</p>
                </div>
                <div className="flex gap-3">
                  <button type="button" className="text-xs font-bold text-primary hover:underline" onClick={() => setComparisonIds(Array.from(new Set([...comparisonIds, ...filteredRows.map((row) => row.lecturerId)])))}>Pilih semua hasil</button>
                  <button type="button" className="text-xs font-bold text-muted hover:text-primary" onClick={() => setComparisonIds([])}>Bersihkan</button>
                </div>
              </div>
              {filteredRows.length === 0 ? (
                <p className="mt-3 rounded-lg border border-dashed border-line bg-white p-4 text-center text-sm text-muted">Dosen tidak ditemukan.</p>
              ) : (
                <div className="mt-3 flex max-h-28 flex-wrap gap-2 overflow-y-auto pr-1" aria-label="Pilihan dosen gabungan">
                  {filteredRows.map((row) => {
                    const selected = comparisonIds.includes(row.lecturerId);
                    const calendar = calendarByLecturer.get(row.lecturerId);
                    return (
                      <button
                        key={row.lecturerId}
                        type="button"
                        aria-label={`Gabungkan ${row.lecturerName} (${row.lecturerCode})`}
                        aria-pressed={selected}
                        title={`${row.lecturerName} · ${providerName(calendar)}`}
                        onClick={() => toggleComparedLecturer(row.lecturerId)}
                        className={`inline-flex min-h-9 items-center gap-2 rounded-md border px-3 py-1.5 text-xs font-bold transition-all duration-150 ${selected ? "border-primary bg-primary text-white shadow-sm" : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"}`}
                      >
                        <span className={`h-2 w-2 rounded-full ${calendar?.status === "connected" ? selected ? "bg-white" : "bg-primary" : selected ? "bg-white/50" : "bg-line"}`} aria-hidden="true" />
                        {row.lecturerCode}
                        {selected && <Check size={13} aria-hidden="true" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          ) : selectedLecturer ? (
            <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-line/50 bg-black/[0.02] px-4 py-3">
              <span className="grid h-9 min-w-9 place-items-center rounded-md bg-ink px-2 text-xs font-bold text-white" title={selectedLecturer.lecturerName}>{selectedLecturer.lecturerCode}</span>
              <Badge tone={selectedCalendar?.status === "connected" ? "success" : "warning"}><Link2 size={13} aria-hidden="true" /> {providerName(selectedCalendar)}</Badge>
              <span className="text-xs text-muted">Mode baca per dosen; hanya kode singkat yang ditampilkan.</span>
            </div>
          ) : null}

          <div className="mt-5 flex flex-col gap-4 rounded-xl border border-line/40 bg-white p-4 lg:flex-row lg:items-end lg:justify-between">
            <div className="flex items-start gap-3">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-ink text-white"><Clock3 size={17} aria-hidden="true" /></span>
              <div>
                <p className="text-sm font-extrabold text-ink">Atur tampilan jam</p>
                <p className="mt-1 text-xs text-muted">Slot pada tabel langsung mengikuti jam dan durasi yang dipilih.</p>
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-3 lg:w-[620px]">
              <label className="text-xs font-bold text-muted">
                Jam mulai
                <TextInput aria-label="Jam mulai availability" type="time" value={startTime} onChange={(event) => setStartTime(event.target.value)} />
              </label>
              <label className="text-xs font-bold text-muted">
                Jam selesai
                <TextInput aria-label="Jam selesai availability" type="time" value={endTime} onChange={(event) => setEndTime(event.target.value)} />
              </label>
              <label className="text-xs font-bold text-muted">
                Durasi slot
                <select aria-label="Durasi slot availability" className="input" value={slotDuration} onChange={(event) => setSlotDuration(Number(event.target.value))}>
                  <option value={30}>30 menit</option>
                  <option value={60}>1 jam</option>
                  <option value={120}>2 jam</option>
                  <option value={180}>3 jam</option>
                  <option value={240}>4 jam</option>
                  <option value={300}>5 jam</option>
                  <option value={360}>6 jam</option>
                </select>
              </label>
            </div>
          </div>
          {timeError && <p className="mt-3 text-xs font-bold text-primary" role="alert">{timeError}</p>}
          {calendarBusyLoading && !timeError && (
            <p className="mt-3 text-xs font-semibold text-muted" role="status">
              Membaca jadwal sibuk dari kalender terhubung…
            </p>
          )}
          {!calendarBusyLoading && !calendarBusyError && activeConnectedCalendarCount > 0 && (
            <p className="mt-3 text-xs font-semibold text-ink" role="status">
              {calendarBusyIntervalCount > 0
                ? `${calendarBusyIntervalCount} interval sibuk berhasil dibaca dari kalender · zona waktu WIB.`
                : "Kalender berhasil dibaca; tidak ada jadwal sibuk pada rentang WIB ini."}
            </p>
          )}
          {calendarBusyError && (
            <p className="mt-3 text-xs font-bold text-primary" role="alert">
              {calendarBusyError}
            </p>
          )}
          {calendarEventsLoading && (
            <p className="mt-2 text-xs font-semibold text-muted" role="status">
              Membaca judul dan deskripsi agenda Google Calendar Anda…
            </p>
          )}
          {calendarEventsError && (
            <p className="mt-2 text-xs font-bold text-primary" role="alert">
              {calendarEventsError}
            </p>
          )}
          {!calendarEventsLoading && !calendarEventsError && canReadVisibleCalendarDetails && (
            <p className="mt-2 text-xs font-semibold text-muted">
              {calendarEvents.length} agenda Google Calendar Anda ditemukan. Klik badge agenda pada tabel untuk melihat judul dan deskripsinya.
            </p>
          )}
          {selectedCalendarEvent && (
            <div
              className="fixed inset-0 z-[90] flex items-center justify-center bg-black/40 p-4"
              role="presentation"
              onMouseDown={(event) => {
                if (event.target === event.currentTarget) setSelectedCalendarEvent(null);
              }}
            >
              <section
                role="dialog"
                aria-modal="true"
                aria-labelledby="calendar-event-title"
                className="max-h-[85vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-line/50 bg-white p-5 text-left shadow-xl sm:p-6"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-primary">Agenda Google Calendar Anda</p>
                    <h3 id="calendar-event-title" className="mt-1 break-words text-xl font-extrabold tracking-tight text-ink">{selectedCalendarEvent.title}</h3>
                    <p className="mt-2 text-xs font-semibold text-muted">{calendarEventTimeLabel(selectedCalendarEvent)}</p>
                  </div>
                  <button type="button" className="icon-button shrink-0" aria-label="Tutup detail agenda" onClick={() => setSelectedCalendarEvent(null)}><X size={17} aria-hidden="true" /></button>
                </div>
                <div className="mt-5 rounded-xl bg-black/[0.02] p-4">
                  <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-muted">Deskripsi agenda</p>
                  {selectedCalendarEvent.description ? (
                    <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-ink">{selectedCalendarEvent.description}</p>
                  ) : (
                    <p className="mt-2 text-sm italic text-muted">Agenda ini tidak memiliki deskripsi di Google Calendar.</p>
                  )}
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-3 text-xs font-semibold text-muted">
                  {selectedCalendarEvent.location && <span className="inline-flex items-center gap-1.5"><MapPin size={13} aria-hidden="true" /> {selectedCalendarEvent.location}</span>}
                  {selectedCalendarEvent.htmlLink && <a className="inline-flex items-center gap-1.5 text-primary hover:underline" href={selectedCalendarEvent.htmlLink} target="_blank" rel="noreferrer">Buka di Google Calendar <ExternalLink size={12} aria-hidden="true" /></a>}
                </div>
              </section>
            </div>
          )}
        </div>

        {activeRows.length === 0 ? (
          <div className="p-10 text-center">
            <Users className="mx-auto text-line" aria-hidden="true" />
            <h3 className="mt-3 font-extrabold text-ink">Pilih minimal satu dosen</h3>
            <p className="mt-1 text-sm text-muted">Centang dosen yang ingin dimasukkan ke tampilan gabungan.</p>
          </div>
        ) : timeError || dates.length === 0 || timeSlots.length === 0 ? (
          <div className="p-10 text-center">
            <Clock3 className="mx-auto text-line" aria-hidden="true" />
            <h3 className="mt-3 font-extrabold text-ink">Periksa rentang pencarian</h3>
            <p className="mt-1 text-sm text-muted">Tanggal dan jam yang valid diperlukan untuk menampilkan availability.</p>
          </div>
        ) : (
          <div className="overflow-x-auto p-4 sm:p-6">
            <table className="mx-auto w-max border-separate border-spacing-1.5" aria-label="Grid availability dosen">
              <thead>
                <tr>
                  <th scope="col" className="sticky left-0 z-10 w-24 min-w-24 bg-white px-2 pb-2 text-left text-xs font-bold uppercase tracking-wide text-muted">Waktu</th>
                  {dates.map((date) => (
                    <th key={date.id} scope="col" className="w-32 min-w-32 px-2 pb-2 text-center">
                      <span className="block text-sm font-extrabold capitalize text-ink">{date.dayLabel}</span>
                      <span className="mt-0.5 block text-[11px] font-semibold text-muted">{date.dateLabel}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {timeSlots.map((time) => (
                  <tr key={time.id}>
                    <th scope="row" className="sticky left-0 z-10 whitespace-nowrap bg-white px-2 text-left text-xs font-bold text-muted">{time.label}</th>
                    {dates.map((date) => {
                      const slotId = `${date.id}_${time.id}`;
                      const count = slotCounts.get(slotId) ?? 0;
                      const calendarBusyCount = slotCalendarBusyCounts.get(slotId) ?? 0;
                      const calendarBusy = selectedLecturer
                        ? isCalendarSlotBusy(
                            busyByLecturer[selectedLecturer.lecturerId] ?? [],
                            date.id,
                            time.startTime,
                            time.endTime,
                          )
                        : false;
                      const calendarEvent = canReadVisibleCalendarDetails
                        ? calendarEvents.find((event) =>
                            isCalendarSlotBusy(
                              [{ start: event.start, end: event.end }],
                              date.id,
                              time.startTime,
                              time.endTime,
                            ),
                          )
                        : undefined;
                      const available = selectedLecturer
                        ? isLecturerAvailable(
                            selectedLecturer,
                            date.id,
                            time.startTime,
                            time.endTime,
                          ) && !calendarBusy
                        : false;
                      const editable =
                        selectedLecturer?.lecturerId === editableLecturerId &&
                        Boolean(onToggle) &&
                        !calendarBusy;
                      const label = selectedLecturer
                        ? `${selectedLecturer.lecturerName}, ${date.dayLabel} ${date.dateLabel} ${time.label}: ${calendarBusy ? "sibuk di kalender" : available ? "tersedia" : "tidak tersedia"}`
                        : `${date.dayLabel} ${date.dateLabel} ${time.label}: ${count} dari ${activeRows.length} dosen tersedia`;
                      const cellClass = selectedLecturer
                        ? calendarBusy
                          ? "border-primary/25 bg-primary-soft/40 text-ink"
                          : available
                          ? "border-primary bg-primary text-white shadow-sm"
                          : "border-line/50 bg-white text-muted"
                        : "";
                      const cellStyle = selectedLecturer ? undefined : heatStyle(count, activeRows.length);

                      return (
                        <td key={slotId} className="p-0.5 text-center">
                          {calendarEvent && selectedLecturer && canReadVisibleCalendarDetails ? (
                            <button type="button" aria-label={`${label}. Buka detail ${calendarEvent.title}`} onClick={() => setSelectedCalendarEvent(calendarEvent)} className={`grid min-h-14 w-32 place-items-center rounded-lg border px-2 text-xs font-bold transition-all duration-150 ease-out hover:scale-[0.98] hover:shadow-md active:scale-[0.95] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 ${cellClass}`} style={cellStyle}>
                              <span className="flex max-w-full flex-col items-center gap-1">
                                <CalendarDays size={14} aria-hidden="true" />
                                <span className="max-w-[104px] truncate" title={calendarEvent.title}>{calendarEvent.title}</span>
                              </span>
                            </button>
                          ) : editable && selectedLecturer ? (
                            <button type="button" aria-label={label} aria-pressed={available} onClick={() => onToggle?.(selectedLecturer.lecturerId, date.id, time.startTime, time.endTime)} className={`grid min-h-14 w-32 place-items-center rounded-lg border px-2 text-xs font-bold transition-all duration-150 ease-out hover:scale-[0.98] hover:shadow-md active:scale-[0.95] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 ${cellClass}`} style={cellStyle}>
                              {available ? <Check size={18} aria-hidden="true" /> : "Pilih"}
                            </button>
                          ) : (
                            <div role="gridcell" aria-label={label} className={`grid min-h-14 w-32 place-items-center rounded-lg border px-2 text-xs font-bold ${cellClass}`} style={cellStyle}>
                              {selectedLecturer ? (calendarBusy ? "Kalender" : available ? <Check size={18} aria-hidden="true" /> : "-") : (
                                <span className="flex flex-col items-center gap-1">
                                  <span>{count}/{activeRows.length}</span>
                                  {calendarBusyCount > 0 && (calendarEvent && canReadVisibleCalendarDetails ? (
                                    <button
                                      type="button"
                                      className="inline-flex max-w-[112px] items-center gap-1 rounded-full bg-primary px-2 py-1 text-[9px] font-bold text-white shadow-sm transition-all hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1"
                                      aria-label={`Buka detail agenda ${calendarEvent.title}`}
                                      title={`${calendarEvent.title}: klik untuk melihat deskripsi`}
                                      onClick={() => setSelectedCalendarEvent(calendarEvent)}
                                    >
                                      <CalendarDays size={9} aria-hidden="true" />
                                      <span className="truncate">{calendarBusyCount} agenda</span>
                                    </button>
                                  ) : (
                                    <span
                                      className="inline-flex items-center gap-1 rounded-full bg-ink/85 px-1.5 py-0.5 text-[9px] font-bold text-white"
                                      title="Detail agenda dosen lain disembunyikan"
                                    >
                                      <CalendarDays size={9} aria-hidden="true" /> {calendarBusyCount}
                                    </span>
                                  ))}
                                </span>
                              )}
                            </div>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-line/50 bg-black/[0.02] px-5 py-4 text-xs text-muted sm:px-6">
          <p>{selectedLecturerId === "all" ? "Hasil gabungan menghitung dosen yang dicentang; jadwal sibuk dari kalender selalu mengurangi availability." : selectedLecturerId === editableLecturerId ? "Klik slot untuk mengubah availability. Slot sibuk dari kalender tidak dapat ditimpa." : "Availability dosen lain ditampilkan dalam mode baca-saja."}</p>
          {selectedLecturerId === "all" ? (
            <div className="flex items-center gap-2 font-bold" aria-label={`Skala availability 0 sampai ${activeRows.length} dosen`}>
              <span>0/{activeRows.length}</span>
              <span className="flex overflow-hidden rounded-md border border-line/60">
                {[0, 1, 2, 3, 4, 5].map((level) => <span key={level} className="h-4 w-8 border-0" style={heatStyle(level, 5)} aria-hidden="true" />)}
              </span>
              <span>{activeRows.length}/{activeRows.length}</span>
            </div>
          ) : (
            <div className="flex items-center gap-3 font-semibold">
              <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-white ring-1 ring-line" /> Tidak tersedia</span>
              <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-primary" /> Tersedia</span>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
