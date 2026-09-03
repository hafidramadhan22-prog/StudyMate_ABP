import type {
  AcademicEventStatus,
  ParticipantResponse,
  UserRole,
} from "../types/domain";

export const PRODUCT = {
  name: "SiTa",
  fullName: "Platform Tracking dan Penjadwalan Meeting Dosen",
  audience: "Dosen Fakultas Informatika Telkom University",
  purpose:
    "Mencatat availability, menjadwalkan meeting, mengundang dosen, dan memantau respons melalui website maupun satu bot Telegram.",
  channels: ["web", "telegram"] as const,
} as const;

export const APP_NAME = PRODUCT.name;
export const DEFAULT_TIMEZONE = "Asia/Jakarta" as const;

export const MEETING_TIMEZONES: readonly string[] = [
  "Asia/Jakarta",
  "Asia/Makassar",
  "Asia/Jayapura",
  "Asia/Dili",
  "Asia/Pontianak",
  "Asia/Palembang",
  "Asia/Bangkok",
  "Asia/Singapore",
  "Asia/Tokyo",
  "Asia/Seoul",
  "Asia/Shanghai",
  "Asia/Kolkata",
  "Europe/London",
  "Europe/Paris",
  "America/New_York",
  "America/Los_Angeles",
  "UTC",
] as const;

export const roleLabels: Record<UserRole, string> = {
  lecturer: "Dosen",
  admin: "Admin",
};

export const eventStatusLabels: Record<AcademicEventStatus, string> = {
  open: "Terbuka",
  fixed: "Terkunci",
  cancelled: "Dibatalkan",
};

export const participantResponseLabels: Record<ParticipantResponse, string> = {
  pending: "Belum merespons",
  accepted: "Diterima",
  declined: "Tidak bisa hadir",
};

function enabled(value: string | undefined): boolean {
  return value?.toLowerCase() === "true";
}

export const isMockApi =
  import.meta.env.MODE === "test" || enabled(import.meta.env.VITE_USE_MOCK_API);

export const apiBaseUrl =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const telegramBotUsername =
  import.meta.env.VITE_TELEGRAM_BOT_USERNAME ?? "sijadwal_ai_bot";

export const telegramBotUrl = `https://t.me/${telegramBotUsername}?start=link`;

export const authPaths = {
  google: import.meta.env.VITE_AUTH_GOOGLE_PATH ?? "",
  microsoft: import.meta.env.VITE_AUTH_MICROSOFT_PATH ?? "",
  magicLink: import.meta.env.VITE_AUTH_MAGIC_LINK_PATH ?? "",
  logout: import.meta.env.VITE_AUTH_LOGOUT_PATH ?? "/auth/logout",
} as const;

export const googleLinkPaths = {
  status: import.meta.env.VITE_AUTH_GOOGLE_LINK_STATUS_PATH ?? "/auth/google/link-status",
  start: import.meta.env.VITE_AUTH_GOOGLE_LINK_START_PATH ?? "/auth/link/start",
  sendOtp: import.meta.env.VITE_AUTH_GOOGLE_LINK_SEND_OTP_PATH ?? "/auth/link/send-otp",
  verify: import.meta.env.VITE_AUTH_GOOGLE_LINK_VERIFY_PATH ?? "/auth/link/verify",
} as const;

export const telegramLinkPaths = {
  inspect: import.meta.env.VITE_TELEGRAM_LINK_INSPECT_PATH ?? "/integrations/telegram/link/inspect",
  confirm: import.meta.env.VITE_TELEGRAM_LINK_CONFIRM_PATH ?? "/integrations/telegram/link/confirm",
  status: import.meta.env.VITE_TELEGRAM_LINK_STATUS_PATH ?? "/integrations/telegram/status",
  revoke: import.meta.env.VITE_TELEGRAM_LINK_REVOKE_PATH ?? "/integrations/telegram/revoke",
} as const;

// Masuk (atau menaut) lewat SiTa Bot Telegram: web membuat challenge, bot sistem
// sidang yang membuktikan identitas. Lihat apps/api/app/login_web.py.
export const sitaLoginPaths = {
  challenge: import.meta.env.VITE_AUTH_SITA_CHALLENGE_PATH ?? "/auth/sita/challenges",
  status: import.meta.env.VITE_AUTH_SITA_STATUS_PATH ?? "/auth/sita/challenges/status",
  complete: import.meta.env.VITE_AUTH_SITA_COMPLETE_PATH ?? "/auth/sita/challenges/complete",
} as const;

export const calendarPaths = {
  status: import.meta.env.VITE_CALENDAR_STATUS_PATH ?? "/integrations/calendar/status",
  authorizeGoogle:
    import.meta.env.VITE_CALENDAR_GOOGLE_AUTHORIZE_PATH ??
    "/integrations/calendar/google/authorize",
  authorizeMicrosoft:
    import.meta.env.VITE_CALENDAR_MICROSOFT_AUTHORIZE_PATH ??
    "/integrations/calendar/microsoft/authorize",
  freeBusy:
    import.meta.env.VITE_CALENDAR_FREE_BUSY_PATH ??
    "/integrations/calendar/free-busy",
  events:
    import.meta.env.VITE_CALENDAR_EVENTS_PATH ??
    "/integrations/calendar/events",
  revoke: import.meta.env.VITE_CALENDAR_REVOKE_PATH ?? "/integrations/calendar",
} as const;
