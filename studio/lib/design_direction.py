"""Topic-aware layout briefs: internal content pages by default, landing only on request."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

_LANDING_SIGNALS = re.compile(
    r"landing\s*page|home\s*page|homepage|marketing\s*page|campaign\s*page|"
    r"launch\s*page|big\s*hero|full[\s-]width\s*hero|hero\s*banner|above[\s-]the[\s-]fold\s*hero|"
    r"sales\s*page|promo\s*page",
    re.I,
)

_INTERNAL_HEADER = (
    "INTERNAL page header (required unless landing page was requested): compact band on white or #F9F9F9, "
    "padding 40-56px vertical (not 80-120px). Eyebrow optional, H1, one intro paragraph (2-4 sentences). "
    "No full-width purple hero, no min-height hero grid, no hero-card sidebar, no dual primary CTAs in the header. "
    "Use data-section=\"page-header\" or data-section=\"intro\". Teach content in section 2 immediately."
)

_LANDING_NOTE = (
    "LANDING page requested: you may use a full marketing hero (split, image, or centered) with CTAs. "
    "Still one H1 and professional Thai Nexus tokens."
)

_ARCHETYPES: list[dict[str, Any]] = [
    {
        "id": "hub_index",
        "match": r"hub|by destination|all countries|destination index|directory",
        "internal": "Index intro header, overview paragraph, destination card grid as centerpiece, short FAQ.",
        "landing": "Index hero with destination chips or card preview mosaic, then grid.",
        "avoid": "Do not use country-guide customs deep-dives on a hub page.",
    },
    {
        "id": "country_guide",
        "match": r"guide|to uk|to usa|to australia|to japan|to germany|to canada|country lane|brexit|customs lane",
        "internal": "Article-style lane guide: compact header, then customs/duty sections, comparison or checkpoint blocks, FAQ. Like a long-form help article with designed bands.",
        "landing": "Destination marketing hero with map chips or snapshot card - only if landing requested.",
        "avoid": "Do not use full-width purple hero on internal guides. No hub destination card grid.",
    },
    {
        "id": "product_plugin",
        "match": r"plugin|woocommerce|wordpress|api|integration|sdk|connect your store",
        "internal": "Documentation-style product page: compact header, feature sections, setup steps, compatibility list, support link. Screenshot optional inline, not giant hero.",
        "landing": "Product launch hero with screenshot frame and install CTA.",
        "avoid": "Do not use mail forwarding bento or carrier strip unless relevant.",
    },
    {
        "id": "pricing",
        "match": r"pricing|plans|mailbox plan|cost|fees|rates",
        "internal": "Compact header, plan tables front and center, what's included, billing FAQ.",
        "landing": "Pricing hero with value statement above tables.",
        "avoid": "Do not add long customs guides.",
    },
    {
        "id": "procurement",
        "match": r"procurement|sourcing|proxy buy|buy from thailand|supplier",
        "internal": "B2B article layout: header, audience segments, workflow steps, proof points.",
        "landing": "B2B sourcing hero with audience grid.",
        "avoid": "Do not default to mailbox forwarding FAQ.",
    },
    {
        "id": "locations",
        "match": r"location|branch|hua hin|bangkok|visit us|where to find",
        "internal": "Compact header, two branch cards with hours and address, map-style layout.",
        "landing": "Branch hero with hours/address prominence.",
        "avoid": "Do not use international shipping lane copy.",
    },
    {
        "id": "service",
        "match": r"forwarding|shipping|mailbox|logistics|parcel|fulfilment|3pl",
        "internal": "Service detail page (not homepage): compact header, how-it-works, limits/facts, why-choose, FAQ. Alternate #F1F4F8 bands like live service pages.",
        "landing": "Service marketing hero with image band or split layout.",
        "avoid": "Do not clone bento+stats+timeline on every page.",
    },
    {
        "id": "internal_article",
        "match": r".*",
        "internal": "General internal content page: compact header, substantive sections, clear H2 hierarchy, FAQ if useful.",
        "landing": "Optional centered hero if user asked for landing page.",
        "avoid": "Do not default to marketing landing layout.",
    },
]


def infer_page_format(*, page_title: str, prompt: str) -> str:
    """Return 'landing' only when explicitly requested; default 'internal'."""
    text = f"{page_title} {prompt}"
    if _LANDING_SIGNALS.search(text):
        return "landing"
    if re.search(r"^\s*(home|homepage)\s*$", page_title, re.I):
        return "landing"
    return "internal"


def _load_reference_catalog(site_id: str) -> dict[str, Any]:
    path = ROOT / "sites" / site_id / "design-reference-pages.json"
    if path.is_file():
        return json.loads(path.read_text())
    return {}


def infer_design_direction(
    *,
    page_title: str,
    prompt: str,
    site_id: str = "thainexus",
) -> dict[str, Any]:
    """Return a creative brief keyed to page intent and internal vs landing format."""
    text = f"{page_title} {prompt}".lower()
    page_format = infer_page_format(page_title=page_title, prompt=prompt)

    archetype = _ARCHETYPES[-1]
    for item in _ARCHETYPES[:-1]:
        if re.search(item["match"], text, re.I):
            archetype = item
            break

    catalog = _load_reference_catalog(site_id)
    topic_key = archetype["id"]
    mapping = {
        "country_guide": "country_guide",
        "hub_index": "hub_or_index",
        "product_plugin": "general_service",
        "pricing": "pricing",
        "procurement": "procurement",
        "locations": "mail_forwarding",
        "service": "general_service",
        "internal_article": "general_service",
    }
    ref_ids = catalog.get("topic_mapping", {}).get(mapping.get(topic_key, "general_service"), [])
    ref_pages = catalog.get("reference_pages") or []
    ref_titles = [
        str(p.get("title"))
        for p in ref_pages
        if int(p.get("post_id") or 0) in ref_ids
    ][:4]

    if page_format == "landing":
        header_direction = _LANDING_NOTE + " " + archetype.get("landing", "")
        section_direction = archetype.get("landing") or archetype.get("internal", "")
    else:
        header_direction = _INTERNAL_HEADER
        section_direction = archetype.get("internal", "")

    return {
        "page_format": page_format,
        "archetype": archetype["id"],
        "header_direction": header_direction,
        "section_direction": section_direction,
        "avoid": archetype["avoid"],
        "reference_pages": ref_titles,
        "creative_mandate": (
            "Default to an INTERNAL content page (guide, service detail, plugin doc) - not a marketing landing page. "
            "WordPress theme already provides site nav and footer; do not build those. "
            "Same brand tokens but layout should feel like a useful article/page inside the site."
        ),
    }


def format_direction_for_prompt(direction: dict[str, Any]) -> str:
    refs = ", ".join(direction.get("reference_pages") or []) or "closest live Thai Nexus page for this topic"
    fmt = direction.get("page_format", "internal")
    return f"""Page design direction:
- Page format: {fmt.upper()} {"(user requested landing/marketing hero)" if fmt == "landing" else "(default - internal content page, NOT a landing page)"}
- Archetype: {direction.get('archetype')}
- Header: {direction.get('header_direction')}
- Body sections: {direction.get('section_direction')}
- Avoid: {direction.get('avoid')}
- Mandate: {direction.get('creative_mandate')}
- Live reference pages (structure inspiration only, fresh copy): {refs}

SEO (still required on internal pages):
- One H1 in the compact header; keyword in intro and H2s; 2500+ words for guides/services via substantive sections (not filler).
- 3+ internal /en/ links, 1 external authority link where relevant."""
