import {
  CalendarDays,
  CalendarPlus,
  LayoutDashboard,
  Link2,
  UserCircle,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { UserRole } from "../types/domain";

export interface NavigationItem {
  label: string;
  to: string;
  icon: LucideIcon;
  end?: boolean;
}

/**
 * Satu sumber navigasi untuk desktop dan mobile.
 * Hak akses tetap ditentukan oleh route guard dan wajib divalidasi ulang backend.
 */
export const roleNavigation: Record<UserRole, readonly NavigationItem[]> = {
  lecturer: [
    { label: "Event Saya", to: "/events", icon: CalendarDays, end: true },
    { label: "Buat Event", to: "/events/new", icon: CalendarPlus },
    { label: "Profil", to: "/profile", icon: UserCircle },
  ],
  admin: [
    { label: "Dashboard", to: "/admin/dashboard", icon: LayoutDashboard },
    { label: "Semua Event", to: "/admin/events", icon: CalendarDays },
    { label: "Data Dosen", to: "/admin/users", icon: Users },
    { label: "Integrasi", to: "/admin/integrations", icon: Link2 },
  ],
};
