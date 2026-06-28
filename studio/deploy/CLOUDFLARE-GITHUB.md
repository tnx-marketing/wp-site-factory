# Host entirely on Cloudflare from GitHub

No VPS. No Mac running 24/7. Push to GitHub → Cloudflare runs the studio.

## Architecture

```
GitHub push  →  Worker (TypeScript)  →  Container (Python studio)  →  R2 (saved shots)
```

---

## Important: create a Worker, not Pages

If deploy fails with:

`Could not detect a directory containing static files`

You created a **Pages** (static site) project. Delete it and create a **Worker**:

1. **Workers & Pages** → **Create** → **Create Worker**
2. **Import from GitHub** (not Pages)
3. Repo: `tnx-marketing/wp-site-factory`

---

## Cloudflare Workers Builds settings

| Setting | Value |
|---------|--------|
| Production branch | `master` |
| Root directory | **leave empty** or `/` (repo root — must contain `wrangler.jsonc`) |
| Build command | `npm install` |
| Deploy command | `bash studio/deploy/cloudflare-deploy.sh` |

Alternative deploy command: `npm run deploy`

Do **not** use `npx wrangler deploy` alone — it skips `npm install` and may ignore `wrangler.jsonc`.

---

## Recommended: GitHub Actions (Containers need Docker)

Cloudflare Workers Builds may not have Docker for container image builds. Use the included workflow instead:

1. GitHub repo → **Settings** → **Secrets and variables** → **Actions**
2. Add:
   - `CLOUDFLARE_API_TOKEN` — [Create token](https://dash.cloudflare.com/profile/api-tokens) with **Workers Scripts Edit**, **Containers Edit**, **Account Settings Read**
   - `CLOUDFLARE_ACCOUNT_ID` — from Cloudflare dashboard URL or **Workers & Pages** overview
3. Push to `master` — workflow `.github/workflows/cloudflare-deploy.yml` runs automatically

You can disable Cloudflare Workers Builds after GitHub Actions works (Settings → Build → disconnect).

---

## One-time setup

### 1. Workers Paid + Containers

Account needs **Workers Paid** for Containers.

### 2. R2 bucket (staff shots)

1. **R2** → create `wp-site-factory-studio`
2. **Manage R2 API tokens** → read/write on that bucket

### 3. Worker runtime secrets

Worker → **Settings** → **Variables and Secrets** → **Secrets**:

| Secret | Value |
|--------|--------|
| `ANTHROPIC_API_KEY` | Claude API key |
| `STUDIO_PUBLISH_KEY` | Owner publish key from local `.env` |
| `THAINEXUS_WP_BASIC_AUTH` | WordPress MCP auth (base64) |
| `BOOTYCENTER_WP_BASIC_AUTH` | WordPress MCP auth (base64) |
| `R2_ACCOUNT_ID` | Cloudflare account ID |
| `R2_ACCESS_KEY_ID` | R2 token access key |
| `R2_SECRET_ACCESS_KEY` | R2 token secret |
| `R2_BUCKET` | `wp-site-factory-studio` |

### 4. Custom domain

Worker → **Settings** → **Domains & Routes** → add **`studio.notifao.com`**

### 5. Staff login (optional)

Zero Trust → **Access** → protect `studio.notifao.com`

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `Could not detect static files` | Create **Worker** not Pages; set deploy to `bash studio/deploy/cloudflare-deploy.sh` |
| Clone exit 128 | Grant **Cloudflare Workers and Pages** app access to `tnx-marketing/wp-site-factory` |
| Docker / container build fails on CF Builds | Use **GitHub Actions** workflow instead |
| Shots disappear | Set all `R2_*` secrets |
| 502 after deploy | First container deploy takes several minutes |

---

## Local dev (optional)

```bash
bash studio/deploy/bootstrap.sh local
```
