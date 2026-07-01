"""Enterprise widget library seeds for design styles."""

from __future__ import annotations

import re
from typing import Any

BOOTYCENTER_TOKENS: dict[str, Any] = {
    "color": {
        "brand": "#FF0080",
        "ink": "#111827",
        "body": "#4B5563",
        "muted": "#9CA3AF",
        "bg": "#FFFFFF",
        "surface": "#F5FDEF",
        "surface_alt": "#FFFFFF",
        "border": "#E5E7EB",
        "on_brand": "#FFFFFF",
    },
    "font": {
        "heading": "Roboto Condensed, system-ui, sans-serif",
        "body": "Open Sans, system-ui, sans-serif",
        "accent": "ABeeZee, system-ui, sans-serif",
    },
    "radius": {"sm": "6px", "md": "10px", "lg": "16px", "pill": "999px"},
    "space": {"section_y": "80px", "section_x": "24px", "container": "1400px"},
    "type": {
        "h1": "56px",
        "h2": "40px",
        "h3": "20px",
        "body": "18px",
        "small": "14px",
    },
}

THAINEXUS_TOKENS: dict[str, Any] = {
    "color": {
        "brand": "#272262",
        "accent": "#BF1E2E",
        "ink": "#272262",
        "body": "#454545",
        "muted": "#6B7280",
        "bg": "#FFFFFF",
        "surface": "#F1F4F8",
        "surface_alt": "#F9F9F9",
        "border": "#E5E7EB",
        "on_brand": "#FFFFFF",
    },
    "font": {
        "heading": "Roboto Condensed, system-ui, sans-serif",
        "body": "Open Sans, system-ui, sans-serif",
        "accent": "Roboto Condensed, system-ui, sans-serif",
    },
    "radius": {"sm": "4px", "md": "8px", "lg": "12px", "pill": "999px"},
    "space": {"section_y": "80px", "section_x": "40px", "container": "1400px"},
    "type": {
        "h1": "50px",
        "h2": "38px",
        "h3": "22px",
        "body": "16px",
        "small": "14px",
    },
}


def _base_css() -> str:
    return """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: '{{font.body}}';
  font-size: {{type.body}};
  line-height: 1.65;
  color: {{color.body}};
  background: {{color.bg}};
}
h1, h2, h3 {
  font-family: '{{font.heading}}';
  color: {{color.ink}};
  line-height: 1.15;
  font-weight: 500;
}
h1 { font-size: {{type.h1}}; }
h2 { font-size: {{type.h2}}; }
h3 { font-size: {{type.h3}}; font-family: '{{font.accent}}'; font-weight: 400; }
.wrap { max-width: {{space.container}}; margin: 0 auto; padding: 0 {{space.section_x}}; }
.label {
  font-size: {{type.small}};
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: {{color.muted}};
}
.btn {
  display: inline-flex; align-items: center; justify-content: center;
  background: {{color.brand}}; color: {{color.on_brand}};
  padding: 14px 28px; border-radius: {{radius.sm}};
  font-weight: 600; text-decoration: none; border: none; cursor: pointer;
  font-size: {{type.body}};
}
.btn:hover { filter: brightness(0.92); }
.btn-secondary {
  background: transparent; color: {{color.ink}};
  border: 1px solid {{color.border}};
}
.btn-ghost {
  background: transparent; color: {{color.brand}};
  border: 1px solid {{color.brand}};
}
section { padding: {{space.section_y}} {{space.section_x}}; }
.card {
  background: {{color.surface_alt}};
  border: 1px solid {{color.border}};
  border-radius: {{radius.md}};
  padding: 28px;
}
.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 24px;
  margin-top: 32px;
}
@media (max-width: 768px) {
  h1 { font-size: calc({{type.h1}} * 0.65); }
  h2 { font-size: calc({{type.h2}} * 0.75); }
  .grid-3 { grid-template-columns: 1fr; }
}
"""


def _shared_widgets() -> dict[str, Any]:
    return {
        "button-primary": {
            "type": "button",
            "name": "Primary CTA Button",
            "description": "Solid brand fill. Main conversion action.",
            "html": '<a class="btn" href="#" data-widget="button-primary">Get started</a>',
            "css": "",
            "elementor_map": "el_btn_primary",
        },
        "button-secondary": {
            "type": "button",
            "name": "Secondary Outline Button",
            "description": "Neutral outline for secondary actions.",
            "html": '<a class="btn btn-secondary" href="#" data-widget="button-secondary">Learn more</a>',
            "css": "",
            "elementor_map": "el_btn_secondary",
        },
        "button-ghost": {
            "type": "button",
            "name": "Ghost Brand Button",
            "description": "Transparent with brand border.",
            "html": '<a class="btn btn-ghost" href="#" data-widget="button-ghost">View details</a>',
            "css": "",
            "elementor_map": "el_btn_ghost",
        },
        "nav-standard": {
            "type": "navigation",
            "name": "Standard Navigation Bar",
            "description": "Logo left, links center-right, CTA button. Elementor site template only - not used in studio shots.",
            "studio_chrome": True,
            "html": """
<nav data-section="nav" data-widget="nav-standard" style="display:flex;align-items:center;justify-content:space-between;padding:20px {{space.section_x}};border-bottom:1px solid {{color.border}};">
  {{brand.nav_logo_html}}
  <ul style="display:flex;gap:28px;list-style:none;font-size:{{type.small}};">
    <li><a href="#" style="color:{{color.body}};text-decoration:none;">Services</a></li>
    <li><a href="#" style="color:{{color.body}};text-decoration:none;">About</a></li>
    <li><a href="#" style="color:{{color.body}};text-decoration:none;">Contact</a></li>
  </ul>
  <a class="btn" href="#" style="padding:10px 20px;font-size:{{type.small}};">Book a call</a>
</nav>""",
            "css": "",
        },
        "section-hero-centered": {
            "type": "section",
            "name": "Hero - Centered",
            "description": "Full-width band, centered H1, lead, dual CTAs.",
            "html": """
<header class="hero" data-section="hero" data-widget="section-hero-centered" style="background:{{color.surface}};text-align:center;padding:120px {{space.section_x}} 100px;">
  <div class="wrap">
    <p class="label">Category label</p>
    <h1>Headline that states the outcome</h1>
    <p style="max-width:640px;margin:20px auto 32px;">Supporting sentence that explains who you help and how, in plain language.</p>
    <div style="display:flex;gap:14px;justify-content:center;flex-wrap:wrap;">
      <a class="btn" href="#">Primary action</a>
      <a class="btn btn-secondary" href="#">Secondary action</a>
    </div>
  </div>
</header>""",
            "css": "",
        },
        "section-hero-split": {
            "type": "section",
            "name": "Hero - Split Image/Text",
            "description": "50/50 layout for service pages with photography.",
            "html": """
<section data-section="hero" data-widget="section-hero-split" style="padding:0;">
  <div style="display:grid;grid-template-columns:1fr 1fr;min-height:520px;">
    <div style="padding:80px 48px;display:flex;flex-direction:column;justify-content:center;background:{{color.surface}};">
      <p class="label">Service</p>
      <h1>Split hero with room for photography</h1>
      <p style="margin:16px 0 28px;max-width:480px;">Use on pages where the visual proof matters as much as the headline.</p>
      <a class="btn" href="#" style="align-self:flex-start;">Start here</a>
    </div>
    <div style="background:{{color.border}};min-height:320px;" aria-label="Hero image placeholder"></div>
  </div>
</section>""",
            "css": "@media (max-width:768px){ [data-widget='section-hero-split'] > div { grid-template-columns:1fr !important; } }",
        },
        "section-card-grid-3": {
            "type": "section",
            "name": "Three-Column Card Grid",
            "description": "Feature or service cards with title + body.",
            "html": """
<section data-section="offerings" data-widget="section-card-grid-3">
  <div class="wrap">
    <h2 style="text-align:center;margin-bottom:8px;">What you get</h2>
    <p style="text-align:center;max-width:560px;margin:0 auto;color:{{color.muted}};">Three clear outcomes, not feature soup.</p>
    <div class="grid-3">
      <article class="card"><h3>Outcome one</h3><p style="margin-top:10px;">Specific benefit tied to the reader job-to-be-done.</p></article>
      <article class="card"><h3>Outcome two</h3><p style="margin-top:10px;">Proof or process detail that builds trust.</p></article>
      <article class="card"><h3>Outcome three</h3><p style="margin-top:10px;">Clear next step or deliverable.</p></article>
    </div>
  </div>
</section>""",
            "css": "",
        },
        "section-stat-row": {
            "type": "section",
            "name": "Stat Proof Row",
            "description": "Three metrics on tinted band with optional quote.",
            "html": """
<section data-section="trust" data-widget="section-stat-row" style="background:{{color.surface}};">
  <div class="wrap">
    <h2 style="text-align:center;">Why clients choose us</h2>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:24px;margin-top:36px;text-align:center;">
      <div><h3>3,200+</h3><p style="font-size:{{type.small}};margin-top:6px;">Clients served</p></div>
      <div><h3>1 day</h3><p style="font-size:{{type.small}};margin-top:6px;">Typical response</p></div>
      <div><h3>98%</h3><p style="font-size:{{type.small}};margin-top:6px;">Satisfaction</p></div>
    </div>
    <blockquote style="margin-top:40px;padding:24px 28px;border-left:4px solid {{color.brand}};max-width:640px;">
      <p>"Short testimonial that sounds like a real person, not marketing copy."</p>
    </blockquote>
  </div>
</section>""",
            "css": "@media (max-width:768px){ [data-widget='section-stat-row'] .wrap > div { grid-template-columns:1fr !important; } }",
        },
        "section-faq-accordion": {
            "type": "section",
            "name": "FAQ Accordion Block",
            "description": "Accessible FAQ list for long-form pages.",
            "html": """
<section data-section="faq" data-widget="section-faq-accordion">
  <div class="wrap" style="max-width:800px;">
    <h2 style="text-align:center;margin-bottom:32px;">Common questions</h2>
    <details style="border-bottom:1px solid {{color.border}};padding:18px 0;" open>
      <summary style="cursor:pointer;font-family:'{{font.accent}}';font-size:{{type.h3}};color:{{color.ink}};">How does this work?</summary>
      <p style="margin-top:12px;">Answer with visible HTML text crawlers and readers can parse.</p>
    </details>
    <details style="border-bottom:1px solid {{color.border}};padding:18px 0;">
      <summary style="cursor:pointer;font-family:'{{font.accent}}';font-size:{{type.h3}};color:{{color.ink}};">What does it cost?</summary>
      <p style="margin-top:12px;">Transparent pricing structure without hidden fees.</p>
    </details>
    <details style="border-bottom:1px solid {{color.border}};padding:18px 0;">
      <summary style="cursor:pointer;font-family:'{{font.accent}}';font-size:{{type.h3}};color:{{color.ink}};">How fast can we start?</summary>
      <p style="margin-top:12px;">Timeline with realistic expectations.</p>
    </details>
  </div>
</section>""",
            "css": "",
            "elementor_map": "faq_accordion",
        },
        "section-cta-band": {
            "type": "section",
            "name": "Closing CTA Band",
            "description": "Final conversion block before footer.",
            "html": """
<section data-section="cta" data-widget="section-cta-band" style="text-align:center;">
  <div class="wrap">
    <h2>Ready to take the next step?</h2>
    <p style="max-width:520px;margin:16px auto 28px;">One sentence that removes friction before the click.</p>
    <a class="btn" href="#">Start now</a>
  </div>
</section>""",
            "css": "",
        },
        "section-timeline-steps": {
            "type": "section",
            "name": "Numbered Process Timeline",
            "description": "How-it-works steps for service and hub pages.",
            "html": """
<section data-section="process" data-widget="section-timeline-steps" style="background:{{color.surface}};">
  <div class="wrap">
    <h2 style="text-align:center;">How it works</h2>
    <ol style="list-style:none;margin-top:40px;display:grid;gap:20px;max-width:720px;margin-inline:auto;">
      <li style="display:grid;grid-template-columns:48px 1fr;gap:16px;align-items:start;">
        <span style="width:48px;height:48px;border-radius:50%;background:{{color.brand}};color:{{color.on_brand}};display:flex;align-items:center;justify-content:center;font-weight:700;">1</span>
        <div><h3>Submit your brief</h3><p style="margin-top:6px;">Tell us what you need and where it must land.</p></div>
      </li>
      <li style="display:grid;grid-template-columns:48px 1fr;gap:16px;align-items:start;">
        <span style="width:48px;height:48px;border-radius:50%;background:{{color.brand}};color:{{color.on_brand}};display:flex;align-items:center;justify-content:center;font-weight:700;">2</span>
        <div><h3>We execute locally</h3><p style="margin-top:6px;">On-ground team handles purchase, QC, and prep.</p></div>
      </li>
      <li style="display:grid;grid-template-columns:48px 1fr;gap:16px;align-items:start;">
        <span style="width:48px;height:48px;border-radius:50%;background:{{color.brand}};color:{{color.on_brand}};display:flex;align-items:center;justify-content:center;font-weight:700;">3</span>
        <div><h3>Ship and track</h3><p style="margin-top:6px;">Export with paperwork and live tracking until delivery.</p></div>
      </li>
    </ol>
  </div>
</section>""",
            "css": "",
        },
        "section-bento-4": {
            "type": "section",
            "name": "Bento Feature Grid",
            "description": "Four-tile asymmetric grid for premium landing pages.",
            "html": """
<section data-section="features" data-widget="section-bento-4">
  <div class="wrap">
    <h2 style="margin-bottom:28px;">Built for serious operators</h2>
    <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:18px;">
      <article class="card" style="grid-row:span 2;"><h3>Primary capability</h3><p style="margin-top:10px;">Larger tile for the lead feature with more room for copy.</p></article>
      <article class="card"><h3>Speed</h3><p style="margin-top:10px;">Short proof point.</p></article>
      <article class="card"><h3>Compliance</h3><p style="margin-top:10px;">Short proof point.</p></article>
    </div>
  </div>
</section>""",
            "css": "@media (max-width:768px){ [data-widget='section-bento-4'] .wrap > div { grid-template-columns:1fr !important; } [data-widget='section-bento-4'] .card { grid-row:span 1 !important; } }",
        },
        "section-logo-strip": {
            "type": "section",
            "name": "Logo / Trust Strip",
            "description": "Partner or certification row under hero.",
            "html": """
<section data-section="logos" data-widget="section-logo-strip" style="padding:32px {{space.section_x}};border-bottom:1px solid {{color.border}};">
  <div class="wrap" style="display:flex;align-items:center;justify-content:center;gap:40px;flex-wrap:wrap;opacity:0.7;font-size:{{type.small}};font-weight:600;color:{{color.muted}};">
    <span>TRUSTED BY</span>
    {{brand.trust_strip_html}}
  </div>
</section>""",
            "css": "",
        },
        "footer-minimal": {
            "type": "footer",
            "name": "Minimal Footer",
            "description": "Contact line + legal links. Elementor site template only - not used in studio shots.",
            "studio_chrome": True,
            "html": """
<footer data-section="footer" data-widget="footer-minimal" style="border-top:1px solid {{color.border}};padding:40px {{space.section_x}};display:flex;justify-content:space-between;flex-wrap:wrap;gap:16px;font-size:{{type.small}};">
  <div>hello@company.com · +1 555 0100</div>
  <div><a href="#" style="color:{{color.body}};">Privacy</a> · <a href="#" style="color:{{color.body}};">Terms</a></div>
</footer>""",
            "css": "footer a { text-decoration:none; }",
        },
        "section-split-text-image": {
            "type": "section",
            "name": "Split Text + Image Band",
            "description": "Alternating content band for service pages.",
            "html": """
<section data-section="overview" data-widget="section-split-text-image">
  <div class="wrap" style="display:grid;grid-template-columns:1fr 1fr;gap:48px;align-items:center;">
    <div>
      <p class="label">Overview</p>
      <h2>Explain the service in one clear band</h2>
      <p style="margin-top:16px;">Two short paragraphs with internal links and authority references where relevant.</p>
      <a class="btn" href="#" style="margin-top:24px;">Learn more</a>
    </div>
    <div style="background:{{color.surface}};border-radius:{{radius.lg}};min-height:320px;border:1px solid {{color.border}};" aria-label="Content image"></div>
  </div>
</section>""",
            "css": "@media (max-width:768px){ [data-widget='section-split-text-image'] .wrap { grid-template-columns:1fr !important; } }",
        },
        "section-pricing-table": {
            "type": "section",
            "name": "Pricing Table",
            "description": "Three-tier pricing for SaaS or service pages.",
            "html": """
<section data-section="pricing" data-widget="section-pricing-table" style="background:{{color.surface}};">
  <div class="wrap">
    <h2 style="text-align:center;">Plans that scale with you</h2>
    <div class="grid-3" style="align-items:stretch;">
      <article class="card"><h3>Starter</h3><p style="font-size:32px;font-family:'{{font.heading}}';margin:16px 0;color:{{color.ink}};">$99</p><p>Per month · sample buys and light handling.</p><a class="btn btn-secondary" href="#" style="width:100%;margin-top:20px;">Choose Starter</a></article>
      <article class="card" style="border-color:{{color.brand}};box-shadow:0 0 0 1px {{color.brand}};"><h3>Growth</h3><p style="font-size:32px;font-family:'{{font.heading}}';margin:16px 0;color:{{color.ink}};">$299</p><p>Recurring POs and dedicated coordinator.</p><a class="btn" href="#" style="width:100%;margin-top:20px;">Choose Growth</a></article>
      <article class="card"><h3>Enterprise</h3><p style="font-size:32px;font-family:'{{font.heading}}';margin:16px 0;color:{{color.ink}};">Custom</p><p>Container loads and SLA-backed ops.</p><a class="btn btn-secondary" href="#" style="width:100%;margin-top:20px;">Contact sales</a></article>
    </div>
  </div>
</section>""",
            "css": "",
        },
    }


def bootycenter_style() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    meta = {
        "name": "Booty Center Premium Flat",
        "description": "Mint bands, pink CTAs, Roboto Condensed + Open Sans. Flat, high-contrast fitness premium.",
        "created_at": "2026-06-25T12:00:00+00:00",
        "updated_at": "2026-06-25T12:00:00+00:00",
    }
    return meta, BOOTYCENTER_TOKENS, _shared_widgets()


def thainexus_style() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    meta = {
        "name": "Thai Nexus Logistics Pro",
        "description": "Purple primary, red accent, blue-gray bands. B2B logistics and sourcing pages.",
        "created_at": "2026-06-25T12:00:00+00:00",
        "updated_at": "2026-06-25T12:00:00+00:00",
    }
    widgets = _shared_widgets()
    widgets["button-accent"] = {
        "type": "button",
        "name": "Accent CTA Button",
        "description": "Secondary brand red for urgent CTAs.",
        "html": '<a class="btn" href="#" data-widget="button-accent" style="background:{{color.accent}};">Request quote</a>',
        "css": "",
        "elementor_map": "el_btn_secondary",
    }
    return meta, THAINEXUS_TOKENS, widgets


def _google_fonts_link(tokens: dict[str, Any]) -> str:
  fonts = tokens.get("font") or {}
  families: list[str] = []
  seen: set[str] = set()
  for key in ("heading", "body", "accent"):
    stack = str(fonts.get(key) or "")
    first = stack.split(",")[0].strip().strip('"').strip("'")
    if not first or first in {"system-ui", "sans-serif", "serif"}:
      continue
    slug = first.replace(" ", "+")
    if slug not in seen:
      seen.add(slug)
      families.append(slug)
  if not families:
    return ""
  query = "&".join(f"family={name}:wght@400;500;600;700" for name in families)
  return f"<link rel='stylesheet' href='https://fonts.googleapis.com/css2?{query}&display=swap'/>"


def compose_page_html(
    tokens: dict[str, Any],
    widget_ids: list[str],
    widgets: dict[str, Any],
    *,
    title: str,
    site_id: str | None = None,
    site_name: str | None = None,
) -> str:
    from lib.brand_assets import merge_style_tokens
    from lib.design_styles import render_widget_html
    from lib.page_chrome import filter_content_widget_ids

    if site_id:
        tokens = merge_style_tokens(tokens, site_id, site_name)
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/><meta name='viewport' content='width=device-width,initial-scale=1'/><title>{title}</title>"]
    parts.append(_google_fonts_link(tokens))
    parts.append(f"<style>{render_widget_html({'html': _base_css(), 'css': ''}, tokens)}</style></head><body>")
    for wid in filter_content_widget_ids(widget_ids, widgets):
        w = widgets.get(wid)
        if w:
            parts.append(render_widget_html(w, tokens))
    parts.append("</body></html>")
    return "".join(parts)


def _studio_document_has_base_css(html: str) -> bool:
    return bool(re.search(r"\.btn\s*\{", html, re.I))


def is_elementor_preview_html(html: str) -> bool:
    return "studio-elementor-import" in html or 'data-elementor-type="wp-page"' in html


def wrap_studio_preview_document(
    html: str,
    tokens: dict[str, Any],
    *,
    title: str,
    site_id: str | None = None,
    site_name: str | None = None,
) -> str:
    """Ensure studio shot HTML has design-system head CSS for iframe preview."""
    from lib.brand_assets import merge_style_tokens
    from lib.design_styles import render_widget_html
    from lib.page_chrome import strip_chrome_preserve_document

    if is_elementor_preview_html(html):
        return html
    if _studio_document_has_base_css(html):
        return strip_chrome_preserve_document(html)

    if site_id:
        tokens = merge_style_tokens(tokens, site_id, site_name)

    body_match = re.search(r"<body[^>]*>(.*)</body>", html, re.DOTALL | re.IGNORECASE)
    body_inner = body_match.group(1) if body_match else html
    body_inner = re.sub(r"^<body[^>]*>|</body>$", "", body_inner.strip(), flags=re.I).strip()

    head = (
        f"<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1'/>"
        f"<title>{title}</title>"
        f"{_google_fonts_link(tokens)}"
        f"<style>{render_widget_html({'html': _base_css(), 'css': ''}, tokens)}</style>"
        f"</head><body>"
    )
    return f"{head}{body_inner}</body></html>"


def compose_style_showcase_html(
    style_id: str,
    *,
    site_id: str | None = None,
    site_name: str | None = None,
) -> str:
    """Render every content widget in a style as a visual catalog page."""
    from lib import design_styles
    from lib.page_chrome import filter_content_widget_ids

    style = design_styles.load_style(style_id)
    widgets = style.get("widgets") or {}
    type_order = {"section": 0, "button": 1, "misc": 2, "navigation": 9, "footer": 9}
    widget_ids = sorted(
        widgets.keys(),
        key=lambda wid: (
            type_order.get((widgets[wid] or {}).get("type") or "misc", 5),
            (widgets[wid] or {}).get("name") or wid,
        ),
    )
    widget_ids = filter_content_widget_ids(widget_ids, widgets)
    title = f"{style.get('name') or style_id} - Design Style Preview"
    return compose_page_html(
        style.get("tokens") or {},
        widget_ids,
        widgets,
        title=title,
        site_id=site_id,
        site_name=site_name,
    )
