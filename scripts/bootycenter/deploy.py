#!/usr/bin/env python3
"""Shared Booty Center deploy: MCP import, Rank Math, cache purge, SEO gate."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from site_config import auth_header, base_url  # noqa: E402


@dataclass
class SeoPayload:
    title: str
    description: str
    focus_keyword: str
    canonical_path: str
    featured_image_alt: str
    page_type: str = "standard"


class BootyCenterDeploy:
    site_id = "bootycenter"

    def __init__(self) -> None:
        self.base = base_url(self.site_id)
        self.root = ROOT
        self.bc = ROOT / "sites/bootycenter"

    def auth(self) -> str:
        return auth_header(self.site_id)

    def wp_request(self, method: str, url: str, payload: dict | None = None) -> tuple[int, dict | str]:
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
            f"Authorization: {self.auth()}",
        ]
        if payload is not None:
            cmd += ["-d", json.dumps(payload)]
        resp = subprocess.run(cmd, capture_output=True, text=True, check=False)
        body, code = resp.stdout.rsplit("\n", 1)
        if body.startswith("{") or body.startswith("["):
            return int(code), json.loads(body)
        return int(code), body

    def mcp_session(self) -> str:
        init = subprocess.run(
            [
                "curl",
                "-s",
                "-D",
                "-",
                "-X",
                "POST",
                f"{self.base}/wp-json/mcp/elementor-mcp-server",
                "-H",
                "Content-Type: application/json",
                "-H",
                f"Authorization: {self.auth()}",
                "-d",
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {},
                            "clientInfo": {"name": "cursor", "version": "1.0"},
                        },
                    }
                ),
            ],
            capture_output=True,
            text=True,
        )
        for line in init.stdout.splitlines():
            if line.lower().startswith("mcp-session-id:"):
                return line.split(":", 1)[1].strip()
        raise RuntimeError("No MCP session")

    def mcp_tool(self, session: str, name: str, arguments: dict) -> dict:
        resp = subprocess.run(
            [
                "curl",
                "-s",
                "-X",
                "POST",
                f"{self.base}/wp-json/mcp/elementor-mcp-server",
                "-H",
                "Content-Type: application/json",
                "-H",
                f"Authorization: {self.auth()}",
                "-H",
                f"Mcp-Session-Id: {session}",
                "-d",
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {"name": name, "arguments": arguments},
                    }
                ),
            ],
            capture_output=True,
            text=True,
        )
        data = json.loads(resp.stdout)
        if "error" in data:
            raise RuntimeError(data["error"])
        text = data["result"]["content"][0]["text"]
        return json.loads(text) if text.startswith("{") or text.startswith("[") else {"raw": text}

    def import_page(self, post_id: int, page: list[dict]) -> dict:
        session = self.mcp_session()
        print("delete:", self.mcp_tool(session, "elementor-mcp-delete-page-content", {"post_id": post_id}))
        return self.mcp_tool(
            session,
            "elementor-mcp-import-template",
            {"post_id": post_id, "template_json": page, "position": -1},
        )

    def apply_seo(self, post_id: int, seo: SeoPayload) -> dict:
        payload = {
            "title": seo.title,
            "description": seo.description,
            "focus_keyword": seo.focus_keyword,
            "canonical_url": f"{self.base}{seo.canonical_path}",
            "robots": "index,follow",
            "featured_image_alt": seo.featured_image_alt,
            "page_type": seo.page_type,
        }
        code, result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/thainexus/v1/rankmath-optimize/{post_id}",
            payload,
        )
        if code != 200:
            raise RuntimeError(f"rankmath-optimize failed ({code}): {result}")
        return result

    def purge_cache(self, path: str = "/") -> None:
        self.wp_request("DELETE", f"{self.base}/wp-json/tnxl/v1/cache", {"url": path})
        self.wp_request("DELETE", f"{self.base}/wp-json/tnxl/v1/cache", {"purge": "all"})

    def run_gate(self, post_id: int, page_type: str | None = None) -> None:
        cmd = [
            sys.executable,
            str(self.root / "scripts/seo_publish_gate.py"),
            str(post_id),
            "--site",
            self.site_id,
        ]
        if page_type:
            cmd += ["--page-type", page_type]
        gate = subprocess.run(cmd, check=False)
        if gate.returncode != 0:
            raise RuntimeError("SEO publish gate failed")

    def publish_page(
        self,
        *,
        post_id: int,
        page: list[dict],
        export_path: Path,
        seo: SeoPayload,
        featured_media: int,
        slug: str,
        media_alt: str,
    ) -> dict:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        export_path.write_text(json.dumps({"json": page}, indent=2))
        print(f"Wrote {export_path}")

        code, wp_result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/wp/v2/pages/{post_id}",
            {"featured_media": featured_media, "status": "publish", "slug": slug},
        )
        print("featured image:", code, wp_result.get("featured_media") if isinstance(wp_result, dict) else wp_result)

        self.wp_request(
            "POST",
            f"{self.base}/wp-json/wp/v2/media/{featured_media}",
            {"alt_text": media_alt},
        )

        import_result = self.import_page(post_id, page)
        print("import:", json.dumps(import_result, indent=2)[:500])

        seo_result = self.apply_seo(post_id, seo)
        print("seo:", json.dumps(seo_result, indent=2))

        time.sleep(8)
        code, recalc = self.wp_request("POST", f"{self.base}/wp-json/thainexus/v1/recalculate-seo/{post_id}")
        print("recalculate:", code, recalc)

        self.purge_cache(seo.canonical_path)
        time.sleep(12)
        self.run_gate(post_id, seo.page_type if seo.page_type != "standard" else None)

        _, page_meta = self.wp_request("GET", f"{self.base}/wp-json/wp/v2/pages/{post_id}?context=edit")
        return page_meta if isinstance(page_meta, dict) else {}
