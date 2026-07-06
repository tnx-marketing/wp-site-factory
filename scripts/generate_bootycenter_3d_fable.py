#!/usr/bin/env python3
"""Generate Booty Center 3D homepage via Anthropic Claude Fable 5 - NOT studio design styles."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sites" / "bootycenter" / "3d-homepage"
MASTER = ROOT / "sites" / "bootycenter" / "3d-homepage" / "MASTER_PROMPT.md"
INVENTORY = OUT / "content-inventory.json"

# Try known Fable model IDs in order
FABLE_MODELS = [
    os.environ.get("BOOTYCENTER_3D_MODEL", "").strip(),
    "claude-fable-5",
    "claude-fable-5-20250514",
    "claude-opus-4-8",
    "claude-sonnet-4-6",
]
FABLE_MODELS = [m for m in FABLE_MODELS if m]


def _load_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _call_anthropic(*, model: str, system: str, user: str, max_tokens: int = 64000) -> str:
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in .env")

    payload = {
        "model": model,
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
    timeout = 900 if max_tokens > 20000 else 300
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    blocks = data.get("content") or []
    text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:\w+)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text


def _resolve_model() -> str:
    system = "Reply with exactly: ok"
    for model in FABLE_MODELS:
        try:
            _call_anthropic(model=model, system=system, user="ping", max_tokens=16)
            print(f"Using model: {model}")
            return model
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if "not_found" in body or "invalid" in body.lower():
                print(f"Model unavailable: {model}")
                continue
            raise
    raise RuntimeError(f"No working Fable model from: {FABLE_MODELS}")


def _system_prompt() -> str:
    return """You are Claude Fable 5, a senior creative web engineer.

CRITICAL: This is a BRAND NEW cinematic 3D scroll experience. You must NOT reuse:
- bootycenter-premium-flat or any studio design style
- Flat mint (#F5FDEF) section bands, Elementor card grids, ABeeZee eyebrow patterns
- The existing Booty Center marketing site layout or typography system
- Any wp-site-factory studio templates or widget library

CREATE an original cinematic visual language: deep atmospheric backgrounds, WebGL canvas as the world, DOM text as floating glass panels in negative space, volumetric pink/magenta light accents (#FF0080 only as glow/emissive, not flat fills), film-grade scroll choreography.

Technical non-negotiables:
- Real semantic HTML first; WebGL canvas fixed behind/interleaved; never sole copy in canvas
- Native scroll + Lenis + GSAP ScrollTrigger scrub
- Three-tier degradation (full 3D / reduced / HTML-only)
- All CTAs real <a> or <button> in DOM, 44px touch targets
- No em dashes in copy
- Output ONLY the requested file content, no markdown fences, no explanation text"""


def _master_block() -> str:
    if MASTER.exists():
        return MASTER.read_text(encoding="utf-8")
    raise FileNotFoundError(f"Missing {MASTER}")


def generate_html(model: str) -> str:
    inventory = INVENTORY.read_text(encoding="utf-8")
    user = f"""{_master_block()}

---

CONTENT INVENTORY (JSON - use ONLY this factual content):
{inventory}

---

TASK: Output the COMPLETE index.html file only.

Requirements:
- Full <!DOCTYPE html> document with head (SEO title "Personalized Glute Training: Proven 12-Week Programs", meta description, canonical https://bootycenter.com/, OG, Twitter, GTM-K2LS2BTR script in head)
- Complete JSON-LD in head: Organization, WebSite, Person (Navid), Product x2, FAQPage, VideoObject if applicable
- Body: canvas#bc-world aria-hidden="true", sticky journey-map TOC, sticky header after scroll, all 12 sections with id anchors and data-section attributes per master prompt
- Link home-3d.css and defer home-3d.js; CDN for three.js r160, gsap+ScrollTrigger, lenis
- 2500+ words visible in DOM including 6-8 FAQ items
- Keyword "personalized glute training" in H1 opening, first 10% of text, H2 sections 6 and 8
- All URLs from inventory preserved exactly
- Blueprint modal form: name, email, whatsapp
- NO studio flat design classes; use bc-* prefix for new cinematic design
- Pain section 2 body must link to /glute-training-for-women-over-40/
- Step 5 must link to /how-to-use-bulgarian-split-squats-to-actually-build-your-glutes/
"""
    return _call_anthropic(model=model, system=_system_prompt(), user=user, max_tokens=64000)


def generate_css(model: str) -> str:
    user = f"""{_master_block()}

TASK: Output ONLY home-3d.css - the complete stylesheet for the cinematic 3D homepage.

Design direction (NEW - not studio):
- Dark cinematic base (#050508 to #0d0f18 gradients), not white/mint flat pages
- DOM copy in glass panels: backdrop-filter blur, subtle border, max-width 65ch, positioned in left/right negative space columns
- Section min-heights per spec (hero 100vh, results 150vh, pains 200vh, etc.) - total ~1520vh desktop
- Hot pink #FF0080 as glow accents, CTA gradients, ribbon color references - NOT flat mint bands
- Typography: use Syne or Space Grotesk + DM Sans (Google Fonts @import at top) - NOT Montserrat/Open Sans studio stack
- Sticky journey-map TOC rail, sticky header, pricing cards (12-week dominant), mobile bottom bar
- FAQ accordion, lightbox, blueprint modal, reduced-motion tier overrides
- CLS-safe: content occupies final layout space; opacity/translateY only for reveals
- No em dashes in content strings (CSS comments ok)
"""
    return _call_anthropic(model=model, system=_system_prompt(), user=user, max_tokens=32000)


def generate_js(model: str) -> str:
    inventory = INVENTORY.read_text(encoding="utf-8")
    user = f"""{_master_block()}

CONTENT INVENTORY (for image URLs and section ids):
{inventory}

TASK: Output ONLY home-3d.js - complete vanilla JS module (no export; IIFE or DOMContentLoaded).

Must implement per master prompt:
- Lazy WebGL init after LCP (requestIdleCallback or setTimeout)
- Three.js scene: abstract athletic female silhouette (NOT sexualized), progress ribbon CatmullRom tube, section-specific 3D states for all 11 scroll sections
- CAMERA_PATH keyframes scrubbed by ScrollTrigger per section transitions described in master prompt
- Pain zones: template sheets, treadmill loop, mirror shards, food icons
- Gallery 8 frames with transformation image textures from inventory
- Globe wireframe section 5, pricing podiums section 6, holographic tool panels section 7, blueprint floor modules section 8
- Lenis + ScrollTrigger integration, scrub 0.8-1.2s
- Tier detection: reduced motion / weak GPU / no WebGL - tiers 0/1/2
- Anchor deep links jump timeline instantly
- Analytics window.bcAnalytics push to dataLayer: hero_cta_click, blueprint_popup_open, blueprint_lead, view_pricing, select_program_6w, select_program_12w, whatsapp_click, ai_tool_click_*, faq_open, scroll depth 25/50/75/100, section reach events
- Currency USD/EUR toggle, dynamic month for scarcity, blueprint popup, exit intent desktop once
- Mobile simplified vertical camera; destroy canvas at FAQ section
- Mouse parallax max 3deg hero; idle CTA pulse sections 4,6,11 once after 5s no scroll
- Keep total 3D layer logic under 350KB unminified is ok; use instancing where possible
"""
    return _call_anthropic(model=model, system=_system_prompt(), user=user, max_tokens=64000)


def main() -> None:
    _load_env()
    OUT.mkdir(parents=True, exist_ok=True)

    # Write master prompt file if missing
    if not MASTER.exists():
        print(f"ERROR: Add master prompt to {MASTER}")
        sys.exit(1)

    model = _resolve_model()
    phase = sys.argv[1] if len(sys.argv) > 1 else "all"

    if phase in ("html", "all"):
        print("Generating index.html via Fable...")
        html = generate_html(model)
        (OUT / "index.html").write_text(html + "\n", encoding="utf-8")
        print(f"Wrote index.html ({len(html)} bytes)")

    if phase in ("css", "all"):
        print("Generating home-3d.css via Fable...")
        css = generate_css(model)
        (OUT / "home-3d.css").write_text(css + "\n", encoding="utf-8")
        print(f"Wrote home-3d.css ({len(css)} bytes)")

    if phase in ("js", "all"):
        print("Generating home-3d.js via Fable...")
        js = generate_js(model)
        (OUT / "home-3d.js").write_text(js + "\n", encoding="utf-8")
        print(f"Wrote home-3d.js ({len(js)} bytes)")

    print("Done. Preview: python3 -m http.server 8080 --directory sites/bootycenter/3d-homepage")


if __name__ == "__main__":
    main()
