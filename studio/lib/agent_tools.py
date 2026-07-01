"""Full Cursor-parity tool registry and executor for Design Studio Agent."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from lib import agent, brand_assets, deploy, design_styles, dna, repo_fs, shell_runner, templates
from lib import audit, client_manager, site_factory
from lib.studio_config import verify_publish_key

ROOT = Path(__file__).resolve().parents[2]

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "read_file",
        "description": "Read a text file. Path relative to repo root. Use offset/limit for large files.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "offset": {"type": "integer", "default": 1},
                "limit": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write or overwrite a full text file. Prefer edit_file for small changes.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    {
        "name": "edit_file",
        "description": "Search-and-replace edit (like Cursor StrReplace). old_string must match exactly.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_string": {"type": "string"},
                "new_string": {"type": "string"},
                "replace_all": {"type": "boolean", "default": False},
            },
            "required": ["path", "old_string", "new_string"],
        },
    },
    {
        "name": "delete_file",
        "description": "Delete a file in the repo.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "list_directory",
        "description": "List files and folders.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "default": "."}, "depth": {"type": "integer", "default": 2}},
        },
    },
    {
        "name": "glob_files",
        "description": "Find files by glob pattern (e.g. **/*.py, studio/**/*.json).",
        "input_schema": {
            "type": "object",
            "properties": {"pattern": {"type": "string"}, "path": {"type": "string", "default": "."}},
            "required": ["pattern"],
        },
    },
    {
        "name": "search_files",
        "description": "Regex search in file contents (like ripgrep).",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "path": {"type": "string", "default": "."},
                "glob": {"type": "string"},
            },
            "required": ["pattern"],
        },
    },
    {
        "name": "run_terminal",
        "description": "Run a shell command in the repo (git status, npm, curl, python, etc.). Destructive git commands blocked.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "cwd": {"type": "string", "description": "Relative working directory"},
                "timeout": {"type": "integer", "default": 180},
            },
            "required": ["command"],
        },
    },
    {
        "name": "run_python_script",
        "description": "Run a Python script under scripts/ or studio/ with optional args.",
        "input_schema": {
            "type": "object",
            "properties": {
                "script": {"type": "string", "description": "e.g. scripts/set-rankmath-seo.py"},
                "args": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["script"],
        },
    },
    {
        "name": "fetch_url",
        "description": "Fetch a public URL and return text content (docs, sitemap, reference pages).",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
    {
        "name": "elementor_mcp",
        "description": "Call Elementor MCP on live WordPress (export page, import template, delete content, etc.).",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {
                    "type": "string",
                    "description": "Site id from sites/registry.json (e.g. thainexus, bootycenter)",
                },
                "tool_name": {
                    "type": "string",
                    "description": "e.g. elementor-mcp-export-page, elementor-mcp-import-template, elementor-mcp-delete-page-content",
                },
                "arguments": {"type": "object"},
            },
            "required": ["site_id", "tool_name", "arguments"],
        },
    },
    {
        "name": "wordpress_request",
        "description": "Authenticated WordPress REST request for a site.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "method": {"type": "string", "enum": ["GET", "POST", "PATCH", "DELETE"]},
                "path": {"type": "string", "description": "REST path e.g. /wp-json/wp/v2/pages/123"},
                "body": {"type": "object"},
            },
            "required": ["site_id", "method", "path"],
        },
    },
    {
        "name": "studio_list_templates",
        "description": "List design shots in the gallery.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}, "query": {"type": "string"}},
        },
    },
    {
        "name": "studio_get_template",
        "description": "Get full shot metadata, deploy settings, comments, revisions index.",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}},
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_save_shot_html",
        "description": "Save preview.html directly (creates revision snapshot).",
        "input_schema": {
            "type": "object",
            "properties": {
                "template_id": {"type": "string"},
                "html": {"type": "string"},
                "note": {"type": "string"},
            },
            "required": ["template_id", "html"],
        },
    },
    {
        "name": "studio_create_shot",
        "description": "AI-generate a new HTML page shot from a brief.",
        "input_schema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "site_id": {"type": "string"},
                "title": {"type": "string"},
                "style_id": {"type": "string"},
            },
            "required": ["prompt", "site_id"],
        },
    },
    {
        "name": "studio_edit_shot",
        "description": (
            "Redesign a shot with the same Claude Opus full HTML engine as studio_create_page. "
            "Default for any prompt. For text-only SEO on imported Elementor, say 'without changing sections' or 'meta only'. "
            "Say 'full rebuild from widgets' for widget-library compose only."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}, "prompt": {"type": "string"}},
            "required": ["template_id", "prompt"],
        },
    },
    {
        "name": "studio_edit_style",
        "description": "AI-edit design style tokens/widgets.",
        "input_schema": {
            "type": "object",
            "properties": {"style_id": {"type": "string"}, "prompt": {"type": "string"}},
            "required": ["style_id", "prompt"],
        },
    },
    {
        "name": "studio_edit_dna",
        "description": "AI-edit site DNA.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}, "prompt": {"type": "string"}},
            "required": ["site_id", "prompt"],
        },
    },
    {
        "name": "studio_seo_gate",
        "description": "Run SEO publish gate on a shot.",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}},
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_read_elementor",
        "description": "Read widget copy/structure from stored elementor-export.json for an imported shot.",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}},
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_elementor_preview",
        "description": "Convert shot HTML to approximate Elementor JSON.",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}},
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_save_deploy",
        "description": "Save deploy workflow fields (slug, SEO, post ID, page mode).",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}, "deploy": {"type": "object"}},
            "required": ["template_id", "deploy"],
        },
    },
    {
        "name": "studio_submit_review",
        "description": "Submit shot for owner approval (SEO gate must pass).",
        "input_schema": {
            "type": "object",
            "properties": {
                "template_id": {"type": "string"},
                "deploy": {"type": "object"},
                "note": {"type": "string"},
                "submitted_by": {"type": "string"},
            },
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_reject_review",
        "description": "Owner rejects a shot back to draft with reason.",
        "input_schema": {
            "type": "object",
            "properties": {
                "template_id": {"type": "string"},
                "reason": {"type": "string"},
                "rejected_by": {"type": "string"},
            },
            "required": ["template_id", "reason"],
        },
    },
    {
        "name": "studio_deploy_shot",
        "description": "Deploy approved shot to WordPress (Elementor import + Rank Math). New pages stay draft; set publish=true to update an existing live page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "template_id": {"type": "string"},
                "post_id": {"type": "integer"},
                "publish": {"type": "boolean", "default": False},
                "publish_key": {"type": "string"},
                "force_publish": {"type": "boolean", "default": False},
                "skip_seo_gate": {"type": "boolean", "default": False},
            },
            "required": ["template_id"],
        },
    },
    {
        "name": "studio_rankmath_optimize",
        "description": "Run Rank Math optimize on a live WordPress post.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "post_id": {"type": "integer"},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "focus_keyword": {"type": "string"},
                "canonical_path": {"type": "string"},
            },
            "required": ["site_id", "post_id"],
        },
    },
    {
        "name": "studio_brand_sync",
        "description": "Sync logo assets from WordPress media into site DNA.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}},
            "required": ["site_id"],
        },
    },
    {
        "name": "studio_restore_revision",
        "description": "Restore a shot preview from revision history.",
        "input_schema": {
            "type": "object",
            "properties": {"template_id": {"type": "string"}, "revision_id": {"type": "string"}},
            "required": ["template_id", "revision_id"],
        },
    },
    {
        "name": "list_clients",
        "description": "List all WordPress clients in the factory with onboarding status.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "client_health",
        "description": "Run MCP + WordPress health checks for one client site.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}},
            "required": ["site_id"],
        },
    },
    {
        "name": "register_client",
        "description": "Register a new WordPress client (scaffold site folder, registry, MCP, plugin workspace).",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "name": {"type": "string"},
                "site_id": {"type": "string"},
                "template_site_id": {"type": "string"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "scaffold_client_wordpress",
        "description": "Scaffold local plugin workspace and Cursor rules for a client.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}},
            "required": ["site_id"],
        },
    },
    {
        "name": "scaffold_client_plugin",
        "description": "Create a new custom WordPress plugin stub under sites/{id}/wordpress/plugins/.",
        "input_schema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "slug": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["site_id", "slug"],
        },
    },
    {
        "name": "client_wordpress_stack",
        "description": "Get live themes, plugins, and local plugin workspace for a client.",
        "input_schema": {
            "type": "object",
            "properties": {"site_id": {"type": "string"}},
            "required": ["site_id"],
        },
    },
]


def get_tool_definitions() -> list[dict[str, Any]]:
    """Tool list with dynamic site ids where relevant."""
    import copy

    site_ids = [s["id"] for s in dna.list_sites()]
    tools = copy.deepcopy(TOOL_DEFINITIONS)
    for tool in tools:
        props = tool.get("input_schema", {}).get("properties") or {}
        sid = props.get("site_id")
        if isinstance(sid, dict) and site_ids:
            sid.setdefault("description", f"Site id. Registered: {', '.join(site_ids)}")
    return tools


def _json(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


def _fetch_url(url: str) -> dict[str, Any]:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("URL must start with http:// or https://")
    req = urllib.request.Request(url, headers={"User-Agent": "DesignStudioAgent/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read(500_000)
            ctype = resp.headers.get("Content-Type", "")
            text = raw.decode("utf-8", errors="replace")
            return {"url": url, "status": resp.status, "content_type": ctype, "content": text[:120000]}
    except urllib.error.HTTPError as exc:
        body = exc.read(50_000).decode("utf-8", errors="replace")
        return {"url": url, "status": exc.code, "error": body[:8000]}


def _wp_request(site_id: str, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    from site_config import base_url  # noqa: E402

    deployer = deploy.SiteDeploy(site_id)
    url = base_url(site_id).rstrip("/") + path if path.startswith("/") else path
    code, result = deployer.wp_request(method, url, body)
    return {"status": code, "result": result}


def _mcp_call(site_id: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    deployer = deploy.SiteDeploy(site_id)
    session = deployer.mcp_session()
    return deployer.mcp_tool(session, tool_name, arguments)


def _git_snapshot() -> dict[str, Any]:
    try:
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        status = subprocess.run(
            ["git", "status", "--short"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        return {
            "branch": branch.stdout.strip(),
            "status_short": status.stdout.strip()[:4000],
        }
    except OSError as exc:
        return {"error": str(exc)}


def project_context(site_id: str) -> str:
    git = _git_snapshot()
    shots = templates.list_templates()
    site_shots = [t for t in shots if t.get("site_id") == site_id][:12]
    styles = design_styles.list_styles()
    return _json(
        {
            "git": git,
            "site_id": site_id,
            "shots_count": len(shots),
            "site_shots": [
                {"id": t.get("id"), "title": t.get("title"), "status": t.get("status")} for t in site_shots
            ],
            "styles": [{"id": s.get("id"), "name": s.get("name")} for s in styles],
            "sites": [{"id": s.get("id"), "name": s.get("name")} for s in dna.list_sites()],
        }
    )


def execute_tool(name: str, tool_input: dict[str, Any]) -> tuple[str, list[str], bool]:
    """Returns (result_text, files_changed, is_error)."""
    changed: list[str] = []
    try:
        if name == "read_file":
            return _json(repo_fs.read_file(
                str(tool_input.get("path") or ""),
                offset=int(tool_input.get("offset") or 1),
                limit=int(tool_input["limit"]) if tool_input.get("limit") is not None else None,
            )), changed, False

        if name == "write_file":
            out = repo_fs.write_file(str(tool_input.get("path") or ""), str(tool_input.get("content") or ""))
            changed.append(out["path"])
            return _json(out), changed, False

        if name == "edit_file":
            out = repo_fs.edit_file(
                str(tool_input.get("path") or ""),
                str(tool_input.get("old_string") or ""),
                str(tool_input.get("new_string") or ""),
                replace_all=bool(tool_input.get("replace_all")),
            )
            changed.append(out["path"])
            return _json(out), changed, False

        if name == "delete_file":
            out = repo_fs.delete_file(str(tool_input.get("path") or ""))
            changed.append(out["deleted"])
            return _json(out), changed, False

        if name == "list_directory":
            return _json(repo_fs.list_directory(str(tool_input.get("path") or "."), depth=int(tool_input.get("depth") or 2))), changed, False

        if name == "glob_files":
            return _json(repo_fs.glob_files(str(tool_input.get("pattern") or ""), path=str(tool_input.get("path") or "."))), changed, False

        if name == "search_files":
            return _json(repo_fs.search_files(
                str(tool_input.get("pattern") or ""),
                path=str(tool_input.get("path") or "."),
                glob=tool_input.get("glob"),
            )), changed, False

        if name == "run_terminal":
            return _json(shell_runner.run_terminal(
                str(tool_input.get("command") or ""),
                cwd=tool_input.get("cwd"),
                timeout=int(tool_input.get("timeout") or 180),
            )), changed, False

        if name == "run_python_script":
            return _json(shell_runner.run_python_script(
                str(tool_input.get("script") or ""),
                tool_input.get("args") if isinstance(tool_input.get("args"), list) else None,
            )), changed, False

        if name == "fetch_url":
            return _json(_fetch_url(str(tool_input.get("url") or ""))), changed, False

        if name == "elementor_mcp":
            out = _mcp_call(
                str(tool_input.get("site_id") or "thainexus"),
                str(tool_input.get("tool_name") or ""),
                tool_input.get("arguments") if isinstance(tool_input.get("arguments"), dict) else {},
            )
            return _json(out), changed, False

        if name == "wordpress_request":
            out = _wp_request(
                str(tool_input.get("site_id") or ""),
                str(tool_input.get("method") or "GET"),
                str(tool_input.get("path") or ""),
                tool_input.get("body") if isinstance(tool_input.get("body"), dict) else None,
            )
            return _json(out), changed, False

        if name == "studio_list_templates":
            rows = templates.list_templates()
            site_filter = tool_input.get("site_id")
            q = (tool_input.get("query") or "").lower()
            if site_filter:
                rows = [t for t in rows if t.get("site_id") == site_filter]
            if q:
                rows = [t for t in rows if q in (t.get("title") or "").lower() or q in (t.get("id") or "")]
            return _json({"templates": rows[:80], "count": len(rows)}), changed, False

        if name == "studio_get_template":
            tid = str(tool_input.get("template_id") or "")
            meta = templates.load_meta(tid)
            return _json({
                **meta,
                "comments": templates.load_comments(tid),
                "revisions": templates.list_revisions(tid),
                "audit": audit.load_audit(tid),
                "preview_lines": len(templates.load_preview_html(tid).splitlines()),
            }), changed, False

        if name == "studio_save_shot_html":
            tid = str(tool_input.get("template_id") or "")
            html = str(tool_input.get("html") or "")
            note = str(tool_input.get("note") or "Agent save")
            templates.save_revision(tid, templates.load_preview_html(tid), note=note, actor="Studio Agent")
            templates.save_preview_html(tid, html, snapshot_revision=False)
            changed.append(f"studio/templates/{tid}/preview.html")
            return _json({"template_id": tid, "saved": True, "lines": len(html.splitlines())}), changed, False

        if name == "studio_create_shot":
            result = agent.create_from_prompt(
                prompt=str(tool_input.get("prompt") or ""),
                site_id=str(tool_input.get("site_id") or "thainexus"),
                style_id=tool_input.get("style_id"),
                title=tool_input.get("title"),
            )
            tid = result.get("template_id")
            if tid:
                changed.extend([f"studio/templates/{tid}/preview.html", f"studio/templates/{tid}/meta.json"])
            return _json(result), changed, False

        if name == "studio_edit_shot":
            tid = str(tool_input.get("template_id") or "")
            result = agent.edit_shot_from_prompt(template_id=tid, prompt=str(tool_input.get("prompt") or ""))
            changed.append(f"studio/templates/{tid}/preview.html")
            changed.append(f"studio/templates/{tid}/meta.json")
            export_rel = (result.get("template") or {}).get("deploy", {}).get("elementor_export")
            if export_rel:
                changed.append(str(export_rel))
            return _json(result), changed, False

        if name == "studio_edit_style":
            sid = str(tool_input.get("style_id") or "")
            result = agent.edit_style_from_prompt(style_id=sid, prompt=str(tool_input.get("prompt") or ""))
            changed.append(f"studio/design-styles/{sid}/style.json")
            return _json(result), changed, False

        if name == "studio_edit_dna":
            sid = str(tool_input.get("site_id") or "")
            result = agent.edit_dna_from_prompt(site_id=sid, prompt=str(tool_input.get("prompt") or ""))
            changed.append(f"studio/site-dna/{sid}.json")
            return _json(result), changed, False

        if name == "studio_seo_gate":
            tid = str(tool_input.get("template_id") or "")
            return _json(deploy.run_template_seo_gate(tid)), changed, False

        if name == "studio_read_elementor":
            tid = str(tool_input.get("template_id") or "")
            from lib.elementor_read import elementor_outline

            return _json(elementor_outline(tid)), changed, False

        if name == "studio_elementor_preview":
            tid = str(tool_input.get("template_id") or "")
            out = deploy.preview_elementor(tid)
            out["json"] = out.get("json", [])[:20]
            out["json_truncated"] = True
            return _json(out), changed, False

        if name == "studio_save_deploy":
            tid = str(tool_input.get("template_id") or "")
            deploy_meta = tool_input.get("deploy") if isinstance(tool_input.get("deploy"), dict) else {}
            result = deploy.save_deploy_settings(tid, deploy_meta)
            changed.append(f"studio/templates/{tid}/meta.json")
            return _json(result), changed, False

        if name == "studio_submit_review":
            tid = str(tool_input.get("template_id") or "")
            gate = deploy.run_template_seo_gate(tid)
            if not gate.get("passed"):
                return _json({"error": "SEO gate must pass", "seo_gate": gate}), changed, True
            result = deploy.submit_for_review(
                tid,
                deploy=tool_input.get("deploy") if isinstance(tool_input.get("deploy"), dict) else None,
                submitted_by=str(tool_input.get("submitted_by") or "Studio Agent"),
                note=str(tool_input.get("note") or ""),
            )
            changed.append(f"studio/templates/{tid}/meta.json")
            return _json({**result, "seo_gate": gate}), changed, False

        if name == "studio_reject_review":
            tid = str(tool_input.get("template_id") or "")
            result = deploy.reject_review(
                tid,
                rejected_by=str(tool_input.get("rejected_by") or "Owner"),
                reason=str(tool_input.get("reason") or ""),
            )
            changed.append(f"studio/templates/{tid}/meta.json")
            return _json(result), changed, False

        if name == "studio_deploy_shot":
            tid = str(tool_input.get("template_id") or "")
            force = bool(tool_input.get("force_publish"))
            publish_key = str(tool_input.get("publish_key") or os.environ.get("STUDIO_PUBLISH_KEY") or "")
            if not force and not verify_publish_key(publish_key):
                return _json({"error": "Invalid or missing publish_key. Set STUDIO_PUBLISH_KEY in .env or pass publish_key."}), changed, True
            owner_verified = verify_publish_key(publish_key)
            result = deploy.deploy_shot(
                tid,
                post_id=tool_input.get("post_id"),
                publish=bool(tool_input.get("publish", False)),
                require_approved=not (force or owner_verified),
                published_by="Studio Agent",
                skip_seo_gate=bool(tool_input.get("skip_seo_gate")),
            )
            changed.append(f"studio/templates/{tid}/meta.json")
            return _json(result), changed, False

        if name == "studio_rankmath_optimize":
            site_id = str(tool_input.get("site_id") or "")
            post_id = int(tool_input.get("post_id") or 0)
            payload = {
                k: tool_input[k]
                for k in ("title", "description", "focus_keyword", "canonical_path")
                if tool_input.get(k)
            }
            deployer = deploy.SiteDeploy(site_id)
            result = deployer.apply_seo(post_id, payload)
            return _json(result), changed, False

        if name == "studio_brand_sync":
            site_id = str(tool_input.get("site_id") or "")
            cfg = dna.load_site_config(site_id)
            result = brand_assets.sync_site_brand_assets(
                site_id,
                site_name=cfg.get("name"),
                site_url=cfg.get("url"),
            )
            summary = brand_assets.sync_summary(result)
            return _json({"summary": summary, "variant_count": summary.get("variant_count", 0)}), changed, False

        if name == "studio_restore_revision":
            tid = str(tool_input.get("template_id") or "")
            rid = str(tool_input.get("revision_id") or "")
            result = templates.restore_revision(tid, rid)
            changed.append(f"studio/templates/{tid}/preview.html")
            return _json(result), changed, False

        if name == "list_clients":
            return _json({"clients": client_manager.list_clients()}), changed, False

        if name == "client_health":
            return _json(client_manager.health_check(str(tool_input.get("site_id") or ""))), changed, False

        if name == "register_client":
            result = site_factory.register_site(
                site_id=tool_input.get("site_id"),
                name=tool_input.get("name"),
                url=str(tool_input.get("url") or ""),
                template_site_id=str(tool_input.get("template_site_id") or "bootycenter"),
            )
            if result.get("created"):
                wp = client_manager.scaffold_wordpress_workspace(result["site_id"])
                result["wordpress_scaffold"] = wp
                changed.extend(wp.get("cursor_rules") or [])
            changed.extend(result.get("files_created") or [])
            return _json(result), changed, False

        if name == "scaffold_client_wordpress":
            sid = str(tool_input.get("site_id") or "")
            result = client_manager.scaffold_wordpress_workspace(sid)
            changed.extend(result.get("cursor_rules") or [result.get("plugin_scaffold", "")])
            return _json(result), changed, False

        if name == "scaffold_client_plugin":
            result = client_manager.scaffold_plugin(
                str(tool_input.get("site_id") or ""),
                str(tool_input.get("slug") or ""),
                tool_input.get("name"),
            )
            if result.get("created"):
                changed.append(result.get("path", ""))
            return _json(result), changed, False

        if name == "client_wordpress_stack":
            return _json(client_manager.wordpress_stack(str(tool_input.get("site_id") or ""))), changed, False

        return f"Unknown tool: {name}", changed, True
    except Exception as exc:
        return f"Error: {exc}", changed, True
