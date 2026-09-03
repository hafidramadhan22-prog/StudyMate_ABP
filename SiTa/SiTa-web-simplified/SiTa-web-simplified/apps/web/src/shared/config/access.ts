import type { Permission, UserRole } from "../types/domain";

export const rolePermissions: Record<UserRole, readonly Permission[]> = {
  lecturer: ["event:create", "event:read-own", "invitation:respond-own", "availability:manage-own"],
  admin: ["user:read", "event:read-all", "integration:read", "availability:read-all"],
};

export const roleHomeRoutes: Record<UserRole, string> = {
  lecturer: "/events",
  admin: "/admin/dashboard",
};

export function hasPermission(
  role: UserRole,
  permission: Permission,
): boolean {
  return rolePermissions[role].includes(permission);
}

export function isRoleAllowed(
  role: UserRole,
  allowedRoles: readonly UserRole[],
): boolean {
  return allowedRoles.includes(role);
}
