"""Import WordPress page design into a studio design style (content only, no header/footer)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from lib import design_styles
from lib.deploy import SiteDeploy
from lib.elementor_export import export_elementor_page
from lib.page_chrome import STUDIO_CHROME_NOTICE, strip_live_page_chrome
from lib.wp_pages import resolve_wordpress_page

ROOT = Path(__file__).resolve().parents[2]


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "wp-site-factory/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not fetch page HTML: {exc}") from exc


def _build_globals_summary(site_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    settings = payload.get("settings") or {}
    custom_colors = settings.get("custom_colors") or []
    system_colors = payload.get("colors") or settings.get("system_colors") or []
    typography = payload.get("typography") or settings.get("system_typography") or []

    def color_row(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "id": c["_id"],
                "title": c.get("title", ""),
                "hex": c.get("color", ""),
                "global_ref": f"globals/colors?id={c['_id']}",
            }
            for c in items
        ]

    def typo_row(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = []
        for t in items:
            size = t.get("typography_font_size") or {}
            rows.append(
                {
                    "id": t["_id"],
                    "title": t.get("title", ""),
                    "font": t.get("typography_font_family", ""),
                    "weight": t.get("typography_font_weight", ""),
                    "size_px": size.get("size") if isinstance(size, dict) else size,
                    "global_ref": f"globals/typography?id={t['_id']}",
                }
            )
        return rows

    return {
        "site_id": site_id,
        "fetched_at": _now(),
        "source_tool": "elementor-mcp-get-global-settings",
        "kit_name": settings.get("post_title", "Default Kit"),
        "site_name": settings.get("site_name", ""),
        "container_width_px": (settings.get("container_width") or {}).get("size"),
        "system_colors": color_row(system_colors),
        "custom_colors": color_row(custom_colors),
        "system_typography": typo_row(typography),
        "custom_typography": typo_row(settings.get("custom_typography") or []),
    }


def _load_globals_summary(site_id: str) -> dict[str, Any]:
    path = ROOT / "sites" / site_id / "elementor-globals-summary.json"
    if path.exists():
        return json.loads(path.read_text())
    deployer = SiteDeploy(site_id)
    session = deployer.mcp_session()
    raw = deployer.mcp_tool(session, "elementor-mcp-get-global-settings", {})
    return _build_globals_summary(site_id, raw)


def globals_summary_to_tokens(summary: dict[str, Any]) -> dict[str, Any]:
    colors: dict[str, str] = {}
    for row in summary.get("system_colors") or []:
        rid = str(row.get("id") or "")
        hex_val = str(row.get("hex") or "")
        if not hex_val:
            continue
        if rid == "primary":
            colors["brand"] = hex_val
            colors.setdefault("ink", hex_val)
        elif rid == "secondary":
            colors["accent"] = hex_val
        elif rid == "text":
            colors["body"] = hex_val
        elif rid == "accent":
            colors.setdefault("ink", hex_val)

    for row in summary.get("custom_colors") or []:
        title = str(row.get("title") or "").lower()
        hex_val = str(row.get("hex") or "")
        if not hex_val:
            continue
        if "white" in title:
            colors["bg"] = hex_val
            colors["on_brand"] = hex_val
        elif "grey background" in title or "gray background" in title:
            colors["surface"] = hex_val
        elif "lighter grey" in title or "lighter gray" in title:
            colors["surface_alt"] = hex_val
        elif "light grey" in title or "light gray" in title:
            colors["muted"] = hex_val

    fonts: dict[str, str] = {}
    for row in summary.get("system_typography") or []:
        rid = str(row.get("id") or "")
        family = str(row.get("font") or "").strip()
        if not family:
            continue
        quoted = f'"{family}", system-ui, sans-serif'
        if rid == "primary":
            fonts["heading"] = quoted
        elif rid == "text":
            fonts["body"] = quoted
        elif rid == "accent":
            fonts["accent"] = quoted

    container = summary.get("container_width_px") or 1400
    tokens: dict[str, Any] = {
        "color": colors,
        "font": fonts,
        "space": {"container": f"{container}px", "section_x": "40px", "section_y": "80px"},
    }
    return tokens


def _reference_dir(style_id: str, post_id: int) -> Path:
    path = design_styles.style_dir(style_id) / "reference-pages" / str(post_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def import_wordpress_page_to_style(
    style_id: str,
    site_id: str,
    *,
    post_id: int | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    """Download page design into style tokens + reference snapshot (no header/footer)."""
    design_styles.load_style(style_id, include_widgets=False)
    page = resolve_wordpress_page(site_id, post_id=post_id, url=url)
    pid = int(page["post_id"])
    page_url = str(page.get("link") or url or "")

    elementor_json = export_elementor_page(site_id, pid)
    rendered = _fetch_html(page_url) if page_url else ""
    body_html = strip_live_page_chrome(rendered) if rendered else ""

    try:
        summary = _load_globals_summary(site_id)
    except Exception:
        summary = {}
    token_patch = globals_summary_to_tokens(summary) if summary else {}

    style = design_styles.load_style(style_id)
    merged_tokens = dict(style.get("tokens") or {})
    for key, val in token_patch.items():
        if isinstance(val, dict) and isinstance(merged_tokens.get(key), dict):
            merged_tokens[key] = {**merged_tokens[key], **val}
        else:
            merged_tokens[key] = val

    ref_dir = _reference_dir(style_id, pid)
    (ref_dir / "export.json").write_text(json.dumps(elementor_json, indent=2))
    if body_html:
        (ref_dir / "body.html").write_text(body_html)

    meta = design_styles.load_style(style_id, include_widgets=False)
    refs = list(meta.get("reference_pages") or [])
    refs = [r for r in refs if int(r.get("post_id") or 0) != pid]
    refs.insert(
        0,
        {
            "post_id": pid,
            "site_id": site_id,
            "title": page.get("title") or "",
            "url": page_url,
            "slug": page.get("slug") or "",
            "status": page.get("status") or "",
            "imported_at": _now(),
            "elementor_sections": len(elementor_json),
            "note": STUDIO_CHROME_NOTICE,
        },
    )
    meta["reference_pages"] = refs[:12]
    meta["tokens"] = merged_tokens
    meta["description"] = (
        meta.get("description") or ""
    ) + f"\nImported reference from {page.get('title') or pid} ({_now()})."
    design_styles.save_style(style_id, meta)

    widget_id = f"reference-page-{pid}"
    widgets = style.get("widgets") or {}
    widgets[widget_id] = {
        "type": "reference",
        "name": f"Reference: {page.get('title') or pid}",
        "description": f"Imported from WordPress post {pid}. Content sections only - no site header or footer.",
        "html": body_html[:120000] if body_html else f"<!-- Elementor export saved to reference-pages/{pid}/export.json -->",
        "css": "",
        "source": {"site_id": site_id, "post_id": pid, "url": page_url},
        "studio_chrome": False,
    }
    design_styles.save_widgets(style_id, widgets)

    return {
        "style_id": style_id,
        "site_id": site_id,
        "post_id": pid,
        "title": page.get("title"),
        "url": page_url,
        "wp_status": page.get("status"),
        "elementor_sections": len(elementor_json),
        "tokens_updated": bool(token_patch),
        "reference_dir": str(ref_dir.relative_to(ROOT)),
        "widget_id": widget_id,
        "message": "Page design imported. Header and footer were skipped (Elementor site templates).",
    }
