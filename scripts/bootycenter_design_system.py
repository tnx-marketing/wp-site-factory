"""Booty Center Elementor design system - contrast-safe, export-first section builders.

Globals on bootycenter.com (never swap these across light/dark surfaces):
  primary     #FF0080  - pink CTA, dividers, accents
  secondary   #111827  - ink headings on light surfaces
  text        #555555  - body on light surfaces
  a44eedb     #111827  - ink titles on LIGHT bands (also used as dark section bg)
  4f59518     #FFFFFF  - light text on DARK bands only (also used as dark section bg)
  3b17505     #4B5563  - muted body on light surfaces
  348b518     - border accent for buttons/cards
"""

from __future__ import annotations

import copy
import json
import re
import secrets
from enum import Enum
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BC = ROOT / "sites/bootycenter"
HOME_EXPORT = BC / "exports/home-6184.json"
COACHES_EXPORT = BC / "exports/coaches-871-export.json"
ARTICLES_EXPORT = BC / "exports/articles-2362-export.json"
CONTACT_EXPORT = BC / "exports/contact-5095-export.json"

# Surfaces
SURFACE_MINT = "#F5FDEF"
SURFACE_WHITE = "#FFFFFF"
SURFACE_PEACH = "#FFBAA714"
SURFACE_INK = "#111827"
BORDER = "#E5E7EB"
INK = "#111827"
BODY = "#555555"
MUTED = "#4B5563"
LIGHT_BODY = "#D1D5DB"
LIGHT_MUTED = "#9CA3AF"
PINK = "#FF0080"
PEACH_ACCENT = "#FFBAA7"

# Elementor globals
G_PRIMARY = "globals/colors?id=primary"
G_SECONDARY = "globals/colors?id=secondary"
G_TEXT = "globals/colors?id=text"
G_INK = "globals/colors?id=a44eedb"  # titles on LIGHT only
G_ON_DARK = "globals/colors?id=4f59518"  # text on DARK only
G_MUTED = "globals/colors?id=3b17505"
G_BORDER = "globals/colors?id=348b518"

LIGHT_BACKGROUNDS = {SURFACE_MINT, SURFACE_WHITE, SURFACE_PEACH, "#F9F9F9", "#f9f9f9"}
DARK_BACKGROUNDS = {SURFACE_INK, "#000000"}


class Surface(str, Enum):
    LIGHT = "light"
    DARK = "dark"


def eid() -> str:
    return secrets.token_hex(4)


def _faq_accordion(items: list[tuple[str, str]]) -> dict:
    """Shared FAQ accordion - use bootycenter.typography.faq_accordion in new page builders."""
    from bootycenter.typography import faq_accordion

    return faq_accordion(items)


def new_id() -> str:
    return secrets.token_hex(4)


def sanitize_copy_string(text: str) -> str:
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("&ndash;", "-").replace("&mdash;", "-")

    def fix_partial_quote(match: re.Match[str]) -> str:
        open_q, phrase, punct, close_q = match.groups()
        if punct == "." and len(phrase.split()) >= 8:
            return match.group(0)
        return f"{open_q}{phrase}{close_q}{punct}"

    return re.sub(r'([\u201c"])([^"\u201d\u201c]+?)([,.])([\u201d"])', fix_partial_quote, text)


def sanitize_copy_in_tree(node: dict | list | str) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(value, str):
                node[key] = sanitize_copy_string(value)
            else:
                sanitize_copy_in_tree(value)
    elif isinstance(node, list):
        for item in node:
            sanitize_copy_in_tree(item)


def remap_ids(node: dict) -> None:
    if "id" in node:
        node["id"] = new_id()
    settings = node.get("settings", {})
    for item in settings.get("icon_list", []) or []:
        if "_id" in item:
            item["_id"] = new_id()
    for tab in settings.get("tabs", []) or []:
        if "_id" in tab:
            tab["_id"] = new_id()
    for child in node.get("elements", []) or []:
        remap_ids(child)


def deep_clone(node: dict) -> dict:
    cloned = copy.deepcopy(node)
    remap_ids(cloned)
    sanitize_copy_in_tree(cloned)
    return cloned


def load_home() -> dict:
    return json.loads(HOME_EXPORT.read_text())


def load_coaches_export() -> dict:
    return json.loads(COACHES_EXPORT.read_text())


def load_articles_export() -> dict:
    return json.loads(ARTICLES_EXPORT.read_text())


def load_contact_export() -> dict:
    return json.loads(CONTACT_EXPORT.read_text())


def find_top_section(export: dict, section_id: str) -> dict:
    for section in export["json"]:
        if section.get("id") == section_id:
            return section
    raise KeyError(f"section {section_id!r} not found")


def clone_home_section(section_id: str) -> dict:
    return deep_clone(find_top_section(load_home(), section_id))


def walk_nodes(node: dict | list, parent: dict | None = None):
    if isinstance(node, list):
        for item in node:
            yield from walk_nodes(item, parent)
        return
    yield node, parent
    for child in node.get("elements", []) or []:
        yield from walk_nodes(child, node)


def section_background(section: dict) -> str | None:
    settings = section.get("settings", {})
    bg = settings.get("background_color")
    if bg:
        return str(bg).upper()
    globs = settings.get("__globals__", {})
    if globs.get("background_color") == G_INK:
        return SURFACE_INK
    if globs.get("background_color") == G_ON_DARK:
        return SURFACE_INK
    if globs.get("background_color") == G_PRIMARY:
        return SURFACE_INK
    if settings.get("background_background") == "gradient" and (
        globs.get("background_color") in (G_PRIMARY, G_INK, G_ON_DARK)
        or globs.get("background_color_b") in (G_PRIMARY, G_INK, G_ON_DARK)
    ):
        return SURFACE_INK
    return None


def validate_contrast(page: list[dict]) -> list[str]:
    """Fail build if light-on-light or dark-on-dark text is detected."""
    errors: list[str] = []
    current_bg = SURFACE_WHITE

    for section in page:
        if section.get("elType") == "container":
            bg = section_background(section)
            if bg:
                current_bg = bg

        for node, _ in walk_nodes(section):
            if node.get("elType") != "widget":
                continue
            settings = node.get("settings", {})
            wt = node.get("widgetType")
            globs = settings.get("__globals__", {})
            on_light = current_bg in LIGHT_BACKGROUNDS or current_bg is None

            if on_light:
                if globs.get("text_color") == G_ON_DARK or globs.get("title_color") == G_ON_DARK:
                    errors.append(f"{wt}: G_ON_DARK text on light surface {current_bg}")
                if settings.get("title_color", "").upper() in ("#FFFFFF", "#FFF"):
                    errors.append(f"{wt}: white title on light surface {current_bg}")
                if settings.get("text_color", "").upper() in ("#FFFFFF", "#FFF"):
                    errors.append(f"{wt}: white text on light surface {current_bg}")

            if current_bg in DARK_BACKGROUNDS:
                if globs.get("text_color") == G_MUTED and wt == "text-editor":
                    errors.append(f"{wt}: muted body text on dark surface")
                if settings.get("title_color", "").upper() == INK:
                    errors.append(f"{wt}: ink title on dark surface")

    return errors


def _title_globals(surface: Surface, header_size: str) -> dict:
    if surface == Surface.DARK:
        return {"__globals__": {"title_color": G_ON_DARK}}
    if header_size == "h1":
        return {"__globals__": {"title_color": G_SECONDARY}}
    return {"__globals__": {"title_color": G_INK}}


def _text_globals(surface: Surface) -> dict:
    if surface == Surface.DARK:
        return {"__globals__": {"text_color": G_ON_DARK}}
    return {"__globals__": {"text_color": G_MUTED}}


def heading(
    title: str,
    header_size: str = "h2",
    align: str = "center",
    surface: Surface = Surface.LIGHT,
    font: str = "Roboto Condensed",
    size_px: int | None = None,
) -> dict:
    default = {"h1": 60, "h2": 48, "h3": 28}.get(header_size, 36)
    px = size_px or default
    settings: dict = {
        "title": title,
        "header_size": header_size,
        "align": align,
        "typography_typography": "custom",
        "typography_font_family": font,
        "typography_font_size": {"unit": "px", "size": px, "sizes": []},
        "typography_font_size_mobile": {"unit": "px", "size": max(24, px - 16), "sizes": []},
        "typography_font_weight": "500" if font == "Roboto Condensed" else "400",
        "typography_line_height": {"unit": "px", "size": px + 8, "sizes": []},
        "_animation": "fadeInUp",
    }
    settings.update(_title_globals(surface, header_size))
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "heading"}


def rich_text(html: str, align: str = "left", surface: Surface = Surface.LIGHT, font: str = "Open Sans") -> dict:
    settings: dict = {
        "editor": html,
        "typography_typography": "custom",
        "typography_font_family": font,
        "typography_font_size": {"unit": "px", "size": 20, "sizes": []},
        "typography_font_weight": "400",
        "_animation": "fadeInUp",
    }
    if align != "left":
        settings["align"] = align
    settings.update(_text_globals(surface))
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "text-editor"}


def eyebrow(text: str, align: str = "center") -> dict:
    return rich_text(
        f'<p style="text-align:{align};color:{LIGHT_MUTED};font-family:Montserrat;font-size:13px;'
        f'letter-spacing:1.6px;text-transform:uppercase;margin:0;">{text}</p>',
        align=align,
        font="Montserrat",
    )


def icon_list(items: list[tuple[str, str]], surface: Surface = Surface.LIGHT) -> dict:
    settings: dict = {
        "icon_list": [
            {"text": text, "selected_icon": {"value": icon, "library": "fa-regular"}, "_id": eid()[:7]}
            for text, icon in items
        ],
        "space_between": {"unit": "px", "size": 14, "sizes": []},
        "icon_align": "left",
        "icon_size": {"unit": "px", "size": 18, "sizes": []},
        "icon_typography_typography": "custom",
        "icon_typography_font_family": "ABeeZee",
        "icon_typography_font_size": {"unit": "px", "size": 18, "sizes": []},
        "__globals__": {"icon_color": G_PRIMARY},
        "_animation": "fadeInUp",
    }
    if surface == Surface.DARK:
        settings["__globals__"]["text_color"] = G_ON_DARK
    else:
        settings["__globals__"]["text_color"] = G_MUTED
    return {"id": eid(), "elType": "widget", "settings": settings, "elements": [], "widgetType": "icon-list"}


def primary_button(text: str, url: str = "/") -> dict:
    return {
        "id": eid(),
        "elType": "widget",
        "settings": {
            "text": text,
            "link": {"url": url, "is_external": "", "nofollow": "", "custom_attributes": ""},
            "align": "center",
            "typography_typography": "custom",
            "typography_font_family": "ABeeZee",
            "typography_font_size": {"unit": "px", "size": 16, "sizes": []},
            "border_border": "solid",
            "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
            "text_padding": {"unit": "px", "top": "18", "right": "36", "bottom": "18", "left": "36", "isLinked": False},
            "hover_animation": "grow",
            "button_box_shadow_box_shadow_type": "yes",
            "button_box_shadow_box_shadow": {
                "horizontal": 0,
                "vertical": 0,
                "blur": 10,
                "spread": 0,
                "color": "rgba(255, 186, 167, 0.52)",
            },
            "__globals__": {
                "background_color": G_PRIMARY,
                "border_color": G_BORDER,
                "button_text_color": G_ON_DARK,
                "hover_color": G_INK,
                "button_background_hover_color": G_ON_DARK,
                "button_hover_border_color": G_BORDER,
            },
            "_animation": "fadeInUp",
        },
        "elements": [],
        "widgetType": "button",
    }


def divider() -> dict:
    return {
        "id": eid(),
        "elType": "widget",
        "settings": {
            "weight": {"unit": "px", "size": 3, "sizes": []},
            "width": {"unit": "%", "size": 10, "sizes": []},
            "align": "center",
            "gap": {"unit": "px", "size": 16, "sizes": []},
            "__globals__": {"color": G_PRIMARY},
            "_animation": "fadeInUp",
        },
        "elements": [],
        "widgetType": "divider",
    }


def inner_wrap(children: list[dict], width: str = "85") -> dict:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "column",
            "content_width": "full",
            "width": {"unit": "%", "size": float(width), "sizes": []},
            "width_mobile_extra": {"unit": "%", "size": 100, "sizes": []},
            "flex_gap": {"unit": "px", "size": 20, "column": "20", "row": "20"},
        },
        "elements": children,
        "isInner": True,
    }


def band(
    children: list[dict],
    bg: str = SURFACE_MINT,
    pad_top: str = "80",
    pad_bottom: str = "80",
    animation: str = "",
) -> dict:
    settings: dict = {
        "flex_direction": "row",
        "flex_justify_content": "center",
        "background_background": "classic",
        "background_color": bg,
        "padding": {
            "unit": "px",
            "top": pad_top,
            "right": "20",
            "bottom": pad_bottom,
            "left": "20",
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
    }
    if animation:
        settings["animation"] = animation
    return {"id": eid(), "elType": "container", "settings": settings, "elements": [inner_wrap(children)], "isInner": False}


def coaches_hero_image() -> dict:
    return deep_clone(find_top_section(load_coaches_export(), "c6bd992"))


def coaches_h1_band(title: str) -> dict:
    section = deep_clone(find_top_section(load_coaches_export(), "e8533c8"))
    for node, _ in walk_nodes(section):
        if node.get("widgetType") == "heading" and node.get("settings", {}).get("header_size") == "h1":
            node["settings"]["title"] = title
    return section


def section_intro_peach(keyword: str) -> dict:
    """Peach editorial band - cloned typography from Home fe78604 inner shell."""
    intro = (
        f"<p><strong>Every Booty Center client works with a certified {keyword}</strong> who designs "
        "personalized glute and lower-body programs using evidence-based exercise physiology, not "
        "generic templates. Our fitness coaches combine Stanford and Harvard sports-science training "
        "with hands-on experience from IFBB Pro athletes, UFC fighters, and international competition prep.</p>"
        "<p>Booty Center built this coach panel so you can see exactly who guides your transformation "
        "before you start. Each specialist here focuses on hypertrophy, glute activation, injury-aware "
        "progressions, and sustainable results. Explore our "
        '<a href="/">personalized glute training homepage</a>, '
        '<a href="/shop/">Booty Center shop</a>, or '
        '<a href="/articles/">glute training articles</a>.</p>'
        f'<p>For industry standards, see the '
        '<a href="https://www.acsm.org/education-resources/trending-topics-resources/physical-activity-guidelines" '
        'target="_blank" rel="noopener">ACSM physical activity guidelines</a>.</p>'
        f"<p>Still researching? A Booty Center {keyword} can explain how our 28-Day Booty Blueprint, "
        "hypertrophy blocks, and maintenance phases fit your schedule. We support travelers, postpartum "
        "return-to-training clients, and athletes who need glute strength without knee pain.</p>"
    )
    return band(
        [
            eyebrow("Science-backed coaching"),
            heading(f"Why Our {keyword.title()} Team Delivers Proven Results", "h2", "center", Surface.LIGHT, "ABeeZee", 36),
            rich_text(f'<p style="text-align:center;">{intro}</p>', "center"),
            divider(),
            icon_list(
                [
                    (f"Custom plans from a dedicated {keyword}", "far fa-check-circle"),
                    ("Weekly form reviews and progression tweaks", "far fa-check-circle"),
                    ("Nutrition aligned with medical staff", "far fa-check-circle"),
                    ("Online and in-person coaching worldwide", "far fa-check-circle"),
                ]
            ),
        ],
        bg=SURFACE_PEACH,
        animation="slideInUp",
    )


def section_testimonials() -> dict:
    """Clone Home client-success grid (42424a6) - proven peach cards + photography."""
    section = clone_home_section("42424a6")
    for node, _ in walk_nodes(section):
        if node.get("widgetType") == "heading":
            node["settings"]["title"] = "Real Women. Real Coaches."
        if node.get("widgetType") == "text-editor":
            editor = node["settings"].get("editor", "")
            if "See what's possible" in editor or "See what&#039;s possible" in editor:
                node["settings"]["editor"] = (
                    "<p>See what is possible when you train with a Booty Center glute expert who "
                    "adjusts your plan every week, not a generic app.</p>"
                )
    return section


def section_credentials(keyword: str) -> dict:
    body = (
        f"<p>Booty Center only hires a {keyword} who meets strict education, coaching, and client-outcome "
        "standards. Every fitness coach on this page has been vetted for glute specialization, communication, "
        "and long-term program design.</p>"
        "<h3>Education and sports-science background</h3>"
        f"<p>Our lead {keyword} leadership includes advanced study in exercise physiology, pharmaceutical "
        "human physiology, and sports science research. Coaches understand how hip thrust load, step-up "
        "angles, and recovery weeks change glute recruitment.</p>"
        "<h3>Competition and elite-athlete experience</h3>"
        "<p>Several Booty Center coaches are IFBB Pro athletes or have trained Olympia qualifiers, UFC "
        "fighters, and Spartan Race competitors. That experience informs deloads, peak weeks, and "
        "travel-friendly sessions.</p>"
        "<h3>Personalized coaching, not templates</h3>"
        f"<p>When you hire a Booty Center {keyword}, you receive a custom plan built from your photos, "
        "measurements, injury history, and equipment access. Your fitness coach adjusts volume every week.</p>"
        "<h3>Nutrition integration</h3>"
        "<p>Glute growth requires aligned nutrition. Our glute expert coaches collaborate with medical and "
        "sports nutrition staff so protein targets, calorie phases, and supplement choices support your "
        "training block.</p>"
        "<h3>Continuing education for every glute expert</h3>"
        f"<p>Booty Center invests in ongoing education so each {keyword} stays current on hypertrophy "
        "research, injury-prevention protocols, and women-specific training considerations.</p>"
        "<h3>Online and in-person availability</h3>"
        f"<p>Whether you train at home or on the road, your assigned {keyword} delivers form feedback, "
        "video reviews, and accountability check-ins.</p>"
        "<h3>Transparent expertise on this coach panel</h3>"
        "<p>This page lists every senior glute expert and fitness coach behind Booty Center programs. Read "
        "each bio, compare credentials, and start with the coach best matched to your goals. Return to our "
        '<a href="/">homepage</a> to request your personalized assessment or '
        '<a href="/articles/">training articles</a>.</p>'
        "<h3>Results our glute expert clients report</h3>"
        f"<p>Clients who follow a Booty Center {keyword} program consistently report stronger glute activation, "
        "better hip stability, improved posture, and measurable inch changes within the first training block. "
        "Our fitness coaches track hip circumference, strength PRs, and movement quality so progress is visible.</p>"
        f"<p>If you are comparing coaches online, ask whether they specialize in glute hypertrophy, whether they "
        f"adjust plans weekly, and whether nutrition is included. A true {keyword} answers yes to all three.</p>"
    )
    return band(
        [
            heading("What Every Booty Center Glute Expert Must Deliver", "h2", "center"),
            rich_text(body),
        ],
        bg=SURFACE_MINT,
    )


def section_faq(keyword: str) -> dict:
    items = [
        (
            f"What is a {keyword} at Booty Center?",
            f"<p>A {keyword} is a certified coach who specializes in glute hypertrophy, lower-body "
            "mechanics, and personalized program design. Booty Center glute experts combine sports-science "
            "education with hands-on coaching for in-person and online clients.</p>",
        ),
        (
            f"How do I work with a Booty Center glute expert?",
            '<p>Start on our <a href="/">homepage</a> to request a personalized assessment. '
            "A fitness coach reviews your goals, training history, and schedule, then assigns "
            "the best glute expert for your plan.</p>",
        ),
        (
            "Do your glute expert coaches train beginners?",
            "<p>Yes. Every program is scaled to your level. Our glute expert team uses progressive overload, "
            "mobility work, and form checks so beginners and advanced athletes both train safely.</p>",
        ),
        (
            "Can I combine glute expert coaching with nutrition support?",
            "<p>Yes. Booty Center pairs glute expert training with medical and sports nutrition guidance "
            "from coaches like Lida, so your meals support muscle growth and recovery.</p>",
        ),
        (
            "Why choose Booty Center over a generic fitness app?",
            f"<p>You work with a real {keyword}, not an algorithm. Programs are custom-built, reviewed "
            "weekly, and backed by a team that has trained Olympia-level athletes and everyday clients "
            "across five continents.</p>"
            f'<p>Ready to meet your coach? Scroll the bios above, then start on our '
            '<a href="/">homepage</a> to connect with a Booty Center glute expert who matches your '
            "experience level and schedule. New clients receive a welcome walkthrough before the first "
            "training week begins.</p>",
        ),
    ]
    return band(
        [
            heading(f"{keyword.title()} Coaching FAQs", "h2", "center"),
            _faq_accordion(items),
        ],
        bg=SURFACE_WHITE,
        pad_top="60",
        pad_bottom="60",
    )


def section_dark_cta(keyword: str) -> dict:
    """Clone Home ink band (71c7249) - correct dark-surface contrast out of the box."""
    section = clone_home_section("71c7249")
    replacements = {
        "Stop guessing. Get the plan.": "Train With a Certified Glute Expert Today",
        "Get the exact 28-day blueprint we use to transform our private clients. Learn the three pillars of glute growth:":
        f"Book your personalized glute program and meet the coach who will guide every rep, deload, and "
        f"nutrition adjustment. Our fitness coaches are available for online and in-person clients worldwide.",
    }
    for node, _ in walk_nodes(section):
        wt = node.get("widgetType")
        settings = node.get("settings", {})
        if wt == "heading" and settings.get("header_size") == "h3":
            settings["title"] = "Train With a Certified Glute Expert Today"
        if wt == "text-editor":
            for old, new in replacements.items():
                if old in settings.get("editor", ""):
                    settings["editor"] = f"<p>{new}</p>"
        if wt == "button":
            settings["text"] = "Start Your Glute Expert Program"
            settings["link"] = {"url": "/", "is_external": "", "nofollow": "", "custom_attributes": ""}
    # Append footer links as extra widget in text column
    for node, parent in walk_nodes(section):
        if node.get("widgetType") == "button" and parent:
            parent["elements"].append(
                rich_text(
                    '<p style="text-align:left;">'
                    '<a href="/shop/" style="color:#FFBAA7;">Shop Booty Center apparel</a> | '
                    '<a href="/articles/" style="color:#FFBAA7;">Read coaching articles</a></p>'
                    f'<p style="color:{LIGHT_MUTED};">Questions before you enroll? Book a consult through the '
                    f'<a href="/" style="color:#FFBAA7;">Booty Center homepage</a>. We will match you with the '
                    f"{keyword} who best fits your goals. Most clients hear back within one business day.</p>",
                    surface=Surface.DARK,
                )
            )
            break
    return section


def optimize_coach_bios(sections: list[dict], keyword: str) -> None:
    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            wt = node.get("widgetType")
            settings = node.get("settings", {})
            if wt == "image" and settings.get("image"):
                img = settings["image"]
                if not img.get("alt"):
                    img["alt"] = f"Booty Center {keyword} fitness coach"
                elif keyword not in img.get("alt", "").lower():
                    img["alt"] = f"{img['alt']} - Booty Center {keyword}"
            if wt == "text-editor" and settings.get("editor"):
                editor = settings["editor"]
                if "Certified Glute Expert" in editor and editor.lower().count(keyword) < 2:
                    settings["editor"] = editor.replace(
                        "Certified Glute Expert",
                        f"Certified Glute Expert ({keyword})",
                        1,
                    )
            for child in node.get("elements", []) or []:
                walk(child)

    for section in sections:
        walk(section)


def build_coaches_page(keyword: str = "glute expert") -> list[dict]:
    from bootycenter.pages.coaches import build_coaches_page as _build

    return _build(keyword)


def topic_card(title: str, count_label: str, url: str) -> dict:
    return {
        "id": eid(),
        "elType": "container",
        "settings": {
            "flex_direction": "column",
            "content_width": "full",
            "padding": {"unit": "px", "top": "28", "right": "24", "bottom": "28", "left": "24", "isLinked": True},
            "border_border": "solid",
            "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
            "border_color": BORDER,
            "background_background": "classic",
            "background_color": SURFACE_WHITE,
            "animation": "fadeInUp",
        },
        "elements": [
            heading(title, "h3", "left", INK, "ABeeZee", 22),
            rich_text(f"<p>{count_label}</p>", surface=Surface.LIGHT),
            rich_text(f'<p><a href="{url}">Browse {title} articles</a></p>', surface=Surface.LIGHT),
        ],
        "isInner": True,
    }


def section_articles_header(keyword: str) -> dict:
    intro = (
        f"<p>Welcome to Booty Center {keyword}: science-backed glute training guides written by our "
        "fitness coaches and sports-science team. Whether you are fixing lazy glutes, planning hypertrophy "
        "blocks, or choosing the right squat stance, these posts give you actionable advice for your next session.</p>"
        "<p>New articles publish regularly on hypertrophy, form cues, nutrition, recovery, and home workouts. "
        "Use the search bar in the sidebar, browse popular posts, or explore our "
        '<a href="/">personalized glute training program</a>, '
        '<a href="/glute-expert-coaches/">glute expert coaches</a>, and '
        '<a href="/shop/">Booty Center shop</a>.</p>'
        "<p>For general physical activity standards, see the "
        '<a href="https://www.acsm.org/education-resources/trending-topics-resources/physical-activity-guidelines" '
        'target="_blank" rel="noopener">ACSM physical activity guidelines</a>.</p>'
    )
    return band(
        [
            eyebrow("Booty Center knowledge hub"),
            heading("Glute Training Articles & Expert Tips", "h1", "center", Surface.LIGHT),
            rich_text(f'<p style="text-align:center;">{intro}</p>', "center"),
            divider(),
            icon_list(
                [
                    ("Glute hypertrophy and program design", "far fa-chart-line"),
                    ("Form cues, activation, and anatomy", "far fa-heartbeat"),
                    ("Nutrition and body composition", "far fa-apple-alt"),
                    ("Recovery, mobility, and home workouts", "far fa-home"),
                ]
            ),
        ],
        bg=SURFACE_MINT,
        pad_top="60",
        pad_bottom="48",
    )


def section_articles_categories() -> dict:
    cats = [
        ("/category/glute-training/", "Glute Training", "19+ articles on hypertrophy and programming"),
        ("/category/booty-exercises/", "Booty Exercises", "Exercise breakdowns and cues"),
        ("/category/sports-science-medicine/", "Sports Science", "Evidence-based training insights"),
        ("/category/body-composition/", "Body Composition", "Fat loss and muscle-building nutrition"),
    ]
    return band(
        [
            heading("Browse Glute Training Articles by Topic", "h2", "center"),
            rich_text(
                "<p style='text-align:center;'>Jump into the category that matches your goal, then read the "
                "full article library below.</p>",
                "center",
            ),
            {
                "id": eid(),
                "elType": "container",
                "settings": {
                    "container_type": "grid",
                    "grid_columns_grid": {"unit": "fr", "size": 2, "sizes": []},
                    "grid_gaps": {"column": "24", "row": "24", "isLinked": True, "unit": "px"},
                },
                "elements": [topic_card(t, c, u) for u, t, c in cats],
                "isInner": True,
            },
        ],
        bg=SURFACE_WHITE,
        pad_top="48",
        pad_bottom="48",
    )


def section_articles_listing() -> dict:
    """Preserve the live posts grid + sidebar (search, popular posts, newsletter)."""
    export = load_articles_export()
    section = deep_clone(export["json"][1])
    section.setdefault("settings", {})["padding"] = {
        "unit": "px",
        "top": "20",
        "right": "20",
        "bottom": "80",
        "left": "20",
        "isLinked": True,
    }
    for node, _ in walk_nodes(section):
        if node.get("widgetType") == "heading" and node.get("settings", {}).get("title") == "Popular post":
            node["settings"]["title"] = "Popular Posts"
    return section


def section_articles_topic_spotlights(keyword: str) -> dict:
    topics = [
        (
            "Lazy glutes and activation",
            "Many women squat and hip thrust for months without feeling glutes work. Our glute training articles on "
            "activation explain bracing, foot pressure, and pre-exhaust methods that wake up lazy glutes before heavy "
            "compounds. You will learn why the one-second abdominal drawing-in cue changes pelvic position and how "
            "stance width shifts emphasis between glute max and medius.",
        ),
        (
            "Squat stance and glute growth",
            "Foot placement is not aesthetic - it changes torque at the hip. Posts in this library compare narrow, "
            "shoulder-width, and wide stances for back squats, sumo patterns, and split squats. Booty Center coaches "
            "use these articles to teach clients why a wider stance may increase glute recruitment without adding "
            "load too quickly for beginners returning from injury.",
        ),
        (
            "Hip thrust progressions",
            "Barbell hip thrusts are a staple in Booty Center programming, but setup details matter. Articles cover "
            "bench height, chin tuck, rib position, and banded warm-ups. You will see how coaches progress from "
            "bodyweight bridges to heavy thrusts across a four-week block while protecting the lower back.",
        ),
        (
            "Nutrition for glute hypertrophy",
            "Training alone cannot build muscle in a sustained calorie deficit. Our body-composition and sports-science "
            f"posts explain protein timing, surplus phases, and realistic fat-loss rates while keeping glute sessions "
            f"productive. These {keyword} pair well with coaching from our medical and sports nutrition staff.",
        ),
        (
            "Home workouts that still build glutes",
            "Travel and busy schedules should not erase progress. Home-workout articles show banded circuits, "
            "single-leg patterns, and furniture-friendly setups that maintain glute stimulus when you cannot reach a "
            "full gym. Coaches assign these sessions during deload weeks or hotel stays.",
        ),
        (
            "Recovery, deloads, and injury-aware training",
            "Hard weeks need planned recovery. Posts explain when to reduce volume, swap axial loading for cable work, "
            "and use mobility drills for hip flexors and adductors. Booty Center glute experts use this guidance to keep "
            "clients training consistently without flare-ups in knees or lower back.",
        ),
    ]
    cards = []
    for title, body in topics:
        cards.append(
            {
                "id": eid(),
                "elType": "container",
                "settings": {
                    "flex_direction": "column",
                    "padding": {"unit": "px", "top": "32", "right": "28", "bottom": "32", "left": "28", "isLinked": True},
                    "border_border": "solid",
                    "border_width": {"unit": "px", "top": "1", "right": "1", "bottom": "1", "left": "1", "isLinked": True},
                    "border_color": BORDER,
                    "background_background": "classic",
                    "background_color": SURFACE_PEACH,
                },
                "elements": [
                    heading(title, "h3", "left", INK, "ABeeZee", 24),
                    rich_text(f"<p>{body}</p>"),
                ],
                "isInner": True,
            }
        )
    return band(
        [
            heading(f"Popular Topics in Our {keyword.title()}", "h2", "center"),
            rich_text(
                "<p style='text-align:center;'>Start with the theme closest to your current training block. Each topic "
                "links to deeper posts in the grid above and in our category archives.</p>",
                "center",
            ),
            {
                "id": eid(),
                "elType": "container",
                "settings": {
                    "container_type": "grid",
                    "grid_columns_grid": {"unit": "fr", "size": 2, "sizes": []},
                    "grid_gaps": {"column": "24", "row": "24", "isLinked": True, "unit": "px"},
                },
                "elements": cards,
                "isInner": True,
            },
        ],
        bg=SURFACE_WHITE,
        pad_top="48",
        pad_bottom="48",
    )


def section_articles_library_guide(keyword: str) -> dict:
    body = (
        f"<p>This Booty Center {keyword} library is built for women who want clear answers, not influencer noise. "
        "Every post is written or reviewed by coaches who program real clients in Hua Hin, Bangkok, and online worldwide. "
        "Use this hub when you need trustworthy guidance on glute hypertrophy, squat mechanics, lazy-glute activation, "
        "recovery weeks, and nutrition that supports muscle growth.</p>"
        "<h3>How to get the most from these glute training articles</h3>"
        "<p>Start with the category that matches your immediate question. If you are choosing exercises, open "
        "<a href=\"/category/booty-exercises/\">Booty Exercises</a>. If you want programming logic, start with "
        "<a href=\"/category/glute-training/\">Glute Training</a>. Use the sidebar search when you remember a phrase "
        "like hip thrust setup or stance width. Save posts that solve your current training block, then share them with "
        "your coach or training partner so you stay aligned on form cues and progression rules.</p>"
        "<h3>What our glute training articles cover</h3>"
        "<p><strong>Hypertrophy and program design:</strong> Learn how Booty Center coaches structure mesocycles, deloads, "
        "and exercise selection for glute-dominant lower-body training. Posts explain volume landmarks, rep ranges, and "
        "when to swap barbell hip thrusts for cable kickbacks without losing progress.</p>"
        "<p><strong>Form, activation, and anatomy:</strong> Articles break down foot placement, hip hinge patterns, "
        "posterior pelvic tilt, and why some lifters feel quads before glutes. You will find practical fixes for lazy "
        "glutes, knee tracking, and lower-back overextension during bridges and split squats.</p>"
        "<p><strong>Nutrition and body composition:</strong> Muscle growth requires aligned nutrition. Our "
        f"{keyword} on body composition explain protein targets, calorie phases, and how to eat for glute "
        "hypertrophy without guessing macros every week.</p>"
        "<p><strong>Recovery, mobility, and home training:</strong> Not every session happens in a fully equipped gym. "
        "Browse home-workout and recovery topics when you travel, train in a hotel gym, or need deload strategies that "
        "protect your hips and lower back between hard blocks. These guides explain how to keep stimulus high when "
        f"equipment is limited and how to return safely after a missed week without restarting from zero.</p>"
        "<h3>Why Booty Center publishes glute training articles</h3>"
        "<p>Education is part of our coaching model. Before a client starts a personalized plan, we want her to understand "
        "why her program looks the way it does. These articles mirror the language our glute expert coaches use in "
        "assessments, video reviews, and weekly check-ins. They also help you compare Booty Center against generic fitness "
        "apps that recycle the same templates without explaining load, volume, or recovery.</p>"
        "<p>Many readers land here after searching for a single cue - wide stance glutes, lazy glute activation, or hip thrust "
        "setup. Save those posts, test the cues in your next session, and note what changes in muscle feel and bar path. "
        "When you are ready for a coach to review your videos and build a full block, our team is one click away from this "
        f"{keyword} hub.</p>"
        "<p>If a post answers your question but you still want hands-on help, visit our "
        "<a href=\"/glute-expert-coaches/\">glute expert coaches</a> page, then start on the "
        "<a href=\"/\">homepage</a> to request a personalized assessment. You can also shop "
        "<a href=\"/shop/\">Booty Center apparel</a> worn by clients in our training content.</p>"
        f"<p>Bookmark this {keyword} hub and check back often. Our team adds new posts when we test programming changes "
        "with private clients, publish sports-science summaries, or document common form mistakes we correct every week in "
        "the gym. Whether you are comparing Booty Center to a generic fitness app or preparing for your first consult with "
        f"a glute expert, these {keyword} give you the vocabulary and training principles to ask better questions and "
        "train with confidence between coaching sessions.</p>"
    )
    return band(
        [
            heading(f"How to Use This {keyword.title()} Library", "h2", "center"),
            rich_text(body),
        ],
        bg=SURFACE_MINT,
        pad_top="60",
        pad_bottom="60",
    )


def section_articles_faq(keyword: str) -> dict:
    items = [
        (
            f"What topics do Booty Center {keyword} cover?",
            f"<p>Our library includes glute hypertrophy programming, exercise form, lazy-glute activation, nutrition for "
            "muscle growth, recovery, mobility, and home-friendly workouts. Posts are organized by category so you can "
            "jump straight to the topic you need.</p>",
        ),
        (
            "How often are new glute training articles published?",
            "<p>We add new posts regularly when our coaches document programming updates, sports-science takeaways, or "
            "common client questions. Follow categories you care about and use the sidebar to see popular reads.</p>",
        ),
        (
            "Can I ask a Booty Center coach about an article?",
            "<p>Yes. If a post raises questions about your own training, request a consult through our "
            '<a href="/">homepage</a> or review our <a href="/glute-expert-coaches/">coaching team</a>. '
            "A glute expert can explain how the article applies to your equipment, injury history, and schedule.</p>",
        ),
        (
            "Are these articles for beginners or advanced lifters?",
            "<p>Both. Posts explain concepts clearly for beginners while still offering progression rules experienced "
            "lifters can apply. Every article is written to help you train safely and make measurable progress.</p>",
        ),
        (
            "How do articles relate to Booty Center programs?",
            f"<p>Articles teach the why behind our coaching. Personalized programs on Booty Center go further with "
            f"weekly adjustments, video feedback, and nutrition support from a dedicated glute expert. Think of this "
            f"{keyword} hub as your research library and our programs as your implementation plan.</p>",
        ),
    ]
    return band(
        [
            heading(f"{keyword.title()} FAQs", "h2", "center"),
            _faq_accordion(items),
        ],
        bg=SURFACE_WHITE,
        pad_top="60",
        pad_bottom="60",
    )


def section_articles_footer_cta(keyword: str) -> dict:
    return band(
        [
            heading("Ready to Apply What You Read?", "h2", "center", Surface.LIGHT, "ABeeZee", 32),
            rich_text(
                f"<p style='text-align:center;'>Articles are only the start. Work with a Booty Center glute expert "
                f"who turns {keyword} into a personalized plan with weekly adjustments, form feedback, and nutrition "
                "support.</p>",
                "center",
            ),
            primary_button("Meet Our Glute Expert Coaches", "/glute-expert-coaches/"),
            rich_text(
                '<p style="text-align:center;">'
                '<a href="/">Start your program</a> | '
                '<a href="/shop/">Shop Booty Center</a></p>',
                "center",
            ),
        ],
        bg=SURFACE_PEACH,
        pad_top="60",
        pad_bottom="60",
        animation="fadeInUp",
    )


def build_articles_page(keyword: str = "glute training articles") -> list[dict]:
    page = [
        section_articles_header(keyword),
        section_articles_categories(),
        section_articles_listing(),
        section_articles_library_guide(keyword),
        section_articles_topic_spotlights(keyword),
        section_articles_faq(keyword),
        section_articles_footer_cta(keyword),
    ]
    sanitize_copy_in_tree(page)
    errors = validate_contrast(page)
    if errors:
        raise ValueError("Contrast validation failed:\n" + "\n".join(errors))
    return page


def build_contact_page(keyword: str = "contact us") -> list[dict]:
    from bootycenter.pages.contact import build_contact_page as _build_contact_page

    return _build_contact_page(keyword)
