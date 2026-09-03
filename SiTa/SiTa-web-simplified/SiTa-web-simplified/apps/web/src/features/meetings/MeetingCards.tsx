import {
  CalendarCheck2,
  CalendarDays,
  ChevronRight,
  Lock,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  eventStatusLabels,
  participantResponseLabels,
} from "../../shared/config/product";
import type {
  AcademicEvent,
  CalendarPreview,
  ParticipantResponse,
} from "../../shared/types/domain";
import { Button } from "../../shared/components/ui";

export function EventStatusBadge({ status }: { status: AcademicEvent["status"] }) {
  const isFixed = status === "fixed";
  return (
    <span
      className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
        isFixed
          ? "bg-primary text-white"
          : "bg-primary-soft/60 text-ink"
      }`}
    >
      {eventStatusLabels[status]}
    </span>
  );
}

export function formatBadgeDate(dateStr: string): string {
  const eventDate = new Date(`${dateStr}T00:00:00+07:00`);
  const today = new Date();

  const isToday =
    eventDate.getFullYear() === today.getFullYear() &&
    eventDate.getMonth() === today.getMonth() &&
    eventDate.getDate() === today.getDate();

  if (isToday) return "TODAY";

  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "short",
    timeZone: "Asia/Jakarta",
  }).format(eventDate).toUpperCase();
}

export function formatEventDate(date: string): string {
  return new Intl.DateTimeFormat("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Jakarta",
  }).format(new Date(`${date}T12:00:00+07:00`));
}

export function ResponseBadge({ response }: { response: ParticipantResponse }) {
  const styles = {
    pending: "bg-black/[0.06] text-muted",
    accepted: "bg-primary-soft/70 text-ink",
    declined: "bg-primary text-white",
  }[response];

  return (
    <span className={`rounded-md px-2 py-0.5 text-xs font-semibold ${styles}`}>
      {participantResponseLabels[response]}
    </span>
  );
}

export function EventCard({
  event,
  to,
}: {
  event: AcademicEvent;
  to: string;
}) {
  const isLocked = event.status === "fixed";

  return (
    <Link
      to={to}
      className="group relative flex flex-col items-start gap-4 rounded-2xl border border-line/50 bg-white p-4 shadow-sm transition-all duration-200 ease-out hover:scale-[0.98] hover:shadow-md active:scale-[0.95] active:shadow-lg sm:flex-row sm:items-center sm:gap-6 sm:p-5"
    >
      <div
        className="flex w-full shrink-0 flex-row items-center justify-between rounded-xl bg-primary-soft/60 p-4 text-ink transition-colors duration-200 group-hover:bg-primary group-hover:text-white sm:w-28 sm:flex-col sm:justify-center sm:text-center"
      >
        <span className="text-[11px] font-bold tracking-wider opacity-70">
          {formatBadgeDate(event.date)}
        </span>
        <span className="text-xl font-extrabold tracking-tight sm:mt-1">
          {event.startTime}
        </span>
      </div>

      <div className="min-w-0 flex-1">
        <h2 className="text-lg font-bold tracking-tight text-ink sm:text-xl">
          {event.title}
        </h2>
        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-muted sm:text-sm">
          {event.agenda}
        </p>
      </div>

      <div className="w-full shrink-0 pt-2 sm:w-auto sm:pt-0">
        {isLocked ? (
          <div className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-line bg-white px-4 py-2.5 text-xs font-semibold text-muted transition-colors group-hover:border-muted/60 sm:w-auto">
            <Lock size={13} className="text-muted" />
            <span>Terkunci</span>
          </div>
        ) : (
          <div className="grid h-10 w-10 place-items-center rounded-lg border border-line/60 bg-white text-muted transition-all group-hover:border-primary group-hover:bg-primary group-hover:text-white sm:h-11 sm:w-11">
            <ChevronRight size={18} />
          </div>
        )}
      </div>
    </Link>
  );
}

export function CalendarPreviewCard({ preview }: { preview: CalendarPreview }) {
  return (
    <div className="overflow-hidden rounded-2xl border border-line/50 bg-white shadow-sm">
      <div className="border-b border-line/40 p-5 sm:p-6">
        <div className="flex items-center gap-4">
          <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-primary-soft/60 text-primary">
            <CalendarCheck2 size={22} aria-hidden="true" />
          </div>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Preview Kalender
            </span>
            <h2 className="mt-0.5 text-lg font-bold tracking-tight text-ink sm:text-xl">
              {preview.title}
            </h2>
          </div>
        </div>
      </div>

      <dl className="grid gap-3 p-5 text-sm sm:grid-cols-2 sm:p-6">
        <div className="rounded-xl bg-black/[0.02] p-3.5">
          <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
            Waktu
          </dt>
          <dd className="mt-1 font-semibold text-ink">
            {formatEventDate(preview.date)}, {preview.startTime}-{preview.endTime} WIB
          </dd>
        </div>

        <div className="rounded-xl bg-black/[0.02] p-3.5">
          <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
            Lokasi
          </dt>
          <dd className="mt-1 font-semibold text-ink">{preview.location}</dd>
        </div>

        <div className="rounded-xl bg-black/[0.02] p-3.5 sm:col-span-2">
          <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
            Deskripsi Agenda
          </dt>
          <dd className="mt-1 text-xs leading-relaxed text-ink sm:text-sm">
            {preview.description}
          </dd>
        </div>

        <div className="rounded-xl bg-black/[0.02] p-3.5 sm:col-span-2">
          <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
            Peserta
          </dt>
          <dd className="mt-1 text-xs font-medium text-ink sm:text-sm">
            {preview.participantNames.join(", ")}
          </dd>
        </div>
      </dl>

      <div className="flex flex-wrap items-center gap-3 border-t border-line/40 p-5 sm:p-6">
        <Button disabled title="Integrasi kalender menunggu backend" className="opacity-70">
          <CalendarDays size={16} aria-hidden="true" /> Google Calendar
        </Button>
        <Button variant="secondary" disabled title="Integrasi kalender menunggu backend" className="opacity-70">
          Microsoft Calendar
        </Button>
        <span className="text-xs font-medium text-muted">
          Demo frontend, belum mengirim data ke kalender.
        </span>
      </div>
    </div>
  );
}
