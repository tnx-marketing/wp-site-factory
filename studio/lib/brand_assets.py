"""Download and serve canonical brand logos for each site."""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import secrets
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]

MEDIA_CDN: dict[str, str] = {
    "bootycenter.com": "media.bootycenter.com",
    "thainexus.co.th": "media.thainexus.co.th",
}

ALLOWED_LOGO_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

TRUST_LABELS: dict[str, list[dict[str, str]]] = {
    "bootycenter": [
        {"name": "Harvard Medical School (HMX)", "alt": "Harvard Medical School HMX"},
        {"name": "Stanford Medicine", "alt": "Stanford Medicine"},
        {"name": "Stanford Center for Health Education", "alt": "Stanford Center for Health Education"},
    ],
    "thainexus": [
        {"name": "Thailand Post", "alt": "Thailand Post international mail"},
        {"name": "DHL Express", "alt": "DHL Express Thailand"},
        {"name": "FedEx", "alt": "FedEx international shipping"},
    ],
}


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def brand_dir(site_id: str) -> Path:
    return ROOT / "sites" / site_id / "assets" / "brand"


def manifest_path(site_id: str) -> Path:
    return brand_dir(site_id) / "manifest.json"


def resolve_media_url(url: str) -> str:
    if not url:
        return url
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    for domain, cdn in MEDIA_CDN.items():
        if host == domain or host.endswith(f".{domain}"):
            return url.replace(host, cdn, 1)
    return url


def _ext_from_url(url: str, content_type: str | None = None) -> str:
    path = urlparse(url).path
    suffix = Path(path).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".ico"}:
        return suffix
    if content_type:
        guessed = mimetypes.guess_extension(content_type.split(";")[0].strip()) or ""
        if guessed == ".jpe":
            return ".jpg"
        if guessed:
            return guessed
    return ".png"


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        resolve_media_url(url),
        headers={"User-Agent": "wp-site-factory/1.0", "Accept": "image/*,*/*;q=0.8"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = resp.read()
        content_type = resp.headers.get("Content-Type", "")
        if b"<!doctype html" in data[:200].lower() or b"<html" in data[:200].lower():
            raise RuntimeError(f"URL returned HTML instead of image: {url}")
        ext = _ext_from_url(url, content_type)
        if dest.suffix.lower() != ext and not dest.exists():
            dest = dest.with_suffix(ext)
        dest.write_bytes(data)
    if dest.stat().st_size < 32:
        raise RuntimeError(f"Download too small for {url}")


def _discover_extra_logos(site_id: str, site_url: str) -> dict[str, dict[str, str]]:
    """Scrape homepage HTML for footer / alternate logos on media CDN."""
    found: dict[str, dict[str, str]] = {}
    try:
        req = urllib.request.Request(
            f"{site_url.rstrip('/')}/?nonitro=1",
            headers={"User-Agent": "Mozilla/5.0 (wp-site-factory)"},
        )
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    except (urllib.error.URLError, TimeoutError):
        return found

    cdn = MEDIA_CDN.get(urlparse(site_url).netloc.replace("www.", ""), "")
    if not cdn:
        return found

    pattern = rf"https://{re.escape(cdn)}/wp-content/uploads/[^\"'\s>]+\.(?:png|webp|svg|jpg)"
    for raw in set(re.findall(pattern, html, flags=re.I)):
        clean = raw.split(" ")[0].split(",")[0].strip()
        lower = clean.lower()
        if "favicon" in lower:
            continue
        if "footer" in lower and "footer" not in found:
            found["footer"] = {"url": clean, "alt": f"{site_id} footer logo"}
        elif "main-logo" in lower or "main_logo" in lower:
            found.setdefault("primary", {"url": clean, "alt": site_id})
    return found


def _load_globals(site_id: str) -> dict[str, Any]:
    path = ROOT / "sites" / site_id / "elementor-globals-summary.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def sync_site_brand_assets(site_id: str, *, site_name: str | None = None, site_url: str | None = None) -> dict[str, Any]:
    """Download logos from Elementor globals (+ homepage scrape) into sites/{id}/assets/brand/."""
    cfg_path = ROOT / "sites" / site_id / "site.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Unknown site: {site_id}")

    cfg = json.loads(cfg_path.read_text())
    name = site_name or cfg.get("name") or site_id
    url = site_url or cfg.get("url") or ""
    globals_data = _load_globals(site_id)

    assets: dict[str, Any] = {}
    primary = globals_data.get("site_logo") or {}
    favicon = globals_data.get("site_favicon") or {}

    if primary.get("url"):
        assets["primary"] = {
            "source_url": primary["url"],
            "alt": primary.get("alt") or name,
            "media_id": primary.get("id"),
        }
    if favicon.get("url"):
        assets["favicon"] = {
            "source_url": favicon["url"],
            "alt": favicon.get("alt") or f"{name} favicon",
            "media_id": favicon.get("id"),
        }

    for role, meta in _discover_extra_logos(site_id, url).items():
        if role not in assets:
            assets[role] = meta

    out_dir = brand_dir(site_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_assets: dict[str, Any] = {}

    prev_path = manifest_path(site_id)
    prev_manifest = json.loads(prev_path.read_text()) if prev_path.exists() else {}
    excluded_logos = _excluded_logos(prev_manifest)

    for role, meta in assets.items():
        source = str(meta.get("source_url") or meta.get("url") or "")
        if not source:
            continue
        if _is_logo_excluded(prev_manifest, source_url=source):
            continue
        filename = f"{role}{_ext_from_url(source)}"
        dest = out_dir / filename
        try:
            _download(source, dest)
            if not dest.exists():
                matches = list(out_dir.glob(f"{role}.*"))
                dest = matches[0] if matches else dest
            manifest_assets[role] = {
                "filename": dest.name,
                "source_url": source,
                "resolved_url": resolve_media_url(source),
                "alt": meta.get("alt") or name,
                "studio_path": f"/assets/sites/{site_id}/{dest.name}",
                "bytes": dest.stat().st_size,
            }
        except Exception as exc:
            manifest_assets[role] = {
                "source_url": source,
                "alt": meta.get("alt") or name,
                "error": str(exc),
            }

    trust = []
    for row in TRUST_LABELS.get(site_id, []):
        trust.append({"name": row["name"], "alt": row["alt"], "type": "text"})
    for row in manifest_assets.get("trust_logos") or []:
        trust.append(row)

    existing_variants: list[dict[str, Any]] = prev_manifest.get("variants") or []

    kept_variants = [
        row
        for row in existing_variants
        if not _is_logo_excluded(
            prev_manifest,
            variant_id=str(row.get("id") or ""),
            filename=str(row.get("filename") or ""),
            source_url=str(row.get("source_url") or ""),
        )
    ]

    manifest = {
        "site_id": site_id,
        "site_name": name,
        "site_url": url,
        "synced_at": _now(),
        "assets": manifest_assets,
        "trust_labels": trust,
        "variants": kept_variants,
        "excluded_logos": excluded_logos,
    }
    _sync_assets_to_variants(manifest, site_id)
    _save_manifest(site_id, manifest)
    return manifest


def _save_manifest(site_id: str, manifest: dict[str, Any]) -> dict[str, Any]:
    manifest_path(site_id).write_text(json.dumps(manifest, indent=2))
    return manifest


def _hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return 1.0, 1.0, 1.0
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r / 255.0, g / 255.0, b / 255.0


def _relative_luminance(r: float, g: float, b: float) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast_ratio(l1: float, l2: float) -> float:
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def analyze_logo_file(path: Path) -> dict[str, Any]:
    """Measure logo luminance and which backgrounds it reads best on."""
    suffix = path.suffix.lower()
    if suffix == ".svg":
        return {
            "avg_luminance": 0.5,
            "best_on": "both",
            "contrast_on_white": 4.5,
            "contrast_on_dark": 4.5,
            "note": "SVG contrast not sampled; treat as versatile unless labeled",
        }

    try:
        from PIL import Image
    except ImportError:
        return {"avg_luminance": 0.5, "best_on": "both", "contrast_on_white": 4.5, "contrast_on_dark": 4.5}

    img = Image.open(path).convert("RGBA")
    img.thumbnail((400, 400))
    pixels = list(img.getdata())
    samples: list[tuple[float, float, float]] = []
    for r, g, b, a in pixels:
        if a < 32:
            continue
        samples.append((r / 255.0, g / 255.0, b / 255.0))
    if not samples:
        return {"avg_luminance": 0.5, "best_on": "both", "contrast_on_white": 4.5, "contrast_on_dark": 4.5}

    lum_values = [_relative_luminance(*px) for px in samples]
    avg_lum = sum(lum_values) / len(lum_values)
    white_lum = 1.0
    dark_lum = _relative_luminance(0.07, 0.09, 0.15)
    contrast_white = _contrast_ratio(avg_lum, white_lum)
    contrast_dark = _contrast_ratio(avg_lum, dark_lum)

    if avg_lum < 0.45:
        best_on = "light"
    elif avg_lum > 0.65:
        best_on = "dark"
    else:
        best_on = "both"

    return {
        "avg_luminance": round(avg_lum, 3),
        "best_on": best_on,
        "contrast_on_white": round(contrast_white, 2),
        "contrast_on_dark": round(contrast_dark, 2),
    }


def _variant_entry(site_id: str, filename: str, *, label: str, source: str, path: Path) -> dict[str, Any]:
    analysis = analyze_logo_file(path)
    return {
        "id": Path(filename).stem,
        "filename": filename,
        "label": label,
        "source": source,
        "studio_path": f"/assets/sites/{site_id}/{filename}",
        "bytes": path.stat().st_size,
        "uploaded_at": _now(),
        **analysis,
    }


def _ensure_variants(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    variants = manifest.get("variants")
    if isinstance(variants, list):
        return variants
    return []


def _excluded_logos(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    rows = manifest.get("excluded_logos")
    return rows if isinstance(rows, list) else []


def _is_logo_excluded(
    manifest: dict[str, Any],
    *,
    variant_id: str | None = None,
    filename: str | None = None,
    source_url: str | None = None,
) -> bool:
    for row in _excluded_logos(manifest):
        if variant_id and row.get("id") == variant_id:
            return True
        if filename and row.get("filename") == filename:
            return True
        if source_url and row.get("source_url") == source_url:
            return True
    return False


def _exclude_logo(manifest: dict[str, Any], removed: dict[str, Any]) -> None:
    excluded = _excluded_logos(manifest)
    entry = {
        "id": removed.get("id"),
        "filename": removed.get("filename"),
        "source_url": removed.get("source_url"),
        "excluded_at": _now(),
    }
    if not _is_logo_excluded(
        manifest,
        variant_id=str(entry.get("id") or ""),
        filename=str(entry.get("filename") or ""),
        source_url=str(entry.get("source_url") or ""),
    ):
        excluded.append(entry)
    manifest["excluded_logos"] = excluded


def _asset_role_for_filename(manifest: dict[str, Any], filename: str) -> str | None:
    for role, asset in (manifest.get("assets") or {}).items():
        if asset.get("filename") == filename:
            return role
    return None


def _sync_assets_to_variants(manifest: dict[str, Any], site_id: str) -> None:
    """Mirror synced primary/footer assets into variants without duplicating uploads."""
    variants = _ensure_variants(manifest)
    existing = {v.get("filename") for v in variants}
    for role, asset in (manifest.get("assets") or {}).items():
        if role == "favicon" or not asset.get("filename"):
            continue
        fn = asset["filename"]
        if fn in existing:
            continue
        if _is_logo_excluded(manifest, filename=fn, source_url=str(asset.get("source_url") or "")):
            continue
        path = brand_dir(site_id) / fn
        if not path.is_file():
            continue
        label = "Primary logo" if role == "primary" else f"{role.title()} logo"
        variants.append(_variant_entry(site_id, fn, label=label, source="sync", path=path))
        existing.add(fn)
    manifest["variants"] = variants


def pick_logo_for_background(site_id: str, bg_hex: str, *, manifest: dict[str, Any] | None = None) -> dict[str, Any] | None:
    manifest = manifest or load_manifest(site_id) or {}
    variants = _ensure_variants(manifest)
    if not variants:
        primary = (manifest.get("assets") or {}).get("primary")
        return primary if primary else None

    bg_lum = _relative_luminance(*_hex_to_rgb(bg_hex))
    best: dict[str, Any] | None = None
    best_score = -1.0
    for variant in variants:
        logo_lum = float(variant.get("avg_luminance") or 0.5)
        score = _contrast_ratio(bg_lum, logo_lum)
        if score > best_score:
            best_score = score
            best = variant
    return best


def _logo_img_html(studio_path: str, alt: str, *, height: int = 40) -> str:
    return (
        f'<img src="{studio_path}" alt="{alt}" '
        f'style="height:{height}px;width:auto;max-width:220px;object-fit:contain;" />'
    )


def decode_upload_data(data_uri: str) -> tuple[bytes, str | None]:
    if data_uri.startswith("data:"):
        header, _, payload = data_uri.partition(",")
        mime = header.split(";")[0].split(":")[1] if ":" in header else None
        raw = base64.b64decode(payload)
        return raw, mime
    return base64.b64decode(data_uri), None


def upload_logo(
    site_id: str,
    *,
    filename: str,
    data: str | bytes,
    label: str = "",
    best_on: str | None = None,
) -> dict[str, Any]:
    cfg_path = ROOT / "sites" / site_id / "site.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Unknown site: {site_id}")

    if isinstance(data, str):
        raw, mime = decode_upload_data(data)
    else:
        raw, mime = data, None

    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError(f"Logo too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)")

    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "-", Path(filename).name).strip("-") or "logo.png"
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_LOGO_EXT:
        if mime:
            ext = _ext_from_url("x" + (mimetypes.guess_extension(mime) or ".png"))
        else:
            ext = ".png"
        safe_name = Path(safe_name).stem + ext

    vid = f"upload-{secrets.token_hex(4)}"
    out_name = f"{vid}{ext}"
    out_dir = brand_dir(site_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / out_name
    dest.write_bytes(raw)

    manifest = load_manifest(site_id) or {
        "site_id": site_id,
        "site_name": json.loads(cfg_path.read_text()).get("name", site_id),
        "assets": {},
        "trust_labels": TRUST_LABELS.get(site_id, []),
    }
    entry = _variant_entry(site_id, out_name, label=label or safe_name, source="upload", path=dest)
    if best_on in ("light", "dark", "both"):
        entry["best_on"] = best_on

    variants = _ensure_variants(manifest)
    variants.append(entry)
    manifest["variants"] = variants
    _save_manifest(site_id, manifest)
    return entry


def delete_logo_variant(site_id: str, variant_id: str) -> dict[str, Any]:
    manifest = load_manifest(site_id)
    if not manifest:
        raise FileNotFoundError(site_id)

    variants = _ensure_variants(manifest)
    kept: list[dict[str, Any]] = []
    removed: dict[str, Any] | None = None
    for row in variants:
        if row.get("id") == variant_id:
            removed = row
            filename = str(row.get("filename") or "")
            path = brand_dir(site_id) / filename
            if path.is_file():
                path.unlink()

            role = _asset_role_for_filename(manifest, filename)
            if role and role in manifest.get("assets", {}):
                asset = manifest["assets"][role]
                removed.setdefault("source_url", asset.get("source_url"))
                del manifest["assets"][role]
        else:
            kept.append(row)
    if not removed:
        raise FileNotFoundError(variant_id)

    _exclude_logo(manifest, removed)
    manifest["variants"] = kept
    _save_manifest(site_id, manifest)
    return removed


def load_manifest(site_id: str) -> dict[str, Any] | None:
    path = manifest_path(site_id)
    if not path.exists():
        return None
    manifest = json.loads(path.read_text())
    _sync_assets_to_variants(manifest, site_id)
    return manifest


def list_logo_variants(site_id: str) -> list[dict[str, Any]]:
    manifest = load_manifest(site_id)
    return _ensure_variants(manifest or {})


def build_brand_tokens(site_id: str, site_name: str | None = None) -> dict[str, Any]:
    """Token subtree for {{brand.*}} placeholders in widget HTML."""
    manifest = load_manifest(site_id)
    name = site_name or (manifest or {}).get("site_name") or site_id
    assets = (manifest or {}).get("assets") or {}
    favicon = assets.get("favicon") or {}
    variants = _ensure_variants(manifest or {})

    light_bg = pick_logo_for_background(site_id, "#FFFFFF", manifest=manifest) or assets.get("primary") or {}
    dark_bg = pick_logo_for_background(site_id, "#272262", manifest=manifest) or light_bg

    logo_url = light_bg.get("studio_path") or ""
    logo_alt = light_bg.get("label") or light_bg.get("alt") or name
    logo_dark_url = dark_bg.get("studio_path") or logo_url

    if logo_url:
        logo_img = _logo_img_html(logo_url, logo_alt)
        logo_dark_img = _logo_img_html(logo_dark_url, logo_alt) if logo_dark_url != logo_url else logo_img
        nav_html = f'<a href="#" style="display:flex;align-items:center;text-decoration:none;">{logo_img}</a>'
    else:
        logo_img = ""
        logo_dark_img = ""
        nav_html = (
            f'<span style="font-family:{{{{font.heading}}}};font-size:22px;font-weight:500;color:{{{{color.ink}}}};">'
            f"{name}</span>"
        )

    variant_catalog = []
    for row in variants:
        variant_catalog.append(
            {
                "id": row.get("id"),
                "label": row.get("label"),
                "url": row.get("studio_path"),
                "best_on": row.get("best_on"),
                "contrast_on_white": row.get("contrast_on_white"),
                "contrast_on_dark": row.get("contrast_on_dark"),
            }
        )

    trust_parts = []
    for row in (manifest or {}).get("trust_labels") or TRUST_LABELS.get(site_id, []):
        if row.get("studio_path"):
            trust_parts.append(
                f'<img src="{row["studio_path"]}" alt="{row.get("alt", row.get("name", ""))}" '
                f'style="height:28px;width:auto;opacity:0.85;" />'
            )
        elif row.get("name"):
            trust_parts.append(f"<span>{row['name']}</span>")

    trust_strip_html = " ".join(trust_parts) if trust_parts else f"<span>{name}</span>"

    return {
        "name": name,
        "logo_url": logo_url,
        "logo_alt": logo_alt,
        "logo_img": logo_img,
        "logo_for_light_bg": logo_url,
        "logo_for_dark_bg": logo_dark_url,
        "logo_for_light_bg_img": logo_img,
        "logo_for_dark_bg_img": logo_dark_img or logo_img,
        "nav_logo_html": nav_html,
        "favicon_url": favicon.get("studio_path") or "",
        "trust_strip_html": trust_strip_html,
        "logo_variants_json": json.dumps(variant_catalog),
    }


def merge_style_tokens(style_tokens: dict[str, Any], site_id: str, site_name: str | None = None) -> dict[str, Any]:
    merged = dict(style_tokens)
    merged["brand"] = build_brand_tokens(site_id, site_name)
    return merged
