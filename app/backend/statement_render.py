"""Per-bank account statement renderers modelled on genuine Australian bank
statements (Westpac, CommBank, ANZ, NAB, ING, Bendigo/Up).

Each renderer reproduces the bank's real structure and typography measured from
the genuine reference: page margins, letterhead, holder block, balance summary
wording/notation, transaction table columns, date formats, opening-row wording,
amount/balance notation, sub-lines and footer legal line.
"""
import html
import io
import os
from functools import partial
import zlib
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

import pdf_common

W, H = A4
SIDE_M = 15 * mm
BOT_M = 16 * mm
INK = colors.HexColor("#111111")
INK_SOFT = colors.HexColor("#444444")
RULE = colors.HexColor("#BBBBBB")
RULE_LT = colors.HexColor("#DDDDDD")

BODY = 9.5
SUB = 8.5
SMALL = 8.0
HEAD = 11.5

_ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# Exact colours measured from the genuine ANZ and Up/Bendigo statements.
_ANZ_BLUE = colors.HexColor("#0090bd")
_ANZ_SKY = colors.HexColor("#35a1d7")
_ANZ_CYAN = colors.HexColor("#0692ce")
_ANZ_BAND = colors.HexColor("#EBF3F9")
_UP_INK = colors.HexColor("#242430")
_UP_MUTED = colors.HexColor("#77777d")
_UP_GREEN = colors.HexColor("#00bb83")
_UP_GREY = colors.HexColor("#F3F3F3")
_UP_RULE = colors.HexColor("#E9E8E8")


def _casset(name):
    path = os.path.join(_ASSET_DIR, name)
    return path if os.path.exists(path) else None


def _cimg(c, H, name, x0, y0, x1, y1):
    """Draw an asset image at a top-down bounding box (pt)."""
    path = _casset(name)
    if path:
        c.drawImage(path, x0, H - y1, width=x1 - x0, height=y1 - y0,
                    mask="auto", preserveAspectRatio=False)


def _ct(c, H, x, origin_y, text, size, font="Helvetica", color=INK,
        align="left"):
    """Canvas text at a top-down baseline origin matching the reference bbox."""
    if text is None or text == "":
        return
    c.setFont(font, size)
    c.setFillColor(color)
    y = H - origin_y
    if align == "right":
        c.drawRightString(x, y, str(text))
    elif align == "center":
        c.drawCentredString(x, y, str(text))
    else:
        c.drawString(x, y, str(text))


def _cfit(c, text, font, size, max_w):
    """Truncate text with an ellipsis so it fits max_w points."""
    text = str(text or "")
    if c.stringWidth(text, font, size) <= max_w:
        return text
    while text and c.stringWidth(text + "…", font, size) > max_w:
        text = text[:-1]
    return text + "…"


def _ordinal_day(d):
    n = d.day
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{d.strftime('%A')}, {n}{suffix} {d.strftime('%b')}"


def _split_address(addr):
    """Split an Australian address into (street, suburb/state/postcode)."""
    addr = (addr or "").strip()
    if not addr:
        return "", ""
    parts = [p.strip() for p in addr.split(",") if p.strip()]
    if len(parts) >= 2:
        return parts[0], ", ".join(parts[1:])
    return addr, ""


# ── helpers ───────────────────────────────────────────────────────────────────
def _esc(s) -> str:
    return html.escape(str(s or ""), quote=False)


def _p(text, size=BODY, bold=False, italic=False, align=TA_LEFT,
       color=INK, indent=0, leading=None):
    name = "Helvetica-Bold" if bold else (
        "Helvetica-Oblique" if italic else "Helvetica")
    st = ParagraphStyle("s", fontName=name, fontSize=size,
                        leading=leading or size * 1.22, textColor=color,
                        alignment=align, leftIndent=indent)
    return Paragraph(text, st)


def _pe(text, size=BODY, bold=False, italic=False, align=TA_LEFT,
        color=INK, indent=0, leading=None):
    return _p(_esc(text), size, bold, italic, align, color, indent, leading)


def _dt(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def _dmy(iso):
    d = _dt(iso)
    return d.strftime("%d/%m/%Y") if d else iso


def _dmy2(iso):
    d = _dt(iso)
    return d.strftime("%d/%m/%y") if d else iso



def _long(iso):
    d = _dt(iso)
    return f"{d.day} {d.strftime('%B')} {d.year}" if d else iso


def _m(v):
    return f"{abs(v):,.2f}"


def _md(v):
    return f"${v:,.2f}"


def _enrich(rows):
    out = []
    for r in rows:
        amt = float(r.get("amount", 0))
        is_inc = r.get("type") == "income"
        name = r.get("name") or "Unknown"
        cp = r.get("counterparty") or name
        receipt = 100000 + zlib.crc32(
            f"{r.get('date','')}{name}{amt}".encode()) % 900000
        eff = ""
        d = _dt(r.get("date", ""))
        if d:
            eff = (d - timedelta(days=1)).strftime("%d/%m/%y")
        out.append(dict(date=r.get("date", ""), name=name, cp=cp,
                        method=r.get("method", "card"), amount=amt,
                        income=is_inc, receipt=receipt, eff=eff))
    return out


def _table(data, widths, extra=None, repeat=True, pad=3.5):
    t = Table(data, colWidths=widths, repeatRows=1 if repeat else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]
    if extra:
        style += extra
    t.setStyle(TableStyle(style))
    return t


def _footer_left(bank, extra=""):
    abn = bank.get("abn", "")
    name = bank.get("full_name") or bank.get("name", "Bank")
    base = f"{name}" + (f" ABN {abn}" if abn else "")
    return f"{base}{('   ' + extra) if extra else ''}"


def _build(story, bank, footer_left, doc_title, ctx, right_fmt=None,
           top_mm=16, left_mm=15):
    buf = io.BytesIO()

    def _on(c, doc):
        pdf_common.set_metadata(c, doc_title, bank.get("full_name", ""),
                                "Account Statement")
        pdf_common.apply_watermark(c, W, H, ctx["watermark"],
                                   ctx["watermark_text"])
        c.saveState()
        c.setStrokeColor(RULE_LT)
        c.setLineWidth(0.6)
        c.line(left_mm * mm, BOT_M - 3 * mm, W - left_mm * mm, BOT_M - 3 * mm)
        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 7)
        right = (right_fmt(doc.page) if right_fmt else f"Page {doc.page}")
        avail = (W - 2 * left_mm * mm) - c.stringWidth(right, "Helvetica", 7) - 4 * mm
        txt = footer_left
        while txt and c.stringWidth(txt, "Helvetica", 7) > avail:
            txt = txt[:-2] + "…" if len(txt) > 2 else ""
        c.drawString(left_mm * mm, BOT_M - 7 * mm, txt)
        c.drawRightString(W - left_mm * mm, BOT_M - 7 * mm, right)
        c.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=left_mm * mm, rightMargin=left_mm * mm,
        topMargin=top_mm * mm, bottomMargin=BOT_M + 6 * mm,
        title=doc_title or f"{bank['name']} Account Statement",
        author=bank.get("full_name", ""), subject="Account Statement")
    doc.build(story, onFirstPage=_on, onLaterPages=_on)
    return buf.getvalue()


def _hdr(text, right=False):
    return _pe(text, 8.5, bold=True, align=TA_RIGHT if right else TA_LEFT,
               color=INK)


def _two_col(left, right, usable, left_frac=0.5, pad=0):
    t = Table([[left, right]], colWidths=[usable * left_frac,
                                          usable * (1 - left_frac)])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


def _lines_anz(it):
    if it["income"]:
        return ["ANZ INTERNET BANKING TRANSFER", it["cp"]]
    if it["method"] == "card":
        return [f"VISA PURCHASE {it['name']}"[:48], it["cp"]]
    return [f"ANZ MOBILE BANKING PAYMENT {it['receipt']}", f"TO {it['cp']}"]


def _lines_westpac(it):
    cp = it["cp"] or it["name"]
    if it["income"]:
        return [f"Deposit-Salary {cp}"[:50], cp]
    if it["method"] == "card":
        return [f"Debit Card Purchase {it['name']} {cp}"[:50], cp]
    return [f"Payment By Authority To {cp}"[:50], cp]


def _lines_cba(it):
    cp = it.get("cp") or it["name"]
    sub = "CommBank App m"
    if it["income"]:
        return [f"Transfer from {cp}"[:60]]
    if it["method"] == "card":
        return [f"Card Purchase {it['name']} {cp}"[:60], sub]
    if it["method"] == "bpay":
        return [f"BPAY {it['name']} {cp}"[:60], sub]
    return [f"Transfer to {cp}"[:60], sub]


def _lines_nab(it):
    if it["income"]:
        return [f"Deposit {it['cp']}"[:52], it["cp"]]
    if it["method"] == "card":
        return [f"Visa Purchase {it['name']}"[:52], it["cp"]]
    return [f"Internet Transfer {it['name']}"[:52], it["cp"]]


def _lines_ing(it):
    cp = it["cp"] or it["name"]
    if it["income"]:
        return [f"Direct Credit - Receipt {it['receipt']}", f"From {cp}",
                f"Effective {it['eff']}"]
    if it["method"] == "card":
        return [f"Visa Purchase - Receipt {it['receipt']}", cp,
                f"Date {it['eff']} Card {it['card']}"]
    return [f"Internal Transfer - Receipt {it['receipt']}", cp]


_LINE_BUILDERS = {"anz": _lines_anz, "westpac": _lines_westpac,
                  "cba": _lines_cba, "nab": _lines_nab, "ing": _lines_ing}


def _card_lines(it, bank_key):
    """Description sub-lines matching the bank's genuine transaction layout."""
    fn = _LINE_BUILDERS.get(bank_key)
    return fn(it) if fn else [it["name"][:52], it["cp"]]


def _render_ctx(ctx):
    return ctx["bank"], ctx["items"], W - 2 * SIDE_M








# ── NAB ───────────────────────────────────────────────────────────────────────

# ── CommBank ──────────────────────────────────────────────────────────────────

# ── ANZ ───────────────────────────────────────────────────────────────────────
def _anz_at_a_glance(c, ctx):
    """Page 1 of the genuine ANZ Access Advantage statement (A4)."""
    H = 842.6
    num = ctx["stmt_no"].lstrip("ST").lstrip("0") or "1"
    _cimg(c, H, "anz_summary_bg.png", 295.1, 360.5, 567.2, 581.5)
    c.setFillColor(_ANZ_CYAN)
    c.rect(41.8, H - 590.2, 569.0 - 41.8, 1.4, stroke=0, fill=1)
    c.setFillColor(_ANZ_BAND)
    c.roundRect(43.2, H - 770.6, 567.6 - 43.2, 770.6 - 699.6, 4, stroke=0, fill=1)
    c.setFillColor(_ANZ_BAND)
    c.setStrokeColor(colors.white)
    c.setLineWidth(1.5)
    c.circle(307.4, H - 734.6, 15.6, stroke=1, fill=1)
    _cimg(c, H, "anz_logo.png", 452.9, 51.1, 573.6, 91.1)
    _cimg(c, H, "anz_icon_phone.png", 427.4, 713.4, 444.4, 730.4)
    _cimg(c, H, "anz_icon_laptop.png", 167.4, 718.8, 192.5, 734.6)

    _ct(c, H, 567.6, 109.0, "ANZ ACCESS ADVANTAGE STATEMENT", 19,
        "Helvetica-Bold", _ANZ_BLUE, "right")
    _ct(c, H, 567.8, 123.0, f"STATEMENT NUMBER {num}", 11, "Helvetica",
        _ANZ_SKY, "right")
    _ct(c, H, 567.6, 133.0,
        f"{_long(ctx['period_start']).upper()} TO "
        f"{_long(ctx['period_end']).upper()}", 8, "Helvetica", _ANZ_SKY, "right")

    street, locality = _split_address(ctx.get("account_address", ""))
    _ct(c, H, 97.0, 189.4, ctx.get("account_name") or "Account Holder", 9)
    if street:
        _ct(c, H, 97.0, 199.7, street, 10)
    if locality:
        _ct(c, H, 97.0, 210.0, locality, 9)

    _ct(c, H, 43.2, 344.4, "WELCOME TO YOUR ANZ ACCOUNT AT A GLANCE", 14,
        "Helvetica-Bold", _ANZ_BLUE)
    _ct(c, H, 43.8, 367.8, "Account Details", 8)
    _ct(c, H, 43.8, 390.0, ctx.get("account_name") or "Account Holder", 12)
    _ct(c, H, 43.8, 416.2, "Branch Number (BSB)", 8)
    _ct(c, H, 43.8, 436.6, ctx.get("bsb", ""), 12)
    _ct(c, H, 43.8, 462.8, "Account Number", 8)
    _ct(c, H, 43.8, 475.6, ctx.get("account_number", ""), 12)

    # Balance summary (blue panel)
    _ct(c, H, 395.2, 378.8, "Opening Balance:", 9)
    _ct(c, H, 373.6, 403.6, "$", 11.6, color=_ANZ_CYAN)
    _ct(c, H, 488.3, 405.2, f"{ctx['opening']:,.2f}".replace(",", ""), 26,
        "Helvetica-Bold", _ANZ_CYAN, "right")
    _ct(c, H, 401.0, 429.4, "Total Deposits:", 9)
    _ct(c, H, 388.0, 450.4, "$", 11.6, color=_ANZ_CYAN)
    _ct(c, H, 473.8, 452.0, f"{ctx['credits']:,.2f}".replace(",", ""), 22,
        "Helvetica-Bold", _ANZ_CYAN, "right")
    _ct(c, H, 394.0, 479.0, "Total Withdrawals:", 9)
    _ct(c, H, 385.0, 500.0, "$", 11.6, color=_ANZ_CYAN)
    _ct(c, H, 477.0, 501.6, f"{ctx['debits']:,.2f}", 22,
        "Helvetica-Bold", _ANZ_CYAN, "right")
    _ct(c, H, 397.2, 533.0, "Closing Balance:", 9, color=colors.white)
    _ct(c, H, 364.4, 560.2, "$", 15.6, color=colors.white)
    _ct(c, H, 497.8, 561.2, f"{ctx['closing']:,.2f}", 28,
        "Helvetica-Bold", colors.white, "right")

    _ct(c, H, 43.2, 694.0, "NEED TO GET IN TOUCH?", 10, "Helvetica-Bold",
        _ANZ_CYAN)
    _ct(c, H, 127.0, 750.4, "ANZ Internet banking", 10)
    _ct(c, H, 155.4, 761.8, "anz.com", 10)
    _ct(c, H, 300.6, 738.4, "OR", 11, "Helvetica-Bold")
    _ct(c, H, 397.6, 739.8, "Enquiries: 13 13 14", 9)
    _ct(c, H, 373.0, 750.0, "Lost/Stolen Card: 1800 033 844", 9)
    _ct(c, H, 44.6, 775.8,
        "Australia and New Zealand Banking Group Limited (ANZ) ABN 11 005 357 "
        "522. AFSL 234527. Aust. Credit License No. 234527.", 5.6, color=_ANZ_CYAN)
    _ct(c, H, 44.6, 783.8, "RTBSP04I_MAIL", 6.6)
    c.saveState()
    c.translate(581.1, H - 760.2)
    c.rotate(-90)
    c.setFont("Helvetica", 5)
    c.setFillColor(INK)
    c.drawString(0, 0, "XPRCAP0021-18032111214")
    c.restoreState()


def _anz_txn_header(c, ctx, H):
    num = ctx["stmt_no"].lstrip("ST").lstrip("0") or "1"
    _ct(c, H, 43.2, 58, "ANZ ACCESS ADVANTAGE STATEMENT", 14, "Helvetica-Bold",
        _ANZ_BLUE)
    _ct(c, H, 567.8, 58, f"STATEMENT NUMBER {num}", 9, "Helvetica", _ANZ_SKY,
        "right")
    _ct(c, H, 567.6, 70,
        f"{_long(ctx['period_start']).upper()} TO "
        f"{_long(ctx['period_end']).upper()}", 8, "Helvetica", _ANZ_SKY, "right")
    _ct(c, H, 43.2, 102, ctx.get("account_name") or "Account Holder", 10,
        "Helvetica-Bold")
    _ct(c, H, 43.2, 116,
        f"BSB {ctx.get('bsb', '')}   Account {ctx.get('account_number', '')}",
        8, color=INK_SOFT)
    c.setFillColor(_ANZ_CYAN)
    c.rect(41.8, H - 130.0, 527.2, 1.4, stroke=0, fill=1)
    _ct(c, H, 43.2, 150, "Transaction Details", 12, "Helvetica-Bold")
    _ct(c, H, 43.2, 164, "Please retain this statement for taxation purposes",
        8, color=INK_SOFT)
    y = 190
    _ct(c, H, 43.2, y, "Date", 8.5, "Helvetica-Bold")
    _ct(c, H, 110.0, y, "Transaction Details", 8.5, "Helvetica-Bold")
    _ct(c, H, 400.0, y, "Withdrawals ($)", 8.5, "Helvetica-Bold", align="right")
    _ct(c, H, 470.0, y, "Deposits ($)", 8.5, "Helvetica-Bold", align="right")
    _ct(c, H, 555.0, y, "Balance ($)", 8.5, "Helvetica-Bold", align="right")
    c.setStrokeColor(INK)
    c.setLineWidth(0.6)
    c.line(43.2, H - y - 4, 555.0, H - y - 4)
    return y + 16


def _draw_footer(c, H, entries, rule):
    """Draw a footer rule and (x, y, text, size, color, align) entries."""
    if rule:
        x0, x1, y, color, width = rule
        c.setStrokeColor(color)
        c.setLineWidth(width)
        c.line(x0, H - y, x1, H - y)
    for x, y, text, size, color, align in entries:
        _ct(c, H, x, y, text, size, color=color, align=align)


def _anz_footer(c, H, page_no):
    _draw_footer(c, H, [
        (43.2, 818,
         "ANZ account statement   ABN 11 005 357 522   AFSL 234527",
         6.5, INK_SOFT, "left"),
        (567.6, 818, f"Page {page_no}", 6.5, INK_SOFT, "right"),
    ], (43.2, 567.6, 806, RULE_LT, 0.6))


def _nab_footer(c, H, ctx, page_no, total):
    stmt = ctx["stmt_no"].lstrip("ST").lstrip("0") or "1"
    _draw_footer(c, H, [
        (35.5, 811.8, f"Statement number {stmt}", 8.5, INK, "left"),
        (146.1, 811.8,
         "National Australia Bank Limited ABN 12 004 044 937 AFSL and "
         "Australian Credit Licence 230686", 8, INK, "left"),
        (560.0, 811.8, f"Page {page_no} of {total}", 8, INK, "right"),
    ], (41.1, 561.2, 797.7, INK, 0.7))


def _render_anz(ctx):
    H = 842.6
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(595.8, 842.6))
    pdf_common.set_metadata(c, ctx.get("doc_title", ""),
                            ctx["bank"].get("full_name", ""),
                            "Account Statement")
    pdf_common.apply_watermark(c, 595.8, 842.6, ctx.get("watermark", False),
                               ctx.get("watermark_text", "SAMPLE"))
    _anz_at_a_glance(c, ctx)
    c.showPage()

    items = ctx["items"]
    bal = ctx["opening"]
    page_no = 2
    y = _anz_txn_header(c, ctx, H)
    _ct(c, H, 110.0, y, "OPENING BALANCE", 8.5, "Helvetica-Bold")
    _ct(c, H, 555.0, y, _m(bal), 8.5, align="right")
    y += 14
    for it in items:
        sub = _card_lines(it, "anz")
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        row_h = 12 + 10 * len(sub) + 3
        if y + row_h > H - 46:
            _anz_footer(c, H, page_no)
            c.showPage()
            page_no += 1
            y = _anz_txn_header(c, ctx, H)
        _ct(c, H, 43.2, y, _dmy2(it["date"]), 8.5)
        _ct(c, H, 110.0, y, _cfit(c, sub[0], "Helvetica", 8.5, 280), 8.5)
        if not it["income"]:
            _ct(c, H, 400.0, y, _m(it["amount"]), 8.5, align="right")
        else:
            _ct(c, H, 470.0, y, _m(it["amount"]), 8.5, align="right")
        _ct(c, H, 555.0, y, _m(bal), 8.5, align="right")
        yy = y + 10
        for line in sub[1:]:
            _ct(c, H, 120.0, yy, _cfit(c, line, "Helvetica", 7.5, 270), 7.5,
                color=INK_SOFT)
            yy += 10
        y += row_h
    _ct(c, H, 43.2, y + 10,
        "Please retain this statement for taxation purposes", 8, color=INK_SOFT)
    _anz_footer(c, H, page_no)
    c.showPage()
    c.save()
    return buf.getvalue()





# ── Bendigo / Up ──────────────────────────────────────────────────────────────
def _bendigo_row_data(items, opening):
    """Turn enriched transactions into Up-feed rows with running balances."""
    out = []
    bal = opening
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        r = it["receipt"]
        hour = 7 + (r % 15)
        minute = r % 60
        ampm = "am" if hour < 12 else "pm"
        h12 = hour % 12 or 12
        if it["income"]:
            main = "Direct Credit"
            sub = (it["cp"] or it["name"]).upper()[:22]
            typ = "Direct Credit"
            cardline = ""
        elif it["method"] == "card":
            main = it["name"]
            sub = it["cp"]
            typ = "Purchase"
            cardline = f"Up Card **{it['card']}"
        else:
            main = "Payment"
            sub = it["cp"] or it["name"]
            typ = "Payment"
            cardline = ""
        out.append(dict(date=it["date"], time=f"{h12}:{minute:02d}{ampm}",
                        main=main, sub=sub, detail=it["cp"] or it["name"],
                        typ=typ, cardline=cardline, amount=it["amount"],
                        income=it["income"], balance=bal))
    return out


def _bendigo_footer(c, H, page_no, total):
    _ct(c, H, 32.7, 760.6, "up.com.au", 7.53, color=colors.HexColor("#919197"))
    _ct(c, H, 527.6, 760.6, f"{page_no} of {total}", 7.53,
        color=colors.HexColor("#919197"), align="right")


def _bendigo_draw_row(c, H, row, top):
    _ct(c, H, 33.0, top + 11.3, row["time"], 6.59, "Helvetica-Bold", color=_UP_MUTED)
    _ct(c, H, 82.9, top + 7.6, _cfit(c, row["main"], "Helvetica", 7.53, 115),
        7.53, color=_UP_INK)
    if row["sub"]:
        _ct(c, H, 82.9, top + 15.8,
            _cfit(c, row["sub"], "Helvetica", 5.65, 115), 5.65, color=_UP_MUTED)
    _ct(c, H, 205.3, top + 10.6,
        _cfit(c, row["detail"], "Helvetica", 5.18, 120), 5.18,
        color=colors.HexColor("#919197"))
    _ct(c, H, 332.4, top + 10.9, row["typ"], 5.65, color=_UP_MUTED)
    if row["cardline"]:
        _ct(c, H, 332.4, top + 19.3, row["cardline"], 5.65, color=_UP_MUTED)
    amt_col = _UP_GREEN if row["income"] else _UP_INK
    amt = (f"+{_md(row['amount'])}" if row["income"] else _md(row["amount"]))
    _ct(c, H, 469.9, top + 11.7, amt, 7.53, "Helvetica-Bold", color=amt_col, align="right")
    _ct(c, H, 526.4, top + 10.9, _md(row["balance"]), 5.65, "Helvetica-Bold", color=_UP_MUTED,
        align="right")
    _cimg(c, H, "up_row_icon.png", 59.6, top, 78.9, top + 19.3)


def _bendigo_date_band(c, H, day, top):
    c.setFillColor(_UP_GREY)
    c.rect(33.0, H - (top + 13.2), 527.6 - 33.0, 13.2, stroke=0, fill=1)
    _ct(c, H, 36.7, top + 8.4, _ordinal_day(day), 5.65, color=colors.HexColor("#919197"))


def _bendigo_round_up(c, H, y):
    _ct(c, H, 205.3, y + 19.3, "Round Up", 5.18, color=_UP_MUTED)
    _ct(c, H, 469.9, y + 19.3, "$0.00", 5.65, color=_UP_MUTED, align="right")


def _bendigo_rule(c, H, y):
    c.setStrokeColor(_UP_RULE)
    c.setLineWidth(0.47)
    c.line(33.0, H - y, 525.5, H - y)


def _bendigo_header(c, H, ctx, d):
    _cimg(c, H, "up_logo.png", 33.0, 38.7, 64.3, 69.1)
    _ct(c, H, 33.0, 100.5, f"{d.strftime('%B %Y')} Statement", 13.18,
        "Helvetica-Bold", _UP_INK)
    _ct(c, H, 33.0, 120.7, "Up is a brand of Bendigo and Adelaide Bank Limited",
        5.65, color=_UP_MUTED)
    _ct(c, H, 33.0, 128.9,
        "ABN 11 068 049 178, AFSL and Australian Credit Licence No 237879",
        5.65, color=_UP_MUTED)
    _ct(c, H, 33.0, 137.1,
        "Registered address: The Bendigo Centre, Bath Lane, Bendigo, VIC 3550",
        5.65, color=_UP_MUTED)
    _ct(c, H, 328.8, 100.6, ctx.get("account_name") or "Account Holder", 9.42,
        color=_UP_INK)
    street, locality = _split_address(ctx.get("account_address", ""))
    for i, line in enumerate([street, locality, "Australia"] if street else []):
        if line:
            _ct(c, H, 328.8, 117.5 + i * 9.9, line, 7.06, "Helvetica-Bold", color=_UP_INK)
    _ct(c, H, 431.3, 117.5, "BSB", 7.06, "Helvetica-Bold", _UP_INK)
    _ct(c, H, 444.2, 117.5, f"   {ctx.get('bsb', '')}", 7.06, color=_UP_INK)
    _ct(c, H, 431.3, 127.4, "Account", 7.06, "Helvetica-Bold", _UP_INK)
    _ct(c, H, 459.2, 127.4, f"   {ctx.get('account_number', '')}", 7.06,
        color=_UP_INK)
    c.setStrokeColor(_UP_RULE)
    c.setLineWidth(0.94)
    c.rect(313.7, H - 153.4, 527.6 - 313.7, 153.4 - 75.2, stroke=1, fill=0)


def _bendigo_summary(c, H, ctx):
    _ct(c, H, 257.2, 198.9, "Summary", 10.36, "Helvetica-Bold", _UP_INK)
    c.setStrokeColor(_UP_RULE)
    c.setLineWidth(0.94)
    c.rect(33.6, H - 263.5, 527.0 - 33.6, 263.5 - 210.1, stroke=1, fill=0)
    c.line(160.7, H - 210.5, 160.7, H - 263.1)
    c.line(33.6, H - 237.3, 160.7, H - 237.3)
    _ct(c, H, 43.0, 227.5, "Opening Balance", 6.59, color=_UP_INK)
    _ct(c, H, 160.7, 227.5, _md(ctx["opening"]), 6.59, color=_UP_INK,
        align="right")
    _ct(c, H, 194.5, 231.1, "Money In", 6.59, "Helvetica-Bold", _UP_GREEN)
    _ct(c, H, 252.8, 231.1, "Money Out", 6.59, "Helvetica-Bold", _UP_INK)
    _ct(c, H, 232.7, 245.6, f"+{_md(ctx['credits'])}", 9.42, color=_UP_GREEN,
        align="right")
    _ct(c, H, 289.7, 245.6, _md(ctx["debits"]), 9.42, color=_UP_INK,
        align="right")
    _ct(c, H, 43.0, 253.3, "Closing Balance", 6.59, color=_UP_INK)
    _ct(c, H, 160.7, 254.2, _md(ctx["closing"]), 6.59, color=_UP_INK,
        align="right")


def _bendigo_page_break(c, H, page_no, y, row, need_band, total_pages):
    adv = 33.8 if row["cardline"] else 30.6
    limit = 745 if page_no == 1 else 735
    if y + (13.2 if need_band else 0) + adv <= limit:
        return page_no, y
    _bendigo_footer(c, H, page_no, total_pages)
    c.showPage()
    return page_no + 1, 50.0


def _bendigo_trailing_band(c, H, rows, d, y):
    if not (rows and y + 13.2 <= 745):
        return
    nxt = (_dt(rows[-1]["date"]) or d) - timedelta(days=1)
    _bendigo_date_band(c, H, nxt, y + 6)


def _bendigo_feed(c, H, rows, d, total_pages):
    page_no, y, last_date = 1, 291.3, None
    for row in rows:
        need_band = last_date is None
        new_page, new_y = _bendigo_page_break(c, H, page_no, y, row,
                                              need_band, total_pages)
        if new_page != page_no:
            page_no, y, need_band = new_page, new_y, True
        if need_band:
            _bendigo_date_band(c, H, _dt(row["date"]) or d, y)
            y += 19.3
            last_date = row["date"]
        _bendigo_draw_row(c, H, row, y)
        if row["cardline"]:
            _bendigo_round_up(c, H, y)
        adv = 33.8 if row["cardline"] else 30.6
        _bendigo_rule(c, H, y + adv - 8.1)
        y += adv
    if len(rows) >= 12:
        _bendigo_trailing_band(c, H, rows, d, y)
    _bendigo_footer(c, H, page_no, total_pages)


def _render_bendigo(ctx):
    H, W = 792.0, 560.0
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(612.0, 792.0), cropBox=(0, 0, 560, 792))
    pdf_common.set_metadata(c, ctx.get("doc_title", ""),
                            ctx["bank"].get("full_name", ""),
                            "Account Statement")
    pdf_common.apply_watermark(c, W, H, ctx.get("watermark", False),
                               ctx.get("watermark_text", "SAMPLE"))
    rows = _bendigo_row_data(ctx["items"], ctx["opening"])
    d = _dt(ctx["period_end"]) or datetime.now()
    total_pages = 1 + max(0, (len(rows) - 12 + 11) // 12)
    _bendigo_header(c, H, ctx, d)
    _bendigo_summary(c, H, ctx)
    _bendigo_feed(c, H, rows, d, total_pages)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── generic fallback ──────────────────────────────────────────────────────────
def _render_generic(ctx):
    bank, items, usable = _render_ctx(ctx)
    left = [_pe(bank["name"].upper(), 18, bold=True)]
    if ctx["account_name"]:
        left.append(_pe(ctx["account_name"], 9.5, bold=True))
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 9.5))
    if ctx["bsb"]:
        left.append(_pe(f"BSB {ctx['bsb']}", 9.5))
    if ctx["account_number"]:
        left.append(_pe(f"Account {ctx['account_number']}", 9.5))
    right = [_pe("STATEMENT OF ACCOUNT", 13, bold=True, align=TA_RIGHT),
             _pe(f"Period {_dmy(ctx['period_start'])} – {_dmy(ctx['period_end'])}", 9.5, align=TA_RIGHT),
             _pe(f"Issued {_dmy(ctx['statement_date'])}", 9.5, align=TA_RIGHT)]
    st = [_two_col(left, right, usable, 0.55), Spacer(1, 6 * mm)]
    st.append(_table([
        [_pe("Opening balance", 9.5), _pe(_md(ctx["opening"]), 9.5, align=TA_RIGHT)],
        [_pe("Total credits", 9.5), _pe(_md(ctx["credits"]), 9.5, align=TA_RIGHT)],
        [_pe("Total debits", 9.5), _pe(_md(ctx["debits"]), 9.5, align=TA_RIGHT)],
        [_pe("Closing balance", 9.5), _pe(_md(ctx["closing"]), 9.5, align=TA_RIGHT)],
    ], [usable * 0.25, usable * 0.20], repeat=False, pad=3))
    st.append(Spacer(1, 6 * mm))
    hdr = [_hdr("Date"), _hdr("Description"), _hdr("Debit", True),
           _hdr("Credit", True), _hdr("Balance", True)]
    data = [hdr, [_pe(_dmy(ctx["period_start"]), 9.5),
                  _pe("Opening balance", 9.5), _pe(""), _pe(""),
                  _pe(_md(ctx["opening"]), 9.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        data.append([_pe(_dmy(it["date"]), 9.5), _pe(it["name"][:48], 9.5),
                     _pe("" if it["income"] else _md(it["amount"]), 9.5, align=TA_RIGHT),
                     _pe(_md(it["amount"]) if it["income"] else "", 9.5, align=TA_RIGHT),
                     _pe(_md(bal), 9.5, align=TA_RIGHT)])
    st.append(_table(data, [usable * 0.14, usable * 0.43, usable * 0.14,
                            usable * 0.13, usable * 0.16], pad=3, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(bank), ctx["doc_title"], ctx)


def _canvas_bank(name):
    def _r(ctx):
        import statement_render_banks as b
        return getattr(b, "render_" + name)(ctx)
    return _r


_RENDERERS = {
    "nab": _canvas_bank("nab"),
    "cba": _canvas_bank("cba"),
    "anz": _render_anz,
    "westpac": _canvas_bank("westpac"),
    "ing": _canvas_bank("ing"),
    "generic": _render_generic,
    "bendigo": _render_bendigo,
}


def render_statement(transactions, bank_key, bank, account_name, bsb,
                     account_number, opening_balance, period_start, period_end,
                     statement_date, doc_title, account_address, watermark,
                     watermark_text, stmt_no):
    rows = sorted(transactions, key=lambda t: t.get("date", ""))
    items = _enrich(rows)
    digits = "".join(c for c in account_number if c.isdigit())
    card = digits[-4:] if len(digits) >= 4 else "0000"
    for it in items:
        it["card"] = card
    credits = sum(float(r.get("amount", 0)) for r in rows
                  if r.get("type") == "income")
    debits = sum(float(r.get("amount", 0)) for r in rows
                 if r.get("type") != "income")
    closing = opening_balance
    for r in rows:
        amt = float(r.get("amount", 0))
        closing = closing + amt if r.get("type") == "income" else closing - amt
    ctx = dict(bank=bank, items=items, account_name=account_name,
               account_address=account_address, bsb=bsb,
               account_number=account_number, opening=opening_balance,
               credits=credits, debits=debits, closing=closing,
               period_start=period_start, period_end=period_end,
               statement_date=statement_date, doc_title=doc_title,
               watermark=watermark, watermark_text=watermark_text,
               stmt_no=stmt_no)
    return _RENDERERS[bank_key](ctx)
