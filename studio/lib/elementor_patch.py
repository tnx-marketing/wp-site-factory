"""Apply Claude widget patches to Elementor export JSON and preview HTML."""

from __future__ import annotations

import re
from typing import Any


def _walk_by_id(nodes: list[Any], out: dict[str, dict[str, Any]]) -> None:
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        wid = str(node.get("id") or "")
        if wid:
            out[wid] = node
        children = node.get("elements") or []
        if isinstance(children, list):
            _walk_by_id(children, out)


def apply_widget_updates_to_export(
    export: list[dict[str, Any]],
    updates: list[dict[str, Any]],
) -> int:
    by_id: dict[str, dict[str, Any]] = {}
    _walk_by_id(export, by_id)
    applied = 0
    for upd in updates:
        wid = str(upd.get("id") or upd.get("widget_id") or "")
        settings = upd.get("settings") or {}
        if not wid or not isinstance(settings, dict) or wid not in by_id:
            continue
        node_settings = by_id[wid].setdefault("settings", {})
        changed = False
        for key, val in settings.items():
            if isinstance(val, str) and val.strip() and node_settings.get(key) != val:
                node_settings[key] = val
                changed = True
        if changed:
            applied += 1
    return applied


def _patch_heading_inner(old_inner: str, new_text: str) -> str:
    if not new_text.strip():
        return old_inner
    link = re.search(r'(<a\b[^>]*href=["\'][^"\']+["\'][^>]*>)(.*?)(</a>)', old_inner, re.I | re.DOTALL)
    if link:
        return f"{link.group(1)}{new_text.strip()}{link.group(3)}"
    return new_text.strip()


def _widget_open_end(html: str, wid: str) -> tuple[int, int] | None:
    """Return span covering one Elementor widget div (handles minified HTML)."""
    open_m = re.search(rf'<div\b[^>]*\bdata-id="{re.escape(wid)}"[^>]*>', html, re.I)
    if not open_m:
        return None
    start = open_m.start()
    pos = open_m.end()
    depth = 1
    while pos < len(html) and depth > 0:
        next_open = html.find("<div", pos)
        next_close = html.find("</div>", pos)
        if next_close < 0:
            break
        if next_open >= 0 and next_open < next_close:
            depth += 1
            pos = next_open + 4
            continue
        depth -= 1
        pos = next_close + len("</div>")
    return start, pos


def _patch_widget_block(html: str, wid: str, settings: dict[str, Any]) -> tuple[str, bool]:
    span = _widget_open_end(html, wid)
    if not span:
        return html, False
    start, end = span
    block = html[start:end]
    changed = False
    new_block = block

    if settings.get("title"):
        m = re.search(
            r'(<h[1-6][^>]*class="[^"]*elementor-heading-title[^"]*"[^>]*>)(.*?)(</h[1-6]>)',
            new_block,
            re.I | re.DOTALL,
        )
        if m:
            inner = _patch_heading_inner(m.group(2), str(settings["title"]))
            new_block = new_block[: m.start(2)] + inner + new_block[m.end(2) :]
            changed = True

    for field in ("editor", "text", "description"):
        val = settings.get(field)
        if not isinstance(val, str) or not val.strip():
            continue
        # Studio extract: content often sits directly inside the widget div.
        m = re.search(rf'(<div\b[^>]*\bdata-id="{re.escape(wid)}"[^>]*>\s*)(.*?)(\s*</div>\s*$)', new_block, re.S | re.I)
        if m and "text-editor" in block.lower():
            new_block = new_block[: m.start(2)] + val.strip() + new_block[m.end(2) :]
            changed = True
            break
        m2 = re.search(
            r'(<div[^>]*class="[^"]*elementor-widget-text-editor[^"]*"[^>]*>\s*<div[^>]*class="[^"]*elementor-widget-container[^"]*"[^>]*>)(.*?)(</div>\s*</div>)',
            new_block,
            re.I | re.DOTALL,
        )
        if m2:
            new_block = new_block[: m2.start(2)] + val.strip() + new_block[m2.end(2) :]
            changed = True
            break

    if settings.get("button_text"):
        m = re.search(
            r'(<(?:a|span)[^>]*class="[^"]*elementor-button-text[^"]*"[^>]*>)(.*?)(</(?:a|span)>)',
            new_block,
            re.I | re.DOTALL,
        )
        if m:
            new_block = new_block[: m.start(2)] + str(settings["button_text"]).strip() + new_block[m.end(2) :]
            changed = True

    if not changed:
        return html, False
    return html[:start] + new_block + html[end:], True


def apply_widget_updates_to_html(html: str, updates: list[dict[str, Any]]) -> tuple[str, int]:
    applied = 0
    for upd in updates:
        wid = str(upd.get("id") or upd.get("widget_id") or "")
        settings = upd.get("settings") or {}
        if not wid or not isinstance(settings, dict):
            continue
        html, ok = _patch_widget_block(html, wid, settings)
        if ok:
            applied += 1
    return html, applied


def sync_html_from_elementor_export(html: str, export: list[dict[str, Any]]) -> tuple[str, int]:
    """Push elementor-export copy into preview HTML when widget ids match."""
    by_id: dict[str, dict[str, Any]] = {}
    _walk_by_id(export, by_id)
    applied = 0
    for wid, node in by_id.items():
        settings = node.get("settings") or {}
        if not isinstance(settings, dict):
            continue
        patch: dict[str, str] = {}
        for key in ("title", "editor", "text", "description", "button_text"):
            val = settings.get(key)
            if isinstance(val, str) and val.strip():
                patch[key] = val
        if not patch:
            continue
        html, ok = _patch_widget_block(html, wid, patch)
        if ok:
            applied += 1
    return html, applied
