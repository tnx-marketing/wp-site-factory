#!/usr/bin/env python3
"""Download site logos from live WordPress media CDN into sites/{id}/assets/brand/."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))

from lib import brand_assets, dna  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync brand logos into site DNA assets")
    parser.add_argument("site_id", nargs="?", help="Site id (default: all registered sites)")
    parser.add_argument("--json", action="store_true", help="Print manifest JSON")
    args = parser.parse_args()

    site_ids = [args.site_id] if args.site_id else [s["id"] for s in dna.list_sites()]
    results = []

    for site_id in site_ids:
        cfg = json.loads((ROOT / "sites" / site_id / "site.json").read_text())
        manifest = brand_assets.sync_site_brand_assets(
            site_id,
            site_name=cfg.get("name"),
            site_url=cfg.get("url"),
        )
        results.append(manifest)
        primary = manifest.get("assets", {}).get("primary", {})
        status = primary.get("filename") or primary.get("error", "missing")
        print(f"{site_id}: primary -> {status}")

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))


if __name__ == "__main__":
    main()
