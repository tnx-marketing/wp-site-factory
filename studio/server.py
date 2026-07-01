#!/usr/bin/env python3
"""Local design studio: templates, design styles, viewport preview, agent."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parent
PUBLIC = STUDIO / "public"
sys.path.insert(0, str(STUDIO))

from lib import agent, brand_assets, client_manager, dna, deploy, design_styles, repo_fs, shot_import, site_factory, site_secrets, studio_agent, style_import, templates, wp_pages  # noqa: E402
from lib import audit, cursor_bridge  # noqa: E402
from lib import agent_context  # noqa: E402
from lib.agent_tools import TOOL_DEFINITIONS, get_tool_definitions  # noqa: E402
from lib.studio_config import load_studio_config, verify_publish_key  # noqa: E402
from urllib.parse import parse_qs

agent._load_env()
try:
    site_secrets.bootstrap_env_from_mcp()
except Exception:
    pass

DEFAULT_PORT = 8765


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "DesignStudio/2.0"

    def log_message(self, fmt: str, *args) -> None:
        if self.path.startswith("/api/"):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8") or "{}")
        return data if isinstance(data, dict) else {}

    def _send_html(self, html: str, status: int = 200) -> None:
        data = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(404)
            return
        content = path.read_bytes()
        mime, _ = mimetypes.guess_type(str(path))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        parts = path.strip("/").split("/")

        if path == "/api/health":
            cfg = load_studio_config()
            self._send_json(
                {
                    "ok": True,
                    "version": 2,
                    "features": {
                        "brand_sync": True,
                        "shot_deploy": True,
                        "page_search": True,
                        "shot_import": True,
                        "logo_upload": True,
                        "approval_flow": True,
                        "seo_gate": True,
                        "revisions": True,
                        "studio_agent": True,
                        "repo_files": True,
                        "clients_hub": True,
                        "wordpress_plugins": True,
                    },
                    "studio": cfg,
                    "templates_dir": str(templates.TEMPLATES_DIR),
                    "styles_dir": str(design_styles.STYLES_DIR),
                }
            )
            return

        if path == "/api/studio/config":
            self._send_json(load_studio_config())
            return

        if path == "/api/registry":
            reg = design_styles.load_registry()
            reg["styles"] = design_styles.list_styles()
            self._send_json(reg)
            return

        if path == "/api/agent/contexts":
            self._send_json(agent_context.list_context_options())
            return

        if path == "/api/agent/config":
            agent._load_env()
            cfg = agent.agent_config()
            cursor = cursor_bridge.cursor_available()
            self._send_json(
                {
                    **cfg,
                    "has_api_key": bool(__import__("os").environ.get("ANTHROPIC_API_KEY", "").strip()),
                    "cursor": cursor,
                    "default_engine": "cursor" if cursor.get("available") else "anthropic",
                    "contexts": agent_context.list_context_options(),
                    "studio_agent_tools": [t["name"] for t in get_tool_definitions()],
                    "tool_count": len(get_tool_definitions()),
                }
            )
            return

        if path.startswith("/api/cursor/stream/"):
            stream_key = path.split("/")[-1]
            qs = parse_qs(parsed.query)
            offset = int((qs.get("offset") or ["0"])[0])
            events, done = cursor_bridge.read_stream_events(stream_key, after=offset)
            result = None
            for evt in events:
                if evt.get("type") == "complete":
                    result = evt.get("data")
            self._send_json({"events": events, "done": done, "result": result, "next_offset": offset + len(events)})
            return

        if path == "/api/files":
            qs = parse_qs(parsed.query)
            rel = (qs.get("path") or [""])[0]
            try:
                offset = int((qs.get("offset") or ["1"])[0])
                limit_raw = (qs.get("limit") or [""])[0]
                limit = int(limit_raw) if limit_raw else None
                self._send_json(repo_fs.read_file(rel, offset=offset, limit=limit))
            except repo_fs.RepoFsError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/files/list":
            qs = parse_qs(parsed.query)
            rel = (qs.get("path") or ["."])[0]
            depth = int((qs.get("depth") or ["2"])[0])
            try:
                self._send_json(repo_fs.list_directory(rel, depth=depth))
            except repo_fs.RepoFsError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/files/search":
            qs = parse_qs(parsed.query)
            pattern = (qs.get("pattern") or qs.get("q") or [""])[0]
            rel = (qs.get("path") or ["."])[0]
            glob_pat = (qs.get("glob") or [None])[0]
            try:
                self._send_json(repo_fs.search_files(pattern, path=rel, glob=glob_pat))
            except repo_fs.RepoFsError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/sites":
            self._send_json({"sites": dna.list_sites()})
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "pricing-plans":
            site_id = parts[2]
            try:
                from lib.pricing_plans import load_pricing_catalog

                self._send_json(load_pricing_catalog(site_id, refresh=True))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 502)
            return

        if path == "/api/clients":
            self._send_json({"clients": client_manager.list_clients()})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "clients":
            site_id = parts[2]
            try:
                self._send_json(client_manager.client_detail(site_id))
            except (FileNotFoundError, ValueError) as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "clients" and parts[3] == "health":
            try:
                self._send_json(client_manager.health_check(parts[2]))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "clients" and parts[3] == "wordpress":
            try:
                self._send_json(client_manager.wordpress_stack(parts[2]))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/secrets/status":
            self._send_json(site_secrets.secret_status())
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "onboarding":
            try:
                self._send_json(site_factory.connection_checklist(parts[2]))
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) >= 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "dna":
            try:
                self._send_json(dna.load_site_dna(parts[2]))
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "brand" and parts[4] == "variants":
            try:
                self._send_json({"variants": brand_assets.list_logo_variants(parts[2])})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "styles" and parts[3] == "widgets":
            try:
                style = design_styles.load_style(parts[2], include_widgets=True)
                self._send_json({"widgets": design_styles.widget_catalog_summary(parts[2]), "catalog": style.get("widgets", {})})
            except FileNotFoundError:
                self._send_json({"error": "Style not found"}, 404)
            return

        if path == "/api/styles":
            self._send_json({"styles": design_styles.list_styles()})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "styles":
            style_id = parts[2]
            try:
                include = parsed.query != "summary=1"
                self._send_json(design_styles.load_style(style_id, include_widgets=include))
            except FileNotFoundError:
                self._send_json({"error": "Style not found"}, 404)
            return

        if path == "/api/templates":
            qs = parse_qs(parsed.query)
            q = (qs.get("q") or [""])[0].strip().lower()
            rows = templates.list_templates()
            if q:
                rows = [
                    t
                    for t in rows
                    if q in (t.get("title") or "").lower()
                    or q in (t.get("site_id") or "").lower()
                    or q in (t.get("id") or "").lower()
                ]
            self._send_json({"templates": rows})
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "audit":
            try:
                self._send_json({"events": audit.load_audit(parts[2])})
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "revisions":
            try:
                self._send_json({"revisions": templates.list_revisions(parts[2])})
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "seo-gate":
            try:
                self._send_json(deploy.run_template_seo_gate(parts[2]))
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "templates" and parts[4] == "preview":
            try:
                if parts[3] == "deploy":
                    self._send_json(deploy.preview_elementor(parts[2]))
                else:
                    self.send_error(404)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "pages" and parts[4] == "search":
            qs = parse_qs(parsed.query)
            query = (qs.get("q") or [""])[0]
            try:
                limit = int((qs.get("limit") or ["25"])[0])
            except ValueError:
                limit = 25
            try:
                self._send_json({"pages": wp_pages.search_pages(parts[2], query, limit=limit)})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "references":
            try:
                site_dna = dna.load_site_dna(parts[2])
                self._send_json(
                    {
                        "reference_pages": site_dna.get("reference_pages") or [],
                        "exports": site_dna.get("exports") or [],
                        "mockups": site_dna.get("mockups") or [],
                    }
                )
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "elementor-outline":
            try:
                from lib.elementor_read import elementor_outline

                self._send_json(elementor_outline(parts[2]))
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "templates":
            try:
                from lib.preview_routing import preview_info

                meta = templates.load_meta(parts[2])
                meta["comments"] = templates.load_comments(parts[2])
                meta["revisions"] = templates.list_revisions(parts[2])[:10]
                meta["audit"] = audit.load_audit(parts[2])[-20:]
                meta["preview"] = preview_info(meta)
                self._send_json(meta)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        if path.startswith("/preview/style/"):
            style_id = path.split("/preview/style/", 1)[1].strip("/").split("?")[0]
            qs = parse_qs(parsed.query)
            site_id = (qs.get("site_id") or [None])[0]
            try:
                from lib.widgets_catalog import compose_style_showcase_html

                site_name = None
                if site_id:
                    try:
                        site_name = dna.load_site_dna(site_id).get("name")
                    except FileNotFoundError:
                        pass
                html = compose_style_showcase_html(style_id, site_id=site_id, site_name=site_name)
                self._send_html(html)
            except FileNotFoundError:
                self.send_error(404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
            return

        if path.startswith("/preview/"):
            template_id = path.split("/preview/", 1)[1].strip("/").split("?")[0]
            try:
                html = templates.resolve_preview_html(template_id)
                self._send_html(html)
            except FileNotFoundError:
                self.send_error(404)
            return

        if path.startswith("/assets/sites/"):
            rel = path[len("/assets/sites/") :]
            parts = rel.split("/", 1)
            if len(parts) != 2:
                self.send_error(404)
                return
            site_id, filename = parts[0], parts[1]
            target = (ROOT / "sites" / site_id / "assets" / "brand" / filename).resolve()
            brand_root = (ROOT / "sites" / site_id / "assets" / "brand").resolve()
            if not str(target).startswith(str(brand_root)) or not target.is_file():
                self.send_error(404)
                return
            self._send_file(target)
            return

        if path.startswith("/assets/"):
            rel = path[len("/assets/") :]
            target = (PUBLIC / rel).resolve()
            if not str(target).startswith(str(PUBLIC.resolve())):
                self.send_error(403)
                return
            self._send_file(target)
            return

        if path in ("/", "/index.html"):
            self._send_file(PUBLIC / "index.html")
            return

        if path == "/favicon.ico":
            fav = PUBLIC / "favicon.svg"
            if fav.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml")
                content = fav.read_bytes()
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            self.send_error(404)
            return

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        parts = path.strip("/").split("/")

        if path == "/api/studio/verify-key":
            body = self._read_json_body()
            ok = verify_publish_key(str(body.get("publish_key") or ""))
            self._send_json({"admin": ok})
            return

        if path == "/api/secrets":
            body = self._read_json_body()
            updates = body.get("secrets") if isinstance(body.get("secrets"), dict) else body
            if not isinstance(updates, dict):
                self._send_json({"error": "Expected secrets object"}, 400)
                return
            try:
                self._send_json(site_secrets.save_secrets({str(k): str(v) for k, v in updates.items()}))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/sites/register":
            body = self._read_json_body()
            try:
                result = site_factory.register_site(
                    site_id=body.get("site_id"),
                    name=body.get("name"),
                    url=str(body.get("url") or ""),
                    template_site_id=str(body.get("template_site_id") or "bootycenter"),
                )
                if result.get("created"):
                    wp = client_manager.scaffold_wordpress_workspace(result["site_id"])
                    result["wordpress_scaffold"] = wp
                self._send_json(result, 201 if result.get("created") else 200)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "clients" and parts[3] == "scaffold":
            try:
                result = client_manager.scaffold_wordpress_workspace(parts[2])
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "clients" and parts[3] == "plugins":
            body = self._read_json_body()
            try:
                result = client_manager.scaffold_plugin(
                    parts[2],
                    str(body.get("slug") or ""),
                    body.get("name"),
                )
                self._send_json(result, 201 if result.get("created") else 200)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "clients" and parts[3] == "assign-style":
            body = self._read_json_body()
            try:
                style_id = str(body.get("style_id") or "bootycenter-premium-flat")
                reg = design_styles.assign_style_to_site(parts[2], style_id)
                self._send_json({"site_id": parts[2], "style_id": style_id, "registry": reg})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/agent/create":
            agent._load_env()
            body = self._read_json_body()
            try:
                result = agent.create_from_prompt(
                    prompt=str(body.get("prompt") or ""),
                    site_id=str(body.get("site_id") or "bootycenter"),
                    style_id=body.get("style_id"),
                    title=body.get("title"),
                )
                self._send_json(result, 201)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/agent/edit-style":
            agent._load_env()
            body = self._read_json_body()
            try:
                result = agent.edit_style_from_prompt(
                    style_id=str(body.get("style_id") or ""),
                    prompt=str(body.get("prompt") or ""),
                )
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/agent/edit-dna":
            agent._load_env()
            body = self._read_json_body()
            try:
                result = agent.edit_dna_from_prompt(
                    site_id=str(body.get("site_id") or ""),
                    prompt=str(body.get("prompt") or ""),
                    sync_to_site_files=bool(body.get("sync_to_site_files", True)),
                )
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/agent/edit-shot":
            agent._load_env()
            body = self._read_json_body()
            try:
                result = agent.edit_shot_from_prompt(
                    template_id=str(body.get("template_id") or ""),
                    prompt=str(body.get("prompt") or ""),
                )
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/agent/chat":
            agent._load_env()
            body = self._read_json_body()
            message = str(body.get("message") or "")
            site_id = str(body.get("site_id") or "thainexus")
            context_scope = agent_context.normalize_scope(
                body.get("context_scope"),
                body.get("site_id"),
            )
            setting_sources = str(body.get("setting_sources") or "all")
            engine = str(body.get("engine") or "auto")
            cursor_cfg = cursor_bridge.cursor_available()
            use_cursor = engine in ("auto", "cursor") and cursor_cfg.get("available")

            if body.get("stream") and use_cursor:
                try:
                    stream_key = cursor_bridge.start_streamed_chat(
                        message,
                        context_scope=context_scope,
                        setting_sources=setting_sources,
                        cursor_agent_id=body.get("cursor_agent_id"),
                    )
                    self._send_json({"stream_key": stream_key, "engine": "cursor", "context_scope": context_scope})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)
                return

            if use_cursor:
                try:
                    result = cursor_bridge.chat(
                        message=message,
                        context_scope=context_scope,
                        setting_sources=setting_sources,
                        cursor_agent_id=body.get("cursor_agent_id"),
                    )
                    self._send_json(result)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)
                return

            try:
                result = studio_agent.chat(
                    message=message,
                    site_id=agent_context.site_id_for_scope(context_scope) or site_id,
                    context_scope=context_scope,
                    setting_sources=setting_sources,
                    messages=body.get("messages") if isinstance(body.get("messages"), list) else None,
                    auto_continue=bool(body.get("auto_continue", True)),
                )
                result["engine"] = "anthropic-fallback"
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        parts = path.strip("/").split("/")
        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "brand" and parts[4] == "upload":
            site_id = parts[2]
            body = self._read_json_body()
            try:
                entry = brand_assets.upload_logo(
                    site_id,
                    filename=str(body.get("filename") or "logo.png"),
                    data=str(body.get("data") or ""),
                    label=str(body.get("label") or ""),
                    best_on=body.get("best_on"),
                )
                self._send_json({"variant": entry, "dna": dna.load_site_dna(site_id)}, 201)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "brand" and parts[4] == "sync":
            try:
                site_id = parts[2]
                cfg = dna.load_site_config(site_id)
                manifest = brand_assets.sync_site_brand_assets(
                    site_id,
                    site_name=cfg.get("name"),
                    site_url=cfg.get("url"),
                )
                summary = brand_assets.sync_summary(manifest)
                self._send_json({"manifest": manifest, "summary": summary, "dna": dna.load_site_dna(site_id)})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": brand_assets._friendly_asset_error(exc)}, 400)
            return

        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "styles" and parts[3] == "import-page":
            style_id = parts[2]
            body = self._read_json_body()
            try:
                result = style_import.import_wordpress_page_to_style(
                    style_id,
                    str(body.get("site_id") or ""),
                    post_id=int(body["post_id"]) if body.get("post_id") else None,
                    url=str(body.get("url") or "").strip() or None,
                )
                self._send_json({**result, "style": design_styles.load_style(style_id)})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/styles":
            body = self._read_json_body()
            try:
                meta = design_styles.create_style(
                    name=str(body.get("name") or "New style"),
                    description=str(body.get("description") or ""),
                    tokens=body.get("tokens") or {},
                    style_id=body.get("style_id"),
                    widgets=body.get("widgets") or {},
                )
                self._send_json(meta, 201)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/templates/import-from-page":
            body = self._read_json_body()
            site_id = str(body.get("site_id") or "").strip()
            if not site_id:
                self._send_json({"error": "site_id is required"}, 400)
                return
            try:
                result = shot_import.import_wordpress_page_as_shot(
                    site_id,
                    post_id=body.get("post_id"),
                    url=body.get("url"),
                    style_id=body.get("style_id"),
                )
                self._send_json(result, 201)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/templates":
            body = self._read_json_body()
            try:
                meta = templates.create_template(
                    title=str(body.get("title") or "Untitled"),
                    site_id=str(body.get("site_id") or "bootycenter"),
                    preview_html=str(body.get("preview_html") or ""),
                    status=str(body.get("status") or "draft"),
                    sections=body.get("sections") or [],
                    notes=str(body.get("notes") or ""),
                    palette=body.get("palette") or {},
                    template_id=body.get("template_id"),
                )
                if body.get("style_id"):
                    meta["style_id"] = body["style_id"]
                    templates.save_meta(meta["id"], meta)
                self._send_json(meta, 201)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path.startswith("/api/templates/") and path.endswith("/comments"):
            template_id = path.split("/")[3]
            body = self._read_json_body()
            try:
                row = templates.add_comment(
                    template_id,
                    author=str(body.get("author") or "You"),
                    text=str(body.get("text") or ""),
                    section=body.get("section"),
                )
                self._send_json(row, 201)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "submit-review":
            template_id = parts[2]
            body = self._read_json_body()
            try:
                gate = deploy.run_template_seo_gate(template_id)
                if not gate.get("passed"):
                    self._send_json({"error": "SEO gate must pass before submit", "seo_gate": gate}, 400)
                    return
                meta = deploy.submit_for_review(
                    template_id,
                    deploy=body.get("deploy"),
                    submitted_by=str(body.get("submitted_by") or ""),
                    note=str(body.get("note") or ""),
                )
                self._send_json({**meta, "seo_gate": gate})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "reject-review":
            template_id = parts[2]
            body = self._read_json_body()
            try:
                meta = deploy.reject_review(
                    template_id,
                    rejected_by=str(body.get("rejected_by") or "Owner"),
                    reason=str(body.get("reason") or ""),
                )
                self._send_json(meta)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "save-deploy":
            template_id = parts[2]
            body = self._read_json_body()
            try:
                meta = deploy.save_deploy_settings(template_id, body.get("deploy") or {})
                self._send_json(meta)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "revisions" and parts[4] == "restore":
            template_id = parts[2]
            body = self._read_json_body()
            try:
                meta = templates.restore_revision(template_id, str(body.get("revision_id") or ""))
                audit.append_audit(template_id, action="restore_revision", detail=str(body.get("revision_id") or ""))
                self._send_json(meta)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "pull-page":
            template_id = parts[2]
            body = self._read_json_body()
            site_id = str(body.get("site_id") or "").strip()
            post_id = body.get("post_id")
            if not site_id or not post_id:
                self._send_json({"error": "site_id and post_id are required"}, 400)
                return
            try:
                result = shot_import.pull_page_into_shot(template_id, site_id, int(post_id))
                self._send_json(result)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "deploy":
            template_id = parts[2]
            body = self._read_json_body()
            cfg = load_studio_config()
            publish_key = str(body.get("publish_key") or "")
            owner_verified = bool(publish_key) and verify_publish_key(publish_key)
            if cfg["publish_locked"] and not owner_verified:
                self._send_json({"error": "Invalid deploy key. Only the site owner can push to WordPress."}, 403)
                return
            try:
                if body.get("deploy"):
                    meta = templates.load_meta(template_id)
                    meta["deploy"] = {**(meta.get("deploy") or {}), **body["deploy"]}
                    templates.save_meta(template_id, meta)
                want_live = bool(body.get("publish", False))
                require_approved = bool(cfg["require_approval"]) and not owner_verified
                result = deploy.deploy_shot(
                    template_id,
                    post_id=body.get("post_id"),
                    publish=want_live,
                    require_approved=require_approved,
                    published_by=str(body.get("published_by") or "Admin"),
                    skip_seo_gate=bool(body.get("force_publish")),
                )
                self._send_json(result)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                err_payload: dict = {"error": str(exc)}
                if "SEO gate failed" in str(exc):
                    try:
                        err_payload["seo_gate"] = deploy.run_template_seo_gate(template_id)
                    except Exception:
                        pass
                self._send_json(err_payload, 400)
            return

        self.send_error(404)

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        body = self._read_json_body()
        parts = path.strip("/").split("/")

        if path == "/api/files":
            rel = str(body.get("path") or "")
            content = str(body.get("content") if body.get("content") is not None else "")
            try:
                self._send_json(repo_fs.write_file(rel, content))
            except repo_fs.RepoFsError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/registry/assignments":
            site_id = str(body.get("site_id") or "")
            style_id = str(body.get("style_id") or "")
            try:
                reg = design_styles.assign_style_to_site(site_id, style_id)
                self._send_json(reg)
            except (FileNotFoundError, KeyError) as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "dna":
            site_id = parts[2]
            try:
                sync = body.get("sync_to_site_files", True)
                saved = dna.save_site_dna(site_id, body, sync_to_site_files=bool(sync))
                self._send_json(saved)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except (TypeError, ValueError) as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path.startswith("/api/styles/"):
            style_parts = path.strip("/").split("/")
            if len(style_parts) == 5 and style_parts[3] == "widgets":
                style_id, widget_id = style_parts[2], style_parts[4]
                try:
                    if "delete" in body and body["delete"]:
                        design_styles.delete_widget(style_id, widget_id)
                        self._send_json({"deleted": widget_id})
                    else:
                        widget = design_styles.update_widget(style_id, widget_id, body.get("widget") or body)
                        self._send_json(widget)
                except (FileNotFoundError, KeyError) as exc:
                    self._send_json({"error": str(exc)}, 404)
                return

            style_id = style_parts[2]
            try:
                meta = design_styles.load_style(style_id, include_widgets=False)
                for key in ("name", "description", "tokens"):
                    if key in body:
                        meta[key] = body[key]
                design_styles.save_style(style_id, meta)
                if "widgets" in body:
                    design_styles.save_widgets(style_id, body["widgets"])
                self._send_json(design_styles.load_style(style_id))
            except FileNotFoundError:
                self._send_json({"error": "Style not found"}, 404)
            return

        if len(parts) == 6 and parts[0] == "api" and parts[1] == "templates" and parts[3] == "comments" and parts[5] == "resolve":
            template_id = parts[2]
            comment_id = parts[4]
            try:
                row = templates.resolve_comment(template_id, comment_id, bool(body.get("resolved", True)))
                self._send_json(row)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            except KeyError:
                self._send_json({"error": "Comment not found"}, 404)
            return

        if path.startswith("/api/templates/"):
            template_id = path.split("/")[3]
            try:
                meta = templates.load_meta(template_id)
                for key in ("title", "status", "notes", "sections", "style_id", "deploy", "approval"):
                    if key in body:
                        meta[key] = body[key]
                templates.save_meta(template_id, meta)
                self._send_json(meta)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        self.send_error(404)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/templates/") and path.count("/") == 3:
            template_id = path.split("/")[3]
            try:
                templates.delete_template(template_id)
                self._send_json({"deleted": template_id})
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        parts = path.strip("/").split("/")
        if len(parts) == 6 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "brand" and parts[4] == "variants":
            try:
                removed = brand_assets.delete_logo_variant(parts[2], parts[5])
                self._send_json({"deleted": removed, "dna": dna.load_site_dna(parts[2])})
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        self.send_error(404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local design studio server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    templates.ensure_templates_dir()
    design_styles.STYLES_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)

    if args.check:
        print(f"OK studio root: {STUDIO}")
        print(f"OK templates:   {templates.TEMPLATES_DIR}")
        print(f"OK styles:      {design_styles.STYLES_DIR}")
        print(f"OK sites:       {len(dna.list_sites())} registered")
        print(f"OK styles:      {len(design_styles.list_styles())} loaded")
        try:
            from lib import cloud_storage

            print(f"OK r2 storage:  {cloud_storage.r2_enabled()}")
        except Exception:
            pass
        return

    try:
        from lib import cloud_storage

        if cloud_storage.r2_enabled():
            cloud_storage.sync_from_r2()
            print("Synced studio data from R2")
    except Exception as exc:
        print(f"R2 sync skipped: {exc}")

    host = os.environ.get("STUDIO_HOST", "127.0.0.1")
    port = int(os.environ.get("STUDIO_PORT", str(args.port)))
    httpd = ThreadingHTTPServer((host, port), StudioHandler)
    public = os.environ.get("STUDIO_PUBLIC_URL", f"http://{host}:{port}").rstrip("/")
    print(f"Design Studio v2 at {public} (listening {host}:{port})")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        httpd.server_close()


if __name__ == "__main__":
    main()
