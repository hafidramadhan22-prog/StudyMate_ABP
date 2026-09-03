import { mockUsers } from "../../mocks/fixtures";
import { apiRequest, mockDelay } from "../../shared/api/client";
import { isMockApi } from "../../shared/config/product";
import type { ManagedUser } from "../../shared/types/domain";

export interface IntegrationSummary {
  telegram: { configured: boolean; linkedAccounts: number };
  calendar: { googleConfigured: boolean; microsoftConfigured: boolean };
  mcp: { enabled: boolean; transport: string };
}

export const adminService = {
  async listUsers(): Promise<ManagedUser[]> {
    if (!isMockApi) return apiRequest<ManagedUser[]>("/admin/users");
    await mockDelay(40);
    return mockUsers;
  },

  async integrationSummary(): Promise<IntegrationSummary> {
    if (!isMockApi) return apiRequest<IntegrationSummary>("/admin/integrations");
    await mockDelay(40);
    return {
      telegram: {
        configured: false,
        linkedAccounts: mockUsers.filter((user) => user.telegramLinked).length,
      },
      calendar: { googleConfigured: false, microsoftConfigured: false },
      mcp: { enabled: true, transport: "stdio" },
    };
  },
};
