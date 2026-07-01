"""Pre-publish SEO quality gate for studio shots (HTML + deploy meta)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Check:
    name: str
    passed: bool
    detail: str
    required: bool = True


@dataclass
class GateReport:
    site_id: str
    template_id: str
    page_type: str
    checks: list[Check] = field(default_factory=list)
    word_count: int = 0
    estimated_score: int = 0

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks if c.required)

    def to_dict(self) -> dict[str, Any]:
        return {
            "site_id": self.site_id,
            "template_id": self.template_id,
            "page_type": self.page_type,
            "passed": self.passed,
            "estimated_score": self.estimated_score,
            "word_count": self.word_count,
            "checks": [
                {"name": c.name, "passed": c.passed, "required": c.required, "detail": c.detail}
                for c in self.checks
            ],
        }


def strip_tags(html: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def count_tag(html: str, tag: str) -> int:
    return len(re.findall(rf"<{tag}\b[^>]*>", html, flags=re.I))


def _host_matches_site(netloc: str, site_host: str) -> bool:
    """True only for the marketing site host, not app.* or other subdomains."""
    netloc = (netloc or "").lower().split(":")[0]
    if netloc.startswith("www."):
        netloc = netloc[4:]
    host = (site_host or "").lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return bool(host) and netloc == host


def extract_links(html: str, site_host: str) -> tuple[list[str], list[str]]:
    internal: list[str] = []
    external: list[str] = []
    for href in re.findall(r"""href=["']([^"'#]+)["']""", html, flags=re.I):
        href = href.strip()
        if href.startswith("/"):
            internal.append(href)
            continue
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        parsed = urlparse(href)
        if not parsed.netloc:
            continue
        if site_host and _host_matches_site(parsed.netloc, site_host):
            internal.append(href)
        elif parsed.scheme in ("http", "https"):
            external.append(href)
    return internal, external


def _site_config(site_id: str) -> dict[str, Any]:
    path = ROOT / "sites" / site_id / "site.json"
    if path.exists():
        return json.loads(path.read_text())
    return {}


def _site_host(site_id: str) -> str:
    url = _site_config(site_id).get("url") or ""
    return urlparse(url).netloc


def is_contact_page(*, slug: str = "", page_title: str = "", page_type: str = "") -> bool:
    slug_l = (slug or "").strip().lower()
    title_l = (page_title or "").strip().lower()
    if page_type == "contact":
        return True
    if slug_l in ("contact-us", "contact"):
        return True
    return title_l in ("contact us", "contact") or title_l.startswith("contact ")


def min_seo_score_for_page(
    site: dict[str, Any],
    *,
    slug: str = "",
    page_title: str = "",
    page_type: str = "",
) -> int:
    if is_contact_page(slug=slug, page_title=page_title, page_type=page_type):
        return int(site.get("seo_min_score_contact", 80))
    return int(site.get("seo_min_score", 80))


def _cluster_keywords(site_id: str) -> list[dict[str, Any]]:
    path = ROOT / "sites" / site_id / "topic-clusters.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    rows: list[dict[str, Any]] = []
    for key in ("pillars", "hubs", "spokes"):
        for item in data.get(key, []):
            if isinstance(item, dict):
                rows.append(item)
    return rows


def extract_seo_from_html(
    html: str,
    *,
    page_title: str = "",
    existing: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Pull Rank Math fields from preview HTML head and body when deploy.seo is empty."""
    seo = {k: str(v).strip() for k, v in (existing or {}).items() if v}

    title_m = re.search(r"<title>([^<]+)</title>", html, re.I)
    if title_m and not seo.get("title"):
        seo["title"] = title_m.group(1).strip()[:60]

    desc_m = re.search(
        r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)["\']',
        html,
        re.I,
    )
    if desc_m and not seo.get("description"):
        seo["description"] = desc_m.group(1).strip()[:160]

    if not seo.get("focus_keyword"):
        h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
        h1_text = strip_tags(h1.group(1)).strip() if h1 else ""
        plain = strip_tags(html).lower()
        # Prefer shorter lane-style keyword from description or H1.
        desc = seo.get("description") or ""
        if desc and len(desc.split()) <= 12:
            seo["focus_keyword"] = desc.split(".")[0].strip()[:60]
        for candidate in (h1_text, page_title.strip()):
            if candidate and candidate.lower() in plain:
                words = candidate.split()
                seo["focus_keyword"] = " ".join(words[:7]) if len(words) > 7 else candidate
                break
        if not seo.get("focus_keyword") and h1_text:
            seo["focus_keyword"] = h1_text[:60]

    return seo


def cannibalization_hits(site_id: str, keyword: str, slug: str, template_id: str) -> list[str]:
    if not keyword:
        return []
    hits: list[str] = []
    kw = keyword.lower()
    kw_slug = kw.replace(" ", "-")
    for item in _cluster_keywords(site_id):
        url = item.get("url") or ""
        pk = (item.get("primary_keyword") or "").lower()
        if pk and kw in pk and template_id not in url:
            hits.append(f"cluster overlap: {url}")
        if kw_slug in (url or "").lower() and template_id not in url:
            hits.append(f"URL overlap: {url}")
    if slug and kw_slug in slug.lower():
        pass
    return hits[:5]


def _checklist_score(checks: list[Check]) -> int:
    required = [c for c in checks if c.required]
    if not required:
        return 0
    passed = sum(1 for c in required if c.passed)
    return int(round(100 * passed / len(required)))


def run_shot_gate(
    html: str,
    *,
    site_id: str,
    template_id: str = "",
    focus_keyword: str = "",
    seo_title: str = "",
    meta_description: str = "",
    canonical_path: str = "",
    page_type: str = "standard",
    slug: str = "",
    page_title: str = "",
    min_score: int | None = None,
) -> GateReport:
    site = _site_config(site_id)
    gate_cfg = site.get("seo_gate") or {}
    host = _site_host(site_id)
    report = GateReport(site_id=site_id, template_id=template_id, page_type=page_type)

    min_internal = int(gate_cfg.get("min_internal_links", 3))
    min_external = int(gate_cfg.get("min_external_links", 1))
    if page_type in ("hub", "guide"):
        min_words = int(gate_cfg.get("long_form_words", 2500))
    else:
        min_words = int(gate_cfg.get("standard_words", 600))

    report.checks.append(Check("focus_keyword", bool(focus_keyword.strip()), focus_keyword or "missing"))
    report.checks.append(Check("seo_title", bool(seo_title.strip()), seo_title[:80] or "missing"))
    title_len = len(seo_title.strip())
    report.checks.append(
        Check(
            "seo_title_length",
            30 <= title_len <= 60 if seo_title else False,
            f"{title_len} chars (target 30-60)",
            required=False,
        )
    )
    desc_len = len(meta_description.strip())
    report.checks.append(
        Check(
            "meta_description",
            bool(meta_description.strip()),
            f"{desc_len} chars" if meta_description else "missing",
        )
    )
    report.checks.append(
        Check(
            "meta_description_length",
            120 <= desc_len <= 160 if meta_description else False,
            f"{desc_len} chars (target 120-160)",
            required=False,
        )
    )
    report.checks.append(Check("canonical", bool(canonical_path.strip()), canonical_path or "missing"))

    plain = strip_tags(html)
    report.word_count = len(plain.split()) if plain else 0
    report.checks.append(
        Check(
            "word_count",
            report.word_count >= min_words,
            f"words={report.word_count}, min={min_words}",
            required=page_type in ("hub", "guide", "service"),
        )
    )

    h1_count = count_tag(html, "h1")
    report.checks.append(Check("one_h1", h1_count == 1, f"h1_count={h1_count}"))

    h2_count = count_tag(html, "h2")
    report.checks.append(
        Check("section_headings", h2_count >= 2, f"h2_count={h2_count}", required=page_type in ("hub", "guide"))
    )

    internal, external = extract_links(html, host)
    report.checks.append(
        Check("internal_links", len(internal) >= min_internal, f"count={len(internal)}, min={min_internal}")
    )
    report.checks.append(
        Check(
            "external_links",
            len(external) >= min_external,
            f"count={len(external)}, min={min_external}",
            required=page_type in ("hub", "guide", "service"),
        )
    )

    if focus_keyword:
        density = plain.lower().count(focus_keyword.lower())
        report.checks.append(
            Check(
                "keyword_in_content",
                focus_keyword.lower() in plain.lower(),
                f"keyword={focus_keyword}, occurrences={density}",
            )
        )

    img_count = len(re.findall(r"<img\b", html, flags=re.I))
    report.checks.append(
        Check("content_images", img_count >= 1, f"img_count={img_count}", required=False)
    )

    faq_markers = len(re.findall(r'data-section=["\']faq', html, flags=re.I))
    report.checks.append(
        Check(
            "faq_section",
            faq_markers >= 1,
            "FAQ section present" if faq_markers else "no FAQ section",
            required=page_type in ("guide", "hub"),
        )
    )

    cannibal = cannibalization_hits(site_id, focus_keyword, slug, template_id)
    report.checks.append(
        Check(
            "no_cannibalization",
            len(cannibal) == 0,
            "; ".join(cannibal) if cannibal else "no overlap found",
            required=False,
        )
    )

    from lib.rankmath_score import estimate_rankmath_score

    contact = is_contact_page(slug=slug, page_title=page_title, page_type=page_type)
    if contact and page_type == "standard":
        page_type = "contact"
    rm = estimate_rankmath_score(
        html,
        focus_keyword=focus_keyword,
        seo_title=seo_title,
        meta_description=meta_description,
        slug=slug,
        has_featured_image=True,
        featured_image_alt=focus_keyword,
        is_contact_page=contact,
    )
    report.estimated_score = rm.score
    for rc in rm.checks:
        report.checks.append(
            Check(
                f"rankmath_{rc.name}",
                rc.passed,
                f"{rc.detail} ({rc.weight}pt)",
                required=rc.weight >= 6
                and rc.name != "word_count_2500"
                and not (contact and rc.name == "word_count_2500"),
            )
        )

    target = min_score if min_score is not None else min_seo_score_for_page(
        site, slug=slug, page_title=page_title, page_type=page_type
    )
    report.checks.append(
        Check(
            "estimated_score",
            report.estimated_score >= target,
            f"rankmath={report.estimated_score}, min={target}",
        )
    )
    checklist = _checklist_score(
        [c for c in report.checks if not c.name.startswith("rankmath_") and c.name != "estimated_score"]
    )
    report.checks.append(
        Check(
            "content_checklist",
            checklist >= 80,
            f"checklist={checklist}/100",
            required=False,
        )
    )

    return report


def gate_from_template_meta(meta: dict[str, Any], html: str, *, optimized: bool = False) -> GateReport:
    deploy = meta.get("deploy") or {}
    seo = deploy.get("seo") or {}
    if not optimized:
        from lib.rankmath_optimize import optimize_for_rankmath

        site = _site_config(str(meta.get("site_id") or ""))
        brand = (site.get("name") or "Thai Nexus").strip()
        html, seo, _ = optimize_for_rankmath(
            html,
            {k: str(v) for k, v in seo.items()},
            page_title=str(meta.get("title") or ""),
            slug=str(deploy.get("slug") or ""),
            brand=brand,
        )
    return run_shot_gate(
        html,
        site_id=str(meta.get("site_id") or ""),
        template_id=str(meta.get("id") or ""),
        focus_keyword=str(seo.get("focus_keyword") or ""),
        seo_title=str(seo.get("title") or ""),
        meta_description=str(seo.get("description") or ""),
        # seo may be optimized in-memory for accurate Rank Math estimate
        canonical_path=str(deploy.get("canonical_path") or ""),
        page_type=str(deploy.get("page_type") or "standard"),
        slug=str(deploy.get("slug") or ""),
        page_title=str(meta.get("title") or ""),
    )
