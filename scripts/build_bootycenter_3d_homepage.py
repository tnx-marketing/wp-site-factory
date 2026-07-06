#!/usr/bin/env python3
"""Fable 5 generation + direct WordPress deploy for Booty Center 3D homepage.

NO design studio. NO studio shots. NO bootycenter-premium-flat.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    gen = ROOT / "scripts" / "generate_bootycenter_3d_fable.py"
    dep = ROOT / "scripts" / "deploy_bootycenter_3d_homepage.py"

    if cmd in ("generate", "all"):
        print("=== Fable 5 generation (Anthropic API) ===")
        subprocess.run([sys.executable, str(gen), "all"], check=True)

    if cmd in ("deploy", "all"):
        print("\n=== Direct WordPress draft deploy ===")
        subprocess.run([sys.executable, str(dep)], check=True)


if __name__ == "__main__":
    main()
