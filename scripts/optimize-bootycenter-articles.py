#!/usr/bin/env python3
"""Deploy Booty Center articles index page (2362) via bootycenter_design_system."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BC = ROOT / "sites/bootycenter"
sys.path.insert(0, str(ROOT / "scripts"))

from bootycenter_design_system import build_articles_page  # noqa: E402
from site_config import auth_header, base_url  # noqa: E402

POST_ID = 2362
FEATURED_MEDIA = 6650
SITE_ID = "bootycenter"
BASE = base_url(SITE_ID)
KEYWORD = "glute training articles"
EXPORT_OUT = BC / "exports/articles-2362-optimized.json"


def auth_header_bc() -> str:
    return auth_header(SITE_ID)


def wp_request(method: str, url: str, payload: dict | None = None) -> tuple[int, dict | str]:
    auth = auth_header_bc()
    cmd = [
        "curl",
        "-s",
        "-w",
        "\n%{http_code}",
        "-X",
        method,
        url,
        "-H",
        "Content-Type: application/json",
        "-H",
        f"Authorization: {auth}",
    ]
    if payload is not None:
        cmd += ["-d", json.dumps(payload)]
    resp = subprocess.run(cmd, capture_output=True, text=True, check=False)
    body, code = resp.stdout.rsplit("\n", 1)
    if body.startswith("{") or body.startswith("["):
        return int(code), json.loads(body)
    return int(code), body


def mcp_session(auth: str) -> str:
    init = subprocess.run(
        [
            "curl",
            "-s",
            "-D",
            "-",
            "-X",
            "POST",
            f"{BASE}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "cursor", "version": "1.0"},
                    },
                }
            ),
        ],
        capture_output=True,
        text=True,
    )
    for line in init.stdout.splitlines():
        if line.lower().startswith("mcp-session-id:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError("No MCP session")


def mcp_tool(auth: str, session: str, name: str, arguments: dict) -> dict:
    resp = subprocess.run(
        [
            "curl",
            "-s",
            "-X",
            "POST",
            f"{BASE}/wp-json/mcp/elementor-mcp-server",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Authorization: {auth}",
            "-H",
            f"Mcp-Session-Id: {session}",
            "-d",
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                }
            ),
        ],
        capture_output=True,
        text=True,
    )
    data = json.loads(resp.stdout)
    if "error" in data:
        raise RuntimeError(data["error"])
    text = data["result"]["content"][0]["text"]
    return json.loads(text) if text.startswith("{") or text.startswith("[") else {"raw": text}


def import_page(page: list[dict]) -> dict:
    auth = auth_header_bc()
    session = mcp_session(auth)
    print("delete:", mcp_tool(auth, session, "elementor-mcp-delete-page-content", {"post_id": POST_ID}))
    return mcp_tool(
        auth,
        session,
        "elementor-mcp-import-template",
        {"post_id": POST_ID, "template_json": page, "position": -1},
    )


def apply_seo() -> dict:
    payload = {
        "title": "19 Proven Glute Training Articles and Tips | Booty Center",
        "description": (
            "Read science-backed glute training articles on hypertrophy, form, nutrition, and recovery "
            "from Booty Center coaches. Browse by topic or search the library."
        ),
        "focus_keyword": KEYWORD,
        "canonical_url": f"{BASE}/articles/",
        "robots": "index,follow",
        "featured_image_alt": f"Booty Center {KEYWORD} library hero image",
        "page_type": "standard",
    }
    code, result = wp_request(
        "POST",
        f"{BASE}/wp-json/thainexus/v1/rankmath-optimize/{POST_ID}",
        payload,
    )
    if code != 200:
        raise RuntimeError(f"rankmath-optimize failed ({code}): {result}")
    return result


def deploy_mu_plugin() -> None:
    mu_path = ROOT / "wordpress/fix-rest-auth.php"
    encoded = base64.b64encode(mu_path.read_bytes()).decode()
    snippet_code = f"""add_action('init', function () {{
    if (defined('TN_MU_PLUGIN_DEPLOYED_V146')) {{
        return;
    }}
    if (!defined('WPMU_PLUGIN_DIR')) {{
        return;
    }}
    $target = WPMU_PLUGIN_DIR . '/fix-rest-auth.php';
    $payload = base64_decode('{encoded}');
    if ($payload) {{
        file_put_contents($target, $payload);
        define('TN_MU_PLUGIN_DEPLOYED_V146', true);
    }}
}}, 1);
"""
    status, _ = wp_request(
        "POST",
        f"{BASE}/wp-json/wp/v2/plugins/code-snippets/code-snippets",
        {"status": "active"},
    )
    if status not in (200, 201):
        print("warn: code-snippets activate failed", status)
        return
    status, snippet = wp_request(
        "POST",
        f"{BASE}/wp-json/code-snippets/v1/snippets",
        {
            "name": "Deploy fix-rest-auth mu-plugin v1.4.5",
            "desc": "One-time mu-plugin upload",
            "code": snippet_code,
            "scope": "global",
            "active": True,
            "priority": 1,
        },
    )
    if status != 200:
        print("warn: mu-plugin snippet failed", status)
        return
    subprocess.run(["curl", "-s", "-o", "/dev/null", f"{BASE}/"], check=False)
    snippet_id = snippet.get("id") if isinstance(snippet, dict) else None
    if snippet_id:
        wp_request("POST", f"{BASE}/wp-json/code-snippets/v1/snippets/{snippet_id}/deactivate")
    wp_request("POST", f"{BASE}/wp-json/wp/v2/plugins/code-snippets/code-snippets", {"status": "inactive"})
    print("mu-plugin deploy attempted")


def main() -> None:
    deploy_mu_plugin()
    page = build_articles_page(KEYWORD)
    EXPORT_OUT.write_text(json.dumps({"json": page}, indent=2))
    print(f"Wrote {EXPORT_OUT}")

    code, wp_result = wp_request(
        "POST",
        f"{BASE}/wp-json/wp/v2/pages/{POST_ID}",
        {
            "featured_media": FEATURED_MEDIA,
            "status": "publish",
            "slug": "articles",
        },
    )
    print("featured image:", code, wp_result.get("featured_media") if isinstance(wp_result, dict) else wp_result)

    wp_request(
        "POST",
        f"{BASE}/wp-json/wp/v2/media/{FEATURED_MEDIA}",
        {
            "alt_text": (
                "Wide-stance squat for glute growth - Booty Center glute training articles hero image"
            ),
        },
    )

    import_result = import_page(page)
    print("import:", json.dumps(import_result, indent=2)[:500])

    seo = apply_seo()
    print("seo:", json.dumps(seo, indent=2))

    time.sleep(8)
    code, recalc = wp_request("POST", f"{BASE}/wp-json/thainexus/v1/recalculate-seo/{POST_ID}")
    print("recalculate:", code, recalc)

    wp_request("DELETE", f"{BASE}/wp-json/tnxl/v1/cache")

    time.sleep(3)

    gate = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/seo_publish_gate.py"),
            str(POST_ID),
            "--site",
            "bootycenter",
        ],
        check=False,
    )
    if gate.returncode != 0:
        raise RuntimeError("SEO publish gate failed - fix checks before treating page as done")

    code, page_meta = wp_request(
        "GET",
        f"{BASE}/wp-json/wp/v2/pages/{POST_ID}?context=edit",
    )
    if isinstance(page_meta, dict):
        meta = page_meta.get("meta", {})
        print("final rank_math_seo_score:", meta.get("rank_math_seo_score"))
        print("final rank_math_title:", meta.get("rank_math_title"))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
