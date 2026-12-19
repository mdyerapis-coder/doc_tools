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
    ("credit_check_guide.md", "guide-credit-check.html", "Credit Check Guide"),
    ("myvicroads_guide.md", "guide-myvicroads.html", "myVicRoads Source-ID Reference"),
    ("USAGE.md", "guide-usage.html", "Usage Guide"),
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
    <a href="/guide-applications.html">Per-provider applications</a>
    <a href="/guide-usage.html">Usage guide</a>
  </nav>
</header>
<main>
  <div class="card" id="guide">
"""

_TAIL = """
  </div>
</main>
</body>
</html>
"""

_MD_LINKS = {
    "guide-applications.html": "/guide-applications.html",
}


def _md_to_html(md_text: str) -> str:
    try:
        import markdown as _md
    except ImportError:  # pragma: no cover
        _md = None
    if _md is not None:
        body = _md.markdown(md_text, extensions=["tables", "fenced_code",
                                                 "toc"])
    else:
        body = "".join(f"<pre>{html.escape(md_text)}</pre>")
    # Bare URLs become links.
    body = re.sub(r'(?<!href=")(?<!src=")(https?://[^\s<]+)',
                  r'<a href="\1">\1</a>', body)
    # In-page links written for docs/ map to the served page name.
    body = body.replace('href="guide-applications.html"',
                        'href="/guide-applications.html"')
    return body


_APPS_DOCX = os.path.join(ROOT, "docs", "applications", "per-provider.docx")


def _docx_to_html(path: str) -> str:
    """Convert the per-provider application guide docx to page body HTML."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(path)

    def inline(t: str) -> str:
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
        return re.sub(r"(https?://[^\s<]+)", r'<a href="\1">\1</a>', t)

    blocks = []
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag.endswith("}tbl"):
            table = Table(child, doc)
            rows = []
            for ri, row in enumerate(table.rows):
                cells = [inline(c.text.strip()) for c in row.cells]
                tag = "th" if ri == 0 else "td"
                rows.append("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>")
            blocks.append("<table>" + "".join(rows) + "</table>")
        elif child.tag.endswith("}p"):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style = para.style.name if para.style else ""
            if style == "Title":
                blocks.append(f"<h1>{inline(text)}</h1>")
            elif style == "Heading 1":
                blocks.append(f"<h2>{inline(text)}</h2>")
            elif style == "Heading 2":
                blocks.append(f"<h3>{inline(text)}</h3>")
            elif style == "List Bullet" or re.match(r"^\d+\. ", text):
                blocks.append(f"<li>{inline(text)}</li>")
            else:
                blocks.append(f"<p>{inline(text)}</p>")
    merged, buf = [], []
    for b in blocks:
        if b.startswith("<li>"):
            buf.append(b)
        else:
            if buf:
                merged.append("<ul>" + "".join(buf) + "</ul>")
                buf = []
            merged.append(b)
    if buf:
        merged.append("<ul>" + "".join(buf) + "</ul>")
    return "\n".join(merged)


def build():
    out = {}
    for md_name, html_name, title in GUIDES:
        md_path = os.path.join(ROOT, "docs", md_name)
        with open(md_path, encoding="utf-8") as f:
            body = _md_to_html(f.read())
        page = _HEAD.format(title=html.escape(title)) + body + _TAIL
        out[html_name] = page
    if os.path.exists(_APPS_DOCX):
        body = _docx_to_html(_APPS_DOCX)
        out["guide-applications.html"] = (
            _HEAD.format(title="Per-Provider Application Guide") + body + _TAIL)
    return out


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
    if check:
        if stale:
            print("STALE:", ", ".join(stale))
            sys.exit(1)
        print("guides up to date")
    else:
        print("rebuilt:", ", ".join(stale) if stale else "(no changes)")


if __name__ == "__main__":
    main()
