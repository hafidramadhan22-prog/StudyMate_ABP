import { CalendarDays, Check, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ErrorState, LoadingSkeleton } from "../../shared/components/feedback";
import { Button, Card, FormField, PageHeader, TextInput } from "../../shared/components/ui";
import type { AdminEventInput, ManagedUser } from "../../shared/types/domain";
import { eventsService } from "../meetings/meeting.repository";
import { adminService } from "./admin.service";

function tomorrow(): string {
  const value = new Date();
  value.setDate(value.getDate() + 1);
  return value.toISOString().slice(0, 10);
}

const EMPTY: AdminEventInput = {
  creatorId: "",
  title: "",
  agenda: "",
  dateStart: tomorrow(),
  dateEnd: tomorrow(),
  slotStartTime: "08:00",
  slotEndTime: "17:00",
  timezone: "Asia/Jakarta",
  location: "",
  participants: [],
};

function message(caught: unknown): string {
  return caught instanceof Error ? caught.message : "Event belum dapat disimpan.";
}

export function AdminEventFormPage() {
  const { id } = useParams();
  const editing = Boolean(id);
  const navigate = useNavigate();
  const [form, setForm] = useState<AdminEventInput>(EMPTY);
  const [lecturers, setLecturers] = useState<ManagedUser[]>([]);
  const [selectedEmails, setSelectedEmails] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      adminService.listUsers(),
      id ? eventsService.get(id) : Promise.resolve(null),
    ])
      .then(([users, event]) => {
        const active = users.filter((user) => user.role === "lecturer" && user.status === "active");
        setLecturers(active);
        if (event) {
          if (event.status !== "open") throw new Error("Hanya event terbuka yang dapat diedit.");
          setForm({
            creatorId: event.createdBy.id,
            title: event.title,
            agenda: event.agenda,
            dateStart: event.dateStart ?? event.date,
            dateEnd: event.dateEnd ?? event.date,
            slotStartTime: event.slotStartTime ?? event.startTime,
            slotEndTime: event.slotEndTime ?? event.endTime,
            timezone: event.timezone,
            location: event.location,
            participants: event.participants.map(({ name, email }) => ({ name, email })),
          });
          setSelectedEmails(event.participants.map((participant) => participant.email));
        } else if (active[0]) {
          setForm((current) => ({ ...current, creatorId: active[0].id }));
        }
      })
      .catch((caught) => setError(message(caught)))
      .finally(() => setLoading(false));
  }, [id]);

  const visibleLecturers = useMemo(() => {
    const term = query.trim().toLowerCase();
    return lecturers.filter((user) => user.id !== form.creatorId && (
      !term || [user.name, user.email, user.lecturerCode ?? ""].some((value) => value.toLowerCase().includes(term))
    ));
  }, [form.creatorId, lecturers, query]);

  const set = (field: keyof AdminEventInput, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
    if (field === "creatorId") {
      const creator = lecturers.find((user) => user.id === value);
      if (creator) setSelectedEmails((current) => current.filter((email) => email !== creator.email));
    }
  };

  const toggle = (email: string) => setSelectedEmails((current) => current.includes(email)
    ? current.filter((item) => item !== email)
    : [...current, email]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!form.creatorId) return setError("Pilih dosen pembuat event.");
    if (form.dateEnd < form.dateStart) return setError("Tanggal akhir tidak boleh lebih awal.");
    if (form.slotEndTime <= form.slotStartTime) return setError("Jam selesai harus lebih akhir.");
    if (selectedEmails.length === 0) return setError("Pilih minimal satu peserta.");
    setSubmitting(true);
    setError(null);
    const input: AdminEventInput = {
      ...form,
      title: form.title.trim(),
      agenda: form.agenda.trim(),
      location: form.location.trim(),
      participants: lecturers
        .filter((user) => selectedEmails.includes(user.email))
        .map(({ name, email }) => ({ name, email })),
    };
    try {
      const saved = editing && id
        ? await eventsService.adminUpdate(id, input)
        : await eventsService.adminCreate(input);
      navigate(`/admin/events/${saved.id}`, { replace: true });
    } catch (caught) {
      setError(message(caught));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  return (
    <div className="mx-auto max-w-4xl space-y-7">
      <PageHeader
        eyebrow="Kelola event web"
        title={editing ? "Edit event" : "Buat event sebagai admin"}
        description="Event ini hanya berada di Web Scheduling. Perubahan di sini tidak mengubah jadwal sidang pada database SiTa Sidang."
      />
      {error && <ErrorState message={error} />}
      <Card>
        <form className="space-y-5" onSubmit={submit}>
          <FormField id="event-creator" label="Dosen pembuat" required>
            <select id="event-creator" className="select" required value={form.creatorId} onChange={(event) => set("creatorId", event.target.value)}>
              <option value="">Pilih dosen</option>
              {lecturers.map((user) => <option key={user.id} value={user.id}>{user.lecturerCode} · {user.name}</option>)}
            </select>
          </FormField>
          <FormField id="event-title" label="Nama event" required><TextInput id="event-title" required minLength={3} value={form.title} onChange={(event) => set("title", event.target.value)} /></FormField>
          <FormField id="event-agenda" label="Agenda" required>
            <textarea id="event-agenda" className="input min-h-28 resize-y" required minLength={3} value={form.agenda} onChange={(event) => set("agenda", event.target.value)} />
          </FormField>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField id="event-date-start" label="Tanggal mulai" required><TextInput id="event-date-start" type="date" required value={form.dateStart} onChange={(event) => set("dateStart", event.target.value)} /></FormField>
            <FormField id="event-date-end" label="Tanggal akhir" required><TextInput id="event-date-end" type="date" required value={form.dateEnd} min={form.dateStart} onChange={(event) => set("dateEnd", event.target.value)} /></FormField>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField id="event-time-start" label="Jam mulai" required><TextInput id="event-time-start" type="time" step={1800} required value={form.slotStartTime} onChange={(event) => set("slotStartTime", event.target.value)} /></FormField>
            <FormField id="event-time-end" label="Jam selesai" required><TextInput id="event-time-end" type="time" step={1800} required value={form.slotEndTime} onChange={(event) => set("slotEndTime", event.target.value)} /></FormField>
          </div>
          <FormField id="event-location" label="Lokasi atau media" required><TextInput id="event-location" required minLength={2} value={form.location} onChange={(event) => set("location", event.target.value)} /></FormField>

          <fieldset className="border-t border-line/40 pt-5">
            <legend className="text-sm font-bold text-ink">Peserta <span className="text-primary">*</span></legend>
            <label className="relative mt-3 block">
              <span className="sr-only">Cari peserta</span>
              <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" size={17} />
              <TextInput className="pl-10" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Cari nama, kode, atau email" />
            </label>
            <div className="mt-3 grid max-h-72 gap-2 overflow-y-auto sm:grid-cols-2">
              {visibleLecturers.map((user) => {
                const selected = selectedEmails.includes(user.email);
                return (
                  <button key={user.id} type="button" aria-pressed={selected} onClick={() => toggle(user.email)} className={`flex items-center gap-3 rounded-xl border p-3 text-left transition ${selected ? "border-primary bg-primary text-white" : "border-line bg-white text-ink hover:border-primary/40"}`}>
                    <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg text-xs font-bold ${selected ? "bg-white/20" : "bg-primary-soft/60 text-primary"}`}>{selected ? <Check size={15} /> : user.lecturerCode}</span>
                    <span className="min-w-0"><strong className="block truncate text-xs">{user.name}</strong><span className={`block truncate text-[11px] ${selected ? "text-white/80" : "text-muted"}`}>{user.email}</span></span>
                  </button>
                );
              })}
            </div>
            <p className="mt-3 text-xs text-muted">{selectedEmails.length} peserta dipilih.</p>
          </fieldset>

          <div className="flex flex-col-reverse gap-3 border-t border-line/40 pt-5 sm:flex-row sm:justify-end">
            <Link className="button-secondary" to={editing && id ? `/admin/events/${id}` : "/admin/events"}>Batal</Link>
            <Button type="submit" disabled={submitting}><CalendarDays size={16} /> {submitting ? "Menyimpan…" : "Simpan event"}</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
