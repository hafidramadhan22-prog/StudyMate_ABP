import { mockUsers } from "../../mocks/fixtures";
import { apiRequest, mockDelay } from "../../shared/api/client";
import { isMockApi } from "../../shared/config/product";
import { readStorage, writeStorage } from "../../shared/lib/storage";
import type {
  AdminDirectory,
  AuditLogEntry,
  ManagedUser,
  ManagedUserInput,
} from "../../shared/types/domain";

export interface IntegrationSummary {
  telegram: { configured: boolean; linkedAccounts: number };
  calendar: { googleConfigured: boolean; microsoftConfigured: boolean; linkedAccounts?: number };
  mcp: { enabled: boolean; transport: string };
  directory: AdminDirectory["sync"];
}

export type ManagedIntegration = "telegram" | "calendar";

export const ADMIN_USERS_STORAGE_KEY = "sita.demo-managed-users-v1";

function copyUsers(users: ManagedUser[]): ManagedUser[] {
  return users.map((user) => ({ ...user }));
}

export function readMockManagedUsers(): ManagedUser[] {
  return copyUsers(readStorage<ManagedUser[]>(ADMIN_USERS_STORAGE_KEY, mockUsers));
}

function persistMockManagedUsers(users: ManagedUser[]): ManagedUser[] {
  writeStorage(ADMIN_USERS_STORAGE_KEY, users);
  return copyUsers(users);
}

function normalizedInput(input: ManagedUserInput): ManagedUserInput {
  return {
    name: input.name.trim(),
    email: input.email.trim().toLowerCase(),
    lecturerCode: input.lecturerCode.trim().toUpperCase(),
    faculty: input.faculty.trim(),
    studyProgram: input.studyProgram.trim(),
  };
}

function validateInput(
  input: ManagedUserInput,
  users: ManagedUser[],
  currentId?: string,
): ManagedUserInput {
  const value = normalizedInput(input);
  if (value.name.length < 3) throw new Error("Nama dosen minimal 3 karakter.");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.email)) {
    throw new Error("Email dosen belum valid.");
  }
  if (!/^[A-Z0-9]{3}$/.test(value.lecturerCode)) {
    throw new Error("Kode dosen harus tepat 3 huruf atau angka.");
  }
  if (!value.studyProgram) throw new Error("Program studi wajib dipilih.");
  if (
    users.some(
      (user) =>
        user.id !== currentId && user.email.toLowerCase() === value.email,
    )
  ) {
    throw new Error("Email tersebut sudah dipakai akun lain.");
  }
  if (
    users.some(
      (user) =>
        user.id !== currentId &&
        user.lecturerCode?.toUpperCase() === value.lecturerCode,
    )
  ) {
    throw new Error("Kode dosen tersebut sudah dipakai akun lain.");
  }
  return value;
}

function replaceMockUser(user: ManagedUser): ManagedUser {
  const users = readMockManagedUsers();
  const found = users.some((item) => item.id === user.id);
  persistMockManagedUsers(
    found
      ? users.map((item) => (item.id === user.id ? user : item))
      : [user, ...users],
  );
  return { ...user };
}

function mockUser(id: string): ManagedUser {
  const user = readMockManagedUsers().find((item) => item.id === id);
  if (!user) throw new Error("Akun tidak ditemukan.");
  return user;
}

export const adminService = {
  async listUsers(): Promise<ManagedUser[]> {
    if (!isMockApi) return apiRequest<ManagedUser[]>("/admin/users");
    await mockDelay(40);
    return readMockManagedUsers();
  },

  async getUser(id: string): Promise<ManagedUser> {
    if (!isMockApi) {
      return apiRequest<ManagedUser>(
        `/admin/users/${encodeURIComponent(id)}`,
      );
    }
    await mockDelay(30);
    return { ...mockUser(id) };
  },

  async createUser(input: ManagedUserInput): Promise<ManagedUser> {
    if (!isMockApi) {
      return apiRequest<ManagedUser>("/admin/users", {
        method: "POST",
        body: JSON.stringify(input),
      });
    }
    await mockDelay(80);
    const users = readMockManagedUsers();
    const value = validateInput(input, users);
    const now = new Date().toISOString();
    const user: ManagedUser = {
      id: `lecturer-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      ...value,
      role: "lecturer",
      status: "active",
      telegramLinked: false,
      createdAt: now,
      updatedAt: now,
    };
    persistMockManagedUsers([user, ...users]);
    return { ...user };
  },

  async updateUser(
    id: string,
    input: ManagedUserInput,
  ): Promise<ManagedUser> {
    if (!isMockApi) {
      return apiRequest<ManagedUser>(
        `/admin/users/${encodeURIComponent(id)}`,
        {
          method: "PATCH",
          body: JSON.stringify(input),
        },
      );
    }
    await mockDelay(80);
    const users = readMockManagedUsers();
    const current = users.find((item) => item.id === id);
    if (!current) throw new Error("Akun tidak ditemukan.");
    const value = validateInput(input, users, id);
    const updated: ManagedUser = {
      ...current,
      ...value,
      updatedAt: new Date().toISOString(),
    };
    return replaceMockUser(updated);
  },

  async deactivateUser(id: string): Promise<void> {
    if (!isMockApi) {
      await apiRequest<void>(
        `/admin/users/${encodeURIComponent(id)}`,
        { method: "DELETE" },
      );
      return;
    }
    await mockDelay(60);
    const current = mockUser(id);
    replaceMockUser({
      ...current,
      status: "inactive",
      updatedAt: new Date().toISOString(),
    });
  },

  async restoreUser(id: string): Promise<ManagedUser> {
    if (!isMockApi) {
      return apiRequest<ManagedUser>(
        `/admin/users/${encodeURIComponent(id)}/restore`,
        { method: "POST" },
      );
    }
    await mockDelay(60);
    const current = mockUser(id);
    return replaceMockUser({
      ...current,
      status: "active",
      updatedAt: new Date().toISOString(),
    });
  },

  async revokeIntegration(
    id: string,
    integration: ManagedIntegration,
  ): Promise<void> {
    if (!isMockApi) {
      await apiRequest<void>(
        `/admin/users/${encodeURIComponent(id)}/integrations/${integration}`,
        { method: "DELETE" },
      );
      return;
    }
    await mockDelay(60);
    if (integration === "telegram") {
      const current = mockUser(id);
      replaceMockUser({
        ...current,
        telegramLinked: false,
        updatedAt: new Date().toISOString(),
      });
    }
  },

  async integrationSummary(): Promise<IntegrationSummary> {
    if (!isMockApi) return apiRequest<IntegrationSummary>("/admin/integrations");
    await mockDelay(40);
    return {
      telegram: {
        configured: false,
        linkedAccounts: readMockManagedUsers().filter(
          (user) => user.status === "active" && user.telegramLinked,
        ).length,
      },
      calendar: { googleConfigured: false, microsoftConfigured: false },
      mcp: { enabled: true, transport: "stdio" },
      directory: { status: "not_synced", recordCount: 0 },
    };
  },

  async directory(): Promise<AdminDirectory> {
    if (!isMockApi) return apiRequest<AdminDirectory>("/admin/directory");
    await mockDelay(40);
    const users = readMockManagedUsers().filter((user) => user.role === "lecturer");
    return {
      sync: {
        status: "synced",
        schemaVersion: 1,
        snapshotId: "demo-directory-snapshot",
        recordCount: users.length,
        syncedAt: "2026-08-28T12:00:00+07:00",
      },
      lecturers: users.map((user) => ({
        code: user.lecturerCode ?? "---",
        name: user.name,
        active: user.status === "active",
        syncedAt: "2026-08-28T12:00:00+07:00",
        account: { id: user.id, email: user.email, active: user.status === "active" },
      })),
    };
  },

  async auditLogs(query = ""): Promise<AuditLogEntry[]> {
    if (!isMockApi) {
      return apiRequest<AuditLogEntry[]>(
        `/admin/audit-logs?query=${encodeURIComponent(query)}`,
      );
    }
    await mockDelay(40);
    return [];
  },
};
