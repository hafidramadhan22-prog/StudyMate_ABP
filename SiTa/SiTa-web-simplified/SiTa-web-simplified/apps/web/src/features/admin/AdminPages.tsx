import {
  CalendarCheck2,
  CalendarDays,
  Link2,
  LogOut,
  Send,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { EventCard } from "../meetings/MeetingCards";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../shared/components/feedback";
import { Badge, Button, Card, PageHeader } from "../../shared/components/ui";
import { availabilityService } from "../availability/availability.repository";
import { calendarService } from "../integrations/calendar/calendar.service";
import { eventsService } from "../meetings/meeting.repository";
import type {
  AcademicEvent,
  CalendarConnection,
  LecturerAvailability,
  ManagedUser,
} from "../../shared/types/domain";
import { adminService, type IntegrationSummary } from "./admin.service";
import { useAuth } from "../auth/AuthContext";

function useAdminUsers() {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  useEffect(() => {
    void adminService.listUsers().then(setUsers);
  }, []);
  return users;
}

function useAllEvents() {
  const [events, setEvents] = useState<AcademicEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = async () => {
    setLoading(true);
    setError(null);
    try {
      setEvents(await eventsService.listAll());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Data event belum dapat dimuat.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void reload();
  }, []);

  return { events, loading, error, reload };
}

function Stat({ label, value, icon: Icon }: { label: string; value: number; icon: typeof Users }) {
  return (
    <Card>
      <span className="grid h-10 w-10 place-items-center rounded-lg bg-primary-soft/60 text-primary"><Icon size={18} /></span>
      <p className="mt-5 text-3xl font-extrabold tracking-tight text-ink">{value}</p>
      <p className="mt-1 text-sm font-semibold text-muted">{label}</p>
    </Card>
  );
}

export function AdminDashboardPage() {
  const { events, loading, error, reload } = useAllEvents();
  const lecturers = useAdminUsers().filter((user) => user.role === "lecturer");
  const { signOut } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    await signOut();
    navigate("/login", { replace: true });
  };

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Dashboard admin"
        title="Pantau aktivitas SiTa"
        description="Admin melihat event, respons peserta, dan status integrasi tanpa mengatur alur yang rumit."
        actions={<>
          <Button variant="danger" onClick={() => void handleSignOut()}><LogOut size={16} aria-hidden="true" /> Keluar</Button>
          <Link to="/admin/events"><Button><CalendarDays size={17} /> Lihat Semua Event</Button></Link>
        </>}
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Dosen aktif" value={lecturers.length} icon={Users} />
        <Stat label="Total event" value={events.length} icon={CalendarDays} />
        <Stat label="Terbuka" value={events.filter((event) => event.status === "open").length} icon={Send} />
        <Stat label="Terkunci" value={events.filter((event) => event.status === "fixed").length} icon={CalendarCheck2} />
      </div>
      <section>
        <div className="mb-4 flex items-center justify-between gap-4">
          <div><h2 className="text-xl font-extrabold tracking-tight text-ink">Aktivitas terbaru</h2><p className="mt-1 text-sm text-muted">Event terbaru dari dosen SiTa.</p></div>
          <Badge tone="success">Data terpantau</Badge>
        </div>
        {loading ? <LoadingSkeleton rows={3} /> : error ? <ErrorState message={error} onRetry={() => void reload()} /> : (
          <div className="grid gap-4 lg:grid-cols-2">
            {events.slice(0, 4).map((event) => <EventCard key={event.id} event={event} to={`/admin/events/${event.id}`} />)}
          </div>
        )}
      </section>
    </div>
  );
}

export function AdminEventsPage() {
  const { events, loading, error, reload } = useAllEvents();
  return (
    <div className="space-y-7">
      <PageHeader eyebrow="Monitoring" title="Semua event" description="Lihat event yang dibuat dosen dan progres jawaban pesertanya." />
      {loading ? <LoadingSkeleton rows={5} /> : error ? <ErrorState message={error} onRetry={() => void reload()} /> : events.length === 0 ? (
        <EmptyState title="Belum ada event" description="Event yang dibuat dosen akan tampil di halaman ini." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {events.map((event) => <EventCard key={event.id} event={event} to={`/admin/events/${event.id}`} />)}
        </div>
      )}
    </div>
  );
}

export function AdminEventDetailPage() {
  const { id = "" } = useParams();
  const [event, setEvent] = useState<AcademicEvent | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void eventsService.get(id).then(setEvent).catch((caught) => setError(caught instanceof Error ? caught.message : "Event tidak ditemukan."));
  }, [id]);

  if (error) return <ErrorState message={error} />;
  if (!event) return <LoadingSkeleton rows={4} />;

  return (
    <div className="space-y-7">
      <PageHeader eyebrow="Detail event" title={event.title} description={event.agenda} />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="font-extrabold text-ink">Informasi</h2>
          <dl className="mt-5 space-y-4 text-sm">
            <div><dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Pembuat</dt><dd className="mt-1 font-semibold text-ink">{event.createdBy.name}</dd></div>
            <div><dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Jadwal</dt><dd className="mt-1 font-semibold text-ink">{event.date}, {event.startTime}-{event.endTime} WIB</dd></div>
            <div><dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Lokasi</dt><dd className="mt-1 font-semibold text-ink">{event.location}</dd></div>
          </dl>
        </Card>
        <Card>
          <h2 className="font-extrabold text-ink">Respons peserta</h2>
          <ul className="mt-5 space-y-3">
            {event.participants.map((participant) => (
              <li key={participant.id} className="flex items-center justify-between gap-3 rounded-xl border border-line/40 p-3">
                <div><p className="text-sm font-bold text-ink">{participant.name}</p><p className="text-xs text-muted">{participant.email}</p></div>
                <Badge tone={participant.response === "accepted" ? "success" : participant.response === "declined" ? "error" : "neutral"}>{participant.response === "accepted" ? "Diterima" : participant.response === "declined" ? "Tidak bisa" : "Menunggu"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

export function AdminUsersPage() {
  const lecturers = useAdminUsers().filter((user) => user.role === "lecturer");
  const [availabilityRows, setAvailabilityRows] = useState<LecturerAvailability[]>([]);

  useEffect(() => {
    void availabilityService.list().then(setAvailabilityRows);
  }, []);

  return (
    <div className="space-y-7">
      <PageHeader eyebrow="Data dosen" title="Dosen SiTa" description="Daftar sederhana untuk melihat identitas dan status koneksi Telegram." />
      <Card className="overflow-hidden p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px]">
            <thead className="bg-black/[0.02] text-left text-[11px] font-bold uppercase tracking-wider text-muted"><tr><th className="px-5 py-3">Dosen</th><th className="px-5 py-3">Kode</th><th className="px-5 py-3">Program studi</th><th className="px-5 py-3">Availability</th><th className="px-5 py-3">Telegram</th></tr></thead>
            <tbody className="divide-y divide-line/40">
              {lecturers.map((user) => {
                const availableSlots = availabilityRows.find((row) => row.lecturerId === user.id)?.recurringAvailableSlots.length ?? 0;
                return (
                  <tr key={user.id}><td className="px-5 py-4"><p className="text-sm font-bold text-ink">{user.name}</p><p className="text-xs text-muted">{user.email}</p></td><td className="px-5 py-4 text-sm font-bold text-ink">{user.lecturerCode}</td><td className="px-5 py-4 text-sm text-muted">{user.studyProgram}</td><td className="px-5 py-4"><Link to="/admin/availability" className="text-sm font-bold text-primary underline underline-offset-2">{availableSlots} pola jam/minggu</Link></td><td className="px-5 py-4"><Badge tone={user.telegramLinked ? "success" : "warning"}>{user.telegramLinked ? "Terhubung" : "Belum"}</Badge></td></tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

export function AdminIntegrationsPage() {
  const lecturers = useAdminUsers().filter((user) => user.role === "lecturer");
  const [calendarConnections, setCalendarConnections] = useState<
    CalendarConnection[]
  >([]);
  const [summary, setSummary] = useState<IntegrationSummary | null>(null);

  useEffect(() => {
    void calendarService.list().then(setCalendarConnections);
    void adminService.integrationSummary().then(setSummary);
  }, []);

  const telegramLinked =
    summary?.telegram.linkedAccounts ??
    lecturers.filter((user) => user.telegramLinked).length;
  const calendarLinked = calendarConnections.filter(
    (connection) => connection.status === "connected",
  ).length;

  return (
    <div className="space-y-7">
      <PageHeader eyebrow="Integrasi" title="Dua kanal, satu alur penjadwalan" description="Website dan satu bot Telegram menggunakan data meeting yang sama; kalender menjadi tujuan sinkronisasi setiap dosen." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <span className="grid h-12 w-12 place-items-center rounded-xl bg-primary-soft/60 text-primary"><Send size={21} /></span>
          <div className="mt-5 flex items-center justify-between gap-3"><h2 className="text-lg font-extrabold tracking-tight text-ink">Bot Telegram SiTa</h2><Badge tone={summary?.telegram.configured ? "success" : "warning"}>{telegramLinked}/{lecturers.length} dosen</Badge></div>
          <p className="mt-3 text-sm leading-6 text-muted">Satu bot Telegram menjadi kanal pendamping untuk undangan, respons, pengingat, dan pembaruan availability. Tidak ada chatbot di website dan bot tidak memiliki database jadwal terpisah.</p>
        </Card>
        <Card>
          <span className="grid h-12 w-12 place-items-center rounded-xl bg-primary-soft/60 text-primary"><Link2 size={21} /></span>
          <div className="mt-5 flex items-center justify-between gap-3"><h2 className="text-lg font-extrabold tracking-tight text-ink">Google / Microsoft Calendar</h2><Badge tone={calendarLinked > 0 ? "info" : "warning"}>{calendarLinked}/{lecturers.length} terhubung</Badge></div>
          <p className="mt-3 text-sm leading-6 text-muted">Kalender pribadi menjadi sumber status sibuk dan tujuan meeting yang sudah dikonfirmasi. Koneksi pada demo hanya status visual; OAuth dan sinkronisasi sebenarnya tetap dilakukan backend.</p>
          <div className="mt-5 flex flex-wrap gap-3"><Button disabled>Google Calendar</Button><Button variant="secondary" disabled>Microsoft Calendar</Button></div>
        </Card>
      </div>
    </div>
  );
}
