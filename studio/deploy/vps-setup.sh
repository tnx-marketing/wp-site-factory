#!/usr/bin/env bash
# One-time setup on a Linux VPS (Ubuntu 22.04+). Your Mac stays off.
# Prereqs: create Cloudflare Tunnel + copy token before running step 2.
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/tnx-marketing/wp-site-factory.git}"
INSTALL_DIR="${INSTALL_DIR:-$HOME/wp-site-factory}"

echo "== Design Studio VPS setup =="
echo "This installs Docker and runs studio + cloudflared 24/7 on THIS server."
echo ""

if [[ "$(id -u)" -eq 0 ]]; then
  echo "Run as a normal user (not root). Script uses sudo where needed."
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Installing Docker..."
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
  echo ""
  echo "Docker installed. Log out and back in, then re-run this script."
  exit 0
fi

if [[ ! -d "$INSTALL_DIR/.git" ]]; then
  git clone "$REPO_URL" "$INSTALL_DIR"
fi

cd "$INSTALL_DIR"
git pull --ff-only || true

ENV_FILE="$INSTALL_DIR/.env"
if [[ ! -f "$ENV_FILE" ]]; then
  cp .env.example "$ENV_FILE"
  echo ""
  echo "Created $ENV_FILE"
  echo "Edit it NOW with nano/vim, then re-run this script:"
  echo "  - ANTHROPIC_API_KEY"
  echo "  - THAINEXUS_WP_BASIC_AUTH"
  echo "  - BOOTYCENTER_WP_BASIC_AUTH"
  echo "  - STUDIO_PUBLISH_KEY  (openssl rand -hex 32)"
  echo "  - CLOUDFLARE_TUNNEL_TOKEN  (from Zero Trust -> Tunnels)"
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

missing=()
[[ -z "${ANTHROPIC_API_KEY:-}" ]] && missing+=("ANTHROPIC_API_KEY")
[[ -z "${STUDIO_PUBLISH_KEY:-}" ]] && missing+=("STUDIO_PUBLISH_KEY")
[[ -z "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]] && missing+=("CLOUDFLARE_TUNNEL_TOKEN")

if ((${#missing[@]} > 0)); then
  echo "Missing in .env: ${missing[*]}"
  echo "Fill them in, then re-run: bash studio/deploy/vps-setup.sh"
  exit 1
fi

echo "Building and starting studio + cloudflared..."
cd studio/deploy
docker compose up -d --build

echo ""
echo "== Done =="
echo "Studio runs on this VPS only (not your Mac)."
echo ""
echo "Cloudflare tunnel public hostname MUST point to:"
echo "  http://studio:8765   (Docker service name, not 127.0.0.1)"
echo ""
echo "Check: docker compose -f studio/deploy/docker-compose.yml ps"
echo "Logs:  docker compose -f studio/deploy/docker-compose.yml logs -f"
echo "URL:   https://studio.notifao.com"
