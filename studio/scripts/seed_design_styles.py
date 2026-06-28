#!/usr/bin/env python3
"""Seed enterprise design styles and widget libraries."""

from __future__ import annotations

import json
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from lib import design_styles  # noqa: E402
from lib.widgets_catalog import bootycenter_style, thainexus_style  # noqa: E402


def seed() -> None:
    design_styles.STYLES_DIR.mkdir(parents=True, exist_ok=True)

    seeds = [
        ("bootycenter-premium-flat", *bootycenter_style()),
        ("thainexus-logistics-pro", *thainexus_style()),
    ]

    for style_id, meta, tokens, widgets in seeds:
        meta["tokens"] = tokens
        design_styles.save_style(style_id, meta)
        design_styles.save_widgets(style_id, widgets)
        print(f"Seeded style {style_id} ({len(widgets)} widgets)")

    registry = design_styles.load_registry()
    registry.setdefault("site_assignments", {})
    registry["site_assignments"].setdefault("bootycenter", "bootycenter-premium-flat")
    registry["site_assignments"].setdefault("thainexus", "thainexus-logistics-pro")
    design_styles.save_registry(registry)
    print("Registry:", json.dumps(registry["site_assignments"], indent=2))


if __name__ == "__main__":
    seed()
