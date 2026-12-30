import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Chrome, Loader2, Mail, ShieldCheck } from "lucide-react";
import { useAuth, homeFor } from "@/context/AuthContext";
import { api, errText, BACKEND_CONFIGURED, BACKEND_OFFLINE_MESSAGE } from "@/lib/api";
import { NusaLogo } from "@/components/Logo";
import { ThemeToggle } from "@/components/Shared";

function loadGoogleScript() {
  return new Promise((resolve, reject) => {
    if (window.google?.accounts?.id) return resolve();
    const existing = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
    if (existing) {
      existing.addEventListener("load", resolve, { once: true });
      existing.addEventListener("error", reject, { once: true });
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = resolve;
    script.onerror = reject;
    document.head.appendChild(script);
  });
}

export default function Login() {
  const { login, loginWithGoogle } = useAuth();
  const navigate = useNavigate();
  const googleButtonRef = useRef(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [googleClientId, setGoogleClientId] = useState("");
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/config")
      .then(({ data }) => setGoogleClientId(data.google_client_id || process.env.REACT_APP_GOOGLE_CLIENT_ID || ""))
      .catch(() => setGoogleClientId(process.env.REACT_APP_GOOGLE_CLIENT_ID || ""));
  }, []);

  useEffect(() => {
    if (!googleClientId || !googleButtonRef.current) return undefined;
    let cancelled = false;
    const callback = async (response) => {
      if (cancelled) return;
      setGoogleLoading(true);
      setError("");
      const result = await loginWithGoogle(response.credential);
      setGoogleLoading(false);
      if (result.ok) {
        toast.success(`Selamat datang, ${result.user.name}`);
        navigate(homeFor(result.user.role), { replace: true });
      } else {
        setError(result.error);
        toast.error(result.error);
      }
    };
    loadGoogleScript()
      .then(() => {
        if (cancelled || !window.google?.accounts?.id || !googleButtonRef.current) return;
        window.google.accounts.id.initialize({ client_id: googleClientId, callback });
        googleButtonRef.current.innerHTML = "";
        window.google.accounts.id.renderButton(googleButtonRef.current, {
          theme: "outline",
          size: "large",
          width: 400,
          text: "signin_with",
          shape: "pill",
        });
      })
      .catch(() => setError("Tombol Google gagal dimuat. Periksa koneksi atau konfigurasi Client ID."));
    return () => { cancelled = true; };
  }, [googleClientId, loginWithGoogle, navigate]);

  const submit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError("Email dan kata sandi wajib diisi.");
      return;
    }
    setLoading(true);
    setError("");
    const result = await login(email.trim(), password);
    setLoading(false);
    if (result.ok) {
      toast.success(`Selamat datang, ${result.user.name}`);
      navigate(homeFor(result.user.role), { replace: true });
    } else {
      setError(result.error);
      toast.error(result.error);
    }
  };

  return (
    <div className="min-h-screen bg-rt-paper font-body text-rt-ink lg:grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-rt-deep p-12 text-rt-ondeep lg:flex">
        <Link to="/" data-testid="login-logo" className="flex items-center gap-2.5">
          <NusaLogo className="h-10 w-10" />
          <span className="font-display text-lg font-semibold tracking-tight">TOMBOL RT09</span>
        </Link>
        <div>
          <p className="text-sm font-semibold text-rt-accent">Untuk warga dan pengurus RT 09</p>
          <h1 className="mt-4 max-w-[16ch] font-display text-5xl font-bold leading-[1.05] tracking-tight">
            Di sini warga melapor dan pengurus mencatat
          </h1>
          <p className="mt-5 max-w-[46ch] text-base leading-relaxed text-rt-ondeep2">
            Warga bisa mengirim laporan dan melihat catatan kas. Pengurus masuk dengan akun yang sama untuk menindaklanjuti laporan dan memasang pengumuman.
          </p>
        </div>
        <div>
          <img src={`${process.env.PUBLIC_URL || ""}/hero-sawah.webp`} alt="Sawah terasering hijau dengan gunung berkabut di pagi hari" className="h-44 w-full rounded-2xl object-cover object-[center_38%]" />
          <p className="mt-4 text-xs text-rt-ondeep2">Yang bisa dibuka tiap akun mengikuti perannya, warga atau pengurus.</p>
        </div>
      </div>

      <div className="flex min-h-screen flex-col justify-center px-6 py-12 lg:px-16">
        <div className="mb-8 flex items-center justify-between lg:justify-end">
          <Link data-testid="login-back-link" to="/" className="inline-flex items-center gap-2 text-sm font-medium text-rt-muted hover:text-rt-heading lg:hidden">
            <ArrowLeft className="h-4 w-4" /> Beranda
          </Link>
          <ThemeToggle />
        </div>
        <div className="mx-auto w-full max-w-md">
          <h2 className="font-display text-4xl font-bold tracking-tight text-rt-heading">Masuk ke TOMBOL RT09</h2>
          <p className="mt-2 text-sm text-rt-muted">{googleClientId ? "Masuk pakai Google atau email yang sudah didaftarkan." : "Masuk pakai email yang sudah didaftarkan pengurus."}</p>
          {!BACKEND_CONFIGURED && (
            <p data-testid="login-backend-offline" role="alert" className="mt-4 rounded-xl bg-rt-warnbg px-3 py-2.5 text-sm leading-relaxed text-rt-warnink">{BACKEND_OFFLINE_MESSAGE}</p>
          )}

          {googleClientId && (
            <div className="mt-7">
              <div ref={googleButtonRef} className="flex min-h-10 justify-center" aria-label="Masuk dengan Google" />
              {googleLoading && <p className="mt-2 flex items-center justify-center gap-2 text-xs text-rt-muted"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Memverifikasi akun Google…</p>}
            </div>
          )}

          <div className="my-7 flex items-center gap-3 text-xs text-rt-muted">
            <span className="h-px flex-1 bg-rt-rule" /> atau pakai email <span className="h-px flex-1 bg-rt-rule" />
          </div>

          <form onSubmit={submit} className="space-y-4">
            <div>
              <label htmlFor="email" className="flex items-center gap-1.5 text-sm font-medium text-rt-ink2"><Mail className="h-3.5 w-3.5" /> Email</label>
              <input
                id="email" data-testid="login-email-input" type="email" value={email} autoComplete="email" required
                onChange={(e) => setEmail(e.target.value)} placeholder="nama@komunitas.id"
                className="mt-1.5 w-full rounded-xl border border-rt-rule bg-rt-paper px-3.5 py-3 text-base outline-none transition-colors focus:border-rt-heading2 focus:ring-2 focus:ring-rt-limesoft"
              />
            </div>
            <div>
              <label htmlFor="password" className="flex items-center gap-1.5 text-sm font-medium text-rt-ink2"><ShieldCheck className="h-3.5 w-3.5" /> Kata Sandi</label>
              <input
                id="password" data-testid="login-password-input" type="password" value={password} autoComplete="current-password" required
                onChange={(e) => setPassword(e.target.value)} placeholder="Kata sandi akun Anda"
                className="mt-1.5 w-full rounded-xl border border-rt-rule bg-rt-paper px-3.5 py-3 text-base outline-none transition-colors focus:border-rt-heading2 focus:ring-2 focus:ring-rt-limesoft"
              />
            </div>
            {error && <p data-testid="login-error" role="alert" className="rounded-xl bg-rt-errorbg px-3 py-2 text-sm text-rt-errorink">{error}</p>}
            <button
              data-testid="login-submit-btn" type="submit" disabled={loading || googleLoading}
              className="flex w-full items-center justify-center gap-2 rounded-full bg-rt-deep px-5 py-3 text-sm font-bold text-rt-ondeep transition-colors hover:bg-rt-deep2 active:scale-95 disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />} Masuk
            </button>
          </form>

          {!googleClientId && (
            <p className="mt-6 flex items-start gap-2 rounded-xl bg-rt-paper2 px-3 py-2.5 text-xs leading-relaxed text-rt-ink2">
              <Chrome className="mt-0.5 h-4 w-4 shrink-0" /> Masuk pakai Google belum dibuka pengurus. Pakai email saja dulu.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
