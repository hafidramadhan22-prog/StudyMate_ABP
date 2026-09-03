import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { BrandLogo } from "../../shared/components/BrandLogo";
import { Button, FormField, TextInput } from "../../shared/components/ui";
import { useAuth } from "./AuthContext";
import { authService } from "./auth.service";

export function AdminLoginPage() {
  const { user, refreshSession } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  if (user) return <Navigate to="/admin/dashboard" replace />;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    setNotice(null);
    try {
      await authService.adminLogin(email.trim(), password);
      await refreshSession();
      navigate("/admin/dashboard", { replace: true });
    } catch (caught) {
      setNotice(caught instanceof Error ? caught.message : "Akun admin belum dapat dibuka.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="login-stage grid min-h-[100dvh] place-items-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="rounded-2xl border border-line/50 bg-white px-6 py-10 shadow-sm sm:px-8">
          <div className="flex justify-center">
            <BrandLogo />
          </div>
          <h1 className="mt-6 text-center text-xl font-extrabold tracking-tight text-ink">
            Masuk Admin SiTa
          </h1>
          <p className="mt-2 text-center text-sm leading-6 text-muted">
            Akses khusus untuk memantau akun dosen, event, dan integrasi.
          </p>

          <form className="mt-7 space-y-4" onSubmit={(event) => void handleSubmit(event)}>
            <FormField label="Email admin" required>
              <TextInput
                aria-label="Email admin"
                name="email"
                type="email"
                autoComplete="username"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="admin.demo@telkomuniversity.ac.id"
                required
              />
            </FormField>
            <FormField label="Kata sandi" required>
              <TextInput
                aria-label="Kata sandi"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </FormField>
            <Button type="submit" className="w-full" disabled={submitting}>
              <ShieldCheck size={17} /> {submitting ? "Memeriksa…" : "Masuk"}
            </Button>
          </form>

          {notice && (
            <p className="mt-5 rounded-xl border border-primary/30 bg-primary-soft/30 p-3 text-sm font-semibold text-ink" role="alert">
              {notice}
            </p>
          )}
        </div>
      </div>
    </main>
  );
}