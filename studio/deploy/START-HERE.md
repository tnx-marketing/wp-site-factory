# Host at studio.notifao.com (VPS + Cloudflare)

**Your Mac is not part of production.** Staff use `https://studio.notifao.com` on a small VPS that runs 24/7. Cloudflare Tunnel connects that server to the internet (HTTPS, no open firewall ports).

```
Staff browser  →  Cloudflare (DNS + Access login)  →  Tunnel  →  VPS (Docker: studio + cloudflared)
```

---

## What you need

| Item | Cost | Notes |
|------|------|--------|
| VPS | ~$5–6/mo | Hetzner CX22, DigitalOcean droplet, Linode nanode |
| Cloudflare | Free | `notifao.com` is already on Cloudflare |
| GitHub repo | Done | https://github.com/tnx-marketing/wp-site-factory |

---

## Step 1 — Create a VPS

1. Create an **Ubuntu 22.04** server (1 vCPU, 2 GB RAM is enough).
2. SSH in: `ssh root@YOUR_VPS_IP`
3. Add a user (optional but recommended):

```bash
adduser studio
usermod -aG sudo studio
rsync --archive --chown=studio:studio ~/.ssh /home/studio
```

4. SSH as that user: `ssh studio@YOUR_VPS_IP`

**Do not open port 8765** on the firewall. Only SSH (22) is needed. Cloudflare Tunnel is outbound-only.

---

## Step 2 — Cloudflare Tunnel (dashboard, ~5 min)

1. [Cloudflare Zero Trust](https://one.dash.cloudflare.com/) → **Networks** → **Tunnels** → **Create tunnel**
2. Name: `studio-notifao` → connector: **Docker**
3. Copy the **tunnel token**
4. Add **Public Hostname**:

| Field | Value |
|-------|--------|
| Subdomain | `studio` |
| Domain | `notifao.com` |
| Type | HTTP |
| URL | **`http://studio:8765`** |

Use `studio` (Docker service name), **not** `127.0.0.1`.

5. **Access** → **Applications** → protect `studio.notifao.com` (staff emails)

Save the token — you paste it into `.env` on the VPS.

---

## Step 3 — Deploy on the VPS

Copy your local `.env` to the server (includes API keys + publish key):

```bash
# From your Mac (one time)
scp /Users/pawelwachnik/Documents/Github/wp-site-factory/.env studio@YOUR_VPS_IP:~/wp-site-factory/.env
```

Or create `.env` on the VPS from `.env.example` and fill in values manually.

On the **VPS**:

```bash
git clone https://github.com/tnx-marketing/wp-site-factory.git
cd wp-site-factory
# paste .env if you did not scp it
nano .env   # add CLOUDFLARE_TUNNEL_TOKEN from step 2

bash studio/deploy/vps-setup.sh
```

The script installs Docker, builds the app, and starts **studio** + **cloudflared** with restart policies.

Visit **https://studio.notifao.com**.

---

## Step 4 — Verify

On the VPS:

```bash
cd ~/wp-site-factory/studio/deploy
docker compose ps
docker compose logs -f studio
```

Both `studio` and `cloudflared` should be `running`.

---

## Updates (after you push to GitHub)

On the VPS:

```bash
cd ~/wp-site-factory
git pull
cd studio/deploy
docker compose up -d --build
```

---

## Your Mac (development only)

Use locally to test changes before deploying:

```bash
bash studio/deploy/bootstrap.sh local
# http://127.0.0.1:8765 — turn off when done
```

Never point the production tunnel at your Mac.

---

## `.env` on the VPS

```bash
ANTHROPIC_API_KEY=sk-ant-...
STUDIO_PUBLISH_KEY=...          # openssl rand -hex 32 — owner publish only
STUDIO_PUBLIC_URL=https://studio.notifao.com
STUDIO_REQUIRE_APPROVAL=1
THAINEXUS_WP_BASIC_AUTH=...
BOOTYCENTER_WP_BASIC_AUTH=...
CLOUDFLARE_TUNNEL_TOKEN=...     # from Zero Trust tunnel
```

---

## Daily workflow

| Role | Action |
|------|--------|
| Staff | Log in at studio.notifao.com → design → **Submit for approval** |
| Owner | **Unlock publish** → **Approved** → **Publish to WordPress** |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| 502 at studio.notifao.com | Tunnel URL must be `http://studio:8765`; run `docker compose ps` |
| Tunnel not connecting | Check `CLOUDFLARE_TUNNEL_TOKEN` in `.env`; `docker compose logs cloudflared` |
| Publish fails | Set `THAINEXUS_WP_BASIC/BOOTYCENTER_WP_*` auth in `.env` on VPS |
