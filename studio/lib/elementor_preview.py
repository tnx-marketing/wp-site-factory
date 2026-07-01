"""Preserve Elementor frontend styling when importing WordPress pages into studio shots."""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from html import escape, unescape
from urllib.parse import urljoin, urlparse

# Minimal reset - must not override Elementor kit typography or colors.
_STUDIO_IMPORT_CSS = """
body.studio-elementor-import { margin: 0; padding: 0; }
body.studio-elementor-import img { max-width: 100%; height: auto; }
"""

_LINK_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
_STYLE_RE = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)
_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)

_KEEP_STYLE_IDS = (
    "elementor-frontend-inline-css",
    "global-styles-inline-css",
    "wp-custom-css",
    "nitro-critical-css",
    "nitro-fonts",
    "elementor-post-",
    "e-global-",
)

_SKIP_STYLE_IDS = (
    "placeholder",
    "preloader",
    "ld+json",
)

_MANDATORY_CSS_PATHS = (
    "/wp-content/plugins/elementor/assets/css/frontend.min.css",
    "/wp-content/plugins/elementor/assets/lib/eicons/css/elementor-icons.min.css",
    "/wp-content/plugins/elementor/assets/lib/swiper/v8/css/swiper.min.css",
    "/wp-content/plugins/elementor/assets/css/conditionals/e-swiper.min.css",
    "/wp-content/themes/hello-elementor/style.css",
    "/wp-content/themes/hello-elementor/theme.min.css",
)

_GOOGLE_FONTS_LINK = (
    "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?"
    "family=Roboto+Condensed:wght@400;500;600;700&family=Open+Sans:wght@400;600;700&"
    "family=Montserrat:wght@400;600;700&display=swap'/>"
)


def site_origin(page_url: str) -> str:
    parsed = urlparse(page_url)
    return f"{parsed.scheme}://{parsed.netloc}"


def absolutize_url(href: str, base_url: str) -> str:
    href = (href or "").strip()
    if not href or href.startswith("#") or href.lower().startswith("javascript:"):
        return href
    if href.startswith("//"):
        parsed = urlparse(base_url)
        return f"{parsed.scheme}:{href}"
    if href.startswith("http://") or href.startswith("https://"):
        return href
    if href.startswith("/wp-content/") or href.startswith("/wp-includes/"):
        return site_origin(base_url) + href
    return urljoin(base_url.rstrip("/") + "/", href.lstrip("/"))


def _link_attr(tag: str, name: str) -> str:
    match = re.search(rf'{name}=["\']([^"\']*)["\']', tag, re.IGNORECASE)
    return match.group(1) if match else ""


def _clean_link_tag(tag: str) -> str:
    tag = re.sub(r'\s+onload="[^"]*"', "", tag, flags=re.IGNORECASE)
    tag = re.sub(r'\s+onerror="[^"]*"', "", tag, flags=re.IGNORECASE)
    tag = re.sub(r"\s+onload='[^']*'", "", tag, flags=re.IGNORECASE)
    tag = re.sub(r"\s+onerror='[^']*'", "", tag, flags=re.IGNORECASE)
    return tag


def _normalize_link_tag(tag: str, base_url: str) -> str | None:
    rel = _link_attr(tag, "rel").lower()
    href = _link_attr(tag, "href") or _link_attr(tag, "nitro-lazy-src")
    if not href:
        return None
    href_l = href.lower()
    if any(x in href_l for x in ("wp-admin", "xmlrpc", "wlwmanifest", "api.w.org")):
        return None
    if "stylesheet" not in rel:
        return None
    href = absolutize_url(href, base_url)
    tag = _clean_link_tag(tag)
    if re.search(r'href=["\']', tag, re.IGNORECASE):
        tag = re.sub(
            r'href=["\'][^"\']*["\']',
            f'href="{escape(href, quote=True)}"',
            tag,
            count=1,
            flags=re.IGNORECASE,
        )
    else:
        tag = tag.rstrip(">") + f' href="{escape(href, quote=True)}">'
    return tag


def _normalize_style_tag(tag: str, base_url: str) -> str:
    def repl_url(match: re.Match[str]) -> str:
        url = match.group(1).strip("'\"")
        return f"url({absolutize_url(url, base_url)})"

    tag = re.sub(r"url\(([^)]+)\)", repl_url, tag, flags=re.IGNORECASE)
    tag = re.sub(r'\s+onload="[^"]*"', "", tag, flags=re.IGNORECASE)
    tag = re.sub(r'\s+onerror="[^"]*"', "", tag, flags=re.IGNORECASE)
    return tag


def _style_tag_id(tag: str) -> str:
    match = re.search(r'id=["\']([^"\']+)["\']', tag, re.IGNORECASE)
    return (match.group(1) if match else "").lower()


def _should_keep_style_tag(tag: str) -> bool:
    tag_l = tag.lower()
    if "application/ld+json" in tag_l:
        return False
    sid = _style_tag_id(tag)
    if sid and any(skip in sid for skip in _SKIP_STYLE_IDS):
        return False
    if sid and any(keep in sid for keep in _KEEP_STYLE_IDS):
        return True
    content_match = re.search(r"<style[^>]*>(.*)</style>", tag, re.IGNORECASE | re.DOTALL)
    content = (content_match.group(1) if content_match else "").strip()
    if len(content) < 120:
        return False
    if sid and "inline-css" in sid:
        return True
    return len(content) > 800


def _fetch_css_text(url: str) -> str | None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; wp-site-factory/1.0)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            raw = resp.read()
            if len(raw) > 2_500_000:
                return None
            text = raw.decode("utf-8", errors="replace").strip()
            if "text/css" in content_type:
                return text
            if text.startswith(("<!DOCTYPE", "<html", "<!doctype")):
                return None
            if text and not text.startswith("{"):
                return text
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    return None


def _inline_stylesheet_url(url: str) -> str | None:
    css = _fetch_css_text(url)
    if not css:
        return None
    safe_url = escape(url, quote=True)
    return f'<style data-inlined-from="{safe_url}">\n{css}\n</style>'


def extract_document_assets(html: str, base_url: str, *, post_id: int | None = None) -> str:
    """Collect CSS from the full rendered document (Nitro often hoists styles outside head)."""
    chunks: list[str] = [_GOOGLE_FONTS_LINK]
    seen_urls: set[str] = set()
    seen_style_ids: set[str] = set()
    stylesheet_urls: list[str] = []

    def add_url(url: str) -> None:
        url = (url or "").strip()
        if not url or url in seen_urls:
            return
        seen_urls.add(url)
        stylesheet_urls.append(url)

    for tag in _LINK_RE.findall(html):
        href = _link_attr(tag, "href") or _link_attr(tag, "nitro-lazy-src") or ""
        if "themes/" in href.lower() and ".css" in href.lower():
            add_url(absolutize_url(href, base_url))
        normalized = _normalize_link_tag(tag, base_url)
        if not normalized:
            continue
        add_url(_link_attr(normalized, "href"))

    origin = site_origin(base_url)
    if post_id:
        add_url(f"{origin}/wp-content/uploads/elementor/css/post-{post_id}.css")
    for path in _MANDATORY_CSS_PATHS:
        add_url(f"{origin}{path}")

    for tag in _LINK_RE.findall(html):
        href = _link_attr(tag, "href") or _link_attr(tag, "nitro-lazy-src")
        if not href:
            continue
        href_l = href.lower()
        if "themes/" in href_l and ".css" in href_l:
            add_url(absolutize_url(href, base_url))
        if "combinedcss" in href_l or "nitrocdn" in href_l:
            normalized = _normalize_link_tag(tag, base_url)
            if normalized:
                add_url(_link_attr(normalized, "href"))

    inlined_bytes = 0
    for url in stylesheet_urls:
        if inlined_bytes > 2_000_000:
            chunks.append(f'<link rel="stylesheet" href="{escape(url, quote=True)}" />')
            continue
        inlined = _inline_stylesheet_url(url)
        if inlined:
            inlined_bytes += len(inlined)
            chunks.append(inlined)
        else:
            chunks.append(f'<link rel="stylesheet" href="{escape(url, quote=True)}" />')

    for tag in _STYLE_RE.findall(html):
        if not _should_keep_style_tag(tag):
            continue
        sid = _style_tag_id(tag) or str(hash(tag))
        if sid in seen_style_ids:
            continue
        seen_style_ids.add(sid)
        chunks.append(_normalize_style_tag(tag, base_url))

    return "\n".join(chunks)


def _extract_elementor_root(html: str) -> str:
    """Return the outer Elementor page container markup."""
    patterns = [
        r'<div[^>]+data-elementor-type="wp-page"[^>]*>',
        r'<div[^>]+class="[^"]*\belementor\b[^"]*elementor-\d+[^"]*"[^>]+data-elementor-post-type="page"[^>]*>',
        r'<div[^>]+class="[^"]*\belementor\b[^"]*elementor-\d+[^"]*"[^>]*>',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if not match:
            continue
        fragment = _balanced_div_close(html, match.start())
        if fragment and len(fragment) > 200:
            return fragment
    return ""


def _balanced_div_close(html: str, start: int = 0) -> str:
    open_pat = re.compile(r"<div\b", re.IGNORECASE)
    close_pat = re.compile(r"</div>", re.IGNORECASE)
    first = open_pat.search(html, start)
    if not first:
        return html[start:]
    depth = 0
    pos = first.start()
    start_pos = first.start()
    while pos < len(html):
        open_m = open_pat.search(html, pos)
        close_m = close_pat.search(html, pos)
        if close_m is None:
            break
        if open_m and open_m.start() < close_m.start():
            depth += 1
            pos = open_m.end()
        else:
            depth -= 1
            pos = close_m.end()
            if depth == 0:
                return html[start_pos:pos]
    return html[first.start() :]


def clean_imported_body(html: str) -> str:
    """Remove scripts and plugin chrome from an imported body fragment."""
    cleaned = _SCRIPT_RE.sub("", html)
    cleaned = re.sub(r"<link\b[^>]*rel=[\"']stylesheet[\"'][^>]*>", "", cleaned, flags=re.I)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", "", cleaned, flags=re.I | re.DOTALL)
    cleaned = re.sub(r"<a\b[^>]*class=\"[^\"]*skip-link[^\"]*\"[^>]*>.*?</a>", "", cleaned, flags=re.I | re.DOTALL)
    cleaned = re.sub(
        r'<div\b[^>]*id="trp_ald_modal_container"[^>]*>.*?</div>\s*</div>',
        "",
        cleaned,
        flags=re.I | re.DOTALL,
    )
    cleaned = re.sub(r"<noscript\b[^>]*>.*?</noscript>", "", cleaned, flags=re.I | re.DOTALL)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_elementor_body_classes(full_page_html: str, post_id: int | None = None) -> str:
    """Match live Elementor kit/page classes so global CSS variables apply."""
    match = re.search(r"<body[^>]*class=\"([^\"]*)\"", full_page_html, re.IGNORECASE)
    classes = ["studio-elementor-import"]
    if match:
        for token in match.group(1).split():
            if token.startswith(("elementor-", "hello-elementor", "wp-custom-logo", "theme-hello-elementor")):
                classes.append(token)
    if post_id:
        page_class = f"elementor-page-{post_id}"
        if page_class not in classes:
            classes.append(page_class)
    kit = re.search(r"elementor-kit-\d+", full_page_html)
    if kit and kit.group(0) not in classes:
        classes.append(kit.group(0))
    if "elementor-default" not in classes:
        classes.append("elementor-default")
    return " ".join(dict.fromkeys(classes))


def _promote_nitro_lazy_srcset(tag: str, base_url: str) -> str:
    match = re.search(r"nitro-lazy-srcset=[\"']([^\"']+)[\"']", tag, re.IGNORECASE)
    if not match:
        return tag
    srcset = match.group(1)
    tag = re.sub(
        r"nitro-lazy-srcset=[\"'][^\"']+[\"']",
        f'srcset="{escape(srcset, quote=True)}"',
        tag,
        count=1,
        flags=re.IGNORECASE,
    )
    if not re.search(r"\ssrc=", tag, re.IGNORECASE):
        first = srcset.split(",")[0].strip().split()[0]
        url = absolutize_url(first, base_url)
        tag = re.sub(r"<img\b", f'<img src="{escape(url, quote=True)}"', tag, count=1, flags=re.IGNORECASE)
    return tag


def resolve_nitro_lazy_media(html: str, base_url: str) -> str:
    """Promote NitroPack lazy attributes to real src/srcset so preview works without JS."""
    def fix_img(tag: str) -> str:
        for lazy_attr in ("nitro-lazy-src", "data-nitro-lazy-src"):
            match = re.search(rf"{lazy_attr}=[\"']([^\"']+)[\"']", tag, re.IGNORECASE)
            if not match:
                continue
            url = absolutize_url(match.group(1), base_url)
            tag = re.sub(r"\ssrc=[\"'][^\"']*[\"']", "", tag, flags=re.IGNORECASE)
            tag = re.sub(rf"\s{lazy_attr}=[\"'][^\"']*[\"']", "", tag, flags=re.IGNORECASE)
            tag = re.sub(
                r"<img\b",
                f'<img src="{escape(url, quote=True)}"',
                tag,
                count=1,
                flags=re.IGNORECASE,
            )
        tag = _promote_nitro_lazy_srcset(tag, base_url)
        tag = re.sub(r"\s(?:nitro-lazy-empty|data-nitro-empty-id)=[\"'][^\"']*[\"']", "", tag, flags=re.IGNORECASE)
        tag = re.sub(
            r'\sclass="([^"]*)"',
            lambda m: (
                f' class="{" ".join(c for c in m.group(1).split() if c not in {"nitro-lazy", "nitro-lazy-empty"})}"'
                if m.group(1).strip()
                else ""
            ),
            tag,
            flags=re.IGNORECASE,
        )
        return tag

    html = re.sub(r"<img\b[^>]*>", lambda m: fix_img(m.group(0)), html, flags=re.IGNORECASE)

    def fix_bg_attr(tag: str) -> str:
        match = re.search(r"nitro-lazy-bg=[\"']([^\"']+)[\"']", tag, re.IGNORECASE)
        if not match:
            return tag
        bg = match.group(1)
        url_match = re.search(r"url\(([^)]+)\)", bg, re.IGNORECASE)
        if url_match:
            resolved = absolutize_url(url_match.group(1).strip("\"' "), base_url)
            bg = f"url({resolved})"
        style_match = re.search(r'style="([^"]*)"', tag, re.IGNORECASE)
        style = style_match.group(1) if style_match else ""
        if "background-image" in style.lower():
            style = re.sub(
                r"background-image:\s*url\([^)]+\)",
                f"background-image:{bg}",
                style,
                flags=re.IGNORECASE,
            )
        else:
            style = (style + f";background-image:{bg}").strip(";")
        if style_match:
            tag = re.sub(r'style="[^"]*"', f'style="{style}"', tag, count=1, flags=re.IGNORECASE)
        else:
            tag = tag.replace(">", f' style="{style}">', 1)
        tag = re.sub(r"\snitro-lazy-bg=[\"'][^\"']*[\"']", "", tag, flags=re.IGNORECASE)
        tag = re.sub(r"\snitro-lazy\b", "", tag, flags=re.IGNORECASE)
        return tag

    html = re.sub(
        r"<(?:div|section|a|span)\b[^>]*nitro-lazy-bg=[^>]*>",
        lambda m: fix_bg_attr(m.group(0)),
        html,
        flags=re.IGNORECASE,
    )
    html = re.sub(
        r"\.([^{}]+)\.nitro-lazy\s*\{\s*background-image\s*:\s*none\s*!important;\s*\}",
        "",
        html,
        flags=re.IGNORECASE,
    )
    return html


def normalize_elementor_preview_html(
    html: str,
    *,
    page_url: str = "",
    post_id: int | None = None,
    full_page_html: str = "",
) -> str:
    """Fix kit classes and Nitro lazy media on a stored Elementor preview."""
    if not is_elementor_preview_html(html):
        return html
    source = full_page_html or html
    body_classes = _extract_elementor_body_classes(source, post_id=post_id)
    kit_match = re.search(r"elementor-kit-\d+", source)
    html_class = kit_match.group(0) if kit_match else ""
    if html_class:
        html = re.sub(
            r"<html[^>]*class=\"[^\"]*\"",
            f'<html lang="en" class="studio-elementor-import-html {html_class}"',
            html,
            count=1,
            flags=re.IGNORECASE,
        )
        if 'class="studio-elementor-import-html' not in html.split("<head", 1)[0]:
            html = re.sub(
                r"<html\b",
                f'<html lang="en" class="studio-elementor-import-html {html_class}"',
                html,
                count=1,
                flags=re.IGNORECASE,
            )
    html = re.sub(
        r"<body[^>]*class=\"[^\"]*\"",
        f'<body class="{body_classes}"',
        html,
        count=1,
        flags=re.IGNORECASE,
    )
    if 'class="' not in html.split("<body", 1)[-1][:120]:
        html = re.sub(r"<body\b", f'<body class="{body_classes}"', html, count=1, flags=re.IGNORECASE)
    base = page_url or "https://thainexus.co.th/"
    body_match = re.search(r"(<body[^>]*>)(.*)(</body>)", html, re.DOTALL | re.IGNORECASE)
    if body_match:
        inner = resolve_nitro_lazy_media(body_match.group(2), base)
        html = (
            html[: body_match.start(2)]
            + inner
            + html[body_match.end(2) :]
        )
    else:
        html = resolve_nitro_lazy_media(html, base)
    return html


def is_elementor_preview_html(html: str) -> bool:
    return "studio-elementor-import" in html or 'data-elementor-type="wp-page"' in html


def extract_elementor_body(html: str) -> str:
    """Extract Elementor page markup from a full WordPress HTML document."""
    from lib.page_chrome import strip_live_page_chrome

    for pattern in (
        r"<header\b[^>]*\belementor-location-header\b[^>]*>.*?</header>",
        r"<footer\b[^>]*\belementor-location-footer\b[^>]*>.*?</footer>",
        r"<div\b[^>]*\belementor-location-header\b[^>]*>.*?</div>",
        r"<div\b[^>]*\belementor-location-footer\b[^>]*>.*?</div>",
    ):
        html = re.sub(pattern, "", html, flags=re.IGNORECASE | re.DOTALL)

    root = _extract_elementor_root(html)
    if root:
        return clean_imported_body(root)

    body = strip_live_page_chrome(html)
    return clean_imported_body(body)


def _preview_html_open_tag(full_page_html: str, body_classes: str) -> str:
    kit_match = re.search(r"elementor-kit-\d+", full_page_html) or re.search(
        r"elementor-kit-\d+", body_classes
    )
    kit = kit_match.group(0) if kit_match else ""
    classes = "studio-elementor-import-html"
    if kit:
        classes += f" {kit}"
    return f'<html lang="en" class="{classes}">'


def build_elementor_preview_html(
    full_page_html: str,
    *,
    page_url: str,
    title: str,
    post_id: int | None = None,
) -> str:
    """Wrap imported Elementor content with original frontend CSS so preview matches live site."""
    body_html = extract_elementor_body(full_page_html)
    if len(body_html.strip()) < 80:
        raise ValueError("Could not extract Elementor page content from the fetched HTML.")

    body_html = resolve_nitro_lazy_media(body_html, page_url)
    head_assets = extract_document_assets(full_page_html, page_url, post_id=post_id)
    safe_title = re.sub(r"<[^>]+>", "", unescape(title))
    body_classes = _extract_elementor_body_classes(full_page_html, post_id=post_id)

    return (
        "<!DOCTYPE html>\n"
        f"{_preview_html_open_tag(full_page_html, body_classes)}\n"
        "<head>\n"
        '<meta charset="UTF-8"/>\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>\n'
        f"<title>{escape(safe_title)}</title>\n"
        f"{head_assets}\n"
        f"<style>{_STUDIO_IMPORT_CSS}</style>\n"
        "</head>\n"
        f'<body class="{body_classes}">\n'
        f"{body_html}\n"
        "</body>\n"
        "</html>"
    )
