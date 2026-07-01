"""Append-only audit log per template shot."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from lib.templates import template_dir


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _log_path(template_id: str) -> Path:
    return template_dir(template_id) / "audit.json"


def load_audit(template_id: str) -> list[dict[str, Any]]:
    path = _log_path(template_id)
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return data if isinstance(data, list) else data.get("events", [])


def append_audit(
    template_id: str,
    *,
    action: str,
    actor: str = "System",
    detail: str = "",
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row = {
        "id": secrets.token_hex(6),
        "action": action,
        "actor": actor.strip() or "System",
        "detail": detail.strip(),
        "at": _now(),
        "meta": meta or {},
    }
    events = load_audit(template_id)
    events.append(row)
    path = _log_path(template_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(events, indent=2))
    try:
        from lib import cloud_storage

        if cloud_storage.r2_enabled():
            cloud_storage.sync_file_to_r2(path)
    except Exception:
        pass
    return row
