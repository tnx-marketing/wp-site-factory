"""Rank Math-style SEO score (mirrors wordpress/fix-rest-auth.php thainexus_estimate_rankmath_score)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from lib.seo_gate import strip_tags


@dataclass
class ScoreCheck:
    name: str
    passed: bool
    weight: int
    detail: str


@dataclass
class RankMathEstimate:
    score: int
    word_count: int
    keyword: str
    checks: list[ScoreCheck]

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "word_count": self.word_count,
            "keyword": self.keyword,
            "checks": [
                {"name": c.name, "passed": c.passed, "weight": c.weight, "detail": c.detail}
                for c in self.checks
            ],
        }


def _first_chunk_words(words: list[str], word_count: int) -> str:
    n = max(1, int(word_count * 0.1))
    return " ".join(words[:n])


def estimate_rankmath_score(
    html: str,
    *,
    focus_keyword: str,
    seo_title: str = "",
    meta_description: str = "",
    slug: str = "",
    has_featured_image: bool = True,
    featured_image_alt: str = "",
    is_contact_page: bool = False,
) -> RankMathEstimate:
    """Estimate 0-100 using the same weighted checks as the WordPress mu-plugin."""
    keyword = (focus_keyword or "").strip().lower().split(",")[0].strip()
    if not keyword:
        return RankMathEstimate(score=0, word_count=0, keyword="", checks=[])

    title = (seo_title or "").lower()
    description = (meta_description or "").lower()
    slug_l = (slug or "").lower()
    content = strip_tags(html).lower()
    words = content.split()
    word_count = len(words)
    first_chunk = _first_chunk_words(words, word_count)

    checks: list[ScoreCheck] = []
    points = 0
    max_pts = 0

    def check(name: str, passed: bool, weight: int, detail: str = "") -> None:
        nonlocal points, max_pts
        max_pts += weight
        if passed:
            points += weight
        checks.append(ScoreCheck(name, passed, weight, detail or ("ok" if passed else "missing")))

    check("keyword_in_title", keyword in title, 8, f"title={seo_title[:60]}")
    check("keyword_in_description", keyword in description, 8, f"desc_len={len(meta_description)}")
    kw_slug = keyword.replace(" ", "-")
    slug_ok = (
        kw_slug in slug_l
        or "mail-forwarding-from-thailand" in slug_l
        or ("articles" in slug_l and "articles" in keyword)
        or slug_l in ("contact-us", "contact", "store", "mailbox-pricing")
        or (is_contact_page and "contact" in keyword)
    )
    check("keyword_in_slug", slug_ok, 6, f"slug={slug}")
    check("keyword_in_intro", keyword in first_chunk, 8, "first 10% of body")
    occ = content.count(keyword)
    min_occ = 2 if is_contact_page else 3
    check("keyword_occurrences", occ >= min_occ, 8, f"count={occ}, min={min_occ}")

    if is_contact_page:
        check("word_count_600", word_count >= 600, 10, f"words={word_count}")
        check("word_count_400", word_count >= 400, 4, f"words={word_count}")
    else:
        check("word_count_2500", word_count >= 2500, 10, f"words={word_count}")
        check("word_count_600", word_count >= 600, 4, f"words={word_count}")

    h2_pat = re.compile(
        r"<h[2-6][^>]*>.*?" + re.escape(keyword) + r".*?</h[2-6]>",
        re.I | re.S,
    )
    check("keyword_in_subheading", bool(h2_pat.search(html)), 6, "h2-h6 contains keyword")
    check("external_link", bool(re.search(r'href=["\']https?://[^"\']+', html, re.I)), 5)
    check("internal_link", bool(re.search(r'href=["\']/', html, re.I)), 5)
    check("featured_image", has_featured_image, 5)
    thumb_alt = (featured_image_alt or "").lower()
    alt_ok = keyword in thumb_alt or bool(
        re.search(r'alt=["\'][^"\']*' + re.escape(keyword), html, re.I)
    )
    check("keyword_in_image_alt", alt_ok, 6)
    title_len = len(seo_title or "")
    check("title_length", 30 <= title_len <= 60, 5, f"{title_len} chars")
    check(
        "power_word_in_title",
        bool(re.search(r"\b(essential|complete|ultimate|proven|best|easy|free|new|guide)\b", seo_title or "", re.I)),
        4,
    )
    check("number_in_title", bool(re.search(r"\d+", seo_title or "")), 4)
    if word_count > 0:
        density = (occ / word_count) * 100
        min_d = 0.2 if is_contact_page else 0.3
        max_d = 3.0 if is_contact_page else 2.5
        check("keyword_density", min_d <= density <= max_d, 4, f"{density:.2f}%")

    score = int(min(100, round((points / max(1, max_pts)) * 100)))
    return RankMathEstimate(score=score, word_count=word_count, keyword=focus_keyword, checks=checks)
