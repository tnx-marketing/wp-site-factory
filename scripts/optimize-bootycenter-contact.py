#!/usr/bin/env python3
"""Deploy Booty Center contact page from Claude-editable blueprint."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from bootycenter.compose import load_page_blueprint  # noqa: E402
from bootycenter.deploy import BootyCenterDeploy, SeoPayload  # noqa: E402
from bootycenter.pages.contact import build_contact_page_from_blueprint  # noqa: E402

POST_ID = 5095
FEATURED_MEDIA = 6650
EXPORT_OUT = ROOT / "sites/bootycenter/exports/contact-5095-optimized.json"


def main() -> None:
    blueprint = load_page_blueprint("contact-us")
    seo_cfg = blueprint["seo"]
    page = build_contact_page_from_blueprint(blueprint)

    deploy = BootyCenterDeploy()
    meta = deploy.publish_page(
        post_id=POST_ID,
        page=page,
        export_path=EXPORT_OUT,
        seo=SeoPayload(
            title=seo_cfg["title"],
            description=seo_cfg["description"],
            focus_keyword=blueprint["focus_keyword"],
            canonical_path=seo_cfg["canonical_path"],
            featured_image_alt=seo_cfg["featured_image_alt"],
            page_type="standard",
        ),
        featured_media=FEATURED_MEDIA,
        slug="contact-us",
        media_alt=seo_cfg["featured_image_alt"],
    )
    if meta:
        m = meta.get("meta", {})
        print("final rank_math_seo_score:", m.get("rank_math_seo_score"))
        print("final rank_math_title:", m.get("rank_math_title"))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
