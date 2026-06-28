"""Load per-site config from sites/{id}/site.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITES_DIR = ROOT / "sites"


def load_registry() -> dict:
    return json.loads((SITES_DIR / "registry.json").read_text())


def site_dir(site_id: str) -> Path:
    return SITES_DIR / site_id


def load_site(site_id: str) -> dict:
    return json.loads((site_dir(site_id) / "site.json").read_text())


def mcp_server_name(site_id: str) -> str:
    return load_site(site_id)["mcp_server"]


def auth_header(site_id: str) -> str:
    mcp = json.loads((ROOT / ".cursor/mcp.json").read_text())["mcpServers"]
    server = mcp_server_name(site_id)
    if server not in mcp:
        raise KeyError(f"MCP server {server!r} not found in .cursor/mcp.json for site {site_id!r}")
    return mcp[server]["headers"]["Authorization"]


def base_url(site_id: str) -> str:
    return load_site(site_id)["url"].rstrip("/")
