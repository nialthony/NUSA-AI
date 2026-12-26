"""Guard konfigurasi deploy Render + Neon (tanpa jaringan/DB eksternal)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import normalize_database_url  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def test_neon_url_dinormalisasi_untuk_asyncpg():
    url = ("postgresql://user:pass@ep-xxx.ap-southeast-1.aws.neon.tech/neondb"
           "?sslmode=require&channel_binding=require")
    out = normalize_database_url(url)
    assert out.startswith("postgresql+asyncpg://user:pass@")
    assert "sslmode" not in out and "channel_binding" not in out
    assert "ssl=require" in out


def test_url_async_dan_sqlite_tidak_diutak_atik():
    assert normalize_database_url("postgresql+asyncpg://u:p@h/db") == \
        "postgresql+asyncpg://u:p@h/db"
    assert normalize_database_url("sqlite+aiosqlite:////tmp/x.db") == \
        "sqlite+aiosqlite:////tmp/x.db"
    assert normalize_database_url("") == ""


def test_render_blueprint_memuat_kontrak_deploy():
    text = (REPO / "render.yaml").read_text()
    for needle in ("runtime: docker", "plan: free", "region: singapore",
                   "healthCheckPath: /api/health",
                   "dockerfilePath: ./backend/Dockerfile",
                   "value: https://nialthony.github.io",
                   "key: COOKIE_SAMESITE", "generateValue: true",
                   "key: DATABASE_URL"):
        assert needle in text, needle
    # Secret tidak boleh tertanam di blueprint.
    assert "sync: false" in text
