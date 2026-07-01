"""WordPress page lookup and search for Design Studio."""

from __future__ import annotations

import html
import urllib.parse
from typing import Any
from urllib.parse import urlparse

from lib.deploy import SiteDeploy


def page_title(page: dict[str, Any]) -> str:
    title = page.get("title")
    if isinstance(title, dict):
        return html.unescape(str(title.get("rendered") or ""))
    return html.unescape(str(title or ""))


def _normalize_page(page: dict[str, Any]) -> dict[str, Any]:
    return {
        "post_id": int(page["id"]),
        "title": page_title(page),
        "slug": str(page.get("slug") or ""),
        "link": str(page.get("link") or ""),
        "status": str(page.get("status") or ""),
        "modified": str(page.get("modified") or ""),
    }


def _slug_from_url(url: str) -> str:
    path = urlparse(url).path.strip("/")
    if not path:
        raise ValueError("URL has no path to resolve as a WordPress page slug")
    parts = [p for p in path.split("/") if p and p not in ("en", "th")]
    return parts[-1] if parts else path.split("/")[-1]


def search_pages(site_id: str, query: str = "", *, limit: int = 25) -> list[dict[str, Any]]:
    """Search WordPress pages by title (REST `search` param). Empty query returns recent pages."""
    deployer = SiteDeploy(site_id)
    limit = max(1, min(int(limit), 50))
    params = {
        "per_page": str(limit),
        "status": "publish,draft,private",
        "orderby": "title",
        "order": "asc",
        "context": "edit",
    }
    q = (query or "").strip()
    if q:
        params["search"] = q
    qs = urllib.parse.urlencode(params)
    code, result = deployer.wp_request("GET", f"{deployer.base}/wp-json/wp/v2/pages?{qs}")
    if code != 200 or not isinstance(result, list):
        return []
    rows = [_normalize_page(p) for p in result]
    if q:
        q_lower = q.lower()
        rows.sort(
            key=lambda r: (
                0 if q_lower in r["title"].lower() else 1,
                r["title"].lower(),
            )
        )
    return rows


def resolve_wordpress_page(
    site_id: str,
    *,
    post_id: int | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    deployer = SiteDeploy(site_id)
    if post_id:
        code, page = deployer.wp_request(
            "GET",
            f"{deployer.base}/wp-json/wp/v2/pages/{int(post_id)}?context=edit",
        )
        if code != 200 or not isinstance(page, dict):
            raise ValueError(f"WordPress page {post_id} not found ({code})")
        return _normalize_page(page)

    if not url:
        raise ValueError("Provide post_id or url")

    slug = _slug_from_url(url)
    code, pages = deployer.wp_request(
        "GET",
        f"{deployer.base}/wp-json/wp/v2/pages?slug={urllib.parse.quote(slug)}&context=edit&per_page=1",
    )
    if code != 200 or not isinstance(pages, list) or not pages:
        raise ValueError(f"No WordPress page found for slug '{slug}'")
    return _normalize_page(pages[0])
