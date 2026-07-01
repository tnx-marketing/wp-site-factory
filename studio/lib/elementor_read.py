"""Read structure and copy from stored Elementor export JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

_TEXT_SETTING_KEYS = (
    "title",
    "editor",
    "text",
    "description",
    "button_text",
    "caption",
    "alt",
    "html",
    "before_text",
    "after_text",
    "prefix",
    "suffix",
)


def _first_heading(settings: dict[str, Any], nodes: list[Any]) -> str:
    for key in _TEXT_SETTING_KEYS:
        val = settings.get(key)
        if isinstance(val, str) and val.strip():
            clean = re.sub(r"<[^>]+>", " ", val).strip()
            if clean:
                return clean[:120]
    for child in nodes or []:
        if not isinstance(child, dict):
            continue
        child_settings = child.get("settings") or {}
        found = _first_heading(child_settings, child.get("elements") or [])
        if found:
            return found
    return ""


def _section_summaries(nodes: list[Any]) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    for idx, node in enumerate(nodes or []):
        if not isinstance(node, dict):
            continue
        el_type = str(node.get("elType") or "unknown")
        widget_type = str(node.get("widgetType") or "")
        settings = node.get("settings") or {}
        children = node.get("elements") or []
        label = _first_heading(settings, children if isinstance(children, list) else [])
        if not label and widget_type:
            label = widget_type.replace("_", " ").title()
        if not label:
            label = f"{el_type.title()} {idx + 1}"
        sections.append(
            {
                "index": idx + 1,
                "id": str(node.get("id") or f"section-{idx}"),
                "type": el_type if not widget_type else widget_type,
                "title": label,
                "child_count": len(children) if isinstance(children, list) else 0,
            }
        )
    return sections


def _walk_elements(nodes: list[Any], path: str = "") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, node in enumerate(nodes or []):
        if not isinstance(node, dict):
            continue
        wid = str(node.get("id") or f"node-{idx}")
        wtype = str(node.get("widgetType") or node.get("elType") or "unknown")
        settings = node.get("settings") or {}
        text_bits: list[str] = []
        for key in _TEXT_SETTING_KEYS:
            val = settings.get(key)
            if isinstance(val, str) and val.strip():
                text_bits.append(re.sub(r"<[^>]+>", " ", val).strip())
        if text_bits:
            rows.append(
                {
                    "id": wid,
                    "type": wtype,
                    "path": f"{path}/{wid}" if path else wid,
                    "text": " ".join(text_bits)[:500],
                    "settings_keys": sorted(settings.keys())[:20],
                }
            )
        children = node.get("elements") or []
        if isinstance(children, list) and children:
            rows.extend(_walk_elements(children, f"{path}/{wid}" if path else wid))
    return rows


def _replace_in_html_string(value: str, find: str, replace: str) -> tuple[str, bool]:
    if find in value:
        return value.replace(find, replace, 1), True
    parts = re.split(r"(<[^>]+>)", value)
    for i, part in enumerate(parts):
        if part.startswith("<") or find not in part:
            continue
        parts[i] = part.replace(find, replace, 1)
        return "".join(parts), True
    return value, False


def _patch_elementor_node(node: dict[str, Any], find: str, replace: str) -> bool:
    changed = False
    settings = node.get("settings")
    if isinstance(settings, dict):
        for key, val in list(settings.items()):
            if not isinstance(val, str) or not val:
                continue
            plain = re.sub(r"<[^>]+>", " ", val)
            if find not in val and find not in plain:
                continue
            if key in _TEXT_SETTING_KEYS or "<" in val:
                new_val, applied = _replace_in_html_string(val, find, replace)
            elif find in val:
                new_val, applied = val.replace(find, replace, 1), True
            else:
                continue
            if applied:
                settings[key] = new_val
                changed = True
    children = node.get("elements") or []
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict) and _patch_elementor_node(child, find, replace):
                changed = True
    return changed


def apply_replacements_to_elementor_export(
    template_id: str,
    replacements: list[dict[str, Any]],
    *,
    limit: int = 24,
) -> tuple[int, str]:
    """Patch stored elementor-export.json so deploy imports refined copy."""
    export = load_elementor_export(template_id)
    applied = 0
    for item in replacements[:limit]:
        find = str(item.get("find") or "")
        replace = str(item.get("replace") or "")
        if not find or find == replace:
            continue
        for node in export:
            if isinstance(node, dict) and _patch_elementor_node(node, find, replace):
                applied += 1
                break
    export_rel = save_elementor_export(template_id, export)
    return applied, export_rel


def save_elementor_export(template_id: str, elementor_json: list[dict[str, Any]]) -> str:
    path = ROOT / "studio" / "templates" / template_id / "elementor-export.json"
    meta_path = ROOT / "studio" / "templates" / template_id / "meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        export_rel = (meta.get("deploy") or {}).get("elementor_export")
        if export_rel:
            path = ROOT / str(export_rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"json": elementor_json}, indent=2))
    return str(path.relative_to(ROOT))


def load_elementor_export(template_id: str) -> list[dict[str, Any]]:
    from lib import templates

    meta = templates.load_meta(template_id)
    export_rel = (meta.get("deploy") or {}).get("elementor_export")
    if not export_rel:
        raise FileNotFoundError("No elementor-export.json for this shot")
    path = ROOT / str(export_rel)
    if not path.is_file():
        raise FileNotFoundError(str(export_rel))
    data = json.loads(path.read_text())
    rows = data.get("json") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise ValueError("Invalid elementor export format")
    return rows


def elementor_outline(template_id: str, *, limit: int = 80) -> dict[str, Any]:
    """Human and agent readable outline of Elementor page content."""
    export = load_elementor_export(template_id)
    rows = _walk_elements(export)
    return {
        "template_id": template_id,
        "section_count": len(export),
        "sections": _section_summaries(export),
        "widget_count": len(rows),
        "widgets": rows[:limit],
    }


def elementor_text_brief(template_id: str, *, limit: int = 6000) -> str:
    outline = elementor_outline(template_id, limit=200)
    section_lines = [
        f"## Section {s['index']}: {s['title']}" for s in outline.get("sections") or []
    ]
    widget_lines = [f"- [{w['type']}] {w['text']}" for w in outline.get("widgets") or [] if w.get("text")]
    brief = "\n".join(section_lines + [""] + widget_lines)
    return brief[:limit]
