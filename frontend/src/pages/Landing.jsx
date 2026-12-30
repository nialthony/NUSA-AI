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
  { icon: Camera, title: "Laporan cukup pakai foto", desc: "Jalan berlubang, tumpukan sampah, lampu mati. Foto dari ponsel lalu kirim. Laporan sampai ke pengurus sudah terpilah menurut jenis dan tingkat mendesaknya." },
  { icon: Sparkles, title: "Tanya soal RT", desc: "Jadwal ronda kapan, iuran berapa, pengumuman terakhir apa. Tanyakan di sini. Jawabannya diambil dari data RT 09, bukan dari internet." },
  { icon: Activity, title: "Kondisi Lingkungan", desc: "Satu angka dari 0 sampai 100. Dihitung dari laporan yang belum selesai, keamanan, kebersihan, kas, dan warga yang ikut kegiatan. Angka besar berarti keadaan lingkungan sedang baik." },
  { icon: Wallet, title: "Catatan kas bisa dicek warga", desc: "Setiap uang masuk dan keluar dicatat pengurus di sini. Warga tinggal membuka halamannya kalau mau tahu kas dipakai untuk apa." },
  { icon: FileBarChart, title: "Rekap bulanan untuk rapat", desc: "Kegiatan dan keuangan sebulan dirangkum otomatis. Pengurus tinggal membacakannya di pertemuan warga, tidak perlu menyusun ulang dari catatan lepas." },
];

const PROBLEMS = [
  { icon: MessageSquareOff, t: "Info tenggelam di grup chat", d: "Pengumuman kerja bakti kalah cepat sama ratusan pesan lain. Laporan warga soal drainase ikut tertimbun sebelum ada pengurus yang membaca." },
  { icon: ClipboardList, t: "Catatan cuma ada di buku tulis", d: "Pengurus ganti, bukunya ikut pindah tangan atau hilang. Riwayat laporan dan keputusan rapat lama tidak bisa dilacak lagi." },
  { icon: FileSpreadsheet, t: "Kas susah dicek warga", d: "Catatan kas masih di kertas. Warga yang mau tahu harus bertanya, dan pengurus menjawab pertanyaan yang sama berkali-kali." },
];

const NAV = [
  ["Beranda", "#beranda"],
  ["Masalah", "#masalah"],
  ["Cara Kerja", "#solusi"],
  ["Fitur", "#fitur"],
  ["Data RT", "#angka"],
];

const TICKER = [
  "Lampu jalan mati atau drainase mampet, laporkan pakai foto dari ponsel",
  "Catatan kas RT bisa dicek warga kapan saja",
  "Pengumuman pengurus dipasang di sini, tidak ikut tenggelam di grup chat",
  "Jadwal kegiatan dan ronda bisa dilihat setelah masuk",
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
    ["Warga terdata", stats ? stats.residents.toLocaleString("id-ID") : "—"],
    ["Kepala keluarga", stats ? stats.households : "—"],
    ["Laporan terbuka", stats ? stats.open_reports : "—"],
    ["Kondisi Lingkungan", stats ? `${stats.pulse}/100` : "—"],
  ];

  return (
    <div ref={rootRef} id="beranda" className={`min-h-screen bg-rt-paper font-body text-rt-ink ${bigText ? "text-[112.5%]" : ""}`}>
      {/* Ticker pengumuman */}
      <div className="bg-rt-deep text-rt-ondeep">
        <div className="mx-auto flex max-w-[1440px] items-center gap-3 overflow-hidden px-5 py-2 text-xs lg:px-10">
          <span className="inline-flex shrink-0 items-center gap-1.5 font-semibold text-rt-accent">
            <Megaphone className="h-3.5 w-3.5" /> Pengumuman warga
          </span>
          <div className="relative flex-1 overflow-hidden [mask-image:linear-gradient(to_right,transparent,black_4%,black_96%,transparent)]">
            <div className="ticker-track flex w-max items-center gap-10 whitespace-nowrap">
              {[...TICKER, ...TICKER].map((t, i) => (
                <span key={i} className="inline-flex items-center gap-10">
                  {t} <span className="h-1 w-1 rounded-full bg-rt-accent" aria-hidden="true" />
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Navigasi */}
      <header className="sticky top-0 z-50 border-b border-rt-rule bg-rt-paper">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-5 py-3 lg:px-10">
          <Link to="/" data-testid="landing-logo" className="flex items-center gap-2.5">
            <NusaLogo className="h-10 w-10" />
            <span className="leading-tight">
              <span className="block font-display text-base font-bold tracking-tight text-rt-heading">TOMBOL RT09</span>
              <span className="block text-xs text-rt-muted">{config.community}{config.village ? `, ${config.village}` : ""}</span>
            </span>
          </Link>
          <nav className="hidden items-center gap-1 lg:flex" aria-label="Utama">
            {NAV.map(([label, href], i) => (
              <a
                key={label}
                href={href}
                data-testid={`landing-nav-${i}`}
                className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors ${
                  i === 0 ? "bg-rt-accent text-rt-accentink" : "text-rt-ink2 hover:bg-rt-paper2 hover:text-rt-heading"
                }`}
              >
                {label}
              </a>
            ))}
            <Link data-testid="landing-about-link" to="/about" className="rounded-full px-3.5 py-1.5 text-sm font-medium text-rt-ink2 transition-colors hover:bg-rt-paper2 hover:text-rt-heading">
              Tentang
            </Link>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link data-testid="landing-login-btn" to="/login" className="rounded-full bg-rt-deep px-4 py-2 text-sm font-semibold text-rt-ondeep transition-colors hover:bg-rt-deep2 active:scale-95">
              Masuk
            </Link>
            <button
              type="button"
              aria-label={menuOpen ? "Tutup menu" : "Buka menu"}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((v) => !v)}
              className="grid h-9 w-9 place-items-center rounded-full border border-rt-rule text-rt-heading lg:hidden"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>
        {menuOpen && (
          <nav className="border-t border-rt-rule bg-rt-paper px-5 py-3 lg:hidden" aria-label="Menu seluler">
            {NAV.map(([label, href]) => (
              <a key={label} href={href} onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-rt-ink2 hover:bg-rt-paper2">
                {label}
              </a>
            ))}
            <Link to="/about" onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-rt-ink2 hover:bg-rt-paper2">
              Tentang
            </Link>
          </nav>
        )}
      </header>

      {/* Hero: teks dan ledger statistik di kertas, foto sawah di kanan */}
      <section className="gs-hero border-b border-rt-rule">
        <div className="mx-auto grid max-w-[1440px] lg:min-h-[640px] lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <div className="flex flex-col justify-center px-5 py-12 lg:px-10 lg:py-16">
            <h1 className="gs-hero-item font-display text-5xl font-bold leading-[1.02] tracking-tight text-rt-heading lg:text-[2.9rem]">
              <span className="block">TOMBOL RT09 RW 04</span>
              <span className="mt-2 block text-3xl font-semibold tracking-normal lg:text-4xl">Dalangan, Tulung, Klaten</span>
            </h1>
            <p className="gs-hero-item mt-5 max-w-[46ch] text-base leading-relaxed text-rt-ink2">
              Lampu jalan mati atau drainase mampet, laporkan pakai foto. Kas dan pengumuman RT juga ada di sini.
            </p>
            <div className="gs-hero-item mt-7 flex flex-wrap gap-3">
              <Link data-testid="hero-demo-btn" to="/login" className="inline-flex items-center gap-2 rounded-full bg-rt-accent px-6 py-3 text-sm font-bold text-rt-accentink shadow-[0_14px_30px_-16px_var(--rt-deep)] transition-colors hover:bg-rt-limesoft active:scale-95">
                Masuk dan buat laporan <ArrowRight className="h-4 w-4" />
              </Link>
              <a data-testid="hero-how-btn" href="#solusi" className="inline-flex items-center gap-2 rounded-full border border-rt-heading px-6 py-3 text-sm font-bold text-rt-heading transition-colors hover:bg-rt-paper2">
                Cara kerjanya
              </a>
            </div>
            {!BACKEND_CONFIGURED && (
              <p data-testid="backend-offline-note" className="mt-6 max-w-[52ch] rounded-xl bg-rt-warnbg px-4 py-3 text-sm leading-relaxed text-rt-warnink">
                Data dan login belum tersambung. Angka yang tampil di halaman ini contoh saja.
              </p>
            )}
            <div className="gs-hero-item mt-6 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs font-medium text-rt-muted">
              {["Tidak perlu instal aplikasi", "Gratis untuk warga"].map((t) => (
                <span key={t} className="inline-flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-rt-icon" /> {t}</span>
              ))}
            </div>

            <div data-testid="hero-stats" className="mt-10 border-t border-rt-rule pt-5">
              <dl className="grid grid-cols-2 gap-x-8 gap-y-5 sm:grid-cols-4 lg:grid-cols-2 xl:grid-cols-4">
                {statCards.map(([label, value]) => (
                  <div key={label} className="gs-stat-card">
                    <dd className="font-display text-3xl font-bold leading-none tabular-nums text-rt-heading">{value}</dd>
                    <dt className="mt-1.5 text-xs font-medium text-rt-muted">{label}</dt>
                  </div>
                ))}
              </dl>
              <p className="mt-4 text-xs font-medium text-rt-muted">
                {stats ? "Diambil langsung dari data RT 09" : "Contoh tampilan"}
              </p>
            </div>
          </div>

          <figure className="relative min-h-[320px] overflow-hidden bg-rt-deep lg:min-h-full">
            <img
              src={`${process.env.PUBLIC_URL || ""}/hero-sawah.webp`}
              alt="Sawah terasering hijau dengan gunung berkabut di pagi hari"
              className="gs-hero-img absolute left-0 top-[-8%] h-[116%] w-full object-cover object-[center_38%]"
            />
            <figcaption className="absolute bottom-5 left-5 rounded-xl bg-rt-deep px-4 py-3 text-rt-ondeep shadow-[0_14px_30px_-16px_var(--rt-deep3)]">
              <span className="block font-display text-sm font-bold">{config.community || "RT 09"}</span>
              <span className="block text-xs text-rt-ondeep2">{config.village || "Warga RT 09"}</span>
            </figcaption>
          </figure>
        </div>
      </section>

      {/* Catatan untuk pengurus */}
      <section className="bg-rt-deep text-rt-ondeep">
        <div className="mx-auto grid max-w-[1440px] items-center gap-8 px-5 py-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:px-10">
          <div data-testid="hero-preview" className="gs-reveal">
            <p className="flex items-center gap-1.5 text-sm font-semibold text-rt-accent">
              <Sparkles className="h-4 w-4" /> Catatan untuk pengurus
            </p>
            <p className="mt-3 max-w-[58ch] text-lg leading-relaxed">
              Laporan soal drainase sedang naik. Ada baiknya saluran air dicek minggu ini, sebelum hujan deras datang.
            </p>
            <p className="mt-3 max-w-[58ch] text-sm leading-relaxed text-rt-ondeep2">
              Warga yang menemukan masalah tinggal memotret dan mengirimnya. Catatan kas dan pengumuman pengurus juga dipasang di sini.
            </p>
          </div>
          <div className="gs-reveal flex items-end gap-8 lg:justify-end">
            <div>
              <p className="text-sm font-medium text-rt-ondeep2">Kondisi Lingkungan</p>
              <p className="font-display text-6xl font-bold leading-none tabular-nums">{stats ? stats.pulse : "—"}<span className="text-2xl font-semibold text-rt-ondeep2">/100</span></p>
              <p className="mt-2 max-w-[26ch] text-xs leading-snug text-rt-ondeep2">Dihitung dari laporan yang belum selesai, keamanan, kebersihan, dan keikutsertaan warga.</p>
            </div>
            <div className="gs-bars flex h-24 items-end gap-1.5" aria-hidden="true">
              {[62, 70, 66, 78, 74, 82, 79, 87].map((h, i) => (
                <div key={i} className="gs-bar w-2.5 rounded-t bg-rt-accent" style={{ height: `${h}%` }} />
              ))}
            </div>
          </div>
        </div>
      </section>

      <section id="masalah" className="scroll-mt-20 py-20 lg:py-28">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <h2 className="gs-reveal max-w-[22ch] font-display text-4xl font-bold tracking-tight text-rt-heading lg:text-5xl">
            Yang bikin repot di RT biasanya ini
          </h2>
          <div className="mt-14">
            {PROBLEMS.map(({ icon: Icon, t, d }) => (
              <div key={t} className="gs-reveal grid gap-3 border-t border-rt-rule py-8 md:grid-cols-[minmax(0,4fr)_minmax(0,6fr)] md:gap-10">
                <p className="flex items-start gap-3 font-display text-xl font-semibold text-rt-heading">
                  <Icon className="mt-1 h-5 w-5 shrink-0 text-rt-alert" strokeWidth={1.8} /> {t}
                </p>
                <p className="max-w-[62ch] text-base leading-relaxed text-rt-ink2">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="solusi" className="scroll-mt-20 bg-rt-paper2 py-20 lg:py-28">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <h2 className="gs-reveal max-w-[24ch] font-display text-4xl font-bold tracking-tight text-rt-heading lg:text-5xl">Dari foto laporan sampai masalahnya beres</h2>
          <ol className="mt-14 grid gap-10 md:grid-cols-2 lg:grid-cols-4">
            {[
              ["Warga memotret", "Foto masalahnya lalu kirim dari ponsel. Biasanya tidak sampai semenit."],
              ["Laporan dipilah", "Sistem menandai jenis laporan dan mana yang mendesak, lalu meneruskannya ke pengurus."],
              ["Pengurus menentukan urutan", "Yang paling mendesak dikerjakan dulu. Ringkasan Kondisi Lingkungan membantu pengurus melihat gambaran besarnya."],
              ["Warga dikabari", "Kalau sudah beres, pelapor dapat kabar. Laporannya tetap tersimpan dan bisa dibuka lagi."],
            ].map(([t, d]) => (
              <li key={t} className="gs-reveal border-t-2 border-rt-heading pt-5">
                <p className="font-display text-lg font-semibold text-rt-heading">{t}</p>
                <p className="mt-2 max-w-[38ch] text-sm leading-relaxed text-rt-ink2">{d}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="fitur" className="scroll-mt-20 py-20 lg:py-28">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <h2 className="gs-reveal max-w-[20ch] font-display text-4xl font-bold tracking-tight text-rt-heading lg:text-5xl">Yang bisa dilakukan warga di sini</h2>
          <div className="mt-14 grid gap-x-10 gap-y-12 md:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, desc }, i) => (
              <div key={title} className={`gs-reveal ${i === 0 ? "rounded-3xl bg-rt-deep p-8 text-rt-ondeep md:col-span-2 lg:p-10" : "border-t border-rt-rule pt-6"}`}>
                <p className={`flex items-center gap-3 font-display font-semibold ${i === 0 ? "text-2xl text-rt-ondeep" : "text-lg text-rt-heading"}`}>
                  <Icon className={`h-5 w-5 shrink-0 ${i === 0 ? "text-rt-accent" : "text-rt-icon"}`} strokeWidth={1.8} /> {title}
                </p>
                <p className={`mt-3 leading-relaxed ${i === 0 ? "max-w-[62ch] text-base text-rt-ondeep2" : "max-w-[52ch] text-sm text-rt-ink2"}`}>{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="angka" className="scroll-mt-20 bg-rt-paper2 py-20 lg:py-24">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <h2 className="gs-reveal font-display text-4xl font-bold tracking-tight text-rt-heading lg:text-5xl">Data RT 09 saat ini</h2>
          <dl className="mt-12">
            {[["Warga terdata", stats ? stats.residents.toLocaleString("id-ID") : "—"], ["Kepala keluarga", stats ? stats.households : "—"],
              ["Laporan terbuka", stats ? stats.open_reports : "—"], ["Kondisi Lingkungan (dari 100)", stats ? stats.pulse : "—"]].map(([l, v], i) => (
              <div key={l} data-testid={`impact-${i}`} className="gs-reveal flex items-baseline justify-between gap-6 border-t border-rt-rule py-5">
                <dt className="text-base font-medium text-rt-ink2">{l}</dt>
                <dd className="font-display text-4xl font-bold tabular-nums tracking-tight text-rt-heading lg:text-5xl">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="bg-rt-deep py-24 text-rt-ondeep lg:py-32">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <h2 className="gs-reveal max-w-[16ch] font-display text-4xl font-bold tracking-tight lg:text-6xl">Laporan berikutnya, kirim lewat sini</h2>
          <p className="gs-reveal mt-6 max-w-[58ch] text-base leading-relaxed text-rt-ondeep2">
            Tidak harus langsung semua warga pakai. Mulai saja dari laporan berikutnya, lalu biasakan cek kas dan pengumuman di sini.
          </p>
          <Link data-testid="final-cta-btn" to="/login" className="mt-10 inline-flex items-center gap-2 rounded-full bg-rt-accent px-6 py-3 text-sm font-bold text-rt-accentink transition-colors hover:bg-rt-limesoft active:scale-95">
            Masuk dan buat laporan <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      <footer className="bg-rt-paper py-12">
        <div className="mx-auto max-w-[1440px] px-5 lg:px-10">
          <p className="font-display text-3xl font-bold tracking-tight text-rt-heading">TOMBOL RT09</p>
          <div className="mt-6 flex flex-col gap-4 border-t border-rt-rule pt-6 text-sm text-rt-muted md:flex-row md:items-center md:justify-between">
            <p>Untuk warga {config.community || "RT 09"}{config.village ? `, ${config.village}` : ""}</p>
            <nav className="flex flex-wrap gap-x-5 gap-y-2" aria-label="Kaki halaman">
              {NAV.map(([label, href]) => (
                <a key={label} href={href} className="font-medium text-rt-ink2 hover:text-rt-heading">{label}</a>
              ))}
              <Link to="/about" className="font-medium text-rt-ink2 hover:text-rt-heading">Tentang</Link>
              <Link to="/login" className="font-medium text-rt-ink2 hover:text-rt-heading">Masuk</Link>
            </nav>
          </div>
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
        className="fixed bottom-5 left-5 z-50 grid h-12 w-12 place-items-center rounded-full bg-rt-deep text-rt-ondeep shadow-[0_14px_30px_-12px_var(--rt-deep3)] ring-2 ring-rt-paper transition-transform hover:scale-105 active:scale-95"
      >
        <Accessibility className="h-6 w-6" />
      </button>
    </div>
  );
}
