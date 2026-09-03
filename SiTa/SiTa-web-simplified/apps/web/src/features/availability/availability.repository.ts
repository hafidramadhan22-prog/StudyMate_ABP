import { apiRequest, mockDelay } from "../../shared/api/client";
import { isMockApi } from "../../shared/config/product";
import type {
  CalendarBusyInterval,
  LecturerAvailability,
} from "../../shared/types/domain";
import { readStorage, writeStorage } from "../../shared/lib/storage";
import { readMockManagedUsers } from "../admin/admin.service";

export const AVAILABILITY_STORAGE_KEY = "sita.demo-availability-v2";

const seededHours: Record<string, Record<number, number[]>> = {
  "demo-lecturer": { 1: [8, 9, 10, 11], 2: [10, 11, 13, 14], 3: [8, 9], 4: [13, 14], 5: [8, 9, 10, 11] },
  "lecturer-02": { 1: [8, 9], 2: [10, 11], 3: [8, 9, 10, 11], 4: [13, 14], 5: [8, 9] },
  "lecturer-03": { 1: [10, 11], 2: [10, 11, 13, 14], 3: [8, 9], 4: [13, 14, 15, 16], 5: [8, 9] },
  "lecturer-04": { 1: [8, 9, 10, 11], 2: [13, 14], 3: [8, 9], 4: [10, 11, 13, 14], 5: [8, 9, 10, 11] },
};

function recurringSlotsFor(lecturerId: string): string[] {
  const lecturerNumber = Number(lecturerId.match(/\d+/)?.[0] ?? 1);
  const generatedHours = Object.fromEntries(
    [1, 2, 3, 4, 5].map((day) => [
      day,
      [8, 9, 10, 11, 12, 13, 14, 15, 16].filter(
        (hour) => (lecturerNumber * 5 + day * 3 + hour * 2) % 10 < 6,
      ),
    ]),
  ) as Record<number, number[]>;

  return Object.entries(seededHours[lecturerId] ?? generatedHours).flatMap(([day, hours]) =>
    hours.map((hour) => `${day}-${String(hour).padStart(2, "0")}`),
  );
}

function toMinutes(value: string): number {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
}

export function availabilitySlotId(date: string, startTime: string, endTime: string): string {
  return `${date}_${startTime}_${endTime}`;
}

export function isLecturerAvailable(
  row: LecturerAvailability,
  date: string,
  startTime: string,
  endTime: string,
): boolean {
  const slotId = availabilitySlotId(date, startTime, endTime);
  if (Object.prototype.hasOwnProperty.call(row.slotOverrides, slotId)) {
    return row.slotOverrides[slotId];
  }

  const weekday = new Date(`${date}T12:00:00`).getDay();
  const start = toMinutes(startTime);
  const end = toMinutes(endTime);
  if (weekday === 0 || weekday === 6 || end <= start) return false;

  for (let cursor = Math.floor(start / 60) * 60; cursor < end; cursor += 60) {
    const hour = String(Math.floor(cursor / 60)).padStart(2, "0");
    if (!row.recurringAvailableSlots.includes(`${weekday}-${hour}`)) return false;
  }
  return true;
}

export function isCalendarSlotBusy(
  busyIntervals: CalendarBusyInterval[],
  date: string,
  startTime: string,
  endTime: string,
): boolean {
  const slotStart = new Date(`${date}T${startTime}:00+07:00`).getTime();
  const slotEnd = new Date(`${date}T${endTime}:00+07:00`).getTime();
  if (!Number.isFinite(slotStart) || !Number.isFinite(slotEnd) || slotEnd <= slotStart) {
    return false;
  }
  return busyIntervals.some((interval) => {
    const busyStart = new Date(interval.start).getTime();
    const busyEnd = new Date(interval.end).getTime();
    return Number.isFinite(busyStart) && Number.isFinite(busyEnd) && busyStart < slotEnd && busyEnd > slotStart;
  });
}

function seedRows(): LecturerAvailability[] {
  return readMockManagedUsers()
    .filter((user) => user.role === "lecturer" && user.status === "active")
    .map((user) => ({
      lecturerId: user.id,
      lecturerName: user.name,
      lecturerEmail: user.email,
      lecturerCode: (user.lecturerCode ?? "---").slice(0, 3).toUpperCase(),
      recurringAvailableSlots: recurringSlotsFor(user.id),
      slotOverrides: {},
      updatedAt: "2026-08-04T09:00:00+07:00",
    }));
}

function availabilityStore(): LecturerAvailability[] {
  const stored = readStorage<LecturerAvailability[]>(AVAILABILITY_STORAGE_KEY, seedRows());
  const storedById = new Map(stored.map((row) => [row.lecturerId, row]));
  return seedRows().map((seeded) => {
    const storedRow = storedById.get(seeded.lecturerId);
    if (!storedRow) return seeded;
    return {
      ...seeded,
      recurringAvailableSlots:
        storedRow.recurringAvailableSlots ?? seeded.recurringAvailableSlots,
      slotOverrides: storedRow.slotOverrides ?? {},
      updatedAt: storedRow.updatedAt ?? seeded.updatedAt,
    };
  });
}

export const availabilityService = {
  async list(): Promise<LecturerAvailability[]> {
    if (!isMockApi) return apiRequest<LecturerAvailability[]>("/availability");
    await mockDelay();
    return availabilityStore();
  },

  async toggle(
    lecturerId: string,
    date: string,
    startTime: string,
    endTime: string,
  ): Promise<LecturerAvailability[]> {
    if (!isMockApi) {
      return apiRequest<LecturerAvailability[]>("/availability/me/slots", {
        method: "PUT",
        body: JSON.stringify({ date, startTime, endTime }),
      });
    }
    await mockDelay(80);
    const rows = availabilityStore().map((row) => {
      if (row.lecturerId !== lecturerId) return row;
      const slotId = availabilitySlotId(date, startTime, endTime);
      const currentlyAvailable = isLecturerAvailable(row, date, startTime, endTime);
      return {
        ...row,
        slotOverrides: { ...row.slotOverrides, [slotId]: !currentlyAvailable },
        updatedAt: new Date().toISOString(),
      };
    });
    writeStorage(AVAILABILITY_STORAGE_KEY, rows);
    return rows;
  },

  async replaceForAdmin(
    lecturerId: string,
    recurringAvailableSlots: string[],
    slotOverrides: Record<string, boolean>,
  ): Promise<LecturerAvailability[]> {
    if (!isMockApi) {
      await apiRequest(`/admin/users/${encodeURIComponent(lecturerId)}/availability`, {
        method: "PUT",
        body: JSON.stringify({ recurringAvailableSlots, slotOverrides }),
      });
      return this.list();
    }
    await mockDelay(80);
    const rows = availabilityStore().map((row) => row.lecturerId === lecturerId
      ? { ...row, recurringAvailableSlots: [...recurringAvailableSlots].sort(), slotOverrides: { ...slotOverrides }, updatedAt: new Date().toISOString() }
      : row);
    writeStorage(AVAILABILITY_STORAGE_KEY, rows);
    return rows;
  },

  async clearForAdmin(lecturerId: string): Promise<LecturerAvailability[]> {
    if (!isMockApi) {
      await apiRequest(`/admin/users/${encodeURIComponent(lecturerId)}/availability`, {
        method: "DELETE",
      });
      return this.list();
    }
    return this.replaceForAdmin(lecturerId, [], {});
  },
};
