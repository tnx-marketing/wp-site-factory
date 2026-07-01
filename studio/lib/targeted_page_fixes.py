"""Surgical HTML fixes for edit-shot prompts (pricing, contrast, billing toggle) without redesign."""

from __future__ import annotations

import json
import re
from typing import Any

from lib.pricing_plans import PLAN_ALIASES, fmt_thb, load_pricing_catalog, plan_by_id

_SEO_JUNK = [
    r"This matters for [^.]+\.",
    r"Our Hua Hin and Bangkok teams photograph parcels on arrival and log weights before consolidation\.",
    r"You can compare express lanes and optional DDP pricing before we seal the export carton\.",
    r"Readers comparing options for [^.]+ often ask about receiving addresses, consolidation, and customs paperwork\.[^<]*",
    r"If you are new to buying from Thai sellers, start with our mailbox pricing and branch locations pages[^<]*",
]

_CONTRAST_CSS = """
/* Studio targeted contrast fixes */
.muted,[data-section="page-header"] .lead,.price-note,.sec-head p{color:#4B5563!important}
[data-section="cta"] p{color:#E8EAF5!important}
[data-section="cta"] .btn-secondary{color:#fff!important;border-color:#fff!important;background:transparent!important}
[data-section="cta"] .btn-secondary:hover{background:#fff!important;color:var(--brand)!important}
.billing-toggle span{color:#4B5563}
.billing-toggle span.active{color:var(--brand)}
.plan .desc{color:#4B5563}
"""


def _prompt_wants(prompt: str, *phrases: str) -> bool:
    p = (prompt or "").lower()
    return any(x in p for x in phrases)


def strip_seo_boilerplate(html: str) -> str:
    out = html
    for pat in _SEO_JUNK:
        out = re.sub(pat, "", out, flags=re.I)
    out = re.sub(
        r'<section[^>]*data-section=["\']seo-depth["\'][^>]*>.*?</section>',
        "",
        out,
        count=1,
        flags=re.I | re.S,
    )
    out = re.sub(
        r"<p>\s*Our [^<]+mailbox rental[^<]+</p>\s*<p>\s*Questions about [^<]+</p>",
        "",
        out,
        count=1,
        flags=re.I | re.S,
    )
    return out


_TECHNICAL_PRICING_PATTERNS = [
    r'<div class="header-note"[^>]*>.*?</div>',
    r'<p class="pricing-live-note"[^>]*>.*?</p>',
    r'<div class="pricing-source"[^>]*>.*?</div>',
    r'Pricing synced from app\.thainexus\.co\.th',
    r'synced from app\.thainexus\.co\.th',
    r'parsed from app bundle[^<]*',
    r'not AI, deterministic parse',
    r'This matters for mailbox rental pricing in thailand because declared value and contents must match your receipts\.\s*',
    r'Our Hua Hin and Bangkok teams photograph parcels on arrival and log weights before consolidation\.\s*',
]


def strip_technical_pricing_copy(html: str) -> str:
    """Remove visible sync/provenance copy - pricing updates must be silent."""
    out = html
    for pat in _TECHNICAL_PRICING_PATTERNS:
        out = re.sub(pat, "", out, flags=re.I | re.S)
    out = re.sub(
        r"The plans and rates below match the live pricing on our booking app, so you always sign up at the current cost\.\s*",
        "",
        out,
        flags=re.I,
    )
    out = re.sub(
        r"Because rates can be updated as carrier and facility costs change, the figures on this page mirror the live pricing published on our booking app\. If a number here ever differs from checkout, the app price is the one that applies\.\s*",
        "Rates may change over time; the price shown at checkout when you sign up is the one that applies.",
        out,
        flags=re.I,
    )
    out = re.sub(
        r"Rates shown in Thai Baht and reflect the current pricing on <a href=\"https://app\.thainexus\.co\.th/\">app\.thainexus\.co\.th</a>\. Confirm the live figure at checkout before you pay\.\s*",
        "All prices are in Thai Baht. Courier and forwarding fees are quoted per shipment.",
        out,
        flags=re.I,
    )
    out = re.sub(
        r'(<summary>Are these the same rates as the app\?</summary>\s*<div class="ans">).*?(</div>)',
        r"\1Yes. Plan prices on this page match checkout on the Thai Nexus app. If you see a small difference, the checkout total is correct.\2",
        out,
        count=1,
        flags=re.I | re.S,
    )
    intro = re.search(r'<p class="intro">([^<]*)</p>', out, re.I)
    if intro and "Basic, Standard, and Premium" not in intro.group(1):
        out = re.sub(
            r'<p class="intro">[^<]*</p>',
            '<p class="intro">Get a real Thai street address for your mail and parcels with a Thai Nexus mailbox in Hua Hin or Bangkok. '
            "Compare Basic, Standard, and Premium plans below, switch monthly or annual billing, and sign up in minutes. "
            "We receive, scan, consolidate, and forward your post worldwide.</p>",
            out,
            count=1,
            flags=re.I,
        )
    out = re.sub(
        r"The pricing tables below list the monthly cost for each term\. Longer commitments lower the effective monthly rate, and every plan includes secure receiving, arrival notifications, and access to add-on services billed only when you use them\.",
        "Use the monthly or annual toggle on the plan cards to compare rates. Every plan includes secure receiving, arrival notifications, and optional add-on services billed only when you use them.",
        out,
        flags=re.I,
    )
    return strip_seo_boilerplate(out)


_BILLING_PRICING_CSS = """
.billing-toggle{display:flex;align-items:center;justify-content:center;gap:16px;margin-bottom:48px}
.billing-toggle span{font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:17px;color:#6B7280}
.billing-toggle span.active{color:var(--brand,#272262)}
.switch{position:relative;width:64px;height:34px;background:var(--brand,#272262);border-radius:999px;cursor:pointer;border:none;flex:0 0 auto}
.switch .knob{position:absolute;top:4px;left:4px;width:26px;height:26px;background:#fff;border-radius:50%;transition:.25s}
.switch.annual .knob{left:34px}
.save-badge{background:var(--accent,#BF1E2E);color:#fff;font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:12px;letter-spacing:.5px;padding:4px 12px;border-radius:999px;text-transform:uppercase}
.pricing-grid,.price-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:26px;align-items:stretch}
.plan .desc,.plan .plan-desc{font-size:14px;color:#6B7280;min-height:44px;margin-bottom:22px}
.price .amount{font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:46px;color:var(--brand,#272262);line-height:1}
.price .per{font-family:"Roboto Condensed",sans-serif;font-weight:600;font-size:15px;color:#6B7280;padding-bottom:6px}
.price-note,.price-sub{font-size:13px;color:#6B7280;min-height:20px;margin-bottom:24px}
.amt-annual{display:none}.per-annual{display:none}.note-annual{display:none}
.showing-annual .amt-monthly{display:none}.showing-annual .amt-annual{display:inline}
.showing-annual .per-monthly{display:none}.showing-annual .per-annual{display:inline}
.showing-annual .note-monthly{display:none}.showing-annual .note-annual{display:block}
@media(max-width:900px){.pricing-grid,.price-grid{grid-template-columns:1fr}}
"""

_PLAN_FEATURES: dict[str, tuple[str, list[str], str, str]] = {
    "basic": (
        "A personal address for occasional letters, documents, and small parcels.",
        [
            "Personal address in Hua Hin or Bangkok",
            "Receive letters and small parcels",
            "Email alert for every arrival",
            "7 days free storage per item",
            "Pay-as-you-go forwarding",
        ],
        "btn-secondary",
        "",
    ),
    "standard": (
        "The best fit for expats and shoppers who forward parcels every month.",
        [
            "Everything in Basic",
            "30 days free storage per item",
            "Free monthly consolidation",
            "Scan-on-request included",
            "Priority package handling",
            "Discounted forwarding rates",
        ],
        "btn-accent",
        '<span class="tag">Most Popular</span>',
    ),
    "premium": (
        "For online sellers and companies needing high volume and fulfilment.",
        [
            "Everything in Standard",
            "60 days free storage per item",
            "Unlimited free consolidation",
            "Bulk inbound and outbound handling",
            "3PL fulfilment options",
            "Dedicated account manager",
        ],
        "btn-secondary",
        "",
    ),
}


def _ensure_pricing_styles(html: str) -> str:
    if ".amt-annual" in html and ".billing-toggle" in html:
        return html
    block = f"<style>{_BILLING_PRICING_CSS}</style>"
    if re.search(r"</head>", html, re.I):
        return re.sub(r"</head>", block + "\n</head>", html, count=1, flags=re.I)
    if re.search(r"<body", html, re.I):
        return re.sub(r"<body[^>]*>", lambda m: m.group(0) + block, html, count=1, flags=re.I)
    return block + html


def _plan_card_markup(plan: dict[str, Any], *, featured: bool = False) -> str:
    pid = str(plan["id"])
    name = str(plan["name"])
    desc, features, btn_class, extra = _PLAN_FEATURES.get(pid, ("", [], "btn-secondary", ""))
    m_m = int(plan["monthly"])
    y_y = int(plan["annual_yearly"])
    y_m = int(plan.get("annual_monthly_equiv") or round(y_y / 12))
    feat_li = "".join(f"<li>{f}</li>" for f in features)
    feat_class = " featured" if featured else ""
    return f"""
      <div class="plan{feat_class}">
        {extra}
        <h3>{name}</h3>
        <p class="desc">{desc}</p>
        <div class="price">
          <span class="amount amt-monthly">{fmt_thb(m_m)}</span>
          <span class="amount amt-annual">{fmt_thb(y_y)}</span>
          <span class="per per-monthly">/ month</span>
          <span class="per per-annual">/ year</span>
        </div>
        <div class="price-note note-monthly">Billed monthly, cancel anytime</div>
        <div class="price-note note-annual">{fmt_thb(y_m)}/mo equivalent, billed once yearly</div>
        <ul>
          {feat_li}
        </ul>
        <a class="btn {btn_class}" href="https://app.thainexus.co.th/pricing?plan={pid}&billing=monthly" id="cta-{pid}" rel="noopener">Choose {name}</a>
      </div>"""


def _mailbox_pricing_section_html(plans: dict[str, dict[str, Any]]) -> str:
    order = ["basic", "standard", "premium"]
    cards = []
    for pid in order:
        plan = plans.get(pid)
        if not plan:
            continue
        cards.append(_plan_card_markup(plan, featured=(pid == "standard")))
    grid = "\n".join(cards)
    return f"""<section data-section="pricing">
  <div class="container" id="pricing-plans">
    <div class="sec-head">
      <span class="eyebrow">Mailbox Plans</span>
      <h2>Basic, Standard, and Premium mailbox pricing</h2>
      <p>Switch between monthly and annual billing below. Annual saves about two months on every plan. Pick Hua Hin or Bangkok when you sign up.</p>
    </div>
    <div class="billing-toggle">
      <span class="active" id="lbl-monthly">Monthly</span>
      <button type="button" class="switch" id="billing-switch" aria-label="Toggle monthly or annual billing"><span class="knob"></span></button>
      <span id="lbl-annual">Annual <span class="save-badge">Save 2 months</span></span>
    </div>
    <div class="pricing-grid" id="plans-wrap">
{grid}
    </div>
    <p class="price-foot">Prices in Thai Baht. Courier and forwarding fees are quoted per shipment. <a href="/en/mailbox-pricing/">Compare full mailbox features</a> or <a href="/en/locations/">view branch locations</a>.</p>
  </div>
</section>"""


def _pricing_layout_broken(html: str) -> bool:
    if re.search(r"<h3[^>]*>\s*(Monthly|Annual|Quarterly)\s*</h3>", html, re.I):
        return True
    if re.search(r'data-section=["\'](?:pricing|plans)["\']', html, re.I):
        if 'id="plans-wrap"' in html and "amt-monthly" not in html:
            return True
        if re.search(r'<div class="price">[^<]*<span>\s*/\s*year</span></div>', html, re.I):
            return True
    ctas = sum(1 for pid in ("basic", "standard", "premium") if f'id="cta-{pid}"' in html)
    if ctas < 2 and re.search(r'data-section=["\'](?:pricing|plans)["\']', html, re.I):
        return True
    return False


def rebuild_mailbox_pricing_section(html: str, plans: dict[str, dict[str, Any]]) -> tuple[str, bool]:
    if not _pricing_layout_broken(html):
        return html, False
    section = _mailbox_pricing_section_html(plans)
    out = html
    for attr in ("pricing", "plans"):
        pat = rf'<section[^>]*data-section=["\']{attr}["\'][^>]*>.*?</section>'
        if re.search(pat, out, flags=re.I | re.S):
            out = re.sub(pat, section, out, count=1, flags=re.I | re.S)
            out = _ensure_pricing_styles(out)
            return out, True
    return html, False


def _tag_pricing_sync_meta(html: str, catalog: dict[str, Any]) -> str:
    """Non-visible marker for debugging only."""
    fetched = str(catalog.get("fetched_at") or "").replace('"', "")
    if not fetched or not re.search(r"<html\b", html, re.I):
        return html
    if re.search(r"data-pricing-sync=", html, re.I):
        return re.sub(
            r'data-pricing-sync="[^"]*"',
            f'data-pricing-sync="{fetched}"',
            html,
            count=1,
            flags=re.I,
        )
    return re.sub(r"<html", f'<html data-pricing-sync="{fetched}"', html, count=1, flags=re.I)


def inject_contrast_css(html: str) -> str:
    if "Studio targeted contrast fixes" in html:
        return html
    block = f"<style>{_CONTRAST_CSS}</style>"
    if re.search(r"</head>", html, re.I):
        return re.sub(r"</head>", block + "\n</head>", html, count=1, flags=re.I)
    return block + html


def _resolve_plan_id(label: str, plans: dict[str, dict[str, Any]]) -> str:
    token = re.sub(r"[^a-z]", "", (label or "").lower().split()[0])
    pid = PLAN_ALIASES.get(token, token)
    if pid in plans:
        return pid
    for key in plans:
        if key in token or token in key:
            return key
    return pid


def _rename_legacy_plan_labels(html: str) -> str:
    """Align page copy with app plan names: Basic, Standard, Premium."""
    out = html
    replacements = (
        (r">Starter Mailbox<", ">Basic Mailbox<"),
        (r">Starter<", ">Basic<"),
        (r">Traveler<", ">Standard<"),
        (r">Business Mailbox<", ">Premium Mailbox<"),
        (r">Business<", ">Premium<"),
        (r"Choose Starter", "Choose Basic"),
        (r"Choose Traveler", "Choose Standard"),
        (r"Choose Business", "Choose Premium"),
        (r'id="cta-starter"', 'id="cta-basic"'),
        (r'id="cta-traveler"', 'id="cta-standard"'),
        (r'id="cta-business"', 'id="cta-premium"'),
        (r"plan=starter\b", "plan=basic"),
        (r"plan=traveler\b", "plan=standard"),
        (r"plan=business\b", "plan=premium"),
    )
    for old, new in replacements:
        out = re.sub(old, new, out, flags=re.I)
    return out


def _sync_plan_cards(html: str, plans: dict[str, dict[str, Any]]) -> tuple[str, int]:
    patches = 0
    chunks = re.split(r"(?=<div class=\"plan\b)", html, flags=re.I)
    if len(chunks) <= 1:
        return html, 0
    out = [chunks[0]]
    for chunk in chunks[1:]:
        if not re.match(r'<div class="plan\b', chunk, re.I):
            out.append(chunk)
            continue
        patched, ok = _patch_single_plan_card(chunk, plans)
        if ok:
            patches += 1
        out.append(patched)
    return "".join(out), patches


def _patch_single_plan_card(block: str, plans: dict[str, dict[str, Any]]) -> tuple[str, bool]:
    h3 = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.I | re.S)
    if not h3:
        return block, False
    label = re.sub(r"<[^>]+>", "", h3.group(1)).strip()
    pid = _resolve_plan_id(label, plans)
    plan = plans.get(pid)
    if not plan:
        return block, False

    display = str(plan["name"])
    block = re.sub(
        r"(<h3[^>]*>)(.*?)(</h3>)",
        lambda m: m.group(1) + display + m.group(3),
        block,
        count=1,
        flags=re.I | re.S,
    )
    block = re.sub(
        r"(<p class=\"plan-sub\">)(.*?)(</p>)",
        lambda m: m.group(1) + re.sub(r"This matters for[^<]+", "", m.group(2), flags=re.I) + m.group(3),
        block,
        count=1,
        flags=re.I | re.S,
    )

    m_m = int(plan["monthly"])
    y_y = int(plan["annual_yearly"])
    y_m = int(plan.get("annual_monthly_equiv") or round(y_y / 12))

    if "amt-monthly" in block:
        block = re.sub(
            r'(<span class="amount amt-monthly">)[^<]*(</span>)',
            rf"\g<1>{fmt_thb(m_m)}\g<2>",
            block,
            count=1,
            flags=re.I,
        )
        block = re.sub(
            r'(<span class="amount amt-annual">)[^<]*(</span>)',
            rf"\g<1>{fmt_thb(y_y)}\g<2>",
            block,
            count=1,
            flags=re.I,
        )
        block = re.sub(
            r'(<div class="price-note note-annual">)[^<]*(</div>)',
            rf"\g<1>{fmt_thb(y_m)}/mo equivalent, billed once yearly\g<2>",
            block,
            count=1,
            flags=re.I,
        )
    else:
        price_m = re.search(r"<div class=\"price\">(.*?)</div>", block, re.I | re.S)
        if price_m:
            inner = price_m.group(1)
            if re.search(r"/\s*year", inner, re.I) and "amt-annual" not in inner:
                new_price = f"{fmt_thb(y_y)}<span> / year</span>"
                block = re.sub(
                    r"(<div class=\"price-alt\">)[^<]*(</div>)",
                    rf"\g<1>About {fmt_thb(y_m)} per month when billed annually\g<2>",
                    block,
                    count=1,
                    flags=re.I,
                )
            else:
                new_price = f"{fmt_thb(m_m)}<span> / month</span>"
                block = re.sub(
                    r"(<div class=\"price-alt\">)[^<]*(</div>)",
                    rf"\g<1>Billed monthly - cancel anytime. {fmt_thb(y_y)} per year if you switch to annual\g<2>",
                    block,
                    count=1,
                    flags=re.I,
                )
            block = block.replace(price_m.group(0), f'<div class="price">{new_price}</div>', 1)

    block = re.sub(
        r'(<span class="amount amt-monthly">)[^<]*(</span>)',
        rf"\g<1>{fmt_thb(m_m)}\g<2>",
        block,
        count=1,
        flags=re.I,
    )
    block = re.sub(
        r'(<span class="amount amt-annual">)[^<]*(</span>)',
        rf"\g<1>{fmt_thb(y_y)}\g<2>",
        block,
        count=1,
        flags=re.I,
    )
    block = re.sub(r'data-monthly="[^"]*"', f'data-monthly="{m_m}"', block, count=1, flags=re.I)
    block = re.sub(r'data-annual="[^"]*"', f'data-annual="{y_m}"', block, count=1, flags=re.I)
    block = re.sub(
        r'href="https://app\.thainexus\.co\.th[^"]*"',
        f'href="https://app.thainexus.co.th/pricing?plan={pid}&billing=monthly"',
        block,
        count=1,
        flags=re.I,
    )
    block = re.sub(r'id="cta-[^"]*"', f'id="cta-{pid}"', block, count=1, flags=re.I)
    return block, True


def _sync_compare_table(html: str, plans: dict[str, dict[str, Any]]) -> str:
    """Update compare table if present (Basic | Standard | Premium columns)."""
    order = ["basic", "standard", "premium"]
    monthly = [fmt_thb(int(plans[p]["monthly"])) for p in order if p in plans]
    annual = [fmt_thb(int(plans[p]["annual_yearly"])) for p in order if p in plans]
    if not monthly:
        return html
    out = html

    def patch_row(label: str, values: list[str]) -> None:
        nonlocal out
        if len(values) < 3:
            return
        cells = "".join(f"<td>{v}</td>" for v in values[:3])
        out = re.sub(
            rf"(<tr[^>]*>\s*<td[^>]*>{label}</td>)\s*<td>[^<]*</td>\s*<td>[^<]*</td>\s*<td>[^<]*</td>",
            rf"\1{cells}",
            out,
            count=1,
            flags=re.I | re.S,
        )

    patch_row("Monthly price", monthly)
    patch_row("Annual price", annual)
    for old, new in (("Starter", "Basic"), ("Traveler", "Standard"), ("Business", "Premium")):
        out = re.sub(rf"<th>{old}</th>", f"<th>{new}</th>", out, flags=re.I)
    return out


def ensure_billing_switch_script(html: str) -> str:
    if re.search(r"getElementById\(['\"]billing-switch['\"]\)", html):
        return html
    if re.search(r"getElementById\(['\"]billingSwitch['\"]\)", html):
        return html
    if 'id="plans-wrap"' not in html and 'data-section="pricing"' not in html:
        return html
    script = """
<script>
(function(){
  var sw=document.getElementById('billing-switch')||document.getElementById('billingSwitch');
  var wrap=document.getElementById('plans-wrap');
  if(!sw||!wrap)return;
  var lm=document.getElementById('lbl-monthly')||document.getElementById('lblMonthly');
  var la=document.getElementById('lbl-annual')||document.getElementById('lblAnnual');
  var links={
    basic:document.getElementById('cta-basic'),
    standard:document.getElementById('cta-standard'),
    premium:document.getElementById('cta-premium')
  };
  var annual=false;
  sw.addEventListener('click',function(){
    annual=!annual;
    sw.classList.toggle('annual',annual);
    wrap.classList.toggle('showing-annual',annual);
    if(lm)lm.classList.toggle('active',!annual);
    if(la)la.classList.toggle('active',annual);
    var b=annual?'annual':'monthly';
    for(var k in links){if(links[k])links[k].href='https://app.thainexus.co.th/pricing?plan='+k+'&billing='+b;}
  });
})();
</script>"""
    return re.sub(r"</body>", script + "\n</body>", html, count=1, flags=re.I)


def inject_live_pricing_script(html: str, catalog: dict[str, Any]) -> str:
    marker = "tn-pricing-catalog"
    html = re.sub(r'<script[^>]*id=["\']tn-pricing-catalog["\'][^>]*>.*?</script>', "", html, flags=re.I | re.S)
    payload = json.dumps(catalog, separators=(",", ":"))
    script = f"""
<script id="{marker}">
(function(){{
  var catalog={payload};
  var api=(location.hostname==='127.0.0.1'||location.hostname==='localhost')
    ? '/api/sites/thainexus/pricing-plans'
    : 'https://thainexus.co.th/wp-json/thainexus/v1/pricing-plans';
  function fmt(n){{return '฿'+Number(n).toLocaleString('en-US');}}
  function planKey(label){{
    var t=(label||'').toLowerCase().split(' ')[0];
    if(t==='starter') return 'basic';
    if(t==='traveler') return 'standard';
    if(t==='business') return 'premium';
    return t;
  }}
  function apply(data){{
    if(!data||!data.plans) return;
    var map={{}};
    data.plans.forEach(function(p){{map[p.id]=p;}});
    document.querySelectorAll('.plan').forEach(function(card){{
      var h=card.querySelector('h3'); if(!h) return;
      var p=map[planKey(h.textContent)]; if(!p) return;
      var m=card.querySelector('.amt-monthly');
      var a=card.querySelector('.amt-annual');
      var simple=card.querySelector('.price');
      if(m) m.textContent=fmt(p.monthly);
      if(a) a.textContent=fmt(p.annual_yearly);
      if(simple){{
        var isAnnual=/\\/\\s*year/i.test(simple.textContent);
        simple.innerHTML=fmt(isAnnual?p.annual_yearly:p.monthly)+(isAnnual?'<span> / year</span>':'<span> / month</span>');
      }}
      var note=card.querySelector('.note-annual');
      if(note) note.textContent=fmt(p.annual_monthly_equiv)+'/mo equivalent, billed once yearly';
      var price=card.querySelector('[data-price]');
      if(price){{
        price.setAttribute('data-monthly', p.monthly);
        price.setAttribute('data-annual', p.annual_monthly_equiv);
      }}
      var pid=p.id;
      var cta=card.querySelector('a[href*="app.thainexus.co.th/pricing"]');
      if(cta) cta.id='cta-'+pid;
    }});
  }}
  apply(catalog);
  fetch(api,{{headers:{{'Accept':'application/json'}}}})
    .then(function(r){{ if(!r.ok) throw 0; return r.json(); }})
    .then(apply)
    .catch(function(){{}});
}})();
</script>"""
    if "</body>" in html.lower():
        return html.replace("</body>", script + "\n</body>", 1)
    return html + script


def apply_targeted_fixes(
    html: str,
    prompt: str,
    *,
    site_id: str = "thainexus",
) -> tuple[str, list[str]]:
    """Return patched HTML and a list of human-readable fixes applied."""
    applied: list[str] = []
    out = html

    if _prompt_wants(prompt, "seo", "100", "rank math", "keyword", "meta"):
        out = strip_seo_boilerplate(out)
        applied.append("Removed accidental SEO filler blocks")

    if _prompt_wants(prompt, "contrast", "readable", "readability", "background"):
        out = inject_contrast_css(out)
        applied.append("Patched contrast CSS for text on light and dark sections")

    if _prompt_wants(prompt, "pricing", "plan", "monthly", "annual", "billing", "switch", "app.thainexus"):
        catalog = load_pricing_catalog(site_id, refresh=True)
        plans = plan_by_id(catalog)
        out = strip_technical_pricing_copy(out)
        out, rebuilt = rebuild_mailbox_pricing_section(out, plans)
        if rebuilt:
            applied.append("Rebuilt pricing grid (Basic / Standard / Premium + monthly/annual toggle)")
        out = _rename_legacy_plan_labels(out)
        out, n = _sync_plan_cards(out, plans)
        out = _sync_compare_table(out, plans)
        out = _tag_pricing_sync_meta(out, catalog)
        out = ensure_billing_switch_script(out)
        out = inject_live_pricing_script(out, catalog)
        out = strip_technical_pricing_copy(out)
        fetched = catalog.get("fetched_at") or "cached"
        applied.append(f"Synced live rates silently ({fetched})")
        if n:
            applied.append(
                f"Updated {n} plan cards: Basic {fmt_thb(plans.get('basic', {}).get('monthly', 0))}, "
                f"Standard {fmt_thb(plans.get('standard', {}).get('monthly', 0))}, "
                f"Premium {fmt_thb(plans.get('premium', {}).get('monthly', 0))}/mo"
            )
        applied.append("Monthly/annual switch updates CTA links to app checkout")

    return out, applied
