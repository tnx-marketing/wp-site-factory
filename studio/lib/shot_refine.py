"""Refine imported Elementor shots in place (preserve live layout, improve SEO)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from lib import design_styles, dna, seo_gate, templates
from lib.playbook import load_playbook


def is_elementor_preview_html(html: str) -> bool:
    return "studio-elementor-import" in html or 'data-elementor-type="wp-page"' in html


def is_imported_wordpress_shot(meta: dict[str, Any]) -> bool:
    deploy = meta.get("deploy") or {}
    return bool(
        deploy.get("source") == "wordpress_import"
        or deploy.get("elementor_export")
        or deploy.get("post_id")
    )


def load_elementor_source_html(template_id: str) -> str | None:
    """Find the newest stored HTML that still looks like an Elementor import."""
    try:
        current = templates.load_preview_html(template_id)
    except FileNotFoundError:
        return None
    if is_elementor_preview_html(current):
        return current
    for rev in templates.list_revisions(template_id):
        try:
            rev_html = templates.load_revision_html(template_id, rev["id"])
        except FileNotFoundError:
            continue
        if is_elementor_preview_html(rev_html):
            return rev_html
    return None


def restore_elementor_source(template_id: str, *, prefer_live: bool = True) -> str:
    """Restore Elementor preview from live WP pull or last Elementor revision."""
    from lib import shot_import

    meta = templates.load_meta(template_id)
    deploy = dict(meta.get("deploy") or {})
    site_id = str(meta.get("site_id") or "")
    post_id = deploy.get("post_id") or deploy.get("source_post_id")

    if prefer_live and site_id and post_id:
        try:
            shot_import.pull_page_into_shot(template_id, site_id, int(post_id))
            html = templates.load_preview_html(template_id)
            meta = templates.load_meta(template_id)
            deploy = dict(meta.get("deploy") or {})
            deploy["preview_mode"] = "elementor"
            deploy.pop("redesigned_from_elementor", None)
            meta["deploy"] = deploy
            meta["agent_engine"] = "elementor-import"
            templates.save_meta(template_id, meta)
            return html
        except Exception:
            pass

    source = load_elementor_source_html(template_id)
    if not source:
        raise RuntimeError(
            "No Elementor layout found for this shot. Use Pull from WordPress or import the page again."
        )

    templates.save_preview_html(template_id, source, snapshot_revision=False)
    deploy["preview_mode"] = "elementor"
    deploy.pop("redesigned_from_elementor", None)
    meta["deploy"] = deploy
    meta["agent_engine"] = "elementor-import"
    meta["sections"] = templates._guess_sections_from_html(source)  # noqa: SLF001
    templates.save_meta(template_id, meta)
    return source


def _heading_outline(html: str) -> str:
    rows: list[str] = []
    for tag in ("h1", "h2", "h3"):
        for match in re.finditer(rf"<{tag}\b[^>]*>(.*?)</{tag}>", html, re.I | re.DOTALL):
            text = re.sub(r"<[^>]+>", " ", match.group(1))
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                rows.append(f"{tag.upper()}: {text[:160]}")
    return "\n".join(rows[:40])


def _default_hub_seo(meta: dict[str, Any]) -> dict[str, str]:
    title = str(meta.get("title") or "Page")
    deploy = meta.get("deploy") or {}
    return {
        "focus_keyword": "mail forwarding from Thailand by destination",
        "title": f"{title} | Thai Nexus"[:60],
        "description": (
            "Choose your country guide for mail forwarding from Thailand. "
            "Thai Nexus receives post at Hua Hin and Bangkok and ships worldwide."
        )[:160],
        "canonical_path": str(deploy.get("canonical_path") or ""),
    }


def apply_text_replacements(html: str, replacements: list[dict[str, Any]], *, limit: int = 24) -> tuple[str, list[str]]:
    out = html
    applied: list[str] = []
    for item in replacements[:limit]:
        find = str(item.get("find") or "")
        replace = str(item.get("replace") or "")
        if not find or find == replace or find not in out:
            continue
        out = out.replace(find, replace, 1)
        applied.append(find[:80])
    return out, applied


def _prompt_preserves_layout(prompt: str) -> bool:
    p = (prompt or "").lower()
    return any(
        x in p
        for x in (
            "without changing layout",
            "without changing the layout",
            "keep the layout",
            "keep layout",
            "preserve layout",
            "only fix",
            "just fix",
            "text only",
            "do not redesign",
            "don't redesign",
            "not redesign",
        )
    )


def wants_design_redesign(prompt: str) -> bool:
    """Elementor visual polish - only when user clearly wants design work, not a surgical fix."""
    if wants_full_redesign(prompt) or _prompt_preserves_layout(prompt):
        return False
    if wants_pricing_sync(prompt) or wants_targeted_fix(prompt):
        return False
    p = (prompt or "").lower()
    return any(
        phrase in p
        for phrase in (
            "professional design",
            "polish the design",
            "improve design",
            "upgrade the design",
            "better design",
            "make it look professional",
            "look more professional",
        )
    )


def wants_full_redesign(prompt: str) -> bool:
    """Explicit request to replace layout - never the default for edit-shot."""
    if wants_pricing_sync(prompt) or _prompt_preserves_layout(prompt):
        return False
    p = (prompt or "").lower()
    return any(
        phrase in p
        for phrase in (
            "full redesign",
            "redesign the page",
            "redesign entire",
            "redesign the whole",
            "complete redesign",
            "rebuild the page",
            "rebuild from scratch",
            "creative redesign",
            "start over",
            "new layout",
            "replace the layout",
            "replace entire page",
        )
    )


def pricing_sync_only(prompt: str) -> bool:
    """Pricing data sync with no copy/SEO/contrast work requested."""
    if not wants_pricing_sync(prompt):
        return False
    p = (prompt or "").lower()
    return not any(
        x in p
        for x in (
            "seo",
            "contrast",
            "heading",
            "faq",
            "copy",
            "rewrite",
            "change the",
            "update the",
            "remove",
            "readable",
            "100",
            "meta",
            "keyword",
        )
    )


def resolve_edit_intent(prompt: str, meta: dict[str, Any]) -> str:
    """Route edit-shot: widget_rebuild | full_redesign | elementor_design | elementor_seo | targeted."""
    if should_rebuild_from_widgets(prompt, meta):
        return "widget_rebuild"
    if wants_full_redesign(prompt):
        return "full_redesign"
    if is_imported_wordpress_shot(meta) and wants_design_redesign(prompt):
        return "elementor_design"
    if is_imported_wordpress_shot(meta) and wants_seo_only(prompt):
        return "elementor_seo"
    return "targeted"


def wants_pricing_sync(prompt: str) -> bool:
    """User wants live app pricing applied - never rewrite the page about syncing."""
    p = (prompt or "").lower()
    return any(
        x in p
        for x in (
            "app.thainexus",
            "sync pricing",
            "sync with",
            "live pricing",
            "pricing data",
            "monthly/annual",
            "monthly and annual",
            "billing switch",
            "correct pricing",
            "actual data",
            "reads actual",
        )
    ) or ("pricing" in p and any(x in p for x in ("sync", "ensure", "correct", "app.", "live")))


def wants_targeted_fix(prompt: str) -> bool:
    """Surgical fixes: pricing, contrast, SEO score, toggles - keep existing layout."""
    if wants_full_redesign(prompt):
        return False
    if wants_pricing_sync(prompt):
        return True
    p = (prompt or "").lower()
    return any(
        phrase in p
        for phrase in (
            "fix",
            "ensure",
            "correct",
            "increase seo",
            "seo to 100",
            "seo score",
            "rank math",
            "contrast",
            "readable",
            "pricing",
            "monthly",
            "annual",
            "billing",
            "switch",
            "app.thainexus",
            "without changing",
            "keep the layout",
            "keep layout",
            "preserve layout",
            "only fix",
            "just fix",
            "update pricing",
            "wrong price",
        )
    )


def wants_seo_only(prompt: str) -> bool:
    """Narrow SEO/meta tweaks on imported Elementor without full page rebuild."""
    if wants_full_redesign(prompt) or wants_targeted_fix(prompt):
        return False
    p = (prompt or "").lower()
    return any(
        phrase in p
        for phrase in (
            "seo only",
            "meta only",
            "without changing layout",
            "without changing sections",
            "without changing the layout",
            "keep the layout",
            "keep layout",
            "keep sections",
            "preserve layout",
            "text only",
            "copy only",
            "headings and meta",
            "meta description only",
            "rank math meta",
            "update meta",
            "improve meta",
        )
    )


def wants_live_restore(prompt: str) -> bool:
    p = (prompt or "").lower()
    return any(
        phrase in p
        for phrase in (
            "re-import",
            "reimport",
            "pull live",
            "restore live",
            "reset from live",
            "reload from wordpress",
        )
    )


def _style_tokens_brief(template_id: str, style_id: str | None) -> str:
    if not style_id:
        return ""
    try:
        from lib import design_styles

        style = design_styles.load_style(style_id, include_widgets=False)
        tokens = style.get("tokens") or {}
        return json.dumps(
            {
                "style_name": style.get("name"),
                "colors": tokens.get("color"),
                "fonts": tokens.get("font"),
                "typography": tokens.get("type"),
            },
            indent=2,
        )[:3000]
    except Exception:
        return ""


def _widget_catalog_for_claude(template_id: str, *, limit: int = 60) -> str:
    from lib.elementor_read import elementor_outline

    outline = elementor_outline(template_id, limit=limit)
    lines: list[str] = []
    for w in outline.get("widgets") or []:
        lines.append(
            f"- id={w['id']} type={w['type']} text={w.get('text', '')[:180]}"
        )
    return "\n".join(lines[:limit])


def _section_catalog_for_claude(template_id: str) -> str:
    from lib.elementor_read import load_elementor_export

    export = load_elementor_export(template_id)
    lines: list[str] = []
    for idx, node in enumerate(export):
        if not isinstance(node, dict) or node.get("elType") != "container":
            continue
        settings = node.get("settings") or {}
        lines.append(
            f"- section {idx + 1} id={node.get('id')} bg={settings.get('background_color', 'default')} "
            f"padding={settings.get('padding', {}).get('top', '?')}px"
        )
    return "\n".join(lines)


def refine_shot_for_design(
    *,
    template_id: str,
    prompt: str,
    call_opus_json,
) -> dict[str, Any]:
    """Professional redesign of the current Elementor shot using Claude + design style + DNA."""
    meta = templates.load_meta(template_id)
    site_id = str(meta.get("site_id") or "")
    site_dna = dna.load_site_dna(site_id)
    style_id = meta.get("style_id")
    style_name = style_id or ""
    if style_id:
        try:
            style_name = design_styles.load_style(style_id, include_widgets=False).get("name") or style_id
        except FileNotFoundError:
            style_name = str(style_id)

    try:
        html = templates.load_preview_html(template_id)
        templates.save_revision(
            template_id,
            html,
            note=f"Before design refine: {prompt[:120]}",
            actor="Agent",
        )
    except FileNotFoundError as exc:
        raise RuntimeError("No preview HTML for this shot.") from exc

    if not is_elementor_preview_html(html):
        raise RuntimeError(
            "Design refine requires an Elementor import. Re-import the page or say 'full rebuild from widgets'."
        )

    deploy = dict(meta.get("deploy") or {})
    gate_before = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    playbook = load_playbook(site_id)[:10000]
    outline = _heading_outline(html)
    brief = seo_gate.strip_tags(html)[:8000]
    elementor_brief = ""
    widget_catalog = ""
    section_catalog = ""
    export_for_design: list[dict[str, Any]] = []
    try:
        from lib.elementor_read import elementor_text_brief, load_elementor_export

        elementor_brief = elementor_text_brief(template_id, limit=12000)
        widget_catalog = _widget_catalog_for_claude(template_id)
        section_catalog = _section_catalog_for_claude(template_id)
        export_for_design = load_elementor_export(template_id)
    except Exception:
        export_for_design = []

    style_tokens: dict[str, Any] = {}
    if style_id:
        try:
            style_tokens = design_styles.load_style(style_id, include_widgets=False).get("tokens") or {}
        except FileNotFoundError:
            pass

    post_id = deploy.get("post_id") or deploy.get("source_post_id")
    design_css_count = 0
    if export_for_design:
        from lib.elementor_design import apply_professional_design
        from lib.elementor_read import save_elementor_export

        html, export_for_design, design_css_count = apply_professional_design(
            html,
            export_for_design,
            post_id=int(post_id) if post_id else None,
            tokens=style_tokens,
        )
        save_elementor_export(template_id, export_for_design)

    seo = dict(deploy.get("seo") or {})
    if not seo.get("focus_keyword"):
        seo.update(_default_hub_seo(meta))
    failing = [c for c in gate_before.get("checks") or [] if not c.get("passed")]

    system = """You are a senior brand designer and SEO editor for Thai Nexus logistics pages built in Elementor.

Return ONLY valid JSON (no markdown):
{
  "summary": "2-4 plain English sentences describing the VISUAL and copy redesign you applied",
  "seo": {
    "focus_keyword": "...",
    "title": "30-60 chars, keyword near front, | Thai Nexus at end",
    "description": "120-160 chars, compelling and specific"
  },
  "container_design": [
    {"id": "top-level container id", "background_color": "#F1F4F8 or #272262 or #FFFFFF", "padding": {"unit":"px","top":"80","right":"40","bottom":"80","left":"40","isLinked":false}}
  ],
  "widget_updates": [
    {
      "id": "elementor widget id from catalog",
      "settings": {
        "title": "plain heading text (preserve meaning of links)",
        "editor": "<p>HTML paragraph for text-editor widgets</p>",
        "button_text": "CTA label"
      }
    }
  ],
  "replacements": [
    {"find": "exact old visible text", "replace": "improved text"}
  ]
}

Hard rules:
- User asked for PROFESSIONAL DESIGN. You must improve both visuals (container_design) and copy (widget_updates).
- Work from the CURRENT shot. Keep Elementor section order and all destination links/cards/FAQ/CTAs.
- container_design: alternate #F1F4F8 and #FFFFFF bands; hero id typically #272262; announcement bar #BF1E2E; closing CTA #272262.
- Use Thai Nexus tokens: primary #272262, accent #BF1E2E, surface #F1F4F8, white #FFFFFF. Section padding 80px (hero 120px).
- widget_updates: rewrite EVERY major heading, intro, card blurb, FAQ answer, and button for polished B2B logistics tone.
- Include at least 6 container_design entries and 15 widget_updates for redesign requests.
- Target Rank Math 100/100. Never use em dashes or emojis.
- replacements.find must be exact visible text when used as fallback."""

    user = f"""Site: {site_dna.get('name')} ({site_id})
Design style: {style_name}
Design tokens:
{_style_tokens_brief(template_id, style_id) or '(not loaded)'}

Brand voice: {(site_dna.get('brand_voice') or '')[:800]}
Page title: {meta.get('title')}
Canonical: {deploy.get('canonical_path') or deploy.get('live_url') or ''}
Current SEO fields: {json.dumps(seo, indent=2)}
Estimated SEO score before edits: {gate_before.get('estimated_score')}
Failing gate checks:
{json.dumps(failing, indent=2)}

Heading outline:
{outline or '(none found)'}

Visible page text:
{brief}

Elementor sections and widget copy:
{elementor_brief or '(export not available)'}

Elementor widget catalog (use these ids in widget_updates):
{widget_catalog or '(not available)'}

Top-level sections (use these ids in container_design):
{section_catalog or '(not available)'}

Staff SEO playbook:
{playbook}

User request: {prompt}"""

    patch = call_opus_json(system, user)
    new_seo = {**seo, **(patch.get("seo") or {})}
    deploy["seo"] = new_seo
    deploy["preview_dirty"] = True
    deploy["preview_mode"] = "elementor"

    widget_updates = patch.get("widget_updates") if isinstance(patch.get("widget_updates"), list) else []
    replacements = patch.get("replacements") if isinstance(patch.get("replacements"), list) else []
    container_design = patch.get("container_design") if isinstance(patch.get("container_design"), list) else []

    widget_html_patches = 0
    widget_export_patches = 0
    from lib.elementor_read import load_elementor_export, save_elementor_export

    try:
        export = load_elementor_export(template_id)
    except FileNotFoundError:
        export = export_for_design or []

    if widget_updates and export:
        from lib.elementor_patch import (
            apply_widget_updates_to_export,
            apply_widget_updates_to_html,
            sync_html_from_elementor_export,
        )

        widget_export_patches = apply_widget_updates_to_export(export, widget_updates)
        html, widget_html_patches = apply_widget_updates_to_html(html, widget_updates)
        html, sync_patches = sync_html_from_elementor_export(html, export)
        widget_html_patches += sync_patches

    if export:
        from lib.elementor_design import apply_professional_design

        html, export, extra_css = apply_professional_design(
            html,
            export,
            post_id=int(post_id) if post_id else None,
            tokens=style_tokens,
            container_design=container_design,
        )
        design_css_count += extra_css
        save_elementor_export(template_id, export)

    html, applied_list = apply_text_replacements(html, replacements, limit=80)
    text_applied = len(applied_list)
    elementor_text_patches = 0
    if replacements:
        try:
            from lib.elementor_read import apply_replacements_to_elementor_export

            elementor_text_patches, _ = apply_replacements_to_elementor_export(
                template_id,
                replacements,
                limit=80,
            )
        except FileNotFoundError:
            pass

    total_changes = widget_html_patches + text_applied + design_css_count
    if total_changes < 3:
        raise RuntimeError(
            "Claude returned too few design changes for this page. "
            "Try a more specific prompt (e.g. rewrite intro, destination cards, FAQ for professional tone)."
        )

    deploy["design_polish_applied"] = True
    deploy["design_css_sections"] = design_css_count

    templates.save_preview_html(template_id, html, snapshot_revision=False)
    meta["deploy"] = deploy
    meta["agent_engine"] = "elementor-design-refine"
    meta["notes"] = (meta.get("notes") or "") + f"\nDesign refine: {prompt[:200]}"
    if meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_meta(template_id, meta)

    rankmath_result: dict[str, Any] | None = None
    rankmath_error = ""
    try:
        from lib.deploy import apply_rankmath_for_shot

        rankmath_result = apply_rankmath_for_shot(template_id, new_seo)
    except Exception as exc:
        rankmath_error = str(exc)

    gate_after = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    from lib.agent import agent_config

    cfg = agent_config()
    summary = str(
        patch.get("summary")
        or (
            f"Professional redesign: {design_css_count} section styles, "
            f"{widget_html_patches} copy widgets, {text_applied} text patches."
        )
    )
    summary += f" SEO score estimate: {gate_before.get('estimated_score')} -> {gate_after.get('estimated_score')}."
    summary += " View Studio extract preview (not Live site) to see design changes."
    if rankmath_result:
        summary += " Rank Math meta synced to WordPress."

    return {
        "template_id": template_id,
        "summary": summary,
        "engine": "elementor-design-refine",
        "model": cfg.get("model"),
        "widget_updates_applied": widget_html_patches,
        "design_css_sections": design_css_count,
        "container_design_applied": len(container_design),
        "widget_export_patches": widget_export_patches,
        "replacements_applied": text_applied,
        "elementor_patches_applied": elementor_text_patches,
        "rankmath": rankmath_result,
        "rankmath_error": rankmath_error or None,
        "seo_gate_before": gate_before,
        "seo_gate_after": gate_after,
        "template": {**meta, "comments": templates.load_comments(template_id)},
    }


def refine_shot_for_seo(
    *,
    template_id: str,
    prompt: str,
    call_opus_json,
    prefer_live_restore: bool = True,
) -> dict[str, Any]:
    """Restore Elementor layout and apply minimal SEO/DNA copy patches."""
    meta = templates.load_meta(template_id)
    site_id = str(meta.get("site_id") or "")
    site_dna = dna.load_site_dna(site_id)
    style_id = meta.get("style_id")
    style_name = ""
    if style_id:
        try:
            style_name = design_styles.load_style(style_id, include_widgets=False).get("name") or style_id
        except FileNotFoundError:
            style_name = str(style_id)

    try:
        current_html = templates.load_preview_html(template_id)
        templates.save_revision(
            template_id,
            current_html,
            note=f"Before SEO refine: {prompt[:120]}",
            actor="Agent",
        )
    except FileNotFoundError:
        pass

    html = restore_elementor_source(
        template_id,
        prefer_live=prefer_live_restore and wants_live_restore(prompt),
    )
    meta = templates.load_meta(template_id)
    deploy = dict(meta.get("deploy") or {})
    gate_before = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()

    playbook = load_playbook(site_id)[:10000]
    outline = _heading_outline(html)
    brief = seo_gate.strip_tags(html)[:4500]
    try:
        from lib.elementor_read import elementor_text_brief

        elementor_brief = elementor_text_brief(template_id)
    except Exception:
        elementor_brief = ""
    seo = dict(deploy.get("seo") or {})
    if not seo.get("focus_keyword"):
        seo.update(_default_hub_seo(meta))

    system = """You refine an existing Elementor page for Rank Math SEO and brand voice.

Return ONLY valid JSON (no markdown):
{
  "summary": "1-3 plain English sentences for the user",
  "seo": {
    "focus_keyword": "...",
    "title": "30-60 chars, keyword near front, | Thai Nexus at end",
    "description": "120-160 chars"
  },
  "replacements": [
    {"find": "exact visible text copied from the page", "replace": "improved text", "reason": "short note"}
  ]
}

Hard rules:
- PRESERVE layout: only change text inside existing headings, paragraphs, buttons, or alt attributes
- replacements.find MUST be an exact substring copied from the page text provided (no HTML tags in find)
- Make the smallest number of edits needed for SEO gate failures
- Do NOT rewrite the whole page - typical output is 3-12 replacements
- One H1 only; improve H2/H3 hierarchy and keyword placement naturally
- Add internal links by editing anchor text only if links already exist nearby; do not invent new sections
- Mention Hua Hin and Bangkok only where logistics copy already discusses branches
- Never use em dashes
- Match Thai Nexus professional English tone from brand voice
- For hub pages: keep destination links and service pillar references intact"""

    failing = [c for c in gate_before.get("checks") or [] if not c.get("passed")]
    user = f"""Site: {site_dna.get('name')} ({site_id})
Design style on file: {style_name} (visual design comes from live Elementor - do not replace layout)
Brand voice: {(site_dna.get('brand_voice') or '')[:600]}
Page title: {meta.get('title')}
Canonical: {deploy.get('canonical_path') or deploy.get('live_url') or ''}
Current SEO fields: {json.dumps(seo, indent=2)}
Estimated SEO score before edits: {gate_before.get('estimated_score')}
Failing gate checks:
{json.dumps(failing, indent=2)}

Heading outline:
{outline or '(none found)'}

Visible page text (excerpt):
{brief}

Elementor widget copy (from elementor-export.json):
{elementor_brief or '(export not available)'}

Staff SEO playbook:
{playbook}

User request: {prompt}"""

    patch: dict[str, Any] = {}
    try:
        patch = call_opus_json(system, user)
    except Exception as exc:
        raise RuntimeError(f"Claude refine failed: {exc}") from exc

    new_seo = {**seo, **(patch.get("seo") or {})}
    deploy["seo"] = new_seo
    deploy["preview_dirty"] = True
    deploy["preview_mode"] = "elementor"
    replacements = patch.get("replacements") if isinstance(patch.get("replacements"), list) else []
    html, applied = apply_text_replacements(html, replacements)

    elementor_patches = 0
    try:
        from lib.elementor_read import apply_replacements_to_elementor_export

        elementor_patches, _export_rel = apply_replacements_to_elementor_export(
            template_id,
            replacements,
        )
    except FileNotFoundError:
        pass

    templates.save_preview_html(template_id, html, snapshot_revision=False)
    meta["deploy"] = deploy
    meta["agent_engine"] = "elementor-seo-refine"
    meta["notes"] = (meta.get("notes") or "") + f"\nSEO refine: {prompt[:200]}"
    if meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_meta(template_id, meta)

    rankmath_result: dict[str, Any] | None = None
    rankmath_error = ""
    try:
        from lib.deploy import apply_rankmath_for_shot

        rankmath_result = apply_rankmath_for_shot(template_id, new_seo)
    except Exception as exc:
        rankmath_error = str(exc)

    gate_after = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    from lib.agent import agent_config

    cfg = agent_config()
    summary = str(
        patch.get("summary")
        or f"Restored Elementor layout and applied {len(applied)} SEO copy tweaks."
    )
    summary += f" SEO score estimate: {gate_before.get('estimated_score')} -> {gate_after.get('estimated_score')}."
    if rankmath_result:
        summary += " Rank Math meta synced to WordPress."
    elif rankmath_error:
        summary += f" Rank Math sync skipped ({rankmath_error[:120]})."

    return {
        "template_id": template_id,
        "summary": summary,
        "engine": "elementor-seo-refine",
        "model": cfg.get("model"),
        "replacements_applied": len(applied),
        "elementor_patches_applied": elementor_patches,
        "rankmath": rankmath_result,
        "rankmath_error": rankmath_error or None,
        "seo_gate_before": gate_before,
        "seo_gate_after": gate_after,
        "template": {**meta, "comments": templates.load_comments(template_id)},
    }


_STUDIO_ROOT = Path(__file__).resolve().parents[1]

_SURGICAL_STUDIO_SYSTEM = """You edit an existing studio HTML page. The user request is the primary instruction - follow it literally.

Return ONLY valid JSON (no markdown):
{
  "summary": "1-2 sentences describing what you changed",
  "replacements": [{"find": "exact visible text copied from the page", "replace": "improved text"}],
  "seo": {"focus_keyword": "...", "title": "30-60 chars", "description": "120-160 chars"}
}

Hard rules:
- PRESERVE layout: same sections, same structure, same buttons and links unless the user asks to change specific text
- replacements.find MUST be an exact substring from the page text provided (no HTML tags in find)
- Max 12 replacements; smallest change that satisfies the user request
- Do NOT redesign the page, add sections, or rewrite everything unless the user explicitly asked for that
- Never write copy about syncing, parsing, app bundles, or data sources
- Never add SEO filler like "This matters for..." paragraphs
- If the user asks for app pricing sync: do NOT invent prices (handled separately) - only fix surrounding copy if needed
- seo fields are optional; include only when the user asked for SEO or meta changes"""


def apply_surgical_studio_edits(
    html: str,
    prompt: str,
    *,
    meta: dict[str, Any],
    gate_before: dict[str, Any],
    call_opus_json,
) -> tuple[str, dict[str, str], list[str], int]:
    """Small copy/SEO patches on studio HTML while preserving layout."""
    outline = _heading_outline(html)
    brief = seo_gate.strip_tags(html)[:6500]
    failing = [c for c in gate_before.get("checks") or [] if not c.get("passed")]

    user = f"""Page title: {meta.get('title')}
User request (PRIMARY - do exactly this):
{prompt}

Estimated SEO score: {gate_before.get('estimated_score')}
Failing SEO checks:
{json.dumps(failing[:8], indent=2)}

Heading outline:
{outline or '(none)'}

Visible page text:
{brief}"""

    try:
        patch = call_opus_json(_SURGICAL_STUDIO_SYSTEM, user)
    except Exception:
        return html, {}, [], 0

    reps = patch.get("replacements") if isinstance(patch.get("replacements"), list) else []
    html, applied = apply_text_replacements(html, reps, limit=12)
    seo_patch = patch.get("seo") if isinstance(patch.get("seo"), dict) else {}
    seo_out = {k: str(v).strip() for k, v in seo_patch.items() if k in ("title", "description", "focus_keyword") and v}
    notes = [f'"{a[:50]}…"' if len(a) > 50 else f'"{a}"' for a in applied]
    return html, seo_out, notes, len(applied)


def refine_shot_targeted(
    *,
    template_id: str,
    prompt: str,
    call_opus_json,
) -> dict[str, Any]:
    """Apply surgical fixes (pricing, contrast, SEO) without replacing page layout."""
    from lib.deploy import apply_rankmath_for_shot
    from lib.targeted_page_fixes import apply_targeted_fixes, strip_seo_boilerplate

    meta = templates.load_meta(template_id)
    site_id = str(meta.get("site_id") or "")
    site_dna = dna.load_site_dna(site_id)
    site_path = _STUDIO_ROOT.parent / "sites" / site_id / "site.json"
    site_cfg: dict[str, Any] = {}
    if site_path.exists():
        site_cfg = json.loads(site_path.read_text())
    brand = (site_cfg.get("name") or site_dna.get("name") or "Site").strip()

    try:
        html = templates.load_preview_html(template_id)
        templates.save_revision(
            template_id,
            html,
            note=f"Before targeted fix: {prompt[:120]}",
            actor="Agent",
        )
    except FileNotFoundError as exc:
        raise RuntimeError("No preview HTML for this shot.") from exc

    deploy = dict(meta.get("deploy") or {})
    gate_before = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    seo = dict(deploy.get("seo") or {})

    html, programmatic = apply_targeted_fixes(html, prompt, site_id=site_id)

    from lib.rankmath_score import estimate_rankmath_score
    from lib.seo_gate import extract_seo_from_html

    seo = extract_seo_from_html(html, page_title=str(meta.get("title") or ""), existing=seo)
    page_title = str(meta.get("title") or "Page").strip()
    seo.setdefault("title", f"{page_title} | {brand}"[:60])
    seo.setdefault("focus_keyword", str(deploy.get("slug") or page_title).replace("-", " ")[:60])

    replacements_applied = 0
    elementor_patches = 0
    surgical_notes: list[str] = []
    skip_ai = pricing_sync_only(prompt)

    if not skip_ai and not is_elementor_preview_html(html):
        html, seo_patch, surgical_notes, replacements_applied = apply_surgical_studio_edits(
            html,
            prompt,
            meta=meta,
            gate_before=gate_before,
            call_opus_json=call_opus_json,
        )
        seo.update({k: v for k, v in seo_patch.items() if v})

    if is_imported_wordpress_shot(meta) and is_elementor_preview_html(html) and not skip_ai:
        failing = [c for c in gate_before.get("checks") or [] if not c.get("passed")]
        system = """You apply SMALL text-only fixes to an existing page. Return ONLY JSON:
{
  "summary": "1-2 sentences",
  "replacements": [{"find": "exact visible text", "replace": "improved text"}]
}
Rules: max 8 replacements, preserve layout, no new sections, no HTML in find.
The user request is PRIMARY - follow it literally. Never mention syncing or data sources in copy."""
        user = f"""Page: {meta.get('title')}
User request (PRIMARY):
{prompt}
Failing checks: {json.dumps(failing[:8], indent=2)}
Visible text excerpt:
{seo_gate.strip_tags(html)[:3500]}"""
        try:
            patch = call_opus_json(system, user)
            reps = patch.get("replacements") if isinstance(patch.get("replacements"), list) else []
            html, applied = apply_text_replacements(html, reps, limit=8)
            replacements_applied += len(applied)
            surgical_notes.extend(applied[:8])
            if reps:
                try:
                    from lib.elementor_read import apply_replacements_to_elementor_export

                    elementor_patches, _ = apply_replacements_to_elementor_export(template_id, reps, limit=8)
                except FileNotFoundError:
                    pass
        except Exception:
            pass

    estimate = estimate_rankmath_score(
        html,
        focus_keyword=str(seo.get("focus_keyword") or ""),
        seo_title=str(seo.get("title") or ""),
        meta_description=str(seo.get("description") or ""),
        slug=str(deploy.get("slug") or ""),
        featured_image_alt=str(seo.get("featured_image_alt") or ""),
    )
    html = strip_seo_boilerplate(html)
    deploy["rankmath_preview_score"] = estimate.score

    warnings: list[str] = []
    if not programmatic and replacements_applied == 0:
        warnings.append(
            "No edits were applied. Quote exact text to change, or use a suggestion chip. "
            "Say 'full redesign' only if you want the whole layout replaced."
        )

    deploy["seo"] = seo
    deploy["preview_dirty"] = True
    deploy["preview_mode"] = "elementor" if is_elementor_preview_html(html) else (deploy.get("preview_mode") or "studio")
    meta["deploy"] = deploy
    meta["agent_engine"] = "targeted-fix"
    meta["notes"] = (meta.get("notes") or "") + f"\nTargeted fix: {prompt[:200]}"
    if meta.get("status") == "approved":
        meta["status"] = "review"
    templates.save_preview_html(template_id, html, snapshot_revision=False)
    templates.save_meta(template_id, meta)

    rankmath_result: dict[str, Any] | None = None
    rankmath_error = ""
    try:
        rankmath_result = apply_rankmath_for_shot(template_id, seo)
    except Exception as exc:
        rankmath_error = str(exc)

    gate_after = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html).to_dict()
    from lib.agent import agent_config

    cfg = agent_config()
    fix_list = ", ".join(programmatic) if programmatic else ""
    parts = ["Targeted edit"]
    if fix_list:
        parts.append(fix_list)
    if replacements_applied:
        parts.append(f"{replacements_applied} copy change(s)")
    summary = ". ".join(parts) + f". SEO {gate_before.get('estimated_score')} -> {gate_after.get('estimated_score')}."
    if warnings:
        summary += " " + warnings[0]
    if rankmath_result:
        summary += " Rank Math meta synced."

    return {
        "template_id": template_id,
        "summary": summary,
        "engine": "targeted-fix",
        "intent": "targeted",
        "model": cfg.get("model"),
        "programmatic_fixes": programmatic,
        "replacements_applied": replacements_applied,
        "surgical_notes": surgical_notes[:12],
        "elementor_patches_applied": elementor_patches,
        "warnings": warnings or None,
        "rankmath": rankmath_result,
        "rankmath_error": rankmath_error or None,
        "seo_gate_before": gate_before,
        "seo_gate_after": gate_after,
        "template": {**meta, "comments": templates.load_comments(template_id)},
    }


def should_rebuild_from_widgets(prompt: str, meta: dict[str, Any]) -> bool:
    """Full widget rebuild only when explicitly requested."""
    p = (prompt or "").lower()
    explicit_rebuild = any(
        phrase in p
        for phrase in (
            "rebuild from scratch",
            "full rebuild",
            "new layout",
            "from widget",
            "widget library only",
            "ignore elementor",
            "replace entire page",
        )
    )
    return explicit_rebuild
