"""Register new factory sites (scaffold + registry + MCP stub)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from lib import dna, site_secrets
from lib import design_styles

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "sites" / "registry.json"
MCP_PATH = ROOT / ".cursor" / "mcp.json"


def slug_from_domain(domain_or_url: str) -> str:
    raw = domain_or_url.strip().lower()
    raw = re.sub(r"^https?://", "", raw)
    raw = raw.split("/")[0]
    raw = re.sub(r"^www\.", "", raw)
    label = raw.split(".")[0]
    slug = re.sub(r"[^a-z0-9]+", "-", label).strip("-")
    return slug or "site"


def normalize_site_id(site_id: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", site_id.lower().strip())
    slug = slug.strip("-")
    if not slug:
        raise ValueError("site_id is required")
    return slug


def normalize_url(url: str) -> str:
    raw = url.strip()
    if not raw:
        raise ValueError("url is required")
    if not raw.startswith("http"):
        raw = f"https://{raw}"
    return raw.rstrip("/")


def _site_exists(site_id: str) -> bool:
    try:
        dna.load_site_config(site_id)
        return True
    except FileNotFoundError:
        return False


def connection_checklist(site_id: str) -> dict[str, Any]:
    """What the operator must provide after scaffold."""
    try:
        cfg = dna.load_site_config(site_id)
    except FileNotFoundError:
        raise ValueError(f"Unknown site: {site_id}")

    auth_key = site_secrets.wp_auth_env_key(site_id)
    mcp_name = str(cfg.get("mcp_server") or f"elementor-mcp-{site_id}")
    url = str(cfg.get("url") or "")

    return {
        "site_id": site_id,
        "name": cfg.get("name"),
        "url": url,
        "mcp_server": mcp_name,
        "steps": [
            {
                "id": "wp_app_password",
                "title": "WordPress application password",
                "detail": (
                    f"On {url}: Users → your MCP user → Application Passwords. "
                    "Create a password labeled Design Studio MCP."
                ),
                "env_key": auth_key,
                "studio_secrets": True,
            },
            {
                "id": "mcp_plugin",
                "title": "Elementor MCP plugin on WordPress",
                "detail": (
                    f"Install/activate the Elementor MCP server plugin so "
                    f"{url}/wp-json/mcp/elementor-mcp-server responds."
                ),
            },
            {
                "id": "mcp_json",
                "title": "MCP entry in .cursor/mcp.json",
                "detail": f"Server name `{mcp_name}` - auto-added on register; auth synced when you save secrets in Studio.",
            },
            {
                "id": "cursor_rules",
                "title": "Site Cursor rules (optional)",
                "detail": f"Add `.cursor/rules/{site_id}-content-design.mdc` and crawlability rule when ready.",
            },
            {
                "id": "cloudflare",
                "title": "Hosted studio secrets (production only)",
                "detail": f"Add `{auth_key}` to Cloudflare Worker secrets if using studio.notifao.com.",
            },
        ],
        "secret_fields": site_secrets.site_secret_fields(site_id),
    }


def register_site(
    *,
    site_id: str | None = None,
    name: str | None = None,
    url: str,
    template_site_id: str = "bootycenter",
) -> dict[str, Any]:
    """Scaffold site folder, registry entry, and MCP stub."""
    norm_url = normalize_url(url)
    sid = normalize_site_id(site_id or slug_from_domain(norm_url))
    if _site_exists(sid):
        return {
            "site_id": sid,
            "created": False,
            "message": f"Site `{sid}` already exists.",
            "checklist": connection_checklist(sid),
            "secrets_status": site_secrets.secret_status(),
        }

    try:
        template_cfg = dna.load_site_config(template_site_id)
    except FileNotFoundError as exc:
        raise ValueError(f"Unknown template site: {template_site_id}") from exc

    display_name = (name or sid.replace("-", " ").title()).strip()
    mcp_name = f"elementor-mcp-{sid}"
    site_dir = ROOT / "sites" / sid
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "exports").mkdir(exist_ok=True)
    (site_dir / "builds").mkdir(exist_ok=True)

    site_cfg: dict[str, Any] = {
        "id": sid,
        "name": display_name,
        "url": norm_url,
        "mcp_server": mcp_name,
        "mu_plugin_namespace": template_cfg.get("mu_plugin_namespace") or "thainexus/v1",
        "language": template_cfg.get("language") or "en",
        "brand_voice": f"{display_name} - describe brand voice in site.json",
        "design_reference": f"sites/{sid}/design-reference-pages.json",
        "exports_dir": f"sites/{sid}/exports",
        "builds_dir": f"sites/{sid}/builds",
        "seo_min_score": template_cfg.get("seo_min_score", 90),
        "seo_target_score": template_cfg.get("seo_target_score", 100),
        "seo_gate": dict(template_cfg.get("seo_gate") or {}),
    }
    (site_dir / "site.json").write_text(json.dumps(site_cfg, indent=2) + "\n")

    design_ref = {
        "site_id": sid,
        "notes": "Add post IDs from live WordPress exports via elementor-mcp-export-page.",
        "pages": [],
    }
    (site_dir / "design-reference-pages.json").write_text(json.dumps(design_ref, indent=2) + "\n")

    reg = dna.load_registry()
    sites = reg.get("sites") or []
    sites.append(
        {
            "id": sid,
            "name": display_name,
            "url": norm_url,
            "mcp_server": mcp_name,
            "config": f"sites/{sid}/site.json",
        }
    )
    reg["sites"] = sites
    REGISTRY.write_text(json.dumps(reg, indent=2) + "\n")

    mcp_data = {"mcpServers": {}}
    if MCP_PATH.exists():
        mcp_data = json.loads(MCP_PATH.read_text())
    servers = mcp_data.setdefault("mcpServers", {})
    servers[mcp_name] = {
        "url": f"{norm_url}/wp-json/mcp/elementor-mcp-server",
        "headers": {},
    }
    MCP_PATH.write_text(json.dumps(mcp_data, indent=2) + "\n")

    auth_key = site_secrets.wp_auth_env_key(sid)
    env_lines = []
    if site_secrets.ENV_PATH.exists():
        text = site_secrets.ENV_PATH.read_text()
        if auth_key not in text:
            env_lines.append(f"\n# {display_name} WordPress MCP\n{auth_key}=\n")
            site_secrets.ENV_PATH.write_text(text.rstrip() + "".join(env_lines))

    style_assigned = None
    try:
        reg_studio = design_styles.load_registry()
        template_style = (reg_studio.get("site_assignments") or {}).get(template_site_id)
        if template_style:
            design_styles.assign_style_to_site(sid, template_style)
            style_assigned = template_style
    except Exception:
        pass

    return {
        "site_id": sid,
        "created": True,
        "name": display_name,
        "url": norm_url,
        "mcp_server": mcp_name,
        "files_created": [
            f"sites/{sid}/site.json",
            f"sites/{sid}/design-reference-pages.json",
            f"sites/{sid}/exports/",
            f"sites/{sid}/builds/",
            "sites/registry.json",
            ".cursor/mcp.json",
        ],
        "checklist": connection_checklist(sid),
        "secrets_status": site_secrets.secret_status(),
        "style_assigned": style_assigned,
        "next_step": (
            f"Open Site secrets in the Cursor Agent sidebar and paste the WordPress application password "
            f"for `{auth_key}`."
        ),
    }
