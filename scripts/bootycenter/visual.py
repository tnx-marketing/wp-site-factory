"""Flat visual primitives for Booty Center Elementor pages (website-designer skill)."""

from __future__ import annotations

from bootycenter.typography import type_heading, type_text
from bootycenter_design_system import G_PRIMARY, Surface, eid, inner_wrap

# Flat palette
BRAND = "#FF0080"
BRAND_HOVER = "#C40062"
INK = "#111827"
WHITE = "#FFFFFF"
MINT = "#F5FDEF"
BODY = "#4B5563"
BORDER = "#E5E7EB"

RADIUS = 8


def flat_section(
    children: list[dict],
    *,
    bg: str = WHITE,
    pad: str = "80",
    max_width: str = "960",
) -> dict:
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
            "padding_mobile": {
                "unit": "px",
                "top": "48",
                "right": "16",
                "bottom": "48",
                "left": "16",
                "isLinked": False,
            },
        },
        "elements": [inner_wrap(children, width=max_width)],
        "isInner": False,
    }


def flat_card(children: list[dict], *, surface: str = WHITE) -> dict:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "column",
            "background_background": "classic",
            "background_color": surface,
            "padding": {"unit": "px", "top": "24", "right": "24", "bottom": "24", "left": "24", "isLinked": True},
            "border_border": "solid",
            "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
            "border_color": BORDER,
            "border_radius": {
                "unit": "px",
                "top": str(RADIUS),
                "right": str(RADIUS),
                "bottom": str(RADIUS),
                "left": str(RADIUS),
                "isLinked": True,
            },
        },
        "elements": children,
        "isInner": True,
    }


def flat_button(text: str, url: str, *, variant: str = "primary") -> dict:
    radius = {
        "unit": "px",
        "top": str(RADIUS),
        "right": str(RADIUS),
        "bottom": str(RADIUS),
        "left": str(RADIUS),
        "isLinked": True,
    }
    padding = {
        "unit": "px",
        "top": "16",
        "right": "32",
        "bottom": "16",
        "left": "32",
        "isLinked": False,
    }
    settings: dict = {
        "text": text,
        "link": {
            "url": url,
            "is_external": "" if url.startswith(("/", "mailto:", "tel:")) else "on",
            "nofollow": "",
        },
        "align": "center",
        "typography_typography": "custom",
        "typography_font_family": "ABeeZee",
        "typography_font_size": {"unit": "px", "size": 16, "sizes": []},
        "typography_font_weight": "600",
        "border_radius": radius,
        "text_padding": padding,
        "background_background": "classic",
    }
    if variant == "primary":
        settings.update(
            {
                "background_color": BRAND,
                "button_text_color": WHITE,
                "hover_color": WHITE,
                "button_background_hover_color": BRAND_HOVER,
                "__globals__": {"background_color": G_PRIMARY},
            }
        )
    elif variant == "secondary-dark":
        settings.update(
            {
                "background_color": "",
                "button_text_color": WHITE,
                "hover_color": INK,
                "button_background_hover_color": WHITE,
                "border_border": "solid",
                "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
                "border_color": WHITE,
                "button_hover_border_color": WHITE,
            }
        )
    else:
        settings.update(
            {
                "background_color": WHITE,
                "button_text_color": INK,
                "hover_color": WHITE,
                "button_background_hover_color": INK,
                "border_border": "solid",
                "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
                "border_color": INK,
                "button_hover_border_color": INK,
            }
        )
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "button"}


def flat_label(text: str, *, on_dark: bool = False) -> dict:
    return type_text(
        f'<p style="text-align:center;letter-spacing:0.12em;text-transform:uppercase;margin:0;">{text}</p>',
        "center",
        Surface.DARK if on_dark else Surface.LIGHT,
        size="label",
    )


def section_heading(title: str, *, on_dark: bool = False) -> dict:
    return type_heading(title, "h2", "center", Surface.DARK if on_dark else Surface.LIGHT)


def body_on_dark(html: str, align: str = "center") -> dict:
    return type_text(html, align, Surface.DARK)


def card_grid(columns: list[dict], cols: int = 3) -> dict:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "container_type": "grid",
            "grid_columns_grid": {"unit": "fr", "size": cols, "sizes": []},
            "grid_columns_grid_mobile": {"unit": "fr", "size": 1, "sizes": []},
            "grid_gaps": {"column": "24", "row": "24", "isLinked": True, "unit": "px"},
        },
        "elements": columns,
        "isInner": True,
    }
