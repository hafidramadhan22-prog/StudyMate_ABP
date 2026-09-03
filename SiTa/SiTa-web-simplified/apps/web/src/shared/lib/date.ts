const jakartaDateFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Jakarta",
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});

const jakartaShortFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Jakarta",
  day: "numeric",
  month: "short",
});

const jakartaTimeFormatter = new Intl.DateTimeFormat("id-ID", {
  timeZone: "Asia/Jakarta",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const jakartaPartsFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Jakarta",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function dateOnlyToUtc(date: string): Date {
  const [year, month, day] = date.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

function partsOf(value: Date | string): Record<string, string> {
  const date = typeof value === "string" ? new Date(value) : value;
  return Object.fromEntries(
    jakartaPartsFormatter
      .formatToParts(date)
      .filter((part) => part.type !== "literal")
      .map((part) => [part.type, part.value]),
  );
}

export function formatDateTimeRange(start: string, end: string): string {
  const startDate = new Date(start);
  const endDate = new Date(end);
  return `${jakartaDateFormatter.format(startDate)}, ${jakartaTimeFormatter.format(startDate)}-${jakartaTimeFormatter.format(endDate)} WIB`;
}

export function formatShortDate(iso: string): string {
  const value = /^\d{4}-\d{2}-\d{2}$/.test(iso)
    ? `${iso}T00:00:00+07:00`
    : iso;
  return jakartaShortFormatter.format(new Date(value));
}

export function formatDate(iso: string): string {
  return jakartaDateFormatter.format(new Date(iso));
}

export function formatTime(iso: string): string {
  return jakartaTimeFormatter.format(new Date(iso));
}

export function jakartaDateOnly(value: Date | string = new Date()): string {
  const parts = partsOf(value);
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function addDaysToDateOnly(date: string, amount: number): string {
  const result = dateOnlyToUtc(date);
  result.setUTCDate(result.getUTCDate() + amount);
  return result.toISOString().slice(0, 10);
}

export function startOfJakartaWeek(value: Date | string = new Date()): string {
  const current = jakartaDateOnly(value);
  const result = dateOnlyToUtc(current);
  const day = result.getUTCDay();
  const diff = day === 0 ? -6 : 1 - day;
  result.setUTCDate(result.getUTCDate() + diff);
  return result.toISOString().slice(0, 10);
}

export function addMinutesToTime(time: string, minutes: number): string {
  const [hours, mins] = time.split(":").map(Number);
  const total = hours * 60 + mins + minutes;
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

export function toJakartaIso(date: string, time: string): string {
  return `${date}T${time}:00+07:00`;
}

export function jakartaSlotParts(value: Date | string): {
  date: string;
  time: string;
} {
  const parts = partsOf(value);
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    time: `${parts.hour}:${parts.minute}`,
  };
}

export function jakartaGreeting(value: Date = new Date()): string {
  const hour = Number(partsOf(value).hour);
  if (hour < 11) return "Selamat pagi";
  if (hour < 15) return "Selamat siang";
  if (hour < 18) return "Selamat sore";
  return "Selamat malam";
}

export function isHalfOpenOverlap(
  startA: string,
  endA: string,
  startB: string,
  endB: string,
): boolean {
  return new Date(startA) < new Date(endB) && new Date(startB) < new Date(endA);
}
