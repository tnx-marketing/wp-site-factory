# Booty Center 3D Homepage

Standalone scroll-driven 3D homepage. **Not part of the design studio.**

## Build (Fable 5 via Anthropic API)

```bash
python3 scripts/generate_bootycenter_3d_fable.py all
```

Uses `ANTHROPIC_API_KEY` from `.env`. Does not touch `studio/` or studio shots.

## Local preview

```bash
cd sites/bootycenter/3d-homepage
python3 -m http.server 8780
```

Open http://localhost:8780/

## Deploy draft to bootycenter.com

1. **One-time:** Copy `wordpress/fix-rest-auth.php` to `wp-content/mu-plugins/` on bootycenter.com (v1.4.9+ includes the 3D deploy routes).  
   Optional: also copy `sites/bootycenter/wordpress/plugins/bootycenter-3d-homepage/` to `wp-content/plugins/` and activate.

2. **Deploy:**

```bash
python3 scripts/deploy_bootycenter_3d_homepage.py
```

Creates/updates a **draft** at `/home-3d-fable/` with inlined HTML/CSS/JS (no Elementor). Applies Rank Math meta.

Full pipeline:

```bash
python3 scripts/build_bootycenter_3d_homepage.py all
```

(`generate` then `deploy` — still no studio.)

## Files

| File | Role |
|------|------|
| `index.html` | Semantic DOM + JSON-LD |
| `home-3d.css` | Cinematic styles |
| `home-3d.js` | Three.js + GSAP + Lenis |
| `content-inventory.json` | Factual content only |
| `MASTER_PROMPT.md` | Build spec |
