import { IdCard, KeyRound, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { BrandLogo } from "../../shared/components/BrandLogo";
import { Toast } from "../../shared/components/feedback";
import { Button, FormField, TextInput } from "../../shared/components/ui";
import { useAuth } from "./AuthContext";
import { authService } from "./auth.service";

type Step = "code" | "confirm" | "otp" | "done";

function safeReturnTo(value: string | null): string {
  return value?.startsWith("/") && !value.startsWith("//") ? value : "/";
}

export function BridgePage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { refreshSession } = useAuth();
  const params = new URLSearchParams(location.search);
  const googleEmail = params.get("googleEmail") ?? "";
  const googleSub = params.get("googleSub") ?? "";
  const returnTo = safeReturnTo(params.get("returnTo"));

  const [step, setStep] = useState<Step>("code");
  const [dosenCode, setDosenCode] = useState("");
  const [dosenName, setDosenName] = useState("");
  const [maskedEmail, setMaskedEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  if (!googleSub || !googleEmail) {
    return <Navigate to="/login" replace />;
  }

  const handleCodeSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    setNotice(null);
    try {
      const identity = await authService.linkStart({ googleSub, googleEmail, dosenCode });
      setDosenName(identity.name);
      setMaskedEmail(identity.maskedEmail);
      setStep("confirm");
    } catch (caught) {
      setNotice(caught instanceof Error ? caught.message : "Kode dosen belum dapat diverifikasi.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSendOtp = async () => {
    setSubmitting(true);
    setNotice(null);
    try {
      const result = await authService.linkSendOtp({ googleSub, googleEmail, dosenCode });
      setMaskedEmail(result.maskedEmail);
      setStep("otp");
    } catch (caught) {
      setNotice(caught instanceof Error ? caught.message : "Kode verifikasi belum dapat dikirim.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOtpSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    setNotice(null);
    try {
      await authService.linkVerify({ googleSub, otp });
      await refreshSession();
      setStep("done");
    } catch (caught) {
      setNotice(caught instanceof Error ? caught.message : "Kode verifikasi belum dapat diverifikasi.");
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
            Hubungkan akun Google
          </h1>
          <p className="mt-2 text-center text-sm leading-6 text-muted">
            {googleEmail || "Alamat Google tidak terbaca"}
          </p>

          {step === "done" ? (
            <div className="mt-6">
              <Toast tone="success">Akun Google berhasil dihubungkan. Mengarahkan ke ruang kerja…</Toast>
            </div>
          ) : (
            <>
              {step === "code" && (
                <form className="mt-6 space-y-4" onSubmit={(event) => void handleCodeSubmit(event)}>
                  <div className="rounded-xl bg-primary-soft/30 p-4">
                    <p className="text-sm leading-6 text-muted">
                      Hmm, sepertinya kami belum tahu kamu siapa. Bisa kasih tahu{" "}
                      <span className="font-bold text-ink">kode dosen</span> kamu?
                    </p>
                  </div>
                  <FormField label="Kode dosen" hint="3 karakter" required>
                    <TextInput
                      aria-label="Kode dosen"
                      name="dosenCode"
                      value={dosenCode}
                      onChange={(event) => setDosenCode(event.target.value.toUpperCase().slice(0, 3))}
                      placeholder="Misal: DSA"
                      maxLength={3}
                      required
                    />
                  </FormField>
                  <Button type="submit" disabled={submitting || dosenCode.length !== 3}>
                    Lanjut
                  </Button>
                </form>
              )}

              {step === "confirm" && (
                <div className="mt-6 space-y-4">
                  <div className="rounded-xl bg-primary-soft/30 p-4">
                    <div className="flex items-start gap-3">
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white text-primary ring-1 ring-line">
                        <IdCard size={17} aria-hidden="true" />
                      </span>
                      <p className="text-sm leading-6 text-ink">
                        Berdasarkan database kami, kamu adalah{" "}
                        <span className="font-bold">{dosenName}</span>, benar? Kalau benar,
                        kami akan kirim verifikasi ke{" "}
                        <span className="font-bold">{maskedEmail}</span>.
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-3">
                    <Button onClick={() => void handleSendOtp()} disabled={submitting}>
                      <ShieldCheck size={17} /> Ya, itu saya
                    </Button>
                    <Button variant="secondary" onClick={() => setStep("code")} disabled={submitting}>
                      Ubah kode
                    </Button>
                  </div>
                </div>
              )}

              {step === "otp" && (
                <form className="mt-6 space-y-4" onSubmit={(event) => void handleOtpSubmit(event)}>
                  <div className="flex items-start gap-3 rounded-xl bg-primary-soft/30 p-4">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white text-primary ring-1 ring-line">
                      <KeyRound size={17} aria-hidden="true" />
                    </span>
                    <p className="text-sm leading-6 text-muted">
                      Kode verifikasi sudah dikirim ke <span className="font-bold text-ink">{maskedEmail}</span>.
                      Masukkan kode 6 digit (berlaku 5 menit).
                    </p>
                  </div>
                  <FormField label="Kode verifikasi" required>
                    <TextInput
                      aria-label="Kode verifikasi"
                      name="otp"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={otp}
                      onChange={(event) => setOtp(event.target.value.replace(/\D/g, "").slice(0, 6))}
                      placeholder="000000"
                      maxLength={6}
                      required
                    />
                  </FormField>
                  <Button type="submit" disabled={submitting || otp.length !== 6}>
                    Verifikasi
                  </Button>
                </form>
              )}

              {notice && (
                <p className="mt-5 rounded-xl border border-primary/30 bg-primary-soft/30 p-3 text-sm font-semibold text-ink" role="alert">
                  {notice}
                </p>
              )}
            </>
          )}
        </div>
        <p className="mt-5 text-center text-xs leading-5 text-muted">
          {step === "done" ? (
            <button type="button" className="font-bold text-primary underline underline-offset-2" onClick={() => navigate(returnTo, { replace: true })}>
              Lanjut ke ruang kerja
            </button>
          ) : (
            "Kode dosen dan email verifikasi tidak pernah dikirim ke Google."
          )}
        </p>
      </div>
    </main>
  );
}
