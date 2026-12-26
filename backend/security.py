"""Guard keamanan murni (tanpa DB) supaya mudah diuji unit.

Rate limiter in-memory: cukup untuk satu instance. Deployment multi-instance
butuh limiter bersama (mis. Redis) — dicatat sebagai batasan batch ini.
"""
import re
import threading
import time
from collections import defaultdict, deque

_IMAGE_EXT = r"(?:jpg|jpeg|png|webp)"
_UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"


class RateLimiter:
    """Sliding-window sederhana per kunci (endpoint + IP/user)."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: float, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits[key]
            cutoff = now - window_seconds
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def retry_after(self, key: str, window_seconds: float, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return 0
            return max(1, int(q[0] + window_seconds - now) + 1)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def google_provisioning_allowed(email: str, allowed_emails, allowed_domain: str) -> bool:
    """Akun Google BARU hanya boleh dibuat bila email/domain masuk allowlist.

    Default (keduanya kosong) = tertutup. User yang sudah ada tidak melewati
    fungsi ini, jadi mereka tetap bisa login.
    """
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return False
    if email in {str(e).strip().lower() for e in (allowed_emails or []) if str(e).strip()}:
        return True
    domain = (allowed_domain or "").strip().lower().lstrip("@")
    return bool(domain) and email.rsplit("@", 1)[-1] == domain


def is_own_report_image_path(path: str, user_id: str) -> bool:
    """Path gambar laporan sah hanya pola hasil upload user itu sendiri.

    Bentuk yang diterima: [local/|s3://<bucket>/]nusa/reports/<user_id>/<uuid>.<ext>
    """
    if not path or not user_id:
        return False
    pattern = (
        r"^(?:local/|s3://[^/]+/)?nusa/reports/"
        + re.escape(str(user_id))
        + r"/" + _UUID + r"\." + _IMAGE_EXT + r"$"
    )
    return re.match(pattern, str(path).strip()) is not None


def normalize_storage_path(path: str) -> str:
    """Samakan varian prefix storage untuk perbandingan kepemilikan."""
    p = str(path or "").strip().replace("\\", "/").lstrip("/")
    if p.startswith("local/"):
        return p[len("local/"):]
    if p.startswith("s3://"):
        rest = p[len("s3://"):]
        return rest.split("/", 1)[1] if "/" in rest else rest
    return p


def file_access_allowed(role: str, path: str, own_report_image_paths) -> bool:
    """Admin/superadmin semua file; resident hanya gambar laporannya sendiri.

    Bukti kas (receipt) dengan demikian admin-only. Path lain ditolak.
    """
    if role in {"admin", "superadmin"}:
        return True
    target = normalize_storage_path(path)
    return any(normalize_storage_path(p) == target for p in (own_report_image_paths or []) if p)


def server_session_id(user_id: str) -> str:
    return f"nusa-{user_id}"


def detect_image_type(data: bytes) -> str | None:
    """Deteksi format gambar dari magic bytes, bukan ekstensi nama file."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:5] == b"%PDF-":
        return "pdf"
    return None


def upload_type_matches(ext: str, data: bytes) -> bool:
    """Ekstensi yang diklaim harus cocok dengan isi file sebenarnya."""
    detected = detect_image_type(data)
    if detected is None:
        return False
    ext = (ext or "").lower().lstrip(".")
    if ext in {"jpg", "jpeg"}:
        return detected == "jpeg"
    return ext == detected
