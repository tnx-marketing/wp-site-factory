"""Staff playbook: Cursor rules + skills injected into studio agent prompts."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SITE_RULES: dict[str, list[str]] = {
    "thainexus": [
        ".cursor/rules/thainexus-content-design.mdc",
        ".cursor/rules/thainexus-crawlability-seo.mdc",
    ],
    "bootycenter": [
        ".cursor/rules/bootycenter-content-design.mdc",
        ".cursor/rules/bootycenter-crawlability-seo.mdc",
    ],
}

SHARED_SKILLS = [
    ".cursor/skills/dribbble-design-studio/SKILL.md",
    ".cursor/skills/website-designer/SKILL.md",
    ".cursor/rules/wp-site-factory.mdc",
]

STUDIO_CONTENT_RULES = """
Studio content rules (mandatory for all generated copy):
- Never use en dashes or em dashes. Use a regular hyphen `-` only.
  Example: `Bangkok-to-USA` not `Bangkok–USA` or `Bangkok—USA`.
- Never use emojis in page content, headings, buttons, or labels.
- Use Font Awesome icons (`<i class="fas fa-*"></i>`) or site custom SVGs from the media library instead of emojis.
- Do not use Unicode symbols as decorative stand-ins for icons (no checkmark emoji, rocket emoji, etc.).
"""

SEO_GATE_SUMMARY = """
SEO publish gate (required before live publish):
- Page must be published with index,follow and canonical set
- Rank Math title 30-60 chars, meta description under ~160 chars
- One H1 only; logical H2/H3 hierarchy
- Minimum internal links: 3 (guides), external authority link where relevant
- FAQ accordion text must match visible HTML (no schema-only FAQs)
- Run rankmath-optimize; never fake score 100 unless all gate checks pass
- Booty Center minimum gate score 90; Thai Nexus minimum 80
- Long-form guides target 2500+ words in designed sections
- Hub/spoke internal linking per topic-clusters.json
- Logistics pages: Hua Hin + Bangkok from locations.json only
"""


def _read(rel: str) -> str:
    path = ROOT / rel
    if not path.exists():
        return ""
    text = path.read_text()
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            text = parts[2].strip()
    return text.strip()


def load_playbook(site_id: str) -> str:
    chunks = [
        "# Staff playbook (mandatory for design + SEO)",
        STUDIO_CONTENT_RULES,
        SEO_GATE_SUMMARY,
    ]
    for rel in SITE_RULES.get(site_id, SITE_RULES.get("thainexus", [])):
        body = _read(rel)
        if body:
            chunks.append(f"\n## {rel}\n{body}")
    for rel in SHARED_SKILLS:
        body = _read(rel)
        if body:
            chunks.append(f"\n## {rel}\n{body}")

    loc = ROOT / "sites" / site_id / "locations.json"
    clusters = ROOT / "sites" / site_id / "topic-clusters.json"
    if loc.exists():
        chunks.append(f"\n## locations.json\n{loc.read_text()[:8000]}")
    if clusters.exists():
        chunks.append(f"\n## topic-clusters.json\n{clusters.read_text()[:8000]}")

    site_json = ROOT / "sites" / site_id / "site.json"
    if site_json.exists():
        chunks.append(f"\n## site.json\n{site_json.read_text()}")

    return "\n".join(chunks)
