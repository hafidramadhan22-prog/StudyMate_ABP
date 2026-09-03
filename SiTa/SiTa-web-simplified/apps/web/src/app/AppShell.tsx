import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../features/auth/AuthContext";
import { roleNavigation } from "../shared/config/navigation";

export function AppShell() {
  const { user } = useAuth();

  if (!user) return null;
  const navItems = roleNavigation[user.role];

  const links = navItems.map(({ label, to, icon: Icon, end }) => (
    <NavLink
      key={to}
      to={to}
      end={end}
      aria-label={label}
      title={label}
      className={({ isActive }) =>
        `group grid h-12 w-12 place-items-center rounded-lg transition-all duration-200 ease-out hover:scale-[0.98] hover:shadow-md active:scale-[0.95] active:shadow-lg ${
          isActive
            ? "bg-primary text-white shadow-sm"
            : "text-muted hover:bg-primary-soft/40 hover:text-ink"
        }`
      }
    >
      <Icon size={24} aria-hidden="true" />
    </NavLink>
  ));

  return (
    <div className="app-canvas min-h-[100dvh]">
      <a className="skip-link" href="#main-content">Lewati ke konten utama</a>
      <main id="main-content" className="mx-auto w-full max-w-7xl px-4 pb-32 pt-6 sm:px-6 sm:pt-7 lg:px-8 lg:pt-8">
        <Outlet />
      </main>

      <nav
        aria-label="Navigasi utama"
        className="fixed inset-x-0 bottom-4 z-40 mx-auto flex w-max max-w-[calc(100%-2rem)] items-center justify-center gap-1 rounded-2xl border border-line/50 bg-white p-1.5 shadow-lg shadow-black/5 sm:bottom-6"
      >
        {links}
      </nav>
    </div>
  );
}
