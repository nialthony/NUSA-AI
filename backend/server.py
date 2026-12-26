from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager
from decimal import Decimal
from enum import Enum
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, APIRouter, Depends, HTTPException, Request, UploadFile, File, Form, Response, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator
from sqlalchemy import func, or_, select, desc
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db import get_db, SessionLocal
from models import (User, Resident, Household, Report, ReportAIAnalysis, FinanceTransaction,
                    Announcement, Activity, AIConversation, ReportStatusEvent, Notification)
from auth import (hash_password, verify_password, create_access_token, get_current_user,
                  require_roles, set_auth_cookie, clear_auth_cookie)
import analytics
import ai_service
import storage
from config import (
    COMMUNITY_NAME,
    VILLAGE_NAME,
    DEFAULT_RT,
    DEFAULT_RW,
    COMMUNITY_LAT,
    COMMUNITY_LNG,
    CORS_ORIGINS,
    GOOGLE_ALLOWED_DOMAIN,
    GOOGLE_ALLOWED_EMAILS,
    GOOGLE_CLIENT_ID,
    GOOGLE_DEFAULT_ROLE,
    SEED_DEMO_DATA,
    STORAGE_BACKEND,
    validate_startup_config,
)
from seed import seed, RT_COORD
from security import (RateLimiter, file_access_allowed, google_provisioning_allowed,
                      is_own_report_image_path, server_session_id, upload_type_matches)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nusa")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Skema TIDAK dibuat di sini: jalankan `alembic upgrade head` sebelum start
    # (Docker entrypoint melakukannya). DB lama hasil create_all: `alembic stamp head`.
    validate_startup_config()
    if SEED_DEMO_DATA:
        async with SessionLocal() as db:
            await seed(db)
    try:
        storage.init_storage()
        logger.info("Object storage siap")
    except Exception as e:
        logger.warning(f"Storage init gagal: {e}")
    logger.info(f"TOMBOL RT09 siap. AI provider: {ai_service.provider_mode()}")
    yield


app = FastAPI(title="TOMBOL RT09 API", lifespan=lifespan)
api = APIRouter(prefix="/api")

MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}

# Rate limiter in-memory (satu instance; multi-instance butuh limiter bersama).
limiter = RateLimiter()
# Hash dummy agar login user-tidak-ada tetap menjalankan bcrypt (timing seragam).
_DUMMY_PASSWORD_HASH = "$2b$12$6FBjforcfALRwxemstPkTO6bwkz/zsXcaZnhcLabiURinQaGAqRGO"


def rate_limit(request: Request, bucket: str, limit: int, window: float, identity: str = ""):
    ip = request.client.host if request.client else "unknown"
    key = f"{bucket}:{identity or ip}"
    if not limiter.allow(key, limit, window):
        raise HTTPException(status_code=429, detail="Terlalu banyak permintaan. Coba lagi nanti.",
                            headers={"Retry-After": str(limiter.retry_after(key, window))})



# ---------- helpers batch 3 ----------
def iso(d) -> str:
    return analytics.aware(d).isoformat()


def money(v) -> float:
    return float(v or Decimal("0"))


def audit(action: str, actor: User, target: str) -> None:
    logger.info("audit action=%s actor=%s role=%s target=%s", action, actor.email, actor.role, target)


MAX_UPLOAD = 8 * 1024 * 1024


async def read_upload(file: UploadFile, allowed: dict) -> tuple[bytes, str]:
    """Baca upload streaming dengan batas keras + validasi magic bytes.

    Berhenti di tengah begitu melewati 8MB (413), dan isi file harus cocok
    dengan ekstensi yang diklaim (400 bila tidak).
    """
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail="Format berkas tidak didukung")
    chunks, total = [], 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD:
            raise HTTPException(status_code=413, detail="Ukuran berkas maksimal 8MB")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data or not upload_type_matches(ext, data):
        raise HTTPException(status_code=400, detail="Isi berkas tidak cocok dengan formatnya")
    return data, ext


def sign_analysis(user_id: str, image_path: str, analysis: dict) -> str:
    """Token analisis bertanda tangan server: client tidak bisa memalsukan
    hasil AI karena payload diikat HMAC + user + image_path + kedaluwarsa."""
    payload = {"uid": user_id, "img": image_path, "exp": int(time.time()) + 1800,
               "a": {k: analysis.get(k) for k in
                     ("category", "issue", "severity", "confidence", "summary",
                      "recommended_action", "provider")}}
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    sig = hmac.new(os.environ["JWT_SECRET"].encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_analysis(token: Optional[str], user_id: str, image_path: str) -> Optional[dict]:
    if not token or "." not in token:
        return None
    raw, sig = token.rsplit(".", 1)
    expect = hmac.new(os.environ["JWT_SECRET"].encode(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expect):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception:
        return None
    if payload.get("uid") != user_id or payload.get("img") != image_path:
        return None
    if int(payload.get("exp") or 0) < int(time.time()):
        return None
    return payload.get("a") or None


def page_params(limit: int, offset: int) -> tuple[int, int]:
    return max(1, min(limit, 500)), max(0, offset)


# ---------- schemas ----------
class LoginIn(BaseModel):
    email: EmailStr
    password: str


class GoogleLoginIn(BaseModel):
    credential: str = Field(min_length=20, max_length=10000)


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    phone: str = ""


class ReportCategory(str, Enum):
    infrastruktur = "Infrastruktur"
    sampah = "Sampah"
    penerangan = "Penerangan"
    drainase = "Drainase"
    keamanan = "Keamanan"
    lingkungan = "Lingkungan"
    lainnya = "Lainnya"


class ReportSeverity(str, Enum):
    high = "HIGH"
    medium = "MEDIUM"
    low = "LOW"

    @classmethod
    def _missing_(cls, value):
        if isinstance(value, str):
            for m in cls:
                if m.value == value.strip().upper():
                    return m
        return None


class ReportIn(BaseModel):
    """Payload laporan tervalidasi. Blok `analysis` dari client sengaja
    diabaikan (extra=ignore): analisis hanya diterima lewat analysis_token
    bertanda tangan server dari POST /reports/analyze."""
    model_config = ConfigDict(extra="ignore")

    title: str = Field(min_length=3, max_length=140)
    description: str = Field(default="", max_length=2000)
    category: ReportCategory = ReportCategory.lainnya
    severity: ReportSeverity = ReportSeverity.medium
    rt: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    rw: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    location: Optional[str] = Field(default=None, max_length=200)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    image_path: str = Field(default="", max_length=500)
    analysis_token: Optional[str] = Field(default=None, max_length=8000)

    @field_validator("title", "description", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class TxIn(BaseModel):
    description: str = Field(min_length=3, max_length=160)
    category: str = Field(min_length=2, max_length=60)
    type: str = Field(pattern=r"^(income|expense)$")
    amount: Decimal = Field(gt=0, le=Decimal("1000000000000"), max_digits=18, decimal_places=2)
    date: Optional[datetime] = None

    @field_validator("date")
    @classmethod
    def _not_future(cls, v):
        if v is not None and analytics.aware(v) > datetime.now(timezone.utc):
            raise ValueError("Tanggal transaksi tidak boleh di masa depan")
        return v


class TxPatch(BaseModel):
    description: Optional[str] = Field(default=None, min_length=3, max_length=160)
    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    type: Optional[str] = Field(default=None, pattern=r"^(income|expense)$")
    amount: Optional[Decimal] = Field(default=None, gt=0, le=Decimal("1000000000000"),
                                       max_digits=18, decimal_places=2)
    date: Optional[datetime] = None

    _date_ok = field_validator("date")(TxIn._not_future.__func__)


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    body: str = Field(min_length=5, max_length=5000)
    category: str = Field(default="Umum", max_length=60)
    pinned: bool = False


class AnnouncementPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=140)
    body: Optional[str] = Field(default=None, min_length=5, max_length=5000)
    category: Optional[str] = Field(default=None, max_length=60)
    pinned: Optional[bool] = None


class ActivityIn(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    type: str = Field(default="Sosial", max_length=60)
    date: Optional[datetime] = None
    location: str = Field(default="", max_length=200)
    participants: int = Field(default=0, ge=0, le=100000)
    target_participants: int = Field(default=50, ge=1, le=100000)
    notes: str = Field(default="", max_length=2000)


class ActivityPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=160)
    type: Optional[str] = Field(default=None, max_length=60)
    date: Optional[datetime] = None
    location: Optional[str] = Field(default=None, max_length=200)
    participants: Optional[int] = Field(default=None, ge=0, le=100000)
    target_participants: Optional[int] = Field(default=None, ge=1, le=100000)
    notes: Optional[str] = Field(default=None, max_length=2000)


class ResidentIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rt: str = Field(pattern=r"^\d{1,3}$")
    rw: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    phone: str = Field(default="", max_length=30)
    status: str = Field(default="Aktif", max_length=30)
    role_label: str = Field(default="Warga", max_length=60)
    household_id: Optional[str] = None


class ResidentPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    rt: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    rw: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    phone: Optional[str] = Field(default=None, max_length=30)
    status: Optional[str] = Field(default=None, max_length=30)
    role_label: Optional[str] = Field(default=None, max_length=60)
    household_id: Optional[str] = None


class HouseholdIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    head_name: str = Field(min_length=2, max_length=120)
    address: str = Field(min_length=3, max_length=300)
    rt: str = Field(pattern=r"^\d{1,3}$")
    rw: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    members_count: int = Field(default=1, ge=1, le=100)


class HouseholdPatch(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=40)
    head_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    address: Optional[str] = Field(default=None, min_length=3, max_length=300)
    rt: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    rw: Optional[str] = Field(default=None, pattern=r"^\d{1,3}$")
    members_count: Optional[int] = Field(default=None, ge=1, le=100)


class RoleIn(BaseModel):
    role: str = Field(pattern=r"^(resident|admin|superadmin)$")


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    session_id: Optional[str] = None


class StatusIn(BaseModel):
    status: str
    note: Optional[str] = Field(default=None, max_length=400)


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "phone": u.phone}


def report_out(r: Report) -> dict:
    a = r.analysis
    return {
        "id": r.id, "title": r.title, "description": r.description, "category": r.category,
        "severity": r.severity, "status": r.status, "rt": r.rt, "rw": r.rw, "location": r.location,
        "image_path": r.image_path, "reporter_name": r.reporter_name,
        "lat": r.lat, "lng": r.lng,
        "created_at": iso(r.created_at),
        "resolved_at": iso(r.resolved_at) if r.resolved_at else None,
        "timeline": [{"from_status": e.from_status, "to_status": e.to_status, "note": e.note,
                      "changed_by": e.changed_by, "created_at": iso(e.created_at)}
                     for e in (r.events or [])],
        "analysis": None if not a else {
            "category": a.category, "issue": a.issue, "severity": a.severity,
            "confidence": a.confidence, "summary": a.summary,
            "recommended_action": a.recommended_action, "provider": a.provider,
        },
    }


# ---------- auth ----------
@api.post("/auth/login")
async def login(payload: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower().strip()
    rate_limit(request, "login", 10, 300, identity=f"{request.client.host if request.client else 'unknown'}:{email}")
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    password_ok = verify_password(payload.password, user.password_hash if user else _DUMMY_PASSWORD_HASH)
    if not user or not password_ok:
        raise HTTPException(status_code=401, detail="Email atau kata sandi salah")
    set_auth_cookie(response, create_access_token(user))
    return {"user": user_out(user)}


@api.post("/auth/google")
async def google_login(payload: GoogleLoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    rate_limit(request, "google-login", 10, 300)
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google Login belum dikonfigurasi oleh administrator")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        claims = id_token.verify_oauth2_token(
            payload.credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Token Google tidak valid atau sudah kedaluwarsa")

    email = str(claims.get("email") or "").lower().strip()
    if not email or claims.get("email_verified") is not True:
        raise HTTPException(status_code=403, detail="Akun Google harus memiliki email terverifikasi")
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        # Provisioning default tertutup: akun baru hanya via allowlist email/domain.
        if not google_provisioning_allowed(email, GOOGLE_ALLOWED_EMAILS, GOOGLE_ALLOWED_DOMAIN):
            raise HTTPException(status_code=403,
                                detail="Akun belum diizinkan. Hubungi pengurus RT untuk didaftarkan.")
        import secrets
        user = User(
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(48)),
            name=str(claims.get("name") or email.split("@", 1)[0]).strip()[:120],
            role=GOOGLE_DEFAULT_ROLE,
            phone="",
            avatar_url=str(claims.get("picture") or "")[:500],
        )
        db.add(user)
        await db.flush()
    else:
        if claims.get("name"):
            user.name = str(claims["name"]).strip()[:120]
        if claims.get("picture"):
            user.avatar_url = str(claims["picture"])[:500]
    await db.commit()

    set_auth_cookie(response, create_access_token(user))
    return {"user": user_out(user)}


@api.get("/auth/me")
async def me(user: User = Depends(get_current_user)):
    return user_out(user)


@api.post("/auth/logout")
async def logout(response: Response):
    clear_auth_cookie(response)
    return {"ok": True}


@api.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(select(1))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database belum siap")
    return {"status": "ok", "service": "nusa-api"}


@api.get("/config")
async def config_endpoint():
    return {"ai_provider": ai_service.provider_mode(), "community": COMMUNITY_NAME,
            "village": VILLAGE_NAME, "default_rt": DEFAULT_RT, "default_rw": DEFAULT_RW,
            "google_login": bool(GOOGLE_CLIENT_ID), "google_client_id": GOOGLE_CLIENT_ID}


# ---------- analytics ----------
@api.get("/analytics/overview")
async def get_overview(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await analytics.overview(db)


@api.get("/analytics/pulse")
async def get_pulse(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await analytics.compute_pulse(db)


@api.get("/analytics/reports")
async def get_report_analytics(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await analytics.report_analytics(db)


@api.get("/analytics/insights")
async def get_insights(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await analytics.insights(db)


@api.get("/public/stats")
async def public_stats(db: AsyncSession = Depends(get_db)):
    ov = await analytics.overview(db)
    return {"residents": ov["residents"], "households": ov["households"],
            "open_reports": ov["reports_open"], "pulse": ov["pulse"]}


# ---------- reports ----------
REPORT_LOAD = (selectinload(Report.analysis), selectinload(Report.events))


@api.get("/reports")
async def list_reports(response: Response, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user),
                       mine: bool = False, category: Optional[str] = None, severity: Optional[str] = None,
                       status: Optional[str] = None, rt: Optional[str] = None, q: Optional[str] = None,
                       limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Report).options(*REPORT_LOAD)
    if mine or user.role == "resident":
        stmt = stmt.where(Report.reporter_id == user.id)
    for col, val in ((Report.category, category), (Report.severity, severity),
                     (Report.status, status), (Report.rt, rt)):
        if val:
            stmt = stmt.where(col == val)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Report.title.ilike(like), Report.description.ilike(like)))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(desc(Report.created_at))
                             .limit(limit).offset(offset))).scalars().all()
    return [report_out(r) for r in rows]


@api.get("/reports/all")
async def list_all_reports(response: Response, db: AsyncSession = Depends(get_db),
                           user: User = Depends(require_roles("admin", "superadmin")),
                           category: Optional[str] = None, severity: Optional[str] = None,
                           status: Optional[str] = None, rt: Optional[str] = None, q: Optional[str] = None,
                           limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Report).options(*REPORT_LOAD)
    for col, val in ((Report.category, category), (Report.severity, severity),
                     (Report.status, status), (Report.rt, rt)):
        if val:
            stmt = stmt.where(col == val)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Report.title.ilike(like), Report.description.ilike(like)))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(desc(Report.created_at))
                             .limit(limit).offset(offset))).scalars().all()
    return [report_out(r) for r in rows]


@api.post("/reports/analyze")
async def analyze(request: Request, file: UploadFile = File(...), category: Optional[str] = Form(None),
                  description: str = Form(""), user: User = Depends(get_current_user)):
    rate_limit(request, "analyze", 20, 60, identity=user.id)
    data, ext = await read_upload(file, MIME)
    result = await ai_service.analyze_image(data, MIME[ext], category, description[:2000])
    try:
        stored = await storage.put_object_async(
            f"nusa/reports/{user.id}/{uuid.uuid4()}.{ext}", data, MIME[ext])
        path = stored["path"]
    except Exception as e:
        logger.warning(f"Upload storage gagal: {e}")
        path = ""
    result["image_path"] = path
    # Analisis hanya sah lewat token bertanda tangan ini saat laporan dibuat.
    result["analysis_token"] = sign_analysis(user.id, path, result)
    return result


@api.post("/reports")
async def create_report(payload: ReportIn, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    image_path = payload.image_path.strip()
    if image_path and not is_own_report_image_path(image_path, user.id):
        raise HTTPException(status_code=400, detail="image_path tidak valid untuk akun ini")
    # RT/RW: dari data warga user bila ada, else config; payload boleh
    # menentukan RT lokasi laporan, RW tidak lagi hardcoded.
    resident = (await db.execute(select(Resident).where(Resident.user_id == user.id))).scalar_one_or_none()
    rt = payload.rt or (resident.rt if resident else DEFAULT_RT)
    rw = payload.rw or (resident.rw if resident else DEFAULT_RW)
    lat = payload.lat if payload.lat is not None else RT_COORD.get(rt, (COMMUNITY_LAT, COMMUNITY_LNG))[0]
    lng = payload.lng if payload.lng is not None else RT_COORD.get(rt, (COMMUNITY_LAT, COMMUNITY_LNG))[1]
    rep = Report(title=payload.title, description=payload.description,
                 category=payload.category.value, severity=payload.severity.value,
                 status="Terkirim", rt=rt, rw=rw,
                 location=payload.location or f"RT {rt} / RW {rw}",
                 lat=lat, lng=lng, image_path=image_path,
                 reporter_id=user.id, reporter_name=user.name)
    db.add(rep)
    await db.flush()
    db.add(ReportStatusEvent(report_id=rep.id, from_status="", to_status="Terkirim",
                             note="Laporan diterima sistem TOMBOL RT09 dan menunggu peninjauan pengurus.",
                             changed_by="Sistem TOMBOL RT09"))
    # Blok analysis mentah dari client TIDAK pernah disimpan; hanya token
    # bertanda tangan server dari /reports/analyze yang diakui.
    a = verify_analysis(payload.analysis_token, user.id, image_path)
    if a:
        try:
            confidence = min(1.0, max(0.0, float(a.get("confidence", 0.8))))
        except (TypeError, ValueError):
            confidence = 0.8
        db.add(ReportAIAnalysis(
            report_id=rep.id,
            category=a.get("category") if a.get("category") in {c.value for c in ReportCategory}
            else payload.category.value,
            issue=str(a.get("issue") or payload.title)[:200],
            severity=a.get("severity") if a.get("severity") in {s.value for s in ReportSeverity}
            else payload.severity.value,
            confidence=confidence, summary=str(a.get("summary") or "")[:2000],
            recommended_action=str(a.get("recommended_action") or "")[:2000],
            provider=str(a.get("provider") or "mock")[:40]))
    await db.commit()
    r = (await db.execute(select(Report).options(*REPORT_LOAD).where(Report.id == rep.id)
                          .execution_options(populate_existing=True))).scalar_one()
    return report_out(r)


@api.patch("/reports/{report_id}/status")
async def update_status(report_id: str, payload: StatusIn, db: AsyncSession = Depends(get_db),
                        user: User = Depends(require_roles("admin", "superadmin"))):
    valid = ["Terkirim", "Ditinjau", "Ditangani", "Selesai", "Ditolak"]
    if payload.status not in valid:
        raise HTTPException(status_code=400, detail=f"Status harus salah satu dari {valid}")
    r = (await db.execute(select(Report).options(*REPORT_LOAD).where(Report.id == report_id))).scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan")
    if r.status == payload.status:
        raise HTTPException(status_code=400, detail=f"Laporan sudah berstatus {payload.status}")
    old = r.status
    default_note = {
        "Terkirim": "Laporan dikembalikan ke antrean peninjauan.",
        "Ditinjau": "Pengurus RT meninjau laporan dan memverifikasi kondisi lapangan.",
        "Ditangani": "Perbaikan sedang dikerjakan oleh petugas lingkungan.",
        "Selesai": "Masalah telah diselesaikan dan dikonfirmasi pengurus RT.",
        "Ditolak": "Laporan ditolak karena tidak memenuhi kriteria penanganan RT.",
    }[payload.status]
    r.status = payload.status
    r.resolved_at = datetime.now(timezone.utc) if payload.status == "Selesai" else None
    db.add(ReportStatusEvent(report_id=r.id, from_status=old, to_status=payload.status,
                             note=(payload.note or default_note)[:400], changed_by=user.name))
    if r.reporter_id:
        db.add(Notification(user_id=r.reporter_id, report_id=r.id,
                            title=f"Laporan Anda kini {payload.status.lower()}",
                            body=f"“{r.title}” diperbarui dari {old} menjadi {payload.status} oleh {user.name}."))
    await db.commit()
    r = (await db.execute(select(Report).options(*REPORT_LOAD).where(Report.id == report_id)
                          .execution_options(populate_existing=True))).scalar_one()
    return report_out(r)


@api.get("/reports/map")
async def reports_map(db: AsyncSession = Depends(get_db), user: User = Depends(require_roles("admin", "superadmin"))):
    rows = (await db.execute(select(Report).order_by(desc(Report.created_at)))).scalars().all()
    points = [{"id": r.id, "title": r.title, "category": r.category, "severity": r.severity,
               "status": r.status, "rt": r.rt, "lat": r.lat, "lng": r.lng,
               "created_at": iso(r.created_at)} for r in rows]
    hotspots: dict[str, dict] = {}
    for r in rows:
        h = hotspots.setdefault(r.rt, {"rt": r.rt, "total": 0, "urgent": 0, "open": 0,
                                       "lat": r.lat, "lng": r.lng})
        h["total"] += 1
        if r.severity == "HIGH":
            h["urgent"] += 1
        if r.status in ("Terkirim", "Ditinjau", "Ditangani"):
            h["open"] += 1
    return {"points": points, "hotspots": sorted(hotspots.values(), key=lambda h: -h["urgent"]),
            "center": {"lat": RT_COORD["09"][0], "lng": RT_COORD["09"][1]}}


@api.get("/notifications")
async def list_notifications(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (await db.execute(select(Notification).where(Notification.user_id == user.id)
                             .order_by(desc(Notification.created_at)).limit(30))).scalars().all()
    return {"unread": sum(1 for n in rows if not n.read),
            "items": [{"id": n.id, "title": n.title, "body": n.body, "read": n.read,
                       "report_id": n.report_id, "created_at": iso(n.created_at)} for n in rows]}


@api.post("/notifications/read")
async def read_notifications(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (await db.execute(select(Notification).where(Notification.user_id == user.id,
                                                       Notification.read == False))).scalars().all()
    for n in rows:
        n.read = True
    await db.commit()
    return {"ok": True, "updated": len(rows)}


@api.get("/files/{path:path}")
async def get_file(path: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    # Admin/superadmin: semua berkas. Resident: hanya gambar laporan miliknya
    # (bukti kas admin-only). Tolak sebagai 404 agar tidak membocorkan keberadaan.
    if user.role not in ("admin", "superadmin"):
        own = (await db.execute(select(Report.image_path).where(Report.reporter_id == user.id))).scalars().all()
        if not file_access_allowed(user.role, path, own):
            raise HTTPException(status_code=404, detail="Berkas tidak ditemukan")
    try:
        data, ct = await storage.get_object_async(path)
    except Exception:
        raise HTTPException(status_code=404, detail="Berkas tidak ditemukan")
    return Response(content=data, media_type=ct,
                    headers={"Cache-Control": "private, max-age=300"})


# ---------- residents ----------
def resident_out(r: Resident) -> dict:
    return {"id": r.id, "name": r.name, "rt": r.rt, "rw": r.rw, "phone": r.phone,
            "status": r.status, "role_label": r.role_label,
            "household_id": r.household_id,
            "household": r.household.code if r.household else "-",
            "address": r.household.address if r.household else "-",
            "last_activity": iso(r.last_activity)}


def household_out(h: Household) -> dict:
    return {"id": h.id, "code": h.code, "head_name": h.head_name, "address": h.address,
            "rt": h.rt, "rw": h.rw, "members_count": h.members_count,
            "residents": [r.name for r in h.residents]}


@api.get("/residents")
async def list_residents(response: Response, db: AsyncSession = Depends(get_db),
                         user: User = Depends(require_roles("admin", "superadmin")),
                         q: Optional[str] = None, rt: Optional[str] = None,
                         limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Resident).options(selectinload(Resident.household))
    if rt:
        stmt = stmt.where(Resident.rt == rt)
    if q:
        stmt = stmt.where(Resident.name.ilike(f"%{q.strip()}%"))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(Resident.name).limit(limit).offset(offset))).scalars().all()
    return [resident_out(r) for r in rows]


@api.post("/residents")
async def create_resident(payload: ResidentIn, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    if payload.household_id:
        hh = (await db.execute(select(Household).where(Household.id == payload.household_id))).scalar_one_or_none()
        if not hh:
            raise HTTPException(status_code=400, detail="Rumah tangga tidak ditemukan")
    r = Resident(name=payload.name, rt=payload.rt, rw=payload.rw or DEFAULT_RW,
                 phone=payload.phone, status=payload.status, role_label=payload.role_label,
                 household_id=payload.household_id)
    db.add(r)
    await db.commit()
    audit("resident.create", user, r.id)
    r = (await db.execute(select(Resident).options(selectinload(Resident.household))
                          .where(Resident.id == r.id))).scalar_one()
    return resident_out(r)


@api.patch("/residents/{resident_id}")
async def update_resident(resident_id: str, payload: ResidentPatch, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    r = (await db.execute(select(Resident).options(selectinload(Resident.household))
                          .where(Resident.id == resident_id))).scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Warga tidak ditemukan")
    data = payload.model_dump(exclude_unset=True)
    if data.get("household_id"):
        hh = (await db.execute(select(Household).where(Household.id == data["household_id"]))).scalar_one_or_none()
        if not hh:
            raise HTTPException(status_code=400, detail="Rumah tangga tidak ditemukan")
    for k, v in data.items():
        setattr(r, k, v)
    r.last_activity = datetime.now(timezone.utc)
    await db.commit()
    audit("resident.update", user, r.id)
    await db.refresh(r)
    return resident_out(r)


@api.delete("/residents/{resident_id}")
async def delete_resident(resident_id: str, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    r = (await db.execute(select(Resident).where(Resident.id == resident_id))).scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Warga tidak ditemukan")
    await db.delete(r)
    await db.commit()
    audit("resident.delete", user, resident_id)
    return {"ok": True}


@api.get("/households")
async def list_households(response: Response, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin")),
                          q: Optional[str] = None, rt: Optional[str] = None,
                          limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Household).options(selectinload(Household.residents))
    if rt:
        stmt = stmt.where(Household.rt == rt)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Household.code.ilike(like), Household.head_name.ilike(like),
                              Household.address.ilike(like)))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(Household.code).limit(limit).offset(offset))).scalars().all()
    return [household_out(h) for h in rows]


@api.post("/households")
async def create_household(payload: HouseholdIn, db: AsyncSession = Depends(get_db),
                           user: User = Depends(require_roles("admin", "superadmin"))):
    exists = (await db.execute(select(Household).where(Household.code == payload.code))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Kode KK sudah dipakai")
    h = Household(code=payload.code, head_name=payload.head_name, address=payload.address,
                  rt=payload.rt, rw=payload.rw or DEFAULT_RW, members_count=payload.members_count)
    db.add(h)
    await db.commit()
    audit("household.create", user, h.id)
    h = (await db.execute(select(Household).options(selectinload(Household.residents))
                          .where(Household.id == h.id))).scalar_one()
    return household_out(h)


@api.patch("/households/{household_id}")
async def update_household(household_id: str, payload: HouseholdPatch, db: AsyncSession = Depends(get_db),
                           user: User = Depends(require_roles("admin", "superadmin"))):
    h = (await db.execute(select(Household).options(selectinload(Household.residents))
                          .where(Household.id == household_id))).scalar_one_or_none()
    if not h:
        raise HTTPException(status_code=404, detail="Rumah tangga tidak ditemukan")
    data = payload.model_dump(exclude_unset=True)
    if data.get("code") and data["code"] != h.code:
        exists = (await db.execute(select(Household).where(Household.code == data["code"]))).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=409, detail="Kode KK sudah dipakai")
    for k, v in data.items():
        setattr(h, k, v)
    await db.commit()
    audit("household.update", user, h.id)
    await db.refresh(h)
    return household_out(h)


@api.delete("/households/{household_id}")
async def delete_household(household_id: str, db: AsyncSession = Depends(get_db),
                           user: User = Depends(require_roles("admin", "superadmin"))):
    h = (await db.execute(select(Household).options(selectinload(Household.residents))
                          .where(Household.id == household_id))).scalar_one_or_none()
    if not h:
        raise HTTPException(status_code=404, detail="Rumah tangga tidak ditemukan")
    if h.residents:
        raise HTTPException(status_code=409,
                            detail="Rumah tangga masih punya warga terdata; pindahkan/hapus warganya dulu")
    await db.delete(h)
    await db.commit()
    audit("household.delete", user, household_id)
    return {"ok": True}


# ---------- finance ----------
def tx_out(t: FinanceTransaction, user: User) -> dict:
    return {"id": t.id, "date": iso(t.date), "description": t.description,
            "category": t.category, "type": t.type, "amount": money(t.amount),
            "receipt_path": t.receipt_path if user.role in ("admin", "superadmin") else "",
            "created_by": t.created_by}


@api.get("/finance")
async def list_finance(response: Response, db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user),
                       type: Optional[str] = None, category: Optional[str] = None,
                       q: Optional[str] = None,
                       limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(FinanceTransaction)
    if type:
        stmt = stmt.where(FinanceTransaction.type == type)
    if category:
        stmt = stmt.where(FinanceTransaction.category == category)
    if q:
        stmt = stmt.where(FinanceTransaction.description.ilike(f"%{q.strip()}%"))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(desc(FinanceTransaction.date))
                             .limit(limit).offset(offset))).scalars().all()
    ov = await analytics.overview(db)
    return {
        "summary": {"balance": ov["balance"], "monthly_income": ov["monthly_income"],
                    "monthly_expense": ov["monthly_expense"],
                    "transparency_score": ov["transparency_score"]},
        "total": total, "limit": limit, "offset": offset,
        "transactions": [tx_out(t, user) for t in rows],
    }


@api.post("/finance")
async def create_tx(payload: TxIn, db: AsyncSession = Depends(get_db),
                    user: User = Depends(require_roles("admin", "superadmin"))):
    t = FinanceTransaction(description=payload.description, category=payload.category,
                           type=payload.type, amount=payload.amount,
                           date=analytics.aware(payload.date) if payload.date else datetime.now(timezone.utc),
                           created_by=user.name)
    db.add(t)
    await db.commit()
    audit("finance.create", user, t.id)
    return tx_out(t, user)


@api.patch("/finance/{tx_id}")
async def update_tx(tx_id: str, payload: TxPatch, db: AsyncSession = Depends(get_db),
                    user: User = Depends(require_roles("admin", "superadmin"))):
    t = (await db.execute(select(FinanceTransaction).where(FinanceTransaction.id == tx_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(t, k, analytics.aware(v) if k == "date" and v else v)
    await db.commit()
    audit("finance.update", user, t.id)
    return tx_out(t, user)


@api.delete("/finance/{tx_id}")
async def delete_tx(tx_id: str, db: AsyncSession = Depends(get_db),
                    user: User = Depends(require_roles("admin", "superadmin"))):
    t = (await db.execute(select(FinanceTransaction).where(FinanceTransaction.id == tx_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")
    await db.delete(t)
    await db.commit()
    audit("finance.delete", user, tx_id)
    return {"ok": True}


@api.post("/finance/{tx_id}/receipt")
async def upload_receipt(tx_id: str, request: Request, file: UploadFile = File(...),
                         db: AsyncSession = Depends(get_db),
                         user: User = Depends(require_roles("admin", "superadmin"))):
    rate_limit(request, "receipt-upload", 20, 60, identity=user.id)
    t = (await db.execute(select(FinanceTransaction).where(FinanceTransaction.id == tx_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")
    allowed = {**MIME, "pdf": "application/pdf"}
    data, ext = await read_upload(file, allowed)
    try:
        stored = await storage.put_object_async(
            f"nusa/receipts/{tx_id}/{uuid.uuid4()}.{ext}", data, allowed[ext])
    except Exception as e:
        logger.warning(f"Upload bukti gagal: {e}")
        raise HTTPException(status_code=502, detail="Penyimpanan bukti sedang tidak tersedia. Coba lagi.")
    t.receipt_path = stored["path"]
    await db.commit()
    audit("finance.receipt", user, tx_id)
    return {"id": t.id, "receipt_path": t.receipt_path}


@api.get("/finance/monthly")
async def finance_monthly(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (await db.execute(select(FinanceTransaction.date, FinanceTransaction.type,
                                     FinanceTransaction.amount))).all()
    buckets: dict[str, dict] = {}
    for date, typ, amount in rows:
        k = analytics.month_key(date)
        b = buckets.setdefault(k, {"month": k, "income": Decimal("0"), "expense": Decimal("0")})
        b["income" if typ == "income" else "expense"] += Decimal(amount or 0)
    return [{"month": b["month"], "income": money(b["income"]), "expense": money(b["expense"])}
            for b in sorted(buckets.values(), key=lambda b: b["month"])[-6:]]


# ---------- announcements & activities ----------
def announcement_out(a: Announcement) -> dict:
    return {"id": a.id, "title": a.title, "body": a.body, "category": a.category,
            "pinned": a.pinned, "created_by": a.created_by, "created_at": iso(a.created_at)}


@api.get("/announcements")
async def list_announcements(response: Response, db: AsyncSession = Depends(get_db),
                             user: User = Depends(get_current_user), q: Optional[str] = None,
                             limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Announcement)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Announcement.title.ilike(like), Announcement.body.ilike(like)))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(desc(Announcement.pinned), desc(Announcement.created_at))
                             .limit(limit).offset(offset))).scalars().all()
    return [announcement_out(a) for a in rows]


@api.post("/announcements")
async def create_announcement(payload: AnnouncementIn, db: AsyncSession = Depends(get_db),
                              user: User = Depends(require_roles("admin", "superadmin"))):
    a = Announcement(title=payload.title, body=payload.body, category=payload.category,
                     pinned=payload.pinned, created_by=user.name)
    db.add(a)
    await db.commit()
    audit("announcement.create", user, a.id)
    return announcement_out(a)


@api.patch("/announcements/{ann_id}")
async def update_announcement(ann_id: str, payload: AnnouncementPatch, db: AsyncSession = Depends(get_db),
                              user: User = Depends(require_roles("admin", "superadmin"))):
    a = (await db.execute(select(Announcement).where(Announcement.id == ann_id))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Pengumuman tidak ditemukan")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    await db.commit()
    audit("announcement.update", user, a.id)
    return announcement_out(a)


@api.delete("/announcements/{ann_id}")
async def delete_announcement(ann_id: str, db: AsyncSession = Depends(get_db),
                              user: User = Depends(require_roles("admin", "superadmin"))):
    a = (await db.execute(select(Announcement).where(Announcement.id == ann_id))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Pengumuman tidak ditemukan")
    await db.delete(a)
    await db.commit()
    audit("announcement.delete", user, ann_id)
    return {"ok": True}


def activity_out(a: Activity) -> dict:
    return {"id": a.id, "name": a.name, "type": a.type, "date": iso(a.date),
            "location": a.location, "participants": a.participants,
            "target_participants": a.target_participants, "notes": a.notes}


@api.get("/activities")
async def list_activities(response: Response, db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user), q: Optional[str] = None,
                          limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    stmt = select(Activity)
    if q:
        stmt = stmt.where(Activity.name.ilike(f"%{q.strip()}%"))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total)
    rows = (await db.execute(stmt.order_by(desc(Activity.date))
                             .limit(limit).offset(offset))).scalars().all()
    return [activity_out(a) for a in rows]


@api.post("/activities")
async def create_activity(payload: ActivityIn, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    a = Activity(name=payload.name, type=payload.type,
                 date=analytics.aware(payload.date) if payload.date else datetime.now(timezone.utc),
                 location=payload.location, participants=payload.participants,
                 target_participants=payload.target_participants, notes=payload.notes)
    db.add(a)
    await db.commit()
    audit("activity.create", user, a.id)
    return activity_out(a)


@api.patch("/activities/{act_id}")
async def update_activity(act_id: str, payload: ActivityPatch, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    a = (await db.execute(select(Activity).where(Activity.id == act_id))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Kegiatan tidak ditemukan")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(a, k, analytics.aware(v) if k == "date" and v else v)
    await db.commit()
    audit("activity.update", user, a.id)
    return activity_out(a)


@api.delete("/activities/{act_id}")
async def delete_activity(act_id: str, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles("admin", "superadmin"))):
    a = (await db.execute(select(Activity).where(Activity.id == act_id))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Kegiatan tidak ditemukan")
    await db.delete(a)
    await db.commit()
    audit("activity.delete", user, act_id)
    return {"ok": True}


# ---------- AI ----------
@api.post("/ai/ask")
async def ai_ask(payload: AskIn, request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rate_limit(request, "ai-ask", 30, 60, identity=user.id)
    ctx = await analytics.build_context(db)
    # session_id dari client diabaikan; sesi selalu diturunkan server dari user.
    session_id = server_session_id(user.id)
    result = await ai_service.ask(payload.question, ctx, session_id)
    db.add(AIConversation(user_id=user.id, session_id=session_id, role="user", content=payload.question))
    db.add(AIConversation(user_id=user.id, session_id=session_id, role="assistant",
                          content=result["answer"], sources=", ".join(result["sources"])))
    await db.commit()
    return {**result, "session_id": session_id, "ai_provider": ai_service.provider_mode()}


@api.get("/ai/history")
async def ai_history(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user),
                     session_id: Optional[str] = None):
    sid = server_session_id(user.id)  # parameter session_id client diabaikan
    rows = (await db.execute(select(AIConversation)
                             .where(AIConversation.session_id == sid,
                                    AIConversation.user_id == user.id)
                             .order_by(AIConversation.created_at).limit(50))).scalars().all()
    return [{"role": r.role, "content": r.content, "sources": r.sources.split(", ") if r.sources else [],
             "created_at": iso(r.created_at)} for r in rows]


@api.post("/ai/monthly-report")
async def ai_monthly(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(require_roles("admin", "superadmin"))):
    rate_limit(request, "ai-monthly", 10, 60, identity=user.id)
    ctx = await analytics.build_context(db)
    report = await ai_service.monthly_report(ctx)
    return {**report, "generated_at": datetime.now(timezone.utc).isoformat(),
            "metrics": ctx["overview"], "period": datetime.now(timezone.utc).strftime("%B %Y"),
            "ai_provider": ai_service.provider_mode()}


# ---------- superadmin ----------
@api.get("/superadmin/overview")
async def super_overview(response: Response, db: AsyncSession = Depends(get_db),
                         user: User = Depends(require_roles("superadmin")),
                         q: Optional[str] = None,
                         limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0)):
    ov = await analytics.overview(db)
    stmt = select(User)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.name.ilike(like), User.email.ilike(like)))
    total_users = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    response.headers["X-Total-Count"] = str(total_users)
    users = (await db.execute(stmt.order_by(User.email).limit(limit).offset(offset))).scalars().all()
    ai_queries = int((await db.execute(
        select(func.count()).select_from(AIConversation)
        .where(AIConversation.role == "user"))).scalar() or 0)
    return {
        "communities": [{"name": COMMUNITY_NAME, "village": VILLAGE_NAME, "status": "Aktif",
                         "pulse": ov["pulse"], "residents": ov["residents"], "reports": ov["reports_total"]}],
        "users": [{"id": u.id, "email": u.email, "name": u.name, "role": u.role} for u in users],
        "users_total": total_users,
        "ai_provider": ai_service.provider_mode(),
        "ai_queries": ai_queries,
        "platform": {"database": "PostgreSQL", "storage": STORAGE_BACKEND, "version": "1.2.0"},
    }


@api.patch("/superadmin/users/{user_id}/role")
async def update_user_role(user_id: str, payload: RoleIn, db: AsyncSession = Depends(get_db),
                           user: User = Depends(require_roles("superadmin"))):
    """Ubah role hanya oleh superadmin; admin tidak bisa menaikkan diri
    (endpoint ini sendiri superadmin-only), superadmin tidak bisa mengubah
    role dirinya, dan superadmin terakhir tidak bisa diturunkan."""
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="Tidak bisa mengubah role akun sendiri")
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Pengguna tidak ditemukan")
    if target.role == "superadmin" and payload.role != "superadmin":
        others = int((await db.execute(select(func.count()).select_from(User).where(
            User.role == "superadmin", User.id != target.id))).scalar() or 0)
        if others == 0:
            raise HTTPException(status_code=409, detail="Superadmin terakhir tidak bisa diturunkan")
    old = target.role
    target.role = payload.role
    await db.commit()
    audit(f"user.role {old}->{payload.role}", user, target.id)
    return {"id": target.id, "email": target.email, "name": target.name, "role": target.role}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(self)")
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob: https:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' data: https://fonts.gstatic.com; "
            "script-src 'self'; connect-src 'self' https:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
    return response


app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

