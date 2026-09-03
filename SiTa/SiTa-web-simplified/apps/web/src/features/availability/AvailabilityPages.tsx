import { CalendarClock, CalendarDays, Link2, Save, Send, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorState, LoadingSkeleton, Toast } from "../../shared/components/feedback";
import { Badge, Button, Card, ConfirmDialog, PageHeader } from "../../shared/components/ui";
import { isMockApi } from "../../shared/config/product";
import type {
  CalendarConnection,
  CalendarProvider,
  LecturerAvailability,
} from "../../shared/types/domain";
import { useAuth } from "../auth/AuthContext";
import { calendarService } from "../integrations/calendar/calendar.service";
import { AvailabilityBoard } from "./AvailabilityBoard";
import { availabilityService } from "./availability.repository";

function useAvailabilityData() {
  const [rows, setRows] = useState<LecturerAvailability[]>([]);
  const [calendarConnections, setCalendarConnections] = useState<
    CalendarConnection[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = async () => {
    setLoading(true);
    setError(null);
    try {
      const availabilityRows = await availabilityService.list();
      setRows(availabilityRows);
      void calendarService
        .list()
        .then(setCalendarConnections)
        .catch(() => setCalendarConnections([]));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Availability belum dapat dimuat.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void reload();
  }, []);

  return {
    rows,
    setRows,
    calendarConnections,
    setCalendarConnections,
    loading,
    error,
    reload,
  };
}

export function LecturerAvailabilityPage() {
  const { user } = useAuth();
  const {
    rows,
    setRows,
    calendarConnections,
    setCalendarConnections,
    loading,
    error,
    reload,
  } = useAvailabilityData();
  const [notice, setNotice] = useState<string | null>(null);

  const toggle = async (
    lecturerId: string,
    date: string,
    startTime: string,
    endTime: string,
  ) => {
    if (lecturerId !== user?.id) return;
    setRows(await availabilityService.toggle(lecturerId, date, startTime, endTime));
    setNotice(
      isMockApi
        ? "Availability tanggal tersebut tersimpan pada demo browser."
        : "Availability berhasil disimpan.",
    );
  };

  const connectCalendar = async (provider: CalendarProvider) => {
    if (!user) return;
    if (!isMockApi) {
      await calendarService.connect(user.id, provider);
      return;
    }
    const connection = await calendarService.connect(user.id, provider);
    setCalendarConnections((current) => [
      ...current.filter((item) => item.lecturerId !== user.id),
      connection,
    ]);
    setNotice(`Simulasi ${provider === "google" ? "Google" : "Microsoft"} Calendar diaktifkan. Belum ada data kalender asli yang dibaca.`);
  };

  const ownAvailability = rows.find((row) => row.lecturerId === user?.id);
  const ownCalendar = calendarConnections.find(
    (connection) => connection.lecturerId === user?.id,
  );

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Availability dosen"
        title="Temukan waktu yang cocok bersama"
        description="Isi waktu luang Anda, lihat dosen lain, dan gunakan heatmap gabungan untuk menemukan slot terbaik."
        actions={<Badge tone={isMockApi ? "warning" : "success"}><CalendarClock size={14} aria-hidden="true" /> {isMockApi ? "Demo frontend" : "Data backend"}</Badge>}
      />
      {notice && <Toast>{notice}</Toast>}
      {!loading && !error && ownAvailability && (
        <Card className="mx-auto max-w-[1180px] p-5 sm:p-6">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-start gap-4">
              <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-primary-soft/60 text-primary"><CalendarDays size={21} aria-hidden="true" /></span>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-extrabold tracking-tight text-ink">Tautkan Telegram dan kalender</h2>
                  <Badge tone={ownCalendar?.status === "connected" ? "success" : "warning"}>
                    <Link2 size={13} aria-hidden="true" />
                    {ownCalendar?.status === "connected"
                      ? `${ownCalendar.provider === "google" ? "Google" : "Microsoft"} · ${isMockApi ? "simulasi" : "terhubung"}`
                      : "Belum terhubung"}
                  </Badge>
                </div>
                <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">{isMockApi ? "Bot SiTa berjalan di Telegram, bukan sebagai chatbot di website. Kalender tetap ditautkan per akun dosen. Seluruh koneksi pada mode demo masih berupa simulasi frontend." : "Bot SiTa berjalan di Telegram, bukan sebagai chatbot di website. Jadwal sibuk dari kalender terhubung otomatis mengurangi slot availability tanpa menampilkan judul acara."}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link to={isMockApi ? "/link/telegram?token=demo-link-valid" : "/lecturer/profile"}><Button type="button" variant="secondary"><Send size={16} aria-hidden="true" /> Tautkan Telegram</Button></Link>
              <Button type="button" onClick={() => void connectCalendar("google")}>{isMockApi ? "Simulasikan Google" : "Hubungkan Google"}</Button>
              <Button type="button" variant="secondary" onClick={() => void connectCalendar("microsoft")}>{isMockApi ? "Simulasikan Microsoft" : "Hubungkan Microsoft Teams"}</Button>
            </div>
          </div>
        </Card>
      )}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void reload()} />
      ) : (
        <AvailabilityBoard calendarConnections={calendarConnections} rows={rows} editableLecturerId={user?.id} onToggle={(lecturerId, date, startTime, endTime) => void toggle(lecturerId, date, startTime, endTime)} />
      )}
      <Toast tone="info">Pilih nama Anda untuk mengedit slot. Tampilan Gabungan hanya menghitung dosen yang dipilih dan selalu bersifat baca-saja.</Toast>
    </div>
  );
}

export function AdminAvailabilityPage() {
  const { rows, setRows, calendarConnections, loading, error, reload } = useAvailabilityData();
  const [selectedId, setSelectedId] = useState("");
  const [draft, setDraft] = useState<string[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [clearOpen, setClearOpen] = useState(false);

  const selected = rows.find((row) => row.lecturerId === selectedId);
  useEffect(() => {
    if (!selectedId && rows[0]) setSelectedId(rows[0].lecturerId);
  }, [rows, selectedId]);
  useEffect(() => {
    setDraft(selected?.recurringAvailableSlots ?? []);
  }, [selected]);

  const toggleRecurring = (slot: string) => setDraft((current) => current.includes(slot)
    ? current.filter((item) => item !== slot)
    : [...current, slot]);

  const save = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      setRows(await availabilityService.replaceForAdmin(selected.lecturerId, draft, selected.slotOverrides));
      setNotice(`Availability ${selected.lecturerName} diperbarui dan dicatat pada audit log.`);
    } finally {
      setSaving(false);
    }
  };

  const clear = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      setRows(await availabilityService.clearForAdmin(selected.lecturerId));
      setNotice(`Availability ${selected.lecturerName} dikosongkan.`);
      setClearOpen(false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Monitoring availability"
        title="Availability seluruh dosen"
        description="Admin dapat memantau dan mengganti pola availability dosen. Perubahan bersifat deterministik, diaudit, dan hanya berlaku di Web Scheduling."
        actions={<Badge tone="warning">Akses admin</Badge>}
      />
      {notice && <Toast>{notice}</Toast>}
      {!loading && !error && rows.length > 0 && (
        <Card>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <label className="block flex-1"><span className="mb-1.5 block text-sm font-semibold text-ink">Dosen yang dikelola</span><select className="select" value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>{rows.map((row) => <option key={row.lecturerId} value={row.lecturerId}>{row.lecturerCode} · {row.lecturerName}</option>)}</select></label>
            <div className="flex gap-2"><Button variant="danger" disabled={saving || !selected} onClick={() => setClearOpen(true)}><Trash2 size={16} /> Kosongkan</Button><Button disabled={saving || !selected} onClick={() => void save()}><Save size={16} /> {saving ? "Menyimpan…" : "Simpan pola"}</Button></div>
          </div>
          <div className="mt-5 overflow-x-auto">
            <div className="grid min-w-[720px] grid-cols-[110px_repeat(9,minmax(54px,1fr))] gap-1.5 text-center text-xs">
              <span />
              {[8, 9, 10, 11, 12, 13, 14, 15, 16].map((hour) => <span key={hour} className="py-2 font-bold text-muted">{String(hour).padStart(2, "0")}.00</span>)}
              {["Senin", "Selasa", "Rabu", "Kamis", "Jumat"].flatMap((day, dayIndex) => [
                <span key={`${day}-label`} className="flex items-center text-left font-bold text-ink">{day}</span>,
                ...[8, 9, 10, 11, 12, 13, 14, 15, 16].map((hour) => {
                  const slot = `${dayIndex + 1}-${String(hour).padStart(2, "0")}`;
                  const checked = draft.includes(slot);
                  return <button key={slot} type="button" aria-label={`${day} ${hour}.00`} aria-pressed={checked} onClick={() => toggleRecurring(slot)} className={`min-h-10 rounded-lg border text-xs font-bold transition ${checked ? "border-primary bg-primary text-white" : "border-line bg-white text-muted hover:border-primary/40"}`}>{checked ? "Tersedia" : "—"}</button>;
                }),
              ])}
            </div>
          </div>
          <p className="mt-4 text-xs leading-5 text-muted">Override tanggal khusus tetap dipertahankan saat pola mingguan disimpan. Gunakan “Kosongkan” untuk menghapus keduanya.</p>
        </Card>
      )}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void reload()} />
      ) : (
        <AvailabilityBoard calendarConnections={calendarConnections} rows={rows} />
      )}
      <ConfirmDialog open={clearOpen} title="Kosongkan availability dosen?" description="Semua pola mingguan dan override tanggal khusus dosen ini akan dihapus dari Web Scheduling." confirmLabel="Kosongkan" tone="danger" pending={saving} onClose={() => !saving && setClearOpen(false)} onConfirm={() => void clear()} />
    </div>
  );
}
