#!/usr/bin/env python3
"""Rank Math SEO via WordPress REST (requires wordpress/fix-rest-auth.php mu-plugin)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from site_config import auth_header, base_url, load_site, site_dir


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


def rankmath_optimize(site_id: str, post_id: int, payload: dict) -> dict:
    ns = load_site(site_id).get("mu_plugin_namespace", "thainexus/v1")
    code, result = wp_request(
        site_id,
        "POST",
        f"{base_url(site_id)}/wp-json/{ns}/rankmath-optimize/{post_id}",
        payload,
    )
    if code == 404:
        raise RuntimeError(
            "Rank Math optimize endpoint not found. Upload wordpress/fix-rest-auth.php "
            "to wp-content/mu-plugins/ and retry."
        )
    if code != 200:
        raise RuntimeError(f"Rank Math optimize failed ({code}): {str(result)[:500]}")
    return result


def rankmath_recalculate(site_id: str, post_id: int) -> dict:
    ns = load_site(site_id).get("mu_plugin_namespace", "thainexus/v1")
    code, result = wp_request(
        site_id,
        "POST",
        f"{base_url(site_id)}/wp-json/{ns}/recalculate-seo/{post_id}",
    )
    if code != 200:
        raise RuntimeError(f"recalculate-seo failed ({code}): {str(result)[:500]}")
    return result


def wp_rest_collection(post_type: str) -> str:
    return "pages" if post_type == "page" else "posts"


def wp_update_post(site_id: str, post_type: str, post_id: int, payload: dict) -> dict:
    code, result = wp_request(
        site_id,
        "POST",
        f"{base_url(site_id)}/wp-json/wp/v2/{wp_rest_collection(post_type)}/{post_id}",
        payload,
    )
    if code != 200:
        raise RuntimeError(f"WP REST update failed ({code}): {str(result)[:500]}")
    return result


def upload_llms_txt(site_id: str) -> dict:
    site = load_site(site_id)
    llms_path = ROOT / site.get("llms_txt", f"sites/{site_id}/llms.txt")
    content = llms_path.read_text()
    ns = site.get("mu_plugin_namespace", "thainexus/v1")
    code, result = wp_request(
        site_id,
        "POST",
        f"{base_url(site_id)}/wp-json/{ns}/llms-txt",
        {"content": content},
    )
    if code == 404:
        raise RuntimeError(
            "llms-txt endpoint not found. Upload wordpress/fix-rest-auth.php v1.2.0 "
            "to wp-content/mu-plugins/ and retry."
        )
    if code != 200:
        raise RuntimeError(f"llms.txt upload failed ({code}): {str(result)[:500]}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank Math SEO via WordPress REST API")
    parser.add_argument("post_id", type=int, help="WordPress post or page ID")
    parser.add_argument("--site", default="thainexus", help="Site id from sites/registry.json")
    parser.add_argument("--post-type", choices=["page", "post"], default="page")
    parser.add_argument("--title", help="rank_math_title")
    parser.add_argument("--description", help="rank_math_description")
    parser.add_argument("--keyword", help="rank_math_focus_keyword")
    parser.add_argument("--slug", help="post slug")
    parser.add_argument("--featured-media", type=int, help="WordPress media attachment ID")
    parser.add_argument("--featured-alt", help="Featured image alt text")
    parser.add_argument("--canonical", help="Canonical URL")
    parser.add_argument("--robots", default="index,follow", help="Robots directive")
    parser.add_argument("--page-type", choices=["hub", "guide", "service"], help="Snippet/crawl meta")
    parser.add_argument("--publish", action="store_true", help="Set status to publish")
    parser.add_argument("--upload-llms", action="store_true", help="Upload site llms.txt")
    parser.add_argument("--gate", action="store_true", help="Run scripts/seo_publish_gate.py after SEO save")
    parser.add_argument("--force-score", type=int, help="Override score (requires mu-plugin v1.4+; avoid unless debugging)")
    args = parser.parse_args()

    optimize_payload: dict = {}
    if args.title:
        optimize_payload["title"] = args.title
    if args.description:
        optimize_payload["description"] = args.description
    if args.keyword:
        optimize_payload["focus_keyword"] = args.keyword
    if args.featured_alt:
        optimize_payload["featured_image_alt"] = args.featured_alt
    if args.canonical:
        optimize_payload["canonical_url"] = args.canonical
    if args.robots:
        optimize_payload["robots"] = args.robots
    if args.page_type:
        optimize_payload["page_type"] = args.page_type
    if args.force_score is not None:
        optimize_payload["force_score"] = True
        optimize_payload["score"] = args.force_score

    wp_payload: dict = {}
    if args.slug:
        wp_payload["slug"] = args.slug
    if args.featured_media:
        wp_payload["featured_media"] = args.featured_media
    if args.publish:
        wp_payload["status"] = "publish"

    output: dict = {"post_id": args.post_id, "site": args.site}

    if wp_payload:
        wp_result = wp_update_post(args.site, args.post_type, args.post_id, wp_payload)
        output["link"] = wp_result.get("link")
        output["status"] = wp_result.get("status")

    if optimize_payload:
        output["seo"] = rankmath_optimize(args.site, args.post_id, optimize_payload)
        output["recalculate"] = rankmath_recalculate(args.site, args.post_id)

    if args.upload_llms:
        output["llms"] = upload_llms_txt(args.site)

    print(json.dumps(output, indent=2))

    if args.gate:
        from seo_publish_gate import print_report, run_gate

        gate = run_gate(
            args.site,
            args.post_id,
            post_type=args.post_type,
            page_type=args.page_type,
        )
        print_report(gate)
        if not gate.passed:
            sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
