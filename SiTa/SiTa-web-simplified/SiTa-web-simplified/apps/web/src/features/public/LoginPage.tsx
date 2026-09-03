import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, Loader2, ShieldCheck, UserRound } from "lucide-react";
import { BrandLogo } from "../../shared/components/BrandLogo";
import { isMockApi, roleLabels } from "../../shared/config/product";
import type { UserRole } from "../../shared/types/domain";
import { useAuth } from "../auth/AuthContext";
import { authService } from "../auth/auth.service";
import { SitaBotConnect } from "../auth/SitaBotConnect";

const roleDescriptions: Record<UserRole, string> = {
  lecturer: "Buat event, undang dosen, dan jawab undangan.",
  admin: "Pantau event, data dosen, dan status integrasi.",
};

function destinationForRole(returnTo: string, role: UserRole): string {
  const isLecturerRoute = returnTo.startsWith("/lecturer") || returnTo === "/availability";
  const isAdminRoute = returnTo.startsWith("/admin");
  const isLegacyRoute = returnTo.startsWith("/coordinator") || returnTo.startsWith("/requests");

  if (isLegacyRoute) return role === "lecturer" ? "/events" : "/admin/dashboard";
  if (isLecturerRoute && role !== "lecturer") return "/admin/dashboard";
  if (isAdminRoute && role !== "admin") return "/events";
  return returnTo === "/" ? (role === "lecturer" ? "/events" : "/admin/dashboard") : returnTo;
}

export function LoginPage() {
  const { user, signInAs } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [loadingRole, setLoadingRole] = useState<UserRole | null>(null);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const [notice, setNotice] = useState<string | null>(
    new URLSearchParams(location.search).get("error") ?? null,
  );

  const stateFrom = (location.state as { from?: unknown } | null)?.from;
  const returnTo = (() => {
    if (typeof stateFrom === "string" && stateFrom.startsWith("/") && !stateFrom.startsWith("//")) return stateFrom;
    if (stateFrom && typeof stateFrom === "object" && "pathname" in stateFrom) {
      const route = stateFrom as { pathname?: string; search?: string; hash?: string };
      if (route.pathname?.startsWith("/") && !route.pathname.startsWith("//")) {
        return `${route.pathname}${route.search ?? ""}${route.hash ?? ""}`;
      }
    }
    return "/";
  })();

  if (user) return <Navigate to={destinationForRole(returnTo, user.role)} replace />;

  const handleGoogleLogin = () => {
    setNotice(null);
    setIsGoogleLoading(true);
    authService.startGoogleLogin(returnTo);
  };

  const handleMockLogin = async (role: UserRole) => {
    setLoadingRole(role);
    setNotice(null);
    try {
      const signedIn = await signInAs(role);
      navigate(destinationForRole(returnTo, signedIn.role), { replace: true });
    } catch (caught) {
      setNotice(caught instanceof Error ? caught.message : "Akun demo belum dapat dibuka.");
    } finally {
      setLoadingRole(null);
    }
  };

  return (
    <main className="grid min-h-[100dvh] w-full place-items-center bg-white px-4 py-10 sm:py-16">
      <div className="w-full max-w-md">
        <div className="rounded-2xl border border-line/50 bg-white p-6 shadow-sm sm:p-8">
          {/* Header */}
          <div className="flex flex-col items-center text-center">
            <BrandLogo />

            <h1 className="mt-5 text-2xl font-extrabold tracking-tight text-ink">
              Masuk ke SiTa
            </h1>

            <p className="mt-2 max-w-[36ch] text-sm leading-relaxed text-muted">
              Buat event akademik, koordinasi dosen, dan kelola konfirmasi secara terintegrasi.
            </p>
          </div>

          {/* Actions */}
          <div className="mt-7 space-y-3">
            <button
              type="button"
              onClick={handleGoogleLogin}
              disabled={isGoogleLoading || loadingRole !== null}
              className="flex min-h-[48px] w-full items-center justify-center gap-3 rounded-lg border border-line bg-white px-4 py-2.5 text-sm font-semibold text-ink shadow-sm transition-all duration-200 ease-out hover:scale-[0.98] hover:bg-black/[0.02] hover:shadow-md active:scale-[0.95] active:shadow-lg disabled:pointer-events-none disabled:opacity-50"
            >
              {isGoogleLoading ? (
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
              ) : (
                <GoogleGlyph />
              )}
              <span>Masuk dengan Google</span>
            </button>

            <div className="pt-1 text-center">
              <Link
                to="/admin/login"
                className="group inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline"
              >
                <span>Masuk sebagai Administrator</span>
                <ArrowRight size={14} className="transition-transform duration-150 group-hover:translate-x-0.5" />
              </Link>
            </div>

            {/* Masuk lewat SiTa Bot Telegram: identitas dibuktikan bot sistem sidang
                yang sudah mengenal dosen lewat verifikasi email resminya. */}
            <div className="border-t border-line/40 pt-4">
              <SitaBotConnect
                idleLabel="Masuk lewat SiTa Bot Telegram"
                onAuthenticated={(signedIn) =>
                  navigate(destinationForRole(returnTo, signedIn.role), { replace: true })
                }
              />
            </div>
          </div>

          {/* Demo Sandbox Area */}
          {isMockApi && (
            <div className="mt-7 border-t border-line/40 pt-6">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-muted">
                  Demo Frontend
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-primary-soft/70 px-2 py-0.5 text-[11px] font-bold text-ink">
                  <span className="h-1.5 w-1.5 rounded-full bg-primary" />
                  Mock API
                </span>
              </div>

              <div className="space-y-2">
                {(Object.keys(roleDescriptions) as UserRole[]).map((role) => {
                  const isLoading = loadingRole === role;
                  const isLecturer = role === "lecturer";

                  return (
                    <button
                      key={role}
                      type="button"
                      disabled={loadingRole !== null || isGoogleLoading}
                      onClick={() => void handleMockLogin(role)}
                      className="group flex min-h-[56px] w-full items-start gap-3 rounded-xl border border-line bg-white p-3 text-left shadow-sm transition-all duration-200 ease-out hover:scale-[0.98] hover:border-primary/40 hover:shadow-md active:scale-[0.95] active:shadow-lg disabled:pointer-events-none disabled:opacity-50"
                    >
                      <div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-primary-soft/60 text-primary transition-transform duration-150 group-hover:scale-[1.04]">
                        {isLoading ? (
                          <Loader2 size={16} className="animate-spin text-primary" />
                        ) : isLecturer ? (
                          <UserRound size={16} />
                        ) : (
                          <ShieldCheck size={16} />
                        )}
                      </div>

                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-bold text-ink">
                          {isLoading ? "Menyiapkan…" : `Masuk sebagai ${roleLabels[role]}`}
                        </div>
                        <div className="mt-0.5 line-clamp-2 text-xs leading-4 text-muted">
                          {roleDescriptions[role]}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Error Notice */}
          {notice && (
            <div
              role="alert"
              className="mt-6 flex items-start gap-2.5 rounded-xl border border-primary/30 bg-primary-soft/30 p-3.5 text-sm text-ink"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              <p className="font-semibold leading-relaxed">{notice}</p>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}

function GoogleGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" className="shrink-0">
      <path fill="#4285F4" d="M23.5 12.27c0-.85-.08-1.66-.22-2.45H12v4.64h6.46a5.53 5.53 0 0 1-2.4 3.63v3h3.88c2.27-2.09 3.56-5.17 3.56-8.82z" />
      <path fill="#34A853" d="M12 24c3.24 0 5.96-1.07 7.94-2.91l-3.88-3c-1.08.72-2.46 1.15-4.06 1.15-3.13 0-5.78-2.11-6.72-4.95H1.27v3.1A12 12 0 0 0 12 24z" />
      <path fill="#FBBC05" d="M5.28 14.29a7.2 7.2 0 0 1 0-4.58v-3.1H1.27a12 12 0 0 0 0 10.78l4.01-3.1z" />
      <path fill="#EA4335" d="M12 4.77c1.76 0 3.34.6 4.59 1.8l3.43-3.44A11.97 11.97 0 0 0 12 0 12 12 0 0 0 1.27 6.6l4.01 3.1C6.22 6.88 8.87 4.77 12 4.77z" />
    </svg>
  );
}
