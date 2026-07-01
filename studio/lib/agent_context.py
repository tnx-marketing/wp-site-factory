"""Agent context scopes: system vs site vs subsystem."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lib import dna, design_styles, studio_config
from lib.playbook import SEO_GATE_SUMMARY, SHARED_SKILLS, SITE_RULES, _read, load_playbook

ROOT = Path(__file__).resolve().parents[2]

SYSTEM_SCOPES: dict[str, dict[str, Any]] = {
    "system": {
        "label": "System - whole factory",
        "description": "All sites, shared rules, scripts, studio, hosting. No single-site bias.",
        "focus_paths": ["sites/", "scripts/", "studio/", "cloudflare/", "wordpress/", ".cursor/"],
    },
    "studio": {
        "label": "Design Studio",
        "description": "Shots, styles, Site DNA, deploy workflow, studio server.",
        "focus_paths": ["studio/", "scripts/studio/"],
    },
    "scripts": {
        "label": "Build scripts & Elementor",
        "description": "Hub builds, country guides, Rank Math, elementor_factory.",
        "focus_paths": ["scripts/", "sites/*/exports/", "sites/*/builds/"],
    },
    "hosting": {
        "label": "Hosting & Cloudflare",
        "description": "Cloudflare worker, containers, R2, VPS deploy docs.",
        "focus_paths": ["cloudflare/", "studio/deploy/", ".github/"],
    },
}

SETTING_SOURCES: list[dict[str, str]] = [
    {"id": "all", "label": "All Cursor settings", "hint": "Project rules, MCP, user + plugins"},
    {"id": "project", "label": "Project only", "hint": ".cursor/rules, mcp.json, skills"},
    {"id": "minimal", "label": "Minimal", "hint": "Inline MCP only - no ambient Cursor config"},
]

SETTING_SOURCE_VALUES: dict[str, list[str]] = {
    "all": ["all"],
    "project": ["project", "plugins"],
    "minimal": [],
}


def is_site_scope(scope: str) -> bool:
    return scope not in SYSTEM_SCOPES


def site_id_for_scope(scope: str) -> str | None:
    return scope if is_site_scope(scope) else None


def normalize_scope(scope: str | None, site_id: str | None = None) -> str:
    if scope and (scope in SYSTEM_SCOPES or is_site_scope(scope)):
        return scope
    if site_id:
        return site_id
    return "system"


def list_context_options() -> dict[str, Any]:
    sites = [{"id": s["id"], "label": s.get("name") or s["id"]} for s in dna.list_sites()]
    return {
        "system_scopes": [
            {"id": sid, **{k: v for k, v in meta.items() if k != "focus_paths"}}
            for sid, meta in SYSTEM_SCOPES.items()
        ],
        "sites": sites,
        "setting_sources": SETTING_SOURCES,
        "default_scope": "system",
        "default_setting_sources": "all",
    }


def _registry_summary() -> str:
    reg_path = ROOT / "sites" / "registry.json"
    studio_reg = ROOT / "studio" / "registry.json"
    chunks = []
    if reg_path.exists():
        chunks.append(f"## sites/registry.json\n{reg_path.read_text()[:4000]}")
    if studio_reg.exists():
        chunks.append(f"## studio/registry.json\n{studio_reg.read_text()[:2000]}")
    try:
        styles = design_styles.list_styles()
        assign = design_styles.load_registry().get("site_assignments") or {}
        chunks.append(
            "## Design style assignments\n"
            + json.dumps({"assignments": assign, "styles": [{"id": s["id"], "name": s.get("name")} for s in styles]}, indent=2)
        )
    except Exception:
        pass
    cfg = studio_config.load_studio_config()
    chunks.append(f"## Studio runtime\n{json.dumps(cfg, indent=2)}")
    return "\n".join(chunks)


def _system_playbook() -> str:
    chunks = ["# Factory-wide playbook", SEO_GATE_SUMMARY]
    for rel in SHARED_SKILLS:
        body = _read(rel)
        if body:
            chunks.append(f"\n## {rel}\n{body}")
    for site_id, rules in SITE_RULES.items():
        chunks.append(f"\n## Site rules index ({site_id})")
        for rel in rules:
            preview = _read(rel)[:1200]
            if preview:
                chunks.append(f"### {rel}\n{preview[:1200]}...")
    return "\n".join(chunks)


def _scope_playbook(scope: str) -> str:
    if is_site_scope(scope):
        return load_playbook(scope)
    if scope == "system":
        return _system_playbook() + "\n\n" + _registry_summary()
    if scope == "studio":
        return _system_playbook() + "\n\nFocus: Design Studio subsystem.\n" + _registry_summary()
    if scope == "scripts":
        return (
            _system_playbook()
            + "\n\nFocus: scripts/ build pipelines (build-hub-from-templates.py, set-rankmath-seo.py, elementor_factory.py).\n"
        )
    if scope == "hosting":
        return (
            "# Hosting context\n"
            "Focus: cloudflare/, studio/deploy/, GitHub Actions, R2 persistence, studio.notifao.com.\n"
            + _registry_summary()
        )
    return _system_playbook()


def build_prompt_prefix(scope: str, *, setting_sources: str = "all") -> str:
    scope = normalize_scope(scope)
    meta = SYSTEM_SCOPES.get(scope, {})
    site_part = f"site={scope}" if is_site_scope(scope) else f"scope={scope}"
    label = meta.get("label") or scope
    focus = meta.get("focus_paths") or [f"sites/{scope}/"]
    settings_hint = next((s["hint"] for s in SETTING_SOURCES if s["id"] == setting_sources), setting_sources)

    header = (
        f"[Design Studio · {site_part} · repo=wp-site-factory]\n"
        f"Context: {label}\n"
        f"Cursor setting sources: {settings_hint}\n"
        "You are the same Cursor agent (Auto) that runs in the IDE on this project.\n"
        f"Prefer paths under: {', '.join(focus)}\n"
        "Use MCP tools when touching WordPress/Elementor.\n"
        "Content rules: use regular hyphens only, never en or em dashes. No emojis in page copy - use Font Awesome or custom SVG icons.\n"
        "Studio shots: page body only - never build nav, header, or footer (Elementor site templates).\n"
        "New sites: Clients tab or POST /api/sites/register, then Site secrets panel.\n"
        "WordPress deploy: new pages are always saved as drafts. Updating an existing page can publish live when the owner deploys with publish=true.\n"
        "Client tools: list_clients, register_client, client_health, scaffold_client_wordpress, scaffold_client_plugin.\n"
        "Custom plugins live in sites/{id}/wordpress/plugins/ - deploy to wp-content/plugins/ on live site.\n\n"
    )
    return header + _scope_playbook(scope) + "\n\n---\n\nUser request:\n"


def setting_sources_list(setting_sources: str) -> list[str]:
    return list(SETTING_SOURCE_VALUES.get(setting_sources or "all", ["all"]))
