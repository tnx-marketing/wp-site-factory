#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "== Design Studio v2 setup =="
python3 --version

mkdir -p studio/templates studio/design-styles studio/public/assets studio/lib studio/scripts

python3 studio/scripts/seed_design_styles.py
python3 studio/server.py --check

if [ -f studio/requirements.txt ]; then
  echo "Optional: pip install -r studio/requirements.txt  (Cursor Agent local mode)"
fi

cat <<'MSG'

Setup complete.

Start the studio:
  python3 studio/server.py

Open:
  http://127.0.0.1:8765/

Cursor Agent (same as IDE - recommended):
  1. Get CURSOR_API_KEY from https://cursor.com/dashboard → Integrations
  2. Add to .env (see .env.example)
  3. Local Mac: pip install -r studio/requirements.txt
  4. Open Cursor Agent tab in the sidebar

Create with AI (Anthropic fallback when no CURSOR_API_KEY):
  Open Create with AI tab, describe your page, click Create page

Resolve assigned style for a site:
  python3 scripts/resolve_site_style.py --site thainexus --summary

MSG
