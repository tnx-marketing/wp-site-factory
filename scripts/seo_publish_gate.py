#!/usr/bin/env python3
"""Pre-publish SEO quality gate: real signals, not inflated Rank Math scores."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from site_config import auth_header, base_url, load_site, site_dir  # noqa: E402


@dataclass
class Check:
    name: str
    passed: bool
    detail: str
    required: bool = True


@dataclass
class GateReport:
    site_id: str
    post_id: int
    url: str
    checks: list[Check] = field(default_factory=list)
    estimated_score: int = 0
    stored_score: int = 0
    word_count: int = 0

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks if c.required)

    def to_dict(self) -> dict:
        return {
            "site": self.site_id,
            "post_id": self.post_id,
            "url": self.url,
            "passed": self.passed,
            "estimated_score": self.estimated_score,
            "stored_score": self.stored_score,
            "word_count": self.word_count,
            "checks": [
                {"name": c.name, "passed": c.passed, "required": c.required, "detail": c.detail}
                for c in self.checks
            ],
        }


def wp_request(site_id: str, method: str, url: str, payload: dict | None = None) -> tuple[int, dict | str]:
    auth = auth_header(site_id)
    cmd = [
        "curl",
        "-s",
        "-w",
        "\n%{http_code}",
        "-X",
        method,
        url,
        "-H",
        "Content-Type: application/json",
        "-H",
        f"Authorization: {auth}",
    ]
    if payload is not None:
        cmd += ["-d", json.dumps(payload)]
    resp = subprocess.run(cmd, capture_output=True, text=True, check=False)
    body, code = resp.stdout.rsplit("\n", 1)
    if body.startswith("{") or body.startswith("["):
        return int(code), json.loads(body)
    return int(code), body


def fetch_post(site_id: str, post_id: int, post_type: str = "page") -> dict:
    collection = "pages" if post_type == "page" else "posts"
    code, data = wp_request(
        site_id,
        "GET",
        f"{base_url(site_id)}/wp-json/wp/v2/{collection}/{post_id}?context=edit",
    )
    if code != 200 or not isinstance(data, dict):
        raise RuntimeError(f"Could not load post {post_id} ({code}): {str(data)[:300]}")
    return data


def fetch_rendered_html(url: str) -> str:
    resp = subprocess.run(
        ["curl", "-sL", "-A", "Mozilla/5.0 (compatible; Googlebot/2.1)", url],
        capture_output=True,
        text=True,
        check=False,
    )
    return resp.stdout


def recalculate_seo(site_id: str, post_id: int) -> dict:
    ns = load_site(site_id).get("mu_plugin_namespace", "thainexus/v1")
    code, result = wp_request(
        site_id,
        "POST",
        f"{base_url(site_id)}/wp-json/{ns}/recalculate-seo/{post_id}",
    )
    if code != 200 or not isinstance(result, dict):
        raise RuntimeError(f"recalculate-seo failed ({code}): {str(result)[:300]}")
    return result


def strip_tags(html: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def count_tag(html: str, tag: str) -> int:
    return len(re.findall(rf"<{tag}\b[^>]*>", html, flags=re.I))


def extract_links(html: str, site_host: str) -> tuple[list[str], list[str]]:
    internal: list[str] = []
    external: list[str] = []
    for href in re.findall(r"""href=["']([^"'#]+)["']""", html, flags=re.I):
        href = href.strip()
        if href.startswith("/"):
            internal.append(href)
            continue
        if href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        parsed = urlparse(href)
        if not parsed.netloc:
            continue
        if site_host in parsed.netloc:
            internal.append(href)
        elif parsed.scheme in ("http", "https"):
            external.append(href)
    return internal, external


def load_cluster_urls(site_id: str) -> list[dict]:
    path = site_dir(site_id) / "topic-clusters.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    urls: list[dict] = []
    for key in ("pillars", "hubs", "spokes"):
        for item in data.get(key, []):
            if isinstance(item, dict) and item.get("url"):
                urls.append(item)
    return urls


def cannibalization_hits(
    site_id: str,
    post_id: int,
    keyword: str,
    slug: str,
    post_type: str = "page",
) -> list[str]:
    if not keyword:
        return []
    hits: list[str] = []
    collection = "pages" if post_type == "page" else "posts"
    code, results = wp_request(
        site_id,
        "GET",
        f"{base_url(site_id)}/wp-json/wp/v2/{collection}?search={keyword}&per_page=20&status=publish",
    )
    if code != 200 or not isinstance(results, list):
        return hits
    kw_slug = keyword.lower().replace(" ", "-")
    for row in results:
        rid = int(row.get("id", 0))
        if rid == post_id:
            continue
        other_slug = (row.get("slug") or "").lower()
        title = (row.get("title", {}) or {}).get("rendered", "").lower()
        if kw_slug in other_slug or keyword.lower() in title:
            hits.append(f"{row.get('link')} (id {rid})")
    if slug and kw_slug in slug.lower():
        pass
    for item in load_cluster_urls(site_id):
        url = item.get("url", "")
        if not url or str(item.get("post_id")) == str(post_id):
            continue
        if keyword.lower() in item.get("primary_keyword", "").lower():
            hits.append(f"cluster keyword overlap: {url}")
    return hits[:5]


def run_gate(
    site_id: str,
    post_id: int,
    *,
    post_type: str = "page",
    page_type: str | None = None,
    min_score: int | None = None,
    min_words: int | None = None,
    min_internal: int = 3,
    min_external: int = 1,
    require_publish: bool = True,
) -> GateReport:
    site = load_site(site_id)
    gate_cfg = site.get("seo_gate", {})
    min_internal = int(gate_cfg.get("min_internal_links", min_internal))
    min_external = int(gate_cfg.get("min_external_links", min_external))
    if min_words is None and page_type in ("hub", "guide"):
        min_words = int(gate_cfg.get("long_form_words", 2500))
    elif min_words is None:
        min_words = int(gate_cfg.get("standard_words", 600))

    post = fetch_post(site_id, post_id, post_type)
    meta = post.get("meta") or {}
    url = post.get("link") or ""
    host = urlparse(base_url(site_id)).netloc

    report = GateReport(site_id=site_id, post_id=post_id, url=url)

    keyword = (meta.get("rank_math_focus_keyword") or "").strip()
    title = (meta.get("rank_math_title") or "").strip()
    description = (meta.get("rank_math_description") or "").strip()
    canonical = (meta.get("rank_math_canonical_url") or "").strip()
    robots = meta.get("rank_math_robots")
    slug = post.get("slug") or ""

    recalc = recalculate_seo(site_id, post_id)
    report.estimated_score = int(recalc.get("estimated_score") or recalc.get("score") or 0)
    report.stored_score = int(meta.get("rank_math_seo_score") or recalc.get("score") or 0)

    if require_publish:
        report.checks.append(
            Check("published", post.get("status") == "publish", f"status={post.get('status')}")
        )
    report.checks.append(
        Check("featured_image", int(post.get("featured_media") or 0) > 0, "featured image assigned")
    )
    report.checks.append(Check("focus_keyword", bool(keyword), keyword or "missing"))
    report.checks.append(Check("seo_title", bool(title), title[:80] or "missing"))
    report.checks.append(Check("meta_description", bool(description), f"{len(description)} chars"))
    report.checks.append(Check("canonical", bool(canonical), canonical or "missing"))
    robots_ok = robots in (None, "", "index,follow") or (
        isinstance(robots, list) and "noindex" not in str(robots).lower()
    )
    report.checks.append(Check("robots_index", robots_ok, str(robots)))

    target = min_score if min_score is not None else int(site.get("seo_min_score", 80))
    report.checks.append(
        Check(
            "estimated_score",
            report.estimated_score >= target,
            f"estimated={report.estimated_score}, min={target}",
        )
    )
    inflated = report.stored_score > report.estimated_score + 2
    report.checks.append(
        Check(
            "no_inflated_score",
            not inflated,
            f"stored={report.stored_score}, estimated={report.estimated_score}",
        )
    )

    html = fetch_rendered_html(url) if url else ""
    report.word_count = len(strip_tags(html).split()) if html else 0
    word_floor = min_words
    if word_floor is None:
        word_floor = 2500 if page_type in ("hub", "guide") else 600
    report.checks.append(
        Check(
            "word_count",
            report.word_count >= word_floor,
            f"words={report.word_count}, min={word_floor}",
            required=page_type in ("hub", "guide", "service"),
        )
    )

    h1_count = count_tag(html, "h1")
    report.checks.append(Check("one_h1", h1_count == 1, f"h1_count={h1_count}"))

    internal, external = extract_links(html, host)
    report.checks.append(
        Check(
            "internal_links",
            len(internal) >= min_internal,
            f"count={len(internal)}, min={min_internal}",
        )
    )
    report.checks.append(
        Check(
            "external_links",
            len(external) >= min_external,
            f"count={len(external)}, min={min_external}",
            required=page_type in ("hub", "guide", "service"),
        )
    )

    if keyword:
        plain = strip_tags(html).lower()
        report.checks.append(
            Check(
                "keyword_in_content",
                keyword.lower() in plain,
                f"keyword={keyword}",
            )
        )

    cannibal = cannibalization_hits(site_id, post_id, keyword, slug, post_type)
    report.checks.append(
        Check(
            "no_cannibalization",
            len(cannibal) == 0,
            "; ".join(cannibal) if cannibal else "no overlap found",
            required=False,
        )
    )

    return report


def print_report(report: GateReport) -> None:
    print(json.dumps(report.to_dict(), indent=2))
    print()
    for check in report.checks:
        mark = "PASS" if check.passed else "FAIL"
        req = "required" if check.required else "optional"
        print(f"[{mark}] {check.name} ({req}): {check.detail}")


def main() -> None:
    parser = argparse.ArgumentParser(description="SEO publish quality gate")
    parser.add_argument("post_id", type=int)
    parser.add_argument("--site", default="thainexus")
    parser.add_argument("--post-type", choices=["page", "post"], default="page")
    parser.add_argument("--page-type", choices=["hub", "guide", "service"])
    parser.add_argument("--min-score", type=int)
    parser.add_argument("--min-words", type=int)
    parser.add_argument("--allow-draft", action="store_true")
    args = parser.parse_args()

    report = run_gate(
        args.site,
        args.post_id,
        post_type=args.post_type,
        page_type=args.page_type,
        min_score=args.min_score,
        min_words=args.min_words,
        require_publish=not args.allow_draft,
    )
    print_report(report)
    if not report.passed:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
