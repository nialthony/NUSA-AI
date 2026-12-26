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
    <div className="min-h-screen lg:grid lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-slate-900 p-12 text-white lg:flex">
        <Link to="/" data-testid="login-logo" className="flex items-center gap-2.5">
          <NusaLogo className="h-10 w-10" />
          <span className="font-display text-lg font-semibold tracking-tight">TOMBOL RT09</span>
        </Link>
        <div>
          <p className="text-[11px] uppercase tracking-[0.22em] text-emerald-300">AI Community Operating System</p>
          <h1 className="mt-4 font-display text-4xl font-semibold leading-tight tracking-tight">
            Kelola lingkungan dengan data yang bisa dipercaya.
          </h1>
          <p className="mt-5 max-w-md text-sm leading-relaxed text-slate-300">
            Masuk untuk mengirim laporan, melihat transparansi kas, membaca pengumuman, atau mengelola operasional komunitas sesuai peran Anda.
          </p>
        </div>
        <p className="text-xs text-slate-400">Akses aman berbasis peran untuk warga dan pengurus.</p>
      </div>

      <div className="flex min-h-screen flex-col justify-center bg-[#FAFAFA] px-6 py-12 lg:px-16">
        <div className="mb-8 flex items-center justify-between lg:justify-end">
          <Link data-testid="login-back-link" to="/" className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-slate-900 lg:hidden">
            <ArrowLeft className="h-4 w-4" /> Beranda
          </Link>
          <ThemeToggle />
        </div>
        <div className="mx-auto w-full max-w-md">
          <h2 className="font-display text-3xl font-semibold tracking-tight">Masuk ke TOMBOL RT09</h2>
          <p className="mt-2 text-sm text-slate-500">Gunakan akun komunitas Anda atau masuk dengan Google.</p>
          {!BACKEND_CONFIGURED && (
            <p data-testid="login-backend-offline" role="alert" className="mt-4 rounded-lg bg-amber-50 px-3 py-2.5 text-sm leading-relaxed text-amber-800">{BACKEND_OFFLINE_MESSAGE}</p>
          )}

          {googleClientId && (
            <div className="mt-7">
              <div ref={googleButtonRef} className="flex min-h-10 justify-center" aria-label="Masuk dengan Google" />
              {googleLoading && <p className="mt-2 flex items-center justify-center gap-2 text-xs text-slate-500"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Memverifikasi akun Google...</p>}
            </div>
          )}

          <div className="my-7 flex items-center gap-3 text-xs text-slate-400">
            <span className="h-px flex-1 bg-slate-200" /> atau gunakan email <span className="h-px flex-1 bg-slate-200" />
          </div>

          <form onSubmit={submit} className="space-y-4">
            <div>
              <label htmlFor="email" className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-slate-500"><Mail className="h-3.5 w-3.5" /> Email</label>
              <input
                id="email" data-testid="login-email-input" type="email" value={email} autoComplete="email" required
                onChange={(e) => setEmail(e.target.value)} placeholder="nama@komunitas.id"
                className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-sm outline-none transition-colors focus:border-emerald-400 focus:ring-2 focus:ring-emerald-100"
              />
            </div>
            <div>
              <label htmlFor="password" className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-slate-500"><ShieldCheck className="h-3.5 w-3.5" /> Kata Sandi</label>
              <input
                id="password" data-testid="login-password-input" type="password" value={password} autoComplete="current-password" required
                onChange={(e) => setPassword(e.target.value)} placeholder="Masukkan kata sandi"
                className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-sm outline-none transition-colors focus:border-emerald-400 focus:ring-2 focus:ring-emerald-100"
              />
            </div>
            {error && <p data-testid="login-error" role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
            <button
              data-testid="login-submit-btn" type="submit" disabled={loading || googleLoading}
              className="flex w-full items-center justify-center gap-2 rounded-full bg-emerald-600 px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-emerald-700 active:scale-95 disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />} Masuk dengan Email
            </button>
          </form>

          {!googleClientId && (
            <p className="mt-6 flex items-start gap-2 rounded-lg bg-slate-100 px-3 py-2.5 text-xs leading-relaxed text-slate-600">
              <Chrome className="mt-0.5 h-4 w-4 shrink-0" /> Login Google belum diaktifkan oleh administrator. Anda tetap dapat masuk menggunakan akun email komunitas.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
