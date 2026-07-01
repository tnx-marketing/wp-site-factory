"""Import a live WordPress page into a studio shot for edit and re-publish."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from lib import design_styles, templates
from lib.elementor_export import export_elementor_page
from lib.elementor_preview import build_elementor_preview_html
from lib.page_chrome import STUDIO_CHROME_NOTICE
from lib.wp_pages import resolve_wordpress_page

ROOT = Path(__file__).resolve().parents[2]


def _fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; wp-site-factory/1.0)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not fetch page HTML: {exc}") from exc


def _style_id_for_site(site_id: str, style_id: str | None = None) -> str | None:
    sid = style_id
    if not sid:
        try:
            sid = design_styles.get_style_for_site(site_id)["id"]
        except KeyError:
            return None
    try:
        design_styles.load_style(sid, include_widgets=False)
        return sid
    except FileNotFoundError:
        return None


def _canonical_path(page_url: str) -> str:
    try:
        path = urlparse(page_url).path or "/"
        return path if path.endswith("/") else f"{path}/"
    except Exception:
        return "/"


def _guess_sections(html: str) -> list[str]:
    found = re.findall(r'data-section="([^"]+)"', html)
    seen: list[str] = []
    for name in found:
        if name not in seen:
            seen.append(name)
    return seen


def build_shot_from_wordpress_page(
    site_id: str,
    *,
    post_id: int | None = None,
    url: str | None = None,
    style_id: str | None = None,
) -> dict[str, Any]:
    """Fetch page content + Elementor export for a new or existing shot."""
    page = resolve_wordpress_page(site_id, post_id=post_id, url=url)
    pid = int(page["post_id"])
    page_url = str(page.get("link") or url or "")
    if not page_url:
        raise ValueError(f"Page {pid} has no public URL to fetch")

    elementor_json = export_elementor_page(site_id, pid)
    rendered = _fetch_html(page_url)
    title = str(page.get("title") or f"Page {pid}")
    preview_html = build_elementor_preview_html(
        rendered,
        page_url=page_url,
        title=title,
        post_id=pid,
    )
    resolved_style_id = _style_id_for_site(site_id, style_id)
    sections = _guess_sections(preview_html)

    return {
        "site_id": site_id,
        "post_id": pid,
        "title": title,
        "url": page_url,
        "wp_status": page.get("status") or "",
        "slug": page.get("slug") or "",
        "canonical_path": _canonical_path(page_url),
        "style_id": resolved_style_id,
        "preview_html": preview_html,
        "elementor_json": elementor_json,
        "sections": sections,
    }


def _save_elementor_export(template_id: str, elementor_json: list[dict[str, Any]]) -> str:
    path = templates.template_dir(template_id) / "elementor-export.json"
    path.write_text(json.dumps({"json": elementor_json}, indent=2))
    return str(path.relative_to(ROOT))


def _deploy_meta_from_page(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "page_mode": "existing",
        "post_id": int(payload["post_id"]),
        "slug": payload.get("slug") or "",
        "canonical_path": payload.get("canonical_path") or "/",
        "live_url": payload.get("url") or "",
        "wp_status": payload.get("wp_status") or "",
        "source": "wordpress_import",
        "source_post_id": int(payload["post_id"]),
        "preview_mode": "elementor",
        "preview_dirty": False,
    }


def import_wordpress_page_as_shot(
    site_id: str,
    *,
    post_id: int | None = None,
    url: str | None = None,
    style_id: str | None = None,
) -> dict[str, Any]:
    """Create a new shot from a live WordPress page (body only, no theme header/footer)."""
    payload = build_shot_from_wordpress_page(
        site_id, post_id=post_id, url=url, style_id=style_id
    )
    notes = (
        f"Imported from WordPress post {payload['post_id']}. "
        f"{STUDIO_CHROME_NOTICE} Publish back to the same page when ready."
    )
    meta = templates.create_template(
        title=payload["title"],
        site_id=site_id,
        preview_html=payload["preview_html"],
        status="draft",
        sections=payload["sections"],
        notes=notes,
    )
    template_id = meta["id"]
    if payload.get("style_id"):
        meta["style_id"] = payload["style_id"]
    meta["deploy"] = _deploy_meta_from_page(payload)
    export_rel = _save_elementor_export(template_id, payload["elementor_json"])
    meta["deploy"]["elementor_export"] = export_rel
    meta["deploy"]["elementor_sections"] = len(payload["elementor_json"])
    templates.save_meta(template_id, meta)

    return {
        "template_id": template_id,
        "site_id": site_id,
        "post_id": payload["post_id"],
        "title": payload["title"],
        "url": payload["url"],
        "wp_status": payload.get("wp_status"),
        "style_id": payload.get("style_id"),
        "sections": payload["sections"],
        "elementor_sections": len(payload["elementor_json"]),
        "message": "Page imported as a shot. Open it to edit, then publish changes back to WordPress.",
    }


def pull_page_into_shot(template_id: str, site_id: str, post_id: int) -> dict[str, Any]:
    """Replace an existing shot preview with live WordPress page content."""
    meta = templates.load_meta(template_id)
    payload = build_shot_from_wordpress_page(
        site_id,
        post_id=int(post_id),
        style_id=meta.get("style_id"),
    )

    templates.save_revision(
        template_id,
        templates.load_preview_html(template_id),
        note=f"Before pull from WP post {post_id}",
        actor="Studio",
    )
    templates.save_preview_html(template_id, payload["preview_html"], snapshot_revision=False)

    export_rel = _save_elementor_export(template_id, payload["elementor_json"])
    meta.setdefault("deploy", {})
    meta["deploy"].update(_deploy_meta_from_page(payload))
    meta["deploy"]["elementor_export"] = export_rel
    meta["deploy"]["elementor_sections"] = len(payload["elementor_json"])
    meta["sections"] = payload["sections"] or meta.get("sections") or []
    if meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_meta(template_id, meta)

    return {
        "template_id": template_id,
        "site_id": site_id,
        "post_id": int(post_id),
        "title": payload["title"],
        "url": payload["url"],
        "wp_status": payload.get("wp_status"),
        "sections": payload["sections"],
        "elementor_sections": len(payload["elementor_json"]),
        "message": "Live page loaded into this shot. Edit, then publish changes to the same page.",
    }
