import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Link2,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { BrandLogo } from "../../../shared/components/BrandLogo";
import { ErrorState } from "../../../shared/components/feedback";
import { Badge, Button, Card } from "../../../shared/components/ui";
import { isMockApi, telegramBotUrl } from "../../../shared/config/product";
import type { TelegramLinkPreview } from "../../../shared/types/domain";
import { useAuth } from "../../auth/AuthContext";
import { telegramService } from "./telegram.service";

function tokenMessage(preview: TelegramLinkPreview): string {
  if (preview.message) return preview.message;
  if (preview.tokenStatus === "expired") return "Tautan sudah kedaluwarsa.";
  if (preview.tokenStatus === "used") return "Tautan sudah pernah digunakan.";
  if (preview.tokenStatus === "conflict") {
    return "Akun Telegram ini sudah tertaut ke akun dosen lain.";
  }
  return "Tautan tidak valid atau tidak lengkap.";
}

export function TelegramLinkPage() {
  const { user } = useAuth();
  const location = useLocation();
  const token = new URLSearchParams(location.search).get("token") ?? "";
  const [preview, setPreview] = useState<TelegramLinkPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [linkedUsername, setLinkedUsername] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    void telegramService
      .inspect(token)
      .then((result) => {
        if (active) setPreview(result);
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof Error
              ? caught.message
              : "Tautan belum dapat diperiksa.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  const confirm = async () => {
    if (!preview || preview.tokenStatus !== "valid") return;
    if (!user || user.role !== "lecturer") {
      setError("Penautan Telegram hanya tersedia untuk akun dosen.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const status = await telegramService.confirm(token);
      setLinkedUsername(status.telegramUsername ?? preview.telegramUsername ?? null);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Akun belum dapat ditautkan.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="min-h-[100dvh] bg-white">
      <header className="border-b border-line/50 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-5 sm:px-8">
          <Link to="/login" aria-label="Kembali ke SiTa">
            <BrandLogo />
          </Link>
          <Badge tone="primary"><Link2 size={13} /> Penautan Telegram</Badge>
        </div>
      </header>

      <div className="mx-auto grid min-h-[calc(100dvh-4rem)] max-w-5xl place-items-center px-5 py-10 sm:px-8 sm:py-14">
        <Card className="w-full max-w-2xl overflow-hidden p-0">
          <div className="border-b border-line/40 p-7 sm:p-9">
            <span className="grid h-11 w-11 place-items-center rounded-xl bg-primary-soft/70 text-primary">
              <ShieldCheck size={20} aria-hidden="true" />
            </span>
            <p className="mt-5 text-[11px] font-bold uppercase tracking-[0.15em] text-primary">Penautan Telegram · Sekali saja</p>
            <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-ink">Tautkan akun Telegram</h1>
            <p className="mt-3 max-w-xl text-sm leading-6 text-muted">
              Identitas selalu diverifikasi melalui akun kampus. Nama tampilan Telegram tidak pernah digunakan untuk menebak identitas dosen.
            </p>
          </div>

          <div className="p-7 sm:p-9" aria-live="polite">
            {loading && (
              <div className="flex items-center gap-3 text-sm font-semibold text-muted">
                <LoaderCircle className="animate-spin text-primary" size={20} aria-hidden="true" /> Memeriksa tautan…
              </div>
            )}

            {!loading && error && (
              <ErrorState message={error} onRetry={() => window.location.reload()} />
            )}

            {!loading && linkedUsername && (
              <div>
                <CheckCircle2 className="text-primary" size={38} aria-hidden="true" />
                <h2 className="mt-4 text-xl font-extrabold tracking-tight text-ink">Berhasil! Akun Telegram Anda kini tertaut.</h2>
                <p className="mt-2 text-sm leading-6 text-muted">
                  @{linkedUsername} dapat digunakan untuk mengirim ketersediaan. Setiap perubahan tetap meminta konfirmasi sebelum disimpan.
                </p>
                <Link to="/profile" className="button-primary mt-6 inline-flex">Kembali ke profil <ArrowRight size={16} /></Link>
              </div>
            )}

            {!loading && !error && !linkedUsername && preview?.tokenStatus !== "valid" && preview && (
              <div>
                <AlertTriangle className="text-primary" size={36} aria-hidden="true" />
                <h2 className="mt-4 text-xl font-extrabold tracking-tight text-ink">Tautan tidak dapat digunakan</h2>
                <p className="mt-2 text-sm leading-6 text-muted">{tokenMessage(preview)}</p>
                <p className="mt-4 rounded-xl bg-black/[0.03] p-4 text-xs leading-5 text-muted">
                  Minta tautan baru melalui bot. Jika akun sudah tertaut ke identitas lain, hubungi admin program studi.
                </p>
                <a
                  href={telegramBotUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="button-primary mt-5 inline-flex"
                >
                  Buka Bot Telegram <ArrowRight size={16} />
                </a>
              </div>
            )}

            {!loading && !error && !linkedUsername && preview?.tokenStatus === "valid" && !user && (
              <div>
                <h2 className="text-xl font-extrabold tracking-tight text-ink">Verifikasi akun kampus terlebih dahulu</h2>
                <p className="mt-2 text-sm leading-6 text-muted">
                  Tautan untuk <strong>@{preview.telegramUsername}</strong> valid. Masuk untuk memastikan akun dosen yang akan ditautkan.
                </p>
                <Link
                  to="/login"
                  state={{ from: `${location.pathname}${location.search}` }}
                  className="button-primary mt-6 inline-flex"
                >
                  Masuk dan lanjutkan <ArrowRight size={16} />
                </Link>
                {isMockApi && <p className="mt-3 text-xs text-muted">Mode demo: pilih akun Dosen untuk melanjutkan.</p>}
              </div>
            )}

            {!loading && !error && !linkedUsername && preview?.tokenStatus === "valid" && user?.role === "admin" && (
              <div>
                <AlertTriangle className="text-primary" size={36} aria-hidden="true" />
                <h2 className="mt-4 text-xl font-extrabold tracking-tight text-ink">Gunakan akun dosen</h2>
                <p className="mt-2 text-sm leading-6 text-muted">
                  Bot Telegram dipakai dosen untuk menerima undangan, mengirim respons, dan memperbarui availability. Akun Admin tidak ditautkan ke identitas Telegram dosen.
                </p>
                <Link to="/admin/dashboard" className="button-secondary mt-6 inline-flex">Kembali ke dashboard</Link>
              </div>
            )}

            {!loading && !error && !linkedUsername && preview?.tokenStatus === "valid" && user?.role === "lecturer" && (
              <div>
                <p className="text-sm leading-6 text-muted">
                  Tautkan Telegram <strong>@{preview.telegramUsername}</strong> dengan akun dosen <strong>{user.name}</strong>?
                </p>
                <div className="mt-5 rounded-xl bg-primary-soft/30 p-4">
                  <p className="text-sm font-extrabold text-ink">{user.name}</p>
                  <p className="mt-1 text-xs text-muted">{user.email}</p>
                </div>
                <div className="mt-6 flex flex-wrap gap-3">
                  <Button onClick={() => void confirm()} disabled={submitting}>
                    {submitting ? "Menautkan…" : "Tautkan"}
                  </Button>
                  <Link to="/profile" className="button-secondary">Batal</Link>
                </div>
              </div>
            )}
          </div>
        </Card>
      </div>
    </main>
  );
}
