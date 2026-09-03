import type { ReactNode } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AdminDashboardPage, AdminEventDetailPage, AdminEventsPage, AdminIntegrationsPage } from "../features/admin/AdminPages";
import { AdminEventFormPage } from "../features/admin/AdminEventPages";
import { AdminAuditPage } from "../features/admin/AdminAuditPage";
import { AdminUserFormPage, AdminUsersPage } from "../features/admin/AdminUserPages";
import { AdminLoginPage } from "../features/auth/AdminLoginPage";
import { useAuth } from "../features/auth/AuthContext";
import { BridgePage } from "../features/auth/BridgePage";
import { RequireAccess } from "../features/auth/RequireAccess";
import {
  AdminAvailabilityPage,
  LecturerAvailabilityPage,
} from "../features/availability/AvailabilityPages";
import { TelegramLinkPage } from "../features/integrations/telegram/TelegramLinkPage";
import {
  EventDetailPage,
  EventsPage,
  NewEventPage,
} from "../features/meetings/MeetingPages";
import { LecturerProfilePage } from "../features/profile/LecturerProfilePage";
import { ForbiddenPage } from "../features/public/ForbiddenPage";
import { LoginPage } from "../features/public/LoginPage";
import { NotFoundPage } from "../features/public/NotFoundPage";
import { LoadingScreen } from "../shared/components/feedback";
import { roleHomeRoutes } from "../shared/config/access";
import { AppShell } from "./AppShell";
import type { Permission, UserRole } from "../shared/types/domain";

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  return <Navigate to={user ? roleHomeRoutes[user.role] : "/login"} replace />;
}

function AvailabilityHandler() {
  const { user, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "admin") {
    return (
      <Guard role="admin" permission="availability:read-all">
        <AdminAvailabilityPage />
      </Guard>
    );
  }
  return (
    <Guard role="lecturer" permission="availability:manage-own">
      <LecturerAvailabilityPage />
    </Guard>
  );
}

function Guard({
  role,
  permission,
  children,
}: {
  role: UserRole;
  permission?: Permission;
  children: ReactNode;
}) {
  return (
    <RequireAccess allowedRoles={[role]} permission={permission}>
      {children}
    </RequireAccess>
  );
}

function RoleOutlet({ role }: { role: UserRole }) {
  return (
    <RequireAccess allowedRoles={[role]}>
      <Outlet />
    </RequireAccess>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/admin/login" element={<AdminLoginPage />} />
      <Route path="/auth/bridge" element={<BridgePage />} />
      <Route path="/link/telegram" element={<TelegramLinkPage />} />
      <Route path="/403" element={<ForbiddenPage />} />

      <Route element={<RequireAccess><AppShell /></RequireAccess>}>
        <Route path="availability" element={<AvailabilityHandler />} />
        <Route element={<RoleOutlet role="lecturer" />}>
          <Route path="events" element={<Guard role="lecturer" permission="event:read-own"><EventsPage /></Guard>} />
          <Route path="events/new" element={<Guard role="lecturer" permission="event:create"><NewEventPage /></Guard>} />
          <Route path="events/:id" element={<Guard role="lecturer" permission="event:read-own"><EventDetailPage /></Guard>} />
          <Route path="profile" element={<LecturerProfilePage />} />

          <Route path="lecturer" element={<Navigate to="/events" replace />} />
          <Route path="lecturer/*" element={<LegacyLecturerRedirect />} />
        </Route>

        <Route element={<RoleOutlet role="admin" />}>
          <Route path="admin/dashboard" element={<AdminDashboardPage />} />
          <Route path="admin/events" element={<Guard role="admin" permission="event:read-all"><AdminEventsPage /></Guard>} />
          <Route path="admin/events/new" element={<Guard role="admin" permission="event:create-all"><AdminEventFormPage /></Guard>} />
          <Route path="admin/events/:id" element={<Guard role="admin" permission="event:read-all"><AdminEventDetailPage /></Guard>} />
          <Route path="admin/events/:id/edit" element={<Guard role="admin" permission="event:update-all"><AdminEventFormPage /></Guard>} />
          <Route path="admin/availability" element={<Guard role="admin" permission="availability:read-all"><AdminAvailabilityPage /></Guard>} />
          <Route path="admin/users" element={<Guard role="admin" permission="user:read"><AdminUsersPage /></Guard>} />
          <Route path="admin/users/new" element={<Guard role="admin" permission="user:create"><AdminUserFormPage /></Guard>} />
          <Route path="admin/users/:id/edit" element={<Guard role="admin" permission="user:update"><AdminUserFormPage /></Guard>} />
          <Route path="admin/integrations" element={<Guard role="admin" permission="integration:read"><AdminIntegrationsPage /></Guard>} />
          <Route path="admin/roles" element={<Navigate to="/admin/users" replace />} />
          <Route path="admin/settings" element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="admin/academic-periods" element={<Navigate to="/admin/events" replace />} />
          <Route path="admin/audit-logs" element={<Guard role="admin" permission="user:read"><AdminAuditPage /></Guard>} />
          <Route path="admin/system-status" element={<Navigate to="/admin/integrations" replace />} />
        </Route>

        <Route path="dashboard" element={<HomeRedirect />} />
        <Route path="coordinator/*" element={<Navigate to="/" replace />} />
        <Route path="requests/*" element={<Navigate to="/" replace />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

function LegacyLecturerRedirect() {
  const { pathname } = useLocation();
  const mapping: Array<[RegExp, string]> = [
    [/^\/lecturer\/dashboard$/, "/events"],
    [/^\/lecturer\/events\/new$/, "/events/new"],
    [/^\/lecturer\/events\/(.+)$/, "/events/$1"],
    [/^\/lecturer\/events$/, "/events"],
    [/^\/lecturer\/invitations$/, "/events"],
    [/^\/lecturer\/availability$/, "/availability"],
    [/^\/lecturer\/profile$/, "/profile"],
  ];
  for (const [pattern, target] of mapping) {
    const match = pathname.match(pattern);
    if (match) return <Navigate to={match[1] ? target.replace("$1", match[1]) : target} replace />;
  }
  return <Navigate to="/events" replace />;
}
