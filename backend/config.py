import os


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


COMMUNITY_NAME = os.environ.get("COMMUNITY_NAME", "RT 09 / RW 04").strip()
VILLAGE_NAME = os.environ.get("VILLAGE_NAME", "Desa Sukamaju").strip()
DEFAULT_RT = os.environ.get("DEFAULT_RT", "09").strip()
DEFAULT_RW = os.environ.get("DEFAULT_RW", "04").strip()
COMMUNITY_LAT = float(os.environ.get("COMMUNITY_LAT", "-6.9168"))
COMMUNITY_LNG = float(os.environ.get("COMMUNITY_LNG", "107.6188"))

CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

AUTH_COOKIE_SECURE = env_bool("AUTH_COOKIE_SECURE", default=True)
AUTH_COOKIE_SAMESITE = os.environ.get("AUTH_COOKIE_SAMESITE", "lax").strip().lower()
if AUTH_COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    AUTH_COOKIE_SAMESITE = "lax"
AUTH_COOKIE_MAX_AGE = int(os.environ.get("AUTH_COOKIE_MAX_AGE", "604800"))

SEED_DEMO_DATA = env_bool("SEED_DEMO_DATA", default=False)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_DEFAULT_ROLE = os.environ.get("GOOGLE_DEFAULT_ROLE", "resident").strip().lower()
GOOGLE_ALLOWED_DOMAIN = os.environ.get("GOOGLE_ALLOWED_DOMAIN", "").strip().lower().lstrip("@")
GOOGLE_ALLOWED_EMAILS = {
    e.strip().lower()
    for e in os.environ.get("GOOGLE_ALLOWED_EMAILS", "").split(",")
    if e.strip()
}
AI_PROVIDER = os.environ.get("AI_PROVIDER", "mock").strip().lower()
# Provider AI eksternal: API OpenAI-compatible (OpenAI/OpenRouter/Gemini-compat/dll).
AI_API_KEY = os.environ.get("AI_API_KEY", "").strip()
AI_BASE_URL = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
AI_MODEL = os.environ.get("AI_MODEL", "gpt-4o-mini").strip()
STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").strip().lower()
STORAGE_DIR = os.environ.get("STORAGE_DIR", "/var/lib/nusa-storage").strip()
S3_BUCKET = os.environ.get("S3_BUCKET", "").strip()
S3_REGION = os.environ.get("AWS_REGION", "").strip()
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "").strip() or None


def community_label() -> str:
    return f"{COMMUNITY_NAME} · {VILLAGE_NAME}"


def validate_startup_config() -> None:
    if not os.environ.get("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL wajib diisi")
    if not os.environ.get("JWT_SECRET") or len(os.environ["JWT_SECRET"]) < 32:
        raise RuntimeError("JWT_SECRET wajib diisi dan minimal 32 karakter")
    if not CORS_ORIGINS:
        raise RuntimeError("CORS_ORIGINS wajib memuat minimal satu origin")
    if STORAGE_BACKEND not in {"s3", "local"}:
        raise RuntimeError("STORAGE_BACKEND harus s3 atau local")
    if STORAGE_BACKEND == "s3" and not S3_BUCKET:
        raise RuntimeError("S3_BUCKET wajib diisi saat STORAGE_BACKEND=s3")
    if GOOGLE_DEFAULT_ROLE not in {"resident"}:
        raise RuntimeError("GOOGLE_DEFAULT_ROLE hanya boleh resident; naikkan role melalui admin")
    if AI_PROVIDER not in {"mock", "external"}:
        raise RuntimeError("AI_PROVIDER harus mock atau external")
    if AI_PROVIDER == "external" and not AI_API_KEY:
        raise RuntimeError("AI_API_KEY wajib diisi saat AI_PROVIDER=external")
    if AUTH_COOKIE_SAMESITE == "none" and not AUTH_COOKIE_SECURE:
        raise RuntimeError("AUTH_COOKIE_SECURE harus true saat AUTH_COOKIE_SAMESITE=none")
    if SEED_DEMO_DATA and not os.environ.get("DEMO_PASSWORD"):
        raise RuntimeError("DEMO_PASSWORD wajib diisi saat SEED_DEMO_DATA=true")
