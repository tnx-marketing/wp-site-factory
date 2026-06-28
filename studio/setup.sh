#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "== Design Studio v2 setup =="
python3 --version

mkdir -p studio/templates studio/design-styles studio/public/assets studio/lib studio/scripts

python3 studio/scripts/seed_design_styles.py
python3 studio/server.py --check

cat <<'MSG'

Setup complete.

Start the studio:
  python3 studio/server.py

Open:
  http://127.0.0.1:8765/

Create with AI (requires ANTHROPIC_API_KEY in .env for Claude Opus):
  Open Create with AI tab, describe your page, click Create page

Resolve assigned style for a site:
  python3 scripts/resolve_site_style.py --site thainexus --summary

MSG
