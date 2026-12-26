"""Tes batch 3 correctness: skema report, uang Decimal, stats asli,
pagination/search SQL, upload magic bytes, CRUD + role.

Server dijalankan in-process (TestClient) dengan SQLite sementara.
"""
import asyncio
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="nusa-batch3-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP}/test.db"
os.environ["JWT_SECRET"] = "x" * 40
os.environ["AUTH_COOKIE_SECURE"] = "false"
os.environ["STORAGE_DIR"] = f"{_TMP}/storage"
os.environ["SEED_DEMO_DATA"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(scope="module")
def client():
    async def setup():
        from db import Base, engine, SessionLocal
        import models  # noqa: F401
        from auth import hash_password
        from models import Household, Resident, User
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.drop_all)
            await c.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            for email, name, role in [
                ("warga@test.id", "Warga Uji", "resident"),
                ("admin@test.id", "Admin Uji", "admin"),
                ("super@test.id", "Super Uji", "superadmin"),
            ]:
                db.add(User(email=email, password_hash=hash_password("kata-sandi-uji-123"),
                            name=name, role=role, phone="0800"))
            hh = Household(code="KK-9001", head_name="Warga Uji", address="Jl. Uji No. 1",
                           rt="07", rw="04", members_count=3)
            db.add(hh)
            await db.flush()
            warga = (await db.execute(
                __import__("sqlalchemy").select(User).where(User.email == "warga@test.id"))).scalar_one()
            db.add(Resident(name="Warga Uji", rt="07", rw="04", household_id=hh.id,
                            user_id=warga.id, phone="0800"))
            db.add(Resident(name="Tetangga Uji", rt="09", rw="04", phone="0801"))
            await db.commit()

    asyncio.run(setup())
    import server
    with TestClient(server.app, raise_server_exceptions=False) as c:
        yield c


def login(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": "kata-sandi-uji-123"})
    assert r.status_code == 200, r.text
    return r


# ---------- skema report ----------
def test_report_invalid_payload_422_bukan_500(client):
    login(client, "warga@test.id")
    for payload in [
        {"title": "x", "category": "Infrastruktur", "severity": "HIGH"},          # judul pendek
        {"title": "Judul cukup", "category": "KategoriNgawur", "severity": "HIGH"},
        {"title": "Judul cukup", "category": "Sampah", "severity": "PARAH"},
        {"title": "Judul cukup", "category": "Sampah", "severity": "HIGH", "lat": "abc"},
        {"title": "Judul cukup", "category": "Sampah", "severity": "HIGH", "lat": 999},
        {"title": "Judul cukup", "category": "Sampah", "severity": "HIGH", "rt": "RT09"},
        {"title": "Judul cukup", "description": "x" * 2001},
    ]:
        r = client.post("/api/reports", json=payload)
        assert r.status_code == 422, (payload, r.status_code, r.text)


def test_report_analysis_palsu_tidak_disimpan(client):
    login(client, "warga@test.id")
    r = client.post("/api/reports", json={
        "title": "Lampu mati total", "category": "Penerangan", "severity": "low",
        "analysis": {"category": "Keamanan", "issue": "PALSU", "severity": "HIGH",
                     "confidence": 0.99, "summary": "karangan", "provider": "palsu"},
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["analysis"] is None          # blok client diabaikan
    assert body["severity"] == "LOW"         # enum dinormalisasi
    assert body["rt"] == "07" and body["rw"] == "04"  # dari data warga, bukan hardcoded 09


def test_report_analysis_token_server_disimpan(client):
    login(client, "warga@test.id")
    r = client.post("/api/reports/analyze",
                    files={"file": ("foto.jpg", JPEG, "image/jpeg")},
                    data={"description": "lampu mati"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["analysis_token"] and data["image_path"]
    r2 = client.post("/api/reports", json={
        "title": data["issue"], "category": data["category"], "severity": data["severity"],
        "image_path": data["image_path"], "analysis_token": data["analysis_token"],
    })
    assert r2.status_code == 200, r2.text
    assert r2.json()["analysis"]["provider"] == data["provider"]
    # token yang sama untuk image_path lain ditolak (analysis tidak nempel)
    r3 = client.post("/api/reports", json={
        "title": "Laporan lain", "category": "Sampah", "severity": "LOW",
        "analysis_token": data["analysis_token"],
    })
    assert r3.status_code == 200 and r3.json()["analysis"] is None


# ---------- upload ----------
def test_upload_magic_bytes_dan_oversize(client):
    login(client, "warga@test.id")
    r = client.post("/api/reports/analyze",
                    files={"file": ("jahat.jpg", b"<?php echo 1; ?>", "image/jpeg")})
    assert r.status_code == 400
    r = client.post("/api/reports/analyze",
                    files={"file": ("salah.png", JPEG, "image/png")})
    assert r.status_code == 400  # ekstensi png, isi jpeg
    big = JPEG + b"\x00" * (8 * 1024 * 1024)
    r = client.post("/api/reports/analyze",
                    files={"file": ("besar.jpg", big, "image/jpeg")})
    assert r.status_code == 413


# ---------- uang Decimal + stats ----------
def test_uang_decimal_dan_validasi(client):
    login(client, "admin@test.id")
    r = client.post("/api/finance", json={
        "description": "Iuran uji", "category": "Iuran Warga", "type": "income",
        "amount": "150000.55"})
    assert r.status_code == 200, r.text
    assert r.json()["amount"] == 150000.55
    for payload in [
        {"description": "Negatif", "category": "X", "type": "income", "amount": -5},
        {"description": "Masa depan", "category": "X", "type": "income", "amount": 1000,
         "date": "2999-01-01T00:00:00Z"},
        {"description": "Tipe salah", "category": "X", "type": "transfer", "amount": 1000},
    ]:
        assert client.post("/api/finance", json=payload).status_code == 422


def test_public_stats_angka_asli_tidak_500(client):
    r = client.get("/api/public/stats")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["residents"] == 2       # bukan 1284
    assert body["households"] == 1      # bukan 382
    ov = client.get("/api/analytics/overview")
    assert ov.status_code == 200 and ov.json()["residents"] == 2


def test_pengumuman_batas_panjang(client):
    login(client, "admin@test.id")
    r = client.post("/api/announcements", json={"title": "Judul", "body": "x" * 5001})
    assert r.status_code == 422


# ---------- pagination + search SQL ----------
def test_pagination_dan_search(client):
    login(client, "admin@test.id")
    for i in range(5):
        r = client.post("/api/announcements",
                        json={"title": f"Pengumuman uji {i}", "body": "Isi pengumuman uji."})
        assert r.status_code == 200
    page1 = client.get("/api/announcements", params={"limit": 2, "offset": 0})
    page2 = client.get("/api/announcements", params={"limit": 2, "offset": 2})
    assert len(page1.json()) == 2 and len(page2.json()) == 2
    assert {a["id"] for a in page1.json()}.isdisjoint({a["id"] for a in page2.json()})
    assert int(page1.headers["X-Total-Count"]) >= 5
    found = client.get("/api/residents", params={"q": "tetangga"})
    assert [r["name"] for r in found.json()] == ["Tetangga Uji"]
    assert client.get("/api/residents", params={"limit": 9999}).status_code == 422


# ---------- CRUD + role ----------
def test_crud_dan_role(client):
    # resident tidak bisa CRUD admin
    login(client, "warga@test.id")
    assert client.post("/api/residents", json={"name": "X Y", "rt": "09"}).status_code == 403
    assert client.patch("/api/superadmin/users/apa/role",
                        json={"role": "admin"}).status_code == 403

    login(client, "admin@test.id")
    hh = client.post("/api/households", json={
        "code": "KK-9002", "head_name": "Kepala Uji", "address": "Jl. Uji No. 2",
        "rt": "09", "members_count": 2})
    assert hh.status_code == 200, hh.text
    assert client.post("/api/households", json={
        "code": "KK-9002", "head_name": "Duplikat", "address": "Jl. X", "rt": "09"}
    ).status_code == 409
    res = client.post("/api/residents", json={
        "name": "Warga Baru", "rt": "09", "household_id": hh.json()["id"]})
    assert res.status_code == 200, res.text
    rid = res.json()["id"]
    # KK berisi warga tidak bisa dihapus
    assert client.delete(f"/api/households/{hh.json()['id']}").status_code == 409
    upd = client.patch(f"/api/residents/{rid}", json={"status": "Pindah"})
    assert upd.status_code == 200 and upd.json()["status"] == "Pindah"
    assert client.delete(f"/api/residents/{rid}").status_code == 200
    assert client.delete(f"/api/households/{hh.json()['id']}").status_code == 200

    tx = client.post("/api/finance", json={
        "description": "Transaksi CRUD", "category": "Kegiatan", "type": "expense",
        "amount": 50000}).json()
    upd = client.patch(f"/api/finance/{tx['id']}", json={"amount": "60000.25"})
    assert upd.status_code == 200 and upd.json()["amount"] == 60000.25
    assert client.delete(f"/api/finance/{tx['id']}").status_code == 200

    ann = client.post("/api/announcements",
                      json={"title": "Pengumuman CRUD", "body": "Isi awal pengumuman."}).json()
    upd = client.patch(f"/api/announcements/{ann['id']}", json={"pinned": True})
    assert upd.status_code == 200 and upd.json()["pinned"] is True
    assert client.delete(f"/api/announcements/{ann['id']}").status_code == 200

    act = client.post("/api/activities", json={"name": "Kerja Bakti Uji", "participants": 10})
    assert act.status_code == 200, act.text
    upd = client.patch(f"/api/activities/{act.json()['id']}", json={"participants": 12})
    assert upd.status_code == 200 and upd.json()["participants"] == 12
    assert client.delete(f"/api/activities/{act.json()['id']}").status_code == 200


def test_ubah_role_superadmin(client):
    login(client, "super@test.id")
    users = client.get("/api/superadmin/overview").json()["users"]
    warga = next(u for u in users if u["email"] == "warga@test.id")
    super_u = next(u for u in users if u["email"] == "super@test.id")
    # tidak bisa ubah role sendiri
    assert client.patch(f"/api/superadmin/users/{super_u['id']}/role",
                        json={"role": "resident"}).status_code == 400
    r = client.patch(f"/api/superadmin/users/{warga['id']}/role", json={"role": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    r = client.patch(f"/api/superadmin/users/{warga['id']}/role", json={"role": "resident"})
    assert r.status_code == 200 and r.json()["role"] == "resident"
    assert client.patch(f"/api/superadmin/users/{warga['id']}/role",
                        json={"role": "raja"}).status_code == 422


def test_amount_tersimpan_decimal():
    from models import FinanceTransaction
    from sqlalchemy import Numeric
    assert isinstance(FinanceTransaction.__table__.c.amount.type, Numeric)
    assert Decimal("150000.55") == Decimal("150000.55")
