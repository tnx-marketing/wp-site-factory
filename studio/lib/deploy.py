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
from lib.page_chrome import strip_chrome_sections
from lib import audit, seo_gate  # noqa: E402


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

    def fetch_page(self, post_id: int) -> dict[str, Any]:
        code, result = self.wp_request("GET", f"{self.base}/wp-json/wp/v2/pages/{post_id}")
        if code != 200 or not isinstance(result, dict):
            raise RuntimeError(f"Failed to load WordPress page {post_id} ({code}): {result}")
        return result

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

    def enable_elementor_builder(
        self,
        post_id: int,
        *,
        hide_title: bool = True,
        page_layout: str = "elementor_canvas",
    ) -> None:
        page_settings: dict[str, str] = {}
        if hide_title:
            page_settings["hide_title"] = "yes"
        if page_layout:
            page_settings["page_layout"] = page_layout
        meta: dict[str, Any] = {
            "_elementor_edit_mode": "builder",
            "_elementor_template_type": "wp-page",
        }
        if page_settings:
            meta["_elementor_page_settings"] = page_settings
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
        if seo.get("featured_image_alt"):
            payload["featured_image_alt"] = seo["featured_image_alt"]
        if seo.get("page_type"):
            payload["page_type"] = seo["page_type"]
        code, result = self.wp_request(
            "POST",
            f"{self.base}/wp-json/{namespace}/rankmath-optimize/{post_id}",
            payload,
        )
        if code != 200:
            raise RuntimeError(f"Rank Math optimize failed ({code}): {result}")
        return result if isinstance(result, dict) else {"raw": result}


def _seo_payload(deploy_meta: dict[str, Any]) -> dict[str, Any]:
    seo = dict(deploy_meta.get("seo") or {})
    canonical = deploy_meta.get("canonical_path") or seo.get("canonical_path") or ""
    if canonical and not seo.get("canonical_path"):
        seo["canonical_path"] = canonical
    if deploy_meta.get("page_type"):
        seo["page_type"] = deploy_meta["page_type"]
    return seo


def _sync_deploy_seo_from_preview(meta: dict[str, Any], html: str, *, persist: bool = False) -> dict[str, Any]:
    """Ensure deploy.seo exists and matches Rank Math scoring before publish gate."""
    from lib.rankmath_optimize import optimize_for_rankmath
    from lib.rankmath_score import estimate_rankmath_score
    from lib.targeted_page_fixes import strip_seo_boilerplate

    template_id = str(meta.get("id") or "")
    deploy = dict(meta.get("deploy") or {})
    full_html = html
    if "<head" not in html.lower() or "<html" not in html.lower():
        try:
            full_html = templates.load_preview_html(template_id)
        except FileNotFoundError:
            full_html = html
    seo = seo_gate.extract_seo_from_html(
        full_html,
        page_title=str(meta.get("title") or ""),
        existing=deploy.get("seo"),
    )
    site_id = str(meta.get("site_id") or "")
    site = {}
    site_path = ROOT / "sites" / site_id / "site.json"
    if site_path.exists():
        site = json.loads(site_path.read_text())
    brand = (site.get("name") or "Thai Nexus").strip()
    studio_shot = (deploy.get("preview_mode") or "") == "studio" or deploy.get("elementor_mode") == "studio"
    word_count = len(seo_gate.strip_tags(full_html).split())
    if studio_shot and word_count >= 600:
        optimized_html = strip_seo_boilerplate(full_html)
        opt_meta = {
            "rankmath_estimate": estimate_rankmath_score(
                optimized_html,
                focus_keyword=str(seo.get("focus_keyword") or ""),
                seo_title=str(seo.get("title") or ""),
                meta_description=str(seo.get("description") or ""),
                slug=str(deploy.get("slug") or ""),
                featured_image_alt=str(seo.get("featured_image_alt") or ""),
            ).to_dict(),
        }
    else:
        optimized_html, seo, opt_meta = optimize_for_rankmath(
            full_html,
            {k: str(v) for k, v in seo.items()},
            page_title=str(meta.get("title") or ""),
            slug=str(deploy.get("slug") or ""),
            brand=brand,
        )
        optimized_html = strip_seo_boilerplate(optimized_html)
    deploy["seo"] = seo
    deploy["rankmath_preview_score"] = opt_meta.get("rankmath_estimate", {}).get("score")
    words = len(seo_gate.strip_tags(optimized_html).split())
    title_lower = str(meta.get("title") or "").lower()
    slug = str(deploy.get("slug") or "")
    if seo_gate.is_contact_page(slug=slug, page_title=str(meta.get("title") or "")):
        deploy["page_type"] = "contact"
    else:
        long_form = 2500
        is_lane_guide = any(w in title_lower for w in ("guide", "united kingdom", " to uk", " to usa", " to australia"))
        current_type = deploy.get("page_type") or "standard"
        if is_lane_guide and words >= long_form:
            deploy["page_type"] = "guide"
        elif current_type == "guide" and words < long_form:
            deploy["page_type"] = "standard"
        elif not deploy.get("page_type"):
            deploy["page_type"] = "standard"
    meta["deploy"] = deploy
    if persist and template_id and optimized_html.strip():
        if "<html" in optimized_html.lower() or "<head" in optimized_html.lower():
            templates.save_preview_html(template_id, optimized_html)
    return meta


def preview_elementor(template_id: str) -> dict[str, Any]:
    meta = templates.load_meta(template_id)
    full_html = templates.load_preview_html(template_id)
    preview_html = strip_chrome_sections(full_html)
    style_id = meta.get("style_id")
    tokens: dict[str, Any] = {}
    if style_id:
        try:
            tokens = design_styles.load_style(style_id, include_widgets=False).get("tokens") or {}
        except FileNotFoundError:
            pass
    elementor_json = _elementor_json_for_deploy(
        template_id, meta, preview_html, tokens, document_html=full_html
    )
    return {
        "template_id": template_id,
        "elements": len(elementor_json),
        "json": elementor_json,
    }


def run_template_seo_gate(template_id: str) -> dict[str, Any]:
    meta = templates.load_meta(template_id)
    html = strip_chrome_sections(templates.load_preview_html(template_id))
    meta = _sync_deploy_seo_from_preview({**meta, "id": template_id}, html, persist=True)
    templates.save_meta(template_id, meta)
    html = strip_chrome_sections(templates.load_preview_html(template_id))
    report = seo_gate.gate_from_template_meta({**meta, "id": template_id}, html, optimized=True)
    out = report.to_dict()
    out["rankmath_checks"] = [
        c for c in out.get("checks", []) if str(c.get("name", "")).startswith("rankmath_")
    ]
    post_id = int((meta.get("deploy") or {}).get("post_id") or 0)
    if post_id:
        try:
            deployer = SiteDeploy(str(meta.get("site_id")))
            namespace = deployer.site.get("mu_plugin_namespace") or "thainexus/v1"
            _, recalc = deployer.wp_request(
                "POST",
                f"{deployer.base}/wp-json/{namespace}/recalculate-seo/{post_id}",
            )
            if isinstance(recalc, dict):
                live = int(recalc.get("estimated_score") or recalc.get("score") or 0)
                if live:
                    out["rankmath_live_score"] = live
                    out["rankmath_live_word_count"] = int(recalc.get("word_count") or 0)
        except Exception:
            pass
    return out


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
    audit.append_audit(template_id, action="submit_review", actor=submitted_by, detail=note)
    return meta


def reject_review(
    template_id: str,
    *,
    rejected_by: str = "",
    reason: str = "",
) -> dict[str, Any]:
    meta = templates.reject_review(template_id, rejected_by=rejected_by, reason=reason)
    audit.append_audit(template_id, action="reject", actor=rejected_by, detail=reason)
    return meta


def save_deploy_settings(template_id: str, deploy: dict[str, Any]) -> dict[str, Any]:
    meta = templates.save_deploy_meta(template_id, deploy)
    audit.append_audit(template_id, action="save_deploy", actor="Staff", detail="Deploy workflow saved")
    return meta


def _resolve_deploy_status(*, is_new_page: bool, publish: bool) -> str | None:
    """New pages are always draft. Existing pages publish live when owner requests it."""
    if is_new_page:
        return "draft"
    if publish:
        return "publish"
    return None


def apply_rankmath_for_shot(template_id: str, seo: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Push Rank Math meta to WordPress when the shot is linked to a post."""
    meta = templates.load_meta(template_id)
    deploy_meta = meta.get("deploy") or {}
    post_id = deploy_meta.get("post_id") or deploy_meta.get("source_post_id")
    site_id = meta.get("site_id")
    payload = _seo_payload({**deploy_meta, "seo": seo or deploy_meta.get("seo") or {}})
    if not site_id or not post_id:
        return None
    if not any(payload.get(k) for k in ("title", "description", "focus_keyword", "canonical_path", "canonical_url")):
        return None
    deployer = SiteDeploy(str(site_id))
    result = deployer.apply_seo(int(post_id), payload)
    namespace = deployer.site.get("mu_plugin_namespace") or "thainexus/v1"
    deployer.wp_request("POST", f"{deployer.base}/wp-json/{namespace}/recalculate-seo/{int(post_id)}")
    return result if isinstance(result, dict) else {"raw": result}


def _load_build_hub_module() -> Any:
    import importlib.util

    path = ROOT / "scripts" / "build-hub-from-templates.py"
    spec = importlib.util.spec_from_file_location("build_hub_templates", path)
    if not spec or not spec.loader:
        raise RuntimeError("build-hub-from-templates.py not found")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SLUG_TO_GUIDE: dict[str, str] = {
    "mail-forwarding-thailand-to-uk": "uk",
    "mail-forwarding-thailand-to-usa": "usa",
    "mail-forwarding-thailand-to-australia": "australia",
    "mail-forwarding-thailand-to-japan": "japan",
    "mail-forwarding-thailand-to-canada": "canada",
    "mail-forwarding-thailand-to-germany": "germany",
    "mail-forwarding-thailand-to-singapore": "singapore",
    "mail-forwarding-thailand-to-uae": "uae",
    "mail-forwarding-thailand-to-india": "india",
}

_HUB_SLUGS = frozenset(
    {
        "mail-forwarding-from-thailand",
        "mail-forwarding-from-thailand-by-destination",
    }
)


def _factory_elementor_json(meta: dict[str, Any], deploy_meta: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Native Elementor JSON from build-hub / elementor_factory (editable widgets)."""
    slug = str(deploy_meta.get("slug") or "").strip().lower()
    if not slug:
        return None
    hub = _load_build_hub_module()
    if slug in _HUB_SLUGS:
        return hub.build_page()
    country = _SLUG_TO_GUIDE.get(slug)
    if country:
        return hub.build_country_guide_page(country, validate=True)
    return None


def _studio_designed_shot(meta: dict[str, Any], deploy_meta: dict[str, Any], preview_html: str) -> bool:
    """Opus/studio HTML should deploy with HTML widgets, not lossy widget conversion."""
    if deploy_meta.get("preview_mode") == "studio":
        return True
    if deploy_meta.get("redesigned_from_elementor"):
        return True
    if meta.get("agent_engine") == "opus":
        return True
    return html_to_elementor.is_studio_designed_html(preview_html)


def _elementor_json_for_deploy(
    template_id: str,
    meta: dict[str, Any],
    preview_html: str,
    tokens: dict[str, Any],
    *,
    document_html: str | None = None,
) -> list[dict[str, Any]]:
    """Studio HTML widget (matches preview) or native factory Elementor (editable widgets)."""
    deploy_meta = meta.get("deploy") or {}
    doc = document_html or preview_html
    mode = str(deploy_meta.get("elementor_mode") or "studio").lower()

    if mode == "native":
        native = _factory_elementor_json(meta, deploy_meta)
        if native:
            return native
        raise ValueError(
            "Native Elementor mode requires a known hub or country slug. "
            "Set slug to mail-forwarding-thailand-to-uk (or another lane) or use Studio design mode."
        )

    if _studio_designed_shot(meta, deploy_meta, doc):
        return html_to_elementor.html_shot_to_elementor_fidelity(
            preview_html, tokens=tokens, document_html=doc
        )

    export_rel = deploy_meta.get("elementor_export")
    if export_rel and deploy_meta.get("preview_mode") != "studio":
        export_path = ROOT / str(export_rel)
        if export_path.is_file():
            try:
                data = json.loads(export_path.read_text())
                rows = data.get("json") if isinstance(data, dict) else data
                if isinstance(rows, list) and rows and not deploy_meta.get("preview_dirty"):
                    return rows
            except (json.JSONDecodeError, OSError):
                pass

    return html_to_elementor.html_shot_to_elementor(preview_html, tokens=tokens)


def deploy_shot(
    template_id: str,
    *,
    post_id: int | None = None,
    publish: bool = False,
    require_approved: bool = True,
    published_by: str = "Admin",
    skip_seo_gate: bool = False,
) -> dict[str, Any]:
    meta = templates.load_meta(template_id)
    site_id = meta["site_id"]
    deploy_meta = meta.get("deploy") or {}
    target_post_id = int(post_id or deploy_meta.get("post_id") or 0)

    if require_approved and meta.get("status") != "approved":
        raise ValueError("Shot must be approved before deploy. Staff should submit for review first.")

    gate_report = run_template_seo_gate(template_id)
    meta = templates.load_meta(template_id)
    deploy_meta = meta.get("deploy") or {}
    if not skip_seo_gate and not gate_report.get("passed"):
        failed = [c for c in gate_report.get("checks", []) if c.get("required") and not c.get("passed")]
        names = ", ".join(c.get("name", "?") for c in failed[:5])
        raise ValueError(f"SEO gate failed ({gate_report.get('estimated_score', 0)}/100): {names}")

    page_mode = deploy_meta.get("page_mode") or ("existing" if target_post_id else "new")
    is_new_page = not target_post_id and page_mode == "new"

    if not target_post_id and page_mode == "new":
        new_page = deploy_meta.get("new_page") or {}
        title = new_page.get("title") or meta.get("title") or "New page"
        slug = deploy_meta.get("slug") or new_page.get("slug") or template_id[:50]
        deployer = SiteDeploy(site_id)
        target_post_id = deployer.create_page(title, slug, status="draft")
        is_new_page = True
    elif not target_post_id:
        raise ValueError("Set a WordPress post ID or choose New page with title and slug")

    deployer = SiteDeploy(site_id)
    existing_status = ""
    if not is_new_page:
        existing_status = (deployer.fetch_page(target_post_id).get("status") or "").lower()
    status_to_set = _resolve_deploy_status(is_new_page=is_new_page, publish=publish)

    preview_html = strip_chrome_sections(templates.load_preview_html(template_id))
    full_html = templates.load_preview_html(template_id)
    style_id = meta.get("style_id")
    tokens: dict[str, Any] = {}
    if style_id:
        try:
            tokens = design_styles.load_style(style_id, include_widgets=False).get("tokens") or {}
        except FileNotFoundError:
            pass

    elementor_json = _elementor_json_for_deploy(
        template_id, meta, preview_html, tokens, document_html=full_html
    )
    builds_dir = ROOT / "sites" / site_id / "builds"
    builds_dir.mkdir(parents=True, exist_ok=True)
    export_path = builds_dir / f"{template_id}-elementor.json"
    export_path.write_text(json.dumps({"json": elementor_json}, indent=2))

    wp_payload: dict[str, Any] = {}
    if status_to_set:
        wp_payload["status"] = status_to_set
    if deploy_meta.get("slug"):
        wp_payload["slug"] = deploy_meta["slug"]
    if wp_payload:
        code, wp_result = deployer.wp_request(
            "POST",
            f"{deployer.base}/wp-json/wp/v2/pages/{target_post_id}",
            wp_payload,
        )
        if code != 200:
            raise RuntimeError(f"WordPress page update failed ({code}): {wp_result}")

    import_result = deployer.import_page(target_post_id, elementor_json)
    deployer.enable_elementor_builder(target_post_id)

    seo = _seo_payload(deploy_meta)
    if seo.get("title") or seo.get("description") or seo.get("focus_keyword") or seo.get("canonical_path"):
        deployer.apply_seo(target_post_id, seo)

    time.sleep(3)
    namespace = deployer.site.get("mu_plugin_namespace") or "thainexus/v1"
    _, recalc = deployer.wp_request(
        "POST", f"{deployer.base}/wp-json/{namespace}/recalculate-seo/{target_post_id}"
    )
    live_score = 0
    if isinstance(recalc, dict):
        live_score = int(recalc.get("estimated_score") or recalc.get("score") or 0)
    min_live = seo_gate.min_seo_score_for_page(
        deployer.site,
        slug=str(deploy_meta.get("slug") or ""),
        page_title=str(meta.get("title") or ""),
        page_type=str(deploy_meta.get("page_type") or "standard"),
    )
    if (
        not skip_seo_gate
        and publish
        and live_score > 0
        and live_score < min_live
    ):
        raise ValueError(
            f"Live Rank Math score {live_score}/100 after publish (min {min_live}). "
            "Re-run SEO gate in studio or add more on-page copy."
        )

    canonical = deploy_meta.get("canonical_path") or ""
    final_status = status_to_set or existing_status or "draft"
    if canonical and final_status == "publish":
        deployer.purge_cache(canonical)

    page_link = ""
    _, page = deployer.wp_request("GET", f"{deployer.base}/wp-json/wp/v2/pages/{target_post_id}")
    if isinstance(page, dict):
        page_link = page.get("link") or ""

    live_url = deploy_meta.get("live_url") or ""
    if not live_url:
        live_url = page_link

    meta.setdefault("deploy", {})
    meta["deploy"]["post_id"] = target_post_id
    meta["deploy"]["last_deployed_at"] = _now()
    meta["deploy"]["export_path"] = str(export_path.relative_to(ROOT))
    meta["deploy"]["wp_status"] = final_status
    meta["deploy"]["preview_dirty"] = False
    if live_score:
        meta["deploy"]["rankmath_live_score"] = live_score
    if _studio_designed_shot(meta, meta["deploy"], preview_html):
        meta["deploy"]["preview_mode"] = "studio"
        meta["deploy"]["deploy_engine"] = (
            "native_elementor" if deploy_meta.get("elementor_mode") == "native" else "studio_html"
        )
    if page_link:
        if final_status == "publish":
            meta["deploy"]["live_url"] = page_link
            meta["deploy"]["draft_url"] = ""
        else:
            meta["deploy"]["draft_url"] = page_link
    meta["approval"] = {
        **(meta.get("approval") or {}),
        "published_at": _now(),
        "published_by": published_by,
    }
    meta["status"] = "approved"
    templates.save_meta(template_id, meta)
    audit.append_audit(
        template_id,
        action="deploy_draft" if final_status == "draft" else "publish",
        actor=published_by,
        detail=f"post_id={target_post_id} status={final_status}",
        meta={"draft_url": page_link, "wp_status": final_status, "seo_score": live_score or gate_report.get("estimated_score")},
    )

    return {
        "template_id": template_id,
        "site_id": site_id,
        "post_id": target_post_id,
        "wp_status": final_status,
        "draft_url": page_link if final_status == "draft" else "",
        "live_url": page_link if final_status == "publish" else "",
        "elements": len(elementor_json),
        "import": import_result,
        "export_path": str(export_path.relative_to(ROOT)),
        "seo_gate": gate_report,
        "rankmath_live_score": live_score,
    }
