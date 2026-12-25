#!/usr/bin/env python3
"""Build a Word document (.docx) for every guide from its markdown source.

Each guide under docs/ gets a matching .docx next to it (docs/<stem>.docx, or
docs/applications/per-provider.docx for the per-provider guide). build_guides.py
then publishes them at /docs/<stem>.docx and links them from each guide page.

Usage:  .venv/bin/python scripts/build_docs.py [--check]
"""
import hashlib
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")

# (markdown source, output docx, document title)
GUIDES = [
    ("fraud_carding_guide.md", "fraud_carding_guide.docx", "Fraud & Carding Guide"),
    ("us_fullz_guide.md", "us_fullz_guide.docx", "U.S. Fullz Guide"),
    ("headless_carding_guide.md", "headless_carding_guide.docx", "Headless Carding Guide"),
    ("no_id_methods.md", "no_id_methods.docx", "No-ID Methods Guide"),
    ("credit_check_guide.md", "credit_check_guide.docx", "Credit Check Guide"),
    ("myvicroads_guide.md", "myvicroads_guide.docx", "myVicRoads Source-ID Reference"),
    ("USAGE.md", "USAGE.docx", "Usage Guide"),
    ("applications/per-provider.md", "applications/per-provider.docx",
     "Per-Provider Application Guide"),
    ("cashouts/overview.md", "cashouts/overview.docx",
     "Australian Cashout Guides"),
    ("loans/overview.md", "loans/overview.docx",
     "Australian Loan & Card Approval Guides"),
    ("darkweb_marketplaces.md", "darkweb_marketplaces.docx",
     "Australian Darkweb Marketplaces Listing"),
    ("darkweb_encyclopedia.md", "darkweb_encyclopedia.docx",
     "Australian Carding & Fraud Encyclopedia"),
]


def _subdir_guides(subdir: str, skip: tuple = ()) -> list:
    """One document per markdown file under docs/<subdir>/."""
    d = os.path.join(DOCS, subdir)
    out = []
    for name in sorted(os.listdir(d)):
        if not name.endswith(".md") or name in skip:
            continue
        with open(os.path.join(d, name), encoding="utf-8") as f:
            first = f.readline().strip()
        title = first.lstrip("# ").strip() or name[:-3]
        out.append((f"{subdir}/{name}", f"{subdir}/{name[:-3]}.docx", title))
    return out


def all_guides() -> list:
    return (GUIDES + _subdir_guides("applications/providers")
            + _subdir_guides("cashouts", skip=("overview.md",))
            + _subdir_guides("loans", skip=("overview.md",)))

_INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def _add_runs(par, text: str) -> None:
    """Add inline-formatted runs (**bold**, `code`, [text](url)) to a paragraph."""
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
        elif part.startswith("[") and "](" in part and part.endswith(")"):
            label, url = part[1:-1].split("](", 1)
            run = par.add_run(f"{label} ({url})")
            run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x9A)
        else:
            par.add_run(part)


def _shade(par, fill: str) -> None:
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def _rule(par) -> None:
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:color"), "BBBBBB")
    pbdr.append(bottom)
    pPr.append(pbdr)


def _split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep(line: str) -> bool:
    return bool(re.match(r"^\|[\s:\-|]+\|$", line.strip()))


def _add_table(doc, rows: list) -> None:
    cols = max(len(r) for r in rows)
    tbl = doc.add_table(rows=len(rows), cols=cols)
    tbl.style = "Table Grid"
    for i, row in enumerate(rows):
        for j in range(cols):
            cell = tbl.cell(i, j)
            cell.text = ""
            par = cell.paragraphs[0]
            _add_runs(par, row[j] if j < len(row) else "")
            for run in par.runs:
                run.font.size = Pt(9.5)
                if i == 0:
                    run.bold = True
    doc.add_paragraph()


def _add_code(doc, lines: list) -> None:
    par = doc.add_paragraph()
    par.paragraph_format.left_indent = Pt(10)
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.space_after = Pt(8)
    _shade(par, "F2F4F8")
    for n, line in enumerate(lines):
        run = par.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        if n < len(lines) - 1:
            run.add_break()


def _parse(text: str, title: str, source: str) -> Document:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    doc.core_properties.title = title
    doc.core_properties.author = "doc_tools"
    rev = hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
    doc.core_properties.comments = f"Generated from docs/{source} · source rev {rev}"

    lines = text.splitlines()
    i = 0
    para_buf = []

    def flush_para():
        if para_buf:
            par = doc.add_paragraph()
            _add_runs(par, " ".join(para_buf))
            para_buf.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_para()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i].rstrip())
                i += 1
            i += 1
            _add_code(doc, code)
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and _is_sep(lines[i + 1]):
            flush_para()
            rows = [_split_row(line)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            _add_table(doc, rows)
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            flush_para()
            par = doc.add_heading(level=len(m.group(1)))
            _add_runs(par, m.group(2))
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            flush_para()
            _rule(doc.add_paragraph())
            i += 1
            continue

        if stripped.startswith(">"):
            flush_para()
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Pt(14)
            _add_runs(par, stripped.lstrip("> ").strip())
            for run in par.runs:
                run.italic = True
            i += 1
            continue

        m = re.match(r"^[-*]\s+(.*)$", stripped)
        if m:
            flush_para()
            par = doc.add_paragraph(style="List Bullet")
            _add_runs(par, m.group(1))
            i += 1
            continue

        m = re.match(r"^\d+\.\s+(.*)$", stripped)
        if m:
            flush_para()
            par = doc.add_paragraph(style="List Number")
            _add_runs(par, m.group(1))
            i += 1
            continue

        if not stripped:
            flush_para()
            i += 1
            continue

        para_buf.append(stripped)
        i += 1

    flush_para()
    return doc


def _text_of(doc) -> str:
    parts = [p.text for p in doc.paragraphs]
    for tbl in doc.tables:
        for row in tbl.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts)


# subdir prefix -> (overview md, label, guide page URL)
_SUBDIR_OVERVIEWS = {
    "cashouts/": ("cashouts/overview.md", "Australian Cashout Guides",
                  "https://doctools.llmclouds.au/guide-cashouts.html"),
    "loans/": ("loans/overview.md", "Loan & Card Approval Guides",
               "https://doctools.llmclouds.au/guide-loans.html"),
}

_PROVIDER_CHECKLIST = (
    "Same name, DOB, address and employer on every document and on the application form",
    "Salary credit on the bank statement equals net pay on the payslip",
    "Statement period covers the payslip pay dates (90 days for BNPL/payday, 12 months for Jacaranda)",
    "sample_watermark is false in manifest.json; submit the original PDFs, never scans or JPEGs",
    "Apply within 30 days of generation where the provider has a recency rule",
    "Photo ID (myVicRoads app) ready where this document says Photo ID required",
)

_PROVIDER_RELATED = (
    "Related: Per-Provider Application Guide — "
    "https://doctools.llmclouds.au/guide-applications.html · "
    "Loan & Card Approval Guides — "
    "https://doctools.llmclouds.au/guide-loans.html · "
    "Cashout Guides — https://doctools.llmclouds.au/guide-cashouts.html · "
    "Headless Carding Guide — https://doctools.llmclouds.au/guide-headless.html · "
    "myVicRoads guide — https://doctools.llmclouds.au/guide-myvicroads.html · "
    "Credit Check Guide — https://doctools.llmclouds.au/guide-credit-check.html"
)


def _add_small(doc, text: str) -> None:
    par = doc.add_paragraph()
    _add_runs(par, text)
    for run in par.runs:
        run.font.size = Pt(9)


def _add_provider_extras(doc) -> None:
    doc.add_heading("Before you submit", level=2)
    for item in _PROVIDER_CHECKLIST:
        doc.add_paragraph(item, style="List Bullet")
    _add_small(doc, _PROVIDER_RELATED)


def build():
    """Return {docx_rel_path: Document} for every guide."""
    out = {}
    for md_name, docx_name, title in all_guides():
        md_path = os.path.join(DOCS, md_name)
        with open(md_path, encoding="utf-8") as f:
            text = f.read()
        doc = _parse(text, title, md_name)
        for sub, (overview, label, url) in _SUBDIR_OVERVIEWS.items():
            if md_name.startswith(sub) and md_name != overview:
                _add_small(doc, f"Overview: {label} — {url}")
        if md_name.startswith("applications/providers/"):
            _add_provider_extras(doc)
        out[docx_name] = doc
    return out


def run():
    check = "--check" in sys.argv
    stale = []
    for rel, doc in build().items():
        path = os.path.join(DOCS, rel)
        if os.path.exists(path) and _text_of(Document(path)) == _text_of(doc):
            continue
        stale.append(rel)
        if not check:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            doc.save(path)
    if check and stale:
        print("STALE:", ", ".join(stale))
        sys.exit(1)
    print(("documents up to date" if check else
           "rebuilt: " + (", ".join(stale) if stale else "(no changes)")))


if __name__ == "__main__":
    run()
