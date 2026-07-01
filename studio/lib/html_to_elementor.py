"""Convert studio HTML shots (data-section blocks) into Elementor import JSON."""

from __future__ import annotations

import re
import secrets
from html import unescape
from typing import Any

from lib.page_chrome import is_studio_content_section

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
FAQ_ITEM_RE = re.compile(
    r'<(?:details|div)\b[^>]*class="[^"]*\bfaq(?:-item|-q)?\b[^"]*"[^>]*>(.*?)</(?:details|div)>',
    re.DOTALL | re.IGNORECASE,
)
IMG_RE = re.compile(r'<img\b([^>]*?)src=["\']([^"\']+)["\']([^>]*)>', re.DOTALL | re.IGNORECASE)
NAV_LINK_RE = re.compile(r'<a\b[^>]*href=["\']([^"\']*)["\'][^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
CSS_VAR_RE = re.compile(r"--([a-z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,8})")


def eid() -> str:
    return secrets.token_hex(4)


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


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


def _image(url: str, alt: str = "") -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "image",
        "settings": {
            "image": {"url": url, "id": "", "size": "", "alt": alt or "", "source": "library"},
            "image_size": "full",
        },
        "elements": [],
    }


def _icon_list(items: list[tuple[str, str]]) -> dict[str, Any]:
    rows = []
    for text, url in items:
        rows.append(
            {
                "_id": eid(),
                "text": text,
                "selected_icon": {"value": "fas fa-check", "library": "fa-solid"},
                "link": {"url": url or "#", "is_external": "", "nofollow": "", "custom_attributes": ""},
            }
        )
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "icon-list",
        "settings": {"icon_list": rows, "space_between": {"unit": "px", "size": 8, "sizes": []}},
        "elements": [],
    }


def _faq_accordion(items: list[tuple[str, str]]) -> dict[str, Any]:
    tabs = []
    for q, a in items:
        tabs.append(
            {
                "_id": eid(),
                "tab_title": q,
                "tab_content": f"<p>{a}</p>",
            }
        )
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "accordion",
        "settings": {"tabs": tabs, "selected_icon": {"value": "fas fa-plus", "library": "fa-solid"}},
        "elements": [],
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

    for match in IMG_RE.finditer(block):
        attrs_before, src, attrs_after = match.group(1), match.group(2), match.group(3)
        alt_m = re.search(r'alt=["\']([^"\']*)["\']', attrs_before + attrs_after, flags=re.I)
        alt = alt_m.group(1) if alt_m else ""
        if src and "logo" in (alt + src).lower():
            widgets.insert(0, _image(src, alt))
        elif src:
            widgets.append(_image(src, alt))

    if section_name == "nav":
        nav_links = [
            (_strip_html(label), href)
            for href, label in NAV_LINK_RE.findall(block)
            if _strip_html(label) and "btn" not in label.lower()
        ]
        if nav_links:
            widgets.append(_icon_list(nav_links[:8]))
        if not widgets:
            return None
        return _section(widgets, bg=_section_bg(section_name, css_vars, tokens), pad="16", align="left")

    if section_name == "footer":
        footer_links = [
            (_strip_html(label), href)
            for href, label in NAV_LINK_RE.findall(block)
            if _strip_html(label)
        ]
        for raw in TAG_RE["p"].findall(block):
            text = _strip_html(raw)
            if text:
                widgets.append(_text(f"<p>{text}</p>"))
        if footer_links:
            widgets.append(_icon_list(footer_links[:10]))
        if not widgets:
            return None
        bg = css_vars.get("ink") or (tokens.get("color") or {}).get("ink") or "#272262"
        return _section(widgets, bg=bg, pad="48", align="left")

    if "faq" in section_name:
        faq_items: list[tuple[str, str]] = []
        for chunk in FAQ_ITEM_RE.findall(block):
            qs = [_strip_html(t) for t in TAG_RE["h3"].findall(chunk) + TAG_RE["h2"].findall(chunk)]
            ps = [_strip_html(t) for t in TAG_RE["p"].findall(chunk)]
            if qs:
                faq_items.append((qs[0], ps[0] if ps else ""))
        if not faq_items:
            details = re.findall(r"<summary[^>]*>(.*?)</summary>\s*(.*?)(?:</details>|$)", block, flags=re.I | re.S)
            for q_raw, a_raw in details:
                faq_items.append((_strip_html(q_raw), _strip_html(a_raw)))
        if faq_items:
            widgets.append(_faq_accordion(faq_items))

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
        if not is_studio_content_section(section_name):
            continue
        converted = _convert_section_block(section_name, block, css_vars=css_vars, tokens=tokens)
        if converted:
            page.append(converted)

    if not page:
        raise ValueError("No data-section blocks found in shot HTML")
    return page


def _extract_page_styles(html: str) -> str:
    """Collect embedded CSS and Google Fonts for HTML widget deploy."""
    chunks: list[str] = []
    for href in re.findall(r"""<link[^>]+href=["']([^"']*fonts\.googleapis\.com[^"']*)["']""", html, re.I):
        url = href.replace("&amp;", "&")
        chunks.append(f"@import url('{url}');")
    for block in re.findall(r"<style[^>]*>(.*?)</style>", html, re.I | re.S):
        text = block.strip()
        if text:
            chunks.append(text)
    return "\n\n".join(chunks)


def _html_widget(html_content: str) -> dict[str, Any]:
    return {
        "id": eid(),
        "elType": "widget",
        "widgetType": "html",
        "settings": {"html": html_content},
        "elements": [],
    }


def _fullwidth_html_section(widgets: list[dict[str, Any]]) -> dict[str, Any]:
    """Full-bleed container so studio section CSS controls layout."""
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "content_width": "full",
            "width": {"unit": "%", "size": 100},
            "flex_direction": "column",
            "padding": {
                "unit": "px",
                "top": "0",
                "right": "0",
                "bottom": "0",
                "left": "0",
                "isLinked": True,
            },
            "margin": {
                "unit": "px",
                "top": "0",
                "right": "0",
                "bottom": "0",
                "left": "0",
                "isLinked": True,
            },
        },
        "elements": widgets,
        "isInner": False,
    }


def html_shot_to_elementor_fidelity(
    html: str,
    *,
    tokens: dict[str, Any] | None = None,
    document_html: str | None = None,
) -> list[dict[str, Any]]:
    """Deploy studio/Opus HTML as one Elementor HTML widget (matches studio preview)."""
    _ = tokens
    doc = document_html or html
    styles = _extract_page_styles(doc)
    body = re.search(r"<body[^>]*>(.*)</body>", html, re.DOTALL | re.IGNORECASE)
    source = body.group(1) if body else html

    sections: list[str] = []
    for tag, attrs, section_name, block in SECTION_BLOCK_RE.findall(source):
        if not is_studio_content_section(section_name):
            continue
        attrs_clean = attrs if attrs.startswith((" ", ">")) or not attrs else f" {attrs}"
        sections.append(f"<{tag}{attrs_clean}>{block}</{tag}>")

    if not sections:
        raise ValueError("No data-section blocks found in shot HTML")

    inner = "\n".join(sections)
    widget_html = (
        f"<style>\n{styles}\n</style>\n"
        f'<div class="tn-studio-page elementor-clearfix">\n{inner}\n</div>'
    )
    return [_fullwidth_html_section([_html_widget(widget_html)])]


def is_studio_designed_html(html: str) -> bool:
    """Heuristic: Opus/studio pages with custom layout CSS."""
    markers = ("hero-card", "bento", "hero-grid", "hero-meta", "gcard", "hub-row", "data-section=")
    return sum(1 for m in markers if m in html) >= 2
