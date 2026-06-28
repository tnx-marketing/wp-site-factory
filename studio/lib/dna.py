"""Load and save design DNA from saved sites in wp-site-factory."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from lib import brand_assets

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "sites/registry.json"
DNA_OVERRIDES = ROOT / "studio" / "site-dna"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_registry() -> dict[str, Any]:
    return json.loads(REGISTRY.read_text())


def list_sites() -> list[dict[str, Any]]:
    return load_registry().get("sites", [])


def site_root(site_id: str) -> Path:
    return ROOT / "sites" / site_id


def load_site_config(site_id: str) -> dict[str, Any]:
    path = site_root(site_id) / "site.json"
    if not path.exists():
        raise FileNotFoundError(f"Unknown site: {site_id}")
    return json.loads(path.read_text())


def save_site_config(site_id: str, cfg: dict[str, Any]) -> None:
    (site_root(site_id) / "site.json").write_text(json.dumps(cfg, indent=2))


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2))


def override_path(site_id: str) -> Path:
    DNA_OVERRIDES.mkdir(parents=True, exist_ok=True)
    return DNA_OVERRIDES / f"{site_id}.json"


def load_overrides(site_id: str) -> dict[str, Any]:
    path = override_path(site_id)
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def save_overrides(site_id: str, data: dict[str, Any]) -> None:
    data["updated_at"] = _now()
    _write_json(override_path(site_id), data)


def _palette_from_kit(kit: dict[str, Any], globals_summary: dict[str, Any] | None) -> dict[str, str]:
    palette: dict[str, str] = {}
    for row in kit.get("system_colors") or []:
        palette[row.get("id") or row.get("title", "").lower()] = row.get("hex", "")
    for row in kit.get("custom_colors") or []:
        key = row.get("title") or row.get("id", "")
        palette[key] = row.get("hex", "")
    hardcoded = kit.get("hardcoded_surfaces") or {}
    palette.update({f"surface_{k}": v for k, v in hardcoded.items()})
    if globals_summary and not palette:
        for row in globals_summary.get("system_colors") or []:
            palette[row.get("id", "")] = row.get("hex", "")
    return palette


def load_site_dna(site_id: str) -> dict[str, Any]:
    cfg = load_site_config(site_id)
    root = site_root(site_id)
    design_ref = _read_json(root / "design-reference-pages.json")
    globals_summary = _read_json(root / "elementor-globals-summary.json")
    overrides = load_overrides(site_id)
    mockups = sorted(str(p.relative_to(ROOT)) for p in (root / "mockups").glob("*.html")) if (root / "mockups").exists() else []
    exports = sorted(str(p.relative_to(ROOT)) for p in (root / "exports").glob("*.json")) if (root / "exports").exists() else []

    kit = (design_ref or {}).get("global_kit") or {}
    container_width = kit.get("container_width_px") or 1200
    palette = _palette_from_kit(kit, globals_summary)
    typography = (design_ref or {}).get("typography") or {}

    reference_pages = []
    if design_ref:
        for page in design_ref.get("reference_pages") or []:
            reference_pages.append(
                {
                    "post_id": page.get("post_id"),
                    "title": page.get("title"),
                    "url": page.get("url"),
                    "export": page.get("export"),
                    "use_for": page.get("use_for") or [],
                }
            )

    editable = {
        "brand_voice": overrides.get("brand_voice") or cfg.get("brand_voice") or "",
        "container_width_px": overrides.get("container_width_px") or container_width,
        "system_colors": overrides.get("system_colors") or kit.get("system_colors") or [],
        "custom_colors": overrides.get("custom_colors") or kit.get("custom_colors") or [],
        "hardcoded_surfaces": overrides.get("hardcoded_surfaces") or kit.get("hardcoded_surfaces") or {},
        "typography": overrides.get("typography") or typography,
        "studio_notes": overrides.get("studio_notes") or "",
    }

    site_name = cfg.get("name") or site_id
    manifest = brand_assets.load_manifest(site_id)
    brand = brand_assets.build_brand_tokens(site_id, site_name)

    return {
        "site_id": site_id,
        "name": site_name,
        "url": cfg.get("url"),
        "brand_voice": editable["brand_voice"],
        "container_width_px": editable["container_width_px"],
        "palette": palette,
        "typography": editable["typography"],
        "brand_assets": manifest,
        "brand": brand,
        "reference_pages": reference_pages,
        "mockups": mockups,
        "exports": exports[:12],
        "design_reference_path": str((root / "design-reference-pages.json").relative_to(ROOT)),
        "globals_summary_path": str((root / "elementor-globals-summary.json").relative_to(ROOT))
        if globals_summary
        else None,
        "editable": editable,
        "has_overrides": bool(overrides),
    }


def save_site_dna(site_id: str, payload: dict[str, Any], *, sync_to_site_files: bool = True) -> dict[str, Any]:
    """Save DNA edits to studio overrides and optionally sync to site.json + design-reference-pages.json."""
    site_root(site_id)  # validate exists
    overrides = load_overrides(site_id)

    for key in (
        "brand_voice",
        "container_width_px",
        "system_colors",
        "custom_colors",
        "hardcoded_surfaces",
        "typography",
        "studio_notes",
    ):
        if key in payload:
            overrides[key] = payload[key]

    save_overrides(site_id, overrides)

    if sync_to_site_files:
        cfg = load_site_config(site_id)
        if "brand_voice" in payload:
            cfg["brand_voice"] = payload["brand_voice"]
            save_site_config(site_id, cfg)

        ref_path = site_root(site_id) / "design-reference-pages.json"
        design_ref = _read_json(ref_path) or {"site": cfg.get("url", site_id), "reference_pages": []}
        kit = design_ref.setdefault("global_kit", {})

        if "container_width_px" in payload:
            kit["container_width_px"] = int(payload["container_width_px"])
        if "system_colors" in payload:
            kit["system_colors"] = payload["system_colors"]
        if "custom_colors" in payload:
            kit["custom_colors"] = payload["custom_colors"]
        if "hardcoded_surfaces" in payload:
            kit["hardcoded_surfaces"] = payload["hardcoded_surfaces"]
        if "typography" in payload:
            design_ref["typography"] = payload["typography"]

        design_ref["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        _write_json(ref_path, design_ref)

    return load_site_dna(site_id)
