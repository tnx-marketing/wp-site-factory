"""Choose how studio should preview a shot (live Elementor site vs static extract)."""

from __future__ import annotations

from typing import Any


def preview_info(meta: dict[str, Any]) -> dict[str, Any]:
    deploy = meta.get("deploy") or {}
    template_id = str(meta.get("id") or "")
    live_url = str(deploy.get("live_url") or "")
    is_import = deploy.get("source") == "wordpress_import" or bool(deploy.get("post_id"))
    dirty = bool(deploy.get("preview_dirty"))
    studio_source = (
        deploy.get("preview_mode") == "studio"
        or deploy.get("redesigned_from_elementor")
        or meta.get("agent_engine") == "opus"
    )
    if is_import and live_url and not dirty and not studio_source:
        return {
            "mode": "live",
            "url": live_url,
            "label": "Live Elementor page",
            "static_url": f"/preview/{template_id}" if template_id else "",
        }
    return {
        "mode": "static",
        "url": f"/preview/{template_id}" if template_id else "",
        "label": "Studio design preview",
        "live_url": live_url,
    }
