"""Studio runtime config from environment."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_env_file() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val:
            os.environ.setdefault(key, val)


def load_studio_config() -> dict:
    _load_env_file()
    publish_key = os.environ.get("STUDIO_PUBLISH_KEY", "").strip()
    return {
        "public_url": os.environ.get("STUDIO_PUBLIC_URL", "http://127.0.0.1:8765").rstrip("/"),
        "require_approval": os.environ.get("STUDIO_REQUIRE_APPROVAL", "1").strip() not in ("0", "false", "no"),
        "publish_locked": bool(publish_key),
        "wp_draft_only_new": True,
        "hostname": os.environ.get("STUDIO_HOSTNAME", "studio.notifao.com"),
    }


def verify_publish_key(key: str) -> bool:
    _load_env_file()
    expected = os.environ.get("STUDIO_PUBLISH_KEY", "").strip()
    if not expected:
        return True
    return key == expected
