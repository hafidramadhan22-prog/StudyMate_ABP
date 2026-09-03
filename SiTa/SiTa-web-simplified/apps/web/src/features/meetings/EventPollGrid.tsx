import { CalendarArrowDown, CheckCircle2, CloudDownload, Eye, Lock, Users } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button, ConfirmDialog } from "../../shared/components/ui";
import { ErrorState, LoadingSkeleton, Toast } from "../../shared/components/feedback";
import { heatStyle } from "../../shared/lib/heat";
import { isMockApi } from "../../shared/config/product";
import { calendarService } from "../integrations/calendar/calendar.service";
import { eventsService, meetingSlotsService } from "./meeting.repository";
import type {
  AcademicEvent,
  EventSlotGrid,
  User,
} from "../../shared/types/domain";

function providerName(provider: "google" | "microsoft"): string {
  return provider === "google" ? "Google Calendar" : "Microsoft Teams Calendar";
}

function longDateLabelLocal(date: string): string {
  return new Intl.DateTimeFormat("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${date}T12:00:00`));
}

interface HoveredCell {
  date: string;
  time: string;
  available: number;
  of: number;
  availableNames?: string[];
  busyNames?: string[];
}

interface FinalRange {
  date: string;
  from: string;
  to: string;
}

interface TipPosition {
  x: number;
  y: number;
  flip: boolean;
  below: boolean;
}

export function EventPollGrid({
  event,
  user,
  onFinalized,
  mode: controlledMode,
  peekSelectedIds: controlledPeekIds,
}: {
  event: AcademicEvent;
  user: User;
  onFinalized?: () => void;
  mode?: "filling" | "peek";
  peekSelectedIds?: string[];
}) {
  const [internalMode] = useState<"filling" | "peek">("filling");
  const [internalPeekIds, setInternalPeekIds] = useState<string[]>([]);
  const mode = controlledMode ?? internalMode;
  const peekSelectedIds = controlledPeekIds ?? internalPeekIds;

  const [grid, setGrid] = useState<EventSlotGrid | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [hovered, setHovered] = useState<HoveredCell | null>(null);
  const [tipPos, setTipPos] = useState<TipPosition>({ x: 0, y: 0, flip: false, below: false });
  const [importOpen, setImportOpen] = useState(false);
  const [importLoading, setImportLoading] = useState(false);
  const [connectOpen, setConnectOpen] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [picking, setPicking] = useState(false);
  const [range, setRange] = useState<FinalRange | null>(null);
  const [pickError, setPickError] = useState<string | null>(null);
  const [finalizeOpen, setFinalizeOpen] = useState(false);
  const [finalizing, setFinalizing] = useState(false);
  const gridWrapRef = useRef<HTMLDivElement>(null);

  const reload = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await meetingSlotsService.getGrid(event.id, user);
      setGrid(data);
      if (internalPeekIds.length === 0 && data.participants.length > 0) {
        setInternalPeekIds(data.participants.map((p) => p.userId));
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Grid ketersediaan belum dapat dimuat.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [event.id]);

  const isCreator = event.createdBy.id === user.id;
  const isFixed = event.status === "fixed";
  const effectiveMode = isFixed ? "peek" : mode;

  const activeVoters = useMemo(() => {
    if (!grid) return [];
    if (effectiveMode === "peek") {
      return grid.participants.filter((voter) => peekSelectedIds.includes(voter.userId));
    }
    return grid.participants;
  }, [grid, effectiveMode, peekSelectedIds]);

  const peekSummary = useMemo(() => {
    if (effectiveMode !== "peek") return "";
    if (activeVoters.length === 0) return "Pilih peserta di kanan untuk melihat ketersediaan";
    if (activeVoters.length === 1) return `${activeVoters[0].name} bisa di slot mana aja`;
    const names = activeVoters.slice(0, 2).map((voter) => voter.name).join(", ");
    const remaining = activeVoters.length - 2;
    return remaining > 0
      ? `${names} dan ${remaining} peserta lain bisa di slot mana aja`
      : `${names} bisa di slot mana aja`;
  }, [activeVoters, effectiveMode]);

  const getCellCount = (key: string) => {
    if (effectiveMode === "filling") {
      return grid?.counts[key] ?? { available: 0, of: grid?.participants.length ?? 0 };
    }
    const available = activeVoters.filter((voter) => voter.marks.includes(key)).length;
    return { available, of: activeVoters.length };
  };

  const showTip = (
    event: React.MouseEvent<HTMLButtonElement> | React.FocusEvent<HTMLButtonElement>,
    date: string,
    time: string,
    available: number,
    of: number,
    key: string,
  ) => {
    let availableNames: string[] | undefined;
    let busyNames: string[] | undefined;
    if (effectiveMode === "peek" && activeVoters.length > 0) {
      availableNames = activeVoters.filter((v) => v.marks.includes(key)).map((v) => v.name);
      busyNames = activeVoters.filter((v) => !v.marks.includes(key)).map((v) => v.name);
    }
    setHovered({ date, time, available, of, availableNames, busyNames });
    const cell = event.currentTarget.getBoundingClientRect();
    const holder = gridWrapRef.current?.getBoundingClientRect();
    if (!holder) return;
    const width = gridWrapRef.current?.clientWidth ?? holder.width;
    const x = Math.max(8, Math.min(width - 8, cell.left - holder.left + cell.width / 2));
    const top = cell.top - holder.top;
    setTipPos({ x, y: top, flip: x > width / 2, below: top < 64 });
  };

  const myParticipant = grid?.participants.find((voter) => voter.userId === user.id);
  const myMarks = new Set(myParticipant?.marks ?? []);
  const myFilledCount = myParticipant?.marks.length ?? 0;

  const toggle = async (key: string) => {
    if (effectiveMode === "peek") return;
    const next = new Set(myMarks);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    const marks = [...next];
    setGrid(
      (current) =>
        current && {
          ...current,
          participants: current.participants.map((voter) =>
            voter.userId === user.id
              ? { ...voter, marks, sources: marks.map(() => "manual" as const) }
              : voter,
          ),
        },
    );
    try {
      const updated = await meetingSlotsService.putMarks(event.id, user, marks);
      setGrid(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Perubahan belum tersimpan.");
      await reload();
    }
  };

  const slotAvailable = (date: string, time: string) => {
    const key = `${date}_${time}`;
    const count = getCellCount(key);
    return count.available > 0;
  };

  const applyRangeClick = (date: string, time: string) => {
    const current = range;
    const step = grid?.stepMinutes ?? 30;
    if (!slotAvailable(date, time)) {
      setPickError(
        `Slot ${longDateLabelLocal(date)} pukul ${time} tidak bisa dipilih: semua dosen tidak tersedia pada jam itu.`,
      );
      return;
    }
    if (!current || current.date !== date) {
      setPickError(null);
      setRange({ date, from: time, to: time });
      return;
    }
    const fromMin = toMinutes(current.from);
    const toMin = toMinutes(current.to);
    const targetMin = toMinutes(time);
    if (targetMin >= fromMin && targetMin <= toMin) {
      if (targetMin === fromMin && targetMin === toMin) {
        setPickError(null);
        setRange(null);
        return;
      }
      if (targetMin === fromMin) {
        const next = fromMin + step;
        if (next > toMin) setRange(null);
        else setRange({ ...current, from: shiftMinutes(current.from, step) });
        setPickError(null);
        return;
      }
      if (targetMin === toMin) {
        const next = toMin - step;
        if (next < fromMin) setRange(null);
        else setRange({ ...current, to: shiftMinutes(current.to, -step) });
        setPickError(null);
        return;
      }
      return;
    }
    if (targetMin < fromMin) {
      for (let cursor = fromMin - step; cursor >= targetMin; cursor -= step) {
        if (!slotAvailable(date, formatMinutes(cursor))) {
          setPickError(
            `Blok slot final tidak boleh melewati slot yang tidak tersedia (${formatMinutes(cursor)}) pada hari yang sama.`,
          );
          return;
        }
      }
      setRange({ ...current, from: time });
      setPickError(null);
      return;
    }
    for (let cursor = toMin + step; cursor <= targetMin; cursor += step) {
      if (!slotAvailable(date, formatMinutes(cursor))) {
        setPickError(
          `Blok slot final tidak boleh melewati slot yang tidak tersedia (${formatMinutes(cursor)}) pada hari yang sama.`,
        );
        return;
      }
    }
    setRange({ ...current, to: time });
    setPickError(null);
  };

  const stepMinutes = grid?.stepMinutes ?? 30;
  const fixedSlots = new Set<string>();
  let fixedLabel = "";
  if (isFixed && event.date && event.startTime && event.endTime) {
    for (let cursor = toMinutes(event.startTime); cursor < toMinutes(event.endTime); cursor += stepMinutes) {
      fixedSlots.add(`${event.date}_${formatMinutes(cursor)}`);
    }
    fixedLabel = `${event.startTime}-${event.endTime}`;
  }

  const handleCellClick = (key: string) => {
    if (isFixed) return;
    const [date, time] = key.split("_");
    if (picking && isCreator) {
      applyRangeClick(date, time);
      return;
    }
    if (effectiveMode === "peek") {
      return;
    }
    void toggle(key);
  };

  const slotKeysInRange = () => {
    if (!range) return [];
    const step = grid?.stepMinutes ?? 30;
    const keys: string[] = [];
    for (let cursor = toMinutes(range.from); cursor <= toMinutes(range.to); cursor += step) {
      keys.push(`${range.date}_${formatMinutes(cursor)}`);
    }
    return keys;
  };

  const rangeCount = range ? slotKeysInRange().length : 0;
  const rangeEnd = range ? shiftMinutes(range.to, grid?.stepMinutes ?? 30) : "";

  const runFinalize = async () => {
    if (!range) return;
    const unavailableInRange = slotKeysInRange().some(
      (key) => (grid?.counts[key]?.available ?? 0) === 0,
    );
    if (unavailableInRange) {
      setFinalizeOpen(false);
      setPickError("Blok slot final mengandung slot yang tidak tersedia. Pilih blok yang tersedia semua.");
      return;
    }
    setFinalizing(true);
    setError(null);
    try {
      await eventsService.finalize(event.id, slotKeysInRange());
      setFinalizeOpen(false);
      setPicking(false);
      setRange(null);
      await reload();
      onFinalized?.();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Event belum dapat dikunci.");
    } finally {
      setFinalizing(false);
    }
  };

  const runImport = async () => {
    setImportOpen(false);
    setImportLoading(true);
    setError(null);
    try {
      const updated = await meetingSlotsService.importCalendar(event.id, user);
      setGrid(updated);
      setNotice("Slot dari kalender diimpor. Slot sibuk dikosongkan, slot kosong diisi.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Impor belum berhasil.");
    } finally {
      setImportLoading(false);
    }
  };

  const runConnect = async () => {
    setConnecting(true);
    setError(null);
    try {
      await calendarService.connect(user.id, "google");
      setConnectOpen(false);
      if (isMockApi) {
        await reload();
        setNotice("Google Calendar tersambung. Pilih Import untuk mengisi grid dari kalender.");
      } else {
        setNotice("Arahkan ke Google untuk menyetujui akses kalender. Selesai, kembali ke halaman ini dan pilih Import.");
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Google Calendar belum dapat disambungkan.");
    } finally {
      setConnecting(false);
    }
  };

  const openCalendarAction = () => {
    if (importConnected) setImportOpen(true);
    else setConnectOpen(true);
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error} onRetry={() => void reload()} />;
  if (!grid) return null;

  const times = gridTimesFrom(grid);
  const dates = gridDatesFrom(grid);
  const importConnected = grid.importable?.connected && Boolean(grid.importable?.provider);

  return (
    <section className="space-y-4">
      <Toast tone={isFixed ? "success" : effectiveMode === "peek" ? "info" : "info"}>
        <span className="inline-flex items-center gap-2">
          {isFixed ? (
            <>
              <Lock size={15} aria-hidden="true" />
              Event sudah dikunci. Slot tidak dapat diubah lagi.
            </>
          ) : effectiveMode === "peek" ? (
            <>
              <Eye size={15} className="text-primary shrink-0" aria-hidden="true" />
              Mode Peek aktif: Anda sedang melihat ketersediaan {activeVoters.length} peserta terpilih (pengisian slot dinonaktifkan).
            </>
          ) : (
            <>
              <Users size={15} className="shrink-0" aria-hidden="true" />
              Poll masih terbuka. Isi jam yang memungkinkan; semakin pekat sel, semakin banyak dosen tersedia.
            </>
          )}
        </span>
      </Toast>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-bold text-ink">
            {effectiveMode === "peek"
              ? peekSummary
              : `${grid.participants.length} dosen diundang · kamu sudah mengisi ${myFilledCount} slot`}
          </p>
          {effectiveMode === "peek" && activeVoters.length > 0 && (
            <p className="mt-0.5 text-xs text-muted">
              {activeVoters.length} dari {grid.participants.length} peserta dipilih
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isCreator && !isFixed && (
            <Button
              variant="secondary"
              aria-pressed={picking}
              onClick={() => {
                setPicking((value) => {
                  if (value) setPickError(null);
                  return !value;
                });
              }}
            >
              <CheckCircle2 size={16} aria-hidden="true" /> {picking ? "Selesai pilih slot" : "Pilih slot final"}
            </Button>
          )}
          {isCreator && !isFixed && range && (
            <Button
              onClick={() => setFinalizeOpen(true)}
              disabled={finalizing}
              title="Slot terpilih: blok berurutan menjadi durasi event"
            >
              <Lock size={16} aria-hidden="true" /> Kunci Event
            </Button>
          )}
          {picking && isCreator && (
            <span className="text-xs font-bold leading-5 text-muted">
              {range ? (
                <>
                  Slot final: <span className="text-primary">{longDateLabelLocal(range.date)}</span>, {range.from}-{rangeEnd} ({rangeCount} slot berurutan)
                </>
              ) : (
                "Klik sel untuk menandai awal, klik sel lain untuk menambah durasi."
              )}
            </span>
          )}
          {pickError && (
            <p role="alert" className="w-full text-xs font-bold text-primary">
              {pickError}
            </p>
          )}
          {isFixed ? (
            <span className="text-xs font-semibold text-muted">
              <Lock size={14} className="mr-1 inline" aria-hidden="true" />
              Grid terkunci oleh pembuat event.
            </span>
          ) : effectiveMode === "filling" ? (
            <span className="flex flex-wrap items-center gap-2">
              <Button variant="secondary" disabled={importLoading} onClick={openCalendarAction}>
                <CalendarArrowDown size={16} aria-hidden="true" />
                {importConnected
                  ? `Import dari ${providerName(grid.importable!.provider!)}`
                  : "Hubungkan & Import dari Google Calendar"}
              </Button>
              {!importConnected && (
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted">
                  <CloudDownload size={14} aria-hidden="true" />
                  Kalender belum terhubung. Sambungkan sekali lewat Google untuk mengimpor slot.
                </span>
              )}
            </span>
          ) : null}
        </div>
      </div>

      {isFixed && event.date && fixedLabel && (
        <p className="text-xs font-extrabold text-primary">
          <Lock size={13} className="mr-1 inline" aria-hidden="true" />
          Slot final ditetapkan: {longDateLabelLocal(event.date)}, {fixedLabel}
        </p>
      )}

      <div ref={gridWrapRef} className="relative">
        <div className="overflow-x-auto rounded-xl border border-line/50 bg-white">
          <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              <th className="sticky left-0 z-10 border-b border-r border-line/50 bg-black/[0.02] px-3 py-2 text-left text-[11px] font-bold uppercase tracking-[0.1em] text-muted">
                Jam
              </th>
              {dates.map((date) => {
                const label = new Intl.DateTimeFormat("id-ID", {
                  weekday: "short",
                  day: "numeric",
                  month: "short",
                }).format(new Date(`${date}T12:00:00`));
                return (
                  <th key={date} className="min-w-24 border-b border-line/50 bg-black/[0.02] px-2 py-2 text-center text-[11px] font-bold uppercase tracking-[0.06em] text-muted">
                    {label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {times.map((time) => (
              <tr key={time}>
                <td className="sticky left-0 z-10 whitespace-nowrap border-b border-r border-line/50 bg-white px-3 py-1 text-xs font-bold text-muted">
                  {time}
                </td>
                {dates.map((date) => {
                  const key = `${date}_${time}`;
                  const count = getCellCount(key);
                  const marked = mode === "filling" && myMarks.has(key);
                  const chosen = fixedSlots.has(key) || Boolean(
                    range &&
                      range.date === date &&
                      toMinutes(time) >= toMinutes(range.from) &&
                      toMinutes(time) <= toMinutes(range.to),
                  );
                  const available = count.available;
                  const of = count.of;
                  const fullLabel = `${longDateLabelLocal(date)} pukul ${time}`;
                  const isInteractive = !isFixed && (mode === "filling" || (picking && isCreator));
                  return (
                    <td key={key} className="border-b border-line/30 p-1 text-center">
                      <button
                        type="button"
                        aria-pressed={marked}
                        aria-disabled={isFixed || mode === "peek" && !(picking && isCreator)}
                        aria-label={`${fullLabel}: ${available} dari ${of} ${mode === "peek" ? "peserta terpilih" : "dosen"} tersedia${marked ? ", kamu mengisi" : ""}${chosen ? ", slot final terpilih" : ""}`}
                        onMouseEnter={(e) => showTip(e, date, time, available, of, key)}
                        onMouseLeave={() => setHovered(null)}
                        onFocus={(e) => showTip(e, date, time, available, of, key)}
                        onBlur={() => setHovered(null)}
                        onClick={() => handleCellClick(key)}
                        className={`h-9 w-full rounded-md border text-xs font-black transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                          marked && !chosen ? "ring-2 ring-inset ring-primary" : ""
                        } ${chosen ? "ring-2 ring-inset ring-ink/60" : ""} ${
                          !isInteractive ? "cursor-default" : "cursor-pointer"
                        } ${isFixed ? "cursor-not-allowed opacity-60" : ""}`}
                        style={
                          chosen
                            ? { backgroundColor: "#D32F2F", borderColor: "#D32F2F", fontSize: 14, color: "#ffffff" }
                            : marked
                            ? { backgroundColor: "#F8BBD0", borderColor: "rgba(211, 47, 47, 0.4)", color: "#000000" }
                            : of === 0
                            ? { backgroundColor: "#ffffff", borderColor: "rgba(189, 189, 189, 0.6)", color: "#616161" }
                            : heatStyle(available, of)
                        }
                      >
                        {chosen ? "✓✓" : marked ? "✓" : ""}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {hovered && (
        <div
          role="tooltip"
          aria-live="polite"
          className="pointer-events-none absolute z-20 max-w-sm rounded-xl border border-line/60 bg-white p-3 text-xs font-bold text-ink shadow-xl space-y-1.5"
          style={{
            left: tipPos.x,
            top: tipPos.y,
            transform: `translate(${tipPos.flip ? "calc(-100% - 12px)" : "12px"}, ${tipPos.below ? "14px" : "calc(-100% - 10px)"})`,
          }}
        >
          <div className="font-extrabold text-ink border-b border-line/40 pb-1">
            {longDateLabelLocal(hovered.date)} pukul {hovered.time}
          </div>
          <div className="text-muted">
            {hovered.of === 0
              ? "Pilih peserta di samping untuk melihat ketersediaan"
              : `${hovered.available} dari ${hovered.of} ${mode === "peek" ? "peserta terpilih" : "dosen"} tersedia`}
          </div>
          {mode === "peek" && hovered.of > 0 && (
            <div className="pt-1 text-[11px] space-y-1">
              {hovered.availableNames && hovered.availableNames.length > 0 && (
                <div className="text-primary">
                  <span className="font-extrabold">Tersedia:</span> {hovered.availableNames.join(", ")}
                </div>
              )}
              {hovered.busyNames && hovered.busyNames.length > 0 && (
                <div className="text-muted font-normal">
                  <span className="font-extrabold text-ink">Tidak tersedia:</span> {hovered.busyNames.join(", ")}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>

    <div className="flex flex-wrap items-center gap-4 text-xs text-muted">
        <p className="font-bold uppercase tracking-[0.1em] text-muted">Legenda</p>
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => (
          <span key={ratio} className="inline-flex items-center gap-1.5">
            <span className="h-4 w-6 rounded border" style={heatStyle(Math.round(ratio), 1)} aria-hidden="true" />
            {ratio === 0 ? "Kosong" : ratio === 1 ? "Semua tersedia" : `${Math.round(ratio * 100)}%`}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5">
          <span className="flex h-4 w-6 items-center justify-center rounded border text-[10px] text-white" style={{ backgroundColor: "#D32F2F", borderColor: "#D32F2F" }} aria-hidden="true">✓✓</span>
          Slot final terpilih
        </span>
      </div>

      <ConfirmDialog
        open={importOpen}
        tone="warning"
        title="Impor ketersediaan dari kalender"
        description={
          <>
            Slot yang sibuk di {providerName(grid.importable!.provider!)} akan dikosongkan dan slot yang kosong mengisi grid.{" "}
            <strong>Pengisian manual kamu hari ini akan diganti.</strong> Kamu tetap bisa mengubahnya secara manual setelah impor.
          </>
        }
        confirmLabel="Ganti & Impor"
        onConfirm={() => void runImport()}
        onClose={() => setImportOpen(false)}
      />

      <ConfirmDialog
        open={connectOpen}
        tone="warning"
        title="Sambungkan Google Calendar"
        description={
          <>
            Import slot membutuhkan izin membaca kalender Google. Menyambungkan akan membuka layar persetujuan Google, cukup sekali. Setelah tersambung, slot kosong di kalender bisa diisi otomatis ke grid dan diubah manual kapan saja.
          </>
        }
        confirmLabel={connecting ? "Menghubungkan…" : "Sambungkan Google Calendar"}
        onConfirm={() => void runConnect()}
        onClose={() => setConnectOpen(false)}
      />

      <ConfirmDialog
        open={finalizeOpen}
        tone="warning"
        title="Yakin? Kunci event ini?"
        description={
          <>
            Slot final {range ? `${longDateLabelLocal(range.date)} pukul ${range.from}-${rangeEnd} (${rangeCount} slot berurutan)` : ""} akan menjadi waktu tetap event.{" "}
            <strong>Setelah dikunci, slot tidak bisa diisi lagi dan event dikirim ke Google Calendar tiap peserta yang terhubung.</strong>
          </>
        }
        confirmLabel="Ya, kunci"
        cancelLabel="Tidak"
        onConfirm={() => void runFinalize()}
        onClose={() => setFinalizeOpen(false)}
      />
      {notice && <Toast>{notice}</Toast>}
    </section>
  );
}

function shiftMinutes(value: string, delta: number): string {
  const [hour, minute] = value.split(":").map(Number);
  const total = hour * 60 + minute + delta;
  const wrapped = ((total % 1440) + 1440) % 1440;
  return formatMinutes(wrapped);
}

function formatMinutes(minutes: number): string {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

function gridTimesFrom(grid: EventSlotGrid): string[] {
  const [hours, endHours] = [grid.slotStartTime, grid.slotEndTime];
  const start = toMinutes(hours);
  const end = toMinutes(endHours);
  const times: string[] = [];
  for (let cursor = start; cursor < end; cursor += grid.stepMinutes) {
    times.push(`${String(Math.floor(cursor / 60)).padStart(2, "0")}:${String(cursor % 60).padStart(2, "0")}`);
  }
  return times;
}

function gridDatesFrom(grid: EventSlotGrid): string[] {
  const dates: string[] = [];
  const cursor = new Date(`${grid.dateStart}T12:00:00`);
  const end = new Date(`${grid.dateEnd}T12:00:00`);
  for (; cursor <= end; cursor.setDate(cursor.getDate() + 1)) {
    const year = cursor.getFullYear();
    const month = String(cursor.getMonth() + 1).padStart(2, "0");
    const day = String(cursor.getDate()).padStart(2, "0");
    dates.push(`${year}-${month}-${day}`);
  }
  return dates;
}

function toMinutes(value: string): number {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
}