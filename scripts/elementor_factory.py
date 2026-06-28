"""Programmatic Elementor builders using Thai Nexus design tokens and service-page patterns."""

from __future__ import annotations

import copy
import json
import secrets
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

G_WHITE = "globals/colors?id=6664088"
G_PRIMARY = "globals/colors?id=primary"
G_SECONDARY = "globals/colors?id=secondary"
G_TEXT = "globals/colors?id=text"
G_LIGHT = "globals/colors?id=6e6cdcb"
G_TYPO_PRIMARY = "globals/typography?id=primary"
G_ACCENT = "globals/colors?id=accent"

BAND_GRAY = "#F1F4F8"
CARD_BORDER = "#ECECEC"

UK_HERO_IMAGE = {
    "url": "https://thainexus.co.th/wp-content/uploads/2025/05/Thainexus-benner.jpg",
    "id": 5868,
    "size": "",
    "alt": "Thai Nexus logistics team preparing Thailand to UK mail forwarding",
    "source": "library",
}

UK_SPLIT_IMAGE = {
    "url": "https://thainexus.co.th/wp-content/uploads/2025/05/IMG_3580-2-Edit-01.jpg",
    "id": 3322,
    "size": "",
    "alt": "Parcel inspection before UK dispatch at Thai Nexus Hua Hin",
    "source": "library",
}

CIRCLE_ICONS = [
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/05/circle-1.svg", "id": 4721},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/05/circle-2.svg", "id": 4728},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/05/circle-3.svg", "id": 4732},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/circle-4.svg", "id": 30868},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/circle-4.svg", "id": 30868},
]


def _walk_widgets(node: dict) -> list[dict]:
    found: list[dict] = []

    def walk(n: dict) -> None:
        if n.get("elType") == "widget":
            found.append(n)
        for child in n.get("elements", []) or []:
            walk(child)

    walk(node)
    return found


_SHIPPING = json.loads((ROOT / "sites/thainexus/exports/export-shipping-427.json").read_text())
_ACCORDION_STYLE = copy.deepcopy(
    next(
        w
        for w in _walk_widgets(_SHIPPING[5])
        if w.get("widgetType") == "nested-accordion"
    )["settings"]
)
del _SHIPPING


def new_id() -> str:
    return secrets.token_hex(4)[:7]


def _pad(
    top: str = "80",
    right: str = "20",
    bottom: str = "80",
    left: str = "20",
    *,
    linked: bool = False,
) -> dict:
    return {
        "unit": "px",
        "top": top,
        "right": right,
        "bottom": bottom,
        "left": left,
        "isLinked": linked,
    }


def el_container(
    children: list[dict],
    *,
    flex: str = "column",
    bg: str | None = None,
    bg_global: str | None = None,
    inner: bool = False,
    width_pct: float | str | None = None,
    grid_cols: int | None = None,
    grid_rows: int | None = None,
    padding: dict | None = None,
    margin: dict | None = None,
    gap: int = 0,
    justify: str | None = None,
) -> dict:
    settings: dict[str, Any] = {
        "content_width": "full",
        "flex_direction": flex,
        "flex_gap": {"unit": "px", "size": gap, "column": str(gap), "row": str(gap)},
        "padding": padding or _pad(),
    }
    if bg or bg_global:
        settings["background_background"] = "classic"
        if bg:
            settings["background_color"] = bg
        if bg_global:
            settings.setdefault("__globals__", {})["background_color"] = bg_global
    if width_pct is not None:
        settings["width"] = {"unit": "%", "size": width_pct}
    if grid_cols:
        settings["container_type"] = "grid"
        settings["grid_columns_grid"] = {"unit": "fr", "size": grid_cols, "sizes": []}
        if grid_rows:
            settings["grid_rows_grid"] = {"unit": "fr", "size": grid_rows, "sizes": []}
        settings["grid_gaps"] = {"column": "30", "row": "30", "isLinked": True, "unit": "px"}
    if margin:
        settings["margin"] = margin
    if justify:
        settings["flex_justify_content"] = justify
    return {
        "id": new_id(),
        "elType": "container",
        "settings": settings,
        "elements": children,
        "isInner": inner,
    }


def el_heading(
    title: str,
    *,
    tag: str = "h2",
    align: str = "left",
    white: bool = False,
    size: int = 40,
    font: str = "Montserrat",
) -> dict:
    settings: dict[str, Any] = {
        "title": title,
        "header_size": tag,
        "align": align,
        "typography_typography": "custom",
        "typography_font_family": font,
        "typography_font_size": {"unit": "px", "size": size, "sizes": []},
        "typography_font_weight": "700",
        "typography_line_height": {"unit": "px", "size": size + 5, "sizes": []},
        "typography_font_size_mobile": {"unit": "px", "size": max(28, size - 5), "sizes": []},
    }
    if white:
        settings["__globals__"] = {"title_color": G_WHITE}
    else:
        settings["__globals__"] = {"title_color": G_PRIMARY}
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "heading",
        "settings": settings,
        "elements": [],
    }


def el_text(
    html: str,
    *,
    align: str = "left",
    white: bool = False,
    font: str = "Montserrat",
) -> dict:
    settings: dict[str, Any] = {
        "editor": html,
        "align": align,
        "typography_typography": "custom",
        "typography_font_family": font,
        "typography_font_size": {"unit": "px", "size": 18, "sizes": []},
        "typography_font_weight": "400",
        "typography_line_height": {"unit": "em", "size": 1.55, "sizes": []},
    }
    if white:
        settings["__globals__"] = {"text_color": G_WHITE}
    else:
        settings["__globals__"] = {"text_color": G_TEXT}
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "text-editor",
        "settings": settings,
        "elements": [],
    }


def el_divider_secondary() -> dict:
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "divider",
        "settings": {
            "text": "Divider",
            "__globals__": {"color": G_SECONDARY},
        },
        "elements": [],
    }


def el_btn_primary(text: str, url: str) -> dict:
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "button",
        "settings": {
            "text": text,
            "link": {"url": url, "is_external": "", "nofollow": "", "custom_attributes": ""},
            "typography_typography": "custom",
            "typography_font_family": "Montserrat",
            "typography_font_size": {"unit": "px", "size": 18, "sizes": []},
            "typography_font_weight": "600",
            "__globals__": {
                "background_color": G_SECONDARY,
                "button_background_hover_color": G_PRIMARY,
                "button_text_color": G_WHITE,
                "hover_color": G_WHITE,
            },
        },
        "elements": [],
    }


def el_btn_secondary(text: str, url: str) -> dict:
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "button",
        "settings": {
            "text": text,
            "link": {"url": url, "is_external": "", "nofollow": "", "custom_attributes": ""},
            "typography_typography": "custom",
            "typography_font_family": "Montserrat",
            "typography_font_size": {"unit": "px", "size": 18, "sizes": []},
            "typography_font_weight": "600",
            "__globals__": {
                "background_color": G_PRIMARY,
                "button_background_hover_color": G_SECONDARY,
                "button_text_color": G_WHITE,
                "hover_color": G_WHITE,
            },
        },
        "elements": [],
    }


def el_btn_ghost_white(text: str, url: str) -> dict:
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "button",
        "settings": {
            "text": text,
            "link": {"url": url, "is_external": "", "nofollow": "", "custom_attributes": ""},
            "typography_typography": "custom",
            "typography_font_family": "Montserrat",
            "typography_font_size": {"unit": "px", "size": 18, "sizes": []},
            "typography_font_weight": "600",
            "border_border": "solid",
            "border_width": {
                "unit": "px",
                "top": "2",
                "right": "2",
                "bottom": "2",
                "left": "2",
                "isLinked": True,
            },
            "__globals__": {
                "button_text_color": G_WHITE,
                "border_color": G_WHITE,
                "background_color": "",
                "button_background_hover_color": G_SECONDARY,
                "hover_color": G_WHITE,
            },
        },
        "elements": [],
    }


def el_image(media: dict, *, height: int = 500) -> dict:
    return {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "image",
        "settings": {
            "image": copy.deepcopy(media),
            "image_size": "large",
            "height": {"unit": "px", "size": height, "sizes": []},
            "object-fit": "cover",
            "width": {"unit": "%", "size": 100, "sizes": []},
        },
        "elements": [],
    }


def _white_card_shell() -> dict:
    return {
        "content_width": "full",
        "border_width": {
            "unit": "px",
            "top": "2",
            "right": "2",
            "bottom": "2",
            "left": "2",
            "isLinked": True,
        },
        "border_color": CARD_BORDER,
        "padding": _pad("25", "25", "25", "25", linked=True),
        "background_background": "classic",
        "border_radius": {
            "unit": "px",
            "top": "10",
            "right": "10",
            "bottom": "10",
            "left": "10",
            "isLinked": True,
        },
        "box_shadow_box_shadow_type": "yes",
        "box_shadow_box_shadow": {
            "horizontal": 0,
            "vertical": 0,
            "blur": 20,
            "spread": 0,
            "color": "rgba(0, 0, 0, 0.04)",
        },
        "__globals__": {"background_color": G_WHITE},
    }


def el_step_card(circle: dict, title: str, body: str) -> dict:
    icon = {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "icon",
        "settings": {
            "selected_icon": {"value": circle, "library": "svg"},
            "align": "left",
            "size": {"unit": "px", "size": 60, "sizes": []},
            "size_mobile": {"unit": "px", "size": 50, "sizes": []},
            "__globals__": {
                "primary_color": G_SECONDARY,
                "secondary_color": G_WHITE,
                "hover_primary_color": G_PRIMARY,
                "hover_secondary_color": G_WHITE,
            },
        },
        "elements": [],
    }
    return {
        "id": new_id(),
        "elType": "container",
        "settings": _white_card_shell(),
        "elements": [
            icon,
            el_heading(title, tag="h3", size=25, font="Montserrat"),
            el_text(f'<p><span style="font-weight: 400;">{body}</span></p>', font="Montserrat"),
        ],
        "isInner": True,
    }


def el_planning_card(icon: dict, title: str, body: str) -> dict:
    icon_widget = {
        "id": new_id(),
        "elType": "widget",
        "widgetType": "icon",
        "settings": {
            "selected_icon": {"value": icon, "library": "svg"},
            "align": "left",
            "size": {"unit": "px", "size": 48, "sizes": []},
            "__globals__": {
                "primary_color": G_SECONDARY,
                "secondary_color": G_WHITE,
            },
        },
        "elements": [],
    }
    return {
        "id": new_id(),
        "elType": "container",
        "settings": _white_card_shell(),
        "elements": [
            icon_widget,
            el_heading(title, tag="h3", size=22, font="Montserrat"),
            el_text(f'<p><span style="font-weight: 400;">{body}</span></p>', font="Montserrat"),
        ],
        "isInner": True,
    }


def el_ddp_card(title: str, bullets: list[str]) -> dict:
    items = "".join(f"<p><b>{b}</b></p>" for b in bullets)
    return {
        "id": new_id(),
        "elType": "container",
        "settings": {
            "content_width": "full",
            "border_border": "solid",
            "border_width": {
                "unit": "px",
                "top": "1",
                "right": "1",
                "bottom": "1",
                "left": "1",
                "isLinked": True,
            },
            "border_color": CARD_BORDER,
            "padding": _pad("50", "50", "50", "50", linked=True),
            "background_background": "classic",
            "border_radius": {
                "unit": "px",
                "top": "3",
                "right": "3",
                "bottom": "3",
                "left": "3",
                "isLinked": True,
            },
            "__globals__": {"background_color": G_WHITE},
        },
        "elements": [
            el_heading(title, tag="h3", size=28, font="Roboto Condensed", align="center"),
            el_text(items, align="center"),
        ],
        "isInner": True,
    }


def build_uk_service_hero(cfg: dict) -> dict:
    inner = el_container(
        [
            el_heading(cfg["hero_title"], tag="h1", align="center", white=True, size=50, font="Roboto Condensed"),
            el_text(cfg["hero_lead"], align="center", white=True),
            el_container(
                [
                    el_btn_primary("Get Your Thai Mailing Address", "/en/mailbox-pricing/"),
                    el_btn_ghost_white("All Destination Guides", cfg.get("hub_url", "/en/mail-forwarding-from-thailand/")),
                ],
                flex="row",
                inner=True,
                justify="center",
                gap=12,
                padding=_pad("16", "0", "0", "0"),
            ),
        ],
        inner=True,
        padding=_pad("10", "150", "10", "150"),
        gap=16,
    )
    return {
        "id": new_id(),
        "elType": "container",
        "settings": {
            "flex_direction": "row",
            "flex_gap": {"unit": "px", "size": 0, "column": "0", "row": "0"},
            "background_background": "classic",
            "background_image": copy.deepcopy(UK_HERO_IMAGE),
            "background_position": "center center",
            "background_repeat": "no-repeat",
            "background_size": "cover",
            "background_overlay_background": "classic",
            "background_overlay_opacity": {"unit": "px", "size": 0.72, "sizes": []},
            "padding": _pad("180", "20", "180", "20"),
            "padding_mobile": _pad("60", "20", "60", "20"),
            "__globals__": {"background_overlay_color": G_ACCENT},
        },
        "elements": [inner],
        "isInner": False,
    }


def build_uk_image_text_split(cfg: dict) -> dict:
    text_col = el_container(
        [
            el_heading(cfg["split_heading"], size=45, font="Roboto Condensed"),
            el_text(
                f'<p><span style="font-weight: 400;"><strong>{cfg["keyword_phrase"]}</strong> '
                f'{cfg["split_body"]}</span></p>'
            ),
            el_text(cfg["split_body_secondary"]),
            el_divider_secondary(),
            el_container(
                [
                    el_btn_primary("Rent a Thai Mailbox", "/en/mailbox-pricing/"),
                    el_btn_secondary("Contact Our Team", "https://wa.me/message/222T4QU4U3ICF1"),
                ],
                flex="row",
                inner=True,
                gap=12,
                padding=_pad("20", "0", "0", "0"),
            ),
        ],
        width_pct=45,
        inner=True,
        padding=_pad("50", "50", "50", "50"),
        gap=12,
    )
    spacer = el_container([], width_pct=5, inner=True, padding=_pad("0", "0", "0", "0"))
    image_col = el_container(
        [el_image(UK_SPLIT_IMAGE, height=500)],
        width_pct=50,
        inner=True,
        justify="center",
        padding=_pad("0", "0", "0", "0"),
    )
    return el_container(
        [text_col, spacer, image_col],
        flex="row",
        padding=_pad("80", "20", "80", "20"),
        gap=0,
    )


def build_uk_planning_grid(cfg: dict) -> dict:
    cards = [
        el_planning_card(card["icon"], card["title"], card["body"])
        for card in cfg["planning_cards"]
    ]
    grid = el_container(cards, grid_cols=2, grid_rows=2, inner=True, padding=_pad("0", "0", "0", "0"), gap=30)
    header = el_container(
        [
            el_heading(cfg["planning_heading"], align="center"),
            el_text(f"<p style='text-align:center;'>{cfg['planning_intro']}</p>", align="center"),
        ],
        inner=True,
        gap=12,
        padding=_pad("0", "0", "30", "0"),
    )
    return el_container(
        [header, grid],
        bg=BAND_GRAY,
        padding=_pad("80", "40", "80", "40"),
        gap=0,
    )


def build_uk_step_flow(cfg: dict) -> dict:
    steps = cfg["timeline_steps"]
    cards = [
        el_step_card(CIRCLE_ICONS[i % len(CIRCLE_ICONS)], title, body)
        for i, (title, body) in enumerate(steps)
    ]
    cols = min(5, len(cards))
    grid = el_container(
        cards,
        grid_cols=cols,
        grid_rows=1,
        inner=True,
        padding=_pad("0", "0", "0", "0"),
        gap=20,
    )
    header = el_container(
        [
            el_heading(cfg["timeline_heading"], align="center"),
            el_text(f"<p style='text-align:center;'>{cfg['timeline_intro']}</p>", align="center"),
        ],
        inner=True,
        gap=12,
        padding=_pad("0", "0", "30", "0"),
    )
    footer = el_container(
        [el_btn_primary("Get Your Thai Mailing Address", "/en/mailbox-pricing/")],
        inner=True,
        justify="center",
        padding=_pad("30", "0", "0", "0"),
    )
    return el_container(
        [header, grid, footer],
        bg=BAND_GRAY,
        padding=_pad("80", "40", "80", "40"),
    )


def build_uk_ddp_band(cfg: dict) -> dict:
    grid = el_container(
        [
            el_ddp_card("DDP (Delivered Duty Paid)", cfg["ddp_bullets"]),
            el_ddp_card("DAP (Delivered At Place)", cfg["dap_bullets"]),
        ],
        grid_cols=2,
        inner=True,
        padding=_pad("20", "20", "20", "20"),
        gap=30,
    )
    return el_container(
        [
            el_heading(cfg["ddp_heading"], align="center", white=True, size=45),
            el_text(f"<p style='text-align:center;'><b>{cfg['ddp_intro']}</b></p>", align="center", white=True),
            grid,
        ],
        bg_global=G_PRIMARY,
        padding=_pad("80", "20", "80", "20"),
        gap=16,
    )


def build_uk_branch_strip(cfg: dict, hh: dict, bkk: dict) -> dict:
    def branch_card(branch: dict, badge: str) -> dict:
        addr = f"{branch['address']['line1']}, {branch['address']['line2']}"
        return {
            "id": new_id(),
            "elType": "container",
            "settings": _white_card_shell(),
            "elements": [
                el_heading(branch["short_name"], tag="h3", size=26),
                el_text(
                    f"<p><b>{badge}</b></p><p>{addr}</p><p>{branch['hours']}</p><p>{branch['phone']}</p>"
                ),
                el_btn_secondary("Branch Details", cfg.get("locations_url", "/en/locations/")),
            ],
            "isInner": True,
        }

    return el_container(
        [
            el_heading(cfg["branch_heading"], align="center"),
            el_text(f"<p style='text-align:center;'>{cfg['branch_intro']}</p>", align="center"),
            el_container(
                [
                    branch_card(hh, hh.get("badge", "Flagship Logistics Hub")),
                    branch_card(bkk, bkk.get("badge", "Bangkok Logistics Hub")),
                ],
                flex="row",
                inner=True,
                gap=24,
                padding=_pad("24", "0", "0", "0"),
            ),
        ],
        padding=_pad("80", "40", "80", "40"),
        gap=12,
    )


def build_faq_accordion_section(heading: str, faq_items: list[tuple[str, str]]) -> dict:
    items_meta = [{"item_title": f" {question}", "_id": new_id()} for question, _ in faq_items]
    panels: list[dict] = []
    for question, answer in faq_items:
        panels.append(
            {
                "id": new_id(),
                "elType": "container",
                "settings": {"_title": question[:48], "content_width": "full"},
                "elements": [
                    {
                        "id": new_id(),
                        "elType": "container",
                        "settings": {"flex_direction": "column", "content_width": "full"},
                        "elements": [
                            el_text(f'<p><span style="font-weight: 400;">{answer}</span></p>')
                        ],
                        "isInner": True,
                    }
                ],
                "isInner": True,
            }
        )

    entities = [
        {
            "@type": "Question",
            "name": question,
            "acceptedAnswer": {"@type": "Answer", "text": answer},
        }
        for question, answer in faq_items
    ]
    schema_html = (
        '<script type="application/ld+json">\r\n'
        + json.dumps(
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities},
            indent=2,
        )
        + "\r\n</script>\r\n"
    )

    accordion_settings = copy.deepcopy(_ACCORDION_STYLE)
    accordion_settings["items"] = items_meta

    return el_container(
        [
            el_heading(heading, align="center"),
            {
                "id": new_id(),
                "elType": "widget",
                "widgetType": "html",
                "settings": {"html": schema_html},
                "elements": [],
            },
            {
                "id": new_id(),
                "elType": "widget",
                "widgetType": "nested-accordion",
                "settings": accordion_settings,
                "elements": panels,
            },
        ],
        padding=_pad("80", "20", "80", "20"),
        gap=20,
    )


def build_uk_service_cta(cfg: dict) -> dict:
    return el_container(
        [
            el_heading(cfg["closing_title"], align="center", white=True, size=42),
            el_text(cfg["closing_body"], align="center", white=True),
            el_container(
                [
                    el_btn_primary(
                        cfg.get("closing_primary_cta", "Start UK Forwarding"),
                        cfg.get("closing_primary_url", "/en/mailbox-pricing/"),
                    ),
                    el_btn_ghost_white(
                        cfg.get("closing_secondary_cta", "WhatsApp Our Team"),
                        cfg.get("closing_secondary_url", "https://wa.me/message/222T4QU4U3ICF1"),
                    ),
                ],
                flex="row",
                inner=True,
                justify="center",
                gap=12,
                padding=_pad("16", "0", "0", "0"),
            ),
        ],
        bg_global=G_PRIMARY,
        padding=_pad("80", "20", "80", "20"),
        gap=16,
    )


def build_uk_original_sections(cfg: dict, *, hh: dict, bkk: dict) -> list[dict]:
    return [
        build_uk_service_hero(cfg),
        build_uk_image_text_split(cfg),
        build_uk_planning_grid(cfg),
        build_uk_step_flow(cfg),
        build_uk_ddp_band(cfg),
        build_uk_branch_strip(cfg, hh, bkk),
        build_faq_accordion_section(cfg["faq_heading"], cfg["faq_items"]),
        build_uk_service_cta(cfg),
    ]


PROCUREMENT_HERO_IMAGE = {
    "url": "https://thainexus.co.th/wp-content/uploads/2025/10/thai-nexus-pick-up-service-for-international-shipping-scaled.avif",
    "id": 35533,
    "size": "",
    "alt": "Procurement services Thailand export prep at Thai Nexus Source",
    "source": "library",
}

PROCUREMENT_SPLIT_IMAGE = {
    "url": "https://thainexus.co.th/wp-content/uploads/2025/05/IMG_3580-2-Edit-01.jpg",
    "id": 3322,
    "size": "",
    "alt": "Procurement services Thailand quality inspection at Thai Nexus Source Hua Hin",
    "source": "library",
}

SOURCE_HOME = "https://source.thainexus.co.th/"
MAIN_SITE = "https://thainexus.co.th"
BRAND_SOURCE = "Thai Nexus Source"

PROCUREMENT_ICONS = [
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/box-open.svg", "id": 31518},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/weight-hanging.svg", "id": 31505},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/file-shield.svg", "id": 30951},
    {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/timer.svg", "id": 31510},
]


def build_service_hero(cfg: dict, hero_image: dict) -> dict:
    inner = el_container(
        [
            el_heading(cfg["hero_title"], tag="h1", align="center", white=True, size=50, font="Roboto Condensed"),
            el_text(cfg["hero_lead"], align="center", white=True),
            el_container(
                [
                    el_btn_primary(cfg["hero_primary_cta"], cfg["hero_primary_url"]),
                    el_btn_ghost_white(cfg["hero_secondary_cta"], cfg["hero_secondary_url"]),
                ],
                flex="row",
                inner=True,
                justify="center",
                gap=12,
                padding=_pad("16", "0", "0", "0"),
            ),
        ],
        inner=True,
        padding=_pad("10", "150", "10", "150"),
        gap=16,
    )
    return {
        "id": new_id(),
        "elType": "container",
        "settings": {
            "flex_direction": "row",
            "flex_gap": {"unit": "px", "size": 0, "column": "0", "row": "0"},
            "background_background": "classic",
            "background_image": copy.deepcopy(hero_image),
            "background_position": "center center",
            "background_repeat": "no-repeat",
            "background_size": "cover",
            "background_overlay_background": "classic",
            "background_overlay_opacity": {"unit": "px", "size": 0.72, "sizes": []},
            "padding": _pad("180", "20", "180", "20"),
            "padding_mobile": _pad("60", "20", "60", "20"),
            "__globals__": {"background_overlay_color": G_ACCENT},
        },
        "elements": [inner],
        "isInner": False,
    }


def build_image_text_split(cfg: dict, image: dict) -> dict:
    text_col = el_container(
        [
            el_heading(cfg["split_heading"], size=45, font="Roboto Condensed"),
            el_text(cfg["split_body_primary"]),
            el_text(cfg["split_body_secondary"]),
            el_divider_secondary(),
            el_container(
                [
                    el_btn_primary(cfg["split_primary_cta"], cfg["split_primary_url"]),
                    el_btn_secondary(cfg["split_secondary_cta"], cfg["split_secondary_url"]),
                ],
                flex="row",
                inner=True,
                gap=12,
                padding=_pad("20", "0", "0", "0"),
            ),
        ],
        width_pct=45,
        inner=True,
        padding=_pad("50", "50", "50", "50"),
        gap=12,
    )
    spacer = el_container([], width_pct=5, inner=True, padding=_pad("0", "0", "0", "0"))
    image_col = el_container(
        [el_image(image, height=500)],
        width_pct=50,
        inner=True,
        justify="center",
        padding=_pad("0", "0", "0", "0"),
    )
    return el_container(
        [text_col, spacer, image_col],
        flex="row",
        padding=_pad("80", "20", "80", "20"),
        gap=0,
    )


def build_audience_grid(heading: str, intro: str, cards: list[tuple[str, str]]) -> dict:
    audience_cards = []
    for title, body in cards:
        card = el_container(
            [
                el_heading(title, tag="h3", size=24, font="Roboto Condensed", align="center"),
                el_text(f'<p style="text-align:center;">{body}</p>', align="center"),
            ],
            inner=True,
            padding=_pad("28", "24", "28", "24"),
            gap=12,
        )
        card["settings"] = _white_card_shell()
        audience_cards.append(card)
    grid = el_container(
        audience_cards,
        grid_cols=2,
        grid_rows=2,
        inner=True,
        gap=24,
    )
    return el_container(
        [
            el_heading(heading, align="center"),
            el_text(f'<p style="text-align:center;">{intro}</p>', align="center"),
            grid,
        ],
        bg=BAND_GRAY,
        padding=_pad("80", "40", "80", "40"),
        gap=16,
    )


def build_quote_band(heading: str, quotes: list[tuple[str, str]]) -> dict:
    quote_cards = []
    for quote, attribution in quotes:
        card = el_container(
            [
                el_text(f'<p style="text-align:center;"><em>"{quote}"</em></p>', align="center"),
                el_text(f'<p style="text-align:center;"><strong>{attribution}</strong></p>', align="center"),
            ],
            inner=True,
            padding=_pad("28", "28", "28", "28"),
            gap=8,
        )
        card["settings"] = _white_card_shell()
        quote_cards.append(card)
    return el_container(
        [
            el_heading(heading, align="center"),
            el_container(quote_cards, grid_cols=2, inner=True, gap=24),
        ],
        padding=_pad("80", "40", "80", "40"),
        gap=20,
    )


def build_integrated_purple_band(
    heading: str,
    body: str,
    bullets: list[str],
    *,
    primary_cta: str = "Start Procurement Request",
    primary_url: str = "https://app.thainexus.co.th/proxypurchase",
    secondary_cta: str = "Shipping Calculator",
    secondary_url: str = "/en/shipping-calculator/",
) -> dict:
    items = "".join(f"<p><b>{b}</b></p>" for b in bullets)
    return el_container(
        [
            el_heading(heading, align="center", white=True, size=42),
            el_text(f'<p style="text-align:center;">{body}</p>', align="center", white=True),
            el_text(items, align="center", white=True),
            el_container(
                [
                    el_btn_primary(primary_cta, primary_url),
                    el_btn_ghost_white(secondary_cta, secondary_url),
                ],
                flex="row",
                inner=True,
                justify="center",
                gap=12,
                padding=_pad("20", "0", "0", "0"),
            ),
        ],
        bg_global=G_PRIMARY,
        padding=_pad("80", "20", "80", "20"),
        gap=16,
    )


def procurement_page_config(*, hh: dict, bkk: dict, locations_url: str | None = None) -> dict:
    kw = "procurement services Thailand"
    loc = locations_url or "/en/locations/"
    ship = "/en/international-shipping/"
    calc = "/en/shipping-calculator/"
    app = "https://app.thainexus.co.th/proxypurchase"
    brand = BRAND_SOURCE
    return {
        "keyword": kw,
        "hero_title": f"{brand}: Procurement Services Thailand",
        "hero_lead": (
            f"<p><strong>{kw.capitalize()}</strong> from {brand} - the B2B sourcing desk of Thai Nexus. "
            f"We buy from Thai suppliers on your behalf, inspect every delivery at our "
            f"<a href=\"{loc}\">Hua Hin and Bangkok hubs</a>, warehouse stock, and export to your "
            f"warehouse abroad. {brand} is built for importers, FBA sellers, and wholesale buyers who "
            f"need a trusted local purchasing team - not only a courier that ships cartons they never saw.</p>"
        ),
        "hero_primary_cta": "Submit Sourcing Request",
        "hero_primary_url": app,
        "hero_secondary_cta": "Export and Shipping",
        "hero_secondary_url": ship,
        "split_heading": f"Why buyers choose {brand}",
        "split_body_primary": (
            f"<p>Freight forwarders move what you already own. {brand} starts upstream: supplier outreach, "
            f"Thai-language negotiation, local payment, receiving, QC photography, consolidation, and "
            f"international dispatch. {kw.capitalize()} through {brand} replace separate buying agents, "
            f"informal WhatsApp brokers, and disconnected warehouse contacts with one audited workflow in "
            f"the Thai Nexus app.</p>"
        ),
        "split_body_secondary": (
            f"<p>{brand} operates from the same Thai Nexus logistics hubs expatriates and businesses have "
            f"used for years - flagship receiving in Hua Hin and export coordination from Bangkok. You get "
            f"bilingual coordinators, photo proof of every SKU, and export paperwork aligned with "
            f"<a href=\"https://www.customs.go.th/\" target=\"_blank\" rel=\"noopener\">Thai customs</a> "
            f"requirements. When goods are ready to leave Thailand, our team hands off to "
            f"<a href=\"{ship}\">international shipping</a> on the same account.</p>"
            f"<p>Foreign buyers lose time when factories ship to the wrong agent, when Thai checkout pages "
            f"reject foreign cards, or when QC happens only after freight is paid. {brand} keeps inspection "
            f"and documentation in Thailand before you commit to air or sea rates. That cuts FBA rejections, "
            f"customs surprises, and supplier miscommunication - especially when you cannot visit Bangkok "
            f"every month.</p>"
        ),
        "split_primary_cta": "Open Sourcing Dashboard",
        "split_primary_url": app,
        "split_secondary_cta": "Branch Locations",
        "split_secondary_url": loc,
        "planning_heading": f"What {kw} include on {brand}",
        "planning_intro": (
            f"Every {brand} engagement combines on-ground purchasing in Thailand with export-ready logistics. "
            f"These are the four pillars B2B buyers ask about before their first production run or container load. "
            f"Each step is logged in the Thai Nexus app so your {kw} stay transparent from PO to tracking number."
        ),
        "planning_cards": [
            {
                "icon": PROCUREMENT_ICONS[0],
                "title": "Supplier sourcing and purchase",
                "body": (
                    f"Send product links, wholesale SKUs, or supplier names. The {brand} team confirms MOQ, "
                    "lead time, and Thai-language terms before we pay local vendors. We purchase using "
                    "Thai payment methods foreign cards cannot use, then issue a transparent fee quote in the app. "
                    "Ideal for Lazada, Shopee, factory invoices, and B2B orders you cannot place from abroad."
                ),
            },
            {
                "icon": PROCUREMENT_ICONS[1],
                "title": "Inspection, photos, and QC",
                "body": (
                    "Every inbound carton is opened, counted, and photographed at Hua Hin or Bangkok. "
                    f"You approve or reject before export. {kw.capitalize()} include damage notes, short-ship "
                    "alerts, and repack suggestions when suppliers use weak cartons. FBA sellers receive "
                    "poly-bag, label, and carton photos aligned with Amazon prep requirements before freight."
                ),
            },
            {
                "icon": PROCUREMENT_ICONS[2],
                "title": "Documentation and compliance",
                "body": (
                    "Commercial invoices, packing lists, and certificate requests are prepared before "
                    "courier pickup. We flag restricted goods early - batteries, supplements, food, and "
                    "medical SKUs often need lane-specific paperwork. Our team references "
                    f"<a href=\"https://www.upu.int/en/Postal-solutions/Programmes-Services/Postal-supply-chain\" "
                    f"target=\"_blank\" rel=\"noopener\">UPU postal standards</a> and courier rules so your "
                    f"{kw} shipment does not stall at origin or destination customs."
                ),
            },
            {
                "icon": PROCUREMENT_ICONS[3],
                "title": "Warehousing and international dispatch",
                "body": (
                    "Hold inventory at Thai Nexus while you sell or consolidate. When ready, choose air express "
                    "from Bangkok, economy post, or sea freight for heavy B2B lanes. Track every outbound leg "
                    f"in the app. Combine multiple Thai suppliers into one international shipment - the core "
                    f"advantage of {brand} over standalone buying agents who stop at domestic delivery."
                ),
            },
        ],
        "timeline_heading": f"7 steps in our {brand} {kw} workflow",
        "timeline_intro": (
            f"This is the operating sequence {brand} follows for wholesale importers and marketplace sellers. "
            "Each step is visible in the Thai Nexus app with timestamps, photos, and coordinator notes."
        ),
        "timeline_steps": [
            (
                "Submit requirements",
                (
                    f"Log in to the app or email your {kw} brief: SKU list, target buy price, delivery deadline, "
                    "and destination country. Attach supplier links or factory contacts. A bilingual coordinator "
                    "confirms feasibility within one business day."
                ),
            ),
            (
                "Quote and approve",
                (
                    "We return item cost, domestic Thai delivery, procurement fee, and estimated international "
                    "freight. You approve before we pay suppliers. No hidden FX markups on quoted lines."
                ),
            ),
            (
                "Purchase in Thailand",
                (
                    f"{brand} pays the vendor, collects tax invoices where available, and schedules pickup to "
                    f"Hua Hin or Bangkok. {kw.capitalize()} cover one-off sample buys and recurring PO cycles."
                ),
            ),
            (
                "Receive and photograph",
                (
                    "Staff scan barcodes, weigh cartons, and upload gallery photos. You receive push notifications "
                    "when goods hit our warehouse floor."
                ),
            ),
            (
                "QC and repack",
                (
                    "Damaged units are quarantined. Accepted stock is repacked for export - bubble mailers, "
                    "double cartons, or pallet wrap as your lane requires."
                ),
            ),
            (
                "Export paperwork",
                (
                    "Commercial invoice values match physical contents. HS codes are reviewed for common Thai "
                    "exports: wellness, textiles, homeware, and food gifts."
                ),
            ),
            (
                "Ship worldwide",
                (
                    "Choose courier or sea line. Express international freight departs from Bangkok; Hua Hin "
                    "receipt still feeds the same export pipeline. Tracking syncs to your dashboard until delivery."
                ),
            ),
        ],
        "audience_heading": f"Who uses {kw} on {brand}",
        "audience_intro": (
            f"If you source from Thailand but cannot be on the ground every week, {brand} gives you a dedicated "
            "procurement desk instead of juggling agents, forwarders, and ad-hoc warehouse contacts."
        ),
        "audience_cards": [
            (
                "Amazon FBA and marketplace sellers",
                "Source Thai wellness, homeware, and fashion SKUs. We prep labels and cartons before US, UK, "
                "or EU FBA inbound shipments.",
            ),
            (
                "Importers and distributors",
                "Consolidate multiple factories into one FCL or LCL move. Negotiate MOQ in Thai baht with "
                "local staff who know regional suppliers.",
            ),
            (
                "Hotels, spas, and retailers abroad",
                "Buy linens, amenities, and decor from Thai manufacturers. Photography confirms colour and "
                "finish before ocean freight.",
            ),
            (
                "Remote founders and e-commerce brands",
                f"Use {brand} when Thai websites reject foreign cards. Hold stock at Thai Nexus until your "
                "launch date, then export in one consolidated shipment.",
            ),
        ],
        "ddp_heading": f"{brand}: sourcing and export in one chain",
        "ddp_intro": (
            f"Couriers move parcels. {kw.capitalize()} on {brand} cover purchase through delivery so you never "
            "split responsibility between a Bangkok agent and an overseas forwarder."
        ),
        "ddp_bullets": [
            "Single invoice for purchase, handling, and freight",
            "One warehouse address for all Thai suppliers",
            "Photos and QC before you pay export charges",
            "English-speaking coordinators in Hua Hin and Bangkok",
        ],
        "dap_bullets": [
            "Scale from sample buys to recurring POs",
            "Hand off to Thai Nexus international shipping when ready",
            "Estimate freight with the shipping calculator before dispatch",
            "Escalate to sea freight when air rates spike",
        ],
        "quotes_heading": f"What B2B clients say about {brand}",
        "quotes": [
            (
                f"{brand} handles our entire procurement process - sourcing, supplier negotiation, quality "
                "inspection - and ships FCL to Hamburg. We cut logistics costs by 35% versus separate agents.",
                "European food importer",
            ),
            (
                "They know FBA prep requirements perfectly - labelling, poly bags, carton sizes. Shipments pass "
                "Amazon receiving inspection every time.",
                "US marketplace seller",
            ),
        ],
        "integrated_heading": "From Thai supplier to your warehouse abroad",
        "integrated_body": (
            f"{brand} sits inside the Thai Nexus platform. Start with a small sourcing request, scale to "
            f"container loads when SKUs prove demand, and export through the same account. Your team keeps "
            f"purchase history, QC photos, and freight quotes in one dashboard built for cross-border trade. "
            f"Visit {SOURCE_HOME.rstrip('/')} when you want a dedicated B2B entry point; the workflow, "
            f"staff, and {kw} pricing are the same whether you land on Source or the main Thai Nexus site."
        ),
        "integrated_bullets": [
            "Sourcing dashboard for links and wholesale lists",
            "QC photography before you approve export",
            "Consolidation across multiple Thai suppliers",
            "Tracked delivery to commercial, private, or FBA addresses",
        ],
        "integrated_primary_cta": "Submit Sourcing Request",
        "integrated_primary_url": app,
        "integrated_secondary_cta": "Shipping Calculator",
        "integrated_secondary_url": calc,
        "deep_heading": f"B2B use cases for {kw} on {brand}",
        "deep_paragraphs": [
            (
                f"<p>Wholesale importers use {brand} when they visit Thailand twice a year but need weekly "
                "purchase orders executed locally. We confirm spec sheets, negotiate baht pricing, and hold goods "
                "until your container booking window opens. You review photos remotely, approve export, and receive "
                "one consolidated commercial invoice.</p>"
            ),
            (
                "<p>Marketplace operators scale faster when procurement and freight share data. SKU weights "
                "captured during QC feed directly into shipping quotes, so you are not surprised by dimensional "
                "weight after cartons reach Bangkok airport. Recurring clients store preferred courier lanes, "
                "FBA prep rules, and supplier lists inside the "
                f"{brand} dashboard for repeat POs.</p>"
            ),
            (
                f"<p>Hotel groups and spa retailers abroad order Thai textiles, ceramics, and wellness products "
                f"in mixed lots. {kw.capitalize()} let you sample one carton by air, then follow with sea "
                "freight when a collection performs in your properties. Our team labels cartons by property code "
                "so your receiving dock in Dubai, Sydney, or London knows which shipment belongs where.</p>"
            ),
            (
                "<p>Startups testing product-market fit often begin with five to ten sample purchases before "
                f"committing to MOQ factory runs. {brand} supports that ladder: single-SKU buys, small-carton "
                "air tests, then bulk procurement when sales data justify inventory depth.</p>"
            ),
            (
                f"<p>Compliance-minded brands ask for photo evidence of batch codes, expiry dates, and export "
                f"labels before goods leave Thailand. {kw.capitalize()} include those checks in standard QC for "
                "wellness, cosmetics, and packaged food SKUs. When a lane requires extra certificates, we flag "
                "the requirement before purchase so you do not buy stock that cannot fly or sail legally.</p>"
            ),
            (
                "<p>Seasonal campaigns need fast purchase and hold windows. Thai Nexus receives early production "
                f"batches, stores them at our hubs, and releases cartons on your launch calendar - a core "
                f"{brand} capability when suppliers use different domestic couriers.</p>"
            ),
        ],
        "compliance_heading": "Export readiness built into every purchase order",
        "compliance_paragraphs": [
            (
                f"<p>Successful {kw} depend on accurate HS codes, honest declared values, and supplier invoices "
                "that match physical cartons. Thai Nexus staff photograph product labels, weigh random samples, "
                "and compare factory packing lists to what arrived on the dock. Discrepancies are logged in the "
                "app before you authorize export spend. This process protects importers from customs holds abroad "
                "and from marketplace account warnings when inbound inventory does not match listing details.</p>"
            ),
            (
                "<p>Dual-use goods, plant products, and lithium batteries trigger different rules on US, EU, and "
                "Gulf lanes. Our coordinators maintain lane-specific checklists updated from courier bulletins and "
                "postal advisories. When a SKU is borderline, we pause export and request your written approval "
                "with alternative routing options. That transparency is why recurring B2B clients keep purchase "
                "history inside one Thai Nexus account instead of spreading orders across informal agents.</p>"
            ),
            (
                f"<p>After goods ship, you retain digital records: purchase receipts, QC galleries, packing lists, "
                f"and tracking events. Finance teams use those files for landed-cost analysis and supplier scorecards. "
                f"Operations teams reuse approved specs for the next {brand} cycle without renegotiating from scratch. "
                f"Learn more about Thai Nexus at <a href=\"/en/\">thainexus.co.th</a> - the parent platform "
                f"behind {brand} logistics, shipping, and sourcing tools.</p>"
            ),
            (
                f"<p>Whether you import one pallet per quarter or run weekly marketplace replenishment, "
                f"{kw} from {brand} scale on the same platform. Volume discounts on handling, preferred "
                "courier contracts, and dedicated coordinator assignment unlock as monthly throughput grows. "
                f"When you are ready to compare lanes, use our <a href=\"{calc}\">shipping calculator</a> "
                f"or review <a href=\"{ship}\">international shipping</a> options on the main Thai Nexus site.</p>"
            ),
        ],
        "branch_heading": f"Where {brand} receives supplier deliveries",
        "branch_intro": (
            f"Both Thai Nexus hubs accept inbound stock for {kw}. Express export is coordinated from Bangkok; "
            "Hua Hin offers extended receiving hours for nationwide domestic couriers. When your suppliers ask "
            f"where to ship in Thailand, give them the {brand} receiving address tied to your account - we "
            f"log every carton against your {kw} file so finance and operations teams see the same timeline."
        ),
        "locations_url": loc,
        "faq_heading": f"{brand} and {kw} FAQs",
        "faq_items": [
            (
                f"What is {brand}?",
                (
                    f"<p>{brand} is the B2B sourcing and {kw} desk of Thai Nexus. We purchase from Thai "
                    f"suppliers on your behalf, inspect goods at Hua Hin or Bangkok, and export through the "
                    f"same logistics platform at <a href=\"/en/\">thainexus.co.th</a>.</p>"
                ),
            ),
            (
                f"How do {kw} work on {brand}?",
                (
                    f"<p>Submit product details via the <a href=\"{app}\">sourcing dashboard</a>. We quote, "
                    "buy locally, receive at our hubs, photograph goods, and ship internationally on your "
                    "instruction.</p>"
                ),
            ),
            (
                "Can you buy from Lazada, Shopee, or Thai wholesalers?",
                (
                    f"<p>Yes. The {brand} team purchases from marketplaces, brand stores, and factories that "
                    "require Thai payment rails. Send the listing URL or invoice PDF and we confirm stock before "
                    "payment.</p>"
                ),
            ),
            (
                f"Do {kw} include quality inspection?",
                (
                    "Every inbound order includes visual inspection, quantity check, and photo set. Advanced QC "
                    "checklists are available for recurring B2B programs."
                ),
            ),
            (
                "Where are goods stored in Thailand?",
                (
                    f"<p>Inventory is received at Thai Nexus Point in Hua Hin (Soi 102) or Bangkok (Inthamara 35). "
                    f"See <a href=\"{loc}\">branch hours and addresses</a> before suppliers dispatch.</p>"
                ),
            ),
            (
                "How does export work after procurement?",
                (
                    f"<p>When QC is approved, {brand} coordinates export via "
                    f"<a href=\"{ship}\">international shipping</a>. Use the "
                    f"<a href=\"{calc}\">shipping calculator</a> for freight estimates before you approve dispatch.</p>"
                ),
            ),
            (
                "Are there minimum order values?",
                (
                    "Sample buys and single-carton proxy orders are welcome. Wholesale programs may qualify for "
                    "lower per-SKU handling when monthly volume is predictable."
                ),
            ),
            (
                "How is pricing structured?",
                (
                    "You see product cost, domestic Thai delivery, procurement fee, and export freight separately "
                    "before approval. No charge is captured until you confirm the quote in the app. Recurring B2B "
                    f"clients receive tiered handling rates when monthly {kw} volume is forecast in advance."
                ),
            ),
            (
                f"Why choose {brand} over a standalone buying agent?",
                (
                    f"<p>A buying agent stops at purchase. {kw.capitalize()} on {brand} continue through "
                    "warehousing, consolidation, export documentation, and tracked international delivery - "
                    "one login and one English-speaking coordinator from factory floor to foreign doorstep.</p>"
                ),
            ),
        ],
        "closing_title": f"Start sourcing with {brand}",
        "closing_body": (
            f"Tell us what you want to buy in Thailand and where it must land. The {brand} team will reply with "
            f"a clear {kw} quote covering purchase, QC, and export options."
        ),
        "closing_primary_cta": "Submit Sourcing Request",
        "closing_primary_url": app,
        "closing_secondary_cta": "WhatsApp Our Team",
        "closing_secondary_url": "https://wa.me/message/222T4QU4U3ICF1",
    }


def build_deep_content_band(heading: str, paragraphs: list[str], *, bg: str | None = None) -> dict:
    return el_container(
        [el_heading(heading, align="center")] + [el_text(p) for p in paragraphs],
        bg=bg,
        padding=_pad("80", "40", "80", "40"),
        gap=16,
    )


def build_procurement_service_page(*, hh: dict, bkk: dict, locations_url: str = "/en/locations/") -> list[dict]:
    cfg = procurement_page_config(hh=hh, bkk=bkk, locations_url=locations_url)
    cfg["keyword_phrase"] = cfg["keyword"]
    cfg["hub_url"] = "/en/international-shipping/"
    return [
        build_service_hero(cfg, PROCUREMENT_HERO_IMAGE),
        build_image_text_split(cfg, PROCUREMENT_SPLIT_IMAGE),
        build_uk_planning_grid(cfg),
        build_uk_step_flow(cfg),
        build_audience_grid(cfg["audience_heading"], cfg["audience_intro"], cfg["audience_cards"]),
        build_deep_content_band(cfg["deep_heading"], cfg["deep_paragraphs"]),
        build_deep_content_band(cfg["compliance_heading"], cfg["compliance_paragraphs"], bg=BAND_GRAY),
        build_uk_ddp_band(cfg),
        build_quote_band(cfg["quotes_heading"], cfg["quotes"]),
        build_integrated_purple_band(
            cfg["integrated_heading"],
            cfg["integrated_body"],
            cfg["integrated_bullets"],
            primary_cta=cfg["integrated_primary_cta"],
            primary_url=cfg["integrated_primary_url"],
            secondary_cta=cfg["integrated_secondary_cta"],
            secondary_url=cfg["integrated_secondary_url"],
        ),
        build_uk_branch_strip(cfg, hh, bkk),
        build_faq_accordion_section(cfg["faq_heading"], cfg["faq_items"]),
        build_uk_service_cta(cfg),
    ]
