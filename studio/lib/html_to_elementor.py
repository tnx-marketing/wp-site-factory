"""Convert studio HTML shots (data-section blocks) into Elementor import JSON."""

from __future__ import annotations

import re
import secrets
from html import unescape
from typing import Any

from lib.copy_rules import sanitize_copy_string

SECTION_BLOCK_RE = re.compile(
    r"<(nav|header|section|footer)\b([^>]*\bdata-section=\"([^\"]+)\"[^>]*)>(.*?)</\1>",
    re.DOTALL | re.IGNORECASE,
)
TAG_RE = {
    "h1": re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.DOTALL | re.IGNORECASE),
    "h2": re.compile(r"<h2\b[^>]*>(.*?)</h2>", re.DOTALL | re.IGNORECASE),
    "h3": re.compile(r"<h3\b[^>]*>(.*?)</h3>", re.DOTALL | re.IGNORECASE),
    "p": re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE),
    "a": re.compile(r'<a\b[^>]*class="[^"]*\bbtn[^"]*"[^>]*href="([^"]*)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE),
}
CARD_RE = re.compile(r'<div\b[^>]*class="[^"]*\bcard\b[^"]*"[^>]*>(.*?)</div>', re.DOTALL | re.IGNORECASE)
CSS_VAR_RE = re.compile(r"--([a-z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,8})")


def eid() -> str:
    return secrets.token_hex(4)


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return sanitize_copy_string(unescape(re.sub(r"\s+", " ", text)).strip())


def _parse_css_vars(html: str) -> dict[str, str]:
    root = re.search(r":root\s*\{([^}]+)\}", html, re.I)
    if not root:
        return {}
    return {k: v for k, v in CSS_VAR_RE.findall(root.group(1))}


def _heading(text: str, size: str = "h2", align: str = "left") -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "heading",
        "settings": {"title": text, "header_size": size, "align": align},
        "elements": [],
    }


def _text(html: str) -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "text-editor",
        "settings": {"editor": html if "<" in html else f"<p>{html}</p>"},
        "elements": [],
    }


def _button(label: str, url: str, *, variant: str = "primary", brand: str = "#FF0080") -> dict[str, Any]:
    settings: dict[str, Any] = {
        "text": label,
        "link": {"url": url or "#", "is_external": "", "nofollow": "", "custom_attributes": ""},
        "align": "left",
        "size": "md",
    }
    if variant == "primary":
        settings.update(
            {
                "background_color": brand,
                "button_text_color": "#FFFFFF",
                "border_radius": {"unit": "px", "top": "6", "right": "6", "bottom": "6", "left": "6", "isLinked": True},
            }
        )
    else:
        settings.update(
            {
                "background_color": "#FFFFFF",
                "button_text_color": "#111827",
                "border_border": "solid",
                "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
                "border_color": "#E5E7EB",
            }
        )
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "button",
        "settings": settings,
        "elements": [],
    }


def _inner_wrap(children: list[dict], *, width: str = "960") -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "content_width": "boxed",
            "width": {"unit": "px", "size": width},
            "flex_direction": "column",
            "flex_gap": {"unit": "px", "size": 16, "column": "16", "row": "16", "isLinked": True},
        },
        "elements": children,
        "isInner": True,
    }


def _section(children: list[dict], *, bg: str = "#FFFFFF", pad: str = "80", align: str = "left") -> dict[str, Any]:
    if align == "center":
        wrapped = [_inner_wrap(children, width="720")]
    else:
        wrapped = [_inner_wrap(children)]
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "row",
            "flex_justify_content": "center",
            "background_background": "classic",
            "background_color": bg,
            "padding": {
                "unit": "px",
                "top": pad,
                "right": "24",
                "bottom": pad,
                "left": "24",
                "isLinked": False,
            },
        },
        "elements": wrapped,
        "isInner": False,
    }


def _card(title: str, body: str, *, border: str = "#E5E7EB") -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "column",
            "background_background": "classic",
            "background_color": "#FFFFFF",
            "padding": {"unit": "px", "top": "24", "right": "24", "bottom": "24", "left": "24", "isLinked": True},
            "border_border": "solid",
            "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
            "border_color": border,
            "border_radius": {"unit": "px", "top": "8", "right": "8", "bottom": "8", "left": "8", "isLinked": True},
        },
        "elements": [_heading(title, "h3"), _text(f"<p>{body}</p>")],
        "isInner": True,
    }


def _section_bg(section_name: str, css_vars: dict[str, str], tokens: dict[str, Any]) -> str:
    colors = tokens.get("color") or {}
    if section_name in ("hero", "trust", "logos") or "hero" in section_name:
        return css_vars.get("bg-alt") or colors.get("surface") or "#F5FDEF"
    if section_name == "cta":
        return colors.get("brand") or css_vars.get("brand") or "#272262"
    return css_vars.get("bg") or colors.get("bg") or "#FFFFFF"


def _convert_section_block(section_name: str, block: str, *, css_vars: dict[str, str], tokens: dict[str, Any]) -> dict[str, Any] | None:
    brand = css_vars.get("brand") or (tokens.get("color") or {}).get("brand") or "#FF0080"
    align = "center" if section_name in ("hero", "cta") or "hero" in section_name else "left"
    widgets: list[dict[str, Any]] = []

    labels = [_strip_html(m) for m in TAG_RE["p"].findall(block) if "label" in m.lower()[:80]]
    for tag in ("h1", "h2", "h3"):
        for raw in TAG_RE[tag].findall(block):
            text = _strip_html(raw)
            if text:
                widgets.append(_heading(text, tag, align))

    for raw in TAG_RE["p"].findall(block):
        text = _strip_html(raw)
        if not text or any(text == lbl for lbl in labels):
            continue
        if raw.strip().startswith("<em>") or "blockquote" in block[: block.find(raw)]:
            widgets.append(_text(f"<p><em>{text}</em></p>"))
        else:
            widgets.append(_text(f"<p>{text}</p>"))

    cards = []
    for card_html in CARD_RE.findall(block):
        titles = [_strip_html(t) for t in TAG_RE["h3"].findall(card_html)]
        bodies = [_strip_html(t) for t in TAG_RE["p"].findall(card_html)]
        if titles:
            cards.append(_card(titles[0], bodies[0] if bodies else ""))
    if cards:
        widgets.append(
            {
                "id": eid(),
                "elType": "container",
                "settings": {
                    "flex_direction": "row",
                    "flex_wrap": "wrap",
                    "flex_gap": {"unit": "px", "size": 20, "column": "20", "row": "20", "isLinked": True},
                },
                "elements": cards,
                "isInner": True,
            }
        )

    for idx, (url, label_raw) in enumerate(TAG_RE["a"].findall(block)):
        label = _strip_html(label_raw)
        variant = "secondary" if "outline" in label_raw.lower() or idx > 0 else "primary"
        widgets.append(_button(label, url, variant=variant, brand=brand))

    if section_name in ("nav", "footer"):
        return None
    if not widgets:
        return None

    bg = _section_bg(section_name, css_vars, tokens)
    if section_name == "cta":
        for w in widgets:
            if w.get("widgetType") == "heading":
                w["settings"]["title_color"] = "#FFFFFF"
            if w.get("widgetType") == "text-editor":
                w["settings"]["text_color"] = "#FFFFFF"
    return _section(widgets, bg=bg, align=align)


def html_shot_to_elementor(html: str, *, tokens: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Turn a studio preview.html into top-level Elementor containers."""
    css_vars = _parse_css_vars(html)
    body = re.search(r"<body[^>]*>(.*)</body>", html, re.DOTALL | re.IGNORECASE)
    source = body.group(1) if body else html
    tokens = tokens or {}
    page: list[dict[str, Any]] = []

    for _tag, _attrs, section_name, block in SECTION_BLOCK_RE.findall(source):
        converted = _convert_section_block(section_name, block, css_vars=css_vars, tokens=tokens)
        if converted:
            page.append(converted)

    if not page:
        raise ValueError("No data-section blocks found in shot HTML")
    return page
