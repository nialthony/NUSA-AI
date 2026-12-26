"""Unit test guard batch 1: tanpa DB eksternal / server hidup."""
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from security import (RateLimiter, file_access_allowed, google_provisioning_allowed,
                      is_own_report_image_path, server_session_id)

UID = "user-123"
UUID = "123e4567-e89b-12d3-a456-426614174000"
OWN = f"local/nusa/reports/{UID}/{UUID}.jpg"


def test_google_provisioning_default_closed():
    assert not google_provisioning_allowed("siapa@gmail.com", set(), "")
    assert not google_provisioning_allowed("", {"a@b.id"}, "b.id")
    assert google_provisioning_allowed("Warga@Example.id", {"warga@example.id"}, "")
    assert google_provisioning_allowed("warga@rt09.id", set(), "rt09.id")
    assert not google_provisioning_allowed("warga@lain.id", set(), "rt09.id")


def test_own_report_image_path():
    assert is_own_report_image_path(OWN, UID)
    assert is_own_report_image_path(f"s3://bucket/nusa/reports/{UID}/{UUID}.png", UID)
    assert is_own_report_image_path(f"nusa/reports/{UID}/{UUID}.webp", UID)
    assert not is_own_report_image_path(f"local/nusa/reports/orang-lain/{UUID}.jpg", UID)
    assert not is_own_report_image_path(f"local/nusa/receipts/tx1/{UUID}.jpg", UID)
    assert not is_own_report_image_path("../../etc/passwd", UID)
    assert not is_own_report_image_path("", UID)


def test_file_access_ownership():
    assert file_access_allowed("admin", "local/nusa/receipts/tx1/bukti.pdf", [])
    assert file_access_allowed("superadmin", "apa/saja.jpg", [])
    assert file_access_allowed("resident", OWN, [OWN])
    # varian prefix storage yang sama tetap diakui miliknya
    assert file_access_allowed("resident", f"nusa/reports/{UID}/{UUID}.jpg", [OWN])
    assert not file_access_allowed("resident", "local/nusa/receipts/tx1/bukti.pdf", [OWN])
    assert not file_access_allowed("resident", f"local/nusa/reports/orang/{UUID}.jpg", [OWN])


def test_rate_limiter_window():
    rl = RateLimiter()
    assert rl.allow("login:1.2.3.4:a@b.id", 3, 60, now=100.0)
    assert rl.allow("login:1.2.3.4:a@b.id", 3, 60, now=101.0)
    assert rl.allow("login:1.2.3.4:a@b.id", 3, 60, now=102.0)
    assert not rl.allow("login:1.2.3.4:a@b.id", 3, 60, now=103.0)
    assert rl.retry_after("login:1.2.3.4:a@b.id", 60, now=103.0) > 0
    # kunci lain tidak ikut terkunci; jendela lewat -> boleh lagi
    assert rl.allow("login:1.2.3.4:lain@b.id", 3, 60, now=103.0)
    assert rl.allow("login:1.2.3.4:a@b.id", 3, 60, now=161.0)


def test_server_session_id_ignores_client():
    assert server_session_id(UID) == f"nusa-{UID}"


def test_ai_extract_text_defensive():
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")
    import ai_service

    assert ai_service._extract_text(
        {"choices": [{"message": {"content": "halo"}}]}) == "halo"
    assert ai_service._extract_text(
        {"choices": [{"message": {"content": [{"type": "text", "text": "ha"},
                                              {"type": "text", "text": "lo"}]}}]}) == "halo"
    for bad in (None, "teks", {}, {"choices": []}, {"choices": [{"message": {}}]}):
        try:
            ai_service._extract_text(bad)
            raise AssertionError(f"harusnya gagal: {bad!r}")
        except ValueError:
            pass


def test_ai_provider_mode_mock_without_key(monkeypatch):
    import ai_service

    monkeypatch.setenv("AI_PROVIDER", "external")
    monkeypatch.delenv("AI_API_KEY", raising=False)
    assert ai_service.provider_mode() == "mock"
    monkeypatch.setenv("AI_API_KEY", "test-key")
    assert ai_service.provider_mode() == "external"


def test_seed_never_resets_existing_password(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "kata-sandi-demo-untuk-test")
    import seed as seed_mod

    existing = SimpleNamespace(email="resident@nusa.demo", password_hash="hash-lama",
                               name="Nama Lama", role="resident", phone="0800")
    calls = {"n": 0}

    class FakeResult:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

        def scalar(self):
            return self._value

    class FakeDB:
        async def execute(self, stmt):
            calls["n"] += 1
            # 3 query akun demo -> existing; query count laporan -> sudah ada data
            return FakeResult(existing if calls["n"] <= 3 else 5)

        def add(self, obj):
            raise AssertionError("seed tidak boleh menambah/mengubah akun existing")

        async def commit(self):
            pass

    asyncio.run(seed_mod.seed(FakeDB()))
    assert existing.password_hash == "hash-lama"
    assert existing.name == "Nama Lama" and existing.role == "resident"
