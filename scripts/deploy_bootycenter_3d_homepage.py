#!/usr/bin/env python3
"""Deploy Booty Center 3D homepage directly to WordPress — NO design studio."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from bootycenter.deploy import BootyCenterDeploy, SeoPayload  # noqa: E402

ASSETS = ROOT / "sites" / "bootycenter" / "3d-homepage"
DEFAULT_SLUG = "home-3d-fable"
DEFAULT_TITLE = "Booty Center 3D Homepage (Fable Draft)"


def _inline_assets(html: str) -> str:
    css = (ASSETS / "home-3d.css").read_text(encoding="utf-8")
    js = (ASSETS / "home-3d.js").read_text(encoding="utf-8")

    def _replace_css(match: re.Match[str]) -> str:
        return f"<style>\n{css}\n</style>"

    def _replace_js(match: re.Match[str]) -> str:
        return f"<script defer>\n{js}\n</script>"

    html = re.sub(
        r'<link rel="stylesheet" href="home-3d\.css"\s*/?>',
        _replace_css,
        html,
        count=1,
    )
    html = re.sub(
        r'<script[^>]+src="home-3d\.js"[^>]*>\s*</script>',
        _replace_js,
        html,
        count=1,
    )
    return html


def _load_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    import os

    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def check_health(deploy: BootyCenterDeploy) -> dict:
    code, result = deploy.wp_request(
        "GET",
        f"{deploy.base}/wp-json/thainexus/v1/bootycenter-3d-homepage/health",
    )
    if code != 200:
        raise RuntimeError(
            "3D homepage deploy API not on bootycenter.com yet. "
            "Copy wordpress/fix-rest-auth.php to wp-content/mu-plugins/ on the live site "
            "(includes /thainexus/v1/bootycenter-3d-homepage/* routes). "
            f"Health check returned {code}: {result}"
        )
    return result if isinstance(result, dict) else {"raw": result}


def deploy_draft(
    *,
    slug: str = DEFAULT_SLUG,
    title: str = DEFAULT_TITLE,
    status: str = "draft",
) -> dict:
    index = ASSETS / "index.html"
    if not index.exists():
        raise FileNotFoundError(f"Missing {index}. Run generate_bootycenter_3d_fable.py first.")

    deploy = BootyCenterDeploy()
    health = check_health(deploy)
    print("Plugin health:", json.dumps(health, indent=2))

    document = _inline_assets(index.read_text(encoding="utf-8"))

    code, result = deploy.wp_request(
        "POST",
        f"{deploy.base}/wp-json/thainexus/v1/bootycenter-3d-homepage/deploy",
        {
            "slug": slug,
            "title": title,
            "status": status,
            "document_html": document,
        },
    )
    if code not in (200, 201):
        raise RuntimeError(f"Deploy failed ({code}): {result}")

    post_id = int(result["post_id"])
    print("Deployed page:", json.dumps(result, indent=2))

    seo = SeoPayload(
        title="Personalized Glute Training: Proven 12-Week Programs",
        description=(
            "Achieve your dream curves with guaranteed personalized glute training. "
            "Expert coaches, custom nutrition, no surgery. Start your 12-week plan today!"
        ),
        focus_keyword="personalized glute training",
        canonical_path="/",
        featured_image_alt="Personalized glute training transformation with Booty Center coaches",
        page_type="hub",
    )
    seo_result = deploy.apply_seo(post_id, seo)
    print("Rank Math:", json.dumps(seo_result, indent=2)[:800])

    deploy.purge_cache(f"/{slug}/")
    return {"post_id": post_id, "deploy": result, "seo": seo_result}


def main() -> None:
    _load_env()
    slug = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SLUG
    out = deploy_draft(slug=slug)
    print("\nDraft URL:", out["deploy"].get("permalink"))
    print("Preview:", out["deploy"].get("preview"))


if __name__ == "__main__":
    main()
