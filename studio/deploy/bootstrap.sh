#!/usr/bin/env bash
# Prepare and run Design Studio for studio.notifao.com
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="$ROOT/.env"
DEPLOY_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$ROOT"

echo "== Design Studio bootstrap =="
echo "Repo: $ROOT"

if [[ ! -f "$ENV_FILE" ]]; then
  cp "$ROOT/.env.example" "$ENV_FILE"
  echo "Created .env from .env.example - edit it before production."
fi

# shellcheck disable=SC1090
source "$ENV_FILE" 2>/dev/null || true

if [[ -z "${STUDIO_PUBLISH_KEY:-}" ]]; then
  KEY="$(python3 -c "import secrets; print(secrets.token_hex(32))")"
  echo "" >> "$ENV_FILE"
  echo "# Owner-only publish (save this somewhere safe)" >> "$ENV_FILE"
  echo "STUDIO_PUBLISH_KEY=$KEY" >> "$ENV_FILE"
  echo "Added STUDIO_PUBLISH_KEY to .env"
  echo "SAVE THIS KEY - you need it to publish live:"
  echo "  $KEY"
fi

append_if_missing() {
  local key="$1"
  local val="$2"
  if ! grep -q "^${key}=" "$ENV_FILE" 2>/dev/null; then
    echo "${key}=${val}" >> "$ENV_FILE"
    echo "Set ${key} in .env"
  fi
}

append_if_missing "STUDIO_PUBLIC_URL" "https://studio.notifao.com"
append_if_missing "STUDIO_HOSTNAME" "studio.notifao.com"
append_if_missing "STUDIO_REQUIRE_APPROVAL" "1"
append_if_missing "STUDIO_HOST" "0.0.0.0"
append_if_missing "STUDIO_PORT" "8765"

if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
  echo "WARN: ANTHROPIC_API_KEY is empty - AI create/redesign will use compose fallback only."
fi

if [[ -z "${THAINEXUS_WP_BASIC_AUTH:-}" || -z "${BOOTYCENTER_WP_BASIC_AUTH:-}" ]]; then
  echo "WARN: WordPress auth missing - staff can design but publish will fail until set."
fi

python3 -m pip install -q pillow 2>/dev/null || pip3 install -q pillow 2>/dev/null || true
python3 studio/server.py --check

MODE="${1:-local}"

case "$MODE" in
  local)
    echo ""
    echo "Starting studio locally (production-like settings from .env)..."
    echo "Open: http://127.0.0.1:8765"
    echo "Owner: sidebar -> Unlock publish (owner) -> paste STUDIO_PUBLISH_KEY from .env"
    echo ""
    exec python3 studio/server.py --port "${STUDIO_PORT:-8765}"
    ;;
  docker)
    if ! command -v docker >/dev/null 2>&1; then
      echo "Docker not installed. Install Docker Desktop or use: bash studio/deploy/bootstrap.sh local"
      exit 1
    fi
    cd "$DEPLOY_DIR"
    docker compose up -d --build
    echo "Studio: http://127.0.0.1:8765"
    echo "Add CLOUDFLARE_TUNNEL_TOKEN to .env then: docker compose up -d cloudflared"
    ;;
  tunnel)
    if [[ -z "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]]; then
      echo "Add CLOUDFLARE_TUNNEL_TOKEN to .env first (see studio/deploy/HOSTING.md)"
      exit 1
    fi
    if command -v docker >/dev/null 2>&1; then
      cd "$DEPLOY_DIR"
      docker compose up -d --build
      docker compose up -d cloudflared
      echo "Tunnel running. Point studio.notifao.com in Cloudflare to this tunnel."
    elif command -v cloudflared >/dev/null 2>&1; then
      echo "Start studio in another terminal: bash studio/deploy/bootstrap.sh local"
      exec cloudflared tunnel --no-autoupdate run --token "$CLOUDFLARE_TUNNEL_TOKEN"
    else
      echo "Install Docker or cloudflared. See studio/deploy/HOSTING.md"
      exit 1
    fi
    ;;
  *)
    echo "Usage: bash studio/deploy/bootstrap.sh [local|docker|tunnel]"
    exit 1
    ;;
esac
