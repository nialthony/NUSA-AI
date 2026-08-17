import mimetypes
import os
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import requests

from config import S3_BUCKET, S3_ENDPOINT_URL, S3_REGION, STORAGE_BACKEND, STORAGE_DIR

STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
storage_key = None
s3_client = None


def _safe_path(path: str) -> str:
    clean = str(path or "").replace("\\", "/").lstrip("/")
    parsed = PurePosixPath(clean)
    if not clean or any(part in {"", ".", ".."} for part in parsed.parts):
        raise ValueError("Path storage tidak valid")
    return str(parsed)


def init_storage(force: bool = False):
    global storage_key, s3_client
    if STORAGE_BACKEND == "local":
        Path(STORAGE_DIR).mkdir(parents=True, exist_ok=True)
        return STORAGE_DIR
    if STORAGE_BACKEND == "s3":
        if s3_client and not force:
            return s3_client
        import boto3

        s3_client = boto3.client("s3", region_name=S3_REGION or None, endpoint_url=S3_ENDPOINT_URL)
        return s3_client
    if storage_key and not force:
        return storage_key
    if not EMERGENT_KEY:
        raise RuntimeError("EMERGENT_LLM_KEY wajib diisi untuk STORAGE_BACKEND=emergent")
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key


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

    key = init_storage()
    resp = requests.put(
        f"{STORAGE_URL}/objects/{safe}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data,
        timeout=120,
    )
    if resp.status_code == 404:
        key = init_storage(force=True)
        resp = requests.put(
            f"{STORAGE_URL}/objects/{safe}",
            headers={"X-Storage-Key": key, "Content-Type": content_type},
            data=data,
            timeout=120,
        )
    resp.raise_for_status()
    return resp.json()


def get_object(path: str):
    if STORAGE_BACKEND == "local":
        safe = _safe_path(path.removeprefix("local/"))
        target = Path(STORAGE_DIR) / safe
        if not target.is_file():
            raise FileNotFoundError(safe)
        return target.read_bytes(), mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if STORAGE_BACKEND == "s3":
        parsed = urlparse(path)
        bucket = parsed.netloc or S3_BUCKET
        key = parsed.path.lstrip("/") if parsed.scheme == "s3" else _safe_path(path)
        if bucket != S3_BUCKET:
            raise ValueError("Bucket tidak diizinkan")
        obj = init_storage().get_object(Bucket=bucket, Key=key)
        return obj["Body"].read(), obj.get("ContentType", "application/octet-stream")

    safe = _safe_path(path)
    key = init_storage()
    resp = requests.get(f"{STORAGE_URL}/objects/{safe}", headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")
