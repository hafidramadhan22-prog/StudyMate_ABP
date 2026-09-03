import { CalendarClock, CalendarDays, Eye, Link2, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorState, LoadingSkeleton, Toast } from "../../shared/components/feedback";
import { Badge, Button, Card, PageHeader } from "../../shared/components/ui";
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
  const { rows, calendarConnections, loading, error, reload } = useAvailabilityData();

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Monitoring availability"
        title="Availability seluruh dosen"
        description="Admin dapat melihat availability individual dan heatmap gabungan tanpa mengubah jawaban dosen."
        actions={<Badge tone="info"><Eye size={14} aria-hidden="true" /> Baca-saja</Badge>}
      />
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void reload()} />
      ) : (
        <AvailabilityBoard calendarConnections={calendarConnections} rows={rows} />
      )}
    </div>
  );
}
