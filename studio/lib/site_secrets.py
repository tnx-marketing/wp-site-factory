"""Per-site secret storage and MCP/.env wiring for wp-site-factory."""

from __future__ import annotations

import base64
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SECRETS_DIR = ROOT / ".site-secrets"
MCP_PATH = ROOT / ".cursor" / "mcp.json"
ENV_PATH = ROOT / ".env"

SECRET_FIELDS = [
    {
        "key": "wp_username",
        "label": "WordPress username",
        "hint": "Login username (not email unless that is your login)",
        "required": True,
        "sensitive": False,
    },
    {
        "key": "wp_app_password",
        "label": "WordPress Application Password",
        "hint": "From Users > Profile > Application Passwords. Keep spaces as shown.",
        "required": True,
        "sensitive": True,
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _load_site(site_id: str) -> dict[str, Any]:
    path = ROOT / "sites" / site_id / "site.json"
    if not path.exists():
        raise FileNotFoundError(f"Unknown site: {site_id}")
    return json.loads(path.read_text())


def secrets_path(site_id: str) -> Path:
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    return SECRETS_DIR / f"{site_id}.json"


def init_site_secrets(site_id: str) -> dict[str, Any]:
    path = secrets_path(site_id)
    if path.exists():
        return json.loads(path.read_text())
    data = {
        "site_id": site_id,
        "created_at": _now(),
        "updated_at": _now(),
        "values": {},
        "applied_at": None,
    }
    path.write_text(json.dumps(data, indent=2) + "\n")
    return data


def load_secrets(site_id: str) -> dict[str, Any]:
    path = secrets_path(site_id)
    if not path.exists():
        return init_site_secrets(site_id)
    return json.loads(path.read_text())


def save_secrets(site_id: str, values: dict[str, str], *, apply: bool = True) -> dict[str, Any]:
    """Merge secret values for a site. Optionally wire .env and .cursor/mcp.json."""
    data = load_secrets(site_id)
    merged = {**(data.get("values") or {})}
    for key, val in values.items():
        if val is None:
            continue
        cleaned = str(val).strip()
        if cleaned:
            merged[key] = cleaned
    data["values"] = merged
    data["updated_at"] = _now()
    secrets_path(site_id).write_text(json.dumps(data, indent=2) + "\n")

    result = {"site_id": site_id, "status": secrets_status(site_id), "applied": None}
    if apply and result["status"]["ready"]:
        result["applied"] = apply_secrets(site_id)
    return result


def basic_auth_base64(username: str, app_password: str) -> str:
    raw = f"{username}:{app_password}".encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def _env_key(site_id: str) -> str:
    return f"{site_id.upper().replace('-', '_')}_WP_BASIC_AUTH"


def _mcp_server_name(site_id: str) -> str:
    return f"elementor-mcp-{site_id}"


def secrets_status(site_id: str) -> dict[str, Any]:
    site = _load_site(site_id)
    data = load_secrets(site_id)
    values = data.get("values") or {}
    fields = []
    missing = []
    for field in SECRET_FIELDS:
        val = values.get(field["key"], "")
        configured = bool(str(val).strip())
        fields.append(
            {
                **field,
                "configured": configured,
                "preview": _mask(val) if field["sensitive"] and configured else (val if configured else ""),
            }
        )
        if field["required"] and not configured:
            missing.append(field["key"])

    ready = len(missing) == 0
    mcp_configured = _mcp_server_name(site_id) in _load_mcp_servers()
    env_configured = _env_has_key(_env_key(site_id))

    return {
        "site_id": site_id,
        "name": site.get("name"),
        "url": site.get("url"),
        "mcp_server": site.get("mcp_server"),
        "env_auth_key": _env_key(site_id),
        "fields": fields,
        "missing": missing,
        "ready": ready,
        "mcp_configured": mcp_configured,
        "env_configured": env_configured,
        "fully_wired": ready and mcp_configured and env_configured,
        "applied_at": data.get("applied_at"),
        "updated_at": data.get("updated_at"),
    }


def _mask(value: str) -> str:
    value = str(value)
    if len(value) <= 4:
        return "****"
    return f"{value[:2]}…{value[-2:]}"


def _load_mcp_servers() -> dict[str, Any]:
    if not MCP_PATH.exists():
        return {}
    try:
        return json.loads(MCP_PATH.read_text()).get("mcpServers") or {}
    except json.JSONDecodeError:
        return {}


def _env_has_key(key: str) -> bool:
    if not ENV_PATH.exists():
        return False
    for line in ENV_PATH.read_text().splitlines():
        if line.startswith(f"{key}="):
            return bool(line.split("=", 1)[1].strip())
    return False


def build_mcp_entry(site_id: str, basic_b64: str) -> dict[str, Any]:
    site = _load_site(site_id)
    url = site["url"].rstrip("/")
    return {
        "type": "http",
        "url": f"{url}/wp-json/mcp/elementor-mcp-server",
        "headers": {"Authorization": f"Basic {basic_b64}"},
    }


def apply_secrets(site_id: str) -> dict[str, Any]:
    """Write secrets to .env and .cursor/mcp.json."""
    status = secrets_status(site_id)
    if not status["ready"]:
        raise ValueError(f"Missing secrets for {site_id}: {', '.join(status['missing'])}")

    values = load_secrets(site_id)["values"]
    username = values["wp_username"]
    app_password = values["wp_app_password"]
    basic_b64 = basic_auth_base64(username, app_password)
    env_key = _env_key(site_id)
    mcp_name = _mcp_server_name(site_id)

    env_result = _upsert_env(env_key, basic_b64)
    mcp_result = _upsert_mcp(mcp_name, build_mcp_entry(site_id, basic_b64))

    data = load_secrets(site_id)
    data["applied_at"] = _now()
    secrets_path(site_id).write_text(json.dumps(data, indent=2) + "\n")

    return {
        "site_id": site_id,
        "env_key": env_key,
        "mcp_server": mcp_name,
        "env": env_result,
        "mcp": mcp_result,
        "test_command": f"python3 scripts/site_secrets.py --site {site_id} --test",
    }


def _upsert_env(key: str, value: str) -> dict[str, str]:
    lines: list[str] = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text().splitlines()
    found = False
    out: list[str] = []
    for line in lines:
        if line.startswith(f"{key}="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        if out and out[-1].strip():
            out.append("")
        out.append(f"# {key} (auto-written by site_secrets)")
        out.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(out).rstrip() + "\n")
    return {"path": str(ENV_PATH.relative_to(ROOT)), "key": key, "action": "updated" if found else "added"}


def _upsert_mcp(server_name: str, entry: dict[str, Any]) -> dict[str, str]:
    MCP_PATH.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {"mcpServers": {}}
    if MCP_PATH.exists():
        try:
            data = json.loads(MCP_PATH.read_text())
        except json.JSONDecodeError:
            data = {"mcpServers": {}}
    servers = data.setdefault("mcpServers", {})
    action = "updated" if server_name in servers else "added"
    servers[server_name] = entry
    MCP_PATH.write_text(json.dumps(data, indent=2) + "\n")
    return {"path": str(MCP_PATH.relative_to(ROOT)), "server": server_name, "action": action}


def list_all_statuses() -> list[dict[str, Any]]:
    registry = json.loads((ROOT / "sites" / "registry.json").read_text())
    rows = []
    for site in registry.get("sites") or []:
        sid = site["id"]
        try:
            rows.append(secrets_status(sid))
        except FileNotFoundError:
            continue
    return rows


def prompt_for_chat(site_id: str) -> str:
    """Return markdown the Cursor agent can paste when asking the user for secrets."""
    status = secrets_status(site_id)
    if status["fully_wired"]:
        return f"**{status['name']}** (`{site_id}`) is fully connected. MCP: `{status['mcp_server']}`."

    lines = [
        f"## Connect {status['name']} (`{site_id}`)",
        "",
        f"Site URL: {status['url']}",
        "",
        "### WordPress setup (one-time)",
        "1. Install **Elementor** and **MCP Tools for Elementor** on the live site.",
        "2. Upload `wordpress/fix-rest-auth.php` to `wp-content/mu-plugins/`.",
        "3. Create an **Application Password** at Users > Profile > Application Passwords.",
        "4. If Wordfence is active, allowlist `/wp-json/mcp/*` and `/wp-json/thainexus/v1/*`.",
        "",
        "### Secrets I need from you",
        "Reply with these two values (or use Studio **Site DNA > Site secrets** panel):",
        "",
    ]
    for field in status["fields"]:
        if not field["configured"]:
            lines.append(f"- **{field['label']}** (`{field['key']}`): {field['hint']}")
    lines.extend(
        [
            "",
            "Example reply:",
            "```",
            f"wp_username: your-admin-user",
            f"wp_app_password: xxxx xxxx xxxx xxxx xxxx xxxx",
            "```",
            "",
            "After you send them, I will save and wire MCP + `.env` automatically.",
        ]
    )
    return "\n".join(lines)


def parse_chat_secrets(text: str) -> dict[str, str]:
    """Parse user-provided secrets from chat (key: value lines)."""
    out: dict[str, str] = {}
    patterns = {
        "wp_username": re.compile(r"(?:wp[_-]?username|username)\s*[:=]\s*(.+)", re.I),
        "wp_app_password": re.compile(r"(?:wp[_-]?app[_-]?password|application[_-]?password|app[_-]?password)\s*[:=]\s*(.+)", re.I),
    }
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("```"):
            continue
        for key, pat in patterns.items():
            m = pat.search(line)
            if m:
                out[key] = m.group(1).strip().strip('"').strip("'")
    return out


def test_connection(site_id: str) -> dict[str, Any]:
    """Quick MCP initialize check using stored/applied auth."""
    import subprocess

    sys_path = str(ROOT / "scripts")
    if sys_path not in os.sys.path:
        os.sys.path.insert(0, sys_path)
    from site_config import auth_header, base_url  # noqa: WPS433

    auth = auth_header(site_id)
    base = base_url(site_id)
    init = subprocess.run(
        [
            "curl",
            "-s",
            "-o",
            "/dev/null",
            "-w",
            "%{http_code}",
            "-X",
            "POST",
            f"{base}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "site-secrets-test", "version": "1.0"},
                    },
                }
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    code = init.stdout.strip()
    ok = code in ("200", "201", "204")
    return {
        "site_id": site_id,
        "url": base,
        "http_code": code,
        "ok": ok,
        "message": "MCP endpoint reachable" if ok else f"MCP initialize returned HTTP {code} (check plugin, auth, or firewall)",
    }
