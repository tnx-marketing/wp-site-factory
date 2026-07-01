"""Optional R2 sync for Cloudflare Containers (ephemeral disk)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = ROOT / "studio/templates"
SITE_DNA_DIR = ROOT / "studio/site-dna"
DESIGN_STYLES_DIR = ROOT / "studio/design-styles"
REGISTRY_PATH = ROOT / "studio/registry.json"
SITES_DIR = ROOT / "sites"

_SYNC_MAP = (
    (TEMPLATES_DIR, "templates"),
    (SITE_DNA_DIR, "site-dna"),
    (DESIGN_STYLES_DIR, "design-styles"),
)


def _r2_client():
    import boto3
    from botocore.config import Config

    account_id = os.environ.get("R2_ACCOUNT_ID", "").strip()
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = os.environ.get("R2_BUCKET", "").strip()
    if not all([account_id, access_key, secret_key, bucket]):
        return None, ""
    endpoint = f"https://{account_id}.r2.cloudflarestorage.com"
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )
    return client, bucket


def r2_enabled() -> bool:
    client, bucket = _r2_client()
    return client is not None and bool(bucket)


def _upload_tree(client, bucket: str, prefix: str, local_dir: Path) -> None:
    if not local_dir.is_dir():
        return
    for path in local_dir.rglob("*"):
        if not path.is_file() or path.name.startswith("."):
            continue
        key = f"{prefix}/{path.relative_to(local_dir).as_posix()}"
        client.upload_file(str(path), bucket, key)


def _download_tree(client, bucket: str, prefix: str, local_dir: Path) -> None:
    local_dir.mkdir(parents=True, exist_ok=True)
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{prefix}/"):
        for obj in page.get("Contents") or []:
            key = obj.get("Key") or ""
            if not key or key.endswith("/"):
                continue
            rel = key[len(prefix) + 1 :]
            if not rel:
                continue
            dest = local_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            client.download_file(bucket, key, str(dest))


def sync_from_r2() -> None:
    client, bucket = _r2_client()
    if not client:
        return
    for local_dir, prefix in _SYNC_MAP:
        _download_tree(client, bucket, prefix, local_dir)
    try:
        client.download_file(bucket, "registry.json", str(REGISTRY_PATH))
    except Exception:
        pass
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix="sites/"):
        for obj in page.get("Contents") or []:
            key = obj.get("Key") or ""
            if not key.startswith("sites/"):
                continue
            dest = ROOT / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            client.download_file(bucket, key, str(dest))


def sync_to_r2() -> None:
    client, bucket = _r2_client()
    if not client:
        return
    for local_dir, prefix in _SYNC_MAP:
        _upload_tree(client, bucket, prefix, local_dir)
    if REGISTRY_PATH.exists():
        client.upload_file(str(REGISTRY_PATH), bucket, "registry.json")
    for site_assets in SITES_DIR.glob("*/assets/brand/*"):
        if site_assets.is_file():
            key = site_assets.relative_to(ROOT).as_posix()
            client.upload_file(str(site_assets), bucket, key)


def sync_file_to_r2(local_path: Path) -> None:
    client, bucket = _r2_client()
    if not client or not local_path.is_file():
        return
    for base, prefix in _SYNC_MAP:
        try:
            rel = local_path.relative_to(base)
        except ValueError:
            continue
        key = f"{prefix}/{rel.as_posix()}"
        client.upload_file(str(local_path), bucket, key)
        return
    if local_path == REGISTRY_PATH:
        client.upload_file(str(REGISTRY_PATH), bucket, "registry.json")
        return
    try:
        rel = local_path.relative_to(ROOT)
        if str(rel).startswith("sites/"):
            client.upload_file(str(local_path), bucket, rel.as_posix())
    except ValueError:
        pass
