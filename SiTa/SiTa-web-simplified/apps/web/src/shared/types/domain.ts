export type UserRole = "lecturer" | "admin";

export type Permission =
  | "event:create"
  | "event:read-own"
  | "event:create-all"
  | "event:update-all"
  | "event:delete-all"
  | "invitation:respond-own"
  | "availability:manage-own"
  | "availability:read-all"
  | "user:read"
  | "user:create"
  | "user:update"
  | "user:delete"
  | "event:read-all"
  | "integration:read"
  | "integration:manage";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  faculty?: string;
  studyProgram?: string;
  avatarUrl?: string;
  googleEmail?: string;
}

export type UserStatus = "active" | "inactive";

export interface ManagedUser extends User {
  status: UserStatus;
  lecturerCode?: string;
  telegramLinked?: boolean;
  lastActiveAt?: string;
  createdAt?: string;
  updatedAt?: string;
}

export interface ManagedUserInput {
  name: string;
  email: string;
  lecturerCode: string;
  faculty: string;
  studyProgram: string;
}

export interface LecturerDirectoryEntry {
  code: string;
  name: string;
  active: boolean;
  syncedAt: string;
  account?: { id: string; email: string; active: boolean } | null;
}

export interface DirectorySyncStatus {
  status: "not_synced" | "synced";
  schemaVersion?: number;
  snapshotId?: string;
  recordCount: number;
  syncedAt?: string;
}

export interface AdminDirectory {
  sync: DirectorySyncStatus;
  lecturers: LecturerDirectoryEntry[];
}

export interface AuditLogEntry {
  id: string;
  action: string;
  targetType: string;
  targetId?: string;
  metadata: Record<string, unknown>;
  createdAt: string;
  actor: Pick<User, "id" | "name" | "email"> | null;
}

export type ParticipantResponse = "pending" | "accepted" | "declined";
export type AcademicEventStatus = "open" | "fixed" | "cancelled";

export interface EventParticipant {
  id: string;
  name: string;
  email: string;
  response: ParticipantResponse;
  respondedAt?: string;
}

export interface AcademicEvent {
  id: string;
  title: string;
  agenda: string;
  date: string;
  startTime: string;
  endTime: string;
  location: string;
  timezone: string;
  dateStart?: string;
  dateEnd?: string;
  slotStartTime?: string;
  slotEndTime?: string;
  createdBy: User;
  participants: EventParticipant[];
  status: AcademicEventStatus;
  createdAt: string;
  updatedAt: string;
  fixedAt?: string;
  cancelledAt?: string;
}

export interface EventCreateInput {
  title: string;
  agenda: string;
  dateStart: string;
  dateEnd: string;
  slotStartTime: string;
  slotEndTime: string;
  timezone: string;
  location: string;
  participants: Array<Pick<EventParticipant, "name" | "email">>;
}

export interface AdminEventInput extends EventCreateInput {
  creatorId: string;
}

export interface EventSlotVoter {
  userId: string;
  name: string;
  lecturerCode?: string;
  marks: string[];
  sources: string[];
}

export interface EventSlotGrid {
  dateStart: string;
  dateEnd: string;
  slotStartTime: string;
  slotEndTime: string;
  stepMinutes: number;
  timezone: string;
  participants: EventSlotVoter[];
  counts: Record<string, { available: number; of: number }>;
  importable?: { connected: boolean; provider: CalendarProvider | null };
}

export interface CalendarPreview {
  title: string;
  description: string;
  date: string;
  startTime: string;
  endTime: string;
  location: string;
  participantNames: string[];
}

export type CalendarProvider = "google" | "microsoft";

export type CalendarConnectionStatus =
  | "not_connected"
  | "connected"
  | "expired"
  | "error";

export interface CalendarConnection {
  lecturerId: string;
  provider: CalendarProvider | null;
  status: CalendarConnectionStatus;
  connectedAt?: string;
  lastSyncedAt?: string;
  externalEmail?: string;
}

export interface CalendarBusyInterval {
  start: string;
  end: string;
}

export interface CalendarFreeBusyResult {
  lecturerId: string;
  from: string;
  to: string;
  busy: CalendarBusyInterval[];
}

export interface CalendarEventDetail {
  id: string;
  title: string;
  description: string;
  location: string;
  start: string;
  end: string;
  allDay: boolean;
  htmlLink?: string;
}

export interface CalendarEventsResult {
  lecturerId: string;
  from: string;
  to: string;
  timezone: "Asia/Jakarta";
  events: CalendarEventDetail[];
}

export interface LecturerAvailability {
  lecturerId: string;
  lecturerName: string;
  lecturerEmail: string;
  lecturerCode: string;
  recurringAvailableSlots: string[];
  slotOverrides: Record<string, boolean>;
  updatedAt: string;
}

export interface ApiErrorInfo {
  code: string;
  message: string;
  detail: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorInfo;
}

export interface TelegramLinkPreview {
  tokenStatus: "valid" | "invalid" | "expired" | "used" | "conflict";
  telegramUsername?: string;
  linkedLecturerName?: string;
  linkedLecturerCode?: string;
  message?: string;
}

export interface TelegramAccountStatus {
  status: "not_linked" | "linked" | "revoked" | "error";
  telegramUsername?: string;
  linkedAt?: string;
}
