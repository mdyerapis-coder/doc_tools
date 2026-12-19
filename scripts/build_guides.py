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
    ("credit_check_guide.md", "guide-credit-check.html", "Credit Check Guide"),
    ("myvicroads_guide.md", "guide-myvicroads.html", "myVicRoads Source-ID Reference"),
    ("USAGE.md", "guide-usage.html", "Usage Guide"),
    ("applications/per-provider.md", "guide-applications.html",
     "Per-Provider Application Guide"),
]

_HEAD = """<!doctype html>
<html lang="en-AU">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title} — doc_tools</title>
<style>
  :root {{ --bg:#0b1020; --card:#151b30; --fg:#e8ecf6; --muted:#9aa4bd; --accent:#4f8cff; --border:#2a3352; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--fg); line-height:1.6; }}
  header {{ padding:28px 24px 12px; max-width:880px; margin:0 auto; }}
  header h1 {{ margin:0 0 6px; font-size:26px; }}
  header a {{ color:var(--accent); text-decoration:none; font-size:14px; }}
  header a:hover {{ text-decoration:underline; }}
  main {{ max-width:880px; margin:0 auto; padding:12px 24px 60px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:22px 26px; margin-bottom:18px; overflow-x:auto; }}
  h1,h2,h3 {{ line-height:1.3; }}
  h2 {{ font-size:20px; margin:26px 0 10px; color:var(--accent); }}
  h3 {{ font-size:16px; margin:20px 0 8px; }}
  p {{ margin:10px 0; }}
  ul {{ margin:10px 0; padding-left:22px; }}
  li {{ margin:5px 0; }}
  code {{ background:#0d1226; border:1px solid var(--border); border-radius:5px; padding:1px 6px; font-size:13px; }}
  pre {{ background:#0d1226; border:1px solid var(--border); border-radius:10px; padding:14px 16px; overflow-x:auto; }}
  pre code {{ background:none; border:0; padding:0; }}
  table {{ border-collapse:collapse; width:100%; margin:14px 0; font-size:14px; }}
  th,td {{ border:1px solid var(--border); padding:8px 10px; text-align:left; vertical-align:top; }}
  th {{ background:#1b2340; }}
  blockquote {{ border-left:3px solid var(--accent); margin:14px 0; padding:6px 16px; color:var(--muted); }}
  hr {{ border:0; border-top:1px solid var(--border); margin:26px 0; }}
  a {{ color:var(--accent); }}
  .stamp {{ color:var(--muted); font-size:12px; margin-top:10px; }}
  #guide-filter {{ width:100%; max-width:420px; margin:0 0 18px; padding:9px 12px;
                   border-radius:8px; border:1px solid var(--border); background:#0d1226;
                   color:var(--fg); font-size:14px; }}
  #toc {{ border:1px solid var(--border); border-radius:10px; padding:12px 18px; margin:0 0 20px; background:#0d1226; }}
  #toc ul {{ margin:4px 0; padding-left:18px; }} #toc li {{ margin:2px 0; }}
  .hidden-by-filter {{ display:none; }}
  img {{ max-width:100%; height:auto; border-radius:6px; }}
</style>
</head>
<body>
<header>
  <a href="/">&#8592; Back to doc_tools</a>
  <nav style="margin-top:8px;display:flex;flex-wrap:wrap;gap:16px">
    <a href="/pipeline.html">Pipeline form</a>
    <a href="/guide.html">Fraud &amp; Carding Guide</a>
    <a href="/guide-credit-check.html">Credit check guide</a>
    <a href="/guide-myvicroads.html">MyVicRoads guide</a>
    <a href="/guide-us-fullz.html">U.S. Fullz guide</a>
    <a href="/guide-applications.html">Per-provider applications</a>
    <a href="/guide-usage.html">Usage guide</a>
  </nav>
  <div class="stamp">{stamp}</div>
</header>
<main>
  <input id="guide-filter" type="search" placeholder="Filter this guide (type a word or field name)…" aria-label="Filter guide" />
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
  box.addEventListener('input', function () {
    var q = box.value.trim().toLowerCase();
    blocks.forEach(function (el) {
      var hit = !q || el.textContent.toLowerCase().indexOf(q) !== -1;
      el.classList.toggle('hidden-by-filter', !hit);
    });
  });
})();
</script>
</body>
</html>
"""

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
                 "guide-us-fullz.html"):
        body = body.replace(f'href="{name}"', f'href="/{name}"')
    body = re.sub(r'href="providers/([^"]+\.docx)"',
                  r'href="/docs/providers/\1"', body)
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
    return os.path.basename(md_name).rsplit(".", 1)[0] + ".docx"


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
        page = (_HEAD.format(title=html.escape(title), stamp=stamp, toc=toc)
                + body + _TAIL)
        out[html_name] = page
    return out


def _guide_sources() -> list:
    """(markdown name, docx name) for every guide incl. per-provider docs."""
    out = [(md, _docx_name(md)) for md, _, _ in GUIDES]
    pdir = os.path.join(ROOT, "docs", "applications", "providers")
    for name in sorted(os.listdir(pdir)):
        if name.endswith(".md"):
            out.append((f"applications/providers/{name}", f"providers/{name[:-3]}.docx"))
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
