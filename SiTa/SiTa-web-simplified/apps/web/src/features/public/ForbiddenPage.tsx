import { ArrowLeft, ShieldX } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "../../shared/components/ui";
import { roleHomeRoutes } from "../../shared/config/access";
import { useAuth } from "../auth/AuthContext";

export function ForbiddenPage() {
  const { user } = useAuth();
  const home = user ? roleHomeRoutes[user.role] : "/login";
  return (
    <main className="grid min-h-[100dvh] place-items-center bg-white px-5">
      <section className="w-full max-w-lg rounded-2xl border border-line/50 bg-white p-8 text-center shadow-sm sm:p-12">
        <span className="mx-auto grid h-16 w-16 place-items-center rounded-xl bg-primary-soft/70 text-primary">
          <ShieldX size={32} aria-hidden="true" />
        </span>
        <p className="mt-6 text-xs font-bold uppercase tracking-[0.14em] text-primary">403 · Akses ditolak</p>
        <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-ink">Halaman ini tidak tersedia untuk peran Anda</h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          Anda tidak memiliki izin untuk membuka halaman ini. Hubungi admin bila menurut Anda ini sebuah kesalahan.
        </p>
        <Link to={home} className="mt-7 inline-block">
          <Button><ArrowLeft size={17} aria-hidden="true" /> Kembali ke dashboard</Button>
        </Link>
      </section>
    </main>
  );
}
