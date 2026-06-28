"""Fixed type scale - one size per level, no mixed heading sizes."""

from __future__ import annotations

from bootycenter_design_system import BORDER, G_INK, G_MUTED, G_ON_DARK, G_SECONDARY, INK, MUTED, PINK, Surface, eid

# Booty Center contact + landing pages
TYPE = {
    "h1": {"family": "Roboto Condensed", "size": 40, "mobile": 32, "weight": "500"},
    "h2": {"family": "Roboto Condensed", "size": 28, "mobile": 24, "weight": "500"},
    "h3": {"family": "ABeeZee", "size": 18, "mobile": 17, "weight": "400"},
    "body": {"family": "Open Sans", "size": 16, "mobile": 16, "weight": "400"},
    "small": {"family": "Open Sans", "size": 14, "mobile": 14, "weight": "400"},
    "label": {"family": "Montserrat", "size": 12, "mobile": 12, "weight": "500"},
}


def _title_globals(surface: Surface, level: str) -> dict:
    if surface == Surface.DARK:
        return {"__globals__": {"title_color": G_ON_DARK}}
    if level == "h1":
        return {"__globals__": {"title_color": G_SECONDARY}}
    return {"__globals__": {"title_color": G_INK}}


def _text_globals(surface: Surface) -> dict:
    if surface == Surface.DARK:
        return {"__globals__": {"text_color": G_ON_DARK}}
    return {"__globals__": {"text_color": G_MUTED}}


def type_heading(
    title: str,
    level: str = "h2",
    align: str = "center",
    surface: Surface = Surface.LIGHT,
) -> dict:
    spec = TYPE[level]
    tag = level if level in ("h1", "h2", "h3") else "h2"
    settings: dict = {
        "title": title,
        "header_size": tag,
        "align": align,
        "typography_typography": "custom",
        "typography_font_family": spec["family"],
        "typography_font_size": {"unit": "px", "size": spec["size"], "sizes": []},
        "typography_font_size_mobile": {"unit": "px", "size": spec["mobile"], "sizes": []},
        "typography_font_weight": spec["weight"],
        "typography_line_height": {"unit": "em", "size": 1.25, "sizes": []},
    }
    settings.update(_title_globals(surface, level))
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "heading"}


def type_text(html: str, align: str = "left", surface: Surface = Surface.LIGHT, size: str = "body") -> dict:
    spec = TYPE[size]
    settings: dict = {
        "editor": html,
        "typography_typography": "custom",
        "typography_font_family": spec["family"],
        "typography_font_size": {"unit": "px", "size": spec["size"], "sizes": []},
        "typography_font_weight": spec["weight"],
        "typography_line_height": {"unit": "em", "size": 1.6, "sizes": []},
    }
    if align != "left":
        settings["align"] = align
    settings.update(_text_globals(surface))
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "text-editor"}


def type_label(text: str, align: str = "center") -> dict:
    return type_text(
        f'<p style="text-align:{align};letter-spacing:0.12em;text-transform:uppercase;margin:0;">{text}</p>',
        align=align,
        size="label",
    )


def faq_accordion(tabs: list[tuple[str, str]]) -> dict:
    """Elementor accordion with explicit title/content typography (avoids theme H3 blow-up)."""
    h3 = TYPE["h3"]
    body = TYPE["body"]
    return {
        "id": eid(),
        "elType": "widget",
        "settings": {
            "tabs": [{"tab_title": q, "tab_content": a, "_id": eid()[:7]} for q, a in tabs],
            "title_html_tag": "h3",
            "border_color": BORDER,
            "title_color": INK,
            "tab_active_color": PINK,
            "content_color": MUTED,
            "icon": "fa fa-plus",
            "icon_active": "fa fa-minus",
            "icon_align": "right",
            "icon_color": PINK,
            "icon_active_color": PINK,
            "title_typography_typography": "custom",
            "title_typography_font_family": h3["family"],
            "title_typography_font_size": {"unit": "px", "size": h3["size"], "sizes": []},
            "title_typography_font_size_mobile": {"unit": "px", "size": h3["mobile"], "sizes": []},
            "title_typography_font_weight": h3["weight"],
            "title_typography_line_height": {"unit": "em", "size": 1.35, "sizes": []},
            "content_typography_typography": "custom",
            "content_typography_font_family": body["family"],
            "content_typography_font_size": {"unit": "px", "size": body["size"], "sizes": []},
            "content_typography_font_size_mobile": {"unit": "px", "size": body["mobile"], "sizes": []},
            "content_typography_font_weight": body["weight"],
            "content_typography_line_height": {"unit": "em", "size": 1.6, "sizes": []},
        },
        "elements": [],
        "widgetType": "accordion",
    }
