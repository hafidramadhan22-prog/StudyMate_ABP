import { apiRequest, mockDelay } from "../../../shared/api/client";
import { isMockApi, telegramLinkPaths } from "../../../shared/config/product";
import type {
  TelegramAccountStatus,
  TelegramLinkPreview,
} from "../../../shared/types/domain";

const MOCK_TELEGRAM_KEY = "sijadwal.mock-telegram-link";

function requirePath(path: string, label: string): string {
  if (!path) {
    throw new Error(
      `${label} belum dikonfigurasi. Isi path integrasi Telegram pada apps/web/.env.`,
    );
  }
  return path;
}

function mockPreview(token: string): TelegramLinkPreview {
  if (!token) return { tokenStatus: "invalid", message: "Tautan tidak lengkap." };
  if (token.includes("expired")) {
    return { tokenStatus: "expired", message: "Tautan sudah kedaluwarsa." };
  }
  if (token.includes("used")) {
    return { tokenStatus: "used", message: "Tautan sudah pernah digunakan." };
  }
  if (token.includes("conflict")) {
    return {
      tokenStatus: "conflict",
      telegramUsername: "dosen_demo",
      message: "Akun Telegram sudah tertaut ke akun dosen lain.",
    };
  }
  if (!token.startsWith("demo-link-")) {
    return { tokenStatus: "invalid", message: "Tautan tidak valid." };
  }
  return { tokenStatus: "valid", telegramUsername: "dosen_demo" };
}

export const telegramService = {
  async inspect(token: string): Promise<TelegramLinkPreview> {
    if (isMockApi) {
      await mockDelay();
      return mockPreview(token);
    }
    const path = requirePath(telegramLinkPaths.inspect, "Pemeriksaan tautan");
    return apiRequest<TelegramLinkPreview>(
      `${path}?token=${encodeURIComponent(token)}`,
    );
  },

  async confirm(token: string): Promise<TelegramAccountStatus> {
    if (isMockApi) {
      await mockDelay();
      const preview = mockPreview(token);
      if (preview.tokenStatus !== "valid") {
        throw new Error(preview.message ?? "Tautan tidak dapat digunakan.");
      }
      const status: TelegramAccountStatus = {
        status: "linked",
        telegramUsername: preview.telegramUsername,
        linkedAt: new Date().toISOString(),
      };
      window.localStorage.setItem(MOCK_TELEGRAM_KEY, JSON.stringify(status));
      return status;
    }
    const path = requirePath(telegramLinkPaths.confirm, "Konfirmasi tautan");
    return apiRequest<TelegramAccountStatus>(path, {
      method: "POST",
      body: JSON.stringify({ token, confirmed: true }),
    });
  },

  async getStatus(): Promise<TelegramAccountStatus> {
    if (isMockApi) {
      await mockDelay(40);
      const stored = window.localStorage.getItem(MOCK_TELEGRAM_KEY);
      if (!stored) return { status: "not_linked" };
      try {
        return JSON.parse(stored) as TelegramAccountStatus;
      } catch {
        window.localStorage.removeItem(MOCK_TELEGRAM_KEY);
        return { status: "not_linked" };
      }
    }
    const path = requirePath(telegramLinkPaths.status, "Status Telegram");
    return apiRequest<TelegramAccountStatus>(path);
  },

  async revoke(): Promise<TelegramAccountStatus> {
    if (isMockApi) {
      await mockDelay();
      window.localStorage.removeItem(MOCK_TELEGRAM_KEY);
      return { status: "revoked" };
    }
    const path = requirePath(telegramLinkPaths.revoke, "Pencabutan tautan");
    return apiRequest<TelegramAccountStatus>(path, { method: "POST" });
  },
};
