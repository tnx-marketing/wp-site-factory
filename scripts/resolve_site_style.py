#!/usr/bin/env python3
"""Print assigned design style for a site (used by page build scripts and agents)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "studio"
sys.path.insert(0, str(STUDIO))

from lib import design_styles  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve design style for a site")
    parser.add_argument("--site", required=True, help="Site id from sites/registry.json")
    parser.add_argument("--summary", action="store_true", help="Widget names only")
    args = parser.parse_args()

    style = design_styles.get_style_for_site(args.site)
    if args.summary:
        print(json.dumps({"style_id": style["id"], "name": style["name"], "widgets": list((style.get("widgets") or {}).keys())}, indent=2))
    else:
        print(json.dumps(style, indent=2))


if __name__ == "__main__":
    main()
