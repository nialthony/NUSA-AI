"""Layanan analitik komunitas: Community Pulse & wawasan dari data nyata.

Batch 3: agregat SQL (bukan fetch semua tabel berkali-kali), angka warga/KK
asli (tanpa angka karangan), uang Decimal, dan normalisasi timezone agar
SQLite (datetime naive) dan PostgreSQL (tz-aware) sama-sama aman.
"""
from collections import Counter
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Activity, CommunityMetric, FinanceTransaction, Household, Report, Resident

SEVERITY_WEIGHT = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
RESOLVED = "Selesai"
OPEN_STATUSES = ("Terkirim", "Ditinjau")
ZERO = Decimal("0")


def aware(d: datetime) -> datetime:
    """Datetime naive (SQLite) dianggap UTC; yang sudah tz-aware dibiarkan."""
    return d if d.tzinfo is not None else d.replace(tzinfo=timezone.utc)


def month_key(d: datetime) -> str:
    return aware(d).strftime("%Y-%m")


def clamp(v: float) -> int:
    return int(max(0, min(100, round(v))))


def _money(v) -> float:
    """Decimal -> angka JSON untuk frontend (rupiah tanpa sen di UI)."""
    return float(v or ZERO)


async def _count(db: AsyncSession, model, *where) -> int:
    stmt = select(func.count()).select_from(model)
    for w in where:
        stmt = stmt.where(w)
    return int((await db.execute(stmt)).scalar() or 0)


async def _finance_totals(db: AsyncSession):
    """(jumlah tx, income, expense, terdokumentasi) dalam satu query agregat."""
    row = (await db.execute(select(
        func.count(FinanceTransaction.id),
        func.coalesce(func.sum(case((FinanceTransaction.type == "income", FinanceTransaction.amount), else_=0)), 0),
        func.coalesce(func.sum(case((FinanceTransaction.type == "expense", FinanceTransaction.amount), else_=0)), 0),
        func.coalesce(func.sum(case(
            ((FinanceTransaction.receipt_path != "") | (FinanceTransaction.description != ""), 1), else_=0)), 0),
    ))).one()
    return int(row[0] or 0), Decimal(row[1] or 0), Decimal(row[2] or 0), int(row[3] or 0)


def _finance_score(count: int, income: Decimal, expense: Decimal, documented: int) -> int:
    if not count:
        return 60
    doc_ratio = documented / count
    ratio = 1.0 if income == 0 else min(1.0, max(0.0, float((income - expense) / income) + 0.62))
    return clamp(doc_ratio * 55 + ratio * 45)


async def _category_score(db: AsyncSession, cats, days: int = 30) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (await db.execute(
        select(Report.severity, Report.status, func.count())
        .where(Report.category.in_(cats), Report.created_at >= cutoff)
        .group_by(Report.severity, Report.status))).all()
    if not rows:
        return 95
    penalty = sum(SEVERITY_WEIGHT.get(sev, 1) * (0.4 if status == RESOLVED else 1.5) * n
                  for sev, status, n in rows)
    return clamp(100 - penalty * 1.5)


async def _engagement(db: AsyncSession) -> tuple[int, int, int]:
    """(skor, jumlah kegiatan, total partisipan) via agregat SQL."""
    ratio = Activity.participants * 1.0 / func.greatest(Activity.target_participants, 1)
    # func.greatest tidak ada di SQLite lama; target selalu >=1 dari validasi/seed,
    # jadi pakai case agar portabel.
    ratio = case((Activity.target_participants > 0,
                  Activity.participants * 1.0 / Activity.target_participants), else_=Activity.participants * 1.0)
    capped = case((ratio > 1.4, 1.4), else_=ratio)
    row = (await db.execute(select(func.count(Activity.id),
                                   func.coalesce(func.sum(Activity.participants), 0),
                                   func.avg(capped)))).one()
    count, participants, avg = int(row[0] or 0), int(row[1] or 0), row[2]
    if not count:
        return 50, 0, 0
    return clamp(float(avg or 0) * 104), count, participants


async def compute_pulse(db: AsyncSession):
    tx_count, income, expense, documented = await _finance_totals(db)
    engagement, _, _ = await _engagement(db)
    breakdown = {
        "infrastructure": await _category_score(db, ("Infrastruktur", "Penerangan", "Drainase")),
        "safety": await _category_score(db, ("Keamanan",)),
        "cleanliness": await _category_score(db, ("Sampah", "Lingkungan")),
        "finance": _finance_score(tx_count, income, expense, documented),
        "engagement": engagement,
    }
    pulse = clamp(sum(breakdown.values()) / len(breakdown))
    status = "SEHAT" if pulse >= 80 else ("PERLU PERHATIAN" if pulse >= 60 else "KRITIS")
    trend = (await db.execute(select(CommunityMetric).order_by(CommunityMetric.month))).scalars().all()
    trend_data = [
        {"month": m.month, "pulse": m.pulse, "infrastructure": m.infrastructure, "safety": m.safety,
         "cleanliness": m.cleanliness, "finance": m.finance, "engagement": m.engagement}
        for m in trend
    ]
    trend_data.append({"month": month_key(datetime.now(timezone.utc)), "pulse": pulse, **breakdown})
    return {"pulse": pulse, "status": status, "breakdown": breakdown, "trend": trend_data}


async def overview(db: AsyncSession):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    tx_count, income, expense, documented = await _finance_totals(db)
    monthly = (await db.execute(select(
        func.coalesce(func.sum(case((FinanceTransaction.type == "income", FinanceTransaction.amount), else_=0)), 0),
        func.coalesce(func.sum(case((FinanceTransaction.type == "expense", FinanceTransaction.amount), else_=0)), 0),
    ).where(FinanceTransaction.date >= month_start, FinanceTransaction.date < next_month))).one()
    _, activities, _ = await _engagement(db)
    residents = await _count(db, Resident)
    households = await _count(db, Household)
    pulse = await compute_pulse(db)
    return {
        # Angka asli terdata, bukan karangan (dulu 1284/382 bila < 100).
        "residents": residents,
        "residents_registered": residents,
        "households": households,
        "households_registered": households,
        "reports_total": await _count(db, Report),
        "reports_open": await _count(db, Report, Report.status.in_(OPEN_STATUSES)),
        "reports_progress": await _count(db, Report, Report.status == "Ditangani"),
        "reports_resolved": await _count(db, Report, Report.status == RESOLVED),
        "urgent": await _count(db, Report, Report.severity == "HIGH", Report.status != RESOLVED),
        "balance": _money(income - expense),
        "monthly_income": _money(Decimal(monthly[0] or 0)),
        "monthly_expense": _money(Decimal(monthly[1] or 0)),
        "transparency_score": _finance_score(tx_count, income, expense, documented),
        "activities": activities,
        **pulse,
    }


async def report_analytics(db: AsyncSession):
    total = await _count(db, Report)
    denom = total or 1

    async def grouped(col):
        rows = (await db.execute(select(col, func.count()).group_by(col))).all()
        return [(k, int(v)) for k, v in rows]

    by_cat = sorted(await grouped(Report.category), key=lambda kv: -kv[1])
    by_sev = await grouped(Report.severity)
    by_rt = sorted(await grouped(Report.rt))
    # Bulan dari created_at: ambil kolom tanggal saja (bukan seluruh baris).
    dates = (await db.execute(select(Report.created_at, Report.status))).all()
    by_month = Counter(month_key(d) for d, _ in dates)
    resolved_month = Counter(month_key(d) for d, s in dates if s == RESOLVED)
    months = sorted(by_month)[-6:]
    return {
        "total": total,
        "by_category": [{"name": k, "value": v, "percent": round(v / denom * 100)} for k, v in by_cat],
        "by_severity": [{"name": k, "value": v} for k, v in by_sev],
        "by_rt": [{"name": f"RT {k}", "value": v} for k, v in by_rt],
        "over_time": [{"month": m, "total": by_month[m], "resolved": resolved_month.get(m, 0)} for m in months],
    }


async def _report_count(db, cats, start, end=None) -> int:
    stmt = select(func.count()).select_from(Report).where(
        Report.category.in_(cats), Report.created_at >= start)
    if end is not None:
        stmt = stmt.where(Report.created_at < end)
    return int((await db.execute(stmt)).scalar() or 0)


async def insights(db: AsyncSession):
    now = datetime.now(timezone.utc)
    d30, d60 = now - timedelta(days=30), now - timedelta(days=60)

    def pct(a, b):
        if b == 0:
            return 100 if a else 0
        return round((float(a) - float(b)) / float(b) * 100)

    out = []
    infra_cats = ("Infrastruktur", "Drainase", "Penerangan")
    infra_cur = await _report_count(db, infra_cats, d30)
    infra_prev = await _report_count(db, infra_cats, d60, d30)
    infra_delta = pct(infra_cur, infra_prev)
    if infra_cur:
        top_rt = (await db.execute(
            select(Report.rt, func.count()).where(
                Report.category.in_(infra_cats), Report.created_at >= d30)
            .group_by(Report.rt).order_by(func.count().desc()).limit(1))).first()
        top_cat = (await db.execute(
            select(Report.category, func.count()).where(
                Report.category.in_(infra_cats), Report.created_at >= d30)
            .group_by(Report.category).order_by(func.count().desc()).limit(1))).first()
        rt = top_rt[0] if top_rt else "09"
        issue = top_cat[0] if top_cat else "Infrastruktur"
        out.append({
            "type": "warning" if infra_delta > 0 else "positive",
            "title": f"Laporan infrastruktur {'naik' if infra_delta >= 0 else 'turun'} {abs(infra_delta)}% bulan ini",
            "detail": f"Wilayah paling terdampak: RT {rt}. Masalah utama: {issue}. Terdapat {infra_cur} laporan dalam 30 hari terakhir.",
            "action": f"Prioritaskan inspeksi {issue.lower()} di RT {rt} dalam 7 hari ke depan.",
            "source": "Laporan Warga",
        })
    waste_cur = await _report_count(db, ("Sampah", "Lingkungan"), d30)
    waste_prev = await _report_count(db, ("Sampah", "Lingkungan"), d60, d30)
    waste_delta = pct(waste_cur, waste_prev)
    out.append({
        "type": "positive" if waste_delta <= 0 else "warning",
        "title": f"Keluhan sampah {'turun' if waste_delta <= 0 else 'naik'} {abs(waste_delta)}% dibanding bulan lalu",
        "detail": f"{waste_cur} laporan kebersihan bulan ini vs {waste_prev} bulan lalu.",
        "action": "Pertahankan jadwal pengangkutan sampah dan evaluasi titik rawan.",
        "source": "Laporan Warga",
    })
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    prev_start = (month_start - timedelta(days=1)).replace(day=1)

    async def expense_between(start, end):
        v = (await db.execute(select(func.coalesce(func.sum(FinanceTransaction.amount), 0)).where(
            FinanceTransaction.type == "expense",
            FinanceTransaction.date >= start, FinanceTransaction.date < end))).scalar()
        return Decimal(v or 0)

    exp_cur = await expense_between(month_start, next_month)
    exp_prev = await expense_between(prev_start, month_start)
    exp_delta = pct(exp_cur, exp_prev)
    top_exp = (await db.execute(
        select(FinanceTransaction.category, func.sum(FinanceTransaction.amount)).where(
            FinanceTransaction.type == "expense",
            FinanceTransaction.date >= month_start, FinanceTransaction.date < next_month)
        .group_by(FinanceTransaction.category)
        .order_by(func.sum(FinanceTransaction.amount).desc()).limit(1))).first()
    share = round(float(top_exp[1]) / float(exp_cur) * 100) if top_exp and exp_cur else 0
    out.append({
        "type": "info",
        "title": f"Pengeluaran kas warga {'naik' if exp_delta >= 0 else 'turun'} {abs(exp_delta)}% bulan ini",
        "detail": f"Kontributor terbesar: {top_exp[0] if top_exp else '-'} ({share}% dari total pengeluaran bulan ini).",
        "action": "Tinjau alokasi kas dan pastikan setiap transaksi memiliki bukti.",
        "source": "Kas Warga",
    })
    tx_count, income, expense, documented = await _finance_totals(db)
    fs = _finance_score(tx_count, income, expense, documented)
    out.append({
        "type": "positive",
        "title": f"Skor transparansi keuangan {fs}",
        "detail": f"Tercatat {tx_count} transaksi dengan deskripsi lengkap sehingga transparansi kas terjaga.",
        "action": "Lanjutkan pencatatan transaksi harian.",
        "source": "Kas Warga",
    })
    eng, act_count, participants = await _engagement(db)
    out.append({
        "type": "info",
        "title": f"Partisipasi kegiatan komunitas pada level {eng}/100",
        "detail": f"{act_count} kegiatan tercatat, total {participants} partisipasi warga.",
        "action": "Ajak warga RT dengan partisipasi terendah pada kegiatan berikutnya.",
        "source": "Kegiatan Komunitas",
    })
    return out


async def build_context(db: AsyncSession) -> dict:
    ov = await overview(db)
    ra = await report_analytics(db)
    ins = await insights(db)
    recent = (await db.execute(
        select(Report).order_by(Report.created_at.desc()).limit(12))).scalars().all()
    tx = (await db.execute(
        select(FinanceTransaction).order_by(FinanceTransaction.date.desc()).limit(15))).scalars().all()
    acts = (await db.execute(
        select(Activity).order_by(Activity.date.desc()).limit(8))).scalars().all()
    return {
        "overview": ov,
        "report_analytics": ra,
        "insights": ins,
        "recent_reports": [
            {"judul": r.title, "kategori": r.category, "tingkat": r.severity, "status": r.status,
             "rt": r.rt, "tanggal": aware(r.created_at).strftime("%Y-%m-%d")} for r in recent
        ],
        "recent_transactions": [
            {"tanggal": aware(t.date).strftime("%Y-%m-%d"), "deskripsi": t.description,
             "kategori": t.category, "tipe": t.type, "jumlah": _money(t.amount)}
            for t in tx
        ],
        "activities": [
            {"nama": a.name, "tanggal": aware(a.date).strftime("%Y-%m-%d"),
             "partisipan": a.participants, "target": a.target_participants} for a in acts
        ],
    }
