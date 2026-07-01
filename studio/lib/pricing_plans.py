"""Fetch Thai Nexus mailbox plan rates from app.thainexus.co.th (parsed from the live app bundle).

No Claude / no guessing: rates are extracted from the same JS object the /pricing page renders.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
APP_PRICING_URL = "https://app.thainexus.co.th/pricing"

# Public /pricing page component (monthlyPrice / yearlyPrice) - authoritative for marketing pages.
_PRICING_PAGE_RE = re.compile(
    r'pricing\.plans\.(basic|standard|premium)Name"\)\|\|"([^"]+)",monthlyPrice:(\d+),yearlyPrice:(12e3|\d+)',
    re.I,
)
# Fallback: internal subscription config (same numbers today, kept for resilience).
_VSE_PLAN_RE = re.compile(
    r"(basic|standard|premium):\{name:\"([^\"]+)\",monthly:(\d+),yearly:([^,}]+)",
    re.I,
)
_ASSET_RE = re.compile(r'src="(/assets/index-[^"]+\.js)"', re.I)

PLAN_ALIASES = {
    "starter": "basic",
    "basic": "basic",
    "traveler": "standard",
    "standard": "standard",
    "business": "premium",
    "premium": "premium",
}


def _js_number(raw: str) -> int:
    raw = (raw or "").strip()
    if not raw:
        return 0
    return int(float(raw))


def _fetch_text(url: str, *, timeout: int = 25) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ThaiNexus-Studio/1.0 (+https://thainexus.co.th)",
            "Accept": "text/html,application/javascript,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _parse_plans_from_bundle(js: str) -> list[dict[str, Any]]:
    plans: list[dict[str, Any]] = []
    seen: set[str] = set()

    for key, name, monthly_s, yearly_s in _PRICING_PAGE_RE.findall(js):
        pid = key.lower()
        if pid in seen:
            continue
        seen.add(pid)
        monthly = int(monthly_s)
        yearly = _js_number(yearly_s)
        plans.append(_plan_row(pid, name, monthly, yearly))

    if len(plans) >= 3:
        return plans

    seen.clear()
    for key, name, monthly_s, yearly_s in _VSE_PLAN_RE.findall(js):
        pid = key.lower()
        if pid in seen:
            continue
        seen.add(pid)
        monthly = int(monthly_s)
        yearly = _js_number(yearly_s)
        plans.append(_plan_row(pid, name, monthly, yearly))

    return plans


def _plan_row(pid: str, name: str, monthly: int, yearly: int) -> dict[str, Any]:
    return {
        "id": pid,
        "name": name,
        "monthly": monthly,
        "annual_yearly": yearly,
        "annual_monthly_equiv": max(1, round(yearly / 12)),
    }


def fetch_app_pricing_catalog(*, site_id: str = "thainexus") -> dict[str, Any]:
    """Pull live plan rates from app.thainexus.co.th pricing page JS bundle."""
    html = _fetch_text(APP_PRICING_URL)
    asset_m = _ASSET_RE.search(html)
    if not asset_m:
        raise RuntimeError("Could not find app JS bundle on app.thainexus.co.th/pricing")
    bundle_url = f"https://app.thainexus.co.th{asset_m.group(1)}"
    js = _fetch_text(bundle_url)
    plans = _parse_plans_from_bundle(js)
    if len(plans) < 3:
        raise RuntimeError(
            f"Expected 3 plans in app bundle, found {len(plans)}. "
            "The app may have changed - update studio/lib/pricing_plans.py parser."
        )
    return {
        "source": APP_PRICING_URL,
        "bundle": bundle_url,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "currency": "THB",
        "method": "app_js_bundle_parse",
        "plans": plans,
    }


def catalog_path(site_id: str = "thainexus") -> Path:
    return ROOT / "sites" / site_id / "pricing-plans.json"


def save_pricing_catalog(catalog: dict[str, Any], *, site_id: str = "thainexus") -> Path:
    path = catalog_path(site_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(catalog, indent=2) + "\n")
    return path


def load_pricing_catalog(site_id: str = "thainexus", *, refresh: bool = False) -> dict[str, Any]:
    path = catalog_path(site_id)
    if refresh or not path.exists():
        catalog = fetch_app_pricing_catalog(site_id=site_id)
        save_pricing_catalog(catalog, site_id=site_id)
        return catalog
    return json.loads(path.read_text())


def plan_by_id(catalog: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for plan in catalog.get("plans") or []:
        pid = str(plan.get("id") or "").lower()
        if pid:
            out[pid] = plan
    return out


def fmt_thb(amount: int | float) -> str:
    n = int(amount)
    if n >= 1000:
        return f"฿{n:,}"
    return f"฿{n}"
