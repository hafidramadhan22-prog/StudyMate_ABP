import { Link } from "react-router-dom";
import { Button } from "../../shared/components/ui";
import { roleHomeRoutes } from "../../shared/config/access";
import { useAuth } from "../auth/AuthContext";

export function NotFoundPage() {
  const { user } = useAuth();
  const target = user ? roleHomeRoutes[user.role] : "/login";
  return (
    <main className="grid min-h-[100dvh] place-items-center bg-white px-5 text-center">
      <div>
        <p className="text-7xl font-black text-line" aria-hidden="true">404</p>
        <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-ink">Halaman tidak ditemukan</h1>
        <p className="mt-2 text-sm text-muted">Periksa kembali alamat halaman atau kembali ke ruang kerja Anda.</p>
        <Link to={target} className="mt-6 inline-block"><Button>Kembali</Button></Link>
      </div>
    </main>
  );
}
