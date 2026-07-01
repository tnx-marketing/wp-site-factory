"""Site chrome rules: studio builds page body only (Elementor handles header/footer)."""

from __future__ import annotations

import re
from typing import Any

STUDIO_EXCLUDED_SECTIONS = frozenset({"nav", "footer", "header"})
STUDIO_EXCLUDED_WIDGET_IDS = frozenset({"nav-standard", "footer-minimal"})
STUDIO_CHROME_NOTICE = (
    "Do not build nav, site header, or footer. Elementor theme templates provide those on the live site."
)

_SECTION_BLOCK_RE = re.compile(
    r"<(nav|header|section|footer)\b([^>]*\bdata-section=\"([^\"]+)\"[^>]*)>(.*?)</\1>",
    re.DOTALL | re.IGNORECASE,
)


def is_studio_content_section(section_name: str) -> bool:
    return (section_name or "").strip().lower() not in STUDIO_EXCLUDED_SECTIONS


def is_studio_content_widget(widget_id: str, widget: dict[str, Any] | None = None) -> bool:
    if widget_id in STUDIO_EXCLUDED_WIDGET_IDS:
        return False
    if widget and widget.get("studio_chrome"):
        return False
    wtype = (widget or {}).get("type") or ""
    if wtype in ("nav", "footer"):
        return False
    return True


def filter_content_widget_ids(widget_ids: list[str], widgets: dict[str, Any] | None = None) -> list[str]:
    widgets = widgets or {}
    return [wid for wid in widget_ids if is_studio_content_widget(wid, widgets.get(wid))]


def _strip_chrome_from_fragment(source: str) -> str:
    def _drop_block(match: re.Match[str]) -> str:
        section_name = (match.group(3) or "").lower()
        attrs = match.group(2) or ""
        widget_m = re.search(r'data-widget="([^"]+)"', attrs, re.I)
        widget_id = widget_m.group(1) if widget_m else ""
        if section_name in STUDIO_EXCLUDED_SECTIONS or widget_id in STUDIO_EXCLUDED_WIDGET_IDS:
            return ""
        return match.group(0)

    cleaned = _SECTION_BLOCK_RE.sub(_drop_block, source)
    cleaned = re.sub(r"<nav\b[^>]*>.*?</nav>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<footer\b[^>]*>.*?</footer>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(
        r'<header\b[^>]*data-section="nav"[^>]*>.*?</header>',
        "",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned


def strip_chrome_sections(html: str) -> str:
    """Remove nav/header/footer blocks. Returns body-only HTML for deploy pipelines."""
    body_match = re.search(r"(<body[^>]*>)(.*)(</body>)", html, re.DOTALL | re.IGNORECASE)
    if not body_match:
        return _strip_chrome_from_fragment(html)
    cleaned = _strip_chrome_from_fragment(body_match.group(2))
    return f"{body_match.group(1)}{cleaned}{body_match.group(3)}"


def strip_chrome_preserve_document(html: str) -> str:
    """Remove nav/header/footer but keep full HTML document with <head> styles."""
    doc_match = re.search(
        r"^(.*?<body[^>]*>)(.*)(</body>.*)$",
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if not doc_match:
        return strip_chrome_sections(html)
    pre, body_inner, post = doc_match.group(1), doc_match.group(2), doc_match.group(3)
    return f"{pre}{_strip_chrome_from_fragment(body_inner)}{post}"


def strip_live_page_chrome(html: str) -> str:
    """Extract page body from a rendered WordPress/Elementor HTML document."""
    stripped = html
    for pattern in (
        r"<header\b[^>]*\belementor-location-header\b[^>]*>.*?</header>",
        r"<footer\b[^>]*\belementor-location-footer\b[^>]*>.*?</footer>",
        r"<div\b[^>]*\belementor-location-header\b[^>]*>.*?</div>\s*(?=<div|\Z)",
        r"<div\b[^>]*\belementor-location-footer\b[^>]*>.*?</div>",
    ):
        stripped = re.sub(pattern, "", stripped, flags=re.IGNORECASE | re.DOTALL)

    for pattern in (
        r"<main\b[^>]*>(.*?)</main>",
        r'<div\b[^>]+data-elementor-type="wp-page"[^>]*>(.*?)</div>\s*(?=<footer|\Z)',
        r'<div\b[^>]+class="[^"]*\belementor\b[^"]*"[^>]+id="content"[^>]*>(.*?)</div>',
    ):
        match = re.search(pattern, stripped, re.DOTALL | re.IGNORECASE)
        if match and len(match.group(1).strip()) > 200:
            return match.group(1).strip()

    body_match = re.search(r"<body[^>]*>(.*)</body>", stripped, re.DOTALL | re.IGNORECASE)
    body = body_match.group(1) if body_match else stripped
    return strip_chrome_sections(f"<body>{body}</body>").replace("<body>", "").replace("</body>", "").strip()


def filter_section_names(sections: list[str]) -> list[str]:
    return [s for s in sections if is_studio_content_section(s)]
