import { Link2, LogOut, Mail, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Button, Card } from "../../shared/components/ui";
import type { TelegramAccountStatus } from "../../shared/types/domain";
import { nameInitials } from "../../shared/lib/name";
import { useAuth } from "../auth/AuthContext";
import { authService } from "../auth/auth.service";
import { SitaBotConnect } from "../auth/SitaBotConnect";
import { telegramService } from "../integrations/telegram/telegram.service";
import { telegramBotUrl } from "../../shared/config/product";

export function LecturerProfilePage() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [telegram, setTelegram] = useState<TelegramAccountStatus>({ status: "not_linked" });

  useEffect(() => {
    void telegramService.getStatus().then(setTelegram);
  }, []);

  const handleSignOut = async () => {
    await signOut();
    navigate("/login", { replace: true });
  };

  const initials = user ? nameInitials(user.name) : "?";

  return (
    <div className="mx-auto flex max-w-lg flex-col items-center space-y-5 text-center">
      <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
        Profile
      </h1>

      <div
        className="grid h-20 w-20 place-items-center rounded-full bg-primary text-2xl font-black text-white shadow-md shadow-primary/30"
        aria-hidden="true"
      >
        {initials}
      </div>

      <Card className="w-full">
        <h2 className="text-[11px] font-bold uppercase tracking-wider text-muted">
          Identitas
        </h2>
        <dl className="mt-4 space-y-4">
          <div>
            <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Nama lengkap &amp; gelar
            </dt>
            <dd className="mt-1 text-lg font-extrabold text-ink">{user?.name}</dd>
          </div>
          <div>
            <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Email
            </dt>
            <dd className="mt-1 font-semibold text-ink">{user?.email}</dd>
          </div>
          <div>
            <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Fakultas
            </dt>
            <dd className="mt-1 font-semibold text-ink">{user?.faculty}</dd>
          </div>
          <div>
            <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Program studi
            </dt>
            <dd className="mt-1 font-semibold text-ink">{user?.studyProgram ?? "Belum diisi"}</dd>
          </div>
        </dl>
      </Card>

      <Card className="w-full">
        <h2 className="text-[11px] font-bold uppercase tracking-wider text-muted">
          Koneksi Akun
        </h2>
        <div className="mt-4 space-y-4">
          <section className="w-full rounded-xl border border-line/40 bg-black/[0.02] p-4 text-left">
            <div className="flex items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-primary-soft/60 text-primary">
                  <Mail size={18} aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-bold text-ink">Akun Google</p>
                  <p className="mt-0.5 truncate text-xs text-muted">
                    {user?.googleEmail ?? "Belum terhubung"}
                  </p>
                </div>
              </div>
              <Badge tone={user?.googleEmail ? "success" : "warning"}>
                {user?.googleEmail ? "Terhubung" : "Belum terhubung"}
              </Badge>
            </div>
            {!user?.googleEmail && (
              <Button
                className="mt-4 w-full"
                onClick={() => authService.startGoogleLogin("/profile")}
              >
                <Link2 size={16} aria-hidden="true" /> Hubungkan Akun Google
              </Button>
            )}
          </section>

          <section className="w-full rounded-xl border border-line/40 bg-black/[0.02] p-4 text-left">
            <div className="flex items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-primary-soft/60 text-primary">
                  <Send size={18} aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-bold text-ink">Bot Telegram</p>
                  <p className="mt-0.5 truncate text-xs text-muted">
                    {telegram.telegramUsername ? `@${telegram.telegramUsername}` : "Belum ditautkan"}
                  </p>
                </div>
              </div>
              <Badge tone={telegram.status === "linked" ? "success" : "warning"}>
                {telegram.status === "linked" ? "Terhubung" : "Belum terhubung"}
              </Badge>
            </div>
            {telegram.status === "linked" ? (
              <a href={telegramBotUrl} target="_blank" rel="noreferrer" className="mt-4 block">
                <Button className="w-full">
                  <Link2 size={16} aria-hidden="true" />
                  Buka Bot Telegram
                </Button>
              </a>
            ) : (
              <div className="mt-4">
                {/* Challenge dibuat dalam keadaan login, jadi backend menautkan
                    Telegram langsung ke akun ini tanpa membuat session baru. */}
                <SitaBotConnect
                  idleLabel="Sambungkan ke SiTa Bot Telegram"
                  onLinked={() => void telegramService.getStatus().then(setTelegram)}
                />
              </div>
            )}
          </section>
        </div>
      </Card>

      <Card className="w-full">
        <h2 className="text-[11px] font-bold uppercase tracking-wider text-muted">Sesi</h2>
        <p className="mt-1 text-sm leading-6 text-muted">
          Keluar dari akun SiTa pada perangkat ini.
        </p>
        <Button variant="danger" className="mt-4 w-full" onClick={() => void handleSignOut()}>
          <LogOut size={16} aria-hidden="true" /> Keluar
        </Button>
      </Card>
    </div>
  );
}