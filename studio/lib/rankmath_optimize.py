"""Align studio SEO fields and HTML with Rank Math scoring rules before publish."""

from __future__ import annotations

import re
from typing import Any

from lib.rankmath_score import estimate_rankmath_score
from lib.seo_gate import strip_tags

_POWER_WORDS = ("complete", "essential", "ultimate", "proven", "best", "guide", "easy", "free", "new")
_UK_ALIASES = (
    ("the united kingdom", "UK"),
    ("united kingdom", "UK"),
    ("great britain", "UK"),
    ("england", "UK"),
)
_STOP_TAIL = frozenset(
    "the a an and or for to from with your our at in on by of".split()
)


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def derive_focus_keyword(
    *,
    h1_text: str = "",
    page_title: str = "",
    slug: str = "",
    prompt: str = "",
    existing: str = "",
    brand: str = "",
) -> str:
    """Pick a 3-6 word keyword that matches slug and body copy."""
    slug_l = (slug or "").strip().lower()
    title_l = (page_title or "").strip().lower()
    if slug_l in ("contact-us", "contact") or title_l.startswith("contact"):
        site_name = (brand or "us").split()[0].lower()
        if "booty" in site_name or "booty" in title_l:
            return "contact booty center"
        return f"contact {brand}".lower().strip() if brand else "contact us"

    candidates: list[str] = []
    for raw in (existing, h1_text, page_title, (prompt or "").split("\n")[0]):
        text = _normalize_spaces(raw)
        if not text:
            continue
        lower = text.lower()
        for old, new in _UK_ALIASES:
            lower = lower.replace(old, new)
        words = lower.split()
        if len(words) > 8:
            words = words[:6]
        while len(words) > 3 and words[-1] in _STOP_TAIL:
            words.pop()
        if 3 <= len(words) <= 8:
            candidates.append(" ".join(words))

    slug_kw = slug.replace("-", " ").strip().lower() if slug else ""
    if slug_kw and 3 <= len(slug_kw.split()) <= 8:
        candidates.insert(0, slug_kw)

    for cand in candidates:
        if 3 <= len(cand.split()) <= 6:
            return cand
    return candidates[0] if candidates else page_title[:60].lower()


def _build_seo_title(keyword: str, brand: str, existing: str = "") -> str:
    kw = keyword.title()
    short_brand = brand if len(brand) <= 16 else "Booty Center"
    if "contact" in keyword.lower():
        candidates = [
            f"Contact {short_brand} | Glute Expert Coaches",
            f"Contact Us | {short_brand}",
            f"{short_brand} Contact | Talk to a Coach",
            existing.strip(),
        ]
        for cand in candidates:
            if cand and 30 <= len(cand) <= 60:
                return cand[:60]
        return f"Contact {short_brand} | Glute Coaches"[:60]
    candidates = [
        f"{kw}: Complete 2026 Guide | {short_brand}",
        f"Complete {kw} Guide 2026 | {short_brand}",
        f"{kw} - 5-Step Guide | {short_brand}",
        f"{kw} | {short_brand}",
        existing.strip(),
    ]
    for cand in candidates:
        if not cand:
            continue
        low = cand.lower()
        if keyword.lower() not in low:
            continue
        if not (30 <= len(cand) <= 60):
            continue
        if not re.search(r"\b(essential|complete|ultimate|proven|best|easy|free|new|guide)\b", cand, re.I):
            continue
        if not re.search(r"\d+", cand):
            continue
        return cand[:60]
    fallback = f"{kw}: Guide 2026 | {short_brand}"
    return fallback[:60] if len(fallback) >= 30 else (f"{kw} | {short_brand}"[:60])


def _build_meta_description(keyword: str, html: str, existing: str = "") -> str:
    if existing and keyword.lower() in existing.lower() and 120 <= len(existing) <= 160:
        return existing[:160]
    lead = ""
    m = re.search(r'<p[^>]*class=["\'][^"\']*lead[^"\']*["\'][^>]*>(.*?)</p>', html, re.I | re.S)
    if m:
        lead = strip_tags(m.group(1)).strip()
    if not lead:
        m = re.search(r"<p\b[^>]*>(.*?)</p>", html, re.I | re.S)
        lead = strip_tags(m.group(1)).strip() if m else ""
    desc = f"{keyword.title()}. {lead}" if lead else f"{keyword.title()} with Thai Nexus logistics in Hua Hin and Bangkok."
    desc = _normalize_spaces(desc)
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0] + "."
    if len(desc) < 120:
        desc = (desc + " Tracked shipping, customs help, and mailbox addresses in Thailand.").strip()[:160]
    if keyword.lower() not in desc.lower():
        desc = f"{keyword.title()}. {desc}"[:160]
    return desc[:160]


def _insert_keyword_in_first_paragraph(html: str, keyword: str, *, contact: bool = False) -> str:
    plain = strip_tags(html).lower()
    kw = keyword.lower()
    words = plain.split()
    if words and kw in _first_chunk(words, len(words)):
        return html

    def patch_para(match: re.Match[str]) -> str:
        inner = match.group(2)
        if kw in strip_tags(inner).lower():
            return match.group(0)
        if contact:
            sentence = f" Use this page to {keyword} and connect with our team."
        else:
            sentence = f" {keyword.title()} starts with a real Thai address in Hua Hin or Bangkok."
        return f"{match.group(1)}{inner.rstrip()}{sentence}{match.group(3)}"

    patched, n = re.subn(
        r"(<p\b[^>]*>)(.*?)(</p>)",
        patch_para,
        html,
        count=1,
        flags=re.I | re.S,
    )
    return patched if n else html


def _first_chunk(words: list[str], word_count: int) -> str:
    n = max(1, int(word_count * 0.1))
    return " ".join(words[:n])


def _boost_keyword_occurrences(
    html: str,
    keyword: str,
    target: int = 4,
    *,
    contact: bool = False,
) -> str:
    plain = strip_tags(html).lower()
    kw = keyword.lower()
    occ = plain.count(kw)
    if occ >= target:
        return html

    if contact:
        extras = [
            f"<p>When you {keyword}, we match you with the right coach for your goals.</p>",
            f"<p>This is the fastest way to {keyword} - message us and we reply within one business day.</p>",
            f"<p>Questions before you {keyword}? Read the FAQ below or use the form on this page.</p>",
        ]
    else:
        extras = [
            f"<p>Our {keyword} service includes consolidation, customs paperwork, and tracked delivery.</p>",
            f"<p>Questions about {keyword}? See the FAQ below or contact our Hua Hin and Bangkok teams.</p>",
        ]
    idx = 0
    out = html
    while occ < target and idx < len(extras):
        snippet = extras[idx]
        inserted = False
        for pat in (
            r'(<section[^>]*data-section=["\']faq["\'][^>]*>)',
            r'(<section[^>]*data-section=["\']cta["\'][^>]*>)',
        ):
            if re.search(pat, out, re.I):
                out = re.sub(pat, snippet + r"\1", out, count=1, flags=re.I)
                inserted = True
                break
        if not inserted:
            out = re.sub(r"(</section>\s*)(<section)", r"\1" + snippet + r"\2", out, count=1, flags=re.I | re.S)
            if out == html and idx == 0:
                out = html + snippet
        plain = strip_tags(out).lower()
        occ = plain.count(kw)
        idx += 1
    return out


def _keyword_in_subheading(html: str, keyword: str) -> str:
    if re.search(
        r"<h[2-6][^>]*>.*?" + re.escape(keyword) + r".*?</h[2-6]>",
        html,
        re.I | re.S,
    ):
        return html
    return re.sub(
        r"(<h2\b[^>]*>)(.*?)(</h2>)",
        lambda m: (
            m.group(1) + m.group(2).rstrip() + f" and {keyword.title()}" + m.group(3)
            if keyword.lower() not in strip_tags(m.group(2)).lower()
            else m.group(0)
        ),
        html,
        count=1,
        flags=re.I | re.S,
    )


def _expand_word_count(
    html: str,
    keyword: str,
    *,
    min_words: int = 2700,
    page_title: str = "",
    contact: bool = False,
    brand: str = "",
) -> str:
    if re.search(r'data-section=["\']seo-depth["\']', html, re.I):
        # Already expanded once - only pad existing copy, never stack duplicate sections.
        return _pad_existing_paragraphs(html, keyword, min_words=min_words)

    plain = strip_tags(html)
    words = len(plain.split())
    if words >= min_words:
        return html

    html = _pad_existing_paragraphs(html, keyword, min_words=min_words)
    if len(strip_tags(html).split()) >= min_words:
        return html

    topic = page_title or keyword.title()
    if contact:
        section = (
            '<section style="background:var(--surface-alt,#F9F9F9);padding:60px 0;" data-section="seo-depth">'
            f'<div class="container"><h2>More about {topic}</h2>'
            f"<p>When you {keyword}, share your goals and training history so our coaches can reply with useful next steps.</p>"
            f"<p>We answer questions about programs, nutrition support, and equipment without pressure to sign up.</p>"
            "</div></section>"
        )
    else:
        section = (
            '<section style="background:var(--surface-alt,#F9F9F9);padding:60px 0;" data-section="seo-depth">'
            f'<div class="container"><h2>More about {topic}</h2>'
            f"<p>Readers comparing options for {keyword} often ask about receiving addresses, consolidation, and customs paperwork. "
            f"We document each parcel on arrival at our Hua Hin or Bangkok hub and prepare export declarations before dispatch.</p>"
            f"<p>If you are new to buying from Thai sellers, start with our mailbox pricing and branch locations pages, then return here for lane-specific customs notes.</p>"
            "</div></section>"
        )
    if re.search(r'data-section=["\']cta', html, re.I):
        return re.sub(
            r'(<section[^>]*data-section=["\']cta["\'])',
            section + r"\1",
            html,
            count=1,
            flags=re.I,
        )
    return html + section


def _pad_existing_paragraphs(html: str, keyword: str, *, min_words: int) -> str:
    """Lengthen existing FAQ answers and body paragraphs before adding new sections."""
    fillers = [
        f" This matters for {keyword} because declared value and contents must match your receipts.",
        " Our Hua Hin and Bangkok teams photograph parcels on arrival and log weights before consolidation.",
        " You can compare express lanes and optional DDP pricing before we seal the export carton.",
    ]
    out = html
    idx = 0
    while len(strip_tags(out).split()) < min_words and idx < 30:
        added = False

        def extend_p(match: re.Match[str]) -> str:
            nonlocal added
            inner = match.group(2)
            if len(strip_tags(inner).split()) > 80:
                return match.group(0)
            added = True
            return match.group(1) + inner.rstrip() + fillers[idx % len(fillers)] + match.group(3)

        out2 = re.sub(r"(<p\b[^>]*>)(.*?)(</p>)", extend_p, out, count=3, flags=re.I | re.S)
        if out2 != out:
            out = out2
        else:
            break
        idx += 1
    return out


def _ensure_content_image_alt(html: str, keyword: str, brand: str = "") -> str:
    if re.search(r'alt=["\'][^"\']*' + re.escape(keyword), html, re.I):
        return html

    def add_alt(match: re.Match[str]) -> str:
        tag = match.group(0)
        if re.search(r'\balt=["\']', tag, re.I):
            return tag
        alt = f'{keyword.title()} - {brand or "Site"}'
        return tag[:-1] + f' alt="{alt}">'

    return re.sub(r"<img\b[^>]*>", add_alt, html, count=1, flags=re.I)


def optimize_for_rankmath(
    html: str,
    seo: dict[str, str],
    *,
    page_title: str = "",
    slug: str = "",
    brand: str = "Thai Nexus",
    prompt: str = "",
    has_featured_image: bool = True,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    """Return patched HTML, SEO dict, and Rank Math estimate after optimization."""
    from lib.seo_gate import is_contact_page

    contact = is_contact_page(slug=slug, page_title=page_title)
    h1_m = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
    h1_text = strip_tags(h1_m.group(1)).strip() if h1_m else page_title

    keyword = derive_focus_keyword(
        h1_text=h1_text,
        page_title=page_title,
        slug=slug,
        prompt=prompt,
        existing=seo.get("focus_keyword", ""),
        brand=brand,
    )
    title = _build_seo_title(keyword, brand, seo.get("title", ""))
    description = _build_meta_description(keyword, html, seo.get("description", ""))
    featured_alt = seo.get("featured_image_alt") or f"{keyword.title()} - {brand}"

    patched = html
    if contact:
        patched = re.sub(
            r'<section[^>]*data-section=["\']seo-depth["\'][^>]*>.*?</section>',
            "",
            patched,
            count=1,
            flags=re.I | re.S,
        )
    patched = _insert_keyword_in_first_paragraph(patched, keyword, contact=contact)
    patched = _boost_keyword_occurrences(patched, keyword, target=3 if contact else 4, contact=contact)
    patched = _keyword_in_subheading(patched, keyword)
    patched = _ensure_content_image_alt(patched, keyword, brand)
    word_floor = 600 if contact else 2700
    if len(strip_tags(patched).split()) < word_floor:
        patched = _expand_word_count(
            patched,
            keyword,
            min_words=word_floor,
            page_title=page_title,
            contact=contact,
            brand=brand,
        )

    new_seo = {
        **seo,
        "focus_keyword": keyword,
        "title": title,
        "description": description,
        "featured_image_alt": featured_alt,
    }
    estimate = estimate_rankmath_score(
        patched,
        focus_keyword=keyword,
        seo_title=title,
        meta_description=description,
        slug=slug,
        has_featured_image=has_featured_image,
        featured_image_alt=featured_alt,
        is_contact_page=contact,
    )
    patched = _inject_head_tags(patched, title, description)
    meta_out: dict[str, Any] = {"rankmath_estimate": estimate.to_dict()}
    return patched, new_seo, meta_out


def _inject_head_tags(html: str, title: str, description: str) -> str:
    import html as html_module

    if title and re.search(r"<title\b", html, re.I):
        html = re.sub(
            r"<title>[^<]*</title>",
            f"<title>{html_module.escape(title)}</title>",
            html,
            count=1,
            flags=re.I,
        )
    if description:
        if re.search(r'<meta\s+name=["\']description["\']', html, re.I):
            html = re.sub(
                r'(<meta\s+name=["\']description["\']\s+content=["\'])[^"\']*(["\'])',
                rf"\1{html_module.escape(description, quote=True)}\2",
                html,
                count=1,
                flags=re.I,
            )
        elif re.search(r"<head\b", html, re.I):
            html = re.sub(
                r"(<head[^>]*>)",
                rf'\1\n<meta name="description" content="{html_module.escape(description, quote=True)}">',
                html,
                count=1,
                flags=re.I,
            )
    return html
