import { mockAccounts, mockUsers } from "../../mocks/fixtures";
import { apiRequest, mockDelay } from "../../shared/api/client";
import { isMockApi } from "../../shared/config/product";
import { calendarService } from "../integrations/calendar/calendar.service";
import { readStorage, writeStorage } from "../../shared/lib/storage";
import type {
  AdminEventInput,
  AcademicEvent,
  EventCreateInput,
  EventParticipant,
  EventSlotGrid,
  EventSlotVoter,
  ParticipantResponse,
  User,
} from "../../shared/types/domain";
import { readMockManagedUsers } from "../admin/admin.service";

export const EVENTS_STORAGE_KEY = "sijadwal.demo-events-v1";
export const SLOTS_STORAGE_KEY = "sijadwal.demo-meeting-slots-v1";

const lecturer = mockAccounts[0];
const lecturer02 = mockUsers[1];
const lecturer03 = mockUsers[2];
const lecturer04 = mockUsers[3];

const seededEvents: AcademicEvent[] = [
  {
    id: "event-001",
    title: "Sinkronisasi Proyek SiTa",
    agenda: "Menyepakati progres frontend, integrasi Telegram, dan pembagian pekerjaan minggu ini.",
    date: "2026-08-04",
    startTime: "09:00",
    endTime: "10:00",
    location: "Ruang Rapat Fakultas Informatika",
    timezone: "Asia/Jakarta",
    createdBy: lecturer,
    participants: [
      {
        id: lecturer02.id,
        name: lecturer02.name,
        email: lecturer02.email,
        response: "accepted",
        respondedAt: "2026-07-31T09:15:00+07:00",
      },
      {
        id: lecturer03.id,
        name: lecturer03.name,
        email: lecturer03.email,
        response: "pending",
      },
    ],
    status: "open",
    createdAt: "2026-07-31T08:00:00+07:00",
    updatedAt: "2026-07-31T09:15:00+07:00",
  },
  {
    id: "event-002",
    title: "Review Kesiapan Sidang",
    agenda: "Memeriksa daftar mahasiswa, kelengkapan ruang, dan kesiapan jadwal sidang periode Agustus.",
    date: "2026-08-06",
    startTime: "13:00",
    endTime: "14:30",
    location: "Online melalui Microsoft Teams",
    timezone: "Asia/Jakarta",
    createdBy: lecturer02,
    participants: [
      {
        id: lecturer.id,
        name: lecturer.name,
        email: lecturer.email,
        response: "pending",
      },
      {
        id: lecturer04.id,
        name: lecturer04.name,
        email: lecturer04.email,
        response: "accepted",
      },
    ],
    status: "open",
    createdAt: "2026-07-30T10:00:00+07:00",
    updatedAt: "2026-07-30T10:00:00+07:00",
  },
  {
    id: "event-003",
    title: "Diskusi Evaluasi Semester",
    agenda: "Membahas hasil evaluasi semester dan tindak lanjut perbaikan proses akademik.",
    date: "2026-08-08",
    startTime: "10:00",
    endTime: "11:00",
    location: "Gedung Panambulai, Lantai 2",
    timezone: "Asia/Jakarta",
    createdBy: lecturer03,
    participants: [
      {
        id: lecturer.id,
        name: lecturer.name,
        email: lecturer.email,
        response: "accepted",
        respondedAt: "2026-07-30T14:00:00+07:00",
      },
      {
        id: lecturer04.id,
        name: lecturer04.name,
        email: lecturer04.email,
        response: "accepted",
        respondedAt: "2026-07-30T14:10:00+07:00",
      },
    ],
    status: "fixed",
    fixedAt: "2026-07-30T15:00:00+07:00",
    createdAt: "2026-07-29T12:00:00+07:00",
    updatedAt: "2026-07-30T14:10:00+07:00",
  },
  {
    id: "event-004",
    title: "Penjadwalan Sidang Periode M2",
    agenda: "Isi jam mengajar atau waktu kosong yang memungkinkan seminggu ini agar jadwal sidang cocok untuk semua dosen.",
    date: "2026-08-24",
    startTime: "08:00",
    endTime: "12:00",
    dateStart: "2026-08-24",
    dateEnd: "2026-08-28",
    slotStartTime: "08:00",
    slotEndTime: "12:00",
    location: "Ruang Sidang FIF",
    timezone: "Asia/Jakarta",
    createdBy: lecturer,
    participants: [
      {
        id: lecturer02.id,
        name: lecturer02.name,
        email: lecturer02.email,
        response: "accepted",
        respondedAt: "2026-08-15T09:10:00+07:00",
      },
      {
        id: lecturer03.id,
        name: lecturer03.name,
        email: lecturer03.email,
        response: "accepted",
        respondedAt: "2026-08-15T09:12:00+07:00",
      },
      {
        id: lecturer04.id,
        name: lecturer04.name,
        email: lecturer04.email,
        response: "accepted",
        respondedAt: "2026-08-15T09:14:00+07:00",
      },
    ],
    status: "open",
    createdAt: "2026-08-15T09:00:00+07:00",
    updatedAt: "2026-08-15T09:14:00+07:00",
  },
];

function eventStore(): AcademicEvent[] {
  const events = readStorage<AcademicEvent[]>(EVENTS_STORAGE_KEY, seededEvents);
  let migrated = false;
  const brandedEvents = events.map((event) => {
    if (
      event.id === "event-001" &&
      event.title === "Sinkronisasi Proyek SIJADWAL"
    ) {
      migrated = true;
      return { ...event, title: "Sinkronisasi Proyek SiTa" };
    }
    return event;
  });
  if (migrated) writeStorage(EVENTS_STORAGE_KEY, brandedEvents);
  return brandedEvents;
}

function persist(events: AcademicEvent[]): AcademicEvent[] {
  writeStorage(EVENTS_STORAGE_KEY, events);
  return events;
}

function newId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export const eventsService = {
  async listAll(): Promise<AcademicEvent[]> {
    if (!isMockApi) return apiRequest<AcademicEvent[]>("/meetings");
    await mockDelay();
    return eventStore();
  },

  async listForUser(user: User): Promise<AcademicEvent[]> {
    if (!isMockApi) return apiRequest<AcademicEvent[]>("/meetings");
    await mockDelay();
    return eventStore().filter(
      (event) =>
        event.createdBy.id === user.id ||
        event.participants.some((item) => item.email === user.email),
    );
  },

  async get(id: string): Promise<AcademicEvent> {
    if (!isMockApi) return apiRequest<AcademicEvent>(`/meetings/${id}`);
    await mockDelay(60);
    const event = eventStore().find((item) => item.id === id);
    if (!event) throw new Error("Event tidak ditemukan.");
    return event;
  },

  async create(input: EventCreateInput, createdBy: User): Promise<AcademicEvent> {
    if (!isMockApi) {
      return apiRequest<AcademicEvent>("/meetings", {
        method: "POST",
        body: JSON.stringify({
          title: input.title,
          agenda: input.agenda,
          dateStart: input.dateStart,
          dateEnd: input.dateEnd,
          slotStartTime: input.slotStartTime,
          slotEndTime: input.slotEndTime,
          timezone: input.timezone,
          location: input.location,
          participantEmails: input.participants.map((item) => item.email),
        }),
      });
    }
    await mockDelay(160);
    const now = new Date().toISOString();
    const participants: EventParticipant[] = input.participants.map(
      (item) => ({ ...item, id: newId("participant"), response: "pending" }),
    );
    const event: AcademicEvent = {
      id: newId("event"),
      ...input,
      date: input.dateStart,
      startTime: input.slotStartTime,
      endTime: input.slotEndTime,
      participants,
      createdBy,
      status: "open",
      createdAt: now,
      updatedAt: now,
    };
    persist([event, ...eventStore()]);
    return event;
  },

  async adminCreate(input: AdminEventInput): Promise<AcademicEvent> {
    if (!isMockApi) {
      return apiRequest<AcademicEvent>("/admin/meetings", {
        method: "POST",
        body: JSON.stringify({
          ...input,
          participantEmails: input.participants.map((item) => item.email),
          participants: undefined,
        }),
      });
    }
    const creator = readMockManagedUsers().find(
      (user) => user.id === input.creatorId && user.role === "lecturer" && user.status === "active",
    );
    if (!creator) throw new Error("Pembuat event harus akun dosen aktif.");
    const eventInput: EventCreateInput = input;
    return this.create(eventInput, creator);
  },

  async adminUpdate(eventId: string, input: AdminEventInput): Promise<AcademicEvent> {
    if (!isMockApi) {
      return apiRequest<AcademicEvent>(`/admin/meetings/${encodeURIComponent(eventId)}`, {
        method: "PUT",
        body: JSON.stringify({
          ...input,
          participantEmails: input.participants.map((item) => item.email),
          participants: undefined,
        }),
      });
    }
    await mockDelay(120);
    const creator = readMockManagedUsers().find(
      (user) => user.id === input.creatorId && user.role === "lecturer" && user.status === "active",
    );
    if (!creator) throw new Error("Pembuat event harus akun dosen aktif.");
    const directory = readMockManagedUsers();
    let updated: AcademicEvent | undefined;
    const events = eventStore().map((event) => {
      if (event.id !== eventId) return event;
      if (event.status !== "open") throw new Error("Hanya event terbuka yang dapat diedit.");
      const now = new Date().toISOString();
      updated = {
        ...event,
        ...input,
        date: input.dateStart,
        startTime: input.slotStartTime,
        endTime: input.slotEndTime,
        createdBy: creator,
        participants: input.participants.map((participant) => {
          const account = directory.find((user) => user.email === participant.email);
          return {
            id: account?.id ?? newId("participant"),
            name: participant.name,
            email: participant.email,
            response: "pending",
          };
        }),
        updatedAt: now,
      };
      return updated;
    });
    if (!updated) throw new Error("Event tidak ditemukan.");
    persist(events);
    return updated;
  },

  async adminCancel(eventId: string): Promise<AcademicEvent> {
    if (!isMockApi) {
      await apiRequest<void>(`/admin/meetings/${encodeURIComponent(eventId)}`, {
        method: "DELETE",
      });
      return this.get(eventId);
    }
    await mockDelay(100);
    let updated: AcademicEvent | undefined;
    const events = eventStore().map((event) => {
      if (event.id !== eventId) return event;
      if (event.status === "cancelled") throw new Error("Event sudah dibatalkan.");
      const now = new Date().toISOString();
      updated = { ...event, status: "cancelled", cancelledAt: now, updatedAt: now };
      return updated;
    });
    if (!updated) throw new Error("Event tidak ditemukan.");
    persist(events);
    return updated;
  },

  async respond(
    eventId: string,
    participantEmail: string,
    response: Exclude<ParticipantResponse, "pending">,
  ): Promise<AcademicEvent> {
    if (!isMockApi) {
      return apiRequest<AcademicEvent>(`/meetings/${eventId}/responses/me`, {
        method: "POST",
        body: JSON.stringify({ response }),
      });
    }
    await mockDelay(120);
    let updated: AcademicEvent | undefined;
    const events = eventStore().map((event) => {
      if (event.id !== eventId) return event;
      const respondedAt = new Date().toISOString();
      const participants = event.participants.map((participant) =>
        participant.email === participantEmail
          ? { ...participant, response, respondedAt }
          : participant,
      );
      updated = {
        ...event,
        participants,
        status: event.status,
        updatedAt: respondedAt,
      };
      return updated;
    });
    if (!updated) throw new Error("Event tidak ditemukan.");
    persist(events);
    return updated;
  },

  async simulateParticipantAccept(
    eventId: string,
    participantId: string,
  ): Promise<AcademicEvent> {
    if (!isMockApi) {
      throw new Error("Simulasi respons hanya tersedia pada mode demo browser.");
    }
    const event = await this.get(eventId);
    const participant = event.participants.find((item) => item.id === participantId);
    if (!participant) throw new Error("Peserta tidak ditemukan.");
    return this.respond(eventId, participant.email, "accepted");
  },

  async finalize(
    eventId: string,
    slots: string[],
  ): Promise<AcademicEvent> {
    if (!isMockApi) {
      await apiRequest<void>(`/meetings/${eventId}/finalize`, {
        method: "POST",
        body: JSON.stringify({ slots }),
      });
      return this.get(eventId);
    }
    await mockDelay(140);
    let updated: AcademicEvent | undefined;
    const events = eventStore().map((item) => {
      if (item.id !== eventId) return item;
      const parsed = slots.map((key) => {
        const [slotDate, slotTime] = key.split("_");
        return { slotDate, slotTime };
      });
      parsed.sort((a, b) => a.slotTime.localeCompare(b.slotTime));
      const startTime = parsed[0].slotTime;
      const endMinutes = timeToMinutes(parsed[parsed.length - 1].slotTime) + 30;
      const now = new Date().toISOString();
      updated = {
        ...item,
        status: "fixed",
        fixedAt: now,
        date: parsed[0].slotDate,
        startTime,
        endTime: `${String(Math.floor(endMinutes / 60)).padStart(2, "0")}:${String(endMinutes % 60).padStart(2, "0")}`,
        updatedAt: now,
      };
      return updated;
    });
    if (!updated) throw new Error("Event tidak ditemukan.");
    persist(events);
    return updated;
  },
};

interface SlotMark {
  userId: string;
  slotDate: string;
  slotTime: string;
  source: "manual" | "calendar";
}

function slotKey(date: string, time: string): string {
  return `${date}_${time}`;
}

function gridTimes(slotStartTime: string, slotEndTime: string): string[] {
  const start = timeToMinutes(slotStartTime);
  const end = timeToMinutes(slotEndTime);
  const times: string[] = [];
  for (let cursor = start; cursor < end; cursor += 30) {
    times.push(`${String(Math.floor(cursor / 60)).padStart(2, "0")}:${String(cursor % 60).padStart(2, "0")}`);
  }
  return times;
}

function gridDates(dateStart: string, dateEnd: string): string[] {
  const dates: string[] = [];
  const cursor = new Date(`${dateStart}T12:00:00`);
  const end = new Date(`${dateEnd}T12:00:00`);
  for (; cursor <= end; cursor.setDate(cursor.getDate() + 1)) {
    const year = cursor.getFullYear();
    const month = String(cursor.getMonth() + 1).padStart(2, "0");
    const day = String(cursor.getDate()).padStart(2, "0");
    dates.push(`${year}-${month}-${day}`);
  }
  return dates;
}

function timeToMinutes(value: string): number {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
}

const seededSlots: Record<string, SlotMark[]> = {
  "event-004": [
    { userId: "demo-lecturer", slotDate: "2026-08-24", slotTime: "08:00", source: "manual" },
    { userId: "demo-lecturer", slotDate: "2026-08-24", slotTime: "08:30", source: "manual" },
    { userId: "demo-lecturer", slotDate: "2026-08-24", slotTime: "09:00", source: "manual" },
    { userId: "demo-lecturer", slotDate: "2026-08-25", slotTime: "10:00", source: "manual" },
    { userId: "demo-lecturer", slotDate: "2026-08-25", slotTime: "10:30", source: "manual" },
    { userId: "demo-lecturer", slotDate: "2026-08-25", slotTime: "11:00", source: "manual" },
    { userId: "lecturer-02", slotDate: "2026-08-24", slotTime: "08:00", source: "manual" },
    { userId: "lecturer-02", slotDate: "2026-08-24", slotTime: "08:30", source: "manual" },
    { userId: "lecturer-02", slotDate: "2026-08-24", slotTime: "09:30", source: "manual" },
    { userId: "lecturer-02", slotDate: "2026-08-25", slotTime: "08:00", source: "manual" },
    { userId: "lecturer-03", slotDate: "2026-08-24", slotTime: "08:00", source: "manual" },
    { userId: "lecturer-03", slotDate: "2026-08-24", slotTime: "10:00", source: "manual" },
    { userId: "lecturer-03", slotDate: "2026-08-25", slotTime: "11:00", source: "manual" },
  ],
};

function slotStore(): Record<string, SlotMark[]> {
  const stored = readStorage<Record<string, SlotMark[]>>(SLOTS_STORAGE_KEY, seededSlots);
  return { ...seededSlots, ...stored };
}

function isPollEvent(event: AcademicEvent): boolean {
  return Boolean(event.dateStart && event.dateEnd && event.slotStartTime && event.slotEndTime);
}

function voterFromEvent(event: AcademicEvent): EventSlotVoter[] {
  const createdBy = { userId: event.createdBy.id, name: event.createdBy.name };
  const participants = event.participants.map((participant) => ({
    userId: participant.id,
    name: participant.name,
  }));
  const marksByUser = new Map<string, SlotMark[]>();
  const allMarks = slotStore()[event.id] ?? [];
  for (const mark of allMarks) {
    const current = marksByUser.get(mark.userId) ?? [];
    current.push(mark);
    marksByUser.set(mark.userId, current);
  }
  return [...[createdBy, ...participants].map((voter) => {
    const marks = marksByUser.get(voter.userId) ?? [];
    return {
      ...voter,
      marks: marks.map((mark) => slotKey(mark.slotDate, mark.slotTime)),
      sources: marks.map((mark) => mark.source),
    };
  })];
}

export const meetingSlotsService = {
  async getGrid(eventId: string, user?: User): Promise<EventSlotGrid> {
    if (!isMockApi) return apiRequest<EventSlotGrid>(`/meetings/${eventId}/slots`);
    await mockDelay(80);
    const event = eventStore().find((item) => item.id === eventId);
    if (!event) throw new Error("Event tidak ditemukan.");
    if (!isPollEvent(event)) throw new Error("Event ini tidak menggunakan polling ketersediaan.");
    const voters = voterFromEvent(event);
    const times = gridTimes(event.slotStartTime!, event.slotEndTime!);
    const dates = gridDates(event.dateStart!, event.dateEnd!);
    const counts: EventSlotGrid["counts"] = {};
    for (const date of dates) {
      for (const time of times) {
        const key = slotKey(date, time);
        const available = voters.filter((voter) => voter.marks.includes(key)).length;
        counts[key] = { available, of: voters.length };
      }
    }
    const viewerId = user?.id ?? event.createdBy.id;
    const connection = await calendarService.getStatus(viewerId);
    return {
      dateStart: event.dateStart!,
      dateEnd: event.dateEnd!,
      slotStartTime: event.slotStartTime!,
      slotEndTime: event.slotEndTime!,
      stepMinutes: 30,
      timezone: event.timezone,
      participants: voters,
      counts,
      importable: {
        connected: connection.status === "connected",
        provider: connection.provider,
      },
    };
  },

  async putMarks(eventId: string, user: User, marks: string[]): Promise<EventSlotGrid> {
    if (!isMockApi) {
      await apiRequest<void>(`/meetings/${eventId}/slots/me`, {
        method: "PUT",
        body: JSON.stringify({ marks }),
      });
      return this.getGrid(eventId);
    }
    await mockDelay(100);
    const store = slotStore();
    const others = (store[eventId] ?? []).filter((mark) => mark.userId !== user.id);
    const values = (store[eventId] ?? []).filter((mark) => mark.userId === user.id);
    const kept = new Set(values.filter((mark) => marks.includes(slotKey(mark.slotDate, mark.slotTime))).map((mark) => mark.slotDate + mark.slotTime));
    const next: SlotMark[] = [...others];
    for (const key of marks) {
      const [slotDate, slotTime] = key.split("_");
      if (!kept.has(slotDate + slotTime)) next.push({ userId: user.id, slotDate, slotTime, source: "manual" });
    }
    store[eventId] = next;
    writeStorage(SLOTS_STORAGE_KEY, store);
    return this.getGrid(eventId);
  },

  async importCalendar(eventId: string, user: User): Promise<EventSlotGrid> {
    if (!isMockApi) {
      await apiRequest<void>(`/meetings/${eventId}/slots/import-calendar`, {
        method: "POST",
      });
      return this.getGrid(eventId);
    }
    await mockDelay(140);
    const event = eventStore().find((item) => item.id === eventId);
    if (!event) throw new Error("Event tidak ditemukan.");
    const connection = await calendarService.getStatus(user.id);
    if (connection.status !== "connected" || !connection.provider) {
      throw new Error("Hubungkan kalender Anda terlebih dahulu untuk mengimpor ketersediaan.");
    }
    const from = `${event.dateStart}T${event.slotStartTime}:00`;
    const to = `${event.dateEnd}T${event.slotEndTime}:00`;
    const result = await calendarService.freeBusy(user.id, from, to);
    const busySets = new Set<string>();
    for (const interval of result.busy) {
      const start = new Date(interval.start);
      const end = new Date(interval.end);
      for (const date of gridDates(event.dateStart!, event.dateEnd!)) {
        for (const time of gridTimes(event.slotStartTime!, event.slotEndTime!)) {
          const slotStart = new Date(`${date}T${time}:00`);
          if (slotStart >= start && slotStart < end) busySets.add(slotKey(date, time));
        }
      }
    }
    const store = slotStore();
    const others = (store[eventId] ?? []).filter((mark) => mark.userId !== user.id);
    const next: SlotMark[] = [...others];
    for (const date of gridDates(event.dateStart!, event.dateEnd!)) {
      for (const time of gridTimes(event.slotStartTime!, event.slotEndTime!)) {
        const key = slotKey(date, time);
        if (!busySets.has(key)) {
          next.push({ userId: user.id, slotDate: date, slotTime: time, source: "calendar" });
        }
      }
    }
    store[eventId] = next;
    writeStorage(SLOTS_STORAGE_KEY, store);
    return this.getGrid(eventId);
  },
};
