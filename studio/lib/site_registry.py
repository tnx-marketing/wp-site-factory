"""Register new WordPress sites in the wp-site-factory."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SITES_DIR = ROOT / "sites"
REGISTRY_PATH = SITES_DIR / "registry.json"
STUDIO_REGISTRY = ROOT / "studio" / "registry.json"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify_site_id(value: str) -> str:
    """Derive site id from URL or name (e.g. printshopbangkok.com -> printshopbangkok)."""
    value = value.strip().lower()
    value = re.sub(r"^https?://", "", value)
    value = value.split("/")[0]
    value = re.sub(r"^www\.", "", value)
    if "." in value:
        value = value.split(".")[0]
    value = re.sub(r"[^a-z0-9]+", "", value)
    if not value:
        raise ValueError("Could not derive site id from url or name")
    return value


def mcp_server_id(site_id: str) -> str:
    return f"elementor-mcp-{site_id}"


def env_auth_key(site_id: str) -> str:
    return f"{site_id.upper().replace('-', '_')}_WP_BASIC_AUTH"


def load_factory_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return {"default_site": "thainexus", "sites": []}
    return json.loads(REGISTRY_PATH.read_text())


def save_factory_registry(data: dict[str, Any]) -> None:
    REGISTRY_PATH.write_text(json.dumps(data, indent=2) + "\n")


def site_exists(site_id: str) -> bool:
    return (SITES_DIR / site_id / "site.json").exists()


def register_site(
    *,
    url: str,
    name: str,
    site_id: str | None = None,
    language: str = "en",
    brand_voice: str = "",
    seo_min_score: int = 80,
    seo_target_score: int = 95,
    assign_style: str | None = None,
) -> dict[str, Any]:
    """Create site folder, config files, and registry entry."""
    url = url.strip().rstrip("/")
    if not url.startswith("http"):
        url = f"https://{url}"

    site_id = site_id or slugify_site_id(url)
    if site_exists(site_id):
        raise ValueError(f"Site already registered: {site_id}")

    site_dir = SITES_DIR / site_id
    site_dir.mkdir(parents=True)
    (site_dir / "exports").mkdir()
    (site_dir / "builds").mkdir()
    (site_dir / "assets" / "brand").mkdir(parents=True)

    host = url.replace("https://", "").replace("http://", "").split("/")[0]
    if not brand_voice:
        brand_voice = f"{name} - professional web presence for {host}"

    site_cfg = {
        "id": site_id,
        "name": name,
        "url": url,
        "mcp_server": mcp_server_id(site_id),
        "mu_plugin_namespace": "thainexus/v1",
        "language": language,
        "brand_voice": brand_voice,
        "design_reference": f"sites/{site_id}/design-reference-pages.json",
        "exports_dir": f"sites/{site_id}/exports",
        "builds_dir": f"sites/{site_id}/builds",
        "seo_min_score": seo_min_score,
        "seo_target_score": seo_target_score,
        "seo_gate": {
            "min_internal_links": 3,
            "min_external_links": 1,
            "long_form_words": 2500,
            "standard_words": 600,
        },
    }
    (site_dir / "site.json").write_text(json.dumps(site_cfg, indent=2) + "\n")

    design_ref = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "site": host,
        "mcp_server": mcp_server_id(site_id),
        "workflow": (
            f"Before building any {name} page, export 2-4 reference pages with "
            f"elementor-mcp-export-page on {mcp_server_id(site_id)}. "
            f"Save to sites/{site_id}/exports/. "
            f"Refresh Elementor globals with: python3 scripts/fetch-elementor-globals.py --site {site_id}"
        ),
        "global_kit": {
            "container_width_px": 1200,
            "system_colors": [],
            "custom_colors": [],
            "hardcoded_surfaces": {},
        },
        "reference_pages": [],
    }
    (site_dir / "design-reference-pages.json").write_text(json.dumps(design_ref, indent=2) + "\n")

    checklist = {
        "site_id": site_id,
        "registered_at": _now(),
        "wordpress": [
            "Install Elementor (Pro if available)",
            "Install MCP Tools for Elementor plugin",
            "Upload wordpress/fix-rest-auth.php to wp-content/mu-plugins/",
            "Create WordPress Application Password (Users > Profile > Application Passwords)",
            "If Wordfence: allowlist /wp-json/mcp/* and /wp-json/thainexus/v1/*",
        ],
        "factory": [
            f"Set secrets via Studio Site secrets panel or: python3 scripts/site_secrets.py --site {site_id} --prompt",
            f"Assign a design style in Studio (Design Styles tab) or studio/registry.json",
            f"Export 2-4 reference pages to sites/{site_id}/exports/",
            f"Run: python3 scripts/fetch-elementor-globals.py --site {site_id}",
        ],
    }
    (site_dir / "onboarding.checklist.json").write_text(json.dumps(checklist, indent=2) + "\n")

    registry = load_factory_registry()
    registry.setdefault("sites", []).append(
        {
            "id": site_id,
            "name": name,
            "url": url,
            "mcp_server": mcp_server_id(site_id),
            "config": f"sites/{site_id}/site.json",
        }
    )
    save_factory_registry(registry)

    if assign_style and (ROOT / "studio" / "design-styles" / assign_style).exists():
        studio_reg = json.loads(STUDIO_REGISTRY.read_text()) if STUDIO_REGISTRY.exists() else {"version": 1, "site_assignments": {}}
        studio_reg.setdefault("site_assignments", {})[site_id] = assign_style
        STUDIO_REGISTRY.write_text(json.dumps(studio_reg, indent=2) + "\n")

    # Import here to avoid circular import at module load
    from lib import site_secrets  # noqa: WPS433

    site_secrets.init_site_secrets(site_id)

    return {
        "site_id": site_id,
        "name": name,
        "url": url,
        "mcp_server": mcp_server_id(site_id),
        "env_auth_key": env_auth_key(site_id),
        "config_path": f"sites/{site_id}/site.json",
        "onboarding": checklist,
    }
