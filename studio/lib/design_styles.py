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
    if isinstance(meta.get("tokens"), dict):
        meta["tokens"] = normalize_style_tokens(meta["tokens"])
    if include_widgets:
        wp = style_dir(style_id) / "widgets.json"
        meta["widgets"] = json.loads(wp.read_text()) if wp.exists() else {}
    return meta


def _is_color_hex(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    v = value.strip()
    return bool(re.match(r"^#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$", v))


def normalize_style_tokens(tokens: dict[str, Any] | None) -> dict[str, Any]:
    """Keep tokens.color as hex map only; store display names in tokens.color_labels."""
    tokens = dict(tokens or {})
    color = dict(tokens.get("color") or {})
    labels = dict(tokens.get("color_labels") or {})

    nested = color.pop("labels", None)
    if isinstance(nested, dict):
        for key, label in nested.items():
            if isinstance(label, str) and label.strip():
                labels[key] = label.strip()

    clean_color: dict[str, str] = {}
    for key, value in color.items():
        if _is_color_hex(value):
            clean_color[key] = value.upper() if len(value) == 4 else value
        elif isinstance(value, dict):
            hex_val = value.get("hex") or value.get("value")
            if _is_color_hex(str(hex_val or "")):
                clean_color[key] = str(hex_val)
            label = value.get("label") or value.get("name") or value.get("title")
            if isinstance(label, str) and label.strip():
                labels[key] = label.strip()
        elif isinstance(value, str) and value.strip() and not _is_color_hex(value):
            labels[key] = value.strip()

    tokens["color"] = clean_color
    if labels:
        tokens["color_labels"] = labels
    elif "color_labels" in tokens:
        del tokens["color_labels"]
    return tokens


def apply_color_renames(tokens: dict[str, Any], renames: dict[str, Any]) -> dict[str, Any]:
    """Rename token keys in tokens.color and tokens.color_labels."""
    tokens = normalize_style_tokens(tokens)
    color = dict(tokens.get("color") or {})
    labels = dict(tokens.get("color_labels") or {})
    for old_key, new_key in (renames or {}).items():
        old_key = str(old_key)
        new_key = str(new_key)
        if not old_key or not new_key or old_key == new_key or old_key not in color:
            continue
        color[new_key] = color.pop(old_key)
        if old_key in labels:
            labels[new_key] = labels.pop(old_key)
    tokens["color"] = color
    if labels:
        tokens["color_labels"] = labels
    elif "color_labels" in tokens:
        del tokens["color_labels"]
    return tokens


def save_style(style_id: str, meta: dict[str, Any]) -> None:
    meta = {k: v for k, v in meta.items() if k not in ("id", "widgets", "widget_count", "assigned_sites")}
    if isinstance(meta.get("tokens"), dict):
        meta["tokens"] = normalize_style_tokens(meta["tokens"])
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
        value = str(cur)
        if parts and parts[0] == "font":
            return value.strip().strip('"').strip("'")
        return value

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
