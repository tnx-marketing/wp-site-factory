#!/usr/bin/env python3
"""Scaffold a studio template from saved site DNA."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from lib.dna import load_site_dna  # noqa: E402
from lib.templates import create_template, slugify  # noqa: E402


def palette_css(dna: dict) -> str:
    p = dna.get("palette") or {}
    brand = p.get("primary") or p.get("348b518") or "#ea4c89"
    ink = p.get("secondary") or p.get("a44eedb") or p.get("accent") or "#111827"
    body = p.get("text") or p.get("3b17505") or "#4b5563"
    surface = p.get("surface_section_mint") or p.get("surface_section_gray") or "#f5f5f7"
    return f"""    :root {{
      --brand: {brand};
      --ink: {ink};
      --body: {body};
      --bg: #ffffff;
      --bg-alt: {surface};
      --border: #e5e7eb;
      --max: 760px;
    }}"""


def starter_html(dna: dict, title: str, sections: list[str]) -> str:
    site = dna.get("name") or dna.get("site_id")
    section_blocks = []
    for section in sections:
        if section == "hero":
            section_blocks.append(
                f"""  <header class="hero" data-section="hero">
    <div class="wrap">
      <p class="label">{site}</p>
      <h1>{title}</h1>
      <p>Lead with the reader problem, then show how {site} solves it with calm, confident copy.</p>
      <a class="btn" href="#">Primary action</a>
    </div>
  </header>"""
            )
        elif section == "offerings":
            section_blocks.append(
                """  <section data-section="offerings">
    <div class="wrap">
      <h2>What you get</h2>
      <div class="grid-3">
        <article class="card"><h3>Outcome one</h3><p>Specific benefit tied to the industry.</p></article>
        <article class="card"><h3>Outcome two</h3><p>Proof-led detail, not filler.</p></article>
        <article class="card"><h3>Outcome three</h3><p>Clear next step for the buyer.</p></article>
      </div>
    </div>
  </section>"""
            )
        elif section == "trust":
            section_blocks.append(
                """  <section class="trust" data-section="trust">
    <div class="wrap">
      <h2>Why clients trust us</h2>
      <div class="stats">
        <div><h3>Metric</h3><p>Human-readable label</p></div>
        <div><h3>Metric</h3><p>Human-readable label</p></div>
        <div><h3>Metric</h3><p>Human-readable label</p></div>
      </div>
    </div>
  </section>"""
            )
        elif section == "cta":
            section_blocks.append(
                f"""  <section class="cta" data-section="cta">
    <div class="wrap">
      <h2>Ready to start?</h2>
      <p>One sentence that removes friction before the click.</p>
      <a class="btn" href="#">Start with {site}</a>
    </div>
  </section>"""
            )
        else:
            section_blocks.append(
                f"""  <section data-section="{section}">
    <div class="wrap">
      <h2>{section.replace("-", " ").title()}</h2>
      <p>Designed section placeholder. Replace with industry-specific copy.</p>
    </div>
  </section>"""
            )

    css = palette_css(dna)
    body = "\n\n".join(section_blocks)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} | {site}</title>
  <style>
{css}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: Inter, "Open Sans", system-ui, sans-serif; color: var(--body); background: var(--bg); line-height: 1.6; }}
    h1, h2, h3 {{ color: var(--ink); line-height: 1.2; }}
    h1 {{ font-size: 44px; }}
    h2 {{ font-size: 30px; }}
    h3 {{ font-size: 18px; }}
    .wrap {{ max-width: var(--max); margin: 0 auto; padding: 0 24px; }}
    .label {{ font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--body); }}
    .hero {{ background: var(--bg-alt); text-align: center; padding: 88px 24px; }}
    .hero p {{ max-width: 560px; margin: 16px auto 28px; }}
    section {{ padding: 72px 24px; }}
    .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 28px; }}
    .card {{ border: 1px solid var(--border); border-radius: 12px; padding: 22px; background: #fff; }}
    .trust {{ background: var(--bg-alt); }}
    .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 28px; text-align: center; }}
    .cta {{ text-align: center; }}
    .btn {{ display: inline-block; background: var(--brand); color: #fff; padding: 14px 28px; border-radius: 8px; text-decoration: none; font-weight: 600; }}
    @media (max-width: 768px) {{
      h1 {{ font-size: 34px; }}
      .grid-3, .stats {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a design studio template")
    parser.add_argument("--site", required=True, help="Site id from sites/registry.json")
    parser.add_argument("--title", required=True, help="Template title")
    parser.add_argument("--id", dest="template_id", help="Optional template folder id")
    parser.add_argument(
        "--sections",
        default="hero,offerings,trust,cta",
        help="Comma-separated section ids (used for data-section + comments)",
    )
    args = parser.parse_args()

    dna = load_site_dna(args.site)
    sections = [s.strip() for s in args.sections.split(",") if s.strip()]
    html = starter_html(dna, args.title, sections)
    meta = create_template(
        title=args.title,
        site_id=args.site,
        preview_html=html,
        sections=sections,
        notes=f"Scaffolded from {dna.get('design_reference_path')}",
        palette={k: v for k, v in (dna.get("palette") or {}).items() if isinstance(v, str)},
        template_id=args.template_id or slugify(f"{args.site}-{args.title}"),
    )
    print(f"Created template: {meta['id']}")
    print(f"Preview: http://127.0.0.1:8765/?template={meta['id']}")


if __name__ == "__main__":
    main()
