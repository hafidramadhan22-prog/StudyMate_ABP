import { AlertTriangle, LoaderCircle, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "../../shared/components/ui";
import type { User } from "../../shared/types/domain";
import { authService } from "./auth.service";

const POLL_MS = 3000;
const MAX_POLLS = 40; // ±2 menit, lalu berhenti dengan pesan.

/**
 * Satu alur untuk dua halaman: masuk lewat SiTa Bot Telegram (LoginPage) dan
 * menautkan akun dari profil. Web membuat challenge lalu membuka t.me/<bot>?start=web_<token>;
 * identitasnya dibuktikan bot sistem sidang (apps/api/app/login_web.py), bukan di sini.
 *
 * Dua mode lewat callback yang diberikan pemanggil:
 *  - login : onAuthenticated dipanggil -> session cookie sudah terpasang oleh complete
 *  - link  : onLinked dipanggil        -> akun sudah tertaut tanpa session baru,
 *    karena challenge dibuat dalam keadaan login sehingga terbinding ke akun itu
 */
export function SitaBotConnect({
  idleLabel,
  variant = "secondary",
  onAuthenticated,
  onLinked,
}: {
  idleLabel: string;
  variant?: "primary" | "secondary";
  onAuthenticated?: (user: User) => void;
  onLinked?: () => void;
}) {
  const [phase, setPhase] = useState<"idle" | "waiting">("idle");
  const [error, setError] = useState<string | null>(null);
  const botUrlRef = useRef<string | null>(null);
  const tokenRef = useRef<string>("");
  const timerRef = useRef<number | null>(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  // Bersihkan interval kalau halaman ditinggal di tengah menunggu.
  useEffect(() => stopPolling, [stopPolling]);

  const bukaBot = () => {
    if (botUrlRef.current) window.open(botUrlRef.current, "_blank", "noopener");
  };

  const batalkan = () => {
    stopPolling();
    setPhase("idle");
  };

  const mulai = async () => {
    setError(null);
    try {
      const challenge = await authService.startSitaLogin();
      tokenRef.current = challenge.browserToken;
      botUrlRef.current = challenge.botUrl;
      window.open(challenge.botUrl, "_blank", "noopener");
      setPhase("waiting");

      let polls = 0;
      let sibuk = false; // cegah dua polling bertumpuk bila satu masih berjalan
      stopPolling();
      timerRef.current = window.setInterval(() => {
        polls += 1;
        if (sibuk) return;
        sibuk = true;
        void authService
          .pollSitaLogin(tokenRef.current)
          .then(async (state) => {
            if (state.status === "verified") {
              stopPolling();
              if (onAuthenticated) {
                // Mode masuk: tukar hasil verifikasi menjadi session cookie.
                const user = await authService.completeSitaLogin(tokenRef.current);
                setPhase("idle");
                onAuthenticated(user);
              } else {
                // Mode taut: backend sudah menautkan saat verify (challenge terbinding).
                setPhase("idle");
                onLinked?.();
              }
            } else if (state.status === "expired" || polls >= MAX_POLLS) {
              stopPolling();
              setPhase("idle");
              setError(
                state.status === "expired"
                  ? "Waktu masuk lewat bot sudah habis. Coba lagi."
                  : "Bot belum dikonfirmasi juga. Coba lagi bila masih ingin masuk lewat Telegram.",
              );
            }
          })
          .catch((caught: unknown) => {
            stopPolling();
            setPhase("idle");
            setError(
              caught instanceof Error ? caught.message : "Pemeriksaan status belum berhasil.",
            );
          })
          .finally(() => {
            sibuk = false;
          });
      }, POLL_MS);
    } catch (caught: unknown) {
      setPhase("idle");
      setError(caught instanceof Error ? caught.message : "SiTa Bot belum dapat dihubungi.");
    }
  };

  return (
    <div>
      <Button
        type="button"
        variant={variant}
        className="w-full"
        onClick={() => void mulai()}
        disabled={phase === "waiting"}
      >
        {phase === "waiting" ? (
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          <Send size={16} aria-hidden="true" />
        )}
        {phase === "waiting" ? "Menunggu konfirmasi di bot…" : idleLabel}
      </Button>

      {phase === "waiting" && (
        <div className="mt-3 rounded-xl bg-primary-soft/30 p-3.5 text-left">
          <p className="text-xs font-semibold leading-5 text-ink">
            Tab baru ke SiTa Bot Telegram sudah dibuka. Ketuk <strong>Start</strong> di sana;
            halaman ini melanjutkan sendiri begitu bot mengenali Anda.
          </p>
          <div className="mt-2.5 flex flex-wrap gap-2">
            <Button variant="secondary" className="min-h-0 px-3 py-1.5 text-xs" onClick={bukaBot}>
              Buka bot lagi
            </Button>
            <Button variant="ghost" className="min-h-0 px-3 py-1.5 text-xs" onClick={batalkan}>
              Batal
            </Button>
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-xl border border-primary/30 bg-primary-soft/30 p-3 text-xs font-semibold text-ink"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
