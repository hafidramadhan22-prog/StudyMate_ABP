import { mockAccounts } from "../../mocks/fixtures";
import { readMockManagedUsers } from "../admin/admin.service";
import { apiRequest, apiUrl, mockDelay, ServiceError } from "../../shared/api/client";
import { authPaths, googleLinkPaths, isMockApi, sitaLoginPaths } from "../../shared/config/product";
import type { User, UserRole } from "../../shared/types/domain";

export const MOCK_SESSION_KEY = "sijadwal.mock-session";

export interface SitaLoginChallenge {
  browserToken: string;
  botUrl: string;
  botUsername: string;
  expiresIn: number;
}

export type SitaLoginState = "pending" | "verified" | "consumed" | "expired";

export interface SitaLoginPoll {
  status: SitaLoginState;
  name?: string;
}

function isDemoUser(value: unknown): value is User {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<User>;
  return (
    typeof candidate.id === "string" &&
    typeof candidate.name === "string" &&
    typeof candidate.email === "string" &&
    (candidate.role === "lecturer" || candidate.role === "admin")
  );
}

function requireConfiguredPath(path: string, label: string): string {
  if (!path) {
    throw new Error(
      `${label} belum dikonfigurasi. Isi path integrasi pada apps/web/.env.`,
    );
  }
  return path;
}

function safeReturnTo(returnTo?: string): string {
  return returnTo?.startsWith("/") && !returnTo.startsWith("//")
    ? returnTo
    : "/";
}

export const authService = {
  async getCurrentUser(): Promise<User | null> {
    if (!isMockApi) {
      try {
        return await apiRequest<User>("/me", { timeoutMs: 4_000 });
      } catch (caught) {
        if (caught instanceof ServiceError && caught.status === 401) return null;
        throw caught;
      }
    }
    await mockDelay(40);
    const raw = window.localStorage.getItem(MOCK_SESSION_KEY);
    if (!raw) return null;
    try {
      const stored = JSON.parse(raw) as unknown;
      if (isDemoUser(stored)) return stored;
      window.localStorage.removeItem(MOCK_SESSION_KEY);
      return null;
    } catch {
      window.localStorage.removeItem(MOCK_SESSION_KEY);
      return null;
    }
  },

  startOAuth(provider: "google" | "microsoft", returnTo?: string): void {
    const path = requireConfiguredPath(
      authPaths[provider],
      `OAuth ${provider === "google" ? "Google" : "Microsoft"}`,
    );
    const target = new URL(apiUrl(path));
    target.searchParams.set("return_to", safeReturnTo(returnTo));
    window.location.assign(target.toString());
  },

  startGoogleLogin(returnTo?: string): void {
    this.startOAuth("google", returnTo);
  },

  async linkStart(input: {
    googleSub: string;
    googleEmail: string;
    dosenCode: string;
  }): Promise<{ name: string; maskedEmail: string }> {
    if (isMockApi) {
      await mockDelay();
      const lecturer = readMockManagedUsers().find(
        (account) => account.role === "lecturer" && account.lecturerCode === input.dosenCode.toUpperCase(),
      );
      if (!lecturer) {
        throw new Error("Kode dosen tidak dikenal.");
      }
      return { name: lecturer.name, maskedEmail: "dose…@telkomuniversity.ac.id" };
    }
    const path = requireConfiguredPath(googleLinkPaths.start, "Penghubungan Google");
    return apiRequest<{ name: string; maskedEmail: string }>(path, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async linkSendOtp(input: {
    googleSub: string;
    googleEmail: string;
    dosenCode: string;
  }): Promise<{ maskedEmail: string; expiresIn: number }> {
    if (isMockApi) {
      await mockDelay();
      return { maskedEmail: "dose…@telkomuniversity.ac.id", expiresIn: 300 };
    }
    const path = requireConfiguredPath(googleLinkPaths.sendOtp, "Penghubungan Google");
    return apiRequest<{ maskedEmail: string; expiresIn: number }>(path, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async linkVerify(input: { googleSub: string; otp: string }): Promise<User> {
    if (isMockApi) {
      await mockDelay();
      const user = mockAccounts.find((account) => account.role === "lecturer");
      if (!user) throw new Error("Akun demo tidak tersedia.");
      window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
      return user;
    }
    const path = requireConfiguredPath(googleLinkPaths.verify, "Penghubungan Google");
    return apiRequest<User>(path, { method: "POST", body: JSON.stringify(input) });
  },

  async adminLogin(email: string, password: string): Promise<User> {
    if (isMockApi) {
      await mockDelay();
      const user = mockAccounts.find((account) => account.role === "admin");
      if (!user) throw new Error("Akun demo tidak tersedia.");
      window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
      return user;
    }
    return apiRequest<User>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  async getGoogleLinkStatus(googleSub: string): Promise<{
    status: "none" | "pending" | "linked";
    googleEmail?: string;
    dosenEmail?: string;
  }> {
    if (isMockApi) {
      await mockDelay();
      return { status: "none" };
    }
    const path = requireConfiguredPath(googleLinkPaths.status, "Status penghubungan Google");
    return apiRequest<{ status: "none" | "pending" | "linked"; googleEmail?: string; dosenEmail?: string }>(
      `${path}?googleSub=${encodeURIComponent(googleSub)}`,
      { timeoutMs: 4_000 },
    );
  },

  async requestMagicLink(email: string, returnTo?: string): Promise<void> {
    if (isMockApi) {
      await mockDelay();
      return;
    }
    const path = requireConfiguredPath(authPaths.magicLink, "Magic link");
    await apiRequest<void>(path, {
      method: "POST",
      body: JSON.stringify({ email, return_to: safeReturnTo(returnTo) }),
    });
  },

  async signInAs(role: UserRole): Promise<User> {
    if (!isMockApi) {
      return apiRequest<User>("/auth/dev-login", {
        method: "POST",
        body: JSON.stringify({
          email:
            role === "admin"
              ? "admin.demo@telkomuniversity.ac.id"
              : "dosen.demo@telkomuniversity.ac.id",
        }),
      });
    }
    await mockDelay();
    const user = mockAccounts.find((account) => account.role === role);
    if (!user) throw new Error("Akun demo tidak tersedia.");
    window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
    return user;
  },

  async signInWithEmail(email: string): Promise<User> {
    if (!isMockApi) {
      return apiRequest<User>("/auth/dev-login", {
        method: "POST",
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
    }
    await mockDelay();
    const normalizedEmail = email.trim().toLowerCase();
    const user = readMockManagedUsers().find(
      (account) =>
        account.status === "active" &&
        account.email.toLowerCase() === normalizedEmail,
    );
    if (!user) {
      throw new Error(
        "Email belum terdaftar. Pada production, akun dibuat dan diverifikasi oleh Admin SiTa.",
      );
    }
    window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
    return user;
  },

  async signOut(): Promise<void> {
    if (isMockApi) {
      await mockDelay(20);
      window.localStorage.removeItem(MOCK_SESSION_KEY);
      return;
    }
    const path = requireConfiguredPath(authPaths.logout, "Logout");
    await apiRequest<void>(path, { method: "POST" });
  },

  // ---- Masuk / menaut lewat SiTa Bot Telegram -------------------------------
  // Web membuat challenge; identitasnya dibuktikan bot sistem sidang
  // (apps/api/app/login_web.py) lalu dilaporkan balik ke /auth/sita/*.
  async startSitaLogin(): Promise<SitaLoginChallenge> {
    if (isMockApi) {
      await mockDelay();
      return {
        browserToken: "demo-sita-browser-token",
        botUrl: `https://t.me/sijadwal_ai_bot?start=web_demo-sita-challenge`,
        botUsername: "sijadwal_ai_bot",
        expiresIn: 300,
      };
    }
    const path = requireConfiguredPath(sitaLoginPaths.challenge, "Masuk lewat SiTa Bot");
    return apiRequest<SitaLoginChallenge>(path, { method: "POST" });
  },

  async pollSitaLogin(browserToken: string): Promise<SitaLoginPoll> {
    if (isMockApi) {
      await mockDelay();
      if (browserToken.includes("pending")) return { status: "pending" };
      return { status: "verified", name: mockAccounts.find((a) => a.role === "lecturer")?.name };
    }
    const path = requireConfiguredPath(sitaLoginPaths.status, "Status masuk SiTa Bot");
    return apiRequest<SitaLoginPoll>(
      `${path}?browserToken=${encodeURIComponent(browserToken)}`,
    );
  },

  async completeSitaLogin(browserToken: string): Promise<User> {
    if (isMockApi) {
      await mockDelay();
      const user = mockAccounts.find((account) => account.role === "lecturer");
      if (!user) throw new Error("Akun demo tidak tersedia.");
      window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
      return user;
    }
    const path = requireConfiguredPath(sitaLoginPaths.complete, "Penyelesaian masuk SiTa Bot");
    return apiRequest<User>(path, {
      method: "POST",
      body: JSON.stringify({ browserToken }),
    });
  },
};
