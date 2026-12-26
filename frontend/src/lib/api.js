import axios from "axios";

const configuredBackend = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
// GitHub Pages only serves static files: without REACT_APP_BACKEND_URL there is
// no API behind this origin, so say so plainly instead of calling /api on Pages.
export const BACKEND_CONFIGURED = Boolean(configuredBackend) || !window.location.hostname.endsWith(".github.io");
const backendUrl = configuredBackend || window.location.origin;
export const API = `${backendUrl}/api`;
export const BACKEND_OFFLINE_MESSAGE =
  "Backend TOMBOL RT09 belum terhubung ke situs ini. Halaman ini hanya tampilan statis; login dan data warga aktif setelah backend dideploy terpisah.";

export const api = axios.create({
  baseURL: API,
  withCredentials: true,
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  if (!BACKEND_CONFIGURED) return Promise.reject(new Error(BACKEND_OFFLINE_MESSAGE));
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error?.response?.status === 401 && !window.location.pathname.endsWith("/login")) {
      window.dispatchEvent(new CustomEvent("nusa:session-expired"));
    }
    return Promise.reject(error);
  },
);

export function errText(e) {
  const d = e?.response?.data?.detail;
  if (!d) return e?.message || "Terjadi kesalahan. Coba lagi.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  return String(d);
}

export const rupiah = (v) =>
  "Rp " + Math.round(Math.abs(v || 0)).toLocaleString("id-ID");

export const tanggal = (iso) =>
  new Date(iso).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" });

export const bulanLabel = (m) => {
  const [y, mm] = m.split("-");
  return new Date(Number(y), Number(mm) - 1, 1).toLocaleDateString("id-ID", { month: "short", year: "2-digit" });
};

export const STATUS_STYLE = {
  Terkirim: "bg-slate-100 text-slate-700",
  Ditinjau: "bg-amber-100 text-amber-800",
  Ditangani: "bg-blue-100 text-blue-800",
  Selesai: "bg-emerald-100 text-emerald-800",
  Ditolak: "bg-rose-100 text-rose-800",
};

export const SEVERITY_STYLE = {
  HIGH: "bg-rose-100 text-rose-700",
  MEDIUM: "bg-amber-100 text-amber-800",
  LOW: "bg-slate-100 text-slate-600",
};

export const KATEGORI = ["Infrastruktur", "Sampah", "Penerangan", "Drainase", "Keamanan", "Lingkungan", "Lainnya"];
export const KATEGORI_KAS = ["Iuran Warga", "Infrastruktur", "Kebersihan", "Keamanan", "Kegiatan", "Utilitas", "Bantuan Sosial", "Lainnya"];
