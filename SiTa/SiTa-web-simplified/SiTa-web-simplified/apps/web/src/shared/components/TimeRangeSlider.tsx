import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

const TIME_STEP_MINUTES = 30;
const RANGE_START_MINUTES = 0;
const RANGE_END_MINUTES = 23 * 60 + 30;

export interface TimeRange {
  start: string;
  end: string;
}

export function timeToMinutes(value: string): number {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
}

export function minutesToTime(value: number): string {
  return `${String(Math.floor(value / 60)).padStart(2, "0")}:${String(value % 60).padStart(2, "0")}`;
}

export function TimeRangeSlider({
  value,
  onChange,
  min = RANGE_START_MINUTES,
  max = RANGE_END_MINUTES,
  minGap = 30,
  maxGap = 600,
}: {
  value: TimeRange;
  onChange: (start: string, end: string) => void;
  min?: number;
  max?: number;
  minGap?: number;
  maxGap?: number;
}) {
  const trackRef = useRef<HTMLDivElement>(null);
  const [dragging, setDragging] = useState<"start" | "end" | null>(null);
  const start = timeToMinutes(value.start);
  const end = timeToMinutes(value.end);

  const snap = (raw: number): number => {
    const rounded = Math.round(raw / TIME_STEP_MINUTES) * TIME_STEP_MINUTES;
    return Math.min(max, Math.max(min, rounded));
  };

  const minuteFromPointer = (clientX: number): number => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return min;
    const ratio = (clientX - rect.left) / rect.width;
    return snap(min + ratio * (max - min));
  };

  const applyChange = (nextStart: number, nextEnd: number) => {
    const gap = nextEnd - nextStart;
    if (gap < minGap || gap > maxGap) return;
    onChange(minutesToTime(nextStart), minutesToTime(nextEnd));
  };

  const dragNext = (handle: "start" | "end", raw: number) => {
    const candidate = snap(raw);
    if (handle === "start") applyChange(candidate, end);
    else applyChange(start, candidate);
  };

  const handlePointerDown = (handle: "start" | "end") => (event: PointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(handle);
  };

  const handlePointerMove = (handle: "start" | "end") => (event: PointerEvent<HTMLDivElement>) => {
    if (dragging !== handle) return;
    dragNext(handle, minuteFromPointer(event.clientX));
  };

  const release = () => setDragging(null);

  const handleKey = (handle: "start" | "end") => (event: KeyboardEvent<HTMLDivElement>) => {
    const delta = event.key === "ArrowRight" || event.key === "ArrowUp" ? TIME_STEP_MINUTES : event.key === "ArrowLeft" || event.key === "ArrowDown" ? -TIME_STEP_MINUTES : 0;
    if (delta === 0) return;
    event.preventDefault();
    if (handle === "start") applyChange(snap(start + delta), end);
    else applyChange(start, snap(end + delta));
  };

  const handleTrackClick = (event: PointerEvent<HTMLDivElement>) => {
    if (dragging) return;
    const candidate = minuteFromPointer(event.clientX);
    const startDistance = Math.abs(candidate - start);
    const endDistance = Math.abs(candidate - end);
    dragNext(startDistance <= endDistance ? "start" : "end", candidate);
  };

  const left = (minute: number): number => ((minute - min) / (max - min)) * 100;
  const ticks = Array.from(
    { length: Math.floor((max - min) / TIME_STEP_MINUTES) + 1 },
    (_, index) => min + index * TIME_STEP_MINUTES,
  ).filter((minute) => minute % 120 === 0);

  const handCss = "absolute top-1/2 z-10 h-5 w-5 -translate-x-1/2 -translate-y-1/2 cursor-grab rounded-full border-2 border-white bg-primary shadow-md outline-none transition-transform hover:scale-[1.08] active:scale-[0.95] focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 active:cursor-grabbing";

  return (
    <div>
      <p className="text-sm font-black text-ink">
        Jam yang memungkinkan: <span className="text-primary">{value.start} - {value.end}</span>
      </p>
      <div
        ref={trackRef}
        role="group"
        aria-label="Rentang jam yang memungkinkan"
        className="relative mt-6 h-8 cursor-pointer select-none touch-none"
        onPointerDown={handleTrackClick}
      >
        <div className="absolute left-0 right-0 top-1/2 h-2 -translate-y-1/2 rounded-full bg-line/60" aria-hidden="true" />
        <div
          className="absolute top-1/2 h-2 -translate-y-1/2 rounded-full bg-primary"
          style={{ left: `${left(start)}%`, width: `${left(end) - left(start)}%` }}
          aria-hidden="true"
        />
        {ticks.map((minute) => (
          <span key={minute} className="absolute top-0 h-1.5 w-px bg-line" style={{ left: `${left(minute)}%` }} aria-hidden="true" />
        ))}
        {[
          { label: `${minutesToTime(min)}`, left: `${left(min)}%` },
          { label: `${minutesToTime(max)}`, left: `${left(max)}%` },
        ].map((tick) => (
          <span key={tick.label} className="absolute top-0 -translate-x-1/2 text-[10px] font-bold text-muted" style={{ left: tick.left }} aria-hidden="true">
            {tick.label}
          </span>
        ))}
        <div
          role="slider"
          tabIndex={0}
          aria-label="Jam mulai yang memungkinkan"
          aria-valuemin={min}
          aria-valuemax={max}
          aria-valuenow={start}
          aria-valuetext={value.start}
          aria-orientation="horizontal"
          className={handCss}
          style={{ left: `${left(start)}%` }}
          onPointerDown={handlePointerDown("start")}
          onPointerMove={handlePointerMove("start")}
          onPointerUp={release}
          onPointerCancel={release}
          onKeyDown={handleKey("start")}
        />
        <div
          role="slider"
          tabIndex={0}
          aria-label="Jam selesai yang memungkinkan"
          aria-valuemin={min}
          aria-valuemax={max}
          aria-valuenow={end}
          aria-valuetext={value.end}
          aria-orientation="horizontal"
          className={handCss}
          style={{ left: `${left(end)}%` }}
          onPointerDown={handlePointerDown("end")}
          onPointerMove={handlePointerMove("end")}
          onPointerUp={release}
          onPointerCancel={release}
          onKeyDown={handleKey("end")}
        />
      </div>
      <div className="mt-3 flex items-start gap-2">
        <p className="text-xs leading-5 text-muted">
          Seret gagang untuk memanjangkan atau memendekkan jendela waktu. Snap tiap 30 menit, maksimal 10 jam.
        </p>
      </div>
    </div>
  );
}