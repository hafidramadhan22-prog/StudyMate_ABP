import {
  CalendarDays,
  Check,
  Copy,
  Edit3,
  Eye,
  Plus,
  Search,
  Send,
  Users,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  CalendarPreviewCard,
  EventCard,
  EventStatusBadge,
  formatEventDate,
} from "./MeetingCards";
import { EventPollGrid } from "./EventPollGrid";
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  Toast,
} from "../../shared/components/feedback";
import {
  Button,
  FormField,
  TextInput,
} from "../../shared/components/ui";
import {
  CalendarRangePicker,
  formatDateRange,
  MAX_EVENT_RANGE_DAYS,
} from "../../shared/components/CalendarRangePicker";
import { TimeRangeSlider, type TimeRange } from "../../shared/components/TimeRangeSlider";
import { DEFAULT_TIMEZONE, MEETING_TIMEZONES } from "../../shared/config/product";
import { useAuth } from "../auth/AuthContext";
import { availabilityService } from "../availability/availability.repository";
import { eventsService } from "./meeting.repository";
import type {
  AcademicEvent,
  CalendarPreview,
  EventCreateInput,
  LecturerAvailability,
  ManagedUser,
} from "../../shared/types/domain";

function calendarPreview(event: AcademicEvent): CalendarPreview {
  return {
    title: event.title,
    description: event.agenda,
    date: event.date,
    startTime: event.startTime,
    endTime: event.endTime,
    location: event.location,
    participantNames: [
      event.createdBy.name,
      ...event.participants.map((participant) => participant.name),
    ],
  };
}

function useMyEvents() {
  const { user } = useAuth();
  const [events, setEvents] = useState<AcademicEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      setEvents(await eventsService.listForUser(user));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Event belum dapat dimuat.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { user, events, loading, error, reload };
}

export function EventsPage() {
  const { events, loading, error, reload } = useMyEvents();

  const sortedEvents = useMemo(() => {
    return [...events].sort((a, b) => {
      const dateCompare = a.date.localeCompare(b.date);
      if (dateCompare !== 0) return dateCompare;
      return a.startTime.localeCompare(b.startTime);
    });
  }, [events]);

  return (
    <div className="mx-auto w-full max-w-3xl space-y-7">
      <div>
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
            Events
          </h1>
          <Link to="/events/new">
            <Button>
              <Plus size={15} /> Event Baru
            </Button>
          </Link>
        </div>
        <p className="mt-1.5 text-sm text-muted">Semua koordinasi dan undangan meeting Anda.</p>
      </div>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void reload()} />
      ) : sortedEvents.length === 0 ? (
        <EmptyState
          title="Belum ada event"
          description="Mulai koordinasi dengan menentukan agenda, waktu, dan peserta."
          action={
            <Link to="/events/new">
              <Button>Buat Event Sekarang</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {sortedEvents.map((event) => (
            <EventCard key={event.id} event={event} to={`/events/${event.id}`} />
          ))}
        </div>
      )}
    </div>
  );
}

interface EventFormState {
  title: string;
  agenda: string;
  dateStart: string;
  dateEnd: string;
  timeRange: TimeRange;
  timezone: string;
  location: string;
}

function tomorrowDate(): string {
  const value = new Date();
  value.setDate(value.getDate() + 1);
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const initialEventForm: EventFormState = {
  title: "",
  agenda: "",
  dateStart: tomorrowDate(),
  dateEnd: tomorrowDate(),
  timeRange: { start: "07:00", end: "17:00" },
  timezone: DEFAULT_TIMEZONE,
  location: "",
};

export function NewEventPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState(initialEventForm);
  const [datePickerOpen, setDatePickerOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [participantSearch, setParticipantSearch] = useState("");
  const [availabilityRows, setAvailabilityRows] = useState<LecturerAvailability[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);

  const directory: ManagedUser[] = availabilityRows
    .filter((item) => item.lecturerId !== user?.id)
    .map((item) => ({
      id: item.lecturerId,
      name: item.lecturerName,
      email: item.lecturerEmail,
      role: "lecturer",
      status: "active",
      lecturerCode: item.lecturerCode,
    }));

  const normalizedSearch = participantSearch.trim().toLowerCase();
  const searchResults = normalizedSearch
    ? directory.filter(
        (item) =>
          item.name.toLowerCase().includes(normalizedSearch) ||
          (normalizedSearch.length <= 3 &&
            item.lecturerCode?.toLowerCase().includes(normalizedSearch)),
      )
    : [];

  const selectedLecturers = directory.filter((item) => selectedIds.includes(item.id));
  const availabilityByLecturer = new Map(
    availabilityRows.map((row) => [row.lecturerId, row.recurringAvailableSlots.length]),
  );
  const participantCount = selectedIds.length;

  useEffect(() => {
    void availabilityService.list().then(setAvailabilityRows);
  }, []);

  const toggleLecturer = (id: string) => {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  };

  const validate = () => {
    const next: Record<string, string> = {};
    if (!form.title.trim()) next.title = "Nama event wajib diisi.";
    if (!form.agenda.trim()) next.agenda = "Agenda membantu peserta memahami tujuan event.";
    if (form.dateEnd < form.dateStart) next.date = "Tanggal akhir tidak boleh lebih awal dari tanggal mulai.";
    if (!form.timeRange.start || !form.timeRange.end || form.timeRange.end <= form.timeRange.start) {
      next.time = "Jam selesai harus lebih akhir dari jam mulai.";
    }
    if (!form.location.trim()) next.location = "Lokasi atau media pertemuan wajib diisi.";
    if (participantCount === 0) next.participants = "Tambahkan minimal satu peserta.";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const submit = async () => {
    if (!user || !validate()) return;
    setSubmitting(true);
    const selected = directory
      .filter((item) => selectedIds.includes(item.id))
      .map((item) => ({ name: item.name, email: item.email }));
    const input: EventCreateInput = {
      title: form.title.trim(),
      agenda: form.agenda.trim(),
      dateStart: form.dateStart,
      dateEnd: form.dateEnd,
      slotStartTime: form.timeRange.start,
      slotEndTime: form.timeRange.end,
      timezone: form.timezone,
      location: form.location.trim(),
      participants: selected,
    };
    try {
      const event = await eventsService.create(input, user);
      navigate(`/events/${event.id}`, { replace: true });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-4xl space-y-7">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
          Buat Event Baru
        </h1>
        <p className="mt-1.5 text-sm text-muted">
          Tentukan agenda, tentukan rentang waktu, dan undang peserta.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px] items-start">
        <div className="space-y-6 rounded-xl border border-line/50 bg-white p-6 shadow-sm sm:p-8">
            <FormField label="Nama event" required error={errors.title}>
              <TextInput
                value={form.title}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
                placeholder="Contoh: Review Progres TA"
                className="rounded-xl"
              />
            </FormField>

            <FormField label="Agenda" required hint="Akan tampil pada deskripsi kalender" error={errors.agenda}>
              <textarea
                className="input min-h-28 resize-y"
                value={form.agenda}
                onChange={(event) => setForm({ ...form, agenda: event.target.value })}
                placeholder="Tuliskan tujuan dan hal yang akan dibahas."
              />
            </FormField>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="Rentang tanggal" required error={errors.date}>
                <div className="relative">
                  <button
                    type="button"
                    className="input flex items-center justify-between gap-2 text-left"
                    aria-label="Pilih rentang tanggal event"
                    onClick={() => setDatePickerOpen((open) => !open)}
                  >
                    <span className="min-w-0 truncate">{formatDateRange(form.dateStart, form.dateEnd)}</span>
                    <CalendarDays size={16} className="shrink-0 text-muted" aria-hidden="true" />
                  </button>
                  {datePickerOpen && (
                    <CalendarRangePicker
                      startDate={form.dateStart}
                      endDate={form.dateEnd}
                      maxDays={MAX_EVENT_RANGE_DAYS}
                      ariaLabel="Pilih rentang tanggal event"
                      onChange={(dateStart, dateEnd) => setForm({ ...form, dateStart, dateEnd })}
                      onClose={() => setDatePickerOpen(false)}
                    />
                  )}
                </div>
              </FormField>

              <FormField label="Zona waktu event" required>
                <select
                  className="input"
                  aria-label="Zona waktu event"
                  value={form.timezone}
                  onChange={(event) => setForm({ ...form, timezone: event.target.value })}
                >
                  {MEETING_TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>{tz}</option>
                  ))}
                </select>
              </FormField>
            </div>

            <FormField label="Jam yang memungkinkan" required error={errors.time}>
              <div className="rounded-xl bg-primary-soft/20 p-4">
                <TimeRangeSlider
                  value={form.timeRange}
                  onChange={(start, end) => setForm({ ...form, timeRange: { start, end } })}
                />
              </div>
            </FormField>

            <FormField label="Lokasi atau media" required error={errors.location}>
              <TextInput
                value={form.location}
                onChange={(event) => setForm({ ...form, location: event.target.value })}
                placeholder="Ruang rapat atau tautan pertemuan"
                className="rounded-xl"
              />
            </FormField>

            <fieldset className="border-t border-line/40 pt-5">
              <legend className="text-sm font-bold text-ink">
                Tambahkan peserta <span className="text-primary">*</span>
              </legend>
              <div className="relative mt-3">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" size={17} aria-hidden="true" />
                <TextInput
                  aria-label="Cari nama atau kode dosen"
                  className="pl-10"
                  value={participantSearch}
                  onChange={(event) => setParticipantSearch(event.target.value)}
                  placeholder="Ketik nama atau kode dosen..."
                  autoComplete="off"
                />
              </div>

              {!normalizedSearch ? (
                <div className="mt-3 rounded-xl border border-dashed border-line bg-black/[0.02] px-4 py-5 text-center text-xs text-muted">
                  Ketik nama atau kode dosen untuk menampilkan hasil.
                </div>
              ) : searchResults.length === 0 ? (
                <div className="mt-3 rounded-xl border border-dashed border-line bg-black/[0.02] px-4 py-5 text-center text-xs text-muted" role="status">
                  Dosen tidak ditemukan.
                </div>
              ) : (
                <div className="mt-3 grid gap-2 sm:grid-cols-2" aria-label="Hasil pencarian dosen">
                  {searchResults.map((item) => {
                    const selected = selectedIds.includes(item.id);
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => toggleLecturer(item.id)}
                        aria-pressed={selected}
                        className={`flex items-center gap-3 rounded-xl border p-3 text-left transition-all duration-150 ${
                          selected
                            ? "border-primary bg-primary text-white shadow-sm"
                            : "border-line bg-white text-ink hover:border-primary/40 hover:bg-primary-soft/20"
                        }`}
                      >
                        <span
                          className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg text-xs font-bold ${
                            selected
                              ? "bg-white/20 text-white"
                              : "bg-primary-soft/60 text-primary"
                          }`}
                        >
                          {selected ? <Check size={15} /> : item.lecturerCode}
                        </span>
                        <span className="min-w-0 flex-1">
                          <strong className="block truncate text-xs font-bold">
                            {item.name}
                          </strong>
                          <span
                            className={`block truncate text-[11px] ${
                              selected ? "text-white/80" : "text-muted"
                            }`}
                          >
                            {item.lecturerCode} · {availabilityByLecturer.get(item.id) ?? 0} pola slot
                          </span>
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}

              {selectedLecturers.length > 0 && (
                <div className="mt-4 rounded-xl bg-primary-soft/25 p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
                    Peserta Dipilih ({selectedLecturers.length})
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    {selectedLecturers.map((lecturer) => (
                      <span
                        key={lecturer.id}
                        className="inline-flex items-center gap-1.5 rounded-md border border-line bg-white px-2.5 py-1 text-xs font-semibold text-ink"
                      >
                        {lecturer.name}
                        <button
                          type="button"
                          aria-label={`Hapus ${lecturer.name}`}
                          onClick={() => toggleLecturer(lecturer.id)}
                          className="rounded text-muted hover:text-primary"
                        >
                          <X size={12} />
                        </button>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </fieldset>

            <div className="flex flex-col-reverse gap-3 border-t border-line/40 pt-6 sm:flex-row sm:justify-end">
              <Link to="/events">
                <Button variant="secondary" className="w-full sm:w-auto">
                  Batal
                </Button>
              </Link>
              <Button
                disabled={submitting}
                onClick={() => void submit()}
                className="w-full sm:w-auto"
              >
                <Send size={16} /> {submitting ? "Membuat event…" : `Buat & Undang ${participantCount} Peserta`}
              </Button>
            </div>
          </div>

          <aside>
            <div className="rounded-xl border border-line/50 bg-white p-6 shadow-sm">
              <p className="text-xs font-bold uppercase tracking-wider text-muted">
                Alur Pembuatan
              </p>
              <ol className="mt-4 space-y-3.5 text-xs text-muted">
                {[
                  "Isi agenda dan batas jam",
                  "Pilih peserta dosen",
                  "Peserta mengisi slot",
                  "Konfirmasi jadwal final",
                ].map((item, index) => (
                  <li key={item} className="flex items-start gap-2.5">
                    <span className="grid h-5 w-5 shrink-0 place-items-center rounded-md bg-primary text-[10px] font-bold text-white">
                      {index + 1}
                    </span>
                    <span className="pt-0.5 leading-relaxed">{item}</span>
                  </li>
                ))}
              </ol>
            </div>
          </aside>
        </div>
      </div>
  );
}

export function EventDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [event, setEvent] = useState<AcademicEvent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pollMode, setPollMode] = useState<"filling" | "peek">("filling");
  const [peekSelectedIds, setPeekSelectedIds] = useState<string[]>([]);

  useEffect(() => {
    void eventsService
      .get(id ?? "")
      .then(setEvent)
      .catch((caught) => setError(caught instanceof Error ? caught.message : "Event belum dapat dimuat."))
      .finally(() => setLoading(false));
  }, [id]);

  const reload = async () => {
    if (!id) return;
    try {
      setEvent(await eventsService.get(id));
    } catch {
      // Data lama dipertahankan
    }
  };

  const allParticipants = useMemo(() => {
    if (!event) return [];
    const creatorItem = {
      id: event.createdBy.id,
      name: event.createdBy.name,
      email: event.createdBy.email,
      isCreator: true,
    };
    const otherParticipants = event.participants
      .filter((p) => p.id !== event.createdBy.id && p.email !== event.createdBy.email)
      .map((p) => ({
        id: p.id,
        name: p.name,
        email: p.email,
        isCreator: false,
      }));
    return [creatorItem, ...otherParticipants];
  }, [event]);

  useEffect(() => {
    if (allParticipants.length > 0) {
      setPeekSelectedIds((prev) => (prev.length === 0 ? allParticipants.map((p) => p.id) : prev));
    }
  }, [allParticipants]);

  const togglePeekParticipant = (participantId: string) => {
    setPeekSelectedIds((current) =>
      current.includes(participantId)
        ? current.filter((item) => item !== participantId)
        : [...current, participantId],
    );
  };

  const copyLink = async () => {
    const link = `${window.location.origin}/events/${event?.id ?? ""}`;
    try {
      await navigator.clipboard.writeText(link);
      setNotice("Tautan event berhasil disalin.");
    } catch {
      setNotice(`Tautan event: ${link}`);
    }
  };

  if (loading) return <LoadingSkeleton rows={4} />;
  if (error || !event) return <ErrorState message={error ?? "Event tidak ditemukan."} />;

  const isCreator = event.createdBy.id === user?.id;
  const isPoll = Boolean(
    event.dateStart && event.dateEnd && event.slotStartTime && event.slotEndTime,
  );
  const isFixed = event.status === "fixed";
  const effectiveMode = isFixed ? "peek" : pollMode;

  return (
    <div className="mx-auto w-full max-w-4xl space-y-7">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
              {event.title}
            </h1>
            <p className="mt-1 text-sm text-muted">
              {isPoll ? "Pengisian slot ketersediaan peserta" : event.agenda}
            </p>
          </div>
          <EventStatusBadge status={event.status} />
        </div>

        {notice && <Toast>{notice}</Toast>}

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px] items-start">
          <div className="rounded-xl border border-line/50 bg-white p-6 shadow-sm sm:p-8">
            {isPoll ? (
              <>
                <div className="mb-6 border-b border-line/40 pb-6">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-muted">
                    Agenda Pertemuan
                  </span>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink">
                    {event.agenda}
                  </p>
                </div>
                <EventPollGrid
                  event={event}
                  user={user!}
                  onFinalized={() => void reload()}
                  mode={effectiveMode}
                  peekSelectedIds={peekSelectedIds}
                />
              </>
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl bg-black/[0.02] p-4">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted">Tanggal</p>
                    <p className="mt-1 text-sm font-semibold text-ink">{formatEventDate(event.date)}</p>
                  </div>
                  <div className="rounded-xl bg-black/[0.02] p-4">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted">Waktu</p>
                    <p className="mt-1 text-sm font-semibold text-ink">{event.startTime}-{event.endTime} WIB</p>
                  </div>
                  <div className="rounded-xl bg-black/[0.02] p-4">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted">Lokasi</p>
                    <p className="mt-1 text-sm font-semibold text-ink">{event.location}</p>
                  </div>
                  <div className="rounded-xl bg-black/[0.02] p-4">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted">Dibuat oleh</p>
                    <p className="mt-1 text-sm font-semibold text-ink">{event.createdBy.name}</p>
                  </div>
                </div>
                <div className="mt-6 border-t border-line/40 pt-6">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-muted">Agenda</p>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink">{event.agenda}</p>
                </div>
              </>
            )}

            <div className="mt-6 flex flex-wrap gap-3 border-t border-line/40 pt-6">
              <Link to="/events">
                <Button variant="secondary">Kembali</Button>
              </Link>
              {isCreator && (
                <Button onClick={() => void copyLink()}>
                  <Copy size={15} /> Salin Tautan
                </Button>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-line/50 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between gap-3 border-b border-line/40 pb-4">
              <div>
                <h2 className="text-sm font-bold text-ink">Peserta</h2>
                <p className="text-xs text-muted">
                  {effectiveMode === "peek" && isPoll
                    ? `${peekSelectedIds.length} dari ${allParticipants.length} dipilih`
                    : `${allParticipants.length} orang`}
                </p>
              </div>

              <div className="flex items-center gap-1">
                {isPoll && !isFixed && (
                  <div
                    className="flex items-center rounded-lg bg-black/[0.05] p-0.5"
                    role="radiogroup"
                    aria-label="Pilih mode tampilan ketersediaan"
                  >
                    <button
                      type="button"
                      role="radio"
                      aria-checked={effectiveMode === "filling"}
                      aria-label="Mode Pengisian (Filling)"
                      title="Mode Pengisian"
                      onClick={() => setPollMode("filling")}
                      className={`rounded-md p-1.5 transition-all cursor-pointer ${
                        effectiveMode === "filling"
                          ? "bg-white text-primary shadow-sm ring-1 ring-line/60"
                          : "text-muted hover:text-ink"
                      }`}
                    >
                      <Edit3 size={15} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      role="radio"
                      aria-checked={effectiveMode === "peek"}
                      aria-label="Mode Intip (Peek)"
                      title="Mode Intip (Peek)"
                      onClick={() => setPollMode("peek")}
                      className={`rounded-md p-1.5 transition-all cursor-pointer ${
                        effectiveMode === "peek"
                          ? "bg-white text-primary shadow-sm ring-1 ring-line/60"
                          : "text-muted hover:text-ink"
                      }`}
                    >
                      <Eye size={15} aria-hidden="true" />
                    </button>
                  </div>
                )}
                {(!isPoll || isFixed) && <Users size={18} className="text-muted" />}
              </div>
            </div>

            <ul className="mt-4 space-y-2" aria-label="Daftar peserta event">
              {allParticipants.map((participant) => {
                const isCurrentUser = user && (participant.id === user.id || participant.email === user.email);
                const isChecked = peekSelectedIds.includes(participant.id);

                return (
                  <li
                    key={participant.id}
                    className={`rounded-lg transition-all p-3 ${
                      isPoll && effectiveMode === "peek"
                        ? isChecked
                          ? "bg-primary-soft/30 border border-primary/25"
                          : "border border-dashed border-line bg-white opacity-60"
                        : "bg-black/[0.02]"
                    }`}
                  >
                    {isPoll && effectiveMode === "peek" ? (
                      <label className="flex items-center gap-3 cursor-pointer select-none">
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() => togglePeekParticipant(participant.id)}
                          className="h-4 w-4 rounded accent-primary cursor-pointer shrink-0"
                          aria-label={`Pilih ${participant.name} untuk diintip`}
                        />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className="truncate text-xs font-bold text-ink">
                              {participant.name}
                            </span>
                            {isCurrentUser && (
                              <span className="font-bold text-primary text-xs">(Anda)</span>
                            )}
                            {participant.isCreator && (
                              <span className="rounded-md bg-primary-soft px-1.5 py-0.5 text-[10px] font-bold text-ink">
                                Pembuat
                              </span>
                            )}
                          </div>
                          <p className="truncate text-[11px] text-muted">{participant.email}</p>
                        </div>
                      </label>
                    ) : (
                      <div>
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <p className="truncate text-xs font-bold text-ink">
                            {participant.name}
                          </p>
                          {isCurrentUser && (
                            <span className="font-bold text-primary text-xs">(Anda)</span>
                          )}
                          {participant.isCreator && (
                            <span className="rounded-md bg-primary-soft px-1.5 py-0.5 text-[10px] font-bold text-ink">
                              Pembuat
                            </span>
                          )}
                        </div>
                        <p className="truncate text-[11px] text-muted">{participant.email}</p>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        </div>

        {event.status === "fixed" && (
          <CalendarPreviewCard preview={calendarPreview(event)} />
        )}
    </div>
  );
}