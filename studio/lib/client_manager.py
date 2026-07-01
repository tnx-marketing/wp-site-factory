"""Multi-client WordPress management for Design Studio."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from lib import dna, deploy, design_styles, site_factory, site_secrets, templates

ROOT = Path(__file__).resolve().parents[2]
STUDIO_REG = ROOT / "studio" / "registry.json"
CURSOR_RULES = ROOT / ".cursor" / "rules"
SHARED_MU_PLUGIN = ROOT / "wordpress" / "fix-rest-auth.php"

REQUIRED_WP_PLUGINS = [
    {"slug": "elementor", "label": "Elementor", "required": True},
    {"slug": "elementor-pro", "label": "Elementor Pro", "required": False},
    {"slug": "seo-by-rank-math", "label": "Rank Math SEO", "required": True},
    {"slug": "emcp-tools", "label": "Elementor MCP Server", "required": True, "alt_slugs": ["elementor-mcp-server"]},
]

DEFAULT_WORDPRESS_STACK = {
    "required_plugins": [p["slug"] for p in REQUIRED_WP_PLUGINS if p["required"]],
    "recommended_plugins": [p["slug"] for p in REQUIRED_WP_PLUGINS if not p["required"]],
    "theme": "hello-elementor",
    "mu_plugin": "fix-rest-auth.php",
}


def _style_assignment(site_id: str) -> str | None:
    try:
        reg = design_styles.load_registry()
        return (reg.get("site_assignments") or {}).get(site_id)
    except Exception:
        return None


def _shot_count(site_id: str) -> int:
    return len([t for t in templates.list_templates() if t.get("site_id") == site_id])


def _has_cursor_rules(site_id: str) -> bool:
    return (CURSOR_RULES / f"{site_id}-content-design.mdc").exists()


def _wordpress_paths(site_id: str) -> dict[str, str]:
    return {
        "plugins": f"sites/{site_id}/wordpress/plugins",
        "mu_plugins": f"sites/{site_id}/wordpress/mu-plugins",
        "shared_mu_plugin": "wordpress/fix-rest-auth.php",
    }


def _auth_source(site_id: str) -> str | None:
    env = site_secrets.read_env()
    key = site_secrets.wp_auth_env_key(site_id)
    if env.get(key, "").strip():
        return "env"
    if site_secrets.is_site_auth_configured(site_id):
        return "cursor_mcp"
    return None


def _auth_configured(site_id: str) -> bool:
    return site_secrets.is_site_auth_configured(site_id)


def health_check(site_id: str) -> dict[str, Any]:
    """Ping WordPress REST, MCP, and mu-plugin namespace for one client."""
    checks: list[dict[str, Any]] = []
    overall = "unknown"

    if not _auth_configured(site_id):
        checks.append({
            "id": "secrets",
            "label": "MCP credentials",
            "ok": False,
            "detail": f"Set {site_secrets.wp_auth_env_key(site_id)} in Site secrets",
        })
        return {"site_id": site_id, "ok": False, "status": "needs_secrets", "checks": checks}

    checks.append({"id": "secrets", "label": "MCP credentials", "ok": True, "detail": "Configured"})

    try:
        d = deploy.SiteDeploy(site_id)
        cfg = dna.load_site_config(site_id)
        ns = cfg.get("mu_plugin_namespace") or "thainexus/v1"

        code, me = d.wp_request("GET", f"{d.base}/wp-json/wp/v2/users/me")
        wp_ok = code == 200 and isinstance(me, dict) and bool(me.get("id"))
        checks.append({
            "id": "wp_rest",
            "label": "WordPress REST auth",
            "ok": bool(wp_ok),
            "detail": f"HTTP {code}" + (f" · {me.get('name')}" if wp_ok and isinstance(me, dict) else ""),
        })

        mcp_ok = False
        mcp_detail = ""
        try:
            session = d.mcp_session()
            mcp_ok = bool(session)
            mcp_detail = "Session established"
        except Exception as exc:
            mcp_detail = str(exc)[:200]
        checks.append({
            "id": "mcp",
            "label": "Elementor MCP",
            "ok": mcp_ok,
            "detail": mcp_detail,
        })

        code_ns, routes = d.wp_request("GET", f"{d.base}/wp-json/")
        ns_ok = code_ns == 200 and isinstance(routes, dict) and ns in (routes.get("namespaces") or [])
        checks.append({
            "id": "mu_plugin",
            "label": f"Mu-plugin REST ({ns})",
            "ok": ns_ok,
            "detail": "Namespace registered" if ns_ok else "Install wordpress/fix-rest-auth.php on this site",
        })

        code_plug, plugins = d.wp_request("GET", f"{d.base}/wp-json/wp/v2/plugins")
        active_slugs: set[str] = set()
        if code_plug == 200 and isinstance(plugins, list):
            for p in plugins:
                if p.get("status") == "active":
                    active_slugs.add(str(p.get("plugin", "").split("/")[0]))

        missing = []
        for p in REQUIRED_WP_PLUGINS:
            if not p["required"]:
                continue
            slugs = [p["slug"], *(p.get("alt_slugs") or [])]
            if not any(s in active_slugs for s in slugs):
                missing.append(p)
        if mcp_ok:
            missing = [p for p in missing if p["slug"] not in ("emcp-tools", "elementor-mcp-server")]
        checks.append({
            "id": "plugins",
            "label": "Required plugins",
            "ok": not missing,
            "detail": "All required active" if not missing else f"Missing: {', '.join(p['slug'] for p in missing)}",
            "active": sorted(active_slugs),
            "missing": [p["slug"] for p in missing],
        })

        ok_count = sum(1 for c in checks if c.get("ok"))
        overall = "healthy" if ok_count == len(checks) else "degraded" if wp_ok or mcp_ok else "offline"
        return {
            "site_id": site_id,
            "ok": ok_count == len(checks),
            "status": overall,
            "checks": checks,
        }
    except Exception as exc:
        checks.append({"id": "error", "label": "Health check", "ok": False, "detail": str(exc)[:300]})
        return {"site_id": site_id, "ok": False, "status": "error", "checks": checks}


def onboarding_status(site_id: str, *, quick: bool = False) -> dict[str, Any]:
    """Compute onboarding progress for UI wizard."""
    try:
        cfg = dna.load_site_config(site_id)
    except FileNotFoundError:
        raise ValueError(f"Unknown site: {site_id}")

    style = _style_assignment(site_id)
    auth = _auth_configured(site_id)
    rules = _has_cursor_rules(site_id)
    wp_dir = ROOT / "sites" / site_id / "wordpress"
    scaffold = wp_dir.exists()

    steps = [
        {"id": "registered", "label": "Registered in factory", "done": True},
        {"id": "secrets", "label": "WordPress MCP credentials", "done": auth, "action": "secrets"},
        {"id": "mcp", "label": "MCP server reachable", "done": False, "action": "health"},
        {"id": "mu_plugin", "label": "Mu-plugin REST active", "done": False, "action": "health"},
        {"id": "style", "label": "Design style assigned", "done": bool(style), "action": "styles"},
        {"id": "rules", "label": "Cursor content rules", "done": rules, "action": "optional"},
        {"id": "wordpress_scaffold", "label": "Plugin workspace scaffolded", "done": scaffold, "action": "scaffold"},
    ]

    if auth and not quick:
        health = health_check(site_id)
        for check in health.get("checks") or []:
            if check["id"] == "mcp":
                steps[2]["done"] = check.get("ok", False)
            if check["id"] == "mu_plugin":
                steps[3]["done"] = check.get("ok", False)

    done = sum(1 for s in steps if s["done"])
    mcp_ok = steps[2]["done"]
    if quick and auth:
        steps[1]["done"] = True
        phase = "active" if style else "onboarding"
    else:
        phase = "active" if auth and mcp_ok and bool(style) else "onboarding" if auth or done > 1 else "new"

    return {
        "site_id": site_id,
        "name": cfg.get("name"),
        "url": cfg.get("url"),
        "phase": phase,
        "progress": {"done": done, "total": len(steps)},
        "steps": steps,
        "style_id": style,
        "shot_count": _shot_count(site_id),
        "auth_source": _auth_source(site_id),
        "secrets_configured": auth,
        "checklist": site_factory.connection_checklist(site_id),
    }


def repair_client(site_id: str) -> dict[str, Any]:
    """Apply missing scaffolds/style for clients registered before latest factory updates."""
    fixes: list[str] = []
    if not _style_assignment(site_id):
        fallback = "bootycenter-premium-flat"
        try:
            design_styles.assign_style_to_site(site_id, fallback)
            fixes.append(f"style:{fallback}")
        except Exception:
            pass
    wp_dir = ROOT / "sites" / site_id / "wordpress"
    if not wp_dir.exists():
        scaffold_wordpress_workspace(site_id)
        fixes.append("wordpress_scaffold")
    if not _has_cursor_rules(site_id):
        scaffold_wordpress_workspace(site_id)
        if "wordpress_scaffold" not in fixes:
            fixes.append("cursor_rules")
    return {"site_id": site_id, "fixes": fixes}


def list_clients() -> list[dict[str, Any]]:
    rows = []
    for site in dna.list_sites():
        sid = site["id"]
        repair_client(sid)
        ob = onboarding_status(sid, quick=True)
        rows.append({
            "id": sid,
            "name": site.get("name") or sid,
            "url": site.get("url"),
            "phase": ob["phase"],
            "progress": ob["progress"],
            "style_id": ob.get("style_id"),
            "shot_count": ob.get("shot_count"),
            "secrets_configured": _auth_configured(sid),
            "auth_source": _auth_source(sid),
            "mcp_server": site.get("mcp_server"),
        })
    return rows


def client_detail(site_id: str) -> dict[str, Any]:
    cfg = dna.load_site_config(site_id)
    wp_cfg = cfg.get("wordpress") or {}
    return {
        "site": cfg,
        "onboarding": onboarding_status(site_id, quick=False),
        "wordpress_paths": _wordpress_paths(site_id),
        "wordpress_stack": {
            **DEFAULT_WORDPRESS_STACK,
            **wp_cfg,
            "required_plugin_defs": REQUIRED_WP_PLUGINS,
        },
        "capabilities": [
            "pages_and_posts",
            "elementor_templates",
            "rank_math_seo",
            "custom_plugins",
            "mu_plugins",
            "redirects",
            "llms_txt",
            "design_shots",
            "cursor_agent",
        ],
    }


def wordpress_stack(site_id: str) -> dict[str, Any]:
    """Live WordPress themes, plugins, and Elementor status."""
    detail = client_detail(site_id)
    if not _auth_configured(site_id):
        return {**detail, "live": None, "error": "Configure MCP credentials first"}

    d = deploy.SiteDeploy(site_id)
    code_t, themes = d.wp_request("GET", f"{d.base}/wp-json/wp/v2/themes")
    code_p, plugins = d.wp_request("GET", f"{d.base}/wp-json/wp/v2/plugins")
    code_pages, pages = d.wp_request("GET", f"{d.base}/wp-json/wp/v2/pages?per_page=5&status=publish,draft")

    active_theme = None
    if code_t == 200 and isinstance(themes, list):
        for t in themes:
            if t.get("status") == "active":
                active_theme = t
                break

    plugin_rows = []
    if code_p == 200 and isinstance(plugins, list):
        for p in plugins:
            slug = str(p.get("plugin", "")).split("/")[0]
            plugin_rows.append({
                "slug": slug,
                "name": p.get("name"),
                "status": p.get("status"),
                "version": p.get("version"),
            })

    local_plugins = list_local_plugins(site_id)

    return {
        **detail,
        "live": {
            "active_theme": active_theme,
            "plugins": plugin_rows,
            "recent_pages": pages if isinstance(pages, list) else [],
            "page_count_hint": len(pages) if isinstance(pages, list) else 0,
        },
        "local_plugins": local_plugins,
    }


def list_local_plugins(site_id: str) -> list[dict[str, Any]]:
    plug_dir = ROOT / "sites" / site_id / "wordpress" / "plugins"
    if not plug_dir.exists():
        return []
    rows = []
    for child in sorted(plug_dir.iterdir()):
        if not child.is_dir():
            continue
        main_php = next(child.glob("*.php"), None)
        rows.append({
            "slug": child.name,
            "path": str(child.relative_to(ROOT)),
            "main_file": str(main_php.relative_to(ROOT)) if main_php else None,
        })
    return rows


def scaffold_wordpress_workspace(site_id: str) -> dict[str, Any]:
    """Create local plugin/mu-plugin workspace and Cursor rule stubs for a client."""
    cfg = dna.load_site_config(site_id)
    name = cfg.get("name") or site_id
    site_dir = ROOT / "sites" / site_id
    wp_root = site_dir / "wordpress"
    plugins_dir = wp_root / "plugins"
    mu_dir = wp_root / "mu-plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    mu_dir.mkdir(parents=True, exist_ok=True)

    readme = wp_root / "README.md"
    if not readme.exists():
        readme.write_text(
            f"# WordPress workspace - {name}\n\n"
            f"- **Custom plugins**: `plugins/{{slug}}/` - build here, deploy via Cursor Agent or SFTP\n"
            f"- **Mu-plugins**: copy from `wordpress/fix-rest-auth.php` (repo root) to the live site\n"
            f"- **MCP**: Elementor MCP at `{cfg.get('url')}/wp-json/mcp/elementor-mcp-server`\n"
            f"- **REST namespace**: `{cfg.get('mu_plugin_namespace') or 'thainexus/v1'}`\n"
        )

    client_plugin = plugins_dir / f"{site_id}-studio"
    client_plugin.mkdir(exist_ok=True)
    main_php = client_plugin / f"{site_id}-studio.php"
    if not main_php.exists():
        ns = re.sub(r"[^a-z0-9]", "", site_id.lower())
        main_php.write_text(
            f"""<?php
/**
 * Plugin Name: {name} Studio Extensions
 * Description: Custom functionality for {name}. Edit in wp-site-factory/sites/{site_id}/wordpress/plugins/{site_id}-studio/
 * Version: 0.1.0
 * Author: Design Studio
 */

if ( ! defined( 'ABSPATH' ) ) {{
\texit;
}}

add_action(
\t'rest_api_init',
\tstatic function () {{
\t\tregister_rest_route(
\t\t\t'{cfg.get("mu_plugin_namespace") or "thainexus/v1"}',
\t\t\t'/studio-health',
\t\t\tarray(
\t\t\t\t'methods'             => 'GET',
\t\t\t\t'permission_callback' => static function () {{
\t\t\t\t\treturn current_user_can( 'edit_posts' );
\t\t\t\t}},
\t\t\t\t'callback'            => static function () {{
\t\t\t\t\treturn array(
\t\t\t\t\t\t'site'    => '{site_id}',
\t\t\t\t\t\t'status'  => 'ok',
\t\t\t\t\t\t'source'  => 'design-studio',
\t\t\t\t\t);
\t\t\t\t}},
\t\t\t)
\t\t);
\t}}
);
"""
        )

    rules_created = []
    design_rule = CURSOR_RULES / f"{site_id}-content-design.mdc"
    if not design_rule.exists():
        design_rule.write_text(
            f"""---
description: {name} content and design standards for Elementor pages
globs: sites/{site_id}/**
alwaysApply: false
---

# {name} - Content and Design

- Lead with the visitor problem, then how {name} solves it.
- One H1 per page; section titles H2; card titles H3.
- Use brand colors and typography from Site DNA in Design Studio.
- Minimum 3 internal links and 1 authority external link on long-form pages.
- Run SEO gate before publish. Focus keyword in title, meta, and first paragraph.
- Never use em dashes; use regular hyphens only.
"""
        )
        rules_created.append(str(design_rule.relative_to(ROOT)))

    seo_rule = CURSOR_RULES / f"{site_id}-crawlability-seo.mdc"
    if not seo_rule.exists():
        seo_rule.write_text(
            f"""---
description: {name} crawlability, Rank Math, and schema
globs: sites/{site_id}/**
alwaysApply: false
---

# {name} - SEO and Crawlability

- Publish pages (not drafts) before linking from navigation.
- Rank Math: focus keyword, title 30-60 chars, meta under 160 chars, index,follow.
- FAQ text must be visible in accordion HTML, not schema-only.
- Assign featured image with descriptive alt text.
- Confirm new URLs appear in sitemap after publish.
"""
        )
        rules_created.append(str(seo_rule.relative_to(ROOT)))

    site_json_path = site_dir / "site.json"
    site_data = json.loads(site_json_path.read_text())
    site_data.setdefault("wordpress", {})
    site_data["wordpress"].update({
        "plugins_dir": f"sites/{site_id}/wordpress/plugins",
        "mu_plugins_dir": f"sites/{site_id}/wordpress/mu-plugins",
        **DEFAULT_WORDPRESS_STACK,
    })
    site_json_path.write_text(json.dumps(site_data, indent=2) + "\n")

    return {
        "site_id": site_id,
        "created": True,
        "paths": _wordpress_paths(site_id),
        "plugin_scaffold": str(main_php.relative_to(ROOT)),
        "cursor_rules": rules_created,
        "onboarding": onboarding_status(site_id),
    }


def scaffold_plugin(site_id: str, slug: str, name: str | None = None) -> dict[str, Any]:
    slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")
    if not slug:
        raise ValueError("plugin slug required")
    plug_dir = ROOT / "sites" / site_id / "wordpress" / "plugins" / slug
    plug_dir.mkdir(parents=True, exist_ok=True)
    label = name or slug.replace("-", " ").title()
    main = plug_dir / f"{slug}.php"
    if main.exists():
        return {"site_id": site_id, "slug": slug, "created": False, "path": str(main.relative_to(ROOT))}

    main.write_text(
        f"""<?php
/**
 * Plugin Name: {label}
 * Description: Custom plugin for {site_id}. Built via Design Studio.
 * Version: 0.1.0
 */

if ( ! defined( 'ABSPATH' ) ) {{
\texit;
}}

// Add hooks, shortcodes, REST routes, or admin pages here.
"""
    )
    return {
        "site_id": site_id,
        "slug": slug,
        "created": True,
        "path": str(main.relative_to(ROOT)),
        "deploy_hint": f"Copy {plug_dir.relative_to(ROOT)}/ to wp-content/plugins/ on the live site, then activate.",
    }
