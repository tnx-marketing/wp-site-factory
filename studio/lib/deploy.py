"""Deploy studio shots to live WordPress via Elementor MCP."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from site_config import auth_header, base_url, load_site  # noqa: E402

from lib import design_styles, html_to_elementor, templates  # noqa: E402
from lib.copy_rules import sanitize_copy_in_tree  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SiteDeploy:
    def __init__(self, site_id: str) -> None:
        self.site_id = site_id
        self.base = base_url(site_id)
        self.site = load_site(site_id)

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
                            "clientInfo": {"name": "design-studio", "version": "1.0"},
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
        raise RuntimeError("No MCP session (check .cursor/mcp.json auth for this site)")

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
            raise RuntimeError(str(data["error"]))
        text = data["result"]["content"][0]["text"]
        return json.loads(text) if text.startswith("{") or text.startswith("[") else {"raw": text}

    def create_page(self, title: str, slug: str, *, status: str = "draft") -> int:
        code, result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/wp/v2/pages",
            {"title": title, "slug": slug, "status": status},
        )
        if code not in (200, 201):
            raise RuntimeError(f"Failed to create page ({code}): {result}")
        if not isinstance(result, dict) or not result.get("id"):
            raise RuntimeError(f"Unexpected create page response: {result}")
        return int(result["id"])

    def enable_elementor_builder(self, post_id: int, *, hide_title: bool = True) -> None:
        meta: dict[str, str] = {"_elementor_edit_mode": "builder", "_elementor_template_type": "wp-page"}
        if hide_title:
            meta["_elementor_page_settings"] = {"hide_title": "yes"}
        code, result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/wp/v2/pages/{post_id}",
            {"meta": meta},
        )
        if code != 200:
            raise RuntimeError(f"Failed to enable Elementor builder ({code}): {result}")

    def import_page(self, post_id: int, page: list[dict]) -> dict:
        session = self.mcp_session()
        self.mcp_tool(session, "elementor-mcp-delete-page-content", {"post_id": post_id})
        return self.mcp_tool(
            session,
            "elementor-mcp-import-template",
            {"post_id": post_id, "template_json": page, "position": -1},
        )

    def purge_cache(self, path: str = "/") -> None:
        namespace = self.site.get("cache_namespace") or "tnxl/v1"
        self.wp_request("DELETE", f"{self.base}/wp-json/{namespace}/cache", {"url": path})
        self.wp_request("DELETE", f"{self.base}/wp-json/{namespace}/cache", {"purge": "all"})

    def apply_seo(self, post_id: int, seo: dict[str, Any]) -> dict:
        namespace = self.site.get("mu_plugin_namespace") or "thainexus/v1"
        payload = {
            "title": seo.get("title", ""),
            "description": seo.get("description", ""),
            "focus_keyword": seo.get("focus_keyword", ""),
            "robots": seo.get("robots", "index,follow"),
        }
        if seo.get("canonical_url"):
            payload["canonical_url"] = seo["canonical_url"]
        elif seo.get("canonical_path"):
            payload["canonical_url"] = f"{self.base.rstrip('/')}{seo['canonical_path']}"
        code, result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/{namespace}/rankmath-optimize/{post_id}",
            payload,
        )
        if code != 200:
            raise RuntimeError(f"Rank Math optimize failed ({code}): {result}")
        return result if isinstance(result, dict) else {"raw": result}


def submit_for_review(
    template_id: str,
    *,
    deploy: dict[str, Any] | None = None,
    submitted_by: str = "",
    note: str = "",
) -> dict[str, Any]:
    meta = templates.load_meta(template_id)
    if deploy:
        meta["deploy"] = {**(meta.get("deploy") or {}), **deploy}
    meta["status"] = "review"
    meta["approval"] = {
        "submitted_at": _now(),
        "submitted_by": submitted_by.strip() or "Staff",
        "note": note.strip(),
        "published_at": (meta.get("approval") or {}).get("published_at"),
        "published_by": (meta.get("approval") or {}).get("published_by"),
    }
    templates.save_meta(template_id, meta)
    return meta


def deploy_shot(
    template_id: str,
    *,
    post_id: int | None = None,
    publish: bool = True,
    require_approved: bool = True,
    published_by: str = "Admin",
) -> dict[str, Any]:
    meta = templates.load_meta(template_id)
    site_id = meta["site_id"]
    deploy_meta = meta.get("deploy") or {}
    target_post_id = int(post_id or deploy_meta.get("post_id") or 0)

    if require_approved and meta.get("status") != "approved":
        raise ValueError("Shot must be approved before publish. Staff should submit for review first.")

    page_mode = deploy_meta.get("page_mode") or ("existing" if target_post_id else "new")
    if not target_post_id and page_mode == "new":
        new_page = deploy_meta.get("new_page") or {}
        title = new_page.get("title") or meta.get("title") or "New page"
        slug = deploy_meta.get("slug") or new_page.get("slug") or template_id[:50]
        deployer = SiteDeploy(site_id)
        target_post_id = deployer.create_page(title, slug, status="draft" if not publish else "publish")
    elif not target_post_id:
        raise ValueError("Set a WordPress post ID or choose New page with title and slug")

    preview_html = templates.load_preview_html(template_id)
    style_id = meta.get("style_id")
    tokens: dict[str, Any] = {}
    if style_id:
        try:
            tokens = design_styles.load_style(style_id, include_widgets=False).get("tokens") or {}
        except FileNotFoundError:
            pass

    elementor_json = html_to_elementor.html_shot_to_elementor(preview_html, tokens=tokens)
    sanitize_copy_in_tree(elementor_json)
    builds_dir = ROOT / "sites" / site_id / "builds"
    builds_dir.mkdir(parents=True, exist_ok=True)
    export_path = builds_dir / f"{template_id}-elementor.json"
    export_path.write_text(json.dumps({"json": elementor_json}, indent=2))

    deployer = SiteDeploy(site_id)
    wp_payload: dict[str, Any] = {"status": "publish" if publish else "draft"}
    if deploy_meta.get("slug"):
        wp_payload["slug"] = deploy_meta["slug"]
    code, wp_result = deployer.wp_request(
        "POST",
        f"{deployer.base}/wp-json/wp/v2/pages/{target_post_id}",
        wp_payload,
    )
    if code != 200:
        raise RuntimeError(f"WordPress page update failed ({code}): {wp_result}")

    import_result = deployer.import_page(target_post_id, elementor_json)
    deployer.enable_elementor_builder(target_post_id)

    seo = deploy_meta.get("seo") or {}
    if seo.get("title") or seo.get("description") or seo.get("focus_keyword"):
        deployer.apply_seo(target_post_id, seo)

    time.sleep(3)
    namespace = deployer.site.get("mu_plugin_namespace") or "thainexus/v1"
    deployer.wp_request("POST", f"{deployer.base}/wp-json/{namespace}/recalculate-seo/{target_post_id}")

    canonical = deploy_meta.get("canonical_path") or ""
    if canonical:
        deployer.purge_cache(canonical)

    live_url = deploy_meta.get("live_url") or ""
    if not live_url:
        _, page = deployer.wp_request("GET", f"{deployer.base}/wp-json/wp/v2/pages/{target_post_id}")
        if isinstance(page, dict):
            live_url = page.get("link") or ""

    meta.setdefault("deploy", {})
    meta["deploy"]["post_id"] = target_post_id
    meta["deploy"]["last_deployed_at"] = _now()
    meta["deploy"]["export_path"] = str(export_path.relative_to(ROOT))
    if live_url:
        meta["deploy"]["live_url"] = live_url
    meta["approval"] = {
        **(meta.get("approval") or {}),
        "published_at": _now(),
        "published_by": published_by,
    }
    meta["status"] = "approved"
    templates.save_meta(template_id, meta)

    return {
        "template_id": template_id,
        "site_id": site_id,
        "post_id": target_post_id,
        "live_url": live_url,
        "elements": len(elementor_json),
        "import": import_result,
        "export_path": str(export_path.relative_to(ROOT)),
    }
