"""Design agent: Claude Opus for page generation, compose fallback."""

from __future__ import annotations

import html as html_module
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from lib import design_styles, templates
from lib.page_chrome import (
    STUDIO_CHROME_NOTICE,
    filter_content_widget_ids,
    filter_section_names,
    is_studio_content_widget,
    strip_chrome_preserve_document,
    strip_chrome_sections,
)
from lib.playbook import load_playbook
from lib import shot_refine
from lib.seo_gate import strip_tags
from lib.widgets_catalog import compose_page_html

ROOT = Path(__file__).resolve().parents[2]


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    for key, val in patch.items():
        if isinstance(val, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], val)
        else:
            base[key] = val
    return base


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise RuntimeError("Agent did not return JSON")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise RuntimeError("Agent JSON must be an object")
    return data


def _load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val:
            os.environ[key] = val


def agent_config() -> dict[str, Any]:
    _load_env()
    registry = design_styles.load_registry()
    agent = registry.get("agent") or {}
    return {
        "model": os.environ.get("STUDIO_AGENT_MODEL") or agent.get("model") or "claude-opus-4-8",
        "model_label": agent.get("model_label") or "Claude Opus 4.8",
        "fallback": agent.get("fallback") or "compose",
    }


def _opus_design_reference_notes() -> str:
    ref = ROOT / "studio/templates/thainexus-read-download-and-save-logos-into-site-dna/preview.html"
    if not ref.is_file():
        return "Premium flat B2B page with hero-card, bento grid, stats band, FAQ accordion, sticky nav, footer."
    html = ref.read_text()
    sections = re.findall(r'data-section="([^"]+)"', html)
    seen: list[str] = []
    for s in sections:
        if s not in seen:
            seen.append(s)
    css_hints = [cls for cls in ("bento", "hero-card", "hero-grid", "stat-row", "faq-item", "btn-accent", "eyebrow") if cls in html]
    return (
        f"Reference shot: thainexus-read-download-and-save-logos-into-site-dna. "
        f"Sections: {', '.join(seen)}. CSS patterns: {', '.join(css_hints)}."
    )


def _load_opus_reference_excerpt(max_chars: int = 6000) -> str:
    """Small CSS quality sample only - not a layout blueprint to clone."""
    ref = ROOT / "studio/templates/thainexus-read-download-and-save-logos-into-site-dna/preview.html"
    if not ref.is_file():
        return ""
    raw = ref.read_text()
    start = raw.find("<style>")
    end = raw.find("</style>", start)
    if start < 0 or end < 0:
        return ""
    excerpt = raw[start : end + 8].strip()
    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars] + "\n/* reference CSS truncated */"
    return excerpt


def _build_opus_page_system(style: dict[str, Any], site_dna: dict[str, Any], *, design_direction: str = "") -> str:
    """System prompt for full creative HTML pages."""
    tokens = json.dumps(style.get("tokens") or {}, indent=2)
    playbook = load_playbook(site_dna.get("site_id") or "thainexus")
    brand = site_dna.get("brand") or {}
    ref_css = _load_opus_reference_excerpt()
    ref_block = ""
    if ref_css:
        ref_block = f"""
CSS quality reference (typography, buttons, spacing tokens only - do NOT copy its section order or layout):
{ref_css}
"""
    direction_block = design_direction or (
        "Vary hero and section structure per page topic. Never ship the same wireframe for every request."
    )
    return f"""You are a premium Dribbble-level web designer. Output ONE complete HTML document with embedded CSS.

{playbook}

{direction_block}
{ref_block}
Brand system (fixed):
- Colors: primary #272262, accent #BF1E2E, surfaces #F1F4F8 / #F9F9F9
- Fonts: Roboto Condensed headings, Open Sans body
- Flat solid colors only. No gradients or glass effects.

Creative rules (important):
- DEFAULT: INTERNAL content page (guide, service detail, doc) - NOT a marketing landing page.
- INTERNAL pages: compact page-header band (white/#F9F9F9), H1 + intro paragraph, then content sections. No full-width purple hero, no hero-card sidebar, no dual CTAs above the fold unless page format is LANDING.
- LANDING pages: only when the design direction says page format LANDING - then a full hero is allowed.
- WordPress theme provides nav/footer - do not build site chrome.
- Each page must look designed for its specific topic, not a reused studio template.
- Use comparison columns, bento, timeline, stat band, FAQ, tables - only what fits THIS page and format.
- Do NOT stack every pattern on every page.
- Write fresh, valuable copy. Never lorem ipsum. Never em dashes. No emojis.
- Never mention syncing, parsing, data sources, or "rates from the app" in visible copy. Sell the service to the reader.
- Thai Nexus mailbox plans are named Basic, Standard, and Premium. Monthly and annual are billing options, not plan names.

Technical rules:
- Output ONLY the HTML document. No markdown fences.
- All CSS in one <style> block using :root CSS variables from tokens below.
- Google Fonts link in head for Roboto Condensed + Open Sans when used.
- data-section on every major content block (names should match what you actually built).
- Target 2500+ words for hub/guide/service pages; 800+ for standard pages.
- Include meta description (120-160 chars), 3+ internal /en/ links, 1 external authority link where relevant.
- Responsive @media (max-width:768px) with single-column stacks.
- Container max-width 1400px; section padding 60-90px (vary slightly for rhythm).
- Use real logo img src paths when provided.

Site: {site_dna.get('name')} ({site_dna.get('site_id')})
Brand voice: {site_dna.get('brand_voice') or 'Professional B2B logistics English'}
Logo light bg path: {brand.get('logo_for_light_bg') or brand.get('logo_url') or ''}
Logo dark bg path: {brand.get('logo_for_dark_bg') or brand.get('logo_for_light_bg') or ''}

Design style: {style.get('name')}
Tokens:
{tokens}
"""


def _extract_internal_links(raw_html: str) -> list[str]:
    links: list[str] = []
    for href in re.findall(r"""href=["']([^"'#]+)["']""", raw_html, re.I):
        href = href.strip()
        if href.startswith("/en/") and href not in links:
            links.append(href)
    return links[:40]


def _build_opus_user_prompt(
    *,
    page_title: str,
    prompt: str,
    site_id: str = "thainexus",
    preserve_links: list[str] | None = None,
) -> str:
    """Topic-specific creative brief for create and redesign."""
    from lib.design_direction import format_direction_for_prompt, infer_design_direction

    direction = infer_design_direction(page_title=page_title, prompt=prompt, site_id=site_id)
    user = f"""Create a page for this request.

Page title: {page_title}
User request: {prompt}

{format_direction_for_prompt(direction)}

Build a complete, professional page for this topic. Follow the page format (INTERNAL vs LANDING) in the design direction - do not add a marketing hero unless LANDING was requested."""
    if preserve_links:
        user += "\n\nInclude these internal links with descriptive anchor text:\n" + "\n".join(
            f"- {link}" for link in preserve_links[:30]
        )
    return user


def _site_brand_name(site_id: str) -> str:
    from lib import dna

    try:
        return str(dna.load_site_dna(site_id).get("name") or "Thai Nexus")
    except Exception:
        return "Thai Nexus"


def _slug_from_title(title: str) -> str:
    slug = re.sub(r"[^a-z0-9\s-]", "", title.lower())
    slug = re.sub(r"\s+", "-", slug.strip())
    return slug[:80].strip("-") or "page"


def _infer_page_type(title: str, prompt: str) -> str:
    text = f"{title} {prompt}".lower()
    if any(w in text for w in ("hub", "destination", "by country", "index page", "all guides")):
        return "hub"
    if any(w in text for w in ("guide", "how-to", "how to", "country guide")):
        return "guide"
    if any(w in text for w in ("service", "pricing", "forwarding", "shipping", "mailbox", "plugin")):
        return "service"
    return "standard"


def _guess_focus_keyword(page_title: str, prompt: str, html: str) -> str:
    plain = strip_tags(html).lower()
    prompt_line = (prompt or "").strip().split("\n")[0].strip()
    if 2 <= len(prompt_line.split()) <= 8 and prompt_line.lower() in plain:
        return prompt_line
    for candidate in (page_title.strip(),):
        words = candidate.lower()
        if 3 <= len(words.split()) <= 8 and words in plain:
            return candidate.strip()
    h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
    if h1:
        h1_text = strip_tags(h1.group(1)).strip()
        if h1_text:
            parts = h1_text.split()
            if len(parts) > 8:
                return " ".join(parts[:6])
            return h1_text
    return page_title.strip()[:60]


def _first_meta_or_lead(html: str, *, max_len: int = 160) -> str:
    desc = re.search(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)["\']', html, re.I)
    if desc:
        return desc.group(1).strip()[:max_len]
    lead = re.search(r'<p[^>]*class=["\'][^"\']*lead[^"\']*["\'][^>]*>(.*?)</p>', html, re.I | re.S)
    if lead:
        text = strip_tags(lead.group(1)).strip()
        if text:
            return text[:max_len]
    intro = re.search(
        r'data-section=["\'](?:page-header|intro)["\'][^>]*>.*?<p\b[^>]*>(.*?)</p>',
        html,
        re.I | re.S,
    )
    if intro:
        text = strip_tags(intro.group(1)).strip()
        if text:
            return text[:max_len]
    hero = re.search(r'data-section=["\']hero["\'][^>]*>.*?<p\b[^>]*>(.*?)</p>', html, re.I | re.S)
    if hero:
        text = strip_tags(hero.group(1)).strip()
        if text:
            return text[:max_len]
    plain = strip_tags(html)
    return plain[:max_len].rsplit(" ", 1)[0] if len(plain) > max_len else plain


def _ensure_page_seo(
    html: str,
    *,
    page_title: str,
    prompt: str,
    site_id: str,
    existing: dict[str, Any] | None = None,
) -> dict[str, str]:
    seo = {k: str(v).strip() for k, v in (existing or {}).items() if v}
    brand = _site_brand_name(site_id)
    h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
    h1_text = strip_tags(h1.group(1)).strip() if h1 else page_title

    if not seo.get("title"):
        title_tag = re.search(r"<title>([^<]+)</title>", html, re.I)
        if title_tag:
            seo["title"] = title_tag.group(1).strip()[:60]
        else:
            base = h1_text[:45].rstrip("| ")
            seo["title"] = f"{base} | {brand}"[:60]

    if not seo.get("focus_keyword"):
        seo["focus_keyword"] = _guess_focus_keyword(page_title, prompt, html)

    if not seo.get("description"):
        seo["description"] = _first_meta_or_lead(html, max_len=160)

    if len(seo.get("description", "")) < 100:
        try:
            patch = call_opus_json(
                "Return ONLY JSON: {\"description\": \"120-160 char meta description with focus keyword near front\"}",
                f"Page title: {page_title}\nFocus keyword: {seo.get('focus_keyword')}\n"
                f"First 1200 chars of page:\n{strip_tags(html)[:1200]}",
            )
            if patch.get("description"):
                seo["description"] = str(patch["description"]).strip()[:160]
        except Exception:
            pass

    from lib.rankmath_optimize import optimize_for_rankmath

    brand = _site_brand_name(site_id)
    _, seo, _ = optimize_for_rankmath(
        html,
        seo,
        page_title=page_title,
        slug="",
        brand=brand,
        prompt=prompt,
    )
    return seo


def _inject_seo_head_tags(html: str, seo: dict[str, str], *, canonical_path: str = "") -> str:
    title = seo.get("title") or ""
    desc = seo.get("description") or ""
    if title and re.search(r"<title\b", html, re.I):
        html = re.sub(r"<title>[^<]*</title>", f"<title>{html_module.escape(title)}</title>", html, count=1, flags=re.I)
    elif title and "</head>" in html.lower():
        html = re.sub(r"</head>", f"<title>{html_module.escape(title)}</title>\n</head>", html, count=1, flags=re.I)

    if desc:
        if re.search(r'<meta\s+name=["\']description["\']', html, re.I):
            html = re.sub(
                r'(<meta\s+name=["\']description["\']\s+content=["\'])[^"\']*(["\'])',
                rf"\1{html_module.escape(desc, quote=True)}\2",
                html,
                count=1,
                flags=re.I,
            )
        elif re.search(r"<head\b", html, re.I):
            html = re.sub(
                r"(<head[^>]*>)",
                rf'\1\n<meta name="description" content="{html_module.escape(desc, quote=True)}">',
                html,
                count=1,
                flags=re.I,
            )

    if canonical_path and re.search(r"<head\b", html, re.I):
        if re.search(r'<link\s+rel=["\']canonical["\']', html, re.I):
            html = re.sub(
                r'(<link\s+rel=["\']canonical["\']\s+href=["\'])[^"\']*(["\'])',
                rf"\1{html_module.escape(canonical_path, quote=True)}\2",
                html,
                count=1,
                flags=re.I,
            )
        else:
            html = re.sub(
                r"(<head[^>]*>)",
                rf'\1\n<link rel="canonical" href="{html_module.escape(canonical_path, quote=True)}">',
                html,
                count=1,
                flags=re.I,
            )
    return html


def _generate_opus_page_html(
    *,
    prompt: str,
    page_title: str,
    style: dict[str, Any],
    site_dna: dict[str, Any],
    site_id: str,
    meta: dict[str, Any] | None = None,
    current_html: str = "",
) -> tuple[str, str, str, dict[str, str]]:
    """Opus full HTML - same path for create and redesign. Compose only when no API key."""
    from lib.design_direction import format_direction_for_prompt, infer_design_direction

    _load_env()
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    system = _build_opus_page_system(style, site_dna, design_direction=format_direction_for_prompt(
        infer_design_direction(page_title=page_title, prompt=prompt, site_id=site_id)
    ))
    deploy = dict((meta or {}).get("deploy") or {})
    preserve_links = _extract_internal_links(current_html) if current_html.strip() else None
    user = _build_opus_user_prompt(
        page_title=page_title, prompt=prompt, site_id=site_id, preserve_links=preserve_links
    )

    def _run_opus(user_msg: str) -> str:
        html = call_opus(system, user_msg, max_tokens=32000)
        return _postprocess_opus_html(html, site_id=site_id, title=page_title)

    if not api_key:
        plan_meta = meta or {"title": page_title, "sections": []}
        plan = _plan_redesign_stack(prompt, style, site_dna, plan_meta, current_html=current_html)
        widgets = style.get("widgets") or {}
        stack = filter_content_widget_ids(list(plan.get("sections") or []), widgets) or _default_redesign_stack(
            prompt, plan_meta, widgets
        )
        html = compose_page_html(
            style.get("tokens") or {},
            stack,
            widgets,
            title=page_title,
            site_id=site_id,
            site_name=site_dna.get("name"),
        )
        html = _apply_content_plan_to_html(html, plan.get("content") or {})
        html = strip_chrome_preserve_document(html)
        seo = _ensure_page_seo(html, page_title=page_title, prompt=prompt, site_id=site_id, existing=deploy.get("seo"))
        canonical = deploy.get("canonical_path") or (f"/en/{deploy['slug']}/" if deploy.get("slug") else "")
        html = _inject_seo_head_tags(html, seo, canonical_path=str(canonical or ""))
        return html, "compose", "Compose fallback (no ANTHROPIC_API_KEY).", seo

    try:
        html = _run_opus(user)
    except Exception as first_exc:
        retry_user = user + "\n\nReturn a complete <!DOCTYPE html> document with embedded CSS. No markdown."
        try:
            html = _run_opus(retry_user)
        except Exception as retry_exc:
            raise RuntimeError(f"Opus page generation failed: {retry_exc}") from first_exc

    seo = _ensure_page_seo(
        html,
        page_title=page_title,
        prompt=prompt,
        site_id=site_id,
        existing=deploy.get("seo"),
    )
    slug = deploy.get("slug") or _slug_from_title(page_title)
    canonical = deploy.get("canonical_path") or f"/en/{slug}/"
    html = _inject_seo_head_tags(html, seo, canonical_path=str(canonical))
    return html, "opus", f"Creative page built with {agent_config()['model_label']}.", seo


def _postprocess_opus_html(html: str, *, site_id: str, title: str) -> str:
    from lib.brand_assets import build_brand_tokens
    from lib.widgets_catalog import _google_fonts_link

    html = strip_chrome_preserve_document(html)
    brand = build_brand_tokens(site_id)

    if brand.get("logo_img") and "logo-mark" in html:
        html = re.sub(r'<span class="logo-mark">[^<]*</span>\s*', "", html, flags=re.I)

    if "<!DOCTYPE" not in html and "<html" not in html.lower():
        html = f"<!DOCTYPE html>\n{html}"

    if "fonts.googleapis.com" not in html and "</head>" in html:
        try:
            style = design_styles.get_style_for_site(site_id)
            fonts_link = _google_fonts_link(design_styles.load_style(style["id"], include_widgets=False).get("tokens") or {})
            if fonts_link:
                html = html.replace("</head>", f"{fonts_link}\n</head>", 1)
        except KeyError:
            pass

    if "<title>" not in html.lower() and "</head>" in html:
        safe_title = re.sub(r"<[^>]+>", "", title)
        html = html.replace("</head>", f"<title>{safe_title}</title>\n</head>", 1)

    from lib.targeted_page_fixes import strip_seo_boilerplate, strip_technical_pricing_copy

    html = strip_technical_pricing_copy(strip_seo_boilerplate(html))
    return html


def _build_system_prompt(style: dict[str, Any], site_dna: dict[str, Any]) -> str:
    widget_list = [
        w
        for w in design_styles.widget_catalog_summary(style["id"])
        if is_studio_content_widget(w["id"], (style.get("widgets") or {}).get(w["id"]))
    ]
    widget_summary = "\n".join(f"- {w['id']} ({w['type']}): {w['name']}" for w in widget_list)
    tokens = json.dumps(style.get("tokens") or {}, indent=2)
    playbook = load_playbook(site_dna.get("site_id") or "thainexus")
    return f"""You are a premium Dribbble-level web designer building flat, enterprise-grade HTML page templates.

{playbook}

Rules:
- Output ONE complete self-contained HTML document only. No markdown fences.
- Use flat solid colors from tokens only. No gradients, glow, or glass effects.
- {STUDIO_CHROME_NOTICE}
- Never include nav, site header, or footer sections in the HTML.
- Every major content section needs data-section attribute (hero, offerings, trust, faq, cta, etc.).
- Mark widgets with data-widget="{{id}}" when using library components.
- Typography and colors MUST use the design style tokens below.
- Write specific copy for the site industry - never lorem ipsum.
- Include responsive CSS with @media (max-width: 768px) stacking.
- Minimum sections: compact page-header (or intro), two content sections, FAQ or trust band, cta. No nav or footer. No marketing hero unless user asked for a landing page.
- Desktop-first design at 1440px container width.

Site: {site_dna.get('name')} ({site_dna.get('site_id')})
Brand voice: {site_dna.get('brand_voice') or 'Professional'}
Logo for light backgrounds (white sections): {(site_dna.get('brand') or {}).get('logo_for_light_bg') or 'upload in Site DNA'}
Logo for dark backgrounds (colored hero bands): {(site_dna.get('brand') or {}).get('logo_for_dark_bg') or 'upload in Site DNA'}
All logo variants: {(site_dna.get('brand') or {}).get('logo_variants_json') or '[]'}
Rules: use logo_for_light_bg img on light/white bands; logo_for_dark_bg on dark/colored bands. Never placeholder text or random initials when logos exist.

Design style: {style.get('name')}
Tokens:
{tokens}

Available widgets (prefer these patterns):
{widget_summary}
"""


def call_opus_text(system: str, user: str, *, max_tokens: int = 16000) -> str:
    _load_env()
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in .env")

    cfg = agent_config()
    payload = {
        "model": cfg["model"],
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    timeout = 600 if max_tokens > 20000 else 180
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Anthropic API error {exc.code}: {body[:500]}") from exc

    blocks = data.get("content") or []
    return "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()


def call_opus_json(system: str, user: str) -> dict[str, Any]:
    raw = call_opus_text(system, user, max_tokens=8000)
    return _extract_json(raw)


def call_opus(system: str, user: str, *, max_tokens: int = 32000) -> str:
    text = call_opus_text(system, user, max_tokens=max_tokens)
    if text.startswith("```"):
        text = re.sub(r"^```(?:html)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    if "<!DOCTYPE" not in text and "<html" not in text.lower():
        raise RuntimeError("Agent did not return valid HTML")
    return text


def _compose_from_prompt(
    prompt: str,
    style: dict[str, Any],
    site_id: str,
    site_name: str | None = None,
    *,
    page_title: str = "",
) -> str:
    """Rule-based fallback when no API key."""
    from lib.design_direction import infer_page_format

    p = prompt.lower()
    widgets = style.get("widgets") or {}
    tokens = style.get("tokens") or {}
    landing = infer_page_format(page_title=page_title or prompt[:60], prompt=prompt) == "landing"
    if landing:
        stack = ["section-hero-centered"]
        if any(w in p for w in ("b2b", "procurement", "sourcing", "logistics", "shipping")):
            stack = ["section-hero-split", "section-split-text-image", "section-timeline-steps"]
    else:
        stack = ["section-split-text-image", "section-card-grid-3"]
        if any(w in p for w in ("b2b", "procurement", "sourcing", "logistics", "shipping", "forwarding")):
            stack = ["section-split-text-image", "section-timeline-steps", "section-card-grid-3"]
    if "pricing" in p:
        stack.append("section-pricing-table")
    elif landing:
        stack.append("section-card-grid-3")
    if "faq" in p or "guide" in p:
        stack.append("section-faq-accordion")
    elif landing:
        stack.append("section-stat-row")
    stack.extend(["section-cta-band"])
    stack = filter_content_widget_ids(stack, widgets)
    title = page_title or (prompt[:60] if prompt else f"{site_id} page")
    return compose_page_html(tokens, stack, widgets, title=title, site_id=site_id, site_name=site_name)


def _guess_sections(html: str) -> list[str]:
    found = re.findall(r'data-section="([^"]+)"', html)
    seen: list[str] = []
    for s in found:
        if s not in seen:
            seen.append(s)
    return seen or ["page-header", "offerings", "cta"]


_WIDGET_BLOCK_RE = re.compile(
    r"(<(?:section|header|footer)\b[^>]*\bdata-widget=\"([^\"]+)\"[^>]*>)(.*?)(</(?:section|header|footer)>)",
    re.DOTALL | re.IGNORECASE,
)


def _extract_visible_text_brief(raw_html: str, limit: int = 2800) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", "", raw_html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style\b[^>]*>.*?</style>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _replace_first_tag_inner(fragment: str, tag: str, *, class_name: str | None, new_text: str) -> str:
    if not new_text:
        return fragment
    safe = html_module.escape(new_text)
    if class_name:
        pattern = rf"(<{tag}\b[^>]*\bclass=\"[^\"]*\b{re.escape(class_name)}\b[^\"]*\"[^>]*>)(.*?)(</{tag}>)"
    else:
        pattern = rf"(<{tag}\b[^>]*>)(.*?)(</{tag}>)"
    return re.sub(pattern, rf"\g<1>{safe}\g<3>", fragment, count=1, flags=re.IGNORECASE | re.DOTALL)


def _replace_btn_text(fragment: str, new_text: str) -> str:
    if not new_text:
        return fragment
    safe = html_module.escape(new_text)
    return re.sub(
        r'(<a\b[^>]*\bclass="[^"]*\bbtn\b[^"]*"[^>]*>)(.*?)(</a>)',
        rf"\g<1>{safe}\g<3>",
        fragment,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )


def _apply_card_grid_content(fragment: str, cards: list[dict[str, Any]]) -> str:
    matches = list(re.finditer(r"<article\b[^>]*\bclass=\"[^\"]*\bcard\b[^\"]*\"[^>]*>.*?</article>", fragment, re.DOTALL | re.IGNORECASE))
    if not matches or not cards:
        return fragment
    out: list[str] = []
    last = 0
    for idx, match in enumerate(matches):
        if idx >= len(cards):
            break
        card = cards[idx]
        title = html_module.escape(str(card.get("title") or ""))
        body = html_module.escape(str(card.get("body") or ""))
        href = html_module.escape(str(card.get("href") or "#"), quote=True)
        block = (
            f'<article class="card"><h3><a href="{href}" style="color:inherit;text-decoration:none;">{title}</a></h3>'
            f'<p style="margin-top:10px;">{body}</p></article>'
        )
        out.append(fragment[last : match.start()])
        out.append(block)
        last = match.end()
    out.append(fragment[last:])
    return "".join(out)


def _apply_timeline_content(fragment: str, steps: list[dict[str, Any]]) -> str:
    matches = list(re.finditer(r"<li\b[^>]*>.*?</li>", fragment, re.DOTALL | re.IGNORECASE))
    if not matches or not steps:
        return fragment
    out: list[str] = []
    last = 0
    for idx, match in enumerate(matches):
        if idx >= len(steps):
            break
        step = steps[idx]
        num = idx + 1
        title = html_module.escape(str(step.get("title") or ""))
        body = html_module.escape(str(step.get("body") or ""))
        block = match.group(0)
        block = re.sub(r"(<h3\b[^>]*>)(.*?)(</h3>)", rf"\g<1>{title}\g<3>", block, count=1, flags=re.I | re.DOTALL)
        block = re.sub(
            r"(<p\b[^>]*>)(.*?)(</p>)",
            rf'\g<1>{body}\g<3>',
            block,
            count=1,
            flags=re.I | re.DOTALL,
        )
        block = re.sub(r">(\d+)<", f">{num}<", block, count=1)
        out.append(fragment[last : match.start()])
        out.append(block)
        last = match.end()
    out.append(fragment[last:])
    return "".join(out)


def _apply_stat_row_content(fragment: str, stats: list[dict[str, Any]], quote: str | None) -> str:
    stat_blocks = list(re.finditer(r"<div>\s*<h3\b[^>]*>.*?</h3>\s*<p\b[^>]*>.*?</p>\s*</div>", fragment, re.DOTALL | re.IGNORECASE))
    out = fragment
    if stats and stat_blocks:
        rebuilt: list[str] = []
        last = 0
        for idx, match in enumerate(stat_blocks):
            if idx >= len(stats):
                break
            stat = stats[idx]
            value = html_module.escape(str(stat.get("value") or ""))
            label = html_module.escape(str(stat.get("label") or ""))
            block = f"<div><h3>{value}</h3><p style=\"font-size:14px;margin-top:6px;\">{label}</p></div>"
            rebuilt.append(out[last : match.start()])
            rebuilt.append(block)
            last = match.end()
        rebuilt.append(out[last:])
        out = "".join(rebuilt)
    if quote:
        safe = html_module.escape(quote)
        out = re.sub(
            r"(<blockquote\b[^>]*>\s*<p\b[^>]*>)(.*?)(</p>)",
            rf"\g<1>&ldquo;{safe}&rdquo;\g<3>",
            out,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    return out


def _apply_faq_content(fragment: str, items: list[dict[str, Any]]) -> str:
    matches = list(re.finditer(r"<details\b[^>]*>.*?</details>", fragment, re.DOTALL | re.IGNORECASE))
    if not matches or not items:
        return fragment
    out: list[str] = []
    last = 0
    for idx, match in enumerate(matches):
        if idx >= len(items):
            break
        item = items[idx]
        q = html_module.escape(str(item.get("q") or item.get("question") or ""))
        a = html_module.escape(str(item.get("a") or item.get("answer") or ""))
        open_attr = " open" if idx == 0 else ""
        block = (
            f'<details style="border-bottom:1px solid #E5E7EB;padding:18px 0;"{open_attr}>'
            f"<summary style=\"cursor:pointer;\">{q}</summary>"
            f'<p style="margin-top:12px;">{a}</p></details>'
        )
        out.append(fragment[last : match.start()])
        out.append(block)
        last = match.end()
    out.append(fragment[last:])
    return "".join(out)


def _apply_widget_content(fragment: str, widget_id: str, content: dict[str, Any]) -> str:
    out = fragment
    if content.get("label"):
        out = _replace_first_tag_inner(out, "p", class_name="label", new_text=str(content["label"]))
    if content.get("headline"):
        out = _replace_first_tag_inner(out, "h1", class_name=None, new_text=str(content["headline"]))
    if content.get("title"):
        out = _replace_first_tag_inner(out, "h2", class_name=None, new_text=str(content["title"]))
    if content.get("lead"):
        out = _replace_first_tag_inner(out, "p", class_name=None, new_text=str(content["lead"]))
    if content.get("body"):
        # split band: second paragraph after h2
        out = re.sub(
            r"(<h2\b[^>]*>.*?</h2>\s*<p\b[^>]*>)(.*?)(</p>)",
            lambda m: f"{m.group(1)}{html_module.escape(str(content['body']))}{m.group(3)}",
            out,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    if content.get("cta"):
        out = _replace_btn_text(out, str(content["cta"]))
    if content.get("cards"):
        out = _apply_card_grid_content(out, list(content["cards"]))
    if content.get("steps"):
        out = _apply_timeline_content(out, list(content["steps"]))
    if content.get("stats"):
        out = _apply_stat_row_content(out, list(content["stats"]), content.get("quote"))
    if content.get("items"):
        out = _apply_faq_content(out, list(content["items"]))
    if content.get("headline") and widget_id == "section-cta-band":
        out = _replace_first_tag_inner(out, "h2", class_name=None, new_text=str(content["headline"]))
    return out


def _apply_content_plan_to_html(html: str, content_plan: dict[str, Any]) -> str:
    if not content_plan:
        return html

    def _patch_block(match: re.Match[str]) -> str:
        opening, widget_id, inner, closing = match.group(1), match.group(2), match.group(3), match.group(4)
        widget_content = content_plan.get(widget_id)
        if isinstance(widget_content, dict):
            inner = _apply_widget_content(inner, widget_id, widget_content)
        return f"{opening}{inner}{closing}"

    return _WIDGET_BLOCK_RE.sub(_patch_block, html)


def _mail_forwarding_hub_fallback_content(meta: dict[str, Any]) -> dict[str, Any]:
    title = str(meta.get("title") or "").lower()
    if "mail forwarding" not in title and "destination" not in title:
        return {}
    return {
        "section-hero-split": {
            "label": "Mail forwarding hub",
            "headline": "Mail Forwarding from Thailand by Destination",
            "lead": "Choose your country lane. Thai Nexus receives mail and parcels at Hua Hin or Bangkok, then forwards internationally with clear customs guidance.",
            "cta": "View destination guides",
        },
        "section-logo-strip": {},
        "section-split-text-image": {
            "label": "Thai Forwarding Hub",
            "headline": "One hub for every destination lane",
            "body": "This page links every published country guide. Start with the mail forwarding service pillar, then open the lane that matches where you need post and parcels delivered.",
            "cta": "Mail forwarding service",
        },
        "section-timeline-steps": {
            "title": "How destination forwarding works",
            "steps": [
                {"title": "Get your Thai address", "body": "Rent a mailbox at Hua Hin or Bangkok and use it for local and international deliveries."},
                {"title": "We receive and scan", "body": "Incoming mail is logged, photographed on request, and stored securely until you approve forwarding."},
                {"title": "Forward to your country", "body": "We consolidate, declare, and ship with tracked carriers. Lanes differ by customs rules - each guide explains yours."},
            ],
        },
        "section-card-grid-3": {
            "title": "Choose your destination",
            "subtitle": "Published lane guides with customs notes, timelines, and pricing pointers.",
            "cards": [
                {
                    "title": "USA",
                    "body": "Mail forwarding Thailand to USA - duties, carriers, and consolidation tips.",
                    "href": "/en/mail-forwarding-thailand-to-usa/",
                },
                {
                    "title": "United Kingdom",
                    "body": "Royal Mail and courier lanes from Bangkok with VAT and de minimis notes.",
                    "href": "/en/mail-forwarding-thailand-to-the-united-kingdom/",
                },
                {
                    "title": "More destinations",
                    "body": "See the mail forwarding service page for pricing and open a lane request with our team.",
                    "href": "/en/thailand-mail-forwarding-service/",
                },
            ],
        },
        "section-stat-row": {
            "title": "Why expats and remote operators choose Thai Nexus",
            "stats": [
                {"value": "2", "label": "Logistics hubs - Hua Hin and Bangkok"},
                {"value": "24h", "label": "Typical scan turnaround on business days"},
                {"value": "3,200+", "label": "Clients served across forwarding and shipping"},
            ],
            "quote": "They handled my post from Hua Hin to the UK without the customs surprises I had with other forwarders.",
        },
        "section-faq-accordion": {
            "title": "Mail forwarding hub FAQ",
            "items": [
                {
                    "q": "Where is mail received in Thailand?",
                    "a": "At our Hua Hin flagship logistics hub or Bangkok Inthamara branch. Both accept mailbox and forwarding clients.",
                },
                {
                    "q": "How is this hub different from the main mail forwarding page?",
                    "a": "The service page at /en/thailand-mail-forwarding-service/ explains signup and pricing. This hub helps you pick the right country guide.",
                },
                {
                    "q": "Can I forward to multiple countries?",
                    "a": "Yes. Each shipment is declared for the destination country. Read the lane guide for prohibited items and duty thresholds.",
                },
            ],
        },
        "section-cta-band": {
            "headline": "Ready to forward from Thailand?",
            "lead": "Open your mailbox at Hua Hin or Bangkok, then choose the destination guide that matches your delivery country.",
            "cta": "View mailbox pricing",
        },
    }


def _default_redesign_stack(prompt: str, meta: dict[str, Any], widgets: dict[str, Any]) -> list[str]:
    from lib.design_direction import infer_page_format

    p = (prompt or "").lower()
    title = str(meta.get("title") or "")
    landing = infer_page_format(page_title=title, prompt=prompt) == "landing"
    if landing:
        stack = ["section-hero-split", "section-split-text-image", "section-card-grid-3"]
        if any(w in p for w in ("hub", "index", "destination", "countries")):
            stack = [
                "section-hero-split",
                "section-logo-strip",
                "section-split-text-image",
                "section-card-grid-3",
                "section-timeline-steps",
                "section-faq-accordion",
            ]
        elif any(w in p for w in ("b2b", "procurement", "sourcing", "logistics", "shipping", "forwarding", "mail")):
            stack = ["section-hero-split", "section-split-text-image", "section-timeline-steps", "section-card-grid-3"]
    else:
        stack = ["section-split-text-image", "section-card-grid-3"]
        if any(w in p for w in ("hub", "index", "destination", "countries")):
            stack = ["section-split-text-image", "section-card-grid-3", "section-faq-accordion"]
        elif any(w in p for w in ("b2b", "procurement", "sourcing", "logistics", "shipping", "forwarding", "mail")):
            stack = ["section-split-text-image", "section-timeline-steps", "section-card-grid-3"]
    if "pricing" in p:
        stack.append("section-pricing-table")
    if "faq" in p or "guide" in p:
        if "section-faq-accordion" not in stack:
            stack.append("section-faq-accordion")
    elif landing and "section-stat-row" not in stack:
        stack.append("section-stat-row")
    stack.append("section-cta-band")
    existing = meta.get("sections") or []
    if existing and not any(w in p for w in ("rebuild", "redesign", "dna", "style")):
        mapped = [f"section-{s}" if not str(s).startswith("section-") else str(s) for s in existing]
        stack = mapped + ["section-cta-band"]
    return filter_content_widget_ids(stack, widgets)


def _plan_redesign_stack(
    prompt: str,
    style: dict[str, Any],
    site_dna: dict[str, Any],
    meta: dict[str, Any],
    *,
    current_html: str = "",
) -> dict[str, Any]:
    widget_list = [
        w
        for w in design_styles.widget_catalog_summary(style["id"])
        if is_studio_content_widget(w["id"], (style.get("widgets") or {}).get(w["id"]))
    ]
    widget_summary = "\n".join(f"- {w['id']} ({w['type']}): {w['name']}" for w in widget_list)
    editable = site_dna.get("editable") or {}
    deploy = meta.get("deploy") or {}
    page_brief = _extract_visible_text_brief(current_html)
    playbook = load_playbook(site_dna.get("site_id") or "thainexus")[:12000]
    system = """You plan marketing page layouts using a fixed widget library and write final on-brand copy.

Return ONLY valid JSON (no markdown):
{
  "summary": "1-3 friendly sentences explaining the new layout for a non-technical user",
  "sections": ["widget-id-from-catalog", "..."],
  "title": "optional page title",
  "content": {
    "widget-id": {
      "label": "eyebrow",
      "headline": "H1 text",
      "title": "section H2",
      "lead": "intro paragraph",
      "body": "body paragraph for split bands",
      "cta": "primary button label",
      "cards": [{"title":"...", "body":"...", "href":"/en/..."}],
      "steps": [{"title":"...", "body":"..."}],
      "stats": [{"value":"...", "label":"..."}],
      "quote": "optional testimonial sentence",
      "items": [{"q":"...", "a":"..."}]
    }
  }
}

Rules:
- sections must use 5-9 widget ids from the catalog list only
- typical flow: page-header or split band, overview, card grid or timeline, stats or FAQ, CTA band (skip hero widgets unless landing page)
- match the user request, site industry, brand voice, and existing page topic
- content must be specific to the page - never lorem ipsum or placeholder widget defaults
- include internal links in card hrefs where relevant (/en/ paths)
- logistics pages: mention Hua Hin and Bangkok where accurate
- never include nav, header, or footer widgets
- never use em dashes"""

    user = f"""Site: {site_dna.get('name')} ({site_dna.get('site_id')})
Brand voice: {editable.get('brand_voice', '')[:800]}
Current page title: {meta.get('title')}
Canonical path: {deploy.get('canonical_path') or deploy.get('live_url') or ''}
Current sections: {", ".join(meta.get("sections") or [])}
Design style: {style.get('name')} ({style.get('id')})
User redesign request: {prompt}

Current page text (for topic context):
{page_brief or '(new page)'}

Staff playbook excerpt:
{playbook}

Widget catalog:
{widget_summary}"""

    fallback_sections = _default_redesign_stack(prompt, meta, style.get("widgets") or {})
    fallback_content = _mail_forwarding_hub_fallback_content(meta)
    try:
        plan = call_opus_json(system, user)
        if isinstance(plan.get("sections"), list) and plan["sections"]:
            if not plan.get("content") and fallback_content:
                plan["content"] = fallback_content
            return plan
    except Exception:
        pass
    return {
        "summary": f"Rebuilt using {style.get('name')} design system widgets and site DNA.",
        "sections": fallback_sections,
        "content": fallback_content,
    }


def create_from_prompt(
    *,
    prompt: str,
    site_id: str,
    style_id: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    from lib import dna

    _require_opus()
    style = design_styles.load_style(style_id) if style_id else design_styles.get_style_for_site(site_id)
    site_dna = dna.load_site_dna(site_id)
    cfg = agent_config()
    page_title = str(title or prompt[:80] or f"{site_dna.get('name')} page")
    html, engine, summary_note, seo = _generate_opus_page_html(
        prompt=prompt,
        page_title=page_title,
        style=style,
        site_dna=site_dna,
        site_id=site_id,
    )
    message = (
        f"Designed with {cfg['model_label']} and {style.get('name')}"
        if engine == "opus"
        else f"Compose fallback - {summary_note}"
    )

    sections = filter_section_names(_guess_sections(html))
    slug = _slug_from_title(page_title)
    page_type = _infer_page_type(page_title, prompt)
    meta = templates.create_template(
        title=page_title,
        site_id=site_id,
        preview_html=html,
        status="draft",
        sections=sections,
        notes=f"Created by studio agent ({engine}). Style: {style['id']}. Prompt: {prompt[:200]}",
        palette={k: v for k, v in (style.get("tokens") or {}).get("color", {}).items() if isinstance(v, str)},
        template_id=None,
    )
    meta["style_id"] = style["id"]
    meta["agent_engine"] = engine
    meta["deploy"] = {
        "page_mode": "new",
        "page_type": page_type,
        "slug": slug,
        "canonical_path": f"/en/{slug}/",
        "seo": seo,
    }
    if summary_note:
        meta["notes"] = (meta.get("notes") or "") + f"\n{summary_note}"
    templates.save_meta(meta["id"], meta)
    return {
        "template_id": meta["id"],
        "template": meta,
        "engine": engine,
        "message": message,
        "style_id": style["id"],
        "model": cfg["model"],
    }


def redesign_shot_with_opus(*, template_id: str, prompt: str) -> dict[str, Any]:
    """Full creative redesign: Claude Opus writes new HTML like the logos reference page."""
    from lib import dna, seo_gate

    meta = templates.load_meta(template_id)
    site_id = meta["site_id"]
    style_id = meta.get("style_id")
    style = design_styles.load_style(style_id) if style_id else design_styles.get_style_for_site(site_id)
    site_dna = dna.load_site_dna(site_id)
    cfg = agent_config()

    current_html = templates.load_preview_html(template_id)
    templates.save_revision(template_id, current_html, note=f"Before Opus redesign: {prompt[:120]}", actor="Agent")

    deploy = dict(meta.get("deploy") or {})
    was_elementor = deploy.get("preview_mode") == "elementor" or "studio-elementor-import" in current_html
    page_title = str(meta.get("title") or "Page")
    seo = dict(deploy.get("seo") or {})
    gate_before = seo_gate.gate_from_template_meta({**meta, "id": template_id}, current_html).to_dict()

    html, engine, _summary_note, seo_generated = _generate_opus_page_html(
        prompt=prompt,
        page_title=page_title,
        style=style,
        site_dna=site_dna,
        site_id=site_id,
        meta=meta,
        current_html=current_html,
    )
    seo = {**seo, **seo_generated}
    sections = filter_section_names(_guess_sections(html))
    templates.save_preview_html(template_id, html, snapshot_revision=False)

    deploy["preview_mode"] = "studio"
    deploy["preview_dirty"] = True
    deploy["redesigned_from_elementor"] = was_elementor
    deploy["seo"] = seo
    if not deploy.get("slug"):
        deploy["slug"] = _slug_from_title(page_title)
    if not deploy.get("canonical_path"):
        deploy["canonical_path"] = f"/en/{deploy['slug']}/"
    if not deploy.get("page_type") or deploy.get("page_type") == "standard":
        deploy["page_type"] = _infer_page_type(page_title, prompt)
    meta["sections"] = sections
    meta["deploy"] = deploy
    meta["agent_engine"] = engine
    engine_label = "Opus redesign" if engine == "opus" else "Compose redesign"
    meta["notes"] = (meta.get("notes") or "") + f"\n{engine_label}: {prompt[:200]}"
    meta["palette"] = {k: v for k, v in (style.get("tokens") or {}).get("color", {}).items() if isinstance(v, str)}
    if deploy.get("post_id"):
        meta["status"] = "review"
    elif meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_meta(template_id, meta)

    gate_after = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    rankmath_result = None
    rankmath_error = ""
    if deploy.get("post_id"):
        try:
            from lib.deploy import apply_rankmath_for_shot

            rankmath_result = apply_rankmath_for_shot(template_id, seo)
        except Exception as exc:
            rankmath_error = str(exc)

    engine_label = cfg["model_label"] if engine == "opus" else "compose fallback"
    summary = (
        f"Redesigned with {engine_label}: {len(sections)} sections "
        f"({', '.join(sections[:6])}{'…' if len(sections) > 6 else ''}). "
        f"SEO {gate_before.get('estimated_score')} -> {gate_after.get('estimated_score')}."
    )
    if was_elementor:
        summary += " Previous Elementor layout saved in Revisions."
    if rankmath_result:
        summary += " Rank Math synced."

    return {
        "template_id": template_id,
        "summary": summary,
        "engine": engine,
        "model": cfg["model"],
        "sections": sections,
        "seo_gate_before": gate_before,
        "seo_gate_after": gate_after,
        "rankmath": rankmath_result,
        "rankmath_error": rankmath_error or None,
        "template": {**meta, "comments": templates.load_comments(template_id)},
    }


def _require_opus() -> None:
    import os

    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise ValueError("ANTHROPIC_API_KEY is required for AI edits. Add it to .env.")


def edit_style_from_prompt(*, style_id: str, prompt: str) -> dict[str, Any]:
    _require_opus()
    style = design_styles.load_style(style_id)
    cfg = agent_config()
    widget_names = ", ".join(w.get("name", k) for k, w in (style.get("widgets") or {}).items())
    tokens = design_styles.normalize_style_tokens(style.get("tokens") or {})
    color_keys = ", ".join(sorted((tokens.get("color") or {}).keys()))
    color_labels = tokens.get("color_labels") or {}

    system = """You help non-technical users edit website design styles. They describe changes in plain English.

Return ONLY valid JSON (no markdown) with this shape:
{
  "summary": "1-3 friendly sentences explaining what you changed, no jargon",
  "name": "optional new style name",
  "description": "optional new description",
  "tokens": {
    "color": { "token_key": "#RRGGBB only - hex strings, never nested objects" },
    "color_labels": { "token_key": "Human-readable display name" },
    "font": {}, "radius": {}, "space": {}, "type": {}
  },
  "color_renames": { "old_token_key": "new_token_key" },
  "widget_updates": { "widget-id": { "name", "description" } }
}

Rules:
- tokens.color values MUST be hex color strings (#RRGGBB). Never put labels or objects inside tokens.color.
- When the user wants friendlier color names or labels, update tokens.color_labels (e.g. brand -> "Primary Purple").
- When the user wants to rename a token key itself (brand -> primary), use color_renames AND keep hex in tokens.color under the new key.
- Merge tokens intelligently; keep hex colors valid.
- Prefer updating color.brand, color.body, color.surface, font headings, type h1/h2 when user mentions look and feel.
- Do not remove widgets. Do not output HTML unless user explicitly asks to change button label text inside a widget html field.
- summary must be warm and clear for someone with no technical knowledge."""

    user = f"""Design style: {style.get("name")} ({style_id})
Description: {style.get("description", "")}
Color token keys: {color_keys}
Current color labels: {json.dumps(color_labels, indent=2)}
Current tokens: {json.dumps(tokens, indent=2)}
Widgets available: {widget_names}

User request: {prompt}"""

    patch = call_opus_json(system, user)
    meta = design_styles.load_style(style_id, include_widgets=False)
    meta["tokens"] = design_styles.normalize_style_tokens(meta.get("tokens") or {})
    if patch.get("name"):
        meta["name"] = str(patch["name"])
    if patch.get("description"):
        meta["description"] = str(patch["description"])
    if patch.get("tokens"):
        meta["tokens"] = _deep_merge(meta.get("tokens") or {}, patch["tokens"])
    if patch.get("color_renames"):
        meta["tokens"] = design_styles.apply_color_renames(meta.get("tokens") or {}, patch["color_renames"])
    meta["tokens"] = design_styles.normalize_style_tokens(meta.get("tokens") or {})
    design_styles.save_style(style_id, meta)

    widgets = style.get("widgets") or {}
    for wid, partial in (patch.get("widget_updates") or {}).items():
        if wid in widgets and isinstance(partial, dict):
            widgets[wid] = _deep_merge(dict(widgets[wid]), partial)
    if patch.get("widget_updates"):
        design_styles.save_widgets(style_id, widgets)

    return {
        "style_id": style_id,
        "summary": patch.get("summary") or "Design style updated.",
        "style": design_styles.load_style(style_id),
        "engine": "opus",
        "model": cfg["model"],
    }


def edit_dna_from_prompt(*, site_id: str, prompt: str, sync_to_site_files: bool = True) -> dict[str, Any]:
    _require_opus()
    from lib import dna

    current = dna.load_site_dna(site_id)
    cfg = agent_config()
    ed = current.get("editable") or {}

    system = """You help non-technical users edit website brand DNA (voice, colors, typography).

Return ONLY valid JSON (no markdown):
{
  "summary": "1-3 friendly sentences explaining what you changed",
  "brand_voice": "optional new brand voice paragraph",
  "container_width_px": optional number,
  "studio_notes": "optional internal note",
  "system_colors": optional array of {id, title, hex, global_ref optional},
  "custom_colors": optional array of {id or title, hex, use optional},
  "hardcoded_surfaces": optional object like section_mint, card_border,
  "typography": optional object of rule name to description string
}

Rules:
- Only include fields that should change.
- When user mentions colors, update system_colors/custom_colors/hardcoded_surfaces with valid hex.
- brand_voice should match the site's industry tone.
- summary must be plain English for non-technical users."""

    user = f"""Site: {current.get("name")} ({site_id})
URL: {current.get("url")}
Current brand voice: {ed.get("brand_voice", "")}
Container width: {ed.get("container_width_px")}
Palette summary: {json.dumps(current.get("palette") or {}, indent=2)}
Typography: {json.dumps(ed.get("typography") or {}, indent=2)}

User request: {prompt}"""

    patch = call_opus_json(system, user)
    payload: dict[str, Any] = {"sync_to_site_files": sync_to_site_files}
    for key in (
        "brand_voice",
        "container_width_px",
        "studio_notes",
        "system_colors",
        "custom_colors",
        "hardcoded_surfaces",
        "typography",
    ):
        if key in patch:
            payload[key] = patch[key]

    saved = dna.save_site_dna(site_id, payload, sync_to_site_files=sync_to_site_files)
    return {
        "site_id": site_id,
        "summary": patch.get("summary") or "Site DNA updated.",
        "dna": saved,
        "engine": "opus",
        "model": cfg["model"],
    }


def edit_shot_from_prompt(*, template_id: str, prompt: str) -> dict[str, Any]:
    """Edit a shot: surgical/targeted by default; full Opus redesign only when explicitly requested."""
    meta = templates.load_meta(template_id)
    _require_opus()
    intent = shot_refine.resolve_edit_intent(prompt, meta)

    if intent == "widget_rebuild":
        result = _rebuild_shot_from_widgets(template_id=template_id, prompt=prompt)
        result["intent"] = intent
        return result
    if intent == "full_redesign":
        result = redesign_shot_with_opus(template_id=template_id, prompt=prompt)
        result["intent"] = intent
        return result
    if intent == "elementor_design":
        result = shot_refine.refine_shot_for_design(
            template_id=template_id,
            prompt=prompt,
            call_opus_json=call_opus_json,
        )
        result["intent"] = intent
        return result
    if intent == "elementor_seo":
        result = shot_refine.refine_shot_for_seo(
            template_id=template_id,
            prompt=prompt,
            call_opus_json=call_opus_json,
        )
        result["intent"] = intent
        return result

    result = shot_refine.refine_shot_targeted(
        template_id=template_id,
        prompt=prompt,
        call_opus_json=call_opus_json,
    )
    result.setdefault("intent", "targeted")
    return result


def _rebuild_shot_from_widgets(*, template_id: str, prompt: str) -> dict[str, Any]:
    """Full rebuild using design style widget library (destructive for imported pages)."""
    import os
    from lib import dna

    meta = templates.load_meta(template_id)
    site_id = meta["site_id"]
    style_id = meta.get("style_id")
    style = design_styles.load_style(style_id) if style_id else design_styles.get_style_for_site(site_id)
    site_dna = dna.load_site_dna(site_id)
    current_html = templates.load_preview_html(template_id)
    templates.save_revision(template_id, current_html, note=f"Before redesign: {prompt[:120]}", actor="Agent")
    cfg = agent_config()
    has_api_key = bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())

    deploy = dict(meta.get("deploy") or {})
    was_elementor = deploy.get("preview_mode") == "elementor" or "studio-elementor-import" in current_html

    plan = _plan_redesign_stack(prompt, style, site_dna, meta, current_html=current_html)
    widgets = style.get("widgets") or {}
    stack = filter_content_widget_ids(list(plan.get("sections") or []), widgets)
    if not stack:
        stack = _default_redesign_stack(prompt, meta, widgets)

    page_title = str(plan.get("title") or meta.get("title") or "Page")
    html = compose_page_html(
        style.get("tokens") or {},
        stack,
        widgets,
        title=page_title,
        site_id=site_id,
        site_name=site_dna.get("name"),
    )
    content_plan = plan.get("content") or _mail_forwarding_hub_fallback_content(meta)
    html = _apply_content_plan_to_html(html, content_plan)
    html = strip_chrome_preserve_document(html)
    sections = filter_section_names(_guess_sections(html))
    templates.save_preview_html(template_id, html, snapshot_revision=False)

    meta["sections"] = sections
    meta["notes"] = (meta.get("notes") or "") + f"\nRedesign: {prompt[:200]}"
    meta["agent_engine"] = "compose-redesign"
    if was_elementor:
        deploy["preview_mode"] = "studio"
        deploy["redesigned_from_elementor"] = True
        meta["deploy"] = deploy
    if meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_meta(template_id, meta)

    summary = str(plan.get("summary") or f"Rebuilt with {len(sections)} sections using {style.get('name')}.")
    if not has_api_key:
        summary += " Used local compose fallback (add ANTHROPIC_API_KEY for Claude-planned copy)."
    if was_elementor:
        summary += " Previous Elementor layout is in revision history if you need to restore it."

    return {
        "template_id": template_id,
        "summary": summary,
        "template": {**meta, "comments": templates.load_comments(template_id)},
        "engine": "compose-redesign",
        "model": cfg["model"],
    }
