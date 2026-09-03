import { AlertCircle, AlertTriangle, X } from "lucide-react";
import {
  forwardRef,
  useEffect,
  useRef,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
} from "react";

const TACTILE =
  "transition-all duration-200 ease-out hover:scale-[0.98] hover:shadow-md active:scale-[0.95] active:shadow-lg";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  className = "",
}: {
  eyebrow?: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={`relative flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between ${className}`}
    >
      <div className="min-w-0 flex-1 space-y-1.5 sm:space-y-2">
        {eyebrow && (
          <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-primary">
            {eyebrow}
          </p>
        )}
        <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl lg:text-[32px] lg:leading-tight">
          {title}
        </h1>
        {description && (
          <div className="max-w-[65ch] text-sm leading-6 text-muted">
            {description}
          </div>
        )}
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2.5 pt-1 sm:pt-0">
          {actions}
        </div>
      )}
    </header>
  );
}

export function Card({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-line/50 bg-white p-5 sm:p-6 ${className}`}
    >
      {children}
    </section>
  );
}

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: "primary" | "secondary" | "danger" | "ghost";
  }
>(function Button(
  { variant = "primary", className = "", children, disabled, ...props },
  ref,
) {
  const variantStyles = {
    primary: `bg-primary text-white shadow-sm ${TACTILE}`,
    secondary: `border border-line bg-white text-ink shadow-sm hover:bg-black/[0.02] ${TACTILE}`,
    danger: `border border-primary bg-white text-primary shadow-sm hover:bg-primary/[0.06] ${TACTILE}`,
    ghost: `text-muted shadow-none hover:bg-black/[0.04] hover:text-ink hover:scale-[0.98] active:scale-[0.95]`,
  };

  return (
    <button
      ref={ref}
      disabled={disabled}
      className={`inline-flex min-h-[44px] items-center justify-center gap-2 whitespace-nowrap rounded-lg px-4 py-2.5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 ${variantStyles[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
});

export function Badge({
  tone = "neutral",
  children,
}: {
  tone?: "neutral" | "success" | "warning" | "error" | "info" | "primary";
  children: ReactNode;
}) {
  const toneStyles = {
    neutral: "border-line/60 bg-white text-muted",
    success: "border-transparent bg-primary-soft/70 text-ink",
    warning: "border-primary/30 bg-white text-ink",
    error: "border-transparent bg-primary text-white",
    info: "border-transparent bg-black/[0.05] text-ink",
    primary: "border-transparent bg-primary-soft text-ink",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2.5 py-0.5 text-[11px] font-bold tracking-tight ${toneStyles[tone]}`}
    >
      {children}
    </span>
  );
}

export function FormField({
  id,
  label,
  hint,
  error,
  required,
  children,
}: {
  id?: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="text-sm font-semibold text-ink">
          {label} {required && <span className="text-primary">*</span>}
        </label>
        {hint && (
          <span className="text-xs font-medium text-muted">{hint}</span>
        )}
      </div>
      {children}
      {error && (
        <p
          className="flex items-center gap-1.5 text-xs font-semibold text-primary"
          role="alert"
        >
          <AlertCircle size={13} className="shrink-0" />
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}

export function TextInput({
  className = "",
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={`flex min-h-[44px] w-full rounded-lg border border-line bg-white px-3.5 py-2.5 text-sm text-ink transition duration-150 placeholder:text-muted hover:border-muted/70 focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/10 disabled:cursor-not-allowed disabled:bg-black/[0.03] ${className}`}
      {...props}
    />
  );
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: "default" | "danger" | "warning";
  onConfirm: () => void;
  onClose: () => void;
  pending?: boolean;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Konfirmasi",
  cancelLabel = "Batal",
  tone = "default",
  onConfirm,
  onClose,
  pending = false,
}: ConfirmDialogProps) {
  const confirmRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    previousFocus.current = document.activeElement as HTMLElement | null;
    window.setTimeout(() => confirmRef.current?.focus(), 0);
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusable = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      previousFocus.current?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4"
      role="presentation"
      onMouseDown={() => !pending && onClose()}
    >
      <div
        ref={dialogRef}
        className="w-full max-w-md rounded-2xl border border-line/50 bg-white p-6 shadow-xl sm:p-7"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-dialog-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            {(tone === "warning" || tone === "danger") && (
              <div
                className={`grid h-10 w-10 shrink-0 place-items-center rounded-lg ${
                  tone === "danger"
                    ? "bg-primary text-white"
                    : "bg-primary-soft/70 text-primary"
                }`}
              >
                <AlertTriangle size={18} aria-hidden="true" />
              </div>
            )}
            <div>
              <h2
                id="confirm-dialog-title"
                className="pt-1.5 text-base font-extrabold tracking-tight text-ink sm:text-lg sm:pt-1"
              >
                {title}
              </h2>
            </div>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Tutup dialog">
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="mt-3 text-sm leading-relaxed text-muted">
          {description}
        </div>

        <div className="mt-6 flex flex-col-reverse gap-2.5 sm:flex-row sm:justify-end">
          <Button variant="secondary" type="button" onClick={onClose} disabled={pending}>
            {cancelLabel}
          </Button>
          <Button
            ref={confirmRef}
            variant={tone === "danger" ? "danger" : "primary"}
            type="button"
            onClick={onConfirm}
            disabled={pending}
          >
            {pending ? "Memproses…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
