# Booty Center 3D Scroll Homepage - Master Build Spec

This is the authoritative build specification for the standalone scroll-driven 3D homepage prototype at `sites/bootycenter/3d-homepage/`. Every rebuild of this page must satisfy this document.

## 0. Hard constraints

- **Do NOT use any prior wp-site-factory design system.** No `bootycenter-premium-flat`, no studio design styles, no flat mint `#F5FDEF` bands, no Elementor card patterns, no Montserrat or Open Sans studio typography. This page defines its own cinematic 3D visual language from zero.
- All factual content (prices, quotes, names, credentials, URLs, image URLs) comes **only** from `content-inventory.json`. Never invent stats, refund terms, or credentials. Every inventory URL must be reproduced exactly.
- No em or en dashes anywhere; regular hyphens only. No emojis.
- Punctuation after quoted words goes outside the quotes.

## 1. Concept and 3D metaphor

The page is a single continuous cinematic descent-and-ascent: the visitor scrolls through the story of a transformation. A fixed WebGL canvas (`canvas#bc-world`) renders one persistent world behind glass content panels. The central actor is an **abstract athletic silhouette figure**: a faceted, featureless, procedural mannequin that reads as a strength symbol, never a body render, never sexualized. A glowing pink **progress ribbon** draws itself along the journey as the page scrolls, from 0% at the hero to 100% at the summit finale.

Atmosphere: deep night gradients (near-black ink to dark violet), volumetric pink glow from `#FF0080` used strictly as light and accent, never as flat fill. Content sits on glassmorphism panels floating above the world.

## 2. Stack

- **Three.js r160** (module build via import map, exposed to the deferred classic script).
- **GSAP 3 + ScrollTrigger** for scroll-scrubbed camera and object states.
- **Lenis** for smooth scroll (tier 2 only), driven by the GSAP ticker.
- Plain HTML/CSS/JS, no build step. Open `index.html` directly or serve the folder.

## 3. The 12 sections

Each section is a semantic `<section>` with `data-section` and an `id` anchor. Approximate desktop stage heights total ~1520vh.

| # | id | Content | 3D state |
|---|----|---------|----------|
| 1 | `hero` | H1, slogan, proof line (3,200+ women, since 2009, worldwide), primary CTAs | Figure idle breathing on a dark platform, ribbon at 0%, slow drift camera |
| 2 | `pain` | The 4 pain points | **4 pain zones**: dark ember orbs orbit and press in on the figure, camera low and close |
| 3 | `imagine` | The turn: what life looks like after | Orbs dissolve, figure straightens, first pink rim light, camera rises |
| 4 | `transformations` | 8 real transformation images | **8 transformation frame gallery**: glowing 3D frames arc around the figure and sweep past the camera |
| 5 | `results` | Testimonials + student video moments | **Wireframe globe** spins up (worldwide clients), light points pulse |
| 6 | `blueprint` | Free 28-Day Booty Blueprint lead magnet | **Blueprint book**: an oversized 3D book opens its cover under a spotlight |
| 7 | `pricing` | Kickstarter vs Success Path, currency toggle, scarcity line | **Pricing podiums**: two lit podiums rise, the 12-week podium taller with a badge halo |
| 8 | `value` | Gym cost comparison, no-brainer framing | Podiums recede, a single beam weighs the scene, camera pulls wide |
| 9 | `tools` | Free AI tools: body scanner, meal tracker, lab results | **AI holograms**: three translucent hologram panels orbit the figure |
| 10 | `method` | 5 approach steps + 4 whats-included modules | **Floor modules** rise as slabs; **5 ribbon waypoints** ignite one by one along the ribbon |
| 11 | `coaches` | 5 coaches with real credentials, Harvard/Stanford links | Camera eye-level trust shot, warm key light, waypoints behind |
| 12 | `faq` | 6-8 FAQ items matching FAQPage JSON-LD word for word | **Summit finale** fires on entry (figure on the peak, ribbon 100%, particle bloom), then the canvas is destroyed |

After `faq`: final CTA band and footer (no canvas behind them).

## 4. SEO requirements

- `<title>`: `Personalized Glute Training: Proven 12-Week Programs`
- Exactly one H1: `Personalized Glute Training Programs: Real Coaches, Guaranteed Results`
- Meta description, canonical `https://bootycenter.com/`, Open Graph, Twitter card.
- 2500+ visible words.
- JSON-LD `@graph`: `Organization` (foundingDate 2009, logo, sameAs Instagram + TikTok), `WebSite`, two `Product` nodes with USD offers (Kickstarter $295, Success Path $545) and exact product URLs, `FAQPage` whose questions and answers match the rendered FAQ word for word.
- Internal links to all inventory `internal_links` URLs, exact paths.
- GTM container `GTM-K2LS2BTR`: head snippet plus body `<noscript>` iframe.

## 5. Visual language (new, cinematic)

- Fonts: **Syne** (display, 700/800) and **DM Sans** (body, 400/500/700) from Google Fonts.
- Background: layered dark gradients, `#07060B` to `#151022`, with fixed radial glow fields.
- Panels: glassmorphism (translucent white 4-8%, `backdrop-filter: blur`, 1px light border, deep shadow).
- `#FF0080` appears only as glow, gradient light, rim accents, focus rings, and the ribbon. Never as a flat section background. No mint anywhere.
- Journey map TOC: fixed vertical waypoint list (desktop) with a fill line tracking scroll progress.
- Sticky glass header, mobile bottom action bar, blueprint modal, currency toggle pills, FAQ accordion.

## 6. Performance and degradation tiers

Detected at load, applied as a `bc-tier-N` body class:

- **Tier 2**: WebGL + capable GPU + motion allowed. Full scene, Lenis, scrubbed camera, all 3D states.
- **Tier 1**: WebGL but weak GPU (software renderer, few cores, small high-dpi phones). One static composed frame, no scrub, native scroll.
- **Tier 0**: no WebGL or `prefers-reduced-motion: reduce`. Canvas hidden, stage heights collapse, plain readable page.

WebGL boots **lazily after LCP** (window load + idle callback). When the visitor reaches `faq`, the render loop stops, resources are disposed, and the canvas is removed (summit finale has already played).

## 7. Interactions and analytics

`window.dataLayer` events: `bc_experience_tier`, `bc_section_view` (first mid-viewport crossing per section), `bc_cta_click` (`cta_label`, `cta_destination`), `bc_currency_toggle`, `bc_blueprint_form` (open/submit/close + source), `bc_exit_intent`, `generate_lead` on blueprint submit.

- **Currency toggle**: USD/EUR pills swap every price via `data-usd`/`data-eur` nodes. Prices exact: Kickstarter $295 / EUR 255, Success Path $545 / EUR 475.
- **Blueprint popup**: opened by blueprint CTAs and by desktop **exit intent** (once per visit). Submit reveals the exact PDF link. Reassurance line: "No credit card - instant download".
- **Scarcity line**: "Only 12 spots left for {MONTH} intake." with a dynamic month that rolls to the next month after the 20th.
- FAQ accordion via native `details`/`summary`.

## 8. Files

| File | Purpose |
|------|---------|
| `MASTER_PROMPT.md` | This spec |
| `index.html` | Full page markup, SEO, JSON-LD, GTM |
| `home-3d.css` | Cinematic dark stylesheet, stage heights, all UI |
| `home-3d.js` | Tier detection, Three.js world, GSAP ScrollTrigger states, Lenis, analytics, currency, modal, exit intent |
| `content-inventory.json` | Single source of factual truth |
| `README.md` | Scroll timeline map and event reference |
