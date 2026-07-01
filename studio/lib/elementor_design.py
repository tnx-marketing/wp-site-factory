"""Apply Thai Nexus design-system visual polish to Elementor shots."""

from __future__ import annotations

import json
import re
from typing import Any


# Thai Nexus logistics design system (matches thainexus-logistics-pro + live Elementor kit)
BRAND = "#272262"
ACCENT = "#BF1E2E"
SURFACE = "#F1F4F8"
SURFACE_ALT = "#F9F9F9"
WHITE = "#FFFFFF"
INK = "#454545"

DEFAULT_PADDING = {
    "unit": "px",
    "top": "80",
    "right": "40",
    "bottom": "80",
    "left": "40",
    "isLinked": False,
}

HERO_PADDING = {
    "unit": "px",
    "top": "120",
    "right": "40",
    "bottom": "120",
    "left": "40",
    "isLinked": False,
}


def _top_level_containers(export: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [n for n in export if isinstance(n, dict) and n.get("elType") == "container"]


def _container_bg(index: int, total: int, container_id: str, settings: dict[str, Any]) -> str:
    """Pick professional alternating band colors."""
    if index == 0:
        return ACCENT  # announcement / top bar
    if index == 1:
        return BRAND  # hero
    if index == total - 1:
        return BRAND  # closing CTA band
    if settings.get("background_color") in (BRAND, ACCENT):
        return str(settings["background_color"])
    return SURFACE if index % 2 == 0 else WHITE


def polish_elementor_export(export: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Normalize container backgrounds and padding in Elementor JSON."""
    containers = _top_level_containers(export)
    design_rules: list[dict[str, Any]] = []
    for idx, node in enumerate(containers):
        cid = str(node.get("id") or "")
        settings = node.setdefault("settings", {})
        bg = _container_bg(idx, len(containers), cid, settings)
        pad = HERO_PADDING if idx == 1 else DEFAULT_PADDING
        settings["background_background"] = "classic"
        settings["background_color"] = bg
        settings["padding"] = pad
        if idx == 1:
            settings["padding"] = HERO_PADDING
        design_rules.append(
            {
                "id": cid,
                "background_color": bg,
                "padding": pad,
                "index": idx,
            }
        )
    return export, design_rules


def _css_rule(post_id: str | int | None, container_id: str, bg: str, padding: dict[str, Any]) -> str:
    pt = padding.get("top", "80")
    pr = padding.get("right", "40")
    pb = padding.get("bottom", "80")
    pl = padding.get("left", "40")
    scope = f".elementor-{post_id}" if post_id else ".elementor"
    sel = f"{scope} .elementor-element.elementor-element-{container_id}"
    layer = (
        f"{sel}:not(.elementor-motion-effects-element-type-background), "
        f"{sel} > .elementor-motion-effects-container > .elementor-motion-effects-layer"
    )
    return (
        f"{layer}{{background-color:{bg}!important;}}"
        f"{sel}{{--padding-top:{pt}px;--padding-bottom:{pb}px;"
        f"--padding-left:{pl}px;--padding-right:{pr}px;padding:{pt}px {pr}px {pb}px {pl}px!important;}}"
    )


def inject_design_css(
    html: str,
    design_rules: list[dict[str, Any]],
    *,
    post_id: int | None = None,
    tokens: dict[str, Any] | None = None,
) -> str:
    """Inject studio design polish CSS so preview visually updates immediately."""
    colors = (tokens or {}).get("color") or {}
    brand = colors.get("brand") or BRAND
    accent = colors.get("accent") or ACCENT
    surface = colors.get("surface") or SURFACE

    rules: list[str] = [
        "body.studio-elementor-import{font-family:'Open Sans',system-ui,sans-serif;color:#454545;}",
        ".elementor-button,.elementor-button-link{background-color:" + brand + "!important;border-radius:4px!important;}",
        ".elementor-button:hover,.elementor-button-link:hover{background-color:" + accent + "!important;}",
        ".elementor-heading-title{font-family:'Roboto Condensed',system-ui,sans-serif;letter-spacing:-0.01em;}",
        ".elementor-widget-text-editor p{line-height:1.65;margin-bottom:1em;}",
        ".elementor-widget-icon-box,.elementor-widget-image-box{background:" + surface + ";border-radius:8px;padding:24px;}",
    ]
    for item in design_rules:
        cid = str(item.get("id") or "")
        bg = str(item.get("background_color") or WHITE)
        if idx := item.get("index"):
            if idx == 0:
                bg = accent
            elif idx == 1:
                bg = brand
        pad = item.get("padding") if isinstance(item.get("padding"), dict) else DEFAULT_PADDING
        if cid:
            rules.append(_css_rule(post_id, cid, bg, pad))

    block = (
        f'<style id="studio-design-polish">\n{"".join(rules)}\n</style>'
    )
    html = re.sub(r'<style id="studio-design-polish">.*?</style>', "", html, flags=re.S | re.I)
    if "</head>" in html:
        return html.replace("</head>", f"{block}\n</head>", 1)
    return block + html


def apply_container_design_to_export(
    export: list[dict[str, Any]],
    container_design: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_id = {str(n.get("id")): n for n in _walk_all(export) if n.get("id")}
    for item in container_design:
        cid = str(item.get("id") or "")
        node = by_id.get(cid)
        if not node:
            continue
        settings = node.setdefault("settings", {})
        if item.get("background_color"):
            settings["background_background"] = "classic"
            settings["background_color"] = str(item["background_color"])
        if isinstance(item.get("padding"), dict):
            settings["padding"] = item["padding"]
    return export


def _walk_all(nodes: list[Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        out.append(node)
        children = node.get("elements") or []
        if isinstance(children, list):
            out.extend(_walk_all(children))
    return out


def apply_professional_design(
    html: str,
    export: list[dict[str, Any]],
    *,
    post_id: int | None = None,
    tokens: dict[str, Any] | None = None,
    container_design: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]], int]:
    """Polish Elementor export + preview HTML for visible professional design."""
    export, rules = polish_elementor_export(export)
    if container_design:
        export = apply_container_design_to_export(export, container_design)
        for item in container_design:
            cid = str(item.get("id") or "")
            if not cid:
                continue
            for rule in rules:
                if rule.get("id") == cid:
                    if item.get("background_color"):
                        rule["background_color"] = item["background_color"]
                    if isinstance(item.get("padding"), dict):
                        rule["padding"] = item["padding"]
                    break
            else:
                rules.append(
                    {
                        "id": cid,
                        "background_color": item.get("background_color") or WHITE,
                        "padding": item.get("padding") or DEFAULT_PADDING,
                    }
                )
    html = inject_design_css(html, rules, post_id=post_id, tokens=tokens)
    return html, export, len(rules)
