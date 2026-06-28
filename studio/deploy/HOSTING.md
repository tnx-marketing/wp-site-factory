# Host Design Studio at studio.notifao.com

Staff design and SEO in the studio. **Only the owner publishes live** after approving a shot.

## Workflow

| Role | Can do | Cannot do |
|------|--------|-----------|
| Staff | Create shots, redesign, upload logos, set SEO fields, submit for approval | Publish to WordPress |
| Owner | Everything + set status **Approved** + **Publish to WordPress** | — |

## 1. Server `.env`

```bash
ANTHROPIC_API_KEY=sk-ant-...
STUDIO_AGENT_MODEL=claude-opus-4-8
STUDIO_PUBLISH_KEY=choose-a-long-random-secret
STUDIO_PUBLIC_URL=https://studio.notifao.com
STUDIO_HOSTNAME=studio.notifao.com
STUDIO_REQUIRE_APPROVAL=1
THAINEXUS_WP_BASIC_AUTH=...
BOOTYCENTER_WP_BASIC_AUTH=...
CLOUDFLARE_TUNNEL_TOKEN=...
```

Generate publish key: `openssl rand -hex 32`

## 2. Run with Docker

```bash
cd studio/deploy
docker compose up -d --build
```

Studio listens on `127.0.0.1:8765` inside the host; Cloudflare Tunnel exposes `studio.notifao.com`.

## 3. Cloudflare Zero Trust

1. **DNS**: `studio.notifao.com` → CNAME to your tunnel (Cloudflare creates this when you add a public hostname).
2. **Access → Applications**: protect `studio.notifao.com`
   - Policy: allow staff emails (e.g. `@yourcompany.com`)
   - Optional second policy: owner email for audit
3. **Tunnel**: Zero Trust → Networks → Tunnels → create tunnel → copy token to `CLOUDFLARE_TUNNEL_TOKEN`

## 4. Owner publish unlock

1. Open https://studio.notifao.com
2. Sidebar footer → **Unlock publish (owner)**
3. Enter `STUDIO_PUBLISH_KEY`
4. Open shot in **In review** → set status **Approved** → **Publish to WordPress**

## 5. Staff submit flow

1. Create or redesign shot
2. Fill **Publish workflow**: existing post ID or **New page** + slug + SEO fields
3. **Submit for approval**
4. Owner reviews preview (desktop / tablet / mobile)

## 6. VPS without Docker

```bash
pip install pillow
STUDIO_HOST=0.0.0.0 STUDIO_PORT=8765 python3 studio/server.py
cloudflared tunnel run --token $CLOUDFLARE_TUNNEL_TOKEN
```

## Security notes

- Never commit `.env` or publish key
- WordPress credentials stay on the server only
- `STUDIO_PUBLISH_KEY` blocks `/api/templates/*/deploy` even if someone bypasses the UI
