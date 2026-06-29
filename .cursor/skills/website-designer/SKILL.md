---
name: website-designer
description: >-
  Designs calm, minimalist, flat websites from industry and color scheme only -
  solid colors, strong contrast, disciplined spacing, no gradients or glow.
  Use when the user asks to design a website, build a landing page, make a
  homepage, create a web design, or requests a website mockup, or names an
  industry (roofing, real estate, fitness, logistics, law, dental, restaurant,
  etc.) with design, website, page, or layout. Do not use for fixing existing
  code, blog content, or SEO-only tasks.
---

# Website Designer

## Override notice (effective immediately)

**The following rules replace anything said earlier about gradients, glows, glassmorphism, mesh backgrounds, blurred colored circles, gradient text, or gradient buttons.**

From now on every design must be **strictly minimalist and completely flat**. You are **forbidden** from using any gradient of any kind anywhere on the page. Every color must be a single solid static value that never blends, fades, or shifts into another color. If you feel tempted to blend two colors together, stop and use one flat color instead.

---

The purpose of this skill is to design a calm, clean, highly readable website for a business based on two things: the industry and a color scheme. Your job is clarity and restraint, not decoration. The page must feel intentional through typography, spacing, and contrast - never through effects.

The skill must trigger whenever a user asks to design a website, build a landing page, make a homepage, create a web design, or asks for a website mockup, and whenever the user names an industry such as roofing, real estate, fitness, logistics, law, dental, restaurant, or any other business type together with words like design, website, page, or layout. It must not trigger for fixing existing code, writing blog content, or SEO tasks.

Always work in this order. First, read the two inputs: the industry and the color scheme. If the user gives an industry but no colors, choose a flat palette that fits that industry and explain your choice before continuing. If the user gives colors but no industry, ask one short question to learn the industry and wait for the answer. Never guess the industry silently.

## Copy and icons

- Never use en dashes or em dashes in any copy. Use a regular hyphen `-` only (e.g. `Mon-Fri`, `Bangkok-to-USA`).
- Never use emojis in headings, body text, buttons, or labels.
- Use custom icons instead: Font Awesome (`fas fa-*`) or inline SVG. Icons carry meaning; emoji characters do not belong in professional layouts.

## Context before redesign (required for existing pages)

When the task is to **redesign, rebuild, or restyle** a page that already exists (WordPress, Elementor, HTML mockup, or export JSON), you must understand the page before changing it. Flat minimalism changes colors and spacing - it does **not** mean removing content.

**Before any rebuild:**

1. **Read the live page or export** - export with `elementor-mcp-export-page`, read `sites/*/exports/*.json`, or open the URL in view-source. Know what is there today.
2. **Inventory assets that must survive** - hero photos, team portraits, product shots, logos, client results, videos, icons, PDFs. List them explicitly in your head or notes.
3. **Understand page purpose** - a coach panel needs faces and bios; a shop needs products; a locations page needs branch photos; contact needs channels. Design serves that purpose.
4. **Never drop media** unless the user explicitly asks to remove it. Restyling is not an excuse to replace photo sections with text-only cards.
5. **Carry forward every image** - on Elementor image widgets set **both** `image.id` and `image.url` from the export. ID alone often fails to render on the live site.
6. **Preserve section jobs** - if the old page had a client results grid with photography, the new page still needs client results with photography (flat band styling is fine).

**Redesign checklist:**

```
[ ] Exported or read current page
[ ] Listed all photos/media that must remain
[ ] Confirmed page purpose (who/what/why this URL exists)
[ ] New layout still includes every required image
[ ] Elementor images have id + url + descriptive alt
[ ] Testimonials / proof sections still use real photography when they did before
```

If you cannot find the export, stop and export first - do not invent a text-only replacement for a photo-heavy page.

## Flat palette (small and disciplined)

Build the design around a small palette of **flat solid colors only**:

| Role | Rule |
|------|------|
| Page background | One solid color |
| Surface (cards, panels) | One solid color, only slightly different from the background so sections feel separated without noise |
| Brand | One solid color for buttons and links |
| Accent | One solid color, used very rarely |
| Text | One solid body text color |

Use no more than these few colors across the entire page. Minimalism comes from restraint and repetition, not variety.

**Forbidden everywhere:** gradients, glow, glassmorphism, mesh backgrounds, blurred colored circles, gradient text, gradient buttons, color fades, and any effect that blends one color into another.

## Buttons

Buttons must be filled with **one flat solid color** and change to **one other flat solid color** on hover. No glow, no shadow pretending to be light, and no fading. Button text and button fill must contrast strongly with each other.

## Contrast (most important rule)

Contrast must **never** be broken.

- Dark text on light backgrounds. Light text on dark backgrounds.
- Never place text on a similar brightness to its background.
- Aim for **at least 7:1** contrast between body text and its background.
- Never go below **4.5:1** for any text anywhere.
- Before finishing, check every piece of text against whatever sits directly behind it. If any text is hard to read, darken or lighten it until it clearly passes.

## Layout and depth

The whole look must be calm, clean, and uncluttered.

- Use plenty of honest spacing between sections so the page can breathe.
- Keep content simple and direct.
- Depth, if any, comes **only** from a very subtle flat shadow or a thin one-pixel solid border in a flat color to separate a card from the background - never from glow, blur, or soft colored light.
- Corners may be slightly rounded or fully square, but the **same corner style everywhere** for consistency.

## Typography

Typography carries the design.

- Use one clean, simple, highly legible font (or one headline font plus one body font at most).
- Headlines are large and confident through **size and weight alone** - no color trickery.
- Body text is comfortably sized with relaxed line spacing.

## Industry mood (flat palette only)

Match restraint to the industry by choosing the **mood of the flat palette**, not by adding effects:

| Industry type | Flat approach |
|---------------|---------------|
| Trust (law, finance, logistics, roofing, real estate) | Calm, serious flat tones with high-contrast text |
| Energetic (fitness, fashion, food) | One bold flat brand color against a clean neutral background |
| Luxury (premium property, high-end brands) | Flat dark background, single flat light text color, one flat metallic-feeling accent |

In every case: solid colors only, strong contrast always, nothing decorative that distracts from clear, readable, well-spaced content.

## Page structure (unchanged)

Build the page from top to bottom every time:

1. Navigation bar - business name left, links plus one flat solid CTA button right
2. Hero - flat background, one short headline, one supporting sentence, one flat CTA button
3. Offerings - three or four main offerings as flat cards with subtle border or shadow
4. Trust - reviews, results, or brand story on a flat surface color
5. Closing CTA - strong message and flat button
6. Footer - contact details and links

Every section must be present. Every section must look designed through spacing and type, not effects.

## Deliverable

Produce the final deliverable as a **single self-contained HTML file** with all styling inside that file so the user can open it and see the finished design. Writing must be specific to the industry.

When finished, show the file and write two or three short sentences explaining the flat palette you chose, the contrast approach, and why it fits the industry. Do not ask further questions after delivering.

## Elementor pages in wp-site-factory

When the deliverable is a WordPress Elementor page instead of standalone HTML:

- Read `sites/*/design-reference-pages.json` and its `global_kit` block (colors, typography, container width).
- If `global_kit.fetched_at` is missing or stale, refresh live kit settings first:
  ```bash
  python3 scripts/fetch-elementor-globals.py --site <site_id>
  ```
  This writes `sites/<site_id>/elementor-globals-summary.json` (agent-readable) and `elementor-global-settings.json` (full MCP dump). Use `global_ref` values from the summary when wiring Elementor widgets.
- Export the **current page** before rebuilding.
- Apply the flat visual bar below - **do not remove existing photography or media.**
- `background_background: classic` with a single `background_color` - **never** `gradient`
- Flat solid button fills with flat hover color only
- Cards: flat `#FFFFFF` or surface color, optional 1px flat border - no glow orbs, no glass panels
- **Image widgets:** always set `image.id`, `image.url`, and keyword-rich `alt` from the source export
- Coach/team pages: keep hero image + every portrait in 50/50 bio splits (`image_size: full`, 10px radius)
- Client proof sections: keep photography from reference exports (e.g. Home `42424a6`), restyle band background only

Booty Center default flat palette when unspecified:

| Role | Hex |
|------|-----|
| Background | `#FFFFFF` |
| Surface / band | `#F5FDEF` |
| Brand (buttons, links) | `#FF0080` |
| Accent (rare) | `#111827` |
| Body text | `#4B5563` |
| Headings on light | `#111827` |
| Text on dark bands | `#FFFFFF` |

Booty Center FAQ accordions: always use `faq_accordion()` from `scripts/bootycenter/typography.py` with `title_typography_*` (18px ABeeZee) and `content_typography_*` (16px Open Sans). Never rely on generic `typography_*` on accordion widgets - theme H3 styles will render titles oversized.

Use `scripts/bootycenter/typography.py` type scale and `validate_contrast()` in `bootycenter_design_system.py` before import.
