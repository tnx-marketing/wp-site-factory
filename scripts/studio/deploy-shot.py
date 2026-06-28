#!/usr/bin/env python3
"""Apply a studio shot to a live WordPress page."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))

from lib import deploy  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy a studio shot to WordPress")
    parser.add_argument("template_id", help="Shot id (folder name under studio/templates/)")
    parser.add_argument("--post-id", type=int, help="WordPress page post ID")
    parser.add_argument("--draft", action="store_true", help="Keep page as draft")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    result = deploy.deploy_shot(
        args.template_id,
        post_id=args.post_id,
        publish=not args.draft,
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Applied {args.template_id} -> post {result['post_id']}")
        if result.get("live_url"):
            print(result["live_url"])


if __name__ == "__main__":
    main()
