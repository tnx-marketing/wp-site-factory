"""Design agent: Claude Opus for page generation, compose fallback."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from lib import design_styles, templates
from lib.playbook import load_playbook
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


def _build_system_prompt(style: dict[str, Any], site_dna: dict[str, Any]) -> str:
    widget_list = design_styles.widget_catalog_summary(style["id"])
    widget_summary = "\n".join(f"- {w['id']} ({w['type']}): {w['name']}" for w in widget_list)
    tokens = json.dumps(style.get("tokens") or {}, indent=2)
    playbook = load_playbook(site_dna.get("site_id") or "thainexus")
    return f"""You are a premium Dribbble-level web designer building flat, enterprise-grade HTML page templates.

{playbook}

Rules:
- Output ONE complete self-contained HTML document only. No markdown fences.
- Use flat solid colors from tokens only. No gradients, glow, or glass effects.
- Every major section needs data-section attribute (nav, hero, offerings, trust, faq, cta, footer, etc.).
- Mark widgets with data-widget="{{id}}" when using library components.
- Typography and colors MUST use the design style tokens below.
- Write specific copy for the site industry - never lorem ipsum.
- Include responsive CSS with @media (max-width: 768px) stacking.
- Minimum sections: nav, hero, two content sections, trust or FAQ, cta, footer.
- Desktop-first design at 1440px container width.

Site: {site_dna.get('name')} ({site_dna.get('site_id')})
Brand voice: {site_dna.get('brand_voice') or 'Professional'}
Logo for light backgrounds (nav, white sections): {(site_dna.get('brand') or {}).get('logo_for_light_bg') or 'upload in Site DNA'}
Logo for dark backgrounds (colored hero, footer): {(site_dna.get('brand') or {}).get('logo_for_dark_bg') or 'upload in Site DNA'}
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
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Anthropic API error {exc.code}: {body[:500]}") from exc

    blocks = data.get("content") or []
    return "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()


def call_opus_json(system: str, user: str) -> dict[str, Any]:
    raw = call_opus_text(system, user, max_tokens=8000)
    return _extract_json(raw)


def call_opus(system: str, user: str) -> str:
    text = call_opus_text(system, user)
    if text.startswith("```"):
        text = re.sub(r"^```(?:html)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    if "<!DOCTYPE" not in text and "<html" not in text.lower():
        raise RuntimeError("Agent did not return valid HTML")
    return text


def _guess_sections(html: str) -> list[str]:
    found = re.findall(r'data-section="([^"]+)"', html)
    seen: list[str] = []
    for s in found:
        if s not in seen:
            seen.append(s)
    return seen or ["hero", "offerings", "cta"]


def _compose_from_prompt(prompt: str, style: dict[str, Any], site_id: str, site_name: str | None = None) -> str:
    """Rule-based fallback when no API key."""
    p = prompt.lower()
    widgets = style.get("widgets") or {}
    tokens = style.get("tokens") or {}
    stack = ["nav-standard", "section-hero-centered"]
    if any(w in p for w in ("b2b", "procurement", "sourcing", "logistics", "shipping")):
        stack = ["nav-standard", "section-hero-split", "section-split-text-image", "section-timeline-steps"]
    if "pricing" in p:
        stack.append("section-pricing-table")
    else:
        stack.append("section-card-grid-3")
    if "faq" in p or "guide" in p:
        stack.append("section-faq-accordion")
    else:
        stack.append("section-stat-row")
    stack.extend(["section-cta-band", "footer-minimal"])
    title = prompt[:60] if prompt else f"{site_id} page"
    return compose_page_html(tokens, stack, widgets, title=title, site_id=site_id, site_name=site_name)


def create_from_prompt(
    *,
    prompt: str,
    site_id: str,
    style_id: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    from lib import dna

    style = design_styles.load_style(style_id) if style_id else design_styles.get_style_for_site(site_id)
    site_dna = dna.load_site_dna(site_id)
    cfg = agent_config()
    engine = "opus"
    message = ""

    try:
        system = _build_system_prompt(style, site_dna)
        user_msg = f"Create a full page template for this brief:\n\n{prompt}\n\nSite id: {site_id}\nStyle: {style['name']}"
        html = call_opus(system, user_msg)
        message = f"Generated with {cfg['model_label']} ({cfg['model']})"
    except Exception as exc:
        if cfg["fallback"] != "compose":
            raise
        engine = "compose"
        html = _compose_from_prompt(prompt, style, site_id, site_dna.get("name"))
        message = f"Composed locally (set ANTHROPIC_API_KEY in .env for {cfg['model_label']}): {exc}"

    sections = _guess_sections(html)
    page_title = title or prompt[:80] or f"{site_dna.get('name')} page"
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
    templates.save_meta(meta["id"], meta)
    return {
        "template_id": meta["id"],
        "template": meta,
        "engine": engine,
        "message": message,
        "style_id": style["id"],
    }


def edit_style_from_prompt(*, style_id: str, prompt: str) -> dict[str, Any]:
    style = design_styles.load_style(style_id)
    cfg = agent_config()
    widget_names = ", ".join(w.get("name", k) for k, w in (style.get("widgets") or {}).items())

    system = """You help non-technical users edit website design styles. They describe changes in plain English.

Return ONLY valid JSON (no markdown) with this shape:
{
  "summary": "1-3 friendly sentences explaining what you changed, no jargon",
  "name": "optional new style name",
  "description": "optional new description",
  "tokens": { "optional partial token tree to merge - color, font, radius, space, type" },
  "color_renames": { "optional old_key to new_key map when renaming color tokens" },
  "widget_updates": { "widget-id": { "optional partial widget fields: name, description only unless user asked to change button text in html" } }
}

Rules:
- Merge tokens intelligently; keep hex colors valid (#RRGGBB).
- When renaming a color token, include color_renames (e.g. {"brand": "primary"}) so widget placeholders update.
- Prefer updating color.brand, color.body, color.surface, font headings, type h1/h2 when user mentions look and feel.
- Do not remove widgets. Do not output HTML unless user explicitly asks to change button label text inside a widget html field.
- summary must be warm and clear for someone with no technical knowledge."""

    user = f"""Design style: {style.get("name")} ({style_id})
Description: {style.get("description", "")}
Current tokens: {json.dumps(style.get("tokens") or {}, indent=2)}
Widgets available: {widget_names}

User request: {prompt}"""

    patch = call_opus_json(system, user)
    meta = design_styles.load_style(style_id, include_widgets=False)
    old_colors = (meta.get("tokens") or {}).get("color") or {}
    if patch.get("name"):
        meta["name"] = str(patch["name"])
    if patch.get("description"):
        meta["description"] = str(patch["description"])
    color_renames: dict[str, str] = {}
    if patch.get("color_renames") and isinstance(patch["color_renames"], dict):
        color_renames = {str(k): str(v) for k, v in patch["color_renames"].items()}
    if patch.get("tokens"):
        meta["tokens"] = _deep_merge(meta.get("tokens") or {}, patch["tokens"])
        new_colors = (meta.get("tokens") or {}).get("color") or {}
        if not color_renames:
            color_renames = design_styles.infer_color_renames(old_colors, new_colors)
    design_styles.save_style(style_id, meta)

    widgets = style.get("widgets") or {}
    if color_renames:
        widgets = design_styles.propagate_color_renames_to_widgets(widgets, color_renames)
    for wid, partial in (patch.get("widget_updates") or {}).items():
        if wid in widgets and isinstance(partial, dict):
            widgets[wid] = _deep_merge(dict(widgets[wid]), partial)
    if patch.get("widget_updates"):
        design_styles.save_widgets(style_id, widgets)
    elif color_renames:
        design_styles.save_widgets(style_id, widgets)

    return {
        "style_id": style_id,
        "summary": patch.get("summary") or "Design style updated.",
        "style": design_styles.load_style(style_id),
        "engine": "opus",
        "model": cfg["model"],
    }


def edit_dna_from_prompt(*, site_id: str, prompt: str, sync_to_site_files: bool = True) -> dict[str, Any]:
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
    """Redesign an existing shot preview.html with Claude."""
    from lib import dna

    meta = templates.load_meta(template_id)
    site_id = meta["site_id"]
    style_id = meta.get("style_id")
    style = design_styles.load_style(style_id) if style_id else design_styles.get_style_for_site(site_id)
    site_dna = dna.load_site_dna(site_id)
    current_html = templates.load_preview_html(template_id)
    cfg = agent_config()

    system = _build_system_prompt(style, site_dna) + """

You are REDESIGNING an existing page shot. Return ONE complete HTML document only.
- Keep data-section and data-widget attributes on major blocks.
- Preserve site branding, logo img tags, and design tokens.
- Apply the user's requested changes to layout, copy, and sections.
- Do not remove sections unless the user asks to."""

    user = f"""Current shot: {meta.get('title')} ({template_id})
Sections today: {", ".join(meta.get("sections") or [])}

User redesign request:
{prompt}

Current HTML:
{current_html[:120000]}"""

    html = call_opus(system, user)
    sections = _guess_sections(html)
    templates.save_preview_html(template_id, html)
    meta["sections"] = sections
    meta["notes"] = (meta.get("notes") or "") + f"\nRedesign: {prompt[:200]}"
    templates.save_meta(template_id, meta)

    return {
        "template_id": template_id,
        "summary": f"Redesigned shot with {len(sections)} sections.",
        "template": {**meta, "comments": templates.load_comments(template_id)},
        "engine": "opus",
        "model": cfg["model"],
    }
