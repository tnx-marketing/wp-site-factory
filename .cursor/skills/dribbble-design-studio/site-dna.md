# Site DNA reference

Saved websites in this repo expose machine-readable design DNA. Always read these before authoring a studio template.

## Registry

`sites/registry.json` lists site ids, URLs, and MCP servers.

## Per-site files

| Path | Contents |
|------|----------|
| `sites/{id}/site.json` | Brand voice, SEO targets, paths |
| `sites/{id}/design-reference-pages.json` | Global kit colors, typography notes, reference page exports |
| `sites/{id}/elementor-globals-summary.json` | Latest fetched Elementor globals |
| `sites/{id}/exports/*.json` | Elementor page exports - clone section structure from here |
| `sites/{id}/mockups/*.html` | Prior flat HTML shots |

Refresh stale globals:

```bash
python3 scripts/fetch-elementor-globals.py --site thainexus
python3 scripts/fetch-elementor-globals.py --site bootycenter
```

## Booty Center signals

- Container: 1400px
- Brand pink: `#FF0080`
- Mint band: `#F5FDEF`
- Ink headings: `#111827`
- Body: `#4B5563` / `#555555`
- Type: Roboto Condensed headings, Open Sans body, ABeeZee card titles
- Reference exports: Home 6184, Coaches 871, Contact 5095, Articles 2362

## Thai Nexus signals

- Container: 1400px
- Primary purple: `#272262`
- Secondary red: `#BF1E2E`
- Section gray: `#F9F9F9`, blue-gray: `#F1F4F8`
- Type: Roboto Condensed headings, Open Sans body
- Reference exports: Mail 30703, Shipping 427, Locations 6173, Hub 38936

## Studio API (local server)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/sites` | List saved sites |
| GET | `/api/sites/{id}/dna` | Aggregated palette + references |
| GET | `/api/templates` | Gallery index |
| GET | `/api/templates/{id}` | Meta + comments |
| POST | `/api/templates/{id}/comments` | Add comment `{author,text,section?}` |
| PATCH | `/api/templates/{id}` | Update `{status,title,notes}` |
