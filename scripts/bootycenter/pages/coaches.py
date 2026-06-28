"""Glute Expert Coaches (871) - flat layout with kit globals and preserved photography."""

from __future__ import annotations

import json
from typing import Any

from bootycenter.compose import load_page_blueprint
from bootycenter.typography import faq_accordion, type_heading, type_text
from bootycenter.visual import (
    BRAND,
    INK,
    MINT,
    WHITE,
    body_on_dark,
    card_grid,
    flat_button,
    flat_card,
    flat_label,
    flat_section,
    section_heading,
)
from bootycenter_design_system import (
    COACHES_EXPORT,
    SURFACE_MINT,
    SURFACE_WHITE,
    Surface,
    deep_clone,
    eid,
    optimize_coach_bios,
    sanitize_copy_in_tree,
    validate_contrast,
)


def _flat_full_image(media_id: int, alt: str, url: str = "") -> dict:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "content_width": "full",
            "flex_direction": "column",
            "background_background": "classic",
            "background_color": WHITE,
            "padding": {"unit": "px", "top": "0", "right": "0", "bottom": "0", "left": "0", "isLinked": True},
        },
        "elements": [
            {
                "id": eid(),
                "elType": "widget",
                "settings": {
                    "image": {"id": media_id, "url": url, "alt": alt, "source": "library"},
                    "image_size": "full",
                },
                "elements": [],
                "widgetType": "image",
            }
        ],
        "isInner": False,
    }


def _button_row(primary: dict, secondary: dict, *, on_dark: bool = False) -> dict:
    sec_variant = "secondary-dark" if on_dark else "secondary"
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "row",
            "flex_justify_content": "center",
            "flex_wrap": "wrap",
            "flex_gap": {"unit": "px", "size": 16, "column": "16", "row": "16", "isLinked": True},
        },
        "elements": [
            flat_button(primary.get("label", "Start now"), primary.get("url", "/")),
            flat_button(secondary.get("label", "Contact us"), secondary.get("url", "/contact-us/"), variant=sec_variant),
        ],
        "isInner": True,
    }


def _icon_card(title: str, body: str, icon: str = "fas fa-check-circle") -> dict:
    return flat_card(
        [
            type_text(
                f'<p style="margin:0 0 12px;"><i class="{icon}" style="color:{BRAND};font-size:22px;" aria-hidden="true"></i></p>',
                "left",
            ),
            type_heading(title, "h3", "left"),
            type_text(f"<p>{body}</p>"),
        ]
    )


def _flat_coach_bio_section(section: dict, bg: str, index: int) -> dict:
    """Deep-clone export bio band; flat background + subtle top accent on mint rows."""
    cloned = deep_clone(section)
    settings = cloned.setdefault("settings", {})
    settings["background_background"] = "classic"
    settings["background_color"] = bg
    settings.pop("background_color_b", None)
    settings.pop("background_gradient_type", None)
    if index % 2 == 0:
        settings["border_border"] = "solid"
        settings["border_width"] = {
            "unit": "px",
            "top": "3",
            "right": "0",
            "bottom": "0",
            "left": "0",
            "isLinked": False,
        }
        settings["border_color"] = BRAND
    return cloned


def load_coach_bio_sections() -> list[dict]:
    data = json.loads(COACHES_EXPORT.read_text())["json"]
    return [deep_clone(s) for s in data[2:]]


def _hero_image(spec: dict[str, Any]) -> dict:
    return _flat_full_image(
        int(spec["media_id"]),
        spec.get("alt", "Booty Center glute expert coaches"),
        spec.get("url", ""),
    )


def _hero_copy(spec: dict[str, Any]) -> dict:
    primary = spec.get("primary_cta", {})
    secondary = spec.get("secondary_cta", {})
    return flat_section(
        [
            flat_label(spec.get("label", "Certified glute specialists"), on_dark=True),
            type_heading(spec["headline"], "h1", "center", Surface.DARK),
            body_on_dark(f'<p style="text-align:center;">{spec.get("subline", "")}</p>'),
            _button_row(primary, secondary, on_dark=True),
            body_on_dark(
                '<p style="text-align:center;">'
                '<a href="/articles/" style="color:#FFFFFF;">Articles</a> · '
                '<a href="/shop/" style="color:#FFFFFF;">Shop</a> · '
                '<a href="/" style="color:#FFFFFF;">Programs</a></p>'
            ),
        ],
        bg=INK,
        pad="80",
        max_width="1040",
    )


def _stats(spec: dict[str, Any]) -> dict:
    cards = [
        flat_card(
            [
                type_heading(item["value"], "h3", "center"),
                type_text(f'<p style="text-align:center;">{item["label"]}</p>', "center", size="small"),
            ]
        )
        for item in spec.get("items", [])
    ]
    cols = min(len(cards), 4) if cards else 2
    return flat_section(
        [
            section_heading(spec.get("title", "Built for women who want real coaching")),
            card_grid(cards, cols=cols),
        ],
        bg=WHITE,
        pad="72",
        max_width="1200",
    )


def _intro(spec: dict[str, Any], keyword: str) -> dict:
    children: list[dict] = [
        flat_label(spec.get("label", "Science-backed coaching")),
        section_heading(spec.get("title", f"Why Our {keyword.title()} Team Delivers Proven Results")),
    ]
    for paragraph in spec.get("paragraphs", []):
        children.append(type_text(f"<p>{paragraph}</p>", "center"))
    benefits = spec.get("benefits", [])
    if benefits:
        benefit_cards = [
            _icon_card(b["title"], b["body"], b.get("icon", "fas fa-check-circle")) for b in benefits
        ]
        children.append(card_grid(benefit_cards, cols=2 if len(benefit_cards) > 2 else len(benefit_cards)))
    return flat_section(children, bg=MINT, pad="80", max_width="1040")


def _coach_panel_intro(spec: dict[str, Any]) -> dict:
    return flat_section(
        [
            flat_label(spec.get("label", "The panel")),
            section_heading(spec.get("title", "Six specialists. One mission.")),
            type_text(f'<p style="text-align:center;">{spec.get("subline", "")}</p>', "center"),
        ],
        bg=WHITE,
        pad="64",
    )


def _testimonials_photos(spec: dict[str, Any]) -> dict:
    from bootycenter_design_system import section_testimonials, walk_nodes

    section = section_testimonials()
    section["settings"]["background_background"] = "classic"
    section["settings"]["background_color"] = MINT
    for node, _ in walk_nodes(section):
        if node.get("widgetType") == "heading":
            node["settings"]["title"] = spec.get("title", "Real Women. Real Coaches.")
        if node.get("widgetType") == "text-editor":
            editor = node["settings"].get("editor", "")
            if "See what" in editor or "adjusts your plan" in editor or "See what's possible" in editor:
                node["settings"]["editor"] = f"<p>{spec.get('lead', '')}</p>"
    return section


def _credentials(spec: dict[str, Any]) -> dict:
    blocks = spec.get("blocks", [])
    cards = [_icon_card(b["title"], b["body"], b.get("icon", "fas fa-check-circle")) for b in blocks]
    children: list[dict] = [
        section_heading(spec.get("title", "What Every Booty Center Glute Expert Must Deliver")),
        card_grid(cards, cols=3 if len(cards) >= 3 else len(cards) or 2),
    ]
    closing = spec.get("closing")
    if closing:
        children.append(type_text(f"<p>{closing}</p>", "center"))
    return flat_section(children, bg=WHITE, pad="80", max_width="1200")


def _faq(spec: dict[str, Any]) -> dict:
    items = [(i["q"], f"<p>{i['a']}</p>") for i in spec.get("items", [])]
    return flat_section(
        [
            section_heading(spec.get("title", "Glute expert coaching FAQs")),
            flat_card([faq_accordion(items)]),
        ],
        bg=MINT,
        pad="72",
    )


def _closing_cta(spec: dict[str, Any]) -> dict:
    btn = spec.get("button", {})
    sec = spec.get("secondary_button", {})
    links = spec.get("links_html", "")
    children: list[dict] = [
        section_heading(spec.get("title", "Train with a certified glute expert today"), on_dark=True),
        body_on_dark(f'<p style="text-align:center;">{spec.get("subline", "")}</p>'),
        _button_row(
            {"label": btn.get("label", "Start your program"), "url": btn.get("url", "/")},
            {"label": sec.get("label", "Contact us"), "url": sec.get("url", "/contact-us/")},
            on_dark=True,
        ),
    ]
    if links:
        children.append(body_on_dark(f'<p style="text-align:center;">{links}</p>'))
    return flat_section(children, bg=INK, pad="80")


_SECTION_BUILDERS = {
    "hero_image": _hero_image,
    "hero_copy": _hero_copy,
    "stats": _stats,
    "intro": _intro,
    "coach_panel_intro": _coach_panel_intro,
    "testimonials": _testimonials_photos,
    "credentials": _credentials,
    "faq": _faq,
    "closing_cta": _closing_cta,
}


def build_coaches_page_from_blueprint(blueprint: dict[str, Any] | None = None) -> list[dict]:
    bp = blueprint or load_page_blueprint("glute-expert-coaches")
    keyword = bp.get("focus_keyword", "glute expert")
    page: list[dict] = []
    coach_idx = 0
    coach_sections = load_coach_bio_sections()
    optimize_coach_bios(coach_sections, keyword)

    for section in bp.get("sections", []):
        stype = section.get("type", "")
        if stype == "coach_bios":
            for bio in coach_sections:
                bg = SURFACE_MINT if coach_idx % 2 == 0 else SURFACE_WHITE
                page.append(_flat_coach_bio_section(bio, bg, coach_idx))
                coach_idx += 1
            continue
        builder = _SECTION_BUILDERS.get(stype)
        if not builder:
            raise ValueError(f"Unknown section type: {stype}")
        if stype == "intro":
            page.append(builder(section, keyword))
        else:
            page.append(builder(section))

    sanitize_copy_in_tree(page)
    errors = validate_contrast(page)
    if errors:
        raise ValueError("Contrast validation failed:\n" + "\n".join(errors))
    return page


def build_coaches_page(keyword: str = "glute expert") -> list[dict]:
    bp = load_page_blueprint("glute-expert-coaches")
    if keyword != bp.get("focus_keyword", keyword):
        bp = {**bp, "focus_keyword": keyword}
    return build_coaches_page_from_blueprint(bp)
