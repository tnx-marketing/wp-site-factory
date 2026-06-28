"""Load Claude-editable page blueprints from sites/bootycenter/pages/*.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
PAGES_DIR = ROOT / "sites/bootycenter/pages"


def load_page_blueprint(page_id: str) -> dict[str, Any]:
    path = PAGES_DIR / f"{page_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Page blueprint not found: {path}")
    return json.loads(path.read_text())
