#!/usr/bin/env python3
"""Build the guide HTML pages from their markdown sources (docs/*.md).

Guides are edited as markdown; this regenerates the static pages under
app/frontend/dist/ so the two can never drift. Run after editing a guide, and
the pytest suite asserts the pages are current.

Usage:  .venv/bin/python scripts/build_guides.py [--check]
"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "app", "frontend", "dist")

GUIDES = [
    ("fraud_carding_guide.md", "guide.html", "Fraud & Carding Guide"),
    ("us_fullz_guide.md", "guide-us-fullz.html", "U.S. Fullz Guide"),
    ("headless_carding_guide.md", "guide-headless.html", "Headless Carding Guide"),
    ("credit_check_guide.md", "guide-credit-check.html", "Credit Check Guide"),
    ("myvicroads_guide.md", "guide-myvicroads.html", "myVicRoads Source-ID Reference"),
    ("USAGE.md", "guide-usage.html", "Usage Guide"),
    ("applications/per-provider.md", "guide-applications.html",
     "Per-Provider Application Guide"),
    ("cashouts/overview.md", "guide-cashouts.html", "Cashout Guides"),
    ("loans/overview.md", "guide-loans.html", "Loan & Card Approval Guides"),
]

_CSS = """  :root { --bg:#0b1020; --card:#151b30; --fg:#e8ecf6; --muted:#9aa4bd; --accent:#4f8cff; --border:#2a3352; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--fg); line-height:1.6; }
  header { padding:28px 24px 12px; max-width:880px; margin:0 auto; }
  header h1 { margin:0 0 6px; font-size:26px; }
  header a { color:var(--accent); text-decoration:none; font-size:14px; }
  header a:hover { text-decoration:underline; }
  main { max-width:880px; margin:0 auto; padding:12px 24px 60px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:22px 26px; margin-bottom:18px; overflow-x:auto; }
  h1,h2,h3 { line-height:1.3; }
  h2 { font-size:20px; margin:26px 0 10px; color:var(--accent); }
  h3 { font-size:16px; margin:20px 0 8px; }
  p { margin:10px 0; }
  ul { margin:10px 0; padding-left:22px; }
  li { margin:5px 0; }
  code { background:#0d1226; border:1px solid var(--border); border-radius:5px; padding:1px 6px; font-size:13px; }
  pre { background:#0d1226; border:1px solid var(--border); border-radius:10px; padding:14px 16px; overflow-x:auto; }
  pre code { background:none; border:0; padding:0; }
  table { border-collapse:collapse; width:100%; margin:14px 0; font-size:14px; }
  th,td { border:1px solid var(--border); padding:8px 10px; text-align:left; vertical-align:top; }
  th { background:#1b2340; }
  blockquote { border-left:3px solid var(--accent); margin:14px 0; padding:6px 16px; color:var(--muted); }
  hr { border:0; border-top:1px solid var(--border); margin:26px 0; }
  a { color:var(--accent); }
  .stamp { color:var(--muted); font-size:12px; margin-top:10px; }
  #guide-filter { width:100%; max-width:420px; margin:0 0 18px; padding:9px 12px;
                   border-radius:8px; border:1px solid var(--border); background:#0d1226;
                   color:var(--fg); font-size:14px; }
  #toc { border:1px solid var(--border); border-radius:10px; padding:12px 18px; margin:0 0 20px; background:#0d1226; }
  #toc ul { margin:4px 0; padding-left:18px; } #toc li { margin:2px 0; }
  .hidden-by-filter { display:none; }
  img { max-width:100%; height:auto; border-radius:6px; }
  .guide-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin:16px 0; }
  .guide-card { border:1px solid var(--border); border-radius:10px; padding:14px 16px; background:#0d1226; }
  .guide-card p { margin:6px 0 10px; color:var(--muted); font-size:14px; }
  .guide-card .docx { font-size:13px; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 18px; }
  .chips button { background:#0d1226; color:var(--fg); border:1px solid var(--border); border-radius:999px; padding:6px 12px; font-size:13px; cursor:pointer; }
  .chips button.on { background:var(--accent); border-color:var(--accent); color:#fff; }
  .hidden-by-filter, .chip-hidden { display:none; }
  .related { max-width:880px; margin:0 auto 40px; padding:0 24px; }
  .related ul { list-style:none; padding:0; display:flex; flex-wrap:wrap; gap:10px 18px; }
  .related a { font-size:14px; }
  .top { font-size:12px; margin-left:12px; }
  h2, h3 { scroll-margin-top:16px; }
  a:focus-visible, button:focus-visible, input:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  @media (prefers-color-scheme: light) {
    :root { --bg:#ffffff; --card:#ffffff; --fg:#111827; --muted:#4b5563; --accent:#1d4ed8; --border:#d1d5db; }
    code, pre, #toc, #guide-filter, .guide-card, .chips button { background:#f3f4f6; }
    th { background:#e5e7eb; }
  }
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
<style>
{css}</style>
</head>
<body>
<header>
  <a href="/">&#8592; Back to doc_tools</a>
  <a class="top" href="#guide">&#8593; Skip to content</a>
  <nav style="margin-top:8px;display:flex;flex-wrap:wrap;gap:16px">
    <a href="/guides.html">All guides</a>
    <a href="/pipeline.html">Pipeline form</a>
    <a href="/guide.html">Fraud &amp; Carding Guide</a>
    <a href="/guide-credit-check.html">Credit check guide</a>
    <a href="/guide-myvicroads.html">MyVicRoads guide</a>
    <a href="/guide-us-fullz.html">U.S. Fullz guide</a>
    <a href="/guide-headless.html">Headless carding guide</a>
    <a href="/guide-applications.html">Per-provider applications</a>
    <a href="/guide-cashouts.html">Cashout guides</a>
    <a href="/guide-loans.html">Loan &amp; card approval guides</a>
    <a href="/guide-usage.html">Usage guide</a>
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
                 "guide-us-fullz.html", "guide-headless.html",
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


def build():
    out = {}
    for md_name, html_name, title in GUIDES:
        md_path = os.path.join(ROOT, "docs", md_name)
        docx = _docx_name(md_name)
        with open(md_path, encoding="utf-8") as f:
            body, toc = _md_to_html(f.read())
        stamp = (f"Built from <code>docs/{md_name}</code> · "
                 f"source rev {_source_rev(md_path)} · "
                 f'<a href="/docs/{docx}">Download Word document (.docx)</a>')
        page = (_HEAD.format(title=html.escape(title), stamp=stamp, toc=toc, css=_CSS)
                + body + _related(html_name) + _TAIL)
        out[html_name] = page
    body = _guides_index()
    stamp = ('Built from <code>docs/applications/providers/*.md</code> · '
             '<a href="/guide-applications.html">Per-Provider Application Guide</a>')
    page = (_HEAD.format(title="Guides", stamp=stamp, toc="", css=_CSS) + body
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
