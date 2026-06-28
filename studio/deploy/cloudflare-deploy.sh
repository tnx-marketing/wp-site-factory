#!/usr/bin/env bash
# Cloudflare Workers Builds deploy script (repo root required).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

if [[ ! -f wrangler.jsonc ]]; then
  echo "ERROR: wrangler.jsonc not found in $ROOT"
  echo "Cloudflare Root directory must be / (repo root), not a subfolder."
  exit 1
fi

echo "Deploy from: $ROOT"
npm install
npm run deploy
