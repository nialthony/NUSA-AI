"""Storage lokal (volume) atau S3/S3-compatible. Tanpa proxy pihak ketiga."""
import mimetypes
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from config import S3_BUCKET, S3_ENDPOINT_URL, S3_REGION, STORAGE_BACKEND, STORAGE_DIR

s3_client = None


def _safe_path(path: str) -> str:
    clean = str(path or "").replace("\\", "/").lstrip("/")
    parsed = PurePosixPath(clean)
    if not clean or any(part in {"", ".", ".."} for part in parsed.parts):
        raise ValueError("Path storage tidak valid")
    return str(parsed)


def init_storage(force: bool = False):
    global s3_client
    if STORAGE_BACKEND == "local":
        Path(STORAGE_DIR).mkdir(parents=True, exist_ok=True)
        return STORAGE_DIR
    if STORAGE_BACKEND == "s3":
        if s3_client and not force:
            return s3_client
        import boto3

        s3_client = boto3.client("s3", region_name=S3_REGION or None, endpoint_url=S3_ENDPOINT_URL)
        return s3_client
    raise RuntimeError("STORAGE_BACKEND harus s3 atau local")


def put_object(path: str, data: bytes, content_type: str) -> dict:
    safe = _safe_path(path)
    if STORAGE_BACKEND == "local":
        root = Path(init_storage())
        target = root / safe
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return {"path": f"local/{safe}", "content_type": content_type}
    if STORAGE_BACKEND == "s3":
        init_storage().put_object(Bucket=S3_BUCKET, Key=safe, Body=data, ContentType=content_type)
        return {"path": f"s3://{S3_BUCKET}/{safe}", "content_type": content_type}
    raise RuntimeError("STORAGE_BACKEND harus s3 atau local")


def get_object(path: str):
    if STORAGE_BACKEND == "local":
        safe = _safe_path(path.removeprefix("local/"))
        # Path lama tanpa prefix local/ tetap bisa dibaca dari volume yang sama.
        target = Path(STORAGE_DIR) / safe
        if not target.is_file():
            raise FileNotFoundError(safe)
        return target.read_bytes(), mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if STORAGE_BACKEND == "s3":
        parsed = urlparse(path)
        if parsed.scheme == "s3":
            bucket = parsed.netloc
            key = _safe_path(parsed.path.lstrip("/"))
        else:
            bucket = S3_BUCKET
            key = _safe_path(path.removeprefix("local/"))
        if bucket != S3_BUCKET:
            raise ValueError("Bucket tidak diizinkan")
        obj = init_storage().get_object(Bucket=bucket, Key=key)
        return obj["Body"].read(), obj.get("ContentType", "application/octet-stream")
    raise RuntimeError("STORAGE_BACKEND harus s3 atau local")


async def put_object_async(path: str, data: bytes, content_type: str) -> dict:
    """put_object tanpa memblokir event loop (I/O file/S3 di thread)."""
    import asyncio

    return await asyncio.to_thread(put_object, path, data, content_type)


async def get_object_async(path: str):
    import asyncio

    return await asyncio.to_thread(get_object, path)
