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

from lib import agent, brand_assets, dna, deploy, design_styles, site_registry, site_secrets, templates  # noqa: E402
from lib.studio_config import load_studio_config, verify_publish_key  # noqa: E402

agent._load_env()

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
                    "features": {"brand_sync": True, "shot_deploy": True, "logo_upload": True, "approval_flow": True},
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

        if path == "/api/agent/config":
            agent._load_env()
            cfg = agent.agent_config()
            self._send_json(
                {
                    **cfg,
                    "has_api_key": bool(__import__("os").environ.get("ANTHROPIC_API_KEY", "").strip()),
                }
            )
            return

        if path == "/api/sites":
            sites = dna.list_sites()
            statuses = {row["site_id"]: row for row in site_secrets.list_all_statuses()}
            for site in sites:
                st = statuses.get(site["id"], {})
                site["secrets_ready"] = st.get("ready", False)
                site["secrets_wired"] = st.get("fully_wired", False)
            self._send_json({"sites": sites})
            return

        if path == "/api/secrets":
            self._send_json({"sites": site_secrets.list_all_statuses()})
            return

        if len(parts) >= 4 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "secrets":
            try:
                self._send_json(site_secrets.secrets_status(parts[2]))
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) >= 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "secrets" and parts[4] == "prompt":
            try:
                self._send_json({"prompt": site_secrets.prompt_for_chat(parts[2])})
            except FileNotFoundError as exc:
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
            self._send_json({"templates": templates.list_templates()})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "templates":
            try:
                meta = templates.load_meta(parts[2])
                meta["comments"] = templates.load_comments(parts[2])
                self._send_json(meta)
            except FileNotFoundError:
                self._send_json({"error": "Template not found"}, 404)
            return

        if path.startswith("/preview/"):
            template_id = path.split("/preview/", 1)[1].strip("/").split("?")[0]
            try:
                self._send_file(templates.preview_path(template_id))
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

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/api/studio/verify-key":
            body = self._read_json_body()
            ok = verify_publish_key(str(body.get("publish_key") or ""))
            self._send_json({"admin": ok})
            return

        if path == "/api/sites/register":
            body = self._read_json_body()
            try:
                result = site_registry.register_site(
                    url=str(body.get("url") or ""),
                    name=str(body.get("name") or ""),
                    site_id=body.get("site_id"),
                    language=str(body.get("language") or "en"),
                    brand_voice=str(body.get("brand_voice") or ""),
                    seo_min_score=int(body.get("seo_min_score") or 80),
                    seo_target_score=int(body.get("seo_target_score") or 95),
                    assign_style=body.get("assign_style"),
                )
                result["secrets_prompt"] = site_secrets.prompt_for_chat(result["site_id"])
                self._send_json(result, 201)
            except (ValueError, FileNotFoundError) as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if path == "/api/secrets":
            body = self._read_json_body()
            site_id = str(body.get("site_id") or "")
            if not site_id:
                self._send_json({"error": "site_id is required"}, 400)
                return
            try:
                values = {}
                for field in site_secrets.SECRET_FIELDS:
                    key = field["key"]
                    if key in body and body[key]:
                        values[key] = str(body[key])
                if body.get("values") and isinstance(body["values"], dict):
                    values.update({k: str(v) for k, v in body["values"].items() if v})
                apply = bool(body.get("apply", True))
                result = site_secrets.save_secrets(site_id, values, apply=apply)
                self._send_json(result)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        parts = path.strip("/").split("/")
        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "secrets" and parts[4] == "apply":
            site_id = parts[2]
            try:
                result = site_secrets.apply_secrets(site_id)
                self._send_json(result)
            except (FileNotFoundError, ValueError) as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "sites" and parts[3] == "secrets" and parts[4] == "test":
            site_id = parts[2]
            try:
                self._send_json(site_secrets.test_connection(site_id))
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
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
                self._send_json({"manifest": manifest, "dna": dna.load_site_dna(site_id)})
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

        parts = path.strip("/").split("/")
        if len(parts) == 5 and parts[0] == "api" and parts[1] == "templates" and parts[4] == "submit-review":
            template_id = parts[2]
            body = self._read_json_body()
            try:
                meta = deploy.submit_for_review(
                    template_id,
                    deploy=body.get("deploy"),
                    submitted_by=str(body.get("submitted_by") or ""),
                    note=str(body.get("note") or ""),
                )
                self._send_json(meta)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            return

        if len(parts) == 5 and parts[0] == "api" and parts[1] == "templates" and parts[4] == "deploy":
            template_id = parts[2]
            body = self._read_json_body()
            cfg = load_studio_config()
            publish_key = str(body.get("publish_key") or "")
            if cfg["publish_locked"] and not verify_publish_key(publish_key):
                self._send_json({"error": "Invalid publish key. Only the site owner can publish live."}, 403)
                return
            try:
                if body.get("deploy"):
                    meta = templates.load_meta(template_id)
                    meta["deploy"] = {**(meta.get("deploy") or {}), **body["deploy"]}
                    templates.save_meta(template_id, meta)
                result = deploy.deploy_shot(
                    template_id,
                    post_id=body.get("post_id"),
                    publish=bool(body.get("publish", True)),
                    require_approved=bool(cfg["require_approval"]),
                    published_by=str(body.get("published_by") or "Admin"),
                )
                self._send_json(result)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)
            return

        self.send_error(404)

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        body = self._read_json_body()
        parts = path.strip("/").split("/")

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
