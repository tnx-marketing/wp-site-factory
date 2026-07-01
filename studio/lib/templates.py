"""Studio template storage: meta, preview HTML, threaded comments."""

from __future__ import annotations

import json
import re
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = ROOT / "studio/templates"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80] or secrets.token_hex(4)


def template_dir(template_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", template_id)
    if not safe:
        raise ValueError("Invalid template id")
    return TEMPLATES_DIR / safe


def ensure_templates_dir() -> None:
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


def _sync_path(path: Path) -> None:
    try:
        from lib import cloud_storage

        if cloud_storage.r2_enabled():
            cloud_storage.sync_file_to_r2(path)
    except Exception:
        pass


def list_templates() -> list[dict[str, Any]]:
    ensure_templates_dir()
    rows: list[dict[str, Any]] = []
    for path in sorted(TEMPLATES_DIR.iterdir()):
        if not path.is_dir() or path.name.startswith("_"):
            continue
        meta_path = path / "meta.json"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text())
        meta["id"] = path.name
        meta["has_preview"] = (path / "preview.html").exists()
        comments = load_comments(path.name)
        meta["comment_count"] = len(comments)
        meta["open_comments"] = sum(1 for c in comments if not c.get("resolved"))
        rows.append(meta)
    rows.sort(key=lambda r: r.get("updated_at") or r.get("created_at") or "", reverse=True)
    return rows


def load_meta(template_id: str) -> dict[str, Any]:
    path = template_dir(template_id) / "meta.json"
    if not path.exists():
        raise FileNotFoundError(template_id)
    meta = json.loads(path.read_text())
    meta["id"] = template_id
    return meta


def save_meta(template_id: str, meta: dict[str, Any]) -> None:
    meta["updated_at"] = _now()
    template_dir(template_id).mkdir(parents=True, exist_ok=True)
    path = template_dir(template_id) / "meta.json"
    path.write_text(json.dumps(meta, indent=2))
    _sync_path(path)


def load_comments(template_id: str) -> list[dict[str, Any]]:
    path = template_dir(template_id) / "comments.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return data if isinstance(data, list) else data.get("comments", [])


def save_comments(template_id: str, comments: list[dict[str, Any]]) -> None:
    template_dir(template_id).mkdir(parents=True, exist_ok=True)
    path = template_dir(template_id) / "comments.json"
    path.write_text(json.dumps(comments, indent=2))
    _sync_path(path)


def add_comment(template_id: str, *, author: str, text: str, section: str | None = None) -> dict[str, Any]:
    comments = load_comments(template_id)
    row = {
        "id": secrets.token_hex(6),
        "author": author.strip() or "Reviewer",
        "text": text.strip(),
        "section": (section or "").strip() or None,
        "created_at": _now(),
        "resolved": False,
    }
    if not row["text"]:
        raise ValueError("Comment text is required")
    comments.append(row)
    save_comments(template_id, comments)
    meta = load_meta(template_id)
    meta["updated_at"] = _now()
    save_meta(template_id, meta)
    return row


def resolve_comment(template_id: str, comment_id: str, resolved: bool = True) -> dict[str, Any]:
    comments = load_comments(template_id)
    for row in comments:
        if row.get("id") == comment_id:
            row["resolved"] = resolved
            save_comments(template_id, comments)
            return row
    raise KeyError(comment_id)


def create_template(
    *,
    title: str,
    site_id: str,
    preview_html: str,
    status: str = "draft",
    sections: list[str] | None = None,
    notes: str = "",
    palette: dict[str, str] | None = None,
    template_id: str | None = None,
) -> dict[str, Any]:
    ensure_templates_dir()
    tid = template_id or slugify(f"{site_id}-{title}")
    base = template_dir(tid)
    if base.exists() and (base / "meta.json").exists():
        tid = f"{tid}-{secrets.token_hex(3)}"
        base = template_dir(tid)

    base.mkdir(parents=True, exist_ok=True)
    created = _now()
    meta = {
        "title": title,
        "site_id": site_id,
        "status": status,
        "created_at": created,
        "updated_at": created,
        "sections": sections or [],
        "notes": notes,
        "palette": palette or {},
        "preview_file": "preview.html",
    }
    path_meta = base / "meta.json"
    path_meta.write_text(json.dumps(meta, indent=2))
    path_preview = base / "preview.html"
    path_preview.write_text(preview_html)
    _sync_path(path_meta)
    _sync_path(path_preview)
    save_comments(tid, [])
    meta["id"] = tid
    return meta


def preview_path(template_id: str) -> Path:
    path = template_dir(template_id) / "preview.html"
    if not path.exists():
        raise FileNotFoundError(template_id)
    return path


def load_preview_html(template_id: str) -> str:
    return preview_path(template_id).read_text()


def strip_preview_scripts(html: str) -> str:
    """Remove script tags from iframe previews (avoids errors from missing DOM hooks)."""
    return re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.IGNORECASE | re.DOTALL)


def resolve_preview_html(template_id: str) -> str:
    """Return preview HTML with design-system CSS applied when needed."""
    from lib import design_styles
    from lib.elementor_preview import is_elementor_preview_html, normalize_elementor_preview_html
    from lib.widgets_catalog import wrap_studio_preview_document

    html = load_preview_html(template_id)
    try:
        meta = load_meta(template_id)
    except FileNotFoundError:
        return html

    deploy = meta.get("deploy") or {}
    if is_elementor_preview_html(html):
        return normalize_elementor_preview_html(
            strip_preview_scripts(html),
            page_url=str(deploy.get("live_url") or ""),
            post_id=deploy.get("post_id") or deploy.get("source_post_id"),
        )
    style_id = meta.get("style_id")
    site_id = meta.get("site_id")
    if not style_id and site_id:
        try:
            style_id = design_styles.get_style_for_site(site_id)["id"]
        except KeyError:
            style_id = None

    tokens: dict[str, Any] = {}
    site_name = None
    if style_id:
        try:
            style = design_styles.load_style(style_id, include_widgets=False)
            tokens = style.get("tokens") or {}
        except FileNotFoundError:
            pass
    if site_id:
        try:
            from lib import dna

            site_dna = dna.load_site_dna(site_id)
            site_name = site_dna.get("name")
        except FileNotFoundError:
            pass

    return strip_preview_scripts(
        wrap_studio_preview_document(
        html,
        tokens,
        title=str(meta.get("title") or template_id),
        site_id=site_id,
        site_name=site_name,
    )
    )


def save_preview_html(template_id: str, html: str, *, snapshot_revision: bool = True) -> None:
    template_dir(template_id).mkdir(parents=True, exist_ok=True)
    path = template_dir(template_id) / "preview.html"
    if snapshot_revision and path.exists():
        save_revision(template_id, path.read_text(), note="auto before save")
    path.write_text(html)
    _sync_path(path)


def revisions_dir(template_id: str) -> Path:
    return template_dir(template_id) / "revisions"


def save_revision(template_id: str, html: str, *, note: str = "", actor: str = "System") -> dict[str, Any]:
    revisions_dir(template_id).mkdir(parents=True, exist_ok=True)
    rev_id = _now().replace(":", "-")
    path = revisions_dir(template_id) / f"{rev_id}.html"
    path.write_text(html)
    index_path = revisions_dir(template_id) / "index.json"
    rows: list[dict[str, Any]] = []
    if index_path.exists():
        rows = json.loads(index_path.read_text())
    row = {"id": rev_id, "saved_at": _now(), "note": note, "actor": actor, "file": path.name}
    rows.append(row)
    index_path.write_text(json.dumps(rows, indent=2))
    _sync_path(path)
    _sync_path(index_path)
    return row


def list_revisions(template_id: str) -> list[dict[str, Any]]:
    index_path = revisions_dir(template_id) / "index.json"
    if not index_path.exists():
        return []
    rows = json.loads(index_path.read_text())
    return list(reversed(rows)) if isinstance(rows, list) else []


def load_revision_html(template_id: str, revision_id: str) -> str:
    safe = re.sub(r"[^0-9T\-]", "", revision_id)
    path = revisions_dir(template_id) / f"{safe}.html"
    if not path.exists():
        raise FileNotFoundError(revision_id)
    return path.read_text()


def restore_revision(template_id: str, revision_id: str) -> dict[str, Any]:
    html = load_revision_html(template_id, revision_id)
    save_preview_html(template_id, html, snapshot_revision=True)
    meta = load_meta(template_id)
    meta["sections"] = _guess_sections_from_html(html)
    if meta.get("status") == "approved":
        meta["status"] = "review"
    save_meta(template_id, meta)
    return meta


def _guess_sections_from_html(html: str) -> list[str]:
    found = re.findall(r'data-section=["\']([^"\']+)["\']', html, flags=re.I)
    seen: list[str] = []
    for name in found:
        if name not in seen:
            seen.append(name)
    return seen


def save_deploy_meta(template_id: str, deploy: dict[str, Any]) -> dict[str, Any]:
    meta = load_meta(template_id)
    meta["deploy"] = {**(meta.get("deploy") or {}), **deploy}
    save_meta(template_id, meta)
    return meta


def reject_review(template_id: str, *, rejected_by: str = "", reason: str = "") -> dict[str, Any]:
    meta = load_meta(template_id)
    meta["status"] = "draft"
    meta["approval"] = {
        **(meta.get("approval") or {}),
        "rejected_at": _now(),
        "rejected_by": rejected_by.strip() or "Owner",
        "rejection_reason": reason.strip(),
    }
    save_meta(template_id, meta)
    return meta


def delete_template(template_id: str) -> None:
    """Remove a shot folder from studio/templates/."""
    path = template_dir(template_id)
    if not path.exists() or not (path / "meta.json").exists():
        raise FileNotFoundError(template_id)
    shutil.rmtree(path)
