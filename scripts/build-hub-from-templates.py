#!/usr/bin/env python3
"""Build mail forwarding hub by cloning real Thai Nexus Elementor sections.

Reference pages (see sites/thainexus/design-reference-pages.json):
  - 30703 Mail Forwarding Service (primary - hero, steps, why-choose)
  - 6173 TN Locations (canonical branch data - Hua Hin + Bangkok only)
  - 81 Home (announcement bar, destination card grid only)

Location facts: sites/thainexus/locations.json (do not cite Thai Nexus Residency on logistics pages).
"""

from __future__ import annotations

import copy
import json
import random
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TN = ROOT / "sites/thainexus"
sys.path.insert(0, str(ROOT / "scripts"))
from elementor_factory import build_procurement_service_page, build_uk_original_sections
from site_config import auth_header as site_auth_header, base_url as site_base_url
HOME = json.loads((TN / "exports/export-home.json").read_text())
MAIL = json.loads((TN / "exports/export-mail-30703.json").read_text())
SHIPPING = json.loads((TN / "exports/export-shipping-427.json").read_text())
LOCATIONS_DATA = json.loads((TN / "locations.json").read_text())
LOCATIONS_PAGE_URL = LOCATIONS_DATA["source_page"]["url"]
LOC_COPY = LOCATIONS_DATA["copy_snippets"]

FOCUS_KEYWORD = "mail forwarding from Thailand"

HUB_PLANNING_CARDS = [
    {
        "title": "Customs Rules by Country",
        "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/weight-hanging.svg", "id": 31505},
        "body": (
            "Mail forwarding from Thailand only works smoothly when you understand import rules at the "
            "delivery country. US de minimis thresholds differ from UK VAT after Brexit. Australia applies "
            "strict biosecurity checks. Japan requires careful documentation for food and supplements. Canada "
            "uses CBSA rules that affect whether your recipient pays on arrival. Germany follows EU customs "
            "processes. France applies import VAT on most consumer parcels. Singapore and UAE lanes have their "
            "own restricted-goods lists and commercial-invoice rules. Read the destination guide for your lane "
            "before you buy or consolidate. Thai Nexus staff in Hua Hin and Bangkok can flag common mistakes "
            "before your parcel leaves Thailand."
        ),
    },
    {
        "title": "Consolidation Savings",
        "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/box-open.svg", "id": 31518},
        "body": (
            "Ordering from several Thai sellers? We can hold packages at your Thai Nexus mailbox in Hua Hin "
            "or Bangkok, repack them into one box, and send a single international shipment. Consolidation "
            "lowers per-parcel handling and air freight. It does not change import duties at the destination. "
            "Declared value and product type still determine taxes abroad. Mail forwarding from Thailand saves "
            "most when you plan consolidation before the first domestic delivery arrives. Use the app to request "
            "consolidation when all items have reached your Thai address."
        ),
    },
    {
        "title": "Documents vs Parcels",
        "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/file-shield.svg", "id": 30951},
        "body": (
            "Bank letters, visa paperwork, and contracts often need tracked courier service with accurate "
            "recipient details. E-commerce orders need commercial invoices and honest declared values. "
            "Batteries, liquids, certain foods, and medical products are restricted on many lanes. When "
            "you are unsure, contact Thai Nexus before you purchase. We help customers daily with "
            "pre-shipment checks so mail forwarding from Thailand does not stall at foreign customs. "
            "Document-only shipments may qualify for faster postal lanes; mixed boxes need courier labels."
        ),
    },
    {
        "title": "Delivery Times and Insurance",
        "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/timer.svg", "id": 31510},
        "body": (
            f"{LOC_COPY['express_departure']} "
            "Regional lanes such as Singapore or Japan can be faster. Economy options cost less but take "
            "longer. Peak seasons and public holidays add buffer time you should plan for. Insurance and "
            "declared value must match the contents. Under-declaring creates customs risk. Thai Nexus helps "
            "you choose cover that fits each shipment when you forward from Thailand. Track every outbound "
            "parcel in the app from dispatch in Bangkok or Hua Hin to delivery abroad."
        ),
    },
]

DESTINATIONS = [
    {
        "badge": "Top Export Market",
        "title": "Mail Forwarding to the United States",
        "subtitle": "Thailand's largest export corridor",
        "icon": {"value": "fas fa-globe-americas", "library": "fa-solid"},
        "body": (
            "<p>Need bank letters, government mail, or Lazada and Shopee orders delivered in the US? "
            "This guide covers customs declarations, prohibited items, carrier options, and typical "
            "6-8 day air freight from Bangkok.</p>"
        ),
        "features": [
            "US customs and duty thresholds",
            "Prohibited and restricted items",
            "USPS and courier handoff",
            "Consolidation to cut freight costs",
        ],
        "link": "/en/mail-forwarding-thailand-to-usa/",
        "link_text": "Read USA Mail Forwarding Guide",
    },
    {
        "badge": "Major EU Corridor",
        "title": "Mail Forwarding to the United Kingdom",
        "subtitle": "Post-Brexit customs explained",
        "icon": {"value": "fas fa-mail-bulk", "library": "fa-solid"},
        "body": (
            "<p>Living in the UK but still need a Thai address? Learn HMRC import rules, VAT on parcels, "
            "restricted goods, and the fastest courier routes from Thailand to the UK.</p>"
        ),
        "features": [
            "HMRC and VAT guidance",
            "Royal Mail and courier options",
            "Documents vs parcel shipping",
            "Cost-saving consolidation tips",
        ],
        "link": "/en/mail-forwarding-thailand-to-uk/",
        "link_text": "Read UK Guide",
    },
    {
        "badge": "Top Oceania Market",
        "title": "Mail Forwarding to Australia",
        "subtitle": "Popular with expats and shoppers",
        "icon": {
            "url": "https://thainexus.co.th/wp-content/uploads/2025/08/box-open.svg",
            "id": 31518,
        },
        "body": (
            "<p>Shop Thai marketplaces and forward to Sydney, Melbourne, or Perth. Covers biosecurity checks, "
            "quarantine rules, and how to combine packages before dispatch.</p>"
        ),
        "features": [
            "Biosecurity and quarantine rules",
            "GST on imported parcels",
            "Air vs economy shipping",
            "Multi-package consolidation",
        ],
        "link": "/en/mail-forwarding-thailand-to-australia/",
        "link_text": "Read Australia Guide",
    },
    {
        "badge": "#3 Export Partner",
        "title": "Mail Forwarding to Japan",
        "subtitle": "Fast regional delivery",
        "icon": {"value": "fas fa-shipping-fast", "library": "fa-solid"},
        "body": (
            "<p>Shipping Thai wellness, food, or e-commerce products to Japan? Get clear guidance on "
            "documentation, restricted goods, and 5-7 day express options from Bangkok.</p>"
        ),
        "features": [
            "Japanese import documentation",
            "Food and supplement restrictions",
            "Express regional carriers",
            "Recurring shipment tips",
        ],
        "link": "/en/mail-forwarding-thailand-to-japan/",
        "link_text": "Read Japan Guide",
    },
    {
        "badge": "North America",
        "title": "Mail Forwarding to Canada",
        "subtitle": "CBSA customs made clear",
        "icon": {"value": "fas fa-truck", "library": "fa-solid"},
        "body": (
            "<p>Forward personal mail or online purchases to Canada with confidence. Covers CBSA rules, "
            "duty thresholds, and when air freight beats consolidated sea options.</p>"
        ),
        "features": [
            "CBSA customs thresholds",
            "Courier vs postal delivery",
            "Prohibited item checklist",
            "Package consolidation advice",
        ],
        "link": "/en/mail-forwarding-thailand-to-canada/",
        "link_text": "Read Canada Guide",
    },
    {
        "badge": "EU Gateway",
        "title": "Mail Forwarding to Germany",
        "subtitle": "Leading European entry point",
        "icon": {
            "url": "https://thainexus.co.th/wp-content/uploads/2025/08/file-shield.svg",
            "id": 30951,
        },
        "body": (
            "<p>Importing to Hamburg, Berlin, or Munich? Understand EU customs, commercial invoices, "
            "and how Thai Nexus prepares export paperwork before your parcel leaves Thailand.</p>"
        ),
        "features": [
            "EU customs and VAT",
            "Commercial invoice requirements",
            "B2B and personal shipments",
            "Freight and last-mile options",
        ],
        "link": "/en/mail-forwarding-thailand-to-germany/",
        "link_text": "Read Germany Guide",
    },
    {
        "badge": "ASEAN Hub",
        "title": "Mail Forwarding to Singapore",
        "subtitle": "Fast regional shipping",
        "icon": {"value": "fas fa-map-marker-alt", "library": "fa-solid"},
        "body": (
            "<p>Need documents or parcels in Singapore quickly? Learn ASEAN shipping lanes, restricted items, "
            "and how a Thai Nexus address simplifies cross-border orders.</p>"
        ),
        "features": [
            "Same-week regional delivery",
            "Business document forwarding",
            "Restricted goods overview",
            "Multi-order consolidation",
        ],
        "link": "/en/mail-forwarding-thailand-to-singapore/",
        "link_text": "Read Singapore Guide",
    },
    {
        "badge": "Express Middle East",
        "title": "Mail Forwarding to the UAE",
        "subtitle": "Dubai and Abu Dhabi routes",
        "icon": {"value": "fas fa-plane", "library": "fa-solid"},
        "body": (
            "<p>Forwarding fashion, supplements, or personal parcels to the UAE? Covers 3-4 day express air "
            "options, customs fees, and prohibited item lists for Dubai and Abu Dhabi.</p>"
        ),
        "features": [
            "Express air freight options",
            "UAE customs fee overview",
            "Restricted and prohibited items",
            "Personal vs commercial mail",
        ],
        "link": "/en/mail-forwarding-thailand-to-uae/",
        "link_text": "Read UAE Guide",
    },
    {
        "badge": "EU Consumer Market",
        "title": "Mail Forwarding to France",
        "subtitle": "Personal and business parcels",
        "icon": {
            "url": "https://thainexus.co.th/wp-content/uploads/2025/08/badge-dollar.svg",
            "id": 30960,
        },
        "body": (
            "<p>Receive Thai purchases in France without customs surprises. Covers import VAT, courier choices "
            "from Bangkok, and tips for recurring shipments to Paris and regional hubs.</p>"
        ),
        "features": [
            "French import VAT rules",
            "Courier comparison",
            "Cosmetics and food restrictions",
            "Recurring shipment setup",
        ],
        "link": "/en/mail-forwarding-thailand-to-france/",
        "link_text": "Read France Guide",
    },
]


def new_id() -> str:
    return secrets.token_hex(4)[:7]


def remap_ids(node: dict) -> None:
    if "id" in node:
        node["id"] = new_id()
    settings = node.get("settings", {})
    for item in settings.get("icon_list", []) or []:
        if "_id" in item:
            item["_id"] = new_id()
    for child in node.get("elements", []) or []:
        remap_ids(child)


def deep_clone(node: dict) -> dict:
    cloned = copy.deepcopy(node)
    remap_ids(cloned)
    fix_dashes_in_tree(cloned)
    return cloned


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


def fix_dashes_in_tree(node: dict | list | str) -> None:
    """Backward-compatible alias."""
    sanitize_copy_in_tree(node)


def set_widget_text(container: dict, widget_type: str, **settings) -> None:
    for el in container.get("elements", []):
        if el.get("elType") == "widget" and el.get("widgetType") == widget_type:
            el["settings"].update(settings)
            return
    raise KeyError(f"widget {widget_type} not found")


def find_widgets(container: dict, widget_type: str) -> list[dict]:
    found = []

    def walk(node: dict) -> None:
        if node.get("elType") == "widget" and node.get("widgetType") == widget_type:
            found.append(node)
        for child in node.get("elements", []) or []:
            walk(child)

    walk(container)
    return found


def remove_widgets(container: dict, widget_type: str) -> None:
    def walk(parent: dict) -> None:
        if "elements" not in parent:
            return
        parent["elements"] = [
            el
            for el in parent["elements"]
            if not (el.get("elType") == "widget" and el.get("widgetType") == widget_type)
        ]
        for el in parent["elements"]:
            walk(el)

    walk(container)


def make_destination_card(template: dict, dest: dict) -> dict:
    card = deep_clone(template)
    widgets = card["elements"]
    widgets[0]["settings"]["text"] = dest["badge"]
    icon_settings = {"title_text": dest["title"], "description_text": dest["subtitle"]}
    if "value" in dest["icon"]:
        icon_settings["selected_icon"] = dest["icon"]
    else:
        icon_settings["selected_icon"] = dest["icon"]
    widgets[1]["settings"].update(icon_settings)
    widgets[2]["settings"]["editor"] = dest["body"]
    widgets[3]["settings"]["icon_list"] = [
        {
            "text": text,
            "selected_icon": {"value": "fas fa-circle", "library": "fa-solid"},
            "_id": new_id(),
        }
        for text in dest["features"]
    ]
    widgets[4]["settings"]["icon_list"] = [
        {
            "text": dest["link_text"],
            "selected_icon": {"value": "fas fa-long-arrow-alt-right", "library": "fa-solid"},
            "_id": new_id(),
            "link": {
                "url": dest["link"],
                "is_external": "",
                "nofollow": "",
                "custom_attributes": "",
            },
        }
    ]
    return card


def customize_ddp_section(section: dict) -> dict:
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = "DDP vs DAP for Forwarded Mail - Explained Simply"
    if editors:
        editors[0]["settings"]["editor"] = (
            "<p><b>When forwarding mail from Thailand, you choose who pays import duties and customs fees.</b></p>"
            "<p><b>Thai Nexus will recommend the right option for your destination and parcel type.</b></p>"
        )
        if len(editors) > 1:
            editors[1]["settings"]["editor"] = (
                "<p><b>We handle customs prep and include duties in your quote where DDP applies.</b></p>"
                "<p><b>Advantages of DDP for forwarded mail:</b></p>"
                "<ul><li><b>No surprise fees for the recipient</b></li>"
                "<li><b>Ideal for gifts, documents, and e-commerce orders</b></li></ul>"
                "<p><b>Best when you want the recipient to receive the parcel without extra steps.</b></p>"
            )
        if len(editors) > 2:
            editors[2]["settings"]["editor"] = (
                "<p><b>We ship to the destination, but the recipient pays any import taxes on arrival.</b></p>"
                "<p><b>Advantages of DAP:</b></p>"
                "<ul><li><b>Lower upfront shipping cost</b></li>"
                "<li><b>Suits low-value personal mail and documents</b></li></ul>"
                "<p><b>The recipient may need to pay customs before delivery is completed.</b></p>"
            )
    if len(headings) > 1:
        headings[1]["settings"]["title"] = "DDP (Delivered Duty Paid)"
    if len(headings) > 2:
        headings[2]["settings"]["title"] = "DAP (Delivered At Place)"
    return section


def customize_partner_cta(section: dict) -> dict:
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    buttons = find_widgets(section, "button")
    if headings:
        headings[0]["settings"]["title"] = (
            "Thai Nexus: Your Trusted Thailand Mail Forwarding Partner"
        )
    if editors:
        editors[0]["settings"]["editor"] = (
            "<p><i><span style=\"font-weight: 400;\">Mailbox rental, mail forwarding, and international shipping "
            f"from our {LOC_COPY['two_locations_short']} locations, serving customers in Thailand and around "
            f"the world. <a href=\"{LOCATIONS_PAGE_URL}\">View branch details</a>.</span></i></p>"
        )
    if buttons:
        buttons[0]["settings"]["text"] = "Get Your Thai Address"
        buttons[0]["settings"]["link"] = {
            "url": "/en/thailand-mail-forwarding-service/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
        if len(buttons) > 1:
            buttons[1]["settings"]["text"] = "Contact Our Team"
            buttons[1]["settings"]["link"] = {
                "url": "https://wa.me/message/222T4QU4U3ICF1",
                "is_external": "",
                "nofollow": "",
                "custom_attributes": "",
            }
    return section


def set_icon_list(widget: dict, items: list[str]) -> None:
    widget["settings"]["icon_list"] = [
        {
            "text": text,
            "selected_icon": {"value": "fas fa-check-circle", "library": "fa-solid"},
            "_id": new_id(),
        }
        for text in items
    ]


def ensure_grid_columns(container: dict, columns: int = 4, rows: int = 1) -> None:
    """Preserve Elementor grid layout when cloning sections (MAIL 30703 section 2 pattern)."""
    settings = container.setdefault("settings", {})
    settings["container_type"] = "grid"
    settings["grid_columns_grid"] = {"unit": "fr", "size": columns, "sizes": []}
    settings["grid_rows_grid"] = {"unit": "fr", "size": rows, "sizes": []}


def customize_planning_card(card: dict, data: dict) -> None:
    icons = find_widgets(card, "icon")
    headings = find_widgets(card, "heading")
    editors = find_widgets(card, "text-editor")
    if icons:
        icons[0]["settings"]["selected_icon"] = {
            "value": {"url": data["icon"]["url"], "id": data["icon"]["id"]},
            "library": "svg",
        }
    if headings:
        headings[0]["settings"]["title"] = data["title"]
        headings[0]["settings"]["header_size"] = "h3"
    if editors:
        editors[0]["settings"]["editor"] = f'<p><span style="font-weight: 400;">{data["body"]}</span></p>'


def customize_hub_overview_section(section: dict) -> dict:
    """Image + text split from mail forwarding service page (30703 section 1)."""
    text_col = section["elements"][0]
    headings = find_widgets(text_col, "heading")
    editors = find_widgets(text_col, "text-editor")
    lists = find_widgets(text_col, "icon-list")
    buttons = find_widgets(text_col, "button")

    if headings:
        headings[0]["settings"]["title"] = "What Is Mail Forwarding from Thailand?"
    if editors:
        editors[0]["settings"]["editor"] = (
            "<p><span style=\"font-weight: 400;\"><strong>Mail forwarding from Thailand</strong> gives you a "
            "real Thai mailing address and a clear path to send letters, documents, and parcels overseas. "
            f"{LOC_COPY['mail_received']} "
            "Below you will find nine country guides ranked by export volume. For mailbox rental and rates, "
            "visit our <a href=\"/en/thailand-mail-forwarding-service/\">Thailand mail forwarding service</a> "
            f"page or our <a href=\"{LOCATIONS_PAGE_URL}\">branch locations</a> in "
            f"{LOC_COPY['two_locations_short']}.</span></p>"
        )
        if len(editors) > 1:
            editors[1]["settings"]["editor"] = (
                "This hub is for customers who need destination-specific guidance. "
                "For United States deliveries, start with our "
                "<a href=\"/en/mail-forwarding-thailand-to-usa/\">mail forwarding Thailand to USA</a> "
                "guide. For international postal standards, see the "
                "<a href=\"https://www.upu.int/en/Universal-Postal-Union\" target=\"_blank\" "
                "rel=\"noopener\">Universal Postal Union</a> resources on cross-border letter-post and parcels."
            )
    if lists:
        set_icon_list(
            lists[0],
            [
                "Expats who keep Thai bank or government correspondence abroad",
                "Shoppers buying from Lazada, Shopee, or Thai brands that ship domestically only",
                "Families sending gifts to the US, UK, Australia, Japan, and other destinations",
                "Small businesses sourcing products from Thailand before scaling imports",
                "Dropshippers who need a trusted Thai address for suppliers and returns",
            ],
        )
    if buttons:
        buttons[0]["settings"]["text"] = "View Mail Forwarding Service"
        buttons[0]["settings"]["link"] = {
            "url": "/en/thailand-mail-forwarding-service/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }

    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = (
            "Mail forwarding from Thailand with Thai Nexus international shipping"
        )
    return section


def customize_hub_planning_section(section: dict) -> dict:
    """SVG icon card grid from mail forwarding service page (30703 section 3)."""
    header = section["elements"][0]
    headings = find_widgets(header, "heading")
    editors = find_widgets(header, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = "Plan Mail Forwarding from Thailand by Destination"
    if editors:
        editors[0]["settings"]["editor"] = (
            "<p>Every destination has different customs thresholds, prohibited items, carriers, and delivery "
            "times. Use these planning checkpoints before you choose a country guide below.</p>"
        )

    grid_wrap = section["elements"][1]["elements"][0]
    ensure_grid_columns(grid_wrap, columns=4, rows=1)
    cards = grid_wrap["elements"][: len(HUB_PLANNING_CARDS)]
    grid_wrap["elements"] = cards
    for card, data in zip(cards, HUB_PLANNING_CARDS):
        customize_planning_card(card, data)

    footer_editors = find_widgets(section["elements"][1], "text-editor")
    if footer_editors:
        footer_editors[-1]["settings"]["editor"] = (
            "Confirm recipient address formats, postal codes, and ID requirements before you forward. "
            "Accurate labels reduce customs holds and returned parcels."
        )
    return section


def customize_hub_how_it_works(section: dict) -> dict:
    """Circle-step #F1F4F8 band from mail forwarding service page (30703 section 2)."""
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = "How Mail Forwarding from Thailand Works"

    grid = section["elements"][1]["elements"][0]
    ensure_grid_columns(grid, columns=4, rows=1)

    step_cards = grid["elements"]
    if step_cards:
        step_editors = find_widgets(step_cards[0], "text-editor")
        if step_editors:
            step_editors[0]["settings"]["editor"] = (
                f'<p><span style="font-weight: 400;">{LOC_COPY["mailbox_step"]}</span></p>'
            )

    footer_editors = find_widgets(section["elements"][2], "text-editor")
    if footer_editors:
        footer_editors[0]["settings"]["editor"] = (
            "<p>Ready to forward mail from Thailand? Pick your destination guide below or "
            "rent a Thai Nexus mailbox to get started.</p>"
        )

    buttons = find_widgets(section["elements"][2], "button")
    if buttons:
        buttons[0]["settings"]["text"] = "Get Your Thai Mailing Address"
        buttons[0]["settings"]["link"] = {
            "url": "/en/thailand-mail-forwarding-service/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_why_section(section: dict) -> dict:
    """Why-choose band from mail forwarding page (30703 section 4) with correct branch data."""
    headings = find_widgets(section, "heading")
    if len(headings) > 1:
        headings[1]["settings"]["title"] = "Why Use Thai Nexus for International Mail Forwarding?"

    icon_updates = {
        "Trusted Service": LOC_COPY["trusted_service"],
        "One-Stop Service": LOC_COPY["one_stop_logistics"],
    }
    for icon_box in find_widgets(section, "icon-box"):
        title = icon_box["settings"].get("title_text", "")
        if title in icon_updates:
            icon_box["settings"]["description_text"] = icon_updates[title]

    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = (
            "Mail forwarding from Thailand - secure parcel handling at Thai Nexus"
        )
    return section


def customize_hero_section(hero: dict) -> dict:
    bg = hero.get("settings", {}).get("background_image")
    if bg:
        bg["alt"] = "Mail forwarding from Thailand - Thai Nexus international shipping"
    hero_inner = hero["elements"][0]["elements"]
    hero_inner[0]["settings"]["title"] = "Mail Forwarding from Thailand by Destination"
    hero_inner[1]["settings"]["editor"] = (
        "<p><strong>Mail forwarding from Thailand</strong> is simpler when you plan by destination. "
        "This hub collects practical how-to guides for the countries our customers ship to most. "
        "Solve customs, cost, and delivery problems before you send.</p>"
    )
    hero_inner[2]["elements"][0]["settings"]["text"] = "Get Your Thai Mailing Address"
    hero_inner[2]["elements"][0]["settings"]["link"] = {
        "url": "/en/thailand-mail-forwarding-service/",
        "is_external": "",
        "nofollow": "",
        "custom_attributes": "",
    }
    return hero


def apply_seo_image_alts(sections: list[dict], alt: str | None = None) -> None:
    keyword_alt = alt or "Mail forwarding from Thailand with Thai Nexus international shipping"
    image_updated = False

    def walk(node: dict) -> None:
        nonlocal image_updated
        if node.get("widgetType") == "image" and not image_updated:
            node["settings"].setdefault("image", {})["alt"] = keyword_alt
            image_updated = True
        for child in node.get("elements", []) or []:
            walk(child)

    for section in sections:
        walk(section)


HUB_FAQ = [
    (
        "How do I choose the right mail forwarding guide for my country?",
        "Start with your delivery country, not your shipping method. Each guide on this hub "
        "covers customs thresholds, prohibited items, carrier options, and typical transit times "
        "for that destination. If you ship to the United States, use our "
        "<a href=\"/en/mail-forwarding-thailand-to-usa/\">mail forwarding Thailand to USA</a> guide first. "
        "For the United Kingdom, read the post-Brexit VAT section before you consolidate orders. "
        "Australia and Japan guides explain biosecurity and documentation rules that catch first-time "
        "forwarders. Pick one lane, read it fully, then come back for comparison if you ship to "
        "multiple countries from the same Thai Nexus mailbox.",
    ),
    (
        "Do customs rules change depending on where I forward mail from Thailand?",
        "Yes. Import duties, VAT or GST, document requirements, and restricted goods lists "
        "vary by country. A parcel that clears customs in the UK may need different paperwork "
        "for Australia or Japan. Use the destination guide before you buy or consolidate. "
        "Thai export rules are the same from Hua Hin or Bangkok, but the receiving country "
        "decides taxes and clearance. Never assume a product that reached one country will "
        "automatically clear in another without checking that lane's guide.",
    ),
    (
        "Can I use one Thai Nexus address to forward to multiple countries?",
        "Yes. You receive everything at a single Thai mailing address in Hua Hin or Bangkok, "
        "then choose where each shipment goes. Consolidation can lower freight when you combine "
        "several packages into one box, but customs rules still apply at the final destination. "
        "You cannot send one consolidated box to two countries; split shipments before dispatch "
        "if recipients live in different places. Manage forwarding requests in the Thai Nexus app.",
    ),
    (
        "How is this hub different from the main Thailand mail forwarding service page?",
        "The service page explains how Thai Nexus works: mailbox rental, receiving, storage, "
        "and forwarding from our Hua Hin and Bangkok locations. This hub is for country-specific "
        "how-to guidance so you can solve customs, cost, and delivery problems for each lane "
        "before you ship. Start on the service page if you need pricing or signup; use this hub "
        "when you already know your destination country and want lane-specific steps.",
    ),
    (
        "Which destination guide should I read if I shop on Lazada or Shopee?",
        "Pick the guide for the country where you want the parcel delivered. Thai marketplaces "
        "ship domestically to your Thai Nexus address; international rules only apply on the "
        "forwarding leg. Consolidation helps when you order from several Thai sellers. "
        "If sellers ship on different days, ask us to hold parcels until all items arrive, "
        "then forward once to save on international freight.",
    ),
    (
        "Where does Thai Nexus receive mail for forwarding?",
        "At two logistics hubs: Thai Nexus Point Hua Hin (Soi 102) and Thai Nexus Point Bangkok "
        "(Inthamara 35). Both offer mailbox rental, receiving, consolidation, and international "
        "dispatch. See our locations page for addresses, hours, and phone numbers. Express air "
        "freight typically departs from Bangkok; you may drop off or have parcels collected in "
        "either city depending on your plan.",
    ),
    (
        "Are new destination guides being added?",
        "Yes. We prioritize countries where Thai Nexus customers ship most often, including "
        "the United States, United Kingdom, Australia, and Japan. Each guide is updated when "
        "carrier rules or customs thresholds change. Bookmark this hub and check back when "
        "you add a new delivery country to your forwarding plan.",
    ),
]


def _faq_json_ld() -> str:
    entities = []
    for question, answer in HUB_FAQ:
        entities.append(
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
        )
    payload = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }
    return (
        '<script type="application/ld+json">\r\n'
        + json.dumps(payload, indent=2)
        + "\r\n</script>\r\n"
    )


def customize_faq_section(section: dict) -> dict:
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = (
            "Frequently Asked Questions - Mail Forwarding by Destination"
        )

    html_widgets = find_widgets(section, "html")
    if html_widgets:
        html_widgets[0]["settings"]["html"] = _faq_json_ld()

    accordions = find_widgets(section, "nested-accordion")
    if not accordions:
        return section

    accordion = accordions[0]
    items = []
    for question, _answer in HUB_FAQ:
        items.append({"item_title": f" {question}", "_id": new_id()})
    accordion["settings"]["items"] = items

    panels = accordion.get("elements", [])
    for panel, (_question, answer) in zip(panels, HUB_FAQ):
        editors = find_widgets(panel, "text-editor")
        if editors:
            editors[0]["settings"]["editor"] = (
                f'<p><span style="font-weight: 400;">{answer}</span></p>'
            )

    return section


HUB_URL = "/en/mail-forwarding-from-thailand/"
USA_GUIDE_SLUG = "mail-forwarding-thailand-to-usa"
UK_GUIDE_SLUG = "mail-forwarding-thailand-to-uk"
HH = LOCATIONS_DATA["logistics_locations"][0]
BKK = LOCATIONS_DATA["logistics_locations"][1]


def expand_accordion_panels(accordion: dict, target_count: int) -> None:
    """Clone accordion panels so item count matches FAQ entries (MAIL 30703 has 7; USA FAQ has 17)."""
    panels = list(accordion.get("elements", []))
    if not panels:
        return
    template = panels[0]
    while len(panels) < target_count:
        panels.append(deep_clone(template))
    accordion["elements"] = panels[:target_count]


UK_FAQ_ITEMS: list[tuple[str, str]] = [
    (
        "How does mail forwarding from Thailand to the UK work?",
        (
            "Rent a Thai Nexus mailbox in Hua Hin or Bangkok and receive a real Thai street address. "
            "Shop Thai sellers or marketplaces that ship domestically only, then forward to your UK "
            "address with Thai Nexus Express. We handle packing, export paperwork, and tracked delivery "
            "to Royal Mail or courier partners for final mile delivery in the United Kingdom."
        ),
    ),
    (
        "Do I pay VAT on parcels forwarded from Thailand to the UK?",
        (
            "Most commercial parcels sent from Thailand to the UK are subject to UK import VAT. "
            "Since Brexit, goods entering Great Britain follow HMRC rules rather than EU free movement. "
            "Declared value, product type, and whether duties apply all affect the total landed cost. "
            "Thai Nexus Express can quote DDP service so VAT and duties are included upfront when available."
        ),
    ),
    (
        "What changed for UK imports after Brexit?",
        (
            "The UK no longer applies EU customs union rules to goods arriving from Thailand. Parcels "
            "clear through HMRC with commercial invoices or customs declarations as required. Low-value "
            "gift rules and VAT treatment differ from pre-2021 EU imports. Read this guide before you "
            "consolidate multiple Thai orders into one UK-bound shipment."
        ),
    ),
    (
        "Can I use Thai Nexus to shop Lazada Thailand and Shopee Thailand for UK delivery?",
        (
            "Yes. Use your Thai Nexus mailing address at checkout on Lazada Thailand, Shopee Thailand, "
            "or any Thai store that ships domestically. When all packages arrive in Hua Hin or Bangkok, "
            "request consolidation and forward a single shipment to your UK home or business address."
        ),
    ),
    (
        "How long does mail forwarding from Thailand to the UK take?",
        (
            f"{LOC_COPY['express_departure']} "
            "Express air to the United Kingdom typically takes 5-8 business days after dispatch. "
            "Economy and sea options cost less for heavy shipments but take longer. Peak seasons and "
            "UK public holidays can add buffer time you should plan for."
        ),
    ),
    (
        "Royal Mail or courier for final delivery in the UK?",
        (
            "After your parcel clears UK customs, final delivery may be through Royal Mail, Parcelforce, "
            "or a courier partner depending on the service level and postcode. Thai Nexus Express uses "
            "tracked lanes end to end so you can follow the shipment from Thailand to your UK door."
        ),
    ),
    (
        "What items are restricted when forwarding mail to the UK?",
        (
            "HMRC and UK border rules restrict or ban certain goods including some foods, plant products, "
            "medicines, weapons, and counterfeit items. Cosmetics, supplements, and snacks often need extra "
            "checks. Contact Thai Nexus before you buy if you are unsure whether your items can enter the UK."
        ),
    ),
    (
        "Can Thai Nexus consolidate multiple Thai orders for one UK shipment?",
        (
            "Yes. We hold packages at your mailbox in Hua Hin or Bangkok, repack them into one carton, "
            "and send a single international shipment to the UK. Consolidation lowers per-parcel handling "
            "and air freight. UK import VAT still applies to the combined declared value."
        ),
    ),
    (
        "What is proxy shopping for UK customers?",
        (
            "Proxy shopping means Thai Nexus buys items for you when a Thai seller will not accept your "
            "foreign payment card or ship outside Thailand. Share the product link; we purchase, receive "
            "at your mailbox, and forward to your UK address through Thai Nexus Express."
        ),
    ),
    (
        "DDP vs DAP for mail forwarding to the UK",
        (
            "With DDP (Delivered Duty Paid), Thai Nexus can include UK VAT and import charges in your "
            "quote so the recipient pays nothing extra on delivery. With DAP (Delivered at Place), the "
            "recipient may pay VAT and customs fees when the parcel arrives. DDP suits the UK lane when "
            "you want predictable landed cost."
        ),
    ),
    (
        "Do gifts from Thailand to the UK need a commercial invoice?",
        (
            "Even personal gifts usually need accurate customs declarations showing contents and value. "
            "HMRC uses declared value to assess VAT. Mislabeling a commercial order as a gift can cause "
            "delays or penalties. Thai Nexus prepares honest paperwork before your parcel leaves Thailand."
        ),
    ),
    (
        "Can I forward bank letters and documents to the UK?",
        (
            "Yes. Bank correspondence, visa paperwork, and contracts often need tracked express service "
            "with the correct UK recipient name and postcode. Document-only shipments may qualify for "
            "faster handling than mixed retail parcels. Tell us the contents when you request forwarding."
        ),
    ),
    (
        "How should I declare value for UK customs?",
        (
            "Declare the price you paid for goods, including domestic Thai shipping where relevant. "
            "Under-declaring to reduce VAT creates HMRC risk including holds, fees, or return to sender. "
            "Our team in Hua Hin and Bangkok reviews common UK lane mistakes before dispatch."
        ),
    ),
    (
        "Which Thai Nexus location should I use for UK forwarding?",
        (
            f"Use either Thai Nexus Point Hua Hin or Bangkok. Both receive mail and parcels for "
            "international forwarding. Express freight to the UK typically departs from Bangkok. "
            f"See our branch locations page for hours and phone numbers."
        ),
    ),
    (
        "Is mail forwarding Thailand to UK different from shipping a single parcel?",
        (
            "Mail forwarding includes an ongoing Thai mailing address, storage, optional consolidation, "
            "and repeat shipments from the same mailbox. One-off courier shipping suits a single parcel "
            "without a rental address. Most UK customers who shop Thai marketplaces regularly choose "
            "mailbox rental plus forwarding."
        ),
    ),
]

# Media IDs already committed on published pages - new guides must not reuse them.
PAGE_IMAGE_REGISTRY: dict[str, set[int]] = {
    "hub": {35163, 10858, 35168, 35172, 6073},
    "usa": {35533, 33998, 35237, 35240, 35241, 34033},
    "uk": {5868, 3322},
}

UK_PHOTO_SPLIT_IMAGE = {
    "url": "https://thainexus.co.th/wp-content/uploads/2025/05/IMG_3580-2-Edit-01.jpg",
    "id": 3322,
    "alt": "Thai Nexus team preparing a UK-bound parcel in Hua Hin",
}

CLONED_TEMPLATE_SECTIONS = frozenset(
    {
        "banner",
        "shipping_hero",
        "mail_hero",
        "shipping_intro",
        "mail_overview",
        "locations",
        "shipping_services",
        "mail_how_it_works",
        "mail_planning",
        "express",
        "mail_why",
        "ddp",
        "shipping_cta",
        "partner_cta",
        "home_stats_hero",
        "home_trust_band",
        "shipping_photo_split",
        "home_numbered_how",
        "home_advantage",
        "home_guides_close",
    }
)

GUIDE_CONFIGS: dict[str, dict] = {
    "usa": {
        "slug": USA_GUIDE_SLUG,
        "wp_title": "Mail Forwarding from Thailand to the USA",
        "banner_title": "United States Guide: See All Mail Forwarding Destinations",
        "hero_title": "Mail Forwarding from Thailand to the USA",
        "hero_alt": "Mail forwarding from Thailand to the USA with Thai Nexus Express",
        "keyword_phrase": "mail forwarding Thailand to USA",
        "lane_note": "Thailand's busiest export lane",
        "bound_label": "USA-Bound Mail",
        "intro_title": "Mail Forwarding Thailand to USA: What You Need to Know",
        "intro_body": (
            "lets you buy from Thai marketplaces and sellers that ship domestically only. You receive "
            "everything at a Thai Nexus mailbox in {two_locations}, then forward to your American "
            "address with Thai Nexus Express. This guide covers US customs, prohibited items, carrier "
            "options, consolidation, and typical 3-7 day express delivery."
        ),
        "intro_extra": (
            'or read our <a href="/en/how-to-buy-from-thailand-and-ship-to-the-usa/">long-form USA '
            "shopping guide</a>."
        ),
        "locations_intro": (
            "Mail forwarding Thailand to USA starts with a real Thai street address. Thai Nexus "
            "receives your parcels at {two_locations} before express dispatch to the United States. "
            "Express international freight departs from Bangkok; Hua Hin is our flagship logistics "
            "hub for coastal customers and expats."
        ),
        "locations_audience": (
            "<p>Ideal for <strong>Americans and expats shopping Thai marketplaces</strong>, "
            "<strong>families sending gifts home</strong>, and <strong>businesses sourcing samples "
            "from Thai suppliers</strong> before a USA-bound shipment.</p>"
        ),
        "services_title": "Mail Forwarding Services on the USA Lane",
        "services_intro": (
            "Mail forwarding Thailand to USA needs a Thai address, careful US customs paperwork, "
            "and the right express lane. These are the core Thai Nexus services on the United States corridor."
        ),
        "service_blocks": [
            (
                "Thai Mailbox Address",
                "Rent a private mailbox at Thai Nexus Point Hua Hin or Bangkok. You get a real Thai street "
                "address for Lazada Thailand, Shopee Thailand, bank letters, and supplier samples before "
                "anything is forwarded to the United States.",
            ),
            (
                "Receive Domestic Thai Deliveries",
                "Sellers ship to your Thai Nexus address in Hua Hin or Bangkok. We photograph arrivals, "
                "store parcels securely, and notify you in the app so you can consolidate or forward on "
                "your schedule.",
            ),
            (
                "Consolidation to the USA",
                "Ordering from several Thai sellers? We repack multiple domestic deliveries into one "
                "USA-bound shipment to cut handling and air freight. Declared value and product type still "
                "follow US customs rules.",
            ),
            (
                "Packing for US-Bound Air Freight",
                "We pack for express air with strong cartons, void fill, and customs-ready labels. "
                "Fragile snacks, skincare, documents, and OEM samples each get protection matched to the lane.",
            ),
            (
                "Proxy Shopping",
                "When a Thai store will not take your foreign card or ship outside Thailand, share the "
                "product link. Thai Nexus buys on your behalf, receives at your mailbox, and forwards to "
                "your American address.",
            ),
            (
                "Thai Nexus Express to the United States",
                "Express air from Bangkok or Hua Hin typically reaches the United States in 3-7 business "
                "days. Duties, tariffs, and taxes can be quoted upfront so recipients avoid surprise fees.",
            ),
        ],
        "express_title": "Thai Nexus Express Delivery to the United States",
        "express_intro": (
            "We work with vetted couriers on the USA lane so you can compare speed, tracking, "
            "and all-inclusive pricing before dispatch from Bangkok or Hua Hin."
        ),
        "express_tiers": [
            (
                "Thai Nexus Express Flex",
                "Affordable express air when delivery speed matters but you can accept a few extra days. "
                "Suitable for general goods, gifts, and consolidated e-commerce orders to the USA.",
            ),
            (
                "Thai Nexus Express Prime",
                "Faster door-to-door express for time-sensitive parcels. Best when you need reliable "
                "tracking and predictable handoff to US couriers or postal partners.",
            ),
            (
                "Thai Nexus Express Priority (US and Canada)",
                "The fastest lane for mail forwarding Thailand to USA. Use this when documents, "
                "high-value items, or marketplace orders must reach America in the shortest window.",
            ),
        ],
        "express_image_alt": "Thai Nexus Express delivery options for mail forwarding Thailand to USA",
        "ddp_title": "DDP vs DAP for Mail Forwarding to the USA",
        "ddp_intro": (
            "When forwarding mail from Thailand to the USA, you choose who pays import duties and customs fees. "
            "Thai Nexus will recommend the right option for your parcel type and US delivery address."
        ),
        "ddp_columns": [
            (
                "<p><b>Thai Nexus Express can prepay US import duties, tariffs, and taxes on eligible lanes.</b></p>"
                "<p><b>Your American recipient signs for the parcel without a surprise CBP bill.</b></p>"
                "<p><b>Best for marketplace orders, gifts, and repeat forwarding customers who want one all-in quote.</b></p>"
            ),
            (
                "<p><b>The parcel ships under DAP when you want the lowest upfront freight cost.</b></p>"
                "<p><b>USPS or the courier may collect duties from the recipient after customs review.</b></p>"
                "<p><b>Suits low-value documents and personal mail when the recipient can pay on arrival.</b></p>"
            ),
        ],
        "cta_title": "Ready to Forward Mail from Thailand to the USA?",
        "faq_heading": "Frequently Asked Questions: Mail Forwarding Thailand to USA",
        "faq_source": "usa_post",
        "seo_title": "Mail Forwarding Thailand to USA | Thai Nexus Guide",
        "seo_description": (
            "Mail forwarding Thailand to USA: customs, USPS and courier handoff, consolidation, "
            "and 3-7 day express delivery from Hua Hin and Bangkok. Start with Thai Nexus."
        ),
        "focus_keyword": "mail forwarding Thailand to USA",
        "image_alt": "Mail forwarding Thailand to USA with Thai Nexus international shipping",
        "featured_media": 34033,
        "json_out": "mail-forwarding-usa-guide-elementor.json",
        "blueprint": [
            "banner",
            "shipping_hero",
            "shipping_intro",
            "locations",
            "shipping_services",
            "express",
            "ddp",
            "shipping_cta",
            "faq",
        ],
        "hero_lead": (
            "<p><span style=\"font-weight: 400;\"><strong>Mail forwarding Thailand to USA</strong> "
            "connects Thai sellers to American doorsteps. Rent a real street address in Hua Hin or Bangkok, "
            "buy from stores that refuse international checkout, and forward with CBP-ready paperwork on "
            f"Thai Nexus Express. <a href=\"{HUB_URL}\">See other destination guides</a>.</span></p>"
        ),
        "intro_secondary": (
            "<p><b>US customers use Thai Nexus for Lazada hauls, skincare restocks, OEM samples, and "
            "bank letters that must reach a US ZIP code. We photograph every arrival, consolidate multi-seller "
            "carts, and quote duties upfront on DDP lanes. For a longer shopping walkthrough, "
            '<a href="/en/how-to-buy-from-thailand-and-ship-to-the-usa/">read our USA buying guide</a> '
            'or check <a href="/en/mailbox-pricing/">mailbox pricing</a>.</b></p>'
        ),
        "location_features": [
            (
                "Shop US-Only Checkout with a Thai Address",
                "Lazada Thailand, Shopee Thailand, and local OEMs ship domestically only. Your Thai Nexus "
                "mailbox in Hua Hin or Bangkok becomes the delivery point before anything crosses to America.",
            ),
            (
                "Consolidate Before CBP Clearance",
                "Multiple Thai sellers can send to one address. We repack into a single USA-bound carton so "
                "you pay one air freight charge and one customs declaration.",
            ),
            (
                "Photo Proof Before US Dispatch",
                "Every parcel is photographed on arrival. You approve contents before we seal the box for "
                "express air to your US home or business address.",
            ),
            (
                "Hold Mail Between US Shipments",
                "Not ready to forward yet? Storage at Hua Hin or Bangkok lets you batch orders and forward "
                "when your US recipient is available to sign.",
            ),
        ],
    },
    "uk": {
        "slug": UK_GUIDE_SLUG,
        "wp_title": "Mail Forwarding from Thailand to the United Kingdom",
        "hero_title": "Mail Forwarding from Thailand to the United Kingdom",
        "keyword_phrase": "mail forwarding Thailand to UK",
        "image_alt": "Mail forwarding Thailand to UK with Thai Nexus international shipping",
        "featured_media": 5868,
        "json_out": "mail-forwarding-uk-guide-elementor.json",
        "design_policy": "original_only",
        "custom_builder": "uk_original",
        "hub_url": HUB_URL,
        "locations_url": LOCATIONS_PAGE_URL,
        "blueprint": [
            "uk_service_hero",
            "uk_image_text_split",
            "uk_planning_grid",
            "uk_step_flow",
            "uk_ddp_band",
            "uk_branch_strip",
            "uk_faq",
            "uk_service_cta",
        ],
        "hero_lead": (
            "<p><span style=\"font-weight: 400;\">British expats and UK shoppers keep a real Thai street "
            "address, buy from domestic-only sellers, and forward to England, Scotland, Wales, or Northern "
            "Ireland with HMRC-ready declarations and optional DDP pricing.</span></p>"
        ),
        "split_heading": "Post-Brexit UK Imports: What Changes When You Forward from Thailand",
        "split_body": (
            "Parcels from Thailand no longer enter the UK under EU customs union rules. HMRC expects accurate "
            "contents, declared value, and recipient details before your box leaves Hua Hin or Bangkok."
        ),
        "split_body_secondary": (
            "<p><b>Thai Nexus prepares export paperwork and flags restricted goods that UK Border Force often "
            f'stops. <a href="/en/mailbox-pricing/">See mailbox plans</a> or '
            f'<a href="{LOCATIONS_PAGE_URL}">branch hours</a>.</b></p>'
        ),
        "planning_heading": "Brexit Planning: Four UK Forwarding Checkpoints",
        "planning_intro": (
            "Review these HMRC and delivery rules before you consolidate a multi-seller cart bound for Britain."
        ),
        "planning_cards": [
            {
                "title": "HMRC Import VAT After Brexit",
                "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/file-shield.svg", "id": 30951},
                "body": (
                    "Most commercial parcels from Thailand to Great Britain attract UK import VAT. Gift relief "
                    "is limited and declared value is checked against marketplace receipts. DDP quotes can include "
                    "VAT so your recipient pays nothing extra at the door."
                ),
            },
            {
                "title": "Royal Mail and Courier Last Mile",
                "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/box-open.svg", "id": 31518},
                "body": (
                    "After customs release, UK delivery may continue via Royal Mail, Parcelforce, or a courier "
                    "partner. Accurate UK postcodes and mobile numbers reduce failed attempts."
                ),
            },
            {
                "title": "Commercial Invoices and Contents",
                "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/weight-hanging.svg", "id": 31505},
                "body": (
                    "Marketplace orders need honest commercial descriptions - not a generic gift label when the "
                    "box contains retail goods."
                ),
            },
            {
                "title": "UK Border Restricted Goods",
                "icon": {"url": "https://thainexus.co.th/wp-content/uploads/2025/08/timer.svg", "id": 31510},
                "body": (
                    "Certain foods, plant products, medicines, and counterfeit goods are restricted at the UK "
                    "border. Thai snacks, herbal products, and cosmetics should be checked before purchase."
                ),
            },
        ],
        "timeline_heading": "How Thailand-to-UK Mail Forwarding Works",
        "timeline_intro": (
            "Five steps from Thai checkout to UK doorstep - the same clear flow Thai Nexus uses on service pages."
        ),
        "timeline_steps": [
            (
                "Open a UK Forwarding Mailbox",
                "Choose a Thai Nexus plan and receive a street address in Hua Hin or Bangkok for domestic checkout.",
            ),
            (
                "Shop Thai Sellers and Marketplaces",
                "We receive, photograph, and store each parcel until you request consolidation.",
            ),
            (
                "Declare Contents for HMRC",
                "Customs paperwork uses honest value and product descriptions - UK import VAT follows declared contents.",
            ),
            (
                "Dispatch on a UK Express Lane",
                "Express air leaves Bangkok or Hua Hin with tracking. DDP is available when you want VAT in the quote.",
            ),
            (
                "Royal Mail or Courier Finish",
                "After UK customs release, delivery continues to your postcode via Royal Mail, Parcelforce, or courier.",
            ),
        ],
        "ddp_heading": "DDP vs DAP on the Thailand-to-UK Lane",
        "ddp_intro": (
            "British recipients notice the difference at the doorstep. Choose landed-cost clarity before dispatch."
        ),
        "ddp_bullets": [
            "HMRC import VAT can be settled before the parcel leaves Thailand.",
            "Ideal when you send gifts to family who should not pay at the door.",
            "Common for consolidated carts with a known declared value.",
        ],
        "dap_bullets": [
            "UK VAT and any duties are paid by the recipient on delivery.",
            "Royal Mail or the courier may hold the parcel until payment clears.",
            "Can work for low-value personal mail when a customs charge is expected.",
        ],
        "branch_heading": "Where Your UK-Bound Mail Is Received in Thailand",
        "branch_intro": (
            "Two Thai Nexus Point branches - Hua Hin flagship and Bangkok logistics hub. Both are valid "
            "receiving addresses for Thailand-to-UK forwarding."
        ),
        "closing_title": "Ready to Forward from Thailand to the United Kingdom?",
        "closing_body": (
            "<p>Start with a Thai Nexus mailbox, forward when your cart is ready, and track every shipment "
            f'to your UK address. <a href="{HUB_URL}">Browse other destination guides</a>.</p>'
        ),
        "faq_heading": "Frequently Asked Questions: Mail Forwarding Thailand to UK",
        "faq_source": "inline",
        "faq_items": UK_FAQ_ITEMS,
        "seo_title": "Mail Forwarding Thailand to UK | Thai Nexus Guide",
        "seo_description": (
            "Mail forwarding Thailand to UK: HMRC and VAT after Brexit, Royal Mail handoff, consolidation, "
            "and 5-8 day express delivery from Hua Hin and Bangkok. Start with Thai Nexus."
        ),
        "focus_keyword": "mail forwarding Thailand to UK",
    },
}


def customize_country_shipping_hero(section: dict, cfg: dict) -> dict:
    """International shipping hero (427) - not the mail-forwarding service hero used on the hub."""
    remove_widgets(section, "shortcode")
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["hero_title"]
    if editors:
        editors[0]["settings"]["editor"] = cfg["hero_lead"]
    bg = section.get("settings", {}).get("background_image")
    if bg:
        bg["alt"] = cfg["hero_alt"]
    buttons = find_widgets(section, "button")
    button_links = [
        ("/en/mailbox-pricing/", "Get Your Thai Mailing Address"),
        (HUB_URL, "All Destination Guides"),
        ("/en/shipping-calculator/", "Get a Shipping Quote"),
    ]
    for button, (url, label) in zip(buttons, button_links):
        button["settings"]["text"] = label
        button["settings"]["link"] = {
            "url": url,
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_country_mail_hero(section: dict, cfg: dict) -> dict:
    """Mail forwarding service hero (30703) - distinct from shipping-page hero."""
    bg = section.get("settings", {}).get("background_image")
    if bg:
        bg["alt"] = cfg["hero_alt"]
    hero_inner = section["elements"][0]["elements"]
    hero_inner[0]["settings"]["title"] = cfg["hero_title"]
    hero_inner[1]["settings"]["editor"] = cfg["hero_lead"]
    hero_inner[2]["elements"][0]["settings"]["text"] = "Rent a Thai Mailbox"
    hero_inner[2]["elements"][0]["settings"]["link"] = {
        "url": "/en/mailbox-pricing/",
        "is_external": "",
        "nofollow": "",
        "custom_attributes": "",
    }
    if len(hero_inner[2]["elements"]) > 1:
        hero_inner[2]["elements"][1]["settings"]["text"] = "All Destination Guides"
        hero_inner[2]["elements"][1]["settings"]["link"] = {
            "url": HUB_URL,
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_country_shipping_intro(section: dict, cfg: dict) -> dict:
    """Image + text split from international shipping (427 section 1)."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    buttons = find_widgets(section, "button")
    two = LOC_COPY["two_locations_short"]
    if headings:
        headings[0]["settings"]["title"] = cfg["intro_title"]
    if editors:
        editors[0]["settings"]["editor"] = (
            f"<p><span style=\"font-weight: 400;\"><strong>{cfg['keyword_phrase']}</strong> "
            f"{cfg['intro_body'].format(two_locations=two) if '{two_locations}' in cfg['intro_body'] else cfg['intro_body']}"
            f"</span></p>"
        )
        if len(editors) > 1:
            editors[1]["settings"]["editor"] = cfg["intro_secondary"]
    if buttons:
        buttons[0]["settings"]["text"] = "Rent a Thai Mailbox"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
        if len(buttons) > 1:
            buttons[1]["settings"]["text"] = "Contact Our Team"
            buttons[1]["settings"]["link"] = {
                "url": "https://wa.me/message/222T4QU4U3ICF1",
                "is_external": "",
                "nofollow": "",
                "custom_attributes": "",
            }
    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = cfg["image_alt"]
    return section


def customize_country_mail_overview(section: dict, cfg: dict) -> dict:
    """Image + text overview from mail forwarding page (30703 section 1)."""
    text_col = section["elements"][0]
    headings = find_widgets(text_col, "heading")
    editors = find_widgets(text_col, "text-editor")
    lists = find_widgets(text_col, "icon-list")
    buttons = find_widgets(text_col, "button")

    if headings:
        headings[0]["settings"]["title"] = cfg["intro_title"]
    if editors:
        editors[0]["settings"]["editor"] = (
            f"<p><span style=\"font-weight: 400;\">{cfg['intro_body']}</span></p>"
        )
        if len(editors) > 1:
            editors[1]["settings"]["editor"] = cfg["intro_secondary"]
    if lists and cfg.get("overview_icon_list"):
        set_icon_list(lists[0], cfg["overview_icon_list"])
    if buttons:
        buttons[0]["settings"]["text"] = "View Mailbox Pricing"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = cfg["image_alt"]
    return section


def customize_country_mail_how_it_works(section: dict, cfg: dict) -> dict:
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = cfg.get(
            "how_title", f"How {cfg['keyword_phrase'].title()} Works"
        )

    grid = section["elements"][1]["elements"][0]
    ensure_grid_columns(grid, columns=4, rows=1)
    step_cards = grid["elements"]
    for card, (title, body) in zip(step_cards, cfg["how_steps"]):
        step_headings = find_widgets(card, "heading")
        step_editors = find_widgets(card, "text-editor")
        if step_headings:
            step_headings[0]["settings"]["title"] = title
        if step_editors:
            step_editors[0]["settings"]["editor"] = (
                f'<p><span style="font-weight: 400;">{body}</span></p>'
            )

    footer_editors = find_widgets(section["elements"][2], "text-editor")
    if footer_editors and cfg.get("how_footer"):
        footer_editors[0]["settings"]["editor"] = cfg["how_footer"]

    buttons = find_widgets(section["elements"][2], "button")
    if buttons:
        buttons[0]["settings"]["text"] = "Get Your Thai Mailing Address"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_country_mail_planning(section: dict, cfg: dict) -> dict:
    header = section["elements"][0]
    headings = find_widgets(header, "heading")
    editors = find_widgets(header, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg.get(
            "planning_title", f"Plan {cfg['keyword_phrase'].title()} Before You Ship"
        )
    if editors:
        editors[0]["settings"]["editor"] = f"<p>{cfg['planning_intro']}</p>"

    cards_data = cfg["planning_cards"]
    grid_wrap = section["elements"][1]["elements"][0]
    ensure_grid_columns(grid_wrap, columns=4, rows=1)
    cards = grid_wrap["elements"][: len(cards_data)]
    grid_wrap["elements"] = cards
    for card, data in zip(cards, cards_data):
        customize_planning_card(card, data)

    footer_editors = find_widgets(section["elements"][1], "text-editor")
    if footer_editors and cfg.get("planning_footer"):
        footer_editors[-1]["settings"]["editor"] = cfg["planning_footer"]
    return section


def customize_country_why(section: dict, cfg: dict) -> dict:
    section = customize_why_section(section)
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = cfg["why_heading"]
    for icon_box in find_widgets(section, "icon-box"):
        title = icon_box["settings"].get("title_text", "")
        if title in cfg.get("why_icons", {}):
            icon_box["settings"]["description_text"] = cfg["why_icons"][title]
    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = cfg["image_alt"]
    return section


def customize_country_partner_cta(section: dict, cfg: dict) -> dict:
    section = customize_partner_cta(section)
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["partner_cta_title"]
    if editors:
        editors[0]["settings"]["editor"] = cfg["partner_cta_body"]
    return section


def customize_country_locations(section: dict, cfg: dict) -> dict:
    """Home location cards (81 section 5) - not used on the hub index page."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    icon_boxes = find_widgets(section, "icon-box")
    buttons = find_widgets(section, "button")
    two = LOC_COPY["two_locations_short"]

    if headings:
        headings[0]["settings"]["title"] = (
            f"Where Your <b>{cfg['bound_label']}</b> Is Received in Thailand"
        )
        if len(headings) > 1:
            headings[1]["settings"]["title"] = "Two Thai Nexus Point Locations"
    if editors:
        editors[0]["settings"]["editor"] = (
            f"<p>{cfg['locations_intro'].format(two_locations=two)}</p>"
        )
    if len(editors) > 1:
        editors[1]["settings"]["editor"] = cfg["locations_audience"]
    if len(icon_boxes) >= 2:
        icon_boxes[0]["settings"]["title_text"] = HH["short_name"]
        icon_boxes[1]["settings"]["title_text"] = BKK["short_name"]

    feature_boxes = [
        ib
        for ib in icon_boxes
        if ib["settings"].get("title_text") not in (HH["short_name"], BKK["short_name"])
    ]
    for box, (title, body) in zip(feature_boxes, cfg.get("location_features", [])):
        box["settings"]["title_text"] = title
        box["settings"]["description_text"] = body

    loc_editors = [
        e
        for e in editors
        if "Soi Mooban" in e["settings"].get("editor", "")
        or "Inthamara" in e["settings"].get("editor", "")
    ]
    if len(loc_editors) >= 2:
        loc_editors[0]["settings"]["editor"] = (
            f"<p>{HH['address']['line1']}</p><p>{HH['address']['line2']}</p>"
        )
        loc_editors[1]["settings"]["editor"] = (
            f"<p>{BKK['address']['line1']}</p><p>{BKK['address']['line2']}</p>"
        )
    for editor in editors:
        if "Two strategically placed" in editor["settings"].get("editor", ""):
            editor["settings"]["editor"] = (
                f"<p>Two logistics hubs in {two} - "
                f"<a href=\"{LOCATIONS_PAGE_URL}\">view branch hours and phone numbers</a>.</p>"
            )
    if buttons:
        buttons[0]["settings"]["text"] = "View Branch Details"
        buttons[0]["settings"]["link"] = {
            "url": LOCATIONS_PAGE_URL,
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_country_services(section: dict, cfg: dict) -> dict:
    """Shipping services icon grid (427 section 2) - not the hub circle-step band."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["services_title"]
    if editors:
        editors[0]["settings"]["editor"] = f"<p><b>{cfg['services_intro']}</b></p>"
    service_pairs = cfg["service_blocks"]
    service_headings = headings[1 : 1 + len(service_pairs)]
    service_editors = editors[1 : 1 + len(service_pairs)]
    for (title, body), heading, editor in zip(service_pairs, service_headings, service_editors):
        heading["settings"]["title"] = title
        editor["settings"]["editor"] = f"<p><b>{body}</b></p>"
    buttons = find_widgets(section, "button")
    if buttons:
        buttons[0]["settings"]["text"] = "Rent a Thai Mailbox"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_country_express_options(section: dict, cfg: dict) -> dict:
    """Express tier cards from international shipping (427 section 3)."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    tiers = cfg["express_tiers"]
    if headings:
        headings[0]["settings"]["title"] = cfg["express_title"]
    if editors:
        editors[0]["settings"]["editor"] = f"<p><b>{cfg['express_intro']}</b></p>"
    tier_headings = headings[1 : 1 + len(tiers)]
    tier_editors = editors[1 : 1 + len(tiers)]
    for (title, body), heading, editor in zip(tiers, tier_headings, tier_editors):
        heading["settings"]["title"] = title
        editor["settings"]["editor"] = f"<p><b>{body}</b></p>"
    images = find_widgets(section, "image")
    if images:
        images[0]["settings"].setdefault("image", {})["alt"] = cfg["express_image_alt"]
    return section


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text).replace("\u2019", "'").strip()


def load_usa_faq() -> list[tuple[str, str]]:
    """FAQ pairs from optimized USA post export (33944), with proxy-shopping answer filled in."""
    export = json.loads((TN / "exports/export-usa-33944.json").read_text())
    accordion = find_widgets(export[2], "nested-accordion")[0]
    items = accordion["settings"]["items"]
    panels = accordion["elements"]
    proxy_answer = (
        "Proxy shopping means Thai Nexus buys items for you when a Thai seller will not accept your "
        "foreign payment card or ship outside Thailand. Share the product link or details; we purchase, "
        "receive at your mailbox in Hua Hin or Bangkok, and forward to the USA through Thai Nexus Express."
    )
    faq: list[tuple[str, str]] = []
    for item, panel in zip(items, panels):
        question = item["item_title"].strip()
        editors = find_widgets(panel, "text-editor")
        if editors:
            answer = _strip_html(editors[0]["settings"]["editor"])
        elif "proxy shopping" in question.lower():
            answer = proxy_answer
        else:
            continue
        answer = answer.replace("\u2013", "-").replace("\u2014", "-")
        faq.append((question, answer))
    return faq


def customize_country_faq_section(
    section: dict, faq_items: list[tuple[str, str]], heading: str
) -> dict:
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = heading

    entities = []
    for question, answer in faq_items:
        entities.append(
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
        )
    payload = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }
    html_widgets = find_widgets(section, "html")
    if html_widgets:
        html_widgets[0]["settings"]["html"] = (
            '<script type="application/ld+json">\r\n'
            + json.dumps(payload, indent=2)
            + "\r\n</script>\r\n"
        )

    accordions = find_widgets(section, "nested-accordion")
    if not accordions:
        return section

    accordion = accordions[0]
    accordion["settings"]["items"] = [
        {"item_title": f" {question}", "_id": new_id()} for question, _ in faq_items
    ]
    expand_accordion_panels(accordion, len(faq_items))
    panels = accordion.get("elements", [])
    for panel, (question, answer) in zip(panels, faq_items):
        editors = find_widgets(panel, "text-editor")
        if editors:
            editors[0]["settings"]["editor"] = (
                f'<p><span style="font-weight: 400;">{answer}</span></p>'
            )
    return section


def get_guide_faq_items(cfg: dict) -> list[tuple[str, str]]:
    if cfg["faq_source"] == "usa_post":
        return load_usa_faq()
    return cfg["faq_items"]


def customize_country_ddp(section: dict, cfg: dict) -> dict:
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["ddp_title"]
        if len(headings) > 1:
            headings[1]["settings"]["title"] = "DDP (Delivered Duty Paid)"
        if len(headings) > 2:
            headings[2]["settings"]["title"] = "DAP (Delivered At Place)"
    if editors:
        editors[0]["settings"]["editor"] = f"<p><b>{cfg['ddp_intro']}</b></p>"
        for editor, body in zip(editors[1:], cfg.get("ddp_columns", [])):
            editor["settings"]["editor"] = body
    return section


def customize_country_shipping_cta(section: dict, cfg: dict) -> dict:
    """Shipping call-to-action widget (427 section 7) - not the mail service partner band."""
    ctas = find_widgets(section, "call-to-action")
    if not ctas:
        return section
    cta = ctas[0]
    cta["settings"]["title"] = cfg["cta_title"]
    cta["settings"]["description"] = (
        f"<p>Rent a mailbox at Thai Nexus Point {LOC_COPY['two_locations_short']}, shop Thai "
        "marketplaces, and forward with Thai Nexus Express when you are ready. Our team handles "
        f"packing, customs paperwork, and tracking.</p><p><b><i class=\"fa fa-map-marker\"></i> "
        f"{HH['address']['line1']}, {HH['address']['line2']}</b></p><p><b><i class=\"fa fa-phone\"></i> "
        f"{HH['phone']}</b></p><p><b><i class=\"fa fa-envelope\"></i> p1@thainexus.co.th</b></p>"
    )
    cta["settings"]["button"] = "Get Your Thai Mailing Address"
    cta["settings"]["link"] = {
        "url": "/en/mailbox-pricing/",
        "is_external": "",
        "nofollow": "",
        "custom_attributes": "",
    }
    return section


def customize_country_guide_banner(banner: dict, cfg: dict) -> dict:
    banner["elements"][0]["settings"]["title"] = cfg["banner_title"]
    banner["elements"][0]["settings"]["link"] = {
        "url": HUB_URL,
        "is_external": "",
        "nofollow": "",
        "custom_attributes": "",
    }
    return banner


SECTION_SOURCE_MAP: dict[str, str] = {
    "banner": "HOME",
    "shipping_hero": "SHIPPING",
    "mail_hero": "MAIL",
    "shipping_intro": "SHIPPING",
    "mail_overview": "MAIL",
    "locations": "HOME",
    "shipping_services": "SHIPPING",
    "mail_how_it_works": "MAIL",
    "mail_planning": "MAIL",
    "express": "SHIPPING",
    "mail_why": "MAIL",
    "ddp": "SHIPPING",
    "shipping_cta": "SHIPPING",
    "partner_cta": "MAIL",
    "faq": "SHIPPING",
    "home_stats_hero": "HOME",
    "home_trust_band": "HOME",
    "shipping_photo_split": "SHIPPING",
    "home_numbered_how": "HOME",
    "home_advantage": "HOME",
    "home_guides_close": "HOME",
}


def customize_home_stats_hero(section: dict, cfg: dict) -> dict:
    """Home stats hero (81 section 1) - not used on hub or USA guide."""
    remove_widgets(section, "shortcode")
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["stats_hero_title"]
    if editors:
        editors[0]["settings"]["editor"] = cfg["stats_hero_body"]

    stat_headings = headings[1:4]
    stat_labels = editors[1:4]
    for (number, label), heading, editor in zip(
        cfg["stats_highlights"], stat_headings, stat_labels
    ):
        heading["settings"]["title"] = number
        editor["settings"]["editor"] = f"<p>{label}</p>"

    if len(headings) > 4:
        headings[4]["settings"]["title"] = "UK Lanes in Transit"
    routes = cfg.get("transit_routes", [])
    route_editors = editors[6:9]
    for editor, route in zip(route_editors, routes):
        editor["settings"]["editor"] = f"<p>{route}</p>"

    bg = section.get("settings", {}).get("background_image")
    if bg:
        bg["alt"] = cfg["hero_alt"]
    buttons = find_widgets(section, "button")
    for button in buttons:
        if "mailbox" in button["settings"].get("text", "").lower():
            button["settings"]["link"] = {
                "url": "/en/mailbox-pricing/",
                "is_external": "",
                "nofollow": "",
                "custom_attributes": "",
            }
    return section


def customize_home_trust_band(section: dict, cfg: dict) -> dict:
    """Home testimonial carousel (81 section 2) - UK trust labels only."""
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = cfg["trust_heading"]
    carousels = find_widgets(section, "testimonial-carousel")
    if carousels:
        slides = []
        for label in cfg["trust_slides"]:
            slides.append(
                {
                    "content": f"<p>{label}</p>",
                    "name": "Thai Nexus UK Lane",
                    "title": "Thailand to United Kingdom",
                    "image": {"url": "", "id": "", "size": "", "alt": "", "source": "library"},
                    "_id": new_id(),
                }
            )
        carousels[0]["settings"]["slides"] = slides
    return section


def customize_shipping_photo_split(section: dict, cfg: dict) -> dict:
    """Shipping image/text split (427 section 1) with UK-only photo - not USA IMG_7631."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    buttons = find_widgets(section, "button")
    if headings:
        headings[0]["settings"]["title"] = cfg["split_heading"]
    if editors:
        editors[0]["settings"]["editor"] = (
            f"<p><span style=\"font-weight: 400;\"><strong>{cfg['keyword_phrase']}</strong> "
            f"{cfg['split_body']}</span></p>"
        )
        if len(editors) > 1:
            editors[1]["settings"]["editor"] = cfg["split_body_secondary"]
    if buttons:
        buttons[0]["settings"]["text"] = "Rent a Thai Mailbox"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    images = find_widgets(section, "image")
    if images:
        images[0]["settings"]["image"] = copy.deepcopy(UK_PHOTO_SPLIT_IMAGE)
    return section


def customize_home_numbered_how(section: dict, cfg: dict) -> dict:
    """Home numbered steps (81 section 4) - different from MAIL circle-step layout."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    if headings:
        headings[0]["settings"]["title"] = cfg["numbered_how_title"]
    if editors:
        editors[0]["settings"]["editor"] = f"<p>{cfg['numbered_how_intro']}</p>"

    icon_boxes = find_widgets(section, "icon-box")
    for box, (title, body) in zip(icon_boxes, cfg["numbered_steps"]):
        box["settings"]["title_text"] = title
        box["settings"]["description_text"] = body

    buttons = find_widgets(section, "button")
    if buttons:
        buttons[0]["settings"]["text"] = "Get Your Thai Mailing Address"
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def customize_home_advantage(section: dict, cfg: dict) -> dict:
    """Home purple advantage grid (81 section 6) - UK copy, hide unused icon boxes."""
    headings = find_widgets(section, "heading")
    if headings:
        headings[0]["settings"]["title"] = cfg["advantage_heading"]

    icon_boxes = find_widgets(section, "icon-box")
    advantages = cfg["advantage_icons"]
    for box, (title, body) in zip(icon_boxes, advantages):
        box["settings"]["title_text"] = title
        box["settings"]["description_text"] = body
    for box in icon_boxes[len(advantages) :]:
        box["settings"]["hide_desktop"] = "hidden-desktop"
        box["settings"]["hide_tablet"] = "hidden-tablet"
        box["settings"]["hide_mobile"] = "hidden-mobile"
    return section


def customize_home_guides_close(section: dict, cfg: dict) -> dict:
    """Home guides CTA band (81 section 9) - not the shipping CTA used on USA."""
    headings = find_widgets(section, "heading")
    editors = find_widgets(section, "text-editor")
    buttons = find_widgets(section, "button")
    if headings:
        headings[0]["settings"]["title"] = cfg["guides_close_title"]
    if editors:
        editors[0]["settings"]["editor"] = cfg["guides_close_body"]
    if buttons:
        buttons[0]["settings"]["text"] = cfg["guides_close_button"]
        buttons[0]["settings"]["link"] = {
            "url": "/en/mailbox-pricing/",
            "is_external": "",
            "nofollow": "",
            "custom_attributes": "",
        }
    return section


def build_country_faq_section(cfg: dict) -> dict:
    """FAQ band: shipping-page accordion shell (427) + country-specific Q&A."""
    section = deep_clone(SHIPPING[5])
    shipping_accordion = find_widgets(section, "nested-accordion")[0]
    shipping_style = {
        k: v for k, v in shipping_accordion.get("settings", {}).items() if k != "items"
    }

    faq_items = get_guide_faq_items(cfg)

    if cfg["faq_source"] == "usa_post":
        usa_post = json.loads((TN / "exports/export-usa-33944.json").read_text())
        accordion = deep_clone(find_widgets(usa_post[2], "nested-accordion")[0])
        proxy_answer = (
            "Proxy shopping means Thai Nexus buys items for you when a Thai seller will not accept your "
            "foreign payment card or ship outside Thailand. Share the product link or details; we purchase, "
            "receive at your mailbox in Hua Hin or Bangkok, and forward to the USA through Thai Nexus Express."
        )
        for item, panel in zip(accordion["settings"]["items"], accordion.get("elements", [])):
            if "proxy shopping" not in item.get("item_title", "").lower():
                continue
            editors = find_widgets(panel, "text-editor")
            if editors:
                editors[0]["settings"]["editor"] = (
                    f'<p><span style="font-weight: 400;">{proxy_answer}</span></p>'
                )
            elif not panel.get("elements") and accordion["elements"]:
                template_inner = deep_clone(accordion["elements"][0]["elements"][0])
                panel["elements"] = [template_inner]
                editors = find_widgets(panel, "text-editor")
                if editors:
                    editors[0]["settings"]["editor"] = (
                        f'<p><span style="font-weight: 400;">{proxy_answer}</span></p>'
                    )
        accordion["settings"] = {**shipping_style, "items": accordion["settings"]["items"]}
    else:
        accordion = deep_clone(shipping_accordion)
        accordion["settings"] = {
            **shipping_style,
            "items": [{"item_title": f" {q}", "_id": new_id()} for q, _ in faq_items],
        }
        expand_accordion_panels(accordion, len(faq_items))
        for panel, (_, answer) in zip(accordion.get("elements", []), faq_items):
            editors = find_widgets(panel, "text-editor")
            if editors:
                editors[0]["settings"]["editor"] = (
                    f'<p><span style="font-weight: 400;">{answer}</span></p>'
                )

    accordion["settings"]["default_state"] = "all_collapsed"

    entities = [
        {
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        }
        for q, a in faq_items
    ]
    payload = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }
    html_widgets = find_widgets(section, "html")
    html_widget = html_widgets[0] if html_widgets else deep_clone(find_widgets(MAIL[8], "html")[0])
    html_widget["settings"]["html"] = (
        '<script type="application/ld+json">\r\n'
        + json.dumps(payload, indent=2)
        + "\r\n</script>\r\n"
    )

    heading = deep_clone(find_widgets(MAIL[8], "heading")[0])
    heading["settings"]["title"] = cfg["faq_heading"]
    section["elements"] = [heading, html_widget, accordion]
    return section


def extract_guide_text_blocks(page: list[dict], *, min_len: int = 80) -> list[str]:
    blocks: list[str] = []

    def walk(node: dict | list) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get("elType") == "widget":
            settings = node.get("settings", {})
            for key in (
                "title",
                "editor",
                "description",
                "description_text",
                "item_title",
            ):
                value = settings.get(key)
                if isinstance(value, str):
                    text = re.sub(r"<[^>]+>", " ", value)
                    text = re.sub(r"\s+", " ", text).strip()
                    if len(text) >= min_len:
                        blocks.append(text)
        for child in node.get("elements", []) or []:
            walk(child)

    walk(page)
    return blocks


def normalize_guide_block(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\b(usa|uk|u\.s\.a|united states|united kingdom|american|british)\b", "dest", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_media_ids(page: list[dict]) -> set[int]:
    ids: set[int] = set()

    def add_image_ref(img: dict | None) -> None:
        if not isinstance(img, dict):
            return
        mid = img.get("id")
        if isinstance(mid, int) and mid:
            ids.add(mid)
        elif isinstance(mid, str) and mid.isdigit():
            ids.add(int(mid))

    def walk(node: dict) -> None:
        settings = node.get("settings", {})
        for key in ("image", "background_image", "background_overlay_image"):
            add_image_ref(settings.get(key))
        if node.get("widgetType") == "testimonial-carousel":
            for slide in settings.get("slides", []) or []:
                add_image_ref(slide.get("image"))
        for child in node.get("elements", []) or []:
            walk(child)

    for section in page:
        walk(section)
    return ids


def validate_forbidden_sources(country: str, cfg: dict) -> None:
    forbidden = set(cfg.get("forbidden_sources", []))
    if not forbidden:
        return
    for section_type in cfg.get("blueprint", []):
        source = SECTION_SOURCE_MAP.get(section_type, "")
        if source in forbidden:
            raise ValueError(
                f"{country.upper()} guide uses forbidden section source {source} "
                f"via {section_type}"
            )


def validate_blueprint_isolation(country: str, cfg: dict) -> None:
    blueprint = tuple(cfg.get("blueprint", []))
    if cfg.get("custom_builder"):
        return
    for other, other_cfg in GUIDE_CONFIGS.items():
        if other == country:
            continue
        other_bp = tuple(other_cfg.get("blueprint", []))
        if blueprint == other_bp:
            raise ValueError(f"{country.upper()} blueprint is identical to {other.upper()}")
        overlap = set(blueprint) & set(other_bp)
        allowed_shared = {"faq"}
        extra = overlap - allowed_shared
        if extra:
            raise ValueError(
                f"{country.upper()} shares section types with {other.upper()}: {sorted(extra)}"
            )


def validate_guide_images(country: str, page: list[dict], cfg: dict) -> None:
    used = extract_media_ids(page)
    featured = cfg.get("featured_media")
    if featured:
        used.add(int(featured))
    for page_name, reserved in PAGE_IMAGE_REGISTRY.items():
        if page_name == country:
            continue
        overlap = used & reserved
        if overlap:
            raise ValueError(
                f"{country.upper()} guide reuses media IDs from {page_name}: {sorted(overlap)}"
            )


def validate_guide_uniqueness(country: str, page: list[dict]) -> None:
    """Fail deploy when a guide reuses boilerplate paragraphs from another lane."""
    blocks = extract_guide_text_blocks(page)
    normalized = [normalize_guide_block(b) for b in blocks]

    for other in GUIDE_CONFIGS:
        if other == country:
            continue
        other_page = build_country_guide_page(other, validate=False)
        other_blocks = extract_guide_text_blocks(other_page)
        other_norm = [normalize_guide_block(b) for b in other_blocks]
        for block, norm in zip(blocks, normalized):
            if norm in other_norm:
                raise ValueError(
                    f"{country.upper()} guide duplicates {other.upper()} paragraph: {block[:120]}..."
                )

    if len(set(normalized)) < max(1, int(len(normalized) * 0.85)):
        raise ValueError(f"{country.upper()} guide contains repeated internal paragraphs")


def build_guide_section(section_type: str, cfg: dict) -> dict:
    if cfg.get("design_policy") == "original_only" and section_type in CLONED_TEMPLATE_SECTIONS:
        raise ValueError(
            f"Section {section_type} clones an existing page template; "
            f"use custom_builder or programmatic sections instead."
        )
    builders = {
        "banner": lambda: customize_country_guide_banner(deep_clone(HOME[0]), cfg),
        "shipping_hero": lambda: customize_country_shipping_hero(deep_clone(SHIPPING[0]), cfg),
        "mail_hero": lambda: customize_country_mail_hero(deep_clone(MAIL[0]), cfg),
        "shipping_intro": lambda: customize_country_shipping_intro(deep_clone(SHIPPING[1]), cfg),
        "mail_overview": lambda: customize_country_mail_overview(deep_clone(MAIL[1]), cfg),
        "locations": lambda: customize_country_locations(deep_clone(HOME[5]), cfg),
        "shipping_services": lambda: customize_country_services(deep_clone(SHIPPING[2]), cfg),
        "mail_how_it_works": lambda: customize_country_mail_how_it_works(deep_clone(MAIL[2]), cfg),
        "mail_planning": lambda: customize_country_mail_planning(deep_clone(MAIL[3]), cfg),
        "express": lambda: customize_country_express_options(deep_clone(SHIPPING[3]), cfg),
        "mail_why": lambda: customize_country_why(deep_clone(MAIL[4]), cfg),
        "ddp": lambda: customize_country_ddp(deep_clone(SHIPPING[4]), cfg),
        "shipping_cta": lambda: customize_country_shipping_cta(deep_clone(SHIPPING[7]), cfg),
        "partner_cta": lambda: customize_country_partner_cta(deep_clone(MAIL[7]), cfg),
        "home_stats_hero": lambda: customize_home_stats_hero(deep_clone(HOME[1]), cfg),
        "home_trust_band": lambda: customize_home_trust_band(deep_clone(HOME[2]), cfg),
        "shipping_photo_split": lambda: customize_shipping_photo_split(deep_clone(SHIPPING[1]), cfg),
        "home_numbered_how": lambda: customize_home_numbered_how(deep_clone(HOME[4]), cfg),
        "home_advantage": lambda: customize_home_advantage(deep_clone(HOME[6]), cfg),
        "home_guides_close": lambda: customize_home_guides_close(deep_clone(HOME[9]), cfg),
        "faq": lambda: build_country_faq_section(cfg),
    }
    if section_type not in builders:
        raise ValueError(f"Unknown guide section type: {section_type}")
    return builders[section_type]()


def build_country_guide_page(country: str, *, validate: bool = True) -> list[dict]:
    if country not in GUIDE_CONFIGS:
        raise ValueError(f"Unsupported country guide: {country}")

    cfg = GUIDE_CONFIGS[country]

    if cfg.get("custom_builder") == "uk_original":
        if validate:
            validate_blueprint_isolation(country, cfg)
        page_sections = build_uk_original_sections(cfg, hh=HH, bkk=BKK)
        sanitize_copy_in_tree(page_sections)
        apply_seo_image_alts(page_sections, alt=cfg["image_alt"])
        if validate:
            validate_guide_images(country, page_sections, cfg)
            validate_guide_uniqueness(country, page_sections)
        return page_sections

    blueprint = cfg.get("blueprint")
    if not blueprint:
        raise ValueError(f"Guide {country} missing section blueprint")

    if validate:
        validate_forbidden_sources(country, cfg)
        validate_blueprint_isolation(country, cfg)

    page_sections = [build_guide_section(section_type, cfg) for section_type in blueprint]
    sanitize_copy_in_tree(page_sections)
    apply_seo_image_alts(page_sections, alt=cfg["image_alt"])
    if validate:
        validate_guide_images(country, page_sections, cfg)
        validate_guide_uniqueness(country, page_sections)
    return page_sections


def build_page() -> list[dict]:
    # 1) Top announcement bar from homepage
    banner = deep_clone(HOME[0])
    banner["elements"][0]["settings"]["title"] = "Destination Mail Forwarding Guides - Updated for 2026"
    banner["elements"][0]["settings"]["link"] = {
        "url": "/en/thailand-mail-forwarding-service/",
        "is_external": "",
        "nofollow": "",
        "custom_attributes": "",
    }

    # 2) Hero from mail forwarding service page
    hero = customize_hero_section(deep_clone(MAIL[0]))

    # 3-5) Pre-destination bands: MAIL 30703 sections 1 -> 2 -> 3 only (no shipping-page layouts)
    hub_overview = customize_hub_overview_section(deep_clone(MAIL[1]))
    hub_how_it_works = customize_hub_how_it_works(deep_clone(MAIL[2]))
    hub_planning = customize_hub_planning_section(deep_clone(MAIL[3]))

    # 6) Destination grid cloned from homepage service cards section
    destinations_section = deep_clone(HOME[3])
    header = destinations_section["elements"][0]
    header_widgets = header["elements"]
    header_widgets[0]["settings"]["text"] = "Destination Guides"
    header_widgets[0]["settings"]["selected_icon"] = {
        "value": "fas fa-envelope",
        "library": "fa-solid",
    }
    header_widgets[1]["settings"]["title"] = (
        "Mail Forwarding from Thailand: How-To Guides by <b>Country</b>"
    )
    header_widgets[2]["settings"]["editor"] = (
        "<p><strong>Mail forwarding from Thailand</strong> looks different for every destination. "
        "Customs rules, prohibited items, carriers, and delivery times change by country. "
        "Choose your destination below for step-by-step guidance built around Thailand's top export corridors.</p>"
    )

    grid = destinations_section["elements"][1]
    card_template = grid["elements"][0]
    grid["settings"]["grid_columns_grid"] = {"unit": "fr", "size": 3, "sizes": []}
    grid["settings"]["grid_rows_grid"] = {"unit": "fr", "size": 3, "sizes": []}
    grid["elements"] = [make_destination_card(card_template, dest) for dest in DESTINATIONS]

    # 7) Why choose block from mail forwarding page
    why = customize_why_section(deep_clone(MAIL[4]))

    # 6) Shopping + worldwide bands from mail forwarding page
    shopping = deep_clone(MAIL[5])

    # 7) DDP vs DAP from international shipping page (service-page pattern)
    ddp = customize_ddp_section(deep_clone(SHIPPING[4]))

    # 8) Get started steps from mail forwarding page
    get_started = deep_clone(MAIL[6])

    # 9) Partner CTA with background image from mail forwarding page
    partner_cta = customize_partner_cta(deep_clone(MAIL[7]))

    # 10) FAQ accordion from mail forwarding page
    faq = customize_faq_section(deep_clone(MAIL[8]))

    page_sections = [
        banner,
        hero,
        hub_overview,
        hub_how_it_works,
        hub_planning,
        destinations_section,
        why,
        shopping,
        ddp,
        get_started,
        partner_cta,
        faq,
    ]
    apply_seo_image_alts(page_sections)
    return page_sections


def mcp_session(auth: str) -> str:
    init = subprocess.run(
        [
            "curl",
            "-s",
            "-D",
            "-",
            "-X",
            "POST",
            f"{BASE_URL}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "cursor", "version": "1.0"},
                    },
                }
            ),
        ],
        capture_output=True,
        text=True,
    )
    for line in init.stdout.splitlines():
        if line.lower().startswith("mcp-session-id:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError("No MCP session")


def mcp_tool(auth: str, session: str, name: str, arguments: dict) -> dict:
    resp = subprocess.run(
        [
            "curl",
            "-s",
            "-X",
            "POST",
            f"{BASE_URL}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-H",
            f"Mcp-Session-Id: {session}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                }
            ),
        ],
        capture_output=True,
        text=True,
    )
    data = json.loads(resp.stdout)
    if "error" in data:
        raise RuntimeError(data["error"])
    text = data["result"]["content"][0]["text"]
    return json.loads(text) if text.startswith("{") or text.startswith("[") else {"raw": text}


BASE_URL = site_base_url("thainexus")


def auth_header() -> str:
    return site_auth_header("thainexus")


def wp_request(method: str, url: str, payload: dict | None = None) -> tuple[int, dict | str]:
    auth = auth_header()
    cmd = [
        "curl",
        "-s",
        "-w",
        "\n%{http_code}",
        "-X",
        method,
        url,
        "-H",
        "Content-Type: application/json",
        "-H",
        f"Authorization: {auth}",
    ]
    if payload is not None:
        cmd += ["-d", json.dumps(payload)]
    resp = subprocess.run(cmd, capture_output=True, text=True, check=False)
    body, code = resp.stdout.rsplit("\n", 1)
    if body.startswith("{") or body.startswith("["):
        return int(code), json.loads(body)
    return int(code), body


def enable_elementor_builder_mode(post_id: int, *, hide_title: bool = False) -> dict:
    """WordPress opens the block editor unless _elementor_edit_mode is builder."""
    meta: dict = {
        "_elementor_edit_mode": "builder",
        "_elementor_template_type": "wp-page",
    }
    if hide_title:
        meta["_elementor_page_settings"] = {"hide_title": "yes"}
    code, result = wp_request(
        "POST",
        f"{BASE_URL}/wp-json/wp/v2/pages/{post_id}",
        {"meta": meta},
    )
    if code != 200:
        raise RuntimeError(f"Failed to enable Elementor builder ({code}): {str(result)[:500]}")
    return result if isinstance(result, dict) else {"raw": result}


def wp_create_page(title: str, slug: str) -> int:
    code, result = wp_request(
        "POST",
        f"{BASE_URL}/wp-json/wp/v2/pages",
        {"title": title, "slug": slug, "status": "draft"},
    )
    if code != 201:
        raise RuntimeError(f"Failed to create page ({code}): {str(result)[:500]}")
    return int(result["id"])


def wp_find_page_by_slug(slug: str) -> int | None:
    code, result = wp_request("GET", f"{BASE_URL}/wp-json/wp/v2/pages?slug={slug}&per_page=1")
    if code != 200 or not isinstance(result, list) or not result:
        return None
    return int(result[0]["id"])


def import_elementor_page(post_id: int, page: list[dict], *, hide_title: bool = False) -> dict:
    auth = auth_header()
    session = mcp_session(auth)
    print(mcp_tool(auth, session, "elementor-mcp-delete-page-content", {"post_id": post_id}))
    result = mcp_tool(
        auth,
        session,
        "elementor-mcp-import-template",
        {"post_id": post_id, "template_json": page, "position": -1},
    )
    builder = enable_elementor_builder_mode(post_id, hide_title=hide_title)
    print(json.dumps({"elementor_edit_mode": builder.get("meta", {}).get("_elementor_edit_mode", "builder")}))
    return result


def run_rankmath_seo(
    post_id: int,
    *,
    post_type: str = "page",
    publish: bool = False,
    featured_media: int | None = None,
    **seo_fields: str,
) -> None:
    cmd = [sys.executable, str(ROOT / "scripts/set-rankmath-seo.py"), str(post_id), "--site", "thainexus", "--post-type", post_type]
    field_map = {
        "title": "--title",
        "description": "--description",
        "focus_keyword": "--keyword",
        "featured_image_alt": "--featured-alt",
        "canonical_url": "--canonical",
        "robots": "--robots",
        "page_type": "--page-type",
        "slug": "--slug",
    }
    for key, flag in field_map.items():
        if key in seo_fields and seo_fields[key]:
            cmd.extend([flag, seo_fields[key]])
    if featured_media:
        cmd.extend(["--featured-media", str(featured_media)])
    if publish:
        cmd.append("--publish")
    seo_proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if seo_proc.returncode:
        print(seo_proc.stderr or seo_proc.stdout, file=sys.stderr)
    else:
        print(seo_proc.stdout)


def deploy_hub(post_id: int = 38936) -> None:
    page = build_page()
    out = TN / "builds/mail-forwarding-hub-elementor.json"
    out.write_text(json.dumps(page, indent=2))
    result = import_elementor_page(post_id, page)
    print(json.dumps(result, indent=2))
    run_rankmath_seo(
        post_id,
        title="Mail Forwarding from Thailand | 9 Essential Guides",
        description=(
            "Mail forwarding from Thailand to the USA, UK, Australia, and 6 more countries. "
            "Essential customs, carrier, and cost guides by country. Start with Thai Nexus."
        ),
        focus_keyword=FOCUS_KEYWORD,
        featured_image_alt="Mail forwarding from Thailand with Thai Nexus international shipping",
        canonical_url=f"{BASE_URL}/en/mail-forwarding-from-thailand/",
        robots="index,follow",
        page_type="hub",
    )


def deploy_country_guide(country: str, post_id: int | None = None) -> int:
    cfg = GUIDE_CONFIGS[country]
    if post_id is None:
        post_id = wp_find_page_by_slug(cfg["slug"]) or wp_create_page(cfg["wp_title"], cfg["slug"])
    page = build_country_guide_page(country)
    out = TN / f"builds/{cfg['json_out']}"
    out.write_text(json.dumps(page, indent=2))
    result = import_elementor_page(post_id, page, hide_title=True)
    print(json.dumps(result, indent=2))
    run_rankmath_seo(
        post_id,
        publish=True,
        featured_media=cfg["featured_media"],
        title=cfg["seo_title"],
        description=cfg["seo_description"],
        focus_keyword=cfg["focus_keyword"],
        featured_image_alt=cfg["image_alt"],
        canonical_url=f"{BASE_URL}/en/{cfg['slug']}/",
        robots="index,follow",
        page_type="guide",
        slug=cfg["slug"],
    )
    return post_id


def deploy_procurement_landing(post_id: int | None = None) -> int:
    slug = "procurement-services-thailand"
    wp_title = "Thai Nexus Source - Procurement Services Thailand"
    focus_keyword = "procurement services Thailand"
    source_canonical = "https://source.thainexus.co.th/"
    hh = LOCATIONS_DATA["logistics_locations"][0]
    bkk = LOCATIONS_DATA["logistics_locations"][1]
    page = build_procurement_service_page(hh=hh, bkk=bkk, locations_url="/en/locations/")
    sanitize_copy_in_tree(page)
    out = TN / "builds/procurement-services-elementor.json"
    out.write_text(json.dumps(page, indent=2))
    if post_id is None:
        post_id = wp_find_page_by_slug(slug) or wp_create_page(wp_title, slug)
    result = import_elementor_page(post_id, page, hide_title=True)
    print(json.dumps(result, indent=2))
    run_rankmath_seo(
        post_id,
        publish=True,
        featured_media=35533,
        title="Procurement Services Thailand | 7-Step Complete Guide",
        description=(
            "Procurement services Thailand on Thai Nexus Source. B2B sourcing, QC, warehousing, "
            "and export from Hua Hin and Bangkok."
        ),
        focus_keyword=focus_keyword,
        featured_image_alt="Procurement services Thailand at Thai Nexus Source warehouse",
        canonical_url=source_canonical,
        robots="index,follow",
        page_type="service",
        slug=slug,
    )
    canonical_url = source_canonical
    purge = subprocess.run(
        [
            "curl",
            "-s",
            "-X",
            "DELETE",
            f"{BASE_URL}/wp-json/tnxl/v1/cache",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth_header()}",
            "-d",
            json.dumps({"url": canonical_url}),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    print("cache purge url:", purge.stdout[:200])
    subprocess.run(
        [
            "curl",
            "-s",
            "-X",
            "DELETE",
            f"{BASE_URL}/wp-json/tnxl/v1/cache",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth_header()}",
            "-d",
            json.dumps({"purge": "all"}),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    gate = None
    for attempt in range(4):
        wait = 12 + attempt * 8
        time.sleep(wait)
        gate = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/seo_publish_gate.py"),
                str(post_id),
                "--site",
                "thainexus",
                "--page-type",
                "service",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if gate.returncode == 0:
            break
        print(f"gate attempt {attempt + 1} failed, waited {wait}s")
    print(gate.stdout if gate else "")
    if gate.returncode:
        print(gate.stderr, file=sys.stderr)
        raise RuntimeError("SEO publish gate failed")
    return post_id


def deploy_usa_guide(post_id: int | None = None) -> int:
    return deploy_country_guide("usa", post_id)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Build mail forwarding hub or country guide pages")
    parser.add_argument(
        "--guide",
        choices=sorted(GUIDE_CONFIGS),
        help="Build and deploy a country guide page instead of the hub",
    )
    parser.add_argument(
        "--procurement",
        action="store_true",
        help="Build and deploy procurement services Thailand landing page",
    )
    parser.add_argument("--post-id", type=int, help="WordPress page ID (hub default 38936)")
    parser.add_argument("--hub-only", action="store_true", help="Rebuild hub after guide deploy")
    args = parser.parse_args()

    if args.procurement:
        page_id = deploy_procurement_landing(args.post_id)
        print(f"Procurement landing page ID: {page_id}")
        return

    if args.guide:
        page_id = deploy_country_guide(args.guide, args.post_id)
        print(f"{args.guide.upper()} guide page ID: {page_id}")
        if args.hub_only or not args.post_id:
            deploy_hub()
        return

    deploy_hub(args.post_id or 38936)


if __name__ == "__main__":
    main()
