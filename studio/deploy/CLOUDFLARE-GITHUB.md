# Host entirely on Cloudflare from GitHub

No VPS. No Mac running 24/7. Push to GitHub → Cloudflare builds and runs the studio.

## Architecture

```
GitHub push  →  Cloudflare Workers Builds  →  Worker  →  Container (Python studio)
                                                    ↓
                                              R2 (saved shots)
```

| Piece | Role |
|-------|------|
| **Workers Builds** | Connects to `tnx-marketing/wp-site-factory`, deploys on every push |
| **Worker** | Routes `studio.notifao.com` to your container |
| **Container** | Runs the existing Python Design Studio (Docker) |
| **R2** | Persists staff shots (container disk is ephemeral) |
| **Access** (optional) | Staff login before they see the UI |

---

## One-time setup (~20 minutes)

### 1. Enable Cloudflare Containers

Your Cloudflare account needs **Workers Paid** (Containers are billed per use). In the dashboard: **Workers & Pages** → confirm Containers is available.

### 2. Create R2 bucket (staff shots storage)

1. **R2** → **Create bucket** → name: `wp-site-factory-studio`
2. **Manage R2 API tokens** → Create token with read/write on that bucket
3. Save: Account ID, Access Key ID, Secret Access Key, bucket name

### 3. Connect GitHub to Cloudflare

1. [Cloudflare dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create**
2. Choose **Import from GitHub** (Workers Builds)
3. Repo: `tnx-marketing/wp-site-factory`
4. **Build settings**:

| Setting | Value |
|---------|--------|
| Production branch | `master` |
| Root directory | `/` (repo root) |
| Build command | `npm install` |
| Deploy command | `npx wrangler deploy` |

If clone fails with exit code 128, grant the **Cloudflare Workers and Pages** GitHub app access to the `tnx-marketing` org and `wp-site-factory` repo, then reconnect in Cloudflare Build settings.

5. Save and deploy (first deploy may take 3–5 minutes while Docker image builds)

### 4. Add secrets (required)

In the Worker → **Settings** → **Variables and Secrets** → **Secrets**:

| Secret | Value |
|--------|--------|
| `ANTHROPIC_API_KEY` | Your Claude API key |
| `STUDIO_PUBLISH_KEY` | From local `.env` (owner publish only) |
| `THAINEXUS_WP_BASIC_AUTH` | WordPress MCP auth (base64) |
| `BOOTYCENTER_WP_BASIC_AUTH` | WordPress MCP auth (base64) |
| `R2_ACCOUNT_ID` | Cloudflare account ID |
| `R2_ACCESS_KEY_ID` | R2 token access key |
| `R2_SECRET_ACCESS_KEY` | R2 token secret |
| `R2_BUCKET` | `wp-site-factory-studio` |

Secrets are injected into the Python container on each request.

### 5. Custom domain

Worker → **Settings** → **Domains & Routes** → add **`studio.notifao.com`**

(`wrangler.jsonc` already declares this route; the dashboard may confirm it after first deploy.)

### 6. Staff login (recommended)

Zero Trust → **Access** → **Applications** → **Self-hosted** → `studio.notifao.com` → allow staff emails.

---

## After setup

Every `git push` to `master` redeploys the studio automatically.

```bash
git add .
git commit -m "Update studio"
git push origin master
```

Watch progress: Cloudflare dashboard → Worker → **Deployments**.

---

## Local development (optional)

Your Mac is only for testing changes before push:

```bash
bash studio/deploy/bootstrap.sh local
# http://127.0.0.1:8765
```

---

## Manual deploy (without waiting for push)

Requires Docker running locally (builds the container image):

```bash
npm ci
npx wrangler login
npx wrangler secret put ANTHROPIC_API_KEY
# ... repeat for other secrets
npm run deploy
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| First deploy slow / 502 | Containers take a few minutes to provision on first deploy |
| Shots disappear | Set all `R2_*` secrets; check `/api/health` shows R2 enabled |
| Build fails on GitHub | Build command must be `npm install` (then `npx wrangler deploy`); fix GitHub app access if clone fails |
| Publish fails | Set `THAINEXUS_WP_BASIC_AUTH` and `BOOTYCENTER_WP_BASIC_AUTH` secrets |

---

## What changed in this repo

| File | Purpose |
|------|---------|
| `wrangler.jsonc` | Worker + Container config |
| `cloudflare/src/index.ts` | Proxy + pass secrets to Python |
| `studio/deploy/Dockerfile.cloudflare` | Container image for Cloudflare |
| `studio/lib/cloud_storage.py` | R2 sync for templates/shots |

No VPS. No `cloudflared` on your Mac. Cloudflare runs everything after GitHub is connected.
