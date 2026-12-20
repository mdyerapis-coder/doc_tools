"""Shared PDF concerns: embedded fonts, SAMPLE watermark, document metadata.

Imported by every generator at module load. Liberation Sans is metrically
compatible with Arial/Helvetica and is embedded as a subset, so generated
PDFs no longer rely on the unembedded base-14 Helvetica fonts.
"""

import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors

_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _register_fonts():
    faces = {
        "Helvetica": "LiberationSans-Regular.ttf",
        "Helvetica-Bold": "LiberationSans-Bold.ttf",
        "Helvetica-Oblique": "LiberationSans-Italic.ttf",
        "Helvetica-BoldOblique": "LiberationSans-BoldItalic.ttf",
        "Serif": "LiberationSerif-Regular.ttf",
        "Serif-Bold": "LiberationSerif-Bold.ttf",
    }
    for name, filename in faces.items():
        path = os.path.join(_FONT_DIR, filename)
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
            except Exception:
                pass   # fall back to base-14 if registration fails


_register_fonts()


def set_metadata(c, title: str = "", author: str = "", subject: str = ""):
    """Explicit producer/creator — never leak the library default."""
    c.setProducer("doc_tools")
    c.setCreator("doc_tools")
    if title:
        c.setTitle(title)
    if author:
        c.setAuthor(author)
    if subject:
        c.setSubject(subject)


def make_page_drawer(cfg: dict):
    """Return an onPage callback rendering the configured page furniture."""
    def _draw(c, doc):
        draw_page(c, doc, cfg)
    return _draw


def draw_page(c, doc, cfg: dict):
    """Full first/later-page furniture: metadata, watermark, header, footer."""
    set_metadata(c, cfg.get("doc_title", ""), cfg.get("author", ""),
                 cfg.get("subject", ""))
    apply_watermark(c, cfg["W"], cfg["H"], cfg.get("watermark", False),
                    cfg.get("watermark_text", "SAMPLE"))
    c.saveState()
    draw_header(c, cfg["W"], cfg["H"], cfg)
    draw_footer(c, cfg["W"], cfg["bot_m"], cfg["footer_text"], doc.page,
                rule_off=cfg.get("rule_off", 4.0),
                text_off=cfg.get("text_off", 8.0),
                font_size=cfg.get("footer_font", 7.0))
    c.restoreState()


def draw_header(c, W: float, H: float, cfg: dict):
    """Wordmark + accent underline, identity lines left, title + metadata
    right, and a hairline rule beneath. Shared by all statement generators."""
    from reportlab.lib.units import mm
    side = 15 * mm
    wordmark = cfg["wordmark"]
    accent = cfg.get("accent", "#1e293b")
    head_h = cfg.get("head_h", 24) * mm

    c.setFillColor(colors.HexColor("#111111"))
    c.setFont("Helvetica-Bold", 17)
    c.drawString(side, H - 12 * mm, wordmark)
    c.setStrokeColor(colors.HexColor(accent))
    c.setLineWidth(1.2)
    c.line(side, H - 13.6 * mm,
           side + c.stringWidth(wordmark, "Helvetica-Bold", 17), H - 13.6 * mm)

    c.setFillColor(colors.HexColor("#444444"))
    c.setFont("Helvetica", 8.5)
    for i, line in enumerate(cfg.get("left_lines", [])):
        c.drawString(side, H - 17.5 * mm - i * 4 * mm, line)

    c.setFillColor(colors.HexColor("#111111"))
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(W - side, H - 12 * mm, cfg["title"])
    c.setFillColor(colors.HexColor("#444444"))
    c.setFont("Helvetica", 8.5)
    for i, line in enumerate(cfg.get("right_lines", [])):
        c.drawRightString(W - side, H - 16.5 * mm - i * 4 * mm, line)

    c.setStrokeColor(colors.HexColor("#BBBBBB"))
    c.setLineWidth(0.8)
    c.line(side, H - head_h, W - side, H - head_h)


def draw_footer(c, W: float, bot_m: float, left_text: str, page: int,
                rule_off: float = 4.0, text_off: float = 8.0,
                font_size: float = 7.0):
    """Fine-print footer rule + left attribution + right page number."""
    from reportlab.lib.units import mm
    c.setStrokeColor(colors.HexColor("#DDDDDD"))
    c.setLineWidth(0.6)
    c.line(15 * mm, bot_m - rule_off * mm, W - 15 * mm, bot_m - rule_off * mm)
    c.setFillColor(colors.HexColor("#444444"))
    c.setFont("Helvetica", font_size)
    page_text = f"Page {page}"
    avail = (W - 30 * mm) - c.stringWidth(page_text, "Helvetica", font_size) - 4 * mm
    txt = left_text
    while txt and c.stringWidth(txt, "Helvetica", font_size) > avail:
        txt = txt[:-2] + "…" if len(txt) > 2 else ""
    c.drawString(15 * mm, bot_m - text_off * mm, txt)
    c.drawRightString(W - 15 * mm, bot_m - text_off * mm, page_text)


def apply_watermark(c, W: float, H: float, enabled: bool, text: str = "SAMPLE"):
    """Faint diagonal watermark behind the page content (before any drawing)."""
    if not enabled:
        return
    c.saveState()
    try:
        c.setFillColor(colors.HexColor("#E8E8E8"))
        c.setFont("Helvetica-Bold", 96 if len(text) <= 8 else 64)
        c.translate(W / 2, H / 2)
        c.rotate(45)
        c.drawCentredString(0, 0, text)
    finally:
        c.restoreState()
