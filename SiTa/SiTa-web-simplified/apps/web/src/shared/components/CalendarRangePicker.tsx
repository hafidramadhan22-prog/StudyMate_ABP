import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useState } from "react";

const DAY_MS = 86_400_000;

export const DAY_MS_NUMBER = DAY_MS;
export const MAX_RANGE_DAYS = 14;
export const MAX_EVENT_RANGE_DAYS = 31;

export function localIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function addDays(date: string, amount: number): string {
  const value = new Date(`${date}T12:00:00`);
  value.setDate(value.getDate() + amount);
  return localIsoDate(value);
}

export function longDateLabel(date: string): string {
  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${date}T12:00:00`));
}

export function formatDateRange(startDate: string, endDate: string): string {
  if (startDate === endDate) return longDateLabel(startDate);
  return `${longDateLabel(startDate)} - ${longDateLabel(endDate)}`;
}

function calendarCells(month: Date): Date[] {
  const first = new Date(month.getFullYear(), month.getMonth(), 1, 12);
  const cursor = new Date(first);
  cursor.setDate(first.getDate() - first.getDay());
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(cursor);
    date.setDate(cursor.getDate() + index);
    return date;
  });
}

export function CalendarRangePicker({
  startDate,
  endDate,
  onChange,
  onClose,
  maxDays = MAX_RANGE_DAYS,
  ariaLabel = "Pilih rentang tanggal",
}: {
  startDate: string;
  endDate: string;
  onChange: (start: string, end: string) => void;
  onClose: () => void;
  maxDays?: number;
  ariaLabel?: string;
}) {
  const [visibleMonth, setVisibleMonth] = useState(
    () => new Date(`${startDate}T12:00:00`),
  );
  const [pendingStart, setPendingStart] = useState<string | null>(null);
  const [error, setError] = useState("");
  const days = calendarCells(visibleMonth);
  const today = localIsoDate(new Date());

  const selectDate = (date: string) => {
    if (!pendingStart) {
      setPendingStart(date);
      onChange(date, date);
      setError("");
      return;
    }

    const start = date < pendingStart ? date : pendingStart;
    const end = date < pendingStart ? pendingStart : date;
    const difference = Math.round(
      (new Date(`${end}T12:00:00`).getTime() - new Date(`${start}T12:00:00`).getTime()) / DAY_MS,
    );
    if (difference >= maxDays) {
      setError(`Pilih rentang maksimal ${maxDays} hari.`);
      return;
    }
    onChange(start, end);
    onClose();
  };

  return (
    <div className="absolute right-0 top-full z-30 mt-3 w-[min(92vw,360px)] rounded-xl border border-line bg-white p-4 shadow-lg" role="dialog" aria-label={ariaLabel}>
      <div className="flex items-center justify-between gap-2">
        <button type="button" className="icon-button" aria-label="Bulan sebelumnya" onClick={() => setVisibleMonth((current) => new Date(current.getFullYear(), current.getMonth() - 1, 1, 12))}><ChevronLeft size={18} aria-hidden="true" /></button>
        <p className="text-sm font-black capitalize text-ink">{new Intl.DateTimeFormat("id-ID", { month: "long", year: "numeric" }).format(visibleMonth)}</p>
        <div className="flex items-center gap-1">
          <button type="button" className="icon-button" aria-label="Bulan berikutnya" onClick={() => setVisibleMonth((current) => new Date(current.getFullYear(), current.getMonth() + 1, 1, 12))}><ChevronRight size={18} aria-hidden="true" /></button>
          <button type="button" className="icon-button" aria-label="Tutup kalender" onClick={onClose}><X size={17} aria-hidden="true" /></button>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-7 text-center text-[11px] font-bold uppercase text-muted" aria-hidden="true">
        {['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab'].map((day) => <span key={day} className="py-1">{day}</span>)}
      </div>
      <div className="mt-1 grid grid-cols-7 gap-1">
        {days.map((day) => {
          const iso = localIsoDate(day);
          const outsideMonth = day.getMonth() !== visibleMonth.getMonth();
          const endpoint = iso === startDate || iso === endDate;
          const inRange = iso >= startDate && iso <= endDate;
          const ariaLabel = new Intl.DateTimeFormat("id-ID", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
          }).format(day);
          return (
            <button
              key={iso}
              type="button"
              aria-label={`Pilih ${ariaLabel}`}
              aria-pressed={inRange}
              onClick={() => selectDate(iso)}
              className={`relative grid aspect-square place-items-center rounded-lg text-xs font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${endpoint ? "bg-primary text-white shadow-sm" : inRange ? "bg-primary-soft/50 text-ink" : outsideMonth ? "text-line hover:bg-black/[0.03]" : "text-ink hover:bg-black/[0.04]"} ${iso === today && !endpoint ? "ring-1 ring-inset ring-primary" : ""}`}
            >
              {day.getDate()}
            </button>
          );
        })}
      </div>
      <div className="mt-4 flex items-center justify-between gap-3 border-t border-line/40 pt-3">
        <p className="text-[11px] leading-4 text-muted">{pendingStart ? "Pilih tanggal akhir, atau gunakan satu hari." : "Pilih tanggal mulai."}</p>
        {pendingStart && <button type="button" className="shrink-0 text-xs font-bold text-primary hover:underline" onClick={onClose}>Gunakan satu hari</button>}
      </div>
      {error && <p className="mt-2 text-xs font-bold text-primary" role="alert">{error}</p>}
    </div>
  );
}