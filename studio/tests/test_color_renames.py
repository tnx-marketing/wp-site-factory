#!/usr/bin/env python3
"""Smoke tests for design style color rename propagation."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from lib import design_styles  # noqa: E402


def run_tests() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="studio-color-test-"))
    try:
        design_styles.STYLES_DIR = tmp / "design-styles"
        design_styles.STYLES_DIR.mkdir(parents=True)

        style_id = "test-style"
        widgets = {
            "button-primary": {
                "name": "Primary button",
                "html": '<a style="background:{{color.brand}};color:{{color.on_brand}}">Go</a>',
            }
        }
        design_styles.create_style(
            name="Test",
            style_id=style_id,
            tokens={"color": {"brand": "#FF0080", "on_brand": "#FFFFFF"}},
            widgets=widgets,
        )

        updated = design_styles.update_style_colors(
            style_id,
            {"primary": "#FF0080", "on_brand": "#FFFFFF"},
            renames={"brand": "primary"},
        )
        assert updated["tokens"]["color"]["primary"] == "#FF0080"
        assert "brand" not in updated["tokens"]["color"]

        reloaded = design_styles.load_style(style_id)
        html = reloaded["widgets"]["button-primary"]["html"]
        assert "{{color.primary}}" in html
        assert "{{color.on_brand}}" in html
        assert "{{color.brand}}" not in html

        inferred = design_styles.infer_color_renames(
            {"ink": "#111827", "body": "#4B5563"},
            {"heading": "#111827", "body": "#4B5563"},
        )
        assert inferred == {"ink": "heading"}

        try:
            design_styles.validate_color_token_key("2bad")
            raise AssertionError("expected invalid key to fail")
        except ValueError:
            pass

        print("OK all color rename tests passed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    run_tests()
