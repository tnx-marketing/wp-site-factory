"""Design styles: tokens, widgets, site assignments."""

from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "studio"
STYLES_DIR = STUDIO / "design-styles"
REGISTRY_PATH = STUDIO / "registry.json"

COLOR_TOKEN_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return {"version": 1, "site_assignments": {}, "agent": {}}
    return json.loads(REGISTRY_PATH.read_text())


def save_registry(data: dict[str, Any]) -> None:
    REGISTRY_PATH.write_text(json.dumps(data, indent=2))


def style_dir(style_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", style_id)
    if not safe:
        raise ValueError("Invalid style id")
    return STYLES_DIR / safe


def list_styles() -> list[dict[str, Any]]:
    STYLES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    registry = load_registry()
    assignments = registry.get("site_assignments") or {}
    assigned_to: dict[str, list[str]] = {}
    for site_id, style_id in assignments.items():
        assigned_to.setdefault(style_id, []).append(site_id)

    for path in sorted(STYLES_DIR.iterdir()):
        if not path.is_dir():
            continue
        meta_path = path / "style.json"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text())
        meta["id"] = path.name
        widgets_path = path / "widgets.json"
        meta["widget_count"] = len(json.loads(widgets_path.read_text())) if widgets_path.exists() else 0
        meta["assigned_sites"] = assigned_to.get(path.name, [])
        rows.append(meta)
    return rows


def load_style(style_id: str, *, include_widgets: bool = True) -> dict[str, Any]:
    path = style_dir(style_id) / "style.json"
    if not path.exists():
        raise FileNotFoundError(style_id)
    meta = json.loads(path.read_text())
    meta["id"] = style_id
    if include_widgets:
        wp = style_dir(style_id) / "widgets.json"
        meta["widgets"] = json.loads(wp.read_text()) if wp.exists() else {}
    return meta


def save_style(style_id: str, meta: dict[str, Any]) -> None:
    meta = {k: v for k, v in meta.items() if k not in ("id", "widgets", "widget_count", "assigned_sites")}
    meta["updated_at"] = _now()
    style_dir(style_id).mkdir(parents=True, exist_ok=True)
    (style_dir(style_id) / "style.json").write_text(json.dumps(meta, indent=2))


def save_widgets(style_id: str, widgets: dict[str, Any]) -> None:
    style_dir(style_id).mkdir(parents=True, exist_ok=True)
    (style_dir(style_id) / "widgets.json").write_text(json.dumps(widgets, indent=2))


def get_style_for_site(site_id: str) -> dict[str, Any]:
    registry = load_registry()
    style_id = (registry.get("site_assignments") or {}).get(site_id)
    if not style_id:
        raise KeyError(f"No design style assigned to site: {site_id}")
    return load_style(style_id)


def assign_style_to_site(site_id: str, style_id: str) -> dict[str, Any]:
    load_style(style_id, include_widgets=False)
    registry = load_registry()
    registry.setdefault("site_assignments", {})[site_id] = style_id
    save_registry(registry)
    return registry


def create_style(
    *,
    name: str,
    description: str = "",
    tokens: dict[str, Any] | None = None,
    style_id: str | None = None,
    widgets: dict[str, Any] | None = None,
) -> dict[str, Any]:
    STYLES_DIR.mkdir(parents=True, exist_ok=True)
    sid = style_id or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or secrets.token_hex(4)
    if style_dir(sid).exists():
        sid = f"{sid}-{secrets.token_hex(3)}"
    created = _now()
    meta = {
        "name": name,
        "description": description,
        "tokens": tokens or {},
        "created_at": created,
        "updated_at": created,
    }
    save_style(sid, meta)
    save_widgets(sid, widgets or {})
    meta["id"] = sid
    return meta


def render_widget_html(widget: dict[str, Any], tokens: dict[str, Any]) -> str:
    """Replace {{token.path}} placeholders in widget HTML/CSS."""
    html = widget.get("html") or ""
    css = widget.get("css") or ""

    def replacer(match: re.Match[str]) -> str:
        key = match.group(1)
        parts = key.split(".")
        cur: Any = tokens
        for part in parts:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return match.group(0)
        return str(cur)

    html = re.sub(r"\{\{([^}]+)\}\}", replacer, html)
    css = re.sub(r"\{\{([^}]+)\}\}", replacer, css)
    if css.strip():
        return f"<style>{css}</style>\n{html}"
    return html


def widget_catalog_summary(style_id: str) -> list[dict[str, Any]]:
    style = load_style(style_id)
    widgets = style.get("widgets") or {}
    rows = []
    for wid, w in widgets.items():
        rows.append(
            {
                "id": wid,
                "name": w.get("name", wid),
                "type": w.get("type", "misc"),
                "description": w.get("description", ""),
            }
        )
    rows.sort(key=lambda r: (r["type"], r["name"]))
    return rows


def update_widget(style_id: str, widget_id: str, widget: dict[str, Any]) -> dict[str, Any]:
    widgets_path = style_dir(style_id) / "widgets.json"
    if not widgets_path.exists():
        raise FileNotFoundError(style_id)
    widgets = json.loads(widgets_path.read_text())
    widgets[widget_id] = widget
    save_widgets(style_id, widgets)
    return widget


def delete_widget(style_id: str, widget_id: str) -> None:
    widgets_path = style_dir(style_id) / "widgets.json"
    widgets = json.loads(widgets_path.read_text())
    if widget_id not in widgets:
        raise KeyError(widget_id)
    del widgets[widget_id]
    save_widgets(style_id, widgets)


def validate_color_token_key(key: str) -> str:
    """Normalize and validate a color token key (e.g. brand, on_brand)."""
    normalized = key.strip().lower().replace("-", "_")
    if not normalized or not COLOR_TOKEN_KEY_RE.match(normalized):
        raise ValueError(
            f"Invalid color name '{key}'. Use lowercase letters, numbers, and underscores; start with a letter."
        )
    return normalized


def _replace_color_token_refs(text: str, old_key: str, new_key: str) -> str:
    if old_key == new_key or not text:
        return text
    return text.replace(f"{{{{color.{old_key}}}}}", f"{{{{color.{new_key}}}}}")


def propagate_color_renames_to_widgets(widgets: dict[str, Any], renames: dict[str, str]) -> dict[str, Any]:
    """Update {{color.*}} placeholders in widget html/css after token renames."""
    if not renames:
        return widgets
    updated = json.loads(json.dumps(widgets))
    for widget in updated.values():
        if not isinstance(widget, dict):
            continue
        for old_key, new_key in renames.items():
            if old_key == new_key:
                continue
            if "html" in widget and isinstance(widget["html"], str):
                widget["html"] = _replace_color_token_refs(widget["html"], old_key, new_key)
            if "css" in widget and isinstance(widget["css"], str):
                widget["css"] = _replace_color_token_refs(widget["css"], old_key, new_key)
    return updated


def infer_color_renames(old_colors: dict[str, Any], new_colors: dict[str, Any]) -> dict[str, str]:
    """Guess renames when keys change but hex values stay the same (e.g. JSON edit)."""
    if not isinstance(old_colors, dict) or not isinstance(new_colors, dict):
        return {}
    removed = [k for k in old_colors if k not in new_colors]
    added = [k for k in new_colors if k not in old_colors]
    if not removed or not added:
        return {}
    renames: dict[str, str] = {}
    added_left = list(added)
    for old_key in removed:
        old_hex = str(old_colors.get(old_key, "")).lower()
        match = next((nk for nk in added_left if str(new_colors.get(nk, "")).lower() == old_hex), None)
        if match:
            renames[old_key] = match
            added_left.remove(match)
    return renames


def update_style_colors(
    style_id: str,
    colors: dict[str, str],
    *,
    renames: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Set tokens.color and propagate renames into widget HTML/CSS."""
    if not isinstance(colors, dict):
        raise ValueError("colors must be an object")

    normalized_colors: dict[str, str] = {}
    for raw_key, hex_val in colors.items():
        key = validate_color_token_key(str(raw_key))
        if key in normalized_colors:
            raise ValueError(f"Duplicate color name: {key}")
        normalized_colors[key] = str(hex_val)

    normalized_renames: dict[str, str] = {}
    for old_key, new_key in (renames or {}).items():
        old_norm = validate_color_token_key(str(old_key))
        new_norm = validate_color_token_key(str(new_key))
        if old_norm == new_norm:
            continue
        if new_norm not in normalized_colors:
            raise ValueError(f"Rename target '{new_norm}' is not in the saved color list")
        normalized_renames[old_norm] = new_norm

    meta = load_style(style_id, include_widgets=False)
    tokens = dict(meta.get("tokens") or {})
    tokens["color"] = normalized_colors
    meta["tokens"] = tokens
    save_style(style_id, meta)

    if normalized_renames:
        widgets_path = style_dir(style_id) / "widgets.json"
        widgets = json.loads(widgets_path.read_text()) if widgets_path.exists() else {}
        save_widgets(style_id, propagate_color_renames_to_widgets(widgets, normalized_renames))

    return load_style(style_id)
