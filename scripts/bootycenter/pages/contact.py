"""Contact Us (5095) - flat minimalist layout with SEO-maximized content."""

from __future__ import annotations

from typing import Any

from bootycenter.compose import load_page_blueprint
from bootycenter.typography import faq_accordion, type_heading, type_text
from bootycenter.visual import (
    BRAND,
    INK,
    MINT,
    RADIUS,
    WHITE,
    body_on_dark,
    card_grid,
    flat_button,
    flat_card,
    flat_label,
    flat_section,
    section_heading,
)
from bootycenter_design_system import G_PRIMARY, PINK, Surface, eid, sanitize_copy_in_tree, validate_contrast


def _content_image(media_id: int, alt: str) -> dict:
    return {
        "id": eid(),
        "elType": "widget",
        "settings": {
            "image": {"id": media_id, "url": "", "alt": alt, "source": "library"},
            "image_size": "large",
            "align": "center",
            "image_border_radius": {
                "unit": "px",
                "top": str(RADIUS),
                "right": str(RADIUS),
                "bottom": str(RADIUS),
                "left": str(RADIUS),
                "isLinked": True,
            },
        },
        "elements": [],
        "widgetType": "image",
    }


def _social_icons() -> dict:
    return {
        "id": eid(),
        "elType": "widget",
        "settings": {
            "social_icon_list": [
                {
                    "social_icon": {"value": "fab fa-facebook", "library": "fa-brands"},
                    "_id": eid()[:7],
                    "link": {
                        "url": "https://www.facebook.com/bootycenter.glutespecialists",
                        "is_external": "true",
                        "nofollow": "",
                    },
                    "__globals__": {"item_icon_primary_color": G_PRIMARY},
                },
                {
                    "social_icon": {"value": "fab fa-instagram", "library": "fa-brands"},
                    "_id": eid()[:7],
                    "link": {
                        "url": "https://www.instagram.com/bootycenter.official/",
                        "is_external": "true",
                        "nofollow": "",
                    },
                    "__globals__": {"item_icon_primary_color": G_PRIMARY},
                },
            ],
            "icon_color": PINK,
            "icon_size": {"unit": "px", "size": 22, "sizes": []},
            "align": "center",
        },
        "elements": [],
        "widgetType": "social-icons",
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
            flat_button(primary.get("label", "Email us"), primary.get("url", "mailto:team@bootycenter.com")),
            flat_button(secondary.get("label", "WhatsApp"), secondary.get("url", "#"), variant=sec_variant),
        ],
        "isInner": True,
    }


def _hero(spec: dict[str, Any]) -> dict:
    primary = spec.get("primary_cta", {})
    secondary = spec.get("secondary_cta", {})
    return flat_section(
        [
            flat_label(spec.get("label", "Client support"), on_dark=True),
            type_heading(spec["headline"], "h1", "center", Surface.DARK),
            body_on_dark(f'<p style="text-align:center;">{spec["subline"]}</p>'),
            _button_row(primary, secondary, on_dark=True),
            body_on_dark(
                '<p style="text-align:center;">'
                '<a href="/articles/" style="color:#FFFFFF;">Articles</a> · '
                '<a href="/glute-expert-coaches/" style="color:#FFFFFF;">Coaches</a> · '
                '<a href="/" style="color:#FFFFFF;">Programs</a></p>'
            ),
        ],
        bg=INK,
        pad="88",
    )


def _intro_seo(spec: dict[str, Any]) -> dict:
    children: list[dict] = [section_heading(spec["title"])]
    for paragraph in spec.get("paragraphs", []):
        children.append(type_text(f"<p>{paragraph}</p>"))
    image_id = spec.get("image_id")
    image_alt = spec.get("image_alt", "Booty Center contact us support")
    if image_id:
        children.append(_content_image(int(image_id), image_alt))
    return flat_section(children, bg=MINT, pad="72")


def _offerings(spec: dict[str, Any]) -> dict:
    cards = [
        flat_card(
            [
                type_heading(item["title"], "h3", "left"),
                type_text(f"<p>{item['body']}</p>"),
            ]
        )
        for item in spec.get("items", [])
    ]
    return flat_section(
        [
            section_heading(spec.get("title", "How we can help")),
            type_text(
                "<p style='text-align:center;'>Choose the topic that matches your question. "
                "A real Booty Center coach or support specialist replies to every message.</p>",
                "center",
            ),
            card_grid(cards, cols=2 if len(cards) > 3 else 3),
        ],
        bg=WHITE,
    )


def _process(spec: dict[str, Any]) -> dict:
    cards = [
        flat_card(
            [
                type_heading(step["title"], "h3", "left"),
                type_text(f"<p>{step['body']}</p>"),
            ]
        )
        for step in spec.get("steps", [])
    ]
    cols = 2 if len(cards) > 3 else len(cards) or 2
    return flat_section(
        [
            section_heading(spec.get("title", "What happens when you contact us")),
            type_text(f"<p style='text-align:center;'>{spec.get('lead', '')}</p>", "center"),
            card_grid(cards, cols=cols),
        ],
        bg=MINT,
    )


def _channels(spec: dict[str, Any]) -> dict:
    def channel_card(title: str, html: str) -> dict:
        return flat_card(
            [
                type_heading(title, "h3", "center"),
                type_text(f'<p style="text-align:center;">{html}</p>', "center"),
            ]
        )

    cols = [
        channel_card(
            "Email",
            f'<a href="mailto:team@bootycenter.com" style="color:{BRAND};">team@bootycenter.com</a>',
        ),
        channel_card(
            "WhatsApp",
            f'<a href="https://wa.me/573027091986" style="color:{BRAND};" target="_blank" rel="noopener">+57 302 7091986</a>',
        ),
        flat_card([type_heading("Follow us", "h3", "center"), _social_icons()]),
    ]
    return flat_section(
        [
            flat_label(spec.get("subtitle", "Reach us directly")),
            section_heading(spec.get("title", "Email, phone, and social")),
            type_text(f'<p style="text-align:center;">{spec.get("lead", "")}</p>', "center"),
            card_grid(cols),
        ],
        bg=WHITE,
    )


def _trust(spec: dict[str, Any]) -> dict:
    stat_cards = [
        flat_card(
            [
                type_heading(stat["value"], "h3", "center"),
                type_text(f'<p style="text-align:center;">{stat["label"]}</p>', "center", size="small"),
            ]
        )
        for stat in spec.get("stats", [])
    ]
    quote = flat_card(
        [
            type_text(f'<p style="text-align:center;">"{spec.get("quote", "")}"</p>', "center"),
            type_text(
                f'<p style="text-align:center;"><em>{spec.get("attribution", "")}</em></p>',
                "center",
                size="small",
            ),
        ]
    )
    authority = type_text(
        '<p style="text-align:center;">'
        '<a href="https://www.acsm.org/education-resources/trending-topics-resources/physical-activity-guidelines" '
        'target="_blank" rel="noopener">ACSM physical activity guidelines</a> · '
        '<a href="https://www.issaonline.com/" target="_blank" rel="noopener">ISSA fitness education</a></p>',
        "center",
        size="small",
    )
    note = spec.get("note")
    children: list[dict] = [
        section_heading(spec.get("title", "Why clients contact us")),
        card_grid(stat_cards),
        quote,
    ]
    if note:
        children.append(type_text(f"<p style='text-align:center;'>{note}</p>", "center", size="small"))
    children.append(authority)
    return flat_section(children, bg=MINT)


def _faq(spec: dict[str, Any]) -> dict:
    items = [(i["q"], f"<p>{i['a']}</p>") for i in spec.get("items", [])]
    return flat_section(
        [
            section_heading(spec.get("title", "Contact us FAQs")),
            flat_card([faq_accordion(items)]),
        ],
        bg=WHITE,
        pad="72",
    )


def _closing_cta(spec: dict[str, Any]) -> dict:
    btn = spec.get("button", {})
    return flat_section(
        [
            section_heading(spec.get("title", "Ready to start training?"), on_dark=True),
            body_on_dark(f'<p style="text-align:center;">{spec.get("subline", "")}</p>'),
            flat_button(btn.get("label", "Meet our coaches"), btn.get("url", "/glute-expert-coaches/")),
        ],
        bg=INK,
        pad="72",
    )


_SECTION_BUILDERS = {
    "hero": _hero,
    "intro_seo": _intro_seo,
    "offerings": _offerings,
    "process": _process,
    "channels": _channels,
    "trust": _trust,
    "faq": _faq,
    "closing_cta": _closing_cta,
}


def build_contact_page_from_blueprint(blueprint: dict[str, Any] | None = None) -> list[dict]:
    bp = blueprint or load_page_blueprint("contact-us")
    seo = bp.get("seo", {})
    page: list[dict] = []
    for section in bp.get("sections", []):
        builder = _SECTION_BUILDERS.get(section.get("type", ""))
        if not builder:
            raise ValueError(f"Unknown section type: {section.get('type')}")
        spec = dict(section)
        if spec.get("type") == "intro_seo" and not spec.get("image_id"):
            spec["image_id"] = seo.get("hero_image_id")
            spec["image_alt"] = seo.get("hero_image_alt", seo.get("featured_image_alt", ""))
        page.append(builder(spec))
    sanitize_copy_in_tree(page)
    errors = validate_contrast(page)
    if errors:
        raise ValueError("Contrast validation failed:\n" + "\n".join(errors))
    return page


def build_contact_page(keyword: str = "contact us") -> list[dict]:
    bp = load_page_blueprint("contact-us")
    if keyword != bp.get("focus_keyword", keyword):
        bp = {**bp, "focus_keyword": keyword}
    return build_contact_page_from_blueprint(bp)
