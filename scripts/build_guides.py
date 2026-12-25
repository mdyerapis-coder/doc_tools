#!/usr/bin/env python3
"""Build the guide HTML pages from their markdown sources (docs/*.md).

Guides are edited as markdown; this regenerates the static pages under
app/frontend/dist/ so the two can never drift. Run after editing a guide, and
the pytest suite asserts the pages are current.

Usage:  .venv/bin/python scripts/build_guides.py [--check]
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "app", "frontend", "dist")

GUIDES = [
    ("fraud_carding_guide.md", "guide.html", "Fraud & Carding Guide"),
    ("us_fullz_guide.md", "guide-us-fullz.html", "U.S. Fullz Guide"),
    ("headless_carding_guide.md", "guide-headless.html", "Headless Carding Guide"),
    ("no_id_methods.md", "guide-no-id.html", "No-ID Methods Guide"),
    ("credit_check_guide.md", "guide-credit-check.html", "Credit Check Guide"),
    ("myvicroads_guide.md", "guide-myvicroads.html", "myVicRoads Source-ID Reference"),
    ("USAGE.md", "guide-usage.html", "Usage Guide"),
    ("applications/per-provider.md", "guide-applications.html",
     "Per-Provider Application Guide"),
    ("cashouts/overview.md", "guide-cashouts.html", "Cashout Guides"),
    ("loans/overview.md", "guide-loans.html", "Loan & Card Approval Guides"),
    ("darkweb_marketplaces.md", "guide-darkweb-markets.html", "Darkweb Marketplaces Listing"),
    ("darkweb_encyclopedia.md", "guide-darkweb-encyclopedia.html", "Australian Carding & Fraud Encyclopedia"),
]

_CSS = """  :root { --bg:#f8fafc; --card:#ffffff; --fg:#1f2937; --muted:#64748b; --accent:#2563eb; --border:#e5e7eb; --soft:#f1f5f9; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; background:var(--bg); color:var(--fg); line-height:1.65; }
  header { background:#fff; border-bottom:1px solid var(--border); }
  .bar { max-width:920px; margin:0 auto; padding:14px 24px 0; display:flex; flex-wrap:wrap; align-items:center; gap:6px 18px; }
  .brand { font-weight:700; font-size:17px; color:#111827; text-decoration:none; }
  header a { color:var(--muted); text-decoration:none; font-size:14px; }
  header a:hover { color:var(--accent); text-decoration:underline; }
  header nav { max-width:920px; margin:0 auto; padding:10px 24px 12px; display:flex; flex-wrap:wrap; gap:6px 16px; }
  main { max-width:920px; margin:0 auto; padding:24px 24px 60px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:24px 28px; margin-bottom:18px; overflow-x:auto; box-shadow:0 1px 2px rgba(15,23,42,.04); }
  h1,h2,h3 { line-height:1.3; color:#111827; }
  h1 { font-size:28px; margin:0 0 12px; }
  h2 { font-size:20px; margin:26px 0 10px; }
  h3 { font-size:16px; margin:20px 0 8px; }
  p { margin:10px 0; }
  ul { margin:10px 0; padding-left:22px; }
  li { margin:5px 0; }
  code { background:var(--soft); border:1px solid var(--border); border-radius:5px; padding:1px 5px; font-size:13px; }
  pre { background:var(--soft); border:1px solid var(--border); border-radius:10px; padding:14px 16px; overflow-x:auto; }
  pre code { background:none; border:0; padding:0; }
  table { border-collapse:collapse; width:100%; margin:14px 0; font-size:14px; }
  th,td { border:1px solid var(--border); padding:8px 10px; text-align:left; vertical-align:top; }
  th { background:var(--soft); font-weight:600; }
  blockquote { border-left:3px solid var(--border); margin:14px 0; padding:6px 16px; color:var(--muted); }
  hr { border:0; border-top:1px solid var(--border); margin:26px 0; }
  a { color:var(--accent); }
  .stamp { max-width:920px; margin:0 auto; padding:0 24px 12px; color:var(--muted); font-size:12px; }
  #guide-filter { width:100%; max-width:420px; margin:0 0 18px; padding:9px 12px;
                   border-radius:8px; border:1px solid var(--border); background:#fff;
                   color:var(--fg); font-size:14px; }
  #toc { border:1px solid var(--border); border-radius:10px; padding:12px 18px; margin:0 0 20px; background:#fff; }
  #toc ul { margin:4px 0; padding-left:18px; } #toc li { margin:2px 0; }
  .hidden-by-filter { display:none; }
  img { max-width:100%; height:auto; border-radius:6px; }
  .guide-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin:16px 0; }
  .guide-card { border:1px solid var(--border); border-radius:10px; padding:14px 16px; background:#fff; }
  .guide-card a { font-weight:600; text-decoration:none; }
  .guide-card a:hover { text-decoration:underline; }
  .guide-card p { margin:6px 0 10px; color:var(--muted); font-size:14px; }
  .guide-card .docx { font-size:13px; font-weight:400; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 18px; }
  .chips button { background:#fff; color:var(--fg); border:1px solid var(--border); border-radius:999px; padding:6px 12px; font-size:13px; cursor:pointer; }
  .chips button.on { background:var(--accent); border-color:var(--accent); color:#fff; }
  .hidden-by-filter, .chip-hidden { display:none; }
  .related { max-width:920px; margin:0 auto 40px; padding:0 24px; }
  .related ul { list-style:none; padding:0; display:flex; flex-wrap:wrap; gap:10px 18px; }
  .related a { font-size:14px; }
  .top { font-size:12px; margin-left:12px; }
  h2, h3 { scroll-margin-top:16px; }
  a:focus-visible, button:focus-visible, input:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  @media print {
    :root { --bg:#fff; --card:#fff; --fg:#000; --muted:#333; --accent:#000; --border:#999; }
    body { background:#fff; color:#000; }
    header nav, #guide-filter, #toc, .chips, .related, .top, .stamp { display:none; }
    .card { border:0; padding:0; }
    a { color:#000; text-decoration:underline; }
    pre, code, th { background:#f2f2f2; }
  }
"""

_HEAD = """<!doctype html>
<html lang="en-AU">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title} — doc_tools</title>
<meta name="description" content="{desc}" />
<link rel="canonical" href="https://doctools.llmclouds.au/{page}" />
<meta property="og:title" content="{title} — doc_tools" />
<meta property="og:description" content="{desc}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="https://doctools.llmclouds.au/{page}" />
<style>
{css}{calc_css}</style>
</head>
<body>
<header>
  <div class="bar">
    <a class="brand" href="/">doc_tools</a>
    <a class="top" href="#guide">Skip to content</a>
  </div>
  <nav>
    <a href="/guides.html">All guides</a>
    <a href="/pipeline.html">Pipeline form</a>
    <a href="/guide.html">Fraud &amp; Carding Guide</a>
    <a href="/guide-credit-check.html">Credit check guide</a>
    <a href="/guide-myvicroads.html">MyVicRoads guide</a>
    <a href="/guide-us-fullz.html">U.S. Fullz guide</a>
    <a href="/guide-headless.html">Headless carding guide</a>
    <a href="/guide-no-id.html">No-ID methods guide</a>
    <a href="/guide-applications.html">Per-provider applications</a>
    <a href="/guide-cashouts.html">Cashout guides</a>
    <a href="/guide-loans.html">Loan &amp; card approval guides</a>
    <a href="/guide-usage.html">Usage guide</a>
    <a href="/guide-darkweb-markets.html">Darkweb marketplaces listing</a>
    <a href="/guide-darkweb-encyclopedia.html">AU fraud encyclopedia</a>
  </nav>
  <div class="stamp">{stamp}</div>
</header>
<main>
  <input id="guide-filter" type="search" placeholder="Filter this guide (type a word or field name)…" aria-label="Filter guide" />
  <div id="guide-no-match" class="hidden-by-filter">No matches for that search.</div>
  {toc}
  <div class="card" id="guide">
"""

_TAIL = """
  </div>
</main>
<script>
(function () {
  var box = document.getElementById('guide-filter');
  var root = document.getElementById('guide');
  if (!box || !root) return;
  var blocks = Array.prototype.slice.call(root.children);
  var noMatch = document.getElementById('guide-no-match');
  function matchItems(items, q) {
    var vis = 0;
    items.forEach(function (it) {
      var hit = it.textContent.toLowerCase().indexOf(q) !== -1;
      it.classList.toggle('hidden-by-filter', !hit);
      if (hit) vis++;
    });
    return vis;
  }
  box.addEventListener('input', function () {
    var q = box.value.trim().toLowerCase();
    var any = false;
    blocks.forEach(function (el) {
      if (!q) {
        el.classList.remove('hidden-by-filter');
        el.querySelectorAll('.hidden-by-filter').forEach(function (c) {
          if (!c.classList.contains('chip-hidden')) c.classList.remove('hidden-by-filter');
        });
        return;
      }
      var tag = el.tagName, vis = 0;
      if (tag === 'TABLE') {
        var rows = Array.prototype.slice.call(el.querySelectorAll('tr'));
        var header = rows.length ? rows[0] : null;
        vis = matchItems(rows.filter(function (r) { return r !== header; }), q);
      } else if (tag === 'UL' || tag === 'OL') {
        vis = matchItems(Array.prototype.slice.call(el.children), q);
      } else {
        var hit = el.textContent.toLowerCase().indexOf(q) !== -1;
        el.classList.toggle('hidden-by-filter', !hit);
        vis = hit ? 1 : 0;
      }
      if (tag === 'TABLE' || tag === 'UL' || tag === 'OL') {
        el.classList.toggle('hidden-by-filter', vis === 0);
      }
      if (vis) any = true;
    });
    if (noMatch) noMatch.classList.toggle('hidden-by-filter', !q || any);
  });
})();
</script>
</body>
</html>
"""

_GUIDE_DESCRIPTIONS = {
    "guide.html": ("Fraud & Carding Guide",
                   "Card anatomy, Luhn, BIN table, AVS, 3DS2 and fraud-review failure modes."),
    "guide-credit-check.html": ("Credit Check Guide",
                                "Equifax / Experian reports, score bands and what lenders see."),
    "guide-myvicroads.html": ("myVicRoads Source-ID Reference",
                              "The myVicRoads app as a source-ID reference and how to prefill it."),
    "guide-us-fullz.html": ("U.S. Fullz Guide",
                            "Using a US fullz from outside the United States."),
    "guide-headless.html": ("Headless Carding Guide",
                            "Using cards with no name on them — number, expiry and CVV only."),
    "guide-no-id.html": ("No-ID Methods Guide",
                         "BNPL, card checkouts and no-KYC cards with numbers-only ID — no photo upload or digital ID."),
    "guide-applications.html": ("Per-Provider Application Guide",
                                "Which bundle to submit to telcos, BNPL, digital lenders, payday lenders and card issuers."),
    "guide-cashouts.html": ("Cashout Guides",
                            "Turning Australian credit/debit cards, BNPL and loans into cash — 13 methods."),
    "guide-loans.html": ("Loan & Card Approval Guides",
                         "Getting approved for Australian credit/debit cards and loans — 12 guides."),
    "guide-usage.html": ("Usage Guide",
                         "Generating, verifying and delivering bundles end-to-end."),
}

def _provider_meta(md_path: str) -> dict:
    """Read title, channel, access, ID and cost fields from a provider markdown."""
    meta = {"title": "", "channel": "", "access": "", "id": "", "cost": ""}
    with open(md_path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("# ") and not meta["title"]:
                meta["title"] = line[2:].strip()
            for key, label in (("channel", "Channel"), ("access", "Access"),
                               ("id", "ID"), ("cost", "Cost")):
                if line.startswith(f"**{label}:**") and not meta[key]:
                    val = line.split(f"**{label}:**", 1)[1].strip()
                    if key == "channel":
                        val = val.split("·")[0].strip()
                    meta[key] = val
    return meta


def _guides_index() -> str:
    """Landing page listing every guide page and every provider document."""
    cards = []
    for _, html_name, _ in GUIDES:
        title, desc = _GUIDE_DESCRIPTIONS.get(html_name, (html_name, ""))
        docx = _docx_name(dict((h, m) for m, h, _ in GUIDES)[html_name])
        cards.append(
            f'<div class="guide-card"><a href="/{html_name}">{html.escape(title)}</a>'
            f'<p>{html.escape(desc)}</p>'
            f'<a class="docx" href="/docs/{docx}">Word document (.docx)</a></div>'
        )
    sections = ['<div class="card" id="guide"><h1>Guides</h1>'
                '<p>Every guide is also available as a Word document. '
                'The per-provider guide has one document per provider below.</p>'
                '<div class="guide-grid">' + "".join(cards) + "</div>"]
    pdir = os.path.join(ROOT, "docs", "applications", "providers")
    entries = []
    for name in sorted(os.listdir(pdir)):
        if not name.endswith(".md"):
            continue
        meta = _provider_meta(os.path.join(pdir, name))
        entries.append((meta["title"] or name[:-3], meta, name[:-3]))
    sections.append("<h2>Provider documents</h2>")
    sections.append(
        '<div class="chips" id="guide-chips">'
        '<button type="button" data-f="all" class="on">All</button>'
        '<button type="button" data-f="feed">Requires Open Banking / bank feed</button>'
        '<button type="button" data-f="docs">Documents only — enough</button>'
        '<button type="button" data-f="zero">$0 input</button>'
        '<button type="button" data-f="photo">Physical / photo ID (myVicRoads app)</button>'
        '</div>'
    )
    buckets = [
        ("feed", "Requires Open Banking / bank feed",
         [e for e in entries if not e[1]["access"].startswith("Documents only")]),
        ("docs", "Documents only — enough",
         [e for e in entries if e[1]["access"].startswith("Documents only")]),
    ]
    for kind, heading, rows in buckets:
        sections.append(f'<h3 data-bucket="{kind}">{html.escape(heading)}</h3><ul>')
        for title, meta, slug in rows:
            photo = meta["id"].startswith("Photo ID")
            zero = "$0" in meta["cost"]
            attrs = (f'data-access="{kind}" data-zero="{int(zero)}" '
                     f'data-photo="{int(photo)}"')
            sections.append(
                f'<li {attrs}><a href="/docs/providers/{slug}.docx">{html.escape(title)}</a>'
                f' — {html.escape(meta["channel"])} · {html.escape(meta["access"])}'
                f' · ID: {html.escape(meta["id"])}'
                + (f' · Cost: {html.escape(meta["cost"])}' if meta["cost"] else "")
                + "</li>"
            )
        sections.append("</ul>")
    sections.append(
        "<script>(function(){var chips=document.querySelectorAll('#guide-chips button');"
        "var items=document.querySelectorAll('#guide li');"
        "chips.forEach(function(b){b.addEventListener('click',function(){"
        "chips.forEach(function(x){x.classList.remove('on')});b.classList.add('on');"
        "var f=b.getAttribute('data-f');items.forEach(function(li){"
        "var ok=f==='all'||(f==='feed'&&li.getAttribute('data-access')==='feed')"
        "||(f==='docs'&&li.getAttribute('data-access')==='docs')"
        "||(f==='zero'&&li.getAttribute('data-zero')==='1')"
        "||(f==='photo'&&li.getAttribute('data-photo')==='1');"
        "li.classList.toggle('chip-hidden',!ok);});});});})();</script>"
    )
    for spec in _SUBDIR_INDEXES:
        sections.append(_subdir_index(*spec))
    sections.append("</div>")
    return "".join(sections)


# subdir -> (heading, blurb, page, page label)
_SUBDIR_INDEXES = [
    ("cashouts", "Cashout methods",
     "One document per cashout method — turning Australian credit/debit cards, "
     "BNPL and loans into cash.", "guide-cashouts.html", "Cashout Guides"),
    ("loans", "Loan & card approval guides",
     "One document per application type — getting approved for Australian "
     "credit/debit cards and loans.", "guide-loans.html", "Loan & Card Approval Guides"),
]


def _subdir_index(subdir: str, heading: str, blurb: str, page: str,
                  page_label: str) -> str:
    """Section listing one document per markdown file under docs/<subdir>/."""
    sdir = os.path.join(ROOT, "docs", subdir)
    if not os.path.isdir(sdir):
        return ""
    parts = [f"<h2>{html.escape(heading)}</h2><p>{html.escape(blurb)} "
             f'Full overview on the <a href="/{page}">{html.escape(page_label)}</a> '
             "page.</p><ul>"]
    for name in sorted(os.listdir(sdir)):
        if not name.endswith(".md") or name == "overview.md":
            continue
        slug = name[:-3]
        with open(os.path.join(sdir, name), encoding="utf-8") as f:
            lines = f.read().splitlines()
        title = lines[0].lstrip("# ").strip() if lines else slug
        meta = next((ln for ln in lines if ln.startswith("**Type:**")), "")
        detail = meta.replace("**Type:**", "").strip()
        parts.append(
            f'<li><a href="/docs/{subdir}/{slug}.docx">{html.escape(title)}</a>'
            + (f' — {html.escape(detail)}' if detail else "")
            + "</li>"
        )
    parts.append("</ul>")
    return "".join(parts)


_MD_LINKS = {
    "guide-applications.html": "/guide-applications.html",
}


def _md_to_html(md_text: str) -> str:
    """Return (body_html, toc_html) for a guide markdown source."""
    try:
        import markdown as _md
    except ImportError:  # pragma: no cover
        _md = None
    if _md is not None:
        md = _md.Markdown(extensions=["tables", "fenced_code", "toc"])
        body = md.convert(md_text)
        toc = md.toc
    else:
        body = "".join(f"<pre>{html.escape(md_text)}</pre>")
        toc = ""
    # Bare URLs become links.
    body = re.sub(r'(?<!href=")(?<!src=")(https?://[^\s<]+)',
                  r'<a href="\1">\1</a>', body)
    # In-page links written for docs/ map to the served page name.
    for name in ("guide-applications.html", "guide-usage.html",
                 "guide-us-fullz.html", "guide-headless.html", "guide-no-id.html",
                 "guide-cashouts.html", "guide-loans.html"):
        body = body.replace(f'href="{name}"', f'href="/{name}"')
    body = re.sub(r'href="providers/([^"]+\.docx)"',
                  r'href="/docs/providers/\1"', body)
    body = re.sub(r'href="cashouts/([^"]+\.docx)"',
                  r'href="/docs/cashouts/\1"', body)
    body = re.sub(r'href="loans/([^"]+\.docx)"',
                  r'href="/docs/loans/\1"', body)
    if toc:
        toc = toc.replace('href="guide-applications.html"',
                          'href="/guide-applications.html"')
        toc = f'<div id="toc"><strong>On this page</strong>{toc}</div>'
    return body, toc


def _source_rev(md_path: str) -> str:
    """Short content hash of the source — stable across checkouts and commits."""
    import hashlib
    with open(md_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:10]


REVIEW_DATE = "2026-12-22"   # bump when guides are reviewed


def _reviewed(md_path: str) -> str:
    """Guide review date: optional `<!-- reviewed: YYYY-MM-DD -->` else constant."""
    import re as _re
    try:
        head = open(md_path, encoding="utf-8").read(2048)
        m = _re.search(r"<!--\s*reviewed:\s*(\d{4}-\d{2}-\d{2})\s*-->", head)
        if m:
            return m.group(1)
    except OSError:
        pass
    return REVIEW_DATE


def _docx_name(md_name: str) -> str:
    base = os.path.basename(md_name).rsplit(".", 1)[0] + ".docx"
    for sub in ("cashouts/", "loans/"):
        if md_name.startswith(sub):
            return sub + base
    return base


def _related(html_name: str) -> str:
    items = []
    for _, h, _ in GUIDES:
        if h == html_name:
            continue
        title, _ = _GUIDE_DESCRIPTIONS.get(h, (h, ""))
        items.append(f'<li><a href="/{h}">{html.escape(title)}</a></li>')
    return ('<footer class="related"><strong>Related guides</strong><ul>'
            + "".join(items) + "</ul></footer>")


_LOAN_CALC = """
<h2 id="calculator">Borrowing-power calculator</h2>
<p>Rough serviceability check using the same maths as the guides: net income
minus rent minus other repayments, with the new loan tested at the assessment
rate. Estimates only.</p>
<div class="calc">
  <label>Weekly net income <input id="lc-income" type="number" min="0" value="1430" /></label>
  <label>Weekly rent / board <input id="lc-rent" type="number" min="0" value="520" /></label>
  <label>Other weekly repayments <input id="lc-debt" type="number" min="0" value="0" /></label>
  <label>Loan amount <input id="lc-amount" type="number" min="0" value="15000" /></label>
  <label>Annual rate % <input id="lc-rate" type="number" min="0" step="0.1" value="10.5" /></label>
  <label>Term (years) <input id="lc-term" type="number" min="1" max="30" value="3" /></label>
  <div id="lc-out" class="calc-out"></div>
</div>
<script>
(function () {
  var ids = ['lc-income','lc-rent','lc-debt','lc-amount','lc-rate','lc-term'];
  var out = document.getElementById('lc-out');
  function money(n) { return '$' + n.toLocaleString('en-AU', {maximumFractionDigits: 0}); }
  function calc() {
    var v = {}; ids.forEach(function (id) { v[id] = parseFloat(document.getElementById(id).value) || 0; });
    var r = v['lc-rate'] / 100 / 12, n = v['lc-term'] * 12;
    var repay = r > 0 ? v['lc-amount'] * r / (1 - Math.pow(1 + r, -n)) : v['lc-amount'] / n;
    var buffered = v['lc-amount'] * (r + 0.03 / 12) / (1 - Math.pow(1 + (r + 0.03 / 12), -n));
    var surplus = (v['lc-income'] - v['lc-rent'] - v['lc-debt']) * 52 / 12;
    var ok = surplus >= repay;
    out.innerHTML = 'Monthly repayment: <strong>' + money(repay) + '</strong> · at +3% buffer: <strong>'
      + money(buffered) + '</strong> · monthly surplus: <strong>' + money(surplus) + '</strong><br />'
      + (ok ? '<span style="color:var(--success,#16a34a)">Likely serviceable</span>'
            : '<span style="color:var(--error,#dc2626)">Shortfall of ' + money(repay - surplus) + ' / month</span>');
  }
  ids.forEach(function (id) { document.getElementById(id).addEventListener('input', calc); });
  calc();
})();
</script>
"""

_CASHOUT_CALC = """
<h2 id="calculator">Net-proceeds calculator</h2>
<p>What you keep after the method's haircut and fees.</p>
<div class="calc">
  <label>Card / balance amount ($) <input id="cc-amount" type="number" min="0" value="1000" /></label>
  <label>Fee / haircut % <input id="cc-fee" type="number" min="0" step="0.1" value="10" /></label>
  <label>Fixed fee ($) <input id="cc-fixed" type="number" min="0" step="0.5" value="0" /></label>
  <div id="cc-out" class="calc-out"></div>
</div>
<script>
(function () {
  var ids = ['cc-amount','cc-fee','cc-fixed'];
  var out = document.getElementById('cc-out');
  function money(n) { return '$' + n.toLocaleString('en-AU', {minimumFractionDigits: 2, maximumFractionDigits: 2}); }
  function calc() {
    var a = parseFloat(document.getElementById('cc-amount').value) || 0;
    var f = parseFloat(document.getElementById('cc-fee').value) || 0;
    var x = parseFloat(document.getElementById('cc-fixed').value) || 0;
    var loss = a * f / 100 + x;
    out.innerHTML = 'You receive: <strong>' + money(Math.max(0, a - loss)) + '</strong> · total cost: <strong>'
      + money(loss) + '</strong> (' + (a ? (loss / a * 100).toFixed(1) : '0.0') + '%)';
  }
  ids.forEach(function (id) { document.getElementById(id).addEventListener('input', calc); });
  calc();
})();
</script>
"""

_CALC_CSS = """
  .calc { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:10px 16px; margin:12px 0; }
  .calc label { display:flex; flex-direction:column; font-size:13px; color:var(--muted); gap:4px; }
  .calc input { background:#fff; color:var(--fg); border:1px solid var(--border); border-radius:6px; padding:6px 8px; font-size:14px; }
  .calc-out { grid-column:1/-1; font-size:15px; padding:10px 12px; border:1px solid var(--border); border-radius:8px; }
"""

_LOAN_QUIZ = """
<h2 id="eligibility">Which approval guide applies?</h2>
<p>Answer four questions to see the likely path and the guide to follow.</p>
<div class="calc">
  <label>Product
    <select id="lq-product">
      <option value="credit-card">Credit card</option>
      <option value="personal">Personal loan</option>
      <option value="car">Car loan</option>
      <option value="home">Home loan</option>
      <option value="payday">Payday loan</option>
      <option value="bnpl">BNPL</option>
    </select>
  </label>
  <label>Employment
    <select id="lq-emp">
      <option value="full">Full-time / permanent</option>
      <option value="casual">Casual</option>
      <option value="self">Self-employed</option>
      <option value="centrelink">Centrelink / other</option>
    </select>
  </label>
  <label>Credit history
    <select id="lq-credit">
      <option value="clean">Clean (no defaults)</option>
      <option value="defaults">Defaults / judgements</option>
    </select>
  </label>
  <label>Deposit / savings
    <select id="lq-deposit">
      <option value="low">Under 10%</option>
      <option value="mid">10–20%</option>
      <option value="high">20%+</option>
    </select>
  </label>
  <div id="lq-out" class="calc-out"></div>
</div>
<script>
(function () {
  var ids = ['lq-product','lq-emp','lq-credit','lq-deposit'];
  var out = document.getElementById('lq-out');
  var guide = {
    'credit-card': ['credit-card-approval.docx', 'Credit Card Approval'],
    'personal': ['personal-loan-approval.docx', 'Personal Loan Approval'],
    'car': ['car-loan-approval.docx', 'Car Loan Approval'],
    'home': ['home-loan-approval.docx', 'Home Loan Approval'],
    'payday': ['payday-loan-approval.docx', 'Payday Loan Approval'],
    'bnpl': ['bnpl-approval.docx', 'BNPL Approval']
  };
  function calc() {
    var p = document.getElementById('lq-product').value;
    var e = document.getElementById('lq-emp').value;
    var c = document.getElementById('lq-credit').value;
    var d = document.getElementById('lq-deposit').value;
    var doc = guide[p];
    var notes = [];
    if (e === 'self') notes.push('Self-employed: supply 2 years ABN + tax returns — see Self-employed / low-doc guide.');
    if (e === 'centrelink') notes.push('Centrelink income: payday and BNPL lenders accept it (up to ~50%); mainstream cards need salary.');
    if (e === 'casual') notes.push('Casual: 2+ payslips and 3 months statements; some lenders want 6–12 months history.');
    if (c === 'defaults') notes.push('Past defaults: use a non-conforming lender — see Bad credit guide.');
    if (p === 'home' && d === 'low') notes.push('Under 10% deposit: LMI applies; under 5% needs a lender that accepts it.');
    if (p === 'home' && d !== 'low') notes.push('Deposit 10–20%: LMI likely; 20%+ avoids LMI and lowers the rate.');
    if (p === 'car' && d === 'low') notes.push('Car loan: a larger deposit lowers the LVR and rate.');
    out.innerHTML = "Most relevant guide: <a href='/docs/loans/" + doc[0] + "'>" + doc[1] + '</a>'
      + (notes.length ? '<br />' + notes.join('<br />') : '<br />Standard documents: 2 payslips + 3 statements.');
  }
  ids.forEach(function (id) { document.getElementById(id).addEventListener('change', calc); });
  calc();
})();
</script>
"""

_CASHOUT_PICKER = """
<h2 id="picker">Which cashout method fits?</h2>
<p>Pick the card type, amount and how fast you need the cash.</p>
<div class="calc">
  <label>Card type
    <select id="cp-card">
      <option value="debit">Debit card</option>
      <option value="credit">Credit card</option>
      <option value="bnpl">BNPL balance</option>
      <option value="loan">Loan funds</option>
    </select>
  </label>
  <label>Amount ($) <input id="cp-amount" type="number" min="0" value="500" /></label>
  <label>Speed
    <select id="cp-speed">
      <option value="instant">Same day</option>
      <option value="fast">1–3 days</option>
      <option value="slow">Up to 2 weeks</option>
    </select>
  </label>
  <div id="cp-out" class="calc-out"></div>
</div>
<script>
(function () {
  var out = document.getElementById('cp-out');
  var methods = {
    debit: ['atm-cash-advance', 'wallet-topup-cashout', 'gift-card-resale', 'retail-arbitrage-resale'],
    credit: ['paypal-invoice-cashout', 'stripe-square-merchant-cashout', 'bill-payment-cashout', 'gift-card-resale'],
    bnpl: ['bnpl-cashout', 'gift-card-resale', 'retail-arbitrage-resale'],
    loan: ['personal-loan-cashout', 'wallet-topup-cashout']
  };
  function calc() {
    var card = document.getElementById('cp-card').value;
    var amt = parseFloat(document.getElementById('cp-amount').value) || 0;
    var speed = document.getElementById('cp-speed').value;
    var list = methods[card].slice();
    if (speed === 'instant') { list = list.filter(function (m) { return m.indexOf('atm') !== -1 || m.indexOf('wallet') !== -1 || m.indexOf('paypal') !== -1; }).concat(list); }
    var seen = {};
    list = list.filter(function (m) { if (seen[m]) return false; seen[m] = 1; return true; });
    out.innerHTML = 'Suggested order for ' + card + ' · $' + amt.toLocaleString('en-AU') + ' · ' + speed + ':<ol style="margin:6px 0 0 18px">'
      + list.slice(0, 4).map(function (m) {
        return "<li><a href='/docs/cashouts/" + m + ".docx'>" + m.replace(/-/g, ' ') + '</a></li>';
      }).join('') + '</ol>';
  }
  ['cp-card','cp-amount','cp-speed'].forEach(function (id) {
    document.getElementById(id).addEventListener('change', calc);
    document.getElementById(id).addEventListener('input', calc);
  });
  calc();
})();
</script>
"""

_GUIDE_CALCS = {
    "guide-loans.html": _LOAN_CALC + _LOAN_QUIZ,
    "guide-cashouts.html": _CASHOUT_CALC + _CASHOUT_PICKER,
}

_GUIDE_SEARCH = """
<h2>Search all guides</h2>
<p>Full-text search across every guide page.</p>
<input id="gsearch" type="search" placeholder="Search all guides (e.g. Luhn, payday, 3DS, cashout)…" aria-label="Search all guides" />
<div id="gsearch-results"></div>
<script>
(function () {
  var box = document.getElementById('gsearch'), out = document.getElementById('gsearch-results');
  if (!box || !out) return;
  var pages = __PAGES__;
  var index = null;
  function load() {
    if (index) return Promise.resolve(index);
    return Promise.all(pages.map(function (p) {
      return fetch('/' + p[0]).then(function (r) { return r.text(); }).then(function (t) {
        var doc = new DOMParser().parseFromString(t, 'text/html');
        var card = doc.getElementById('guide');
        var blocks = card ? Array.prototype.slice.call(card.querySelectorAll('h2,h3,p,li,tr')) : [];
        return { page: p[0], title: p[1], blocks: blocks.map(function (b) {
          return { id: b.id || '', text: b.textContent.replace(/\\s+/g, ' ').trim() };
        }).filter(function (b) { return b.text.length > 12; }) };
      }).catch(function () { return { page: p[0], title: p[1], blocks: [] }; });
    })).then(function (idx) { index = idx; return idx; });
  }
  var timer;
  box.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var q = box.value.trim().toLowerCase();
      if (q.length < 2) { out.innerHTML = ''; return; }
      load().then(function (idx) {
        var hits = [];
        idx.forEach(function (g) {
          g.blocks.forEach(function (b) {
            var at = b.text.toLowerCase().indexOf(q);
            if (at === -1) return;
            var s = Math.max(0, at - 60);
            var snip = (s ? '…' : '') + b.text.slice(s, at + 100) + '…';
            hits.push({ page: g.page, title: g.title, id: b.id, snip: snip, score: b.text.length });
          });
        });
        hits.sort(function (a, b) { return a.score - b.score; });
        var seen = {}, list = [];
        hits.forEach(function (h) { var k = h.page + '#' + h.id; if (!seen[k] && list.length < 20) { seen[k] = 1; list.push(h); } });
        if (!list.length) { out.innerHTML = '<p>No matches.</p>'; return; }
        out.innerHTML = '<ul>' + list.map(function (h) {
          return "<li><a href='/" + h.page + (h.id ? '#' + h.id : '') + "'>" + h.title + '</a> — ' +
            h.snip.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</li>';
        }).join('') + '</ul>';
      });
    }, 180);
  });
})();
</script>
"""


def _calc_for(html_name: str) -> str:
    if html_name in _GUIDE_CALCS:
        return _GUIDE_CALCS[html_name]
    if html_name == "guides.html":
        pages = [[h, t] for _, h, t in GUIDES]
        return _GUIDE_SEARCH.replace("__PAGES__", json.dumps(pages))
    return ""


def build():
    out = {}
    for md_name, html_name, title in GUIDES:
        md_path = os.path.join(ROOT, "docs", md_name)
        docx = _docx_name(md_name)
        with open(md_path, encoding="utf-8") as f:
            body, toc = _md_to_html(f.read())
        stamp = (f"Built from <code>docs/{md_name}</code> · "
                 f"source rev {_source_rev(md_path)} · "
                 f"Last reviewed {_reviewed(md_path)} · "
                 f'<a href="/docs/{docx}">Download Word document (.docx)</a>')
        desc = _GUIDE_DESCRIPTIONS.get(html_name, (title, ""))[1]
        body = body + _calc_for(html_name)
        page = (_HEAD.format(title=html.escape(title), desc=html.escape(desc),
                             page=html_name, stamp=stamp, toc=toc, css=_CSS,
                             calc_css=_CALC_CSS)
                + body + _related(html_name) + _TAIL)
        out[html_name] = page
    body = _guides_index() + _calc_for("guides.html")
    stamp = ('Built from <code>docs/applications/providers/*.md</code> · '
             '<a href="/guide-applications.html">Per-Provider Application Guide</a>')
    page = (_HEAD.format(title="Guides", desc="Every doc_tools guide in one place.",
                         page="guides.html", stamp=stamp, toc="", css=_CSS,
                         calc_css=_CALC_CSS) + body
            + _related("guides.html") + _TAIL)
    out["guides.html"] = page
    return out


def _guide_sources() -> list:
    """(markdown name, docx name) for every guide incl. per-provider docs."""
    out = [(md, _docx_name(md)) for md, _, _ in GUIDES]
    pdir = os.path.join(ROOT, "docs", "applications", "providers")
    for name in sorted(os.listdir(pdir)):
        if name.endswith(".md"):
            out.append((f"applications/providers/{name}", f"providers/{name[:-3]}.docx"))
    for sub in ("cashouts", "loans"):
        sdir = os.path.join(ROOT, "docs", sub)
        if os.path.isdir(sdir):
            for name in sorted(os.listdir(sdir)):
                if name.endswith(".md") and name != "overview.md":
                    out.append((f"{sub}/{name}", f"{sub}/{name[:-3]}.docx"))
    return out


def _sync_docx(check: bool) -> list:
    """Copy each guide's .docx into dist/docs/; return stale names."""
    dst_dir = os.path.join(DIST, "docs")
    stale = []
    for md_name, docx in _guide_sources():
        src = os.path.join(ROOT, "docs", os.path.splitext(md_name)[0] + ".docx")
        dst = os.path.join(dst_dir, docx)
        if not os.path.exists(src):
            stale.append(f"docs/{docx} (missing — run build_docs.py)")
            continue
        want = open(src, "rb").read()
        have = open(dst, "rb").read() if os.path.exists(dst) else b""
        if want != have:
            stale.append(f"dist/docs/{docx}")
            if not check:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(want)
    return stale


def main():
    check = "--check" in sys.argv
    pages = build()
    stale = []
    for name, content in pages.items():
        path = os.path.join(DIST, name)
        current = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        if current != content:
            stale.append(name)
            if not check:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
    stale += _sync_docx(check)
    if check:
        if stale:
            print("STALE:", ", ".join(stale))
            sys.exit(1)
        print("guides up to date")
    else:
        print("rebuilt:", ", ".join(stale) if stale else "(no changes)")


if __name__ == "__main__":
    main()
