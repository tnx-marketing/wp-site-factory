---
name: dribbble-design-studio
description: >-
  Enterprise design studio for wp-site-factory. Design styles with token-driven
  widget libraries, site assignments, desktop/tablet/mobile preview, Claude Opus
  agent for instant page creation, and mandatory style usage on all page builds.
  Use for Dribbble-quality design, design studio, design styles, widgets, template
  preview, viewport preview, create page with AI, or before building any WordPress page.
---

# Dribbble Design Studio (Enterprise)

Premium product designer workflow with **design styles**, **widget libraries**, **responsive preview**, and an **Opus-powered agent**. Every page build for a saved website MUST use its assigned design style.

## Local studio (start first)

```bash
bash studio/setup.sh
python3 studio/server.py
```

Open **http://127.0.0.1:8765/**

| Tab | Purpose |
|-----|---------|
| Shots | Gallery - click opens **full canvas** with Desktop 1440 / Tablet 768 / Mobile 390 |
| Design Styles | Tokens, 16+ enterprise widgets, assign style per website |
| Create with AI | Type a brief - Opus builds full HTML using the assigned style |
| Site DNA | Palettes and references from saved sites |

## Mandatory: design style before any page

Before creating or rebuilding **any** WordPress page:

```bash
python3 scripts/resolve_site_style.py --site thainexus --summary
```

Or read `studio/registry.json` → `site_assignments`.

1. Load the assigned style from `studio/design-styles/{style_id}/`
2. Use `style.json` tokens (colors, fonts, spacing, type scale)
3. Compose sections from `widgets.json` - do not invent one-off button/hero patterns
4. Save HTML shot to `studio/templates/{slug}/` before Elementor deploy
5. Set `meta.json` `style_id` on every template

Default assignments (seeded):

| Site | Style |
|------|-------|
| bootycenter | bootycenter-premium-flat |
| thainexus | thainexus-logistics-pro |

## Enterprise widget library

Each style ships token-driven widgets in `widgets.json`:

| Type | Widget ids |
|------|------------|
| Buttons | button-primary, button-secondary, button-ghost, button-accent (TN) |
| Nav | nav-standard |
| Heroes | section-hero-centered, section-hero-split |
| Content | section-card-grid-3, section-bento-4, section-split-text-image |
| Proof | section-stat-row, section-logo-strip |
| Process | section-timeline-steps |
| Conversion | section-faq-accordion, section-pricing-table, section-cta-band |
| Footer | footer-minimal |

Widgets use `{{color.brand}}` token placeholders. Map to Elementor via `elementor_map` field when deploying.

## Opus agent (Create with AI)

Add to `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
STUDIO_AGENT_MODEL=claude-opus-4-8
```

Studio agent uses **Claude Opus** for full page HTML. Without API key, compose fallback stacks widgets from the library.

API: `POST /api/agent/create` with `{ prompt, site_id, style_id? }`

When user asks you to create a page in Cursor (not only in studio UI):

1. Resolve assigned style
2. Read widget catalog from style
3. Build `studio/templates/{slug}/preview.html` using style tokens + widgets
4. Tell user to preview at `http://127.0.0.1:8765/?template={slug}`
5. Deploy to Elementor only after status `approved`

## Responsive preview

- Gallery cards show **desktop 1440px** scaled thumbnails (not mobile)
- Canvas overlay: toggle Desktop / Tablet / Mobile before sign-off
- Every `preview.html` must include `@media (max-width: 768px)` stacking

## Design rules (unchanged)

- Flat solid colors only on client templates (no gradients/glow)
- 7:1 contrast on text pairs
- `data-section` on every major block for comments
- Industry-specific copy - no lorem ipsum
- Read site `.mdc` rules + `website-designer` skill
- **Punctuation:** regular hyphens only - never en or em dashes (`Bangkok-to-USA` not `Bangkok–USA`)
- **Icons:** Font Awesome (`fas fa-*`) or site SVG assets - never emojis in copy, headings, or buttons
- Studio auto-sanitizes saved shots via `studio/lib/copy_rules.py`; run `python3 scripts/studio/sanitize-shot.py --all` to fix legacy shots

## Create / assign a new style

In studio **Design Styles** tab, or:

```bash
python3 studio/scripts/seed_design_styles.py   # re-seed defaults
```

Assign: PATCH `/api/registry/assignments` or UI dropdown.

## Page build checklist

```
[ ] Resolved assigned design style for site
[ ] Used style tokens (not invented hex)
[ ] Built from widget library patterns
[ ] Saved to studio/templates/ with style_id in meta.json
[ ] Previewed desktop + tablet + mobile in canvas
[ ] No en/em dashes or emojis in copy (hyphens + custom icons only)
[ ] User approved (status: approved)
[ ] Deployed to Elementor using elementor_map hints
[ ] SEO gate passed
```

## Additional resources

- [site-dna.md](site-dna.md)
- `studio/README.md`
- `python3 scripts/resolve_site_style.py --site {id}`
