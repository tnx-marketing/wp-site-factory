#!/usr/bin/env python3
"""Apply factory copy rules to one or all studio shot preview.html files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studio"))

from lib.copy_rules import sanitize_html_copy  # noqa: E402
from lib import templates  # noqa: E402


def sanitize_template(template_id: str, *, dry_run: bool = False) -> dict:
    html = templates.load_preview_html(template_id)
    cleaned = sanitize_html_copy(html)
    changed = cleaned != html
    if changed and not dry_run:
        templates.save_preview_html(template_id, cleaned)
    return {"template_id": template_id, "changed": changed, "bytes_before": len(html), "bytes_after": len(cleaned)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Sanitize studio shot copy (hyphens, no emojis)")
    parser.add_argument("template_id", nargs="?", help="Shot id; omit with --all")
    parser.add_argument("--all", action="store_true", help="Process every shot under studio/templates/")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.all:
        rows = [sanitize_template(row["id"], dry_run=args.dry_run) for row in templates.list_templates()]
    elif args.template_id:
        rows = [sanitize_template(args.template_id, dry_run=args.dry_run)]
    else:
        parser.error("Provide template_id or --all")

    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            status = "updated" if row["changed"] and not args.dry_run else ("would update" if row["changed"] else "ok")
            print(f"{row['template_id']}: {status}")


if __name__ == "__main__":
    main()
