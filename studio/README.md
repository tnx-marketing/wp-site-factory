# Design Studio v2

Enterprise design system for wp-site-factory: **design styles**, **widget libraries**, **responsive preview**, and **Claude Opus agent**.

## Quick start

```bash
bash studio/setup.sh
python3 studio/server.py
```

Open **http://127.0.0.1:8765/**

## Features

### Responsive preview
- Gallery thumbnails at **desktop 1440px** scale
- Full canvas with **Desktop / Tablet / Mobile** toggle
- No more tiny mobile-looking shots

### Design styles
- Token sets (colors, fonts, spacing, type)
- 16+ enterprise widgets per style (buttons, nav, heroes, grids, FAQ, pricing, CTA, footer)
- Assign one style per website (Booty Center, Thai Nexus, etc.)

### Create with AI
- Describe a page in plain English
- **Claude Opus** generates full HTML when `ANTHROPIC_API_KEY` is set in `.env`
- Falls back to widget composer without API key

### Comments
- Section-tagged feedback on any viewport
- Draft → review → approved workflow

### Copy rules (factory-wide)
- Regular hyphens only - never en or em dashes in shot copy
- No emojis - use Font Awesome (`fas fa-*`) or site SVG icons
- Auto-sanitized on save via `studio/lib/copy_rules.py`
- Fix legacy shots: `python3 scripts/studio/sanitize-shot.py --all`

## Opus setup

Add to `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
STUDIO_AGENT_MODEL=claude-opus-4-8
```

## CLI

```bash
# Seed default styles + widgets
python3 studio/scripts/seed_design_styles.py

# Resolve style for a site (agents use this before page builds)
python3 scripts/resolve_site_style.py --site thainexus --summary

# Scaffold blank template
python3 studio/scripts/new_template.py --site bootycenter --title "Pricing v2"

# Sanitize shot copy (hyphens, strip emojis)
python3 scripts/studio/sanitize-shot.py --all
```

## Folder layout

```
studio/
  registry.json              # site → style assignments, agent model
  design-styles/{id}/
    style.json               # tokens, metadata
    widgets.json             # enterprise widget library
  templates/{slug}/
    meta.json, preview.html, comments.json
  server.py
  public/                    # gallery UI
```

## Agent skill

Cursor skill: **`dribbble-design-studio`** - mandatory style usage on all page builds.
