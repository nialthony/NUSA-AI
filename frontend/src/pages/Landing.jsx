import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { Link } from "react-router-dom";
import { ArrowRight, Camera, Sparkles, Activity, Wallet, FileBarChart, MessageSquareOff, FileSpreadsheet, ClipboardList, Check, Megaphone, Accessibility, Menu, X } from "lucide-react";
import { api, BACKEND_CONFIGURED } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { NusaLogo } from "@/components/Logo";
import { ThemeToggle } from "@/components/Shared";

gsap.registerPlugin(ScrollTrigger);

const FEATURES = [
  { icon: Camera, title: "Laporan Cukup Pakai Foto", desc: "Lihat jalan rusak, sampah menumpuk, atau lampu jalan mati? Foto saja dari ponsel. Sistem membantu memilah jenis laporan dan seberapa mendesaknya untuk pengurus." },
  { icon: Sparkles, title: "Asisten Warga", desc: "Bingung soal jadwal ronda, iuran, atau pengumuman terakhir? Tanya saja. Jawabannya diambil dari data dan pengumuman RT kita sendiri." },
  { icon: Activity, title: "Kondisi Lingkungan", desc: "Skor sederhana dari 0 sampai 100 yang merangkum keadaan lingkungan: laporan warga yang masih terbuka, keamanan, kebersihan, kas, dan partisipasi warga. Makin tinggi, makin baik." },
  { icon: Wallet, title: "Kas Terbuka untuk Warga", desc: "Uang masuk dan uang keluar tercatat rapi dan bisa dilihat semua warga. Tidak ada lagi tebak-tebakan soal kas RT." },
  { icon: FileBarChart, title: "Laporan Bulanan Siap Rapat", desc: "Rekap kegiatan dan keuangan tersusun otomatis setiap bulan, siap dibacakan saat pertemuan warga." },
];

const PROBLEMS = [
  { icon: MessageSquareOff, t: "Info tenggelam di grup chat", d: "Pengumuman penting kalah cepat oleh ratusan pesan. Laporan warga pun ikut hilang sebelum sempat ditangani." },
  { icon: ClipboardList, t: "Catatan hanya di buku tulis", d: "Begitu pengurus berganti, riwayat laporan dan keputusan ikut hilang. Pengurus baru terpaksa mulai dari nol lagi." },
  { icon: FileSpreadsheet, t: "Kas sulit dicek warga", d: "Pembukuan manual di kertas atau spreadsheet membuat warga bertanya-tanya, dan pengurus lelah menjawab satu per satu." },
];

const NAV = [
  ["Beranda", "#beranda"],
  ["Masalah", "#masalah"],
  ["Layanan", "#solusi"],
  ["Transparansi", "#fitur"],
  ["Kabar Warga", "#angka"],
];

const TICKER = [
  "Selamat datang di TOMBOL RT09, rumah online warga kita",
  "Ada drainase mampet atau lampu jalan mati? Laporkan cukup pakai foto",
  "Kas RT terbuka untuk semua warga, silakan dicek kapan saja",
  "Pengumuman dan info kegiatan warga ada di sini, tidak tenggelam di grup chat",
];

export default function Landing() {
  const { config } = useAuth();
  const [stats, setStats] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [bigText, setBigText] = useState(false);
  const rootRef = useRef(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    const ctx = gsap.context(() => {
      // Hero masuk bertahap: teks, tombol, lalu kartu statistik.
      gsap.timeline({ defaults: { ease: "power3.out" } })
        .from(".gs-hero-item", { y: 28, opacity: 0, duration: 0.8, stagger: 0.12 })
        .from(".gs-stat-card", { y: 20, opacity: 0, duration: 0.6, stagger: 0.09 }, "-=0.45");
      // Parallax halus pada foto hero saat halaman digulir.
      gsap.fromTo(".gs-hero-img", { yPercent: -6 }, {
        yPercent: 6, ease: "none",
        scrollTrigger: { trigger: ".gs-hero", start: "top top", end: "bottom top", scrub: true },
      });
      // Section dan kartu muncul saat masuk layar.
      gsap.utils.toArray(".gs-reveal").forEach((el) => {
        gsap.from(el, {
          y: 32, opacity: 0, duration: 0.7, ease: "power3.out",
          scrollTrigger: { trigger: el, start: "top 88%", once: true },
        });
      });
      // Batang grafik kondisi lingkungan tumbuh dari bawah.
      gsap.from(".gs-bar", {
        scaleY: 0, transformOrigin: "bottom", duration: 0.7, ease: "power3.out", stagger: 0.06,
        scrollTrigger: { trigger: ".gs-bars", start: "top 88%", once: true },
      });
    }, rootRef);
    return () => ctx.revert();
  }, []);

  useEffect(() => {
    api.get("/public/stats").then(({ data }) => setStats(data)).catch(() => setStats(null));
  }, []);

  const statCards = [
    ["Warga Terdata", stats ? stats.residents.toLocaleString("id-ID") : "—"],
    ["Kepala Keluarga", stats ? stats.households : "—"],
    ["Laporan Terbuka", stats ? stats.open_reports : "—"],
    ["Kondisi Lingkungan", stats ? `${stats.pulse}/100` : "—"],
  ];

  return (
    <div ref={rootRef} id="beranda" className={`min-h-screen bg-[#F4F7F0] text-[#14231A] ${bigText ? "text-[112.5%]" : ""}`}>
      {/* Ticker pengumuman */}
      <div className="bg-[#0B3D2E] text-emerald-50">
        <div className="mx-auto flex max-w-7xl items-center gap-3 overflow-hidden px-5 py-1.5 text-[11px] sm:text-xs">
          <span className="inline-flex shrink-0 items-center gap-1.5 font-semibold uppercase tracking-wider text-lime-300">
            <Megaphone className="h-3.5 w-3.5" /> Pengumuman
          </span>
          <div className="relative flex-1 overflow-hidden [mask-image:linear-gradient(to_right,transparent,black_4%,black_96%,transparent)]">
            <div className="ticker-track flex w-max items-center gap-10 whitespace-nowrap">
              {[...TICKER, ...TICKER].map((t, i) => (
                <span key={i} className="inline-flex items-center gap-10">
                  {t} <span className="h-1 w-1 rounded-full bg-lime-300" />
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Navigasi */}
      <header className="sticky top-0 z-50 border-b border-emerald-900/10 bg-white/90 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-3">
          <Link to="/" data-testid="landing-logo" className="flex items-center gap-2.5">
            <NusaLogo className="h-10 w-10" />
            <span className="leading-tight">
              <span className="block font-display text-base font-bold tracking-tight text-[#0B3D2E]">TOMBOL RT09</span>
              <span className="block text-[11px] text-slate-500">{config.community}{config.village ? ` · ${config.village}` : ""}</span>
            </span>
          </Link>
          <nav className="hidden items-center gap-1 lg:flex" aria-label="Utama">
            {NAV.map(([label, href], i) => (
              <a
                key={label}
                href={href}
                data-testid={`landing-nav-${i}`}
                className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors ${
                  i === 0 ? "bg-lime-300 text-[#0B3D2E]" : "text-slate-700 hover:bg-emerald-50 hover:text-[#0B3D2E]"
                }`}
              >
                {label}
              </a>
            ))}
            <Link data-testid="landing-about-link" to="/about" className="rounded-full px-3.5 py-1.5 text-sm font-medium text-slate-700 transition-colors hover:bg-emerald-50 hover:text-[#0B3D2E]">
              Tentang
            </Link>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link data-testid="landing-login-btn" to="/login" className="rounded-full bg-[#0B3D2E] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#0E4D3A] active:scale-95">
              Masuk
            </Link>
            <button
              type="button"
              aria-label={menuOpen ? "Tutup menu" : "Buka menu"}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((v) => !v)}
              className="grid h-9 w-9 place-items-center rounded-full border border-emerald-900/15 text-[#0B3D2E] lg:hidden"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>
        {menuOpen && (
          <nav className="border-t border-emerald-900/10 bg-white px-5 py-3 lg:hidden" aria-label="Menu seluler">
            {NAV.map(([label, href]) => (
              <a key={label} href={href} onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-emerald-50">
                {label}
              </a>
            ))}
            <Link to="/about" onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-emerald-50">
              Tentang
            </Link>
          </nav>
        )}
      </header>

      {/* Hero */}
      <section className="gs-hero relative isolate overflow-hidden bg-[#0B3D2E]">
        <img
          src={`${process.env.PUBLIC_URL || ""}/hero-sawah.webp`}
          alt="Sawah terasering hijau dengan gunung berkabut di pagi hari"
          className="gs-hero-img absolute left-0 top-[-8%] h-[116%] w-full object-cover object-[center_38%]"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#06231A]/85 via-[#06231A]/25 to-transparent" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#06231A]/55 via-transparent to-transparent" />

        <div className="relative mx-auto flex min-h-[560px] max-w-7xl flex-col px-5 pb-14 pt-8 md:min-h-[640px]">
          {/* Kartu statistik melayang */}
          <div data-testid="hero-stats" className="ml-auto grid grid-cols-2 gap-2.5 sm:flex sm:gap-3">
            {statCards.map(([label, value]) => (
              <div key={label} className="gs-stat-card min-w-[118px] rounded-2xl bg-white/95 px-4 py-3 shadow-lg shadow-black/20 backdrop-blur">
                <p className="font-display text-2xl font-bold leading-none text-[#0B3D2E]">{value}</p>
                <p className="mt-1.5 text-[11px] font-medium text-slate-500">{label}</p>
              </div>
            ))}
          </div>
          <p className="mt-2 text-right text-[11px] font-medium text-white/85">
            {stats ? "Angka terbaru dari data RT" : "Contoh tampilan"}
          </p>

          <div className="mt-auto max-w-2xl pt-10">
            <p className="gs-hero-item text-xs font-semibold uppercase tracking-[0.18em] text-lime-300">
              {config.community}{config.village ? ` · ${config.village}` : " · Untuk warga, oleh warga"}
            </p>
            <h1 className="gs-hero-item mt-3 font-display text-4xl font-bold leading-[1.05] tracking-tight text-white drop-shadow-sm sm:text-5xl lg:text-6xl">
              RT guyub, urusan warga jadi mudah
            </h1>
            <p className="gs-hero-item mt-4 max-w-xl text-base leading-relaxed text-emerald-50/95">
              Ada masalah di lingkungan? Laporkan cukup dengan foto. Mau mengecek kas,
              membaca pengumuman, atau melihat jadwal kegiatan? Semua ada di sini, terbuka untuk semua warga.
            </p>
            <div className="gs-hero-item mt-7 flex flex-wrap gap-3">
              <Link data-testid="hero-demo-btn" to="/login" className="inline-flex items-center gap-2 rounded-full bg-lime-400 px-6 py-3 text-sm font-bold text-[#0B3D2E] shadow-lg shadow-black/20 transition-colors hover:bg-lime-300 active:scale-95">
                Masuk ke Layanan Warga <ArrowRight className="h-4 w-4" />
              </Link>
              <a data-testid="hero-how-btn" href="#solusi" className="inline-flex items-center gap-2 rounded-full bg-white px-6 py-3 text-sm font-bold text-[#0B3D2E] shadow-lg shadow-black/20 transition-colors hover:bg-emerald-50">
                Lihat Cara Kerjanya
              </a>
            </div>
            {!BACKEND_CONFIGURED && (
              <p data-testid="backend-offline-note" className="mt-6 max-w-xl rounded-xl bg-amber-50/95 px-4 py-3 text-sm leading-relaxed text-amber-800">
                Halaman contoh: data dan login belum tersambung ke sistem RT, jadi angka di sini hanya contoh tampilan.
              </p>
            )}
            <div className="gs-hero-item mt-6 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs font-medium text-white/90">
              {["Tidak perlu instal aplikasi", "Bisa dibuka dari ponsel", "Gratis untuk warga"].map((t) => (
                <span key={t} className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-lime-300" /> {t}</span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Wawasan AI */}
      <section className="bg-[#F4F7F0] py-10">
        <div className="mx-auto max-w-7xl px-5">
          <div data-testid="hero-preview" className="gs-reveal flex flex-col gap-4 rounded-3xl bg-[#0B3D2E] p-6 text-white shadow-lg md:flex-row md:items-center md:justify-between md:p-8">
            <div>
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-lime-300">
                <Sparkles className="h-3.5 w-3.5" /> Catatan untuk pengurus
              </p>
              <p className="mt-2 max-w-2xl text-base leading-relaxed">
                Laporan soal drainase sedang naik. Ada baiknya saluran air dicek minggu ini, sebelum hujan deras datang.
              </p>
            </div>
            <div className="flex items-center gap-5">
              <div>
                <p className="text-[11px] uppercase tracking-wider text-emerald-200/80">Kondisi Lingkungan</p>
                <p className="font-display text-5xl font-bold leading-none">{stats ? stats.pulse : "—"}<span className="text-xl font-semibold text-emerald-200/80">/100</span></p>
                <p className="mt-1 max-w-[180px] text-[11px] leading-snug text-emerald-100/70">Skor dari laporan yang masih terbuka, keamanan, kebersihan, dan partisipasi warga.</p>
              </div>
              <div className="gs-bars flex h-20 items-end gap-1.5" aria-hidden="true">
                {[62, 70, 66, 78, 74, 82, 79, 87].map((h, i) => (
                  <div key={i} className="gs-bar w-2.5 rounded-t bg-lime-400/90" style={{ height: `${h}%` }} />
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="masalah" className="scroll-mt-20 border-b border-emerald-900/10 bg-white py-20">
        <div className="mx-auto max-w-7xl px-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-emerald-700">Yang sering terjadi</p>
          <h2 className="gs-reveal mt-2 max-w-2xl font-display text-3xl font-bold tracking-tight text-[#0B3D2E] md:text-4xl">
            Urusan RT sering tercecer di mana-mana.
          </h2>
          <div className="mt-12 grid gap-6 md:grid-cols-3">
            {PROBLEMS.map(({ icon: Icon, t, d }, i) => (
              <div key={t} className="gs-reveal rounded-3xl border border-emerald-900/10 bg-[#F4F7F0] p-6">
                <span className="grid h-11 w-11 place-items-center rounded-2xl bg-white shadow-sm">
                  <Icon className="h-5 w-5 text-rose-500" strokeWidth={1.8} />
                </span>
                <p className="mt-4 font-display text-lg font-semibold text-[#0B3D2E]">{t}</p>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="solusi" className="scroll-mt-20 border-b border-emerald-900/10 py-20">
        <div className="mx-auto max-w-7xl px-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-emerald-700">Cara kerjanya</p>
          <h2 className="gs-reveal mt-2 font-display text-3xl font-bold tracking-tight text-[#0B3D2E] md:text-4xl">Dari laporan warga sampai beres ditangani</h2>
          <div className="mt-12 grid gap-4 md:grid-cols-4">
            {[
              ["01", "Laporkan", "Foto masalahnya dari ponsel, lalu kirim. Selesai, tidak sampai semenit."],
              ["02", "Dipilah otomatis", "Sistem mengenali jenis laporan dan seberapa mendesaknya, lalu meneruskannya ke pengurus."],
              ["03", "Ditentukan urutannya", "Pengurus melihat mana yang paling mendesak, dibantu ringkasan kondisi lingkungan."],
              ["04", "Ditangani dan dikabari", "Setelah beres, warga mendapat kabar. Semua tercatat dan bisa dicek lagi kapan pun."],
            ].map(([n, t, d], i) => (
              <div key={n} className="gs-reveal rounded-3xl border border-emerald-900/10 bg-white p-6 shadow-sm">
                <p className="font-display text-2xl font-bold text-lime-600">{n}</p>
                <p className="mt-3 font-display text-lg font-semibold text-[#0B3D2E]">{t}</p>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="fitur" className="scroll-mt-20 border-b border-emerald-900/10 bg-white py-20">
        <div className="mx-auto max-w-7xl px-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-emerald-700">Yang bisa dilakukan di sini</p>
          <h2 className="gs-reveal mt-2 font-display text-3xl font-bold tracking-tight text-[#0B3D2E] md:text-4xl">Semua kebutuhan RT, satu tempat</h2>
          <div className="mt-12 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, desc }, i) => (
              <div key={title} className="gs-reveal rounded-3xl border border-emerald-900/10 bg-[#F4F7F0] p-6 transition-transform duration-200 hover:-translate-y-1">
                <span className="grid h-11 w-11 place-items-center rounded-2xl bg-[#0B3D2E]">
                  <Icon className="h-5 w-5 text-lime-300" strokeWidth={1.8} />
                </span>
                <p className="mt-4 font-display text-lg font-semibold text-[#0B3D2E]">{title}</p>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="angka" className="scroll-mt-20 border-b border-emerald-900/10 py-20">
        <div className="mx-auto grid max-w-7xl gap-6 px-5 sm:grid-cols-2 lg:grid-cols-4">
          {[["Warga Terdata", stats ? stats.residents.toLocaleString("id-ID") : "—"], ["Kepala Keluarga", stats ? stats.households : "—"],
            ["Laporan Terbuka", stats ? stats.open_reports : "—"], ["Kondisi Lingkungan (dari 100)", stats ? stats.pulse : "—"]].map(([l, v], i) => (
            <div key={l} data-testid={`impact-${i}`} className="gs-reveal rounded-3xl border border-emerald-900/10 bg-white p-7 shadow-sm">
              <p className="font-display text-4xl font-bold tracking-tight text-[#0B3D2E]">{v}</p>
              <p className="mt-2 text-sm text-slate-500">{l}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-[#0B3D2E] py-24 text-white">
        <div className="mx-auto max-w-3xl px-5">
          <h2 className="gs-reveal font-display text-3xl font-bold tracking-tight md:text-5xl">Mulai dari RT kita sendiri.</h2>
          <p className="gs-reveal mt-5 text-base leading-relaxed text-emerald-100/90">
            Lingkungan yang rapi dimulai dari warga yang saling berkabar dan pengurus yang terbuka.
            TOMBOL RT09 membantu keduanya, pelan-pelan dari satu RT.
          </p>
          <Link data-testid="final-cta-btn" to="/login" className="mt-9 inline-flex items-center gap-2 rounded-full bg-lime-400 px-6 py-3 text-sm font-bold text-[#0B3D2E] transition-colors hover:bg-lime-300 active:scale-95">
            Masuk ke Layanan Warga <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-emerald-900/10 bg-white py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-5 text-xs text-slate-500 md:flex-row md:items-center md:justify-between">
          <p>TOMBOL RT09, dibuat untuk warga RT 09</p>
          <p>{config.community}{config.village ? `, ${config.village}` : ""}</p>
        </div>
      </footer>

      {/* Aksesibilitas: perbesar teks */}
      <button
        type="button"
        data-testid="a11y-text-toggle"
        aria-pressed={bigText}
        aria-label={bigText ? "Kembalikan ukuran teks normal" : "Perbesar ukuran teks"}
        title={bigText ? "Ukuran teks normal" : "Perbesar teks"}
        onClick={() => setBigText((v) => !v)}
        className="fixed bottom-5 left-5 z-50 grid h-12 w-12 place-items-center rounded-full bg-[#0B3D2E] text-white shadow-lg shadow-black/25 ring-2 ring-white transition-transform hover:scale-105 active:scale-95"
      >
        <Accessibility className="h-6 w-6" />
      </button>
    </div>
  );
}
