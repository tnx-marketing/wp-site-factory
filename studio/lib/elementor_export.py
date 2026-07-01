"""Export Elementor page JSON from WordPress via MCP."""

from __future__ import annotations

from typing import Any

from lib.deploy import SiteDeploy


def export_elementor_page(site_id: str, post_id: int) -> list[dict[str, Any]]:
    deployer = SiteDeploy(site_id)
    session = deployer.mcp_session()
    result = deployer.mcp_tool(session, "elementor-mcp-export-page", {"post_id": int(post_id)})
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        if isinstance(result.get("json"), list):
            return result["json"]
        if isinstance(result.get("content"), list):
            return result["content"]
    raise RuntimeError("Unexpected Elementor export response")
