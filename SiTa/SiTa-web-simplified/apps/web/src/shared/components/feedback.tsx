import { AlertCircle, Inbox, LoaderCircle, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";
import { BrandLogo } from "./BrandLogo";

export function LoadingScreen() {
  return (
    <main className="login-stage grid min-h-[100dvh] place-items-center px-5" aria-busy="true">
      <div className="w-full max-w-sm rounded-xl border border-line/50 bg-white px-8 py-9 text-center shadow-sm" role="status">
        <div className="mb-5 flex justify-center">
          <BrandLogo />
        </div>
        <LoaderCircle className="mx-auto animate-spin text-primary" aria-hidden="true" />
        <p className="mt-3 text-sm font-semibold text-muted">Memuat SiTa…</p>
      </div>
    </main>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-label="Memuat data" role="status">
      {Array.from({ length: rows }, (_, index) => (
        <div
          key={index}
          className="h-20 animate-pulse rounded-xl border border-line/40 bg-black/[0.03]"
        />
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-dashed border-line bg-white px-6 py-12 text-center">
      <span className="mx-auto grid h-12 w-12 place-items-center rounded-lg bg-primary-soft/70 text-primary">
        <Inbox aria-hidden="true" />
      </span>
      <h2 className="mt-4 text-base font-extrabold text-ink">{title}</h2>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-muted">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message = "Data belum dapat dimuat. Coba kembali atau periksa koneksi layanan.",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div
      className="rounded-xl border border-primary/30 bg-primary-soft/30 p-6 text-center"
      role="alert"
    >
      <span className="mx-auto grid h-12 w-12 place-items-center rounded-lg bg-primary text-white">
        <AlertCircle aria-hidden="true" />
      </span>
      <h2 className="mt-3 font-extrabold text-ink">Data tidak dapat dimuat</h2>
      <p className="mt-2 text-sm text-muted">{message}</p>
      {onRetry && (
        <button type="button" className="button-secondary mt-4" onClick={onRetry}>
          <RotateCcw size={16} aria-hidden="true" /> Coba lagi
        </button>
      )}
    </div>
  );
}

export function Toast({
  tone = "success",
  children,
}: {
  tone?: "success" | "error" | "info";
  children: ReactNode;
}) {
  const tones = {
    success: "border-primary/25 bg-primary-soft/50 text-ink",
    error: "border-transparent bg-primary text-white",
    info: "border-line/60 bg-white text-ink",
  };
  return (
    <div className={`rounded-xl border px-4 py-3 text-sm font-medium shadow-sm ${tones[tone]}`} role="status" aria-live="polite">
      {children}
    </div>
  );
}
