#!/usr/bin/env python3
"""Download Elementor kit global settings via MCP and save per-site design files."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from site_config import auth_header, base_url, load_site, site_dir  # noqa: E402


def mcp_session(site_id: str) -> str:
    base = base_url(site_id)
    auth = auth_header(site_id)
    init = subprocess.run(
        [
            "curl",
            "-s",
            "-D",
            "-",
            "-X",
            "POST",
            f"{base}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "wp-site-factory", "version": "1.0"},
                    },
                }
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in init.stdout.splitlines():
        if line.lower().startswith("mcp-session-id:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError(f"MCP session failed for {site_id}")


def mcp_get_global_settings(site_id: str) -> dict:
    base = base_url(site_id)
    auth = auth_header(site_id)
    session = mcp_session(site_id)
    resp = subprocess.run(
        [
            "curl",
            "-s",
            "-X",
            "POST",
            f"{base}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-H",
            f"Mcp-Session-Id: {session}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "elementor-mcp-get-global-settings", "arguments": {}},
                }
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads(resp.stdout)
    if "error" in data:
        raise RuntimeError(data["error"])
    return json.loads(data["result"]["content"][0]["text"])


def build_summary(site_id: str, payload: dict) -> dict:
    settings = payload.get("settings") or {}
    custom_colors = settings.get("custom_colors") or []
    system_colors = payload.get("colors") or settings.get("system_colors") or []
    typography = payload.get("typography") or settings.get("system_typography") or []

    def color_row(items: list[dict]) -> list[dict]:
        return [
            {
                "id": c["_id"],
                "title": c.get("title", ""),
                "hex": c.get("color", ""),
                "global_ref": f"globals/colors?id={c['_id']}",
            }
            for c in items
        ]

    def typo_row(items: list[dict]) -> list[dict]:
        rows = []
        for t in items:
            size = t.get("typography_font_size") or {}
            rows.append(
                {
                    "id": t["_id"],
                    "title": t.get("title", ""),
                    "font": t.get("typography_font_family", ""),
                    "weight": t.get("typography_font_weight", ""),
                    "size_px": size.get("size") if isinstance(size, dict) else size,
                    "global_ref": f"globals/typography?id={t['_id']}",
                }
            )
        return rows

    return {
        "site_id": site_id,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_tool": "elementor-mcp-get-global-settings",
        "kit_name": settings.get("post_title", "Default Kit"),
        "site_name": settings.get("site_name", ""),
        "container_width_px": (settings.get("container_width") or {}).get("size"),
        "breakpoints": {
            "mobile": settings.get("viewport_md"),
            "tablet": settings.get("viewport_lg"),
            "active": settings.get("active_breakpoints", []),
        },
        "system_colors": color_row(system_colors),
        "custom_colors": color_row(custom_colors),
        "system_typography": typo_row(typography),
        "custom_typography": typo_row(settings.get("custom_typography") or []),
        "site_logo": settings.get("site_logo"),
        "site_favicon": settings.get("site_favicon"),
    }


def save_globals(site_id: str, payload: dict, summary: dict) -> tuple[Path, Path]:
    out_dir = site_dir(site_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    full_path = out_dir / "elementor-global-settings.json"
    summary_path = out_dir / "elementor-globals-summary.json"

    envelope = {
        "site_id": site_id,
        "fetched_at": summary["fetched_at"],
        "source_tool": "elementor-mcp-get-global-settings",
        **payload,
    }
    full_path.write_text(json.dumps(envelope, indent=2))
    summary_path.write_text(json.dumps(summary, indent=2))
    return full_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Elementor global kit settings")
    parser.add_argument("--site", default="bootycenter", help="Site id from sites/*/site.json")
    args = parser.parse_args()

    site = load_site(args.site)
    payload = mcp_get_global_settings(args.site)
    summary = build_summary(args.site, payload)
    full_path, summary_path = save_globals(args.site, payload, summary)

    print(f"Site: {site.get('name', args.site)} ({site.get('url', '')})")
    print(f"Full settings: {full_path}")
    print(f"Summary: {summary_path}")
    print(f"System colors: {len(summary['system_colors'])}")
    print(f"Custom colors: {len(summary['custom_colors'])}")
    print(f"Typography tokens: {len(summary['system_typography'])}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, json.JSONDecodeError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
