#!/usr/bin/env python3
"""Register a new WordPress site in the factory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "studio"
sys.path.insert(0, str(STUDIO))

from lib import site_registry, site_secrets  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Register a new site in wp-site-factory")
    parser.add_argument("--url", required=True, help="Site URL, e.g. https://printshopbangkok.com")
    parser.add_argument("--name", required=True, help="Display name, e.g. Print Shop Bangkok")
    parser.add_argument("--site-id", help="Override auto-derived site id")
    parser.add_argument("--language", default="en")
    parser.add_argument("--brand-voice", default="")
    parser.add_argument("--seo-min", type=int, default=80)
    parser.add_argument("--seo-target", type=int, default=95)
    parser.add_argument("--assign-style", help="Optional design style id from studio/design-styles/")
    parser.add_argument("--json", action="store_true", help="Print JSON only")
    args = parser.parse_args()

    result = site_registry.register_site(
        url=args.url,
        name=args.name,
        site_id=args.site_id,
        language=args.language,
        brand_voice=args.brand_voice,
        seo_min_score=args.seo_min,
        seo_target_score=args.seo_target,
        assign_style=args.assign_style,
    )

    if args.json:
        print(json.dumps(result, indent=2))
        return

    print(f"Registered {result['name']} as site id `{result['site_id']}`")
    print(f"  URL:        {result['url']}")
    print(f"  MCP server: {result['mcp_server']}")
    print(f"  Config:     {result['config_path']}")
    print()
    print(site_secrets.prompt_for_chat(result["site_id"]))


if __name__ == "__main__":
    main()
