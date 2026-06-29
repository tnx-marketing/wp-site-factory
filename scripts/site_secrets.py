#!/usr/bin/env python3
"""Manage per-site WordPress secrets (MCP auth). Agents use --prompt to ask the user."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "studio"
sys.path.insert(0, str(STUDIO))

from lib import site_secrets  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Site secrets status, save, and MCP wiring")
    parser.add_argument("--site", help="Site id from sites/registry.json")
    parser.add_argument("--status", action="store_true", help="Show secrets status (default)")
    parser.add_argument("--list", action="store_true", help="List all sites secret status")
    parser.add_argument("--prompt", action="store_true", help="Print chat prompt for missing secrets")
    parser.add_argument("--set", action="append", metavar="KEY=VALUE", help="Set a secret field")
    parser.add_argument("--from-chat", metavar="TEXT", help="Parse secrets from chat text")
    parser.add_argument("--apply", action="store_true", help="Wire .env and .cursor/mcp.json")
    parser.add_argument("--test", action="store_true", help="Test MCP connection")
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args()

    if args.list:
        rows = site_secrets.list_all_statuses()
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                flag = "OK" if row["fully_wired"] else "NEEDS SECRETS"
                print(f"{row['site_id']:20} {flag:14} {row.get('name', '')}")
        return

    if not args.site:
        parser.error("--site is required unless using --list")

    if args.prompt:
        print(site_secrets.prompt_for_chat(args.site))
        return

    if args.from_chat:
        values = site_secrets.parse_chat_secrets(args.from_chat)
        if not values:
            print("No secrets parsed from text.", file=sys.stderr)
            sys.exit(1)
        result = site_secrets.save_secrets(args.site, values, apply=True)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Saved secrets for {args.site}")
            if result.get("applied"):
                print(f"  .env key: {result['applied']['env_key']}")
                print(f"  MCP:      {result['applied']['mcp_server']}")
        return

    if args.set:
        values = {}
        for item in args.set:
            if "=" not in item:
                print(f"Invalid --set format: {item}", file=sys.stderr)
                sys.exit(1)
            key, val = item.split("=", 1)
            values[key.strip()] = val.strip()
        result = site_secrets.save_secrets(args.site, values, apply=args.apply or True)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Saved secrets for {args.site}")
            if result.get("applied"):
                print("Applied to .env and .cursor/mcp.json")
        return

    if args.apply:
        result = site_secrets.apply_secrets(args.site)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Applied secrets for {args.site}")
        return

    if args.test:
        result = site_secrets.test_connection(args.site)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(result["message"])
        sys.exit(0 if result["ok"] else 1)

    status = site_secrets.secrets_status(args.site)
    if args.json:
        print(json.dumps(status, indent=2))
    else:
        print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
