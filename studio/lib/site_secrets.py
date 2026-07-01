"""Read/write .env secrets for factory sites (Studio onboarding UI)."""

from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path
from typing import Any

from lib import dna

ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = ROOT / ".env"
MCP_PATH = ROOT / ".cursor" / "mcp.json"

GLOBAL_SECRET_FIELDS: list[dict[str, Any]] = [
    {
        "key": "CURSOR_API_KEY",
        "label": "Cursor API key",
        "hint": "cursor.com/dashboard → Integrations → API Keys",
        "required_for": ["cursor_agent"],
    },
    {
        "key": "ANTHROPIC_API_KEY",
        "label": "Anthropic API key",
        "hint": "Create with AI fallback when Cursor is unavailable",
        "required_for": ["create_with_ai"],
    },
    {
        "key": "STUDIO_PUBLISH_KEY",
        "label": "Studio deploy key",
        "hint": "Owner unlock for WordPress draft deploy",
        "required_for": ["deploy"],
    },
]


def site_id_to_env_prefix(site_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", site_id).upper().strip("_")


def wp_auth_env_key(site_id: str) -> str:
    return f"{site_id_to_env_prefix(site_id)}_WP_BASIC_AUTH"


def mcp_server_name(site_id: str) -> str:
    cfg = dna.load_site_config(site_id)
    return str(cfg.get("mcp_server") or f"elementor-mcp-{site_id}")


def _load_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    if not ENV_PATH.exists():
        return values
    for line in ENV_PATH.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        values[key.strip()] = val.strip().strip('"').strip("'")
    blob = values.get("STUDIO_SITE_SECRETS", "").strip()
    if blob:
        try:
            parsed = json.loads(blob)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    if v:
                        values[str(k)] = str(v)
        except json.JSONDecodeError:
            pass
    return values


def _merge_process_env(values: dict[str, str]) -> dict[str, str]:
    merged = dict(values)
    for key, val in os.environ.items():
        if val.strip():
            merged.setdefault(key, val.strip())
    return merged


def read_env() -> dict[str, str]:
    return _merge_process_env(_load_env_file())


def _mask(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "••••"
    return f"{value[:4]}…{value[-4:]}"


def site_secret_fields(site_id: str) -> list[dict[str, Any]]:
    try:
        cfg = dna.load_site_config(site_id)
    except FileNotFoundError:
        return []
    url = str(cfg.get("url") or "")
    return [
        {
            "key": wp_auth_env_key(site_id),
            "label": f"WordPress MCP auth ({cfg.get('name') or site_id})",
            "hint": f"Application password for {url}. Paste raw user:password or base64 Basic token.",
            "site_id": site_id,
            "required_for": ["mcp", "deploy", "elementor"],
            "accepts": ["raw", "base64"],
        }
    ]


def all_site_secret_fields() -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    for site in dna.list_sites():
        fields.extend(site_secret_fields(site["id"]))
    return fields


def normalize_wp_auth(value: str) -> str:
    """Return base64 Basic token (no 'Basic ' prefix) for .env storage."""
    raw = value.strip()
    if not raw:
        return ""
    if raw.lower().startswith("basic "):
        raw = raw[6:].strip()
    if ":" in raw and not re.fullmatch(r"[A-Za-z0-9+/=]+", raw):
        return base64.b64encode(raw.encode()).decode()
    try:
        decoded = base64.b64decode(raw, validate=True).decode("utf-8")
        if ":" in decoded:
            return raw
    except Exception:
        pass
    if ":" in raw:
        return base64.b64encode(raw.encode()).decode()
    return raw


def mcp_auth_token(site_id: str) -> str:
    """Base64 Basic token from .env or .cursor/mcp.json (no 'Basic ' prefix)."""
    env = read_env()
    key = wp_auth_env_key(site_id)
    if env.get(key, "").strip():
        return normalize_wp_auth(env[key])
    if not MCP_PATH.exists():
        return ""
    try:
        cfg = dna.load_site_config(site_id)
        mcp_name = str(cfg.get("mcp_server") or f"elementor-mcp-{site_id}")
        servers = json.loads(MCP_PATH.read_text()).get("mcpServers") or {}
        auth = (servers.get(mcp_name) or {}).get("headers", {}).get("Authorization", "")
        auth = auth.strip()
        if not auth or auth == "Basic":
            return ""
        return normalize_wp_auth(auth)
    except Exception:
        return ""


def is_site_auth_configured(site_id: str) -> bool:
    return bool(mcp_auth_token(site_id))


def bootstrap_env_from_mcp() -> list[str]:
    """Sync mcp.json auth into .env for sites where env key is empty (local + Cloudflare parity)."""
    synced: list[str] = []
    updates: dict[str, str] = {}
    for site in dna.list_sites():
        sid = site["id"]
        key = wp_auth_env_key(sid)
        env = _load_env_file()
        if env.get(key, "").strip():
            continue
        token = mcp_auth_token(sid)
        if token:
            updates[key] = token
            synced.append(sid)
    if updates:
        save_secrets(updates)
    return synced


def secret_status() -> dict[str, Any]:
    env = read_env()
    global_rows = []
    for field in GLOBAL_SECRET_FIELDS:
        val = env.get(field["key"], "")
        global_rows.append({**field, "configured": bool(val), "preview": _mask(val) if val else ""})

    site_rows = []
    missing_site_ids: list[str] = []
    for site in dna.list_sites():
        site_id = site["id"]
        fields = site_secret_fields(site_id)
        site_missing = []
        configured = is_site_auth_configured(site_id)
        for field in fields:
            env_val = env.get(field["key"], "")
            token = mcp_auth_token(site_id)
            preview = _mask(token or env_val) if configured else ""
            row = {
                **field,
                "configured": configured,
                "preview": preview,
                "source": "mcp.json" if configured and not env_val else ("env" if env_val else None),
            }
            site_rows.append(row)
            if not configured:
                site_missing.append(field["key"])
        if site_missing:
            missing_site_ids.append(site_id)

    return {
        "env_path": str(ENV_PATH),
        "global": global_rows,
        "sites": site_rows,
        "missing_site_ids": missing_site_ids,
        "all_configured": not any(not r["configured"] for r in global_rows + site_rows if r.get("required_for")),
    }


def save_secrets(updates: dict[str, str]) -> dict[str, Any]:
    """Merge secrets into .env. Values are written; empty string clears a key."""
    allowed = {f["key"] for f in GLOBAL_SECRET_FIELDS}
    allowed.update(f["key"] for f in all_site_secret_fields())
    allowed.update({"CURSOR_GITHUB_REF", "CURSOR_AGENT_RUNTIME"})

    normalized: dict[str, str] = {}
    for key, value in updates.items():
        if key not in allowed:
            continue
        val = str(value or "").strip()
        if key.endswith("_WP_BASIC_AUTH") and val:
            val = normalize_wp_auth(val)
        normalized[key] = val

    lines: list[str] = []
    seen: set[str] = set()
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                key = stripped.split("=", 1)[0].strip()
                if key in normalized:
                    if normalized[key]:
                        lines.append(f"{key}={normalized[key]}")
                    seen.add(key)
                    continue
            lines.append(line)

    for key, val in normalized.items():
        if key in seen:
            continue
        if val:
            lines.append(f"{key}={val}")

    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ENV_PATH.exists() and not lines:
        lines = ["# Multi-site WordPress factory", ""]
    ENV_PATH.write_text("\n".join(lines).rstrip() + "\n")

    applied_mcp: list[str] = []
    for site in dna.list_sites():
        site_id = site["id"]
        auth_key = wp_auth_env_key(site_id)
        if auth_key in normalized and normalized[auth_key]:
            if apply_mcp_auth(site_id, normalized[auth_key]):
                applied_mcp.append(site_id)

    for key, val in normalized.items():
        if val:
            os.environ[key] = val

    return {
        "saved": list(normalized.keys()),
        "applied_mcp": applied_mcp,
        "status": secret_status(),
    }


def apply_mcp_auth(site_id: str, token: str | None = None) -> bool:
    """Sync .cursor/mcp.json Authorization header from .env for one site."""
    if not MCP_PATH.exists():
        return False
    try:
        cfg = dna.load_site_config(site_id)
    except FileNotFoundError:
        return False
    env = read_env()
    auth = normalize_wp_auth(token or env.get(wp_auth_env_key(site_id), ""))
    if not auth:
        return False

    data = json.loads(MCP_PATH.read_text())
    servers = data.setdefault("mcpServers", {})
    mcp_name = str(cfg.get("mcp_server") or f"elementor-mcp-{site_id}")
    url = str(cfg.get("url") or "").rstrip("/")
    if not url:
        return False
    entry = servers.setdefault(
        mcp_name,
        {"url": f"{url}/wp-json/mcp/elementor-mcp-server", "headers": {}},
    )
    entry["url"] = f"{url}/wp-json/mcp/elementor-mcp-server"
    entry.setdefault("headers", {})["Authorization"] = f"Basic {auth}"
    MCP_PATH.write_text(json.dumps(data, indent=2) + "\n")
    return True
