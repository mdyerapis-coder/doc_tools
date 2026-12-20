"""Canvas-based renderers for the remaining Australian bank statements.

Each renderer reproduces the exact page geometry (text positions, font sizes,
rules, fills and images) measured from the genuine reference statement in
``test_refs/source``: CommBank Transaction Summary, NAB iSaver, Westpac
Choice, ING Orange Everyday, Suncorp Everyday Basics and Macquarie Offset.
"""
import io
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.pdfgen import canvas as rl_canvas

import pdf_common
from statement_render import (_ct, _cimg, _cfit, _card_lines, _dt, _long, _md,
                              _m, _dmy, _dmy2, _split_address, INK, INK_SOFT)

GREY_BOX = colors.HexColor("#E6E6E6")
GREY_FILL = colors.HexColor("#F0F0F0")
LIGHT_RULE = colors.HexColor("#CCCCCC")
MAROON = colors.HexColor("#611A4A")
ORANGE = colors.HexColor("#ff6600")
SUN_BLUE = colors.HexColor("#F0F7FF")
MQ_INK = colors.HexColor("#333333")
MQ_GREY = colors.HexColor("#666666")


def _start(ctx, W, H, crop=None):
    buf = io.BytesIO()
    kw = {"pagesize": (W, H)}
    if crop:
        kw["cropBox"] = crop
    c = rl_canvas.Canvas(buf, **kw)
    pdf_common.set_metadata(c, ctx.get("doc_title", ""),
                            ctx["bank"].get("full_name", ""),
                            "Account Statement")
    pdf_common.apply_watermark(c, W, H, ctx.get("watermark", False),
                               ctx.get("watermark_text", "SAMPLE"))
    return buf, c


def _long_date(iso):
    d = _dt(iso)
    return d.strftime("%-d %B %Y") if d else ""


def _short_date(iso):
    d = _dt(iso)
    return d.strftime("%-d %b %Y") if d else ""


def _short_dmy(iso):
    d = _dt(iso)
    return d.strftime("%d/%m/%y") if d else ""


def _signed(v, sign=True):
    if sign:
        return f"+ {_md(v)}" if v >= 0 else f"- {_md(abs(v))}"
    return _md(v)


def _addr_lines(addr):
    street, locality = _split_address(addr)
    if not street:
        return []
    state_post = locality or ""
    return [street.upper(), state_post.upper()] if state_post else [street.upper()]


# ── CommBank ──────────────────────────────────────────────────────────────────
def render_cba(ctx):
    W, H = 595.0, 842.0
    buf, c = _start(ctx, W, H)
    YEL = colors.HexColor("#FFC425")
    digits = "".join(ch for ch in ctx.get("account_number", "") if ch.isdigit())
    bsb6 = "".join(ch for ch in ctx.get("bsb", "") if ch.isdigit())
    acct = digits
    name = (ctx.get("account_name") or "Account Holder").upper()
    rows = []
    bal = ctx["opening"]
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        rows.append((it, bal))

    # Letterhead
    _cimg(c, H, "cba_logo.png", 60.5, 37.0, 230.6, 86.7)
    _ct(c, H, 354.5, 75.9, "Account Number", 10)
    _ct(c, H, 443.0, 75.9, f"{bsb6} {acct}", 10)
    _ct(c, H, 354.5, 92.5, "Page", 10)
    _ct(c, H, 443.0, 92.5, "1 of 1", 10)
    c.setStrokeColor(YEL)
    c.setLineWidth(0.8)
    c.line(350.9, H - 81.9, 538.3, H - 81.9)
    c.line(350.9, H - 98.5, 538.3, H - 98.5)
    _ct(c, H, 60.5, 131.1, name, 10)
    addr = _addr_lines(ctx.get("account_address", ""))
    if len(addr) > 0:
        _ct(c, H, 60.5, 142.6, addr[0], 10)
    if len(addr) > 1:
        _ct(c, H, 60.5, 154.2, addr[1], 10)
    d = _dt(ctx.get("statement_date") or ctx.get("period_end")) or datetime.now()
    _ct(c, H, 56.6, 196.6, d.strftime("%d %B %Y"), 10)
    _ct(c, H, 56.6, 227.4, f"Dear {name},", 10)
    _ct(c, H, 56.6, 246.1,
        f"Here’s your account information and a list of transactions from "
        f"{_short_dmy(ctx['period_start'])}-{_short_dmy(ctx['period_end'])}.", 10)
    for (label, val), y in zip(
            [("Account name", name), ("BSB", bsb6), ("Account number", acct),
             ("Account type", "CDIA"), ("Date opened", "03/02/2021")],
            [271.3, 286.2, 301.0, 315.9, 330.8]):
        _ct(c, H, 56.6, y, label, 10, "Helvetica-Bold")
        _ct(c, H, 167.3, y, val, 10)

    # Table
    c.setFillColor(YEL)
    c.rect(56.6, H - 369.7, 538.6 - 56.6, 369.7 - 350.5, stroke=0, fill=1)
    _ct(c, H, 59.5, 363.4, "Date", 10, "Helvetica-Bold")
    _ct(c, H, 124.1, 363.4, "Transaction details", 10, "Helvetica-Bold")
    _ct(c, H, 420.0, 363.4, "Amount", 10, "Helvetica-Bold")
    _ct(c, H, 497.5, 363.4, "Balance", 10, "Helvetica-Bold")

    y = 382.4
    c.setStrokeColor(YEL)
    c.setLineWidth(0.7)

    def draw_row(it, bal, yy):
        lines = _card_lines(it, "cba")
        main = lines[0]
        subs = [ln for ln in lines[1:] if ln]
        _ct(c, H, 59.5, yy, _short_date(it["date"]), 10)
        _ct(c, H, 124.1, yy, _cfit(c, main, "Helvetica", 10, 300), 10)
        amt = _md(it["amount"]) if it["income"] else f"-{_md(it['amount'])}"
        _ct(c, H, 458.0, yy, amt, 10, align="right")
        _ct(c, H, 535.9, yy, _md(bal), 10, align="right")
        last = yy
        for ln in subs:
            last += 11.6
            _ct(c, H, 124.1, last, _cfit(c, ln, "Helvetica", 10, 300), 10)
        return last

    for it, bal in rows:
        if y > 770:
            c.setStrokeColor(YEL)
            c.line(56.6, H - (y + 6), 538.6, H - (y + 6))
            y = 382.4
        last = draw_row(it, bal, y)
        c.setStrokeColor(YEL)
        c.line(56.6, H - (last + 6), 538.6, H - (last + 6))
        y = last + 18.7

    _ct(c, H, 56.6, 813.2,
        f"Created {datetime.now().strftime('%d/%m/%y %I:%M%p').lower()} "
        "(Sydney/Melbourne time)", 6)
    _ct(c, H, 56.6, 820.2,
        "While this letter is accurate at the time it’s produced,", 6)
    _ct(c, H, 56.6, 827.1,
        "we’re not responsible for any reliance on this information.", 6)
    _ct(c, H, 458.9, 827.6, "Transaction Summary v1.0.4", 6)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── NAB ───────────────────────────────────────────────────────────────────────
def render_nab(ctx):
    W, H = 595.304, 841.89
    buf, c = _start(ctx, W, H)
    name = ctx.get("account_name") or "Account Holder"
    _cimg(c, H, "nab_logo.png", 76.6, 16.9, 174.9, 56.3)
    _ct(c, H, 312.0, 38.6, "NAB iSaver", 11, "Serif-Bold")
    _ct(c, H, 312.0, 50.8,
        "For further information call 13 22 65 for Personal", 10.5, "Serif")
    _ct(c, H, 312.0, 62.9,
        "Accounts or 13 10 12 for Business Accounts.", 10.5, "Serif")
    # thin vertical barcode strips at the left edge
    c.setFillColor(INK)
    c.rect(8.6, H - 202.6, 3.0, 92.9, stroke=0, fill=1)
    c.rect(17.0, H - 742.2, 2.0, 90.2, stroke=0, fill=1)

    digits = "".join(ch for ch in ctx.get("account_number", "") if ch.isdigit())
    _ct(c, H, 80.7, 140.7, f"005/{digits[-6:].zfill(6)}", 9.5, "Serif")
    _ct(c, H, 72.2, 172.2, name, 9.5, "Serif")
    addr = _split_address(ctx.get("account_address", ""))
    if addr[0]:
        _ct(c, H, 72.2, 184.1, addr[0], 10.5, "Serif")
    if addr[1]:
        _ct(c, H, 72.2, 196.2, addr[1], 10.5, "Serif")

    c.setStrokeColor(INK)
    c.setLineWidth(0.7)
    c.line(361.2, H - 125.6, 564.1, H - 125.6)
    _ct(c, H, 362.7, 122.6, "Account Balance Summary", 11.5, "Serif-Bold")
    _ct(c, H, 362.7, 140.2, "Opening balance", 9, "Serif")
    _ct(c, H, 549.1, 140.2, f"{_md(ctx['opening'])} CR", 9, "Serif", align="right")
    _ct(c, H, 362.7, 152.9, "Total credits", 9, "Serif")
    _ct(c, H, 534.4, 152.9, _md(ctx["credits"]), 9, "Serif", align="right")
    _ct(c, H, 362.7, 165.5, "Total debits", 9, "Serif")
    _ct(c, H, 534.4, 165.5, _md(ctx["debits"]), 9, "Serif", align="right")
    _ct(c, H, 362.7, 178.2, "Closing balance", 9, "Serif-Bold")
    _ct(c, H, 550.1, 178.2, f"{_md(ctx['closing'])} CR", 9, "Serif-Bold",
        align="right")
    _ct(c, H, 362.7, 196.8,
        f"Statement starts {_long_date(ctx['period_start'])}", 10.5, "Serif-Bold")
    _ct(c, H, 362.7, 208.9,
        f"Statement ends {_long_date(ctx['period_end'])}", 10.5, "Serif-Bold")

    # Outlet / Account details
    c.setStrokeColor(INK)
    c.setLineWidth(0.7)
    c.line(38.3, H - 289.1, 275.7, H - 289.1)
    c.line(311.0, H - 289.1, 551.5, H - 289.1)
    _ct(c, H, 39.8, 284.7, "Outlet Details", 11, "Serif-Bold")
    if addr[0]:
        _ct(c, H, 39.8, 298.4, addr[0], 9.5, "Serif")
    if addr[1]:
        _ct(c, H, 39.8, 309.4, addr[1], 9.5, "Serif")
    _ct(c, H, 312.5, 284.7, "Account Details", 11, "Serif-Bold")
    _ct(c, H, 312.5, 299.5, name, 9.5, "Serif")
    _ct(c, H, 312.5, 313.2, "BSB number", 9.5, "Serif")
    _ct(c, H, 394.2, 313.2, ctx.get("bsb", ""), 9.5, "Serif")
    _ct(c, H, 312.5, 327.3, "Account number", 9.5, "Serif")
    _ct(c, H, 394.2, 327.3, ctx.get("account_number", ""), 9.5, "Serif")

    # Transaction table
    _ct(c, H, 35.5, 353.5, "Transaction Details", 10.5, "Serif-Bold")
    c.setStrokeColor(INK)
    c.setLineWidth(0.8)
    c.line(35.5, H - 357.3, 561.2, H - 357.3)
    for text, x in (("Date", 35.5), ("Particulars", 104.2), ("Debits", 368.5),
                    ("Credits", 438.5), ("Balance", 517.2)):
        _ct(c, H, x, 370.6, text, 10.5, "Serif-Bold")

    def footer(page_no, total):
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(41.1, H - 797.7, 561.2, H - 797.7)
        _ct(c, H, 35.5, 811.8,
            f"Statement number {ctx['stmt_no'].lstrip('ST').lstrip('0') or '1'}",
            8.5, "Serif")
        _ct(c, H, 146.1, 811.8,
            "National Australia Bank Limited ABN 12 004 044 937 AFSL and "
            "Australian Credit Licence 230686", 8, "Serif")
        _ct(c, H, 560.0, 811.8, f"Page {page_no} of {total}", 8, "Serif",
            align="right")

    rows = []
    bal = ctx["opening"]
    rows.append((None, "Brought forward", 0.0, 0.0, bal))
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        deb = it["amount"] if not it["income"] else 0.0
        cre = it["amount"] if it["income"] else 0.0
        rows.append((it, None, deb, cre, bal))

    y = 384.7
    total = 1 + max(0, (len(rows) * 2 - 1) // 34)
    page_no = 1
    for it, label, deb, cre, bal in rows:
        if y > 770:
            footer(page_no, total)
            c.showPage()
            page_no += 1
            y = 384.7
        if it is None:
            _ct(c, H, 95.0, y, _short_date(ctx["period_start"]), 10, "Serif",
                align="right")
            _ct(c, H, 104.2, y, label, 10, "Serif")
            _ct(c, H, 552.8, y, f"{_md(bal)} Cr", 10, "Serif", align="right")
            y += 11
            continue
        lines = _card_lines(it, "nab")
        _ct(c, H, 95.0, y, _short_date(it["date"]), 10, "Serif", align="right")
        _ct(c, H, 104.2, y, _cfit(c, lines[0], "Serif", 10, 290), 10, "Serif")
        if deb:
            _ct(c, H, 397.0, y, f"{deb:,.2f}", 10, "Serif", align="right")
        if cre:
            _ct(c, H, 471.6, y, f"{cre:,.2f}", 10, "Serif", align="right")
        _ct(c, H, 552.8, y, f"{bal:,.2f} Cr", 10, "Serif", align="right")
        y += 11
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(0.5)
        c.setDash(0.8, 2.2)
        c.line(104.2, H - y + 3, 397.0, H - y + 3)
        c.restoreState()
        if len(lines) > 1 and lines[1]:
            _ct(c, H, 104.2, y, _cfit(c, lines[1], "Serif", 10, 290), 10,
                "Serif")
        y += 11
    footer(page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── Westpac ───────────────────────────────────────────────────────────────────
def render_westpac(ctx):
    W, H = 594.0, 840.0
    buf, c = _start(ctx, W, H)
    name = (ctx.get("account_name") or "Account Holder")
    _cimg(c, H, "westpac_logo.png", 57.5, 21.1, 114.2, 45.4)
    _ct(c, H, 62.3, 84.4, "Westpac Choice", 16, "Helvetica-Bold")
    addr = _addr_lines(ctx.get("account_address", ""))
    _ct(c, H, 62.3, 132.2, name.upper(), 9.94)
    if len(addr) > 0:
        _ct(c, H, 62.3, 144.2, addr[0], 9.94)
    if len(addr) > 1:
        _ct(c, H, 62.3, 156.1, addr[1], 9.94)

    # Panel boxes
    c.setStrokeColor(GREY_BOX)
    c.setLineWidth(0.9)
    for x0, y0, x1, y1 in ((304.6, 18.4, 548.9, 60.0),
                           (304.6, 66.2, 548.9, 181.1),
                           (304.6, 187.3, 548.9, 282.6)):
        c.rect(x0, H - y1, x1 - x0, y1 - y0, stroke=1, fill=0)
    c.setFillColor(GREY_FILL)
    c.rect(304.5, H - 282.7, 549.0 - 304.5, 282.7 - 258.9, stroke=0, fill=1)
    _ct(c, H, 311.7, 33.7, "Statement Period", 8)
    _ct(c, H, 311.7, 45.7,
        f"{_long_date(ctx['period_start'])} - {_long_date(ctx['period_end'])}",
        10.94)
    _ct(c, H, 311.7, 81.6, "Account Name", 8)
    _ct(c, H, 311.7, 94.3, name.upper(), 11.95)
    _ct(c, H, 311.7, 118.2, "Customer ID", 8)
    digits = "".join(ch for ch in ctx.get("account_number", "") if ch.isdigit())
    cust = f"{digits[-8:-4]} {digits[-4:]}" if len(digits) >= 8 else digits
    _ct(c, H, 311.7, 130.9, cust, 11.95)
    parts = name.upper().split()
    surname, given = (parts[-1], " ".join(parts[:-1])) if len(parts) > 1 else (name.upper(), "")
    _ct(c, H, 388.4, 130.9, f"{surname}, {given}".strip(", "), 11.95)
    _ct(c, H, 311.7, 154.8, "BSB", 8)
    _ct(c, H, 445.9, 154.8, "Account Number", 8)
    _ct(c, H, 311.7, 166.8, ctx.get("bsb", ""), 10.94)
    _ct(c, H, 445.9, 166.8, ctx.get("account_number", ""), 10.94)

    _ct(c, H, 311.7, 202.7, "Opening Balance", 9.94)
    _ct(c, H, 541.4, 202.7, _signed(ctx["opening"]), 9.94, align="right")
    _ct(c, H, 311.7, 226.6, "Total Credits", 9.94)
    _ct(c, H, 541.4, 226.6, _signed(ctx["credits"]), 9.94, align="right")
    _ct(c, H, 311.7, 250.5, "Total Debits", 9.94)
    _ct(c, H, 541.4, 250.5, f"- {_md(ctx['debits'])}", 9.94, align="right")
    _ct(c, H, 311.7, 274.4, "Closing Balance", 9.94, "Helvetica-Bold")
    _ct(c, H, 541.4, 274.4, _signed(ctx["closing"]), 9.94, "Helvetica-Bold",
        align="right")

    c.setFillColor(MAROON)
    c.rect(57.5, H - 315.6, 556.2 - 57.5, 315.6 - 291.8, stroke=0, fill=1)
    _ct(c, H, 62.3, 307.3, "TRANSACTIONS", 10.94, "Helvetica-Bold",
        colors.white)
    _ct(c, H, 93.5, 331.2,
        "Please check all entries on this statement and promptly inform "
        "Westpac of any possible error or unauthorised transaction", 7.99)
    for text, x, right in (("DATE", 67.1, False),
                           ("TRANSACTION DESCRIPTION", 115.1, False),
                           ("DEBIT", 393.2, True), ("CREDIT", 474.7, True),
                           ("BALANCE", 541.8, True)):
        _ct(c, H, x, 343.1, text, 7.99, "Helvetica-Bold",
            align="right" if right else "left")

    def footer(page_no, total):
        _ct(c, H, 62.3, 774.8,
            "Westpac Banking Corporation ABN 33 007 457 141 AFSL and "
            "Australian credit licence 233714", 6.98)
        _ct(c, H, 536.1, 774.8,
            f"Statement No. {ctx['stmt_no'].lstrip('ST').lstrip('0') or '1'}"
            f"    Page {page_no} of {total}", 9.94, "Helvetica-Bold",
            align="right")

    rows = [("open", None)]
    bal = ctx["opening"]
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        rows.append((it, bal))

    y = 364.7
    total = 1 + max(0, (len(rows) - 25 + 23) // 24)
    page_no = 1
    for idx, (it, bal) in enumerate(rows):
        if y > 760:
            footer(page_no, total)
            c.showPage()
            page_no += 1
            y = 364.7
        if idx % 3 == 0:
            c.setFillColor(GREY_FILL)
            c.rect(57.5, H - (y + 5.9), 556.2 - 57.5, 17.8, stroke=0, fill=1)
        if it == "open":
            _ct(c, H, 67.1, y, _dmy2(ctx["period_start"]), 9, "Helvetica-Bold")
            _ct(c, H, 115.1, y, "STATEMENT OPENING BALANCE", 9,
                "Helvetica-Bold")
            _ct(c, H, 541.9, y, _md(ctx["opening"]), 9, "Helvetica-Bold",
                align="right")
            y += 14.4
            continue
        lines = _card_lines(it, "westpac")
        _ct(c, H, 67.1, y, _dmy2(it["date"]), 9)
        _ct(c, H, 115.1, y, _cfit(c, lines[0], "Helvetica", 9, 250), 9)
        if not it["income"]:
            _ct(c, H, 393.3, y, f"{it['amount']:,.2f}", 9, align="right")
        else:
            _ct(c, H, 474.7, y, f"{it['amount']:,.2f}", 9, align="right")
        _ct(c, H, 541.9, y, f"{bal:,.2f}", 9, align="right")
        last = y
        for ln in lines[1:]:
            if ln:
                last += 14.4
                _ct(c, H, 115.1, last, _cfit(c, ln, "Helvetica", 9, 250), 9)
        y = last + 14.4
    footer(page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── ING ───────────────────────────────────────────────────────────────────────
def render_ing(ctx):
    W, H = 595.0, 841.0
    buf, c = _start(ctx, W, H)
    name = ctx.get("account_name") or "Account Holder"
    _ct(c, H, 38.4, 60.8, "Orange Everyday", 24, "Helvetica-Bold", ORANGE)
    _ct(c, H, 38.4, 89.1, "statement", 24, "Helvetica-Bold", ORANGE)
    _cimg(c, H, "ing_logo.png", 466.1, 37.9, 556.9, 60.5)
    _cimg(c, H, "ing_barcode.png", 74.9, 114.8, 284.2, 129.2)
    _ct(c, H, 76.6, 139.0, "4294967197", 5)
    _ct(c, H, 298.6, 122.0, "025", 8)
    _ct(c, H, 76.6, 150.3, name, 9)
    addr = _addr_lines(ctx.get("account_address", ""))
    if len(addr) > 0:
        _ct(c, H, 76.6, 161.6, addr[0], 9)
    if len(addr) > 1:
        _ct(c, H, 76.6, 172.8, addr[1], 9)

    c.setStrokeColor(colors.HexColor("#666666"))
    c.setLineWidth(0.6)
    c.line(345.8, H - 105.2, 557.0, H - 105.2)
    c.line(345.8, H - 194.9, 557.0, H - 194.9)
    digits = "".join(ch for ch in ctx.get("account_number", "") if ch.isdigit())
    bsb = ctx.get("bsb", "")
    pairs = [
        ("Client number: ", "83305388"),
        ("BSB number: ", bsb),
        ("Orange Everyday number: ", ctx.get("account_number", "")),
        ("Statement number: ", ctx["stmt_no"].lstrip("ST").lstrip("0") or "1"),
        ("Statement from: ", f" {_dmy(ctx['period_start'])} to {_dmy(ctx['period_end'])}"),
    ]
    for i, (label, val) in enumerate(pairs):
        yy = 119.1 + i * 17.05
        _ct(c, H, 345.8, yy, label, 10, color=ORANGE)
        lx = 345.8 + c.stringWidth(label, "Helvetica", 10)
        _ct(c, H, lx, yy, val, 10)
    _cimg(c, H, "ing_banner.png", 38.2, 218.2, 557.0, 359.8)
    _ct(c, H, 38.4, 385.0, "Balance", 10, "Helvetica-Bold", ORANGE)
    for label, x in (("Opening balance", 38.4), ("Total money in", 181.4),
                     ("Total money out", 323.3), ("Closing balance", 470.6)):
        _ct(c, H, x, 404.9, label, 10, color=ORANGE)
    _ct(c, H, 38.4, 424.8, _md(ctx["opening"]), 10)
    _ct(c, H, 181.4, 424.8, _md(ctx["credits"]), 10)
    _ct(c, H, 323.3, 424.8, f"$-{ctx['debits']:,.2f}", 10)
    _ct(c, H, 470.6, 424.8, _md(ctx["closing"]), 10)
    c.setStrokeColor(ORANGE)
    c.setLineWidth(1.2)
    c.line(38.2, H - 440.0, 552.7, H - 440.0)
    _ct(c, H, 38.2, 461.8, "Transactions", 10, "Helvetica-Bold", ORANGE)
    _ct(c, H, 38.4, 482.0, "Account name: ", 10, "Helvetica-Bold")
    _ct(c, H, 110.4, 482.0, "Orange Everyday", 10)
    for text, x, right in (("Date", 38.4, False), ("Details", 103.4, False),
                           ("Money out $", 293.5, False),
                           ("Money in $", 389.8, False),
                           ("Balance $", 477.6, False)):
        _ct(c, H, x, 504.8, text, 10, "Helvetica-Bold")

    def footer(page_no, total):
        _ct(c, H, 38.2, 803.1, f"Page {page_no} of {total}", 8, "Helvetica-Bold")
        _ct(c, H, 80.6, 803.1, " | ", 8, "Helvetica-Bold", ORANGE)
        _ct(c, H, 86.4, 803.1, "Statement continued over", 8)
        c.saveState()
        c.translate(581.0, H - 736.8)
        c.rotate(-90)
        c.setFont("Helvetica", 5)
        c.drawString(0, 0, "E-0  S-1  I-1")
        c.restoreState()

    rows = []
    bal = ctx["opening"]
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        rows.append((it, bal))
    y = 523.2
    total = 1 + max(0, (len(rows) * 2 - 1) // 24)
    page_no = 1
    for it, bal in rows:
        lines = _card_lines(it, "ing")
        nlines = 1 + len([ln for ln in lines[1:] if ln])
        if y + nlines * 10.4 > 780:
            footer(page_no, total)
            c.showPage()
            page_no += 1
            y = 523.2
        _ct(c, H, 38.4, y, _dmy(it["date"]), 9)
        _ct(c, H, 103.4, y, _cfit(c, lines[0], "Helvetica", 9, 180), 9)
        if it["income"]:
            _ct(c, H, 389.8, y, f"{it['amount']:,.2f}", 9)
        else:
            _ct(c, H, 293.5, y, f"-{it['amount']:,.2f}", 9)
        _ct(c, H, 477.6, y, f"{bal:,.2f}", 9)
        yy = y
        for ln in lines[1:]:
            if ln:
                yy += 10.4
                _ct(c, H, 103.4, yy, _cfit(c, ln, "Helvetica", 9, 180), 9)
        y += nlines * 10.4 + 10.3
    footer(page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── Suncorp ───────────────────────────────────────────────────────────────────
def render_suncorp(ctx):
    W, H = 595.28, 841.89
    buf, c = _start(ctx, W, H)
    name = (ctx.get("account_name") or "Account Holder").upper()
    _ct(c, H, 48.5, 66.1, "SUNCORP", 20, "Helvetica-Bold")
    _ct(c, H, 48.5, 87.1, "Everyday Basics Account", 10)
    _ct(c, H, 546.8, 99.2, name, 9, "Helvetica-Bold", align="right")
    addr = _addr_lines(ctx.get("account_address", ""))
    for i, line in enumerate(addr[:3]):
        _ct(c, H, 546.8, 110.9 + i * 11.7, line, 9, align="right")
    _ct(c, H, 546.8, 134.3, "AUSTRALIA", 9, align="right")
    c.setFillColor(INK)
    c.rect(48.5, H - 163.6, 546.8 - 48.5, 1.5, stroke=0, fill=1)

    _ct(c, H, 59.0, 172.4, "Account Summary", 11.7, "Helvetica-Bold")
    c.setFillColor(INK)
    c.rect(48.5, H - 177.0, 3.0, 12.0, stroke=0, fill=1)
    # Summary table cells
    for x0, y0, x1, y1 in ((48.9, 189.4, 172.2, 212.1), (331.6, 189.4, 458.3, 212.1),
                           (48.9, 212.1, 172.2, 234.9), (331.6, 212.1, 458.3, 234.9),
                           (48.9, 234.9, 172.2, 257.6), (331.6, 234.9, 458.3, 257.6),
                           (331.6, 257.6, 458.3, 281.7)):
        c.setFillColor(SUN_BLUE)
        c.rect(x0, H - y1, x1 - x0, y1 - y0, stroke=0, fill=1)
    c.setStrokeColor(LIGHT_RULE)
    c.setLineWidth(0.6)
    for y in (189.4, 212.1, 234.9, 257.6, 281.7):
        c.line(48.5, H - y, 546.8, H - y)
    for x in (48.5, 172.2, 331.6, 458.3, 546.8):
        c.line(x, H - 189.4, x, H - 281.7)

    labels_l = [("BSB Number", ctx.get("bsb", "")),
                ("Account Number", ctx.get("account_number", "")),
                ("Statement Period",
                 f"{_dmy(ctx['period_start'])} - {_dmy(ctx['period_end'])}")]
    for i, (label, val) in enumerate(labels_l):
        yy = 203.0 + i * 22.75
        _ct(c, H, 53.8, yy, label, 10, "Helvetica-Bold")
        _ct(c, H, 177.1, yy, val, 10)
    labels_r = [("Opening Balance", _md(ctx["opening"]), False),
                ("Total Withdrawals", f"{_md(ctx['debits'])}-", False),
                ("Total Deposits", f"{_md(ctx['credits'])}+", False),
                ("Closing Balance", _md(ctx["closing"]), True)]
    for i, (label, val, bold) in enumerate(labels_r):
        yy = 203.0 + i * 22.75 if i < 3 else 271.9
        _ct(c, H, 336.5, yy, label, 10, "Helvetica-Bold")
        _ct(c, H, 541.5, yy, val, 11 if bold else 10,
            "Helvetica-Bold" if bold else "Helvetica", align="right")

    _ct(c, H, 59.0, 311.1, "Account Transactions", 11.7, "Helvetica-Bold")
    c.setFillColor(INK)
    c.rect(48.5, H - 315.7, 3.0, 12.0, stroke=0, fill=1)
    for text, x in (("DATE", 56.0), ("TRANSACTION DETAILS", 120.0),
                    ("WITHDRAWAL", 364.0), ("DEPOSIT", 441.0),
                    ("BALANCE", 495.4)):
        _ct(c, H, x, 343.1, text, 9, "Helvetica-Bold")
    c.setStrokeColor(INK)
    c.setLineWidth(0.8)
    c.line(48.5, H - 352.0, 546.8, H - 352.0)

    def footer(page_no, total):
        _ct(c, H, 48.5, 811.8, "Suncorp Bank", 7, color=MQ_GREY)
        _ct(c, H, 546.8, 811.8, f"Page {page_no} of {total}", 7,
            color=MQ_GREY, align="right")

    y = 371.3
    total = 1 + max(0, (len(ctx["items"]) + 1 - 11 + 10) // 11)
    page_no = 1
    _ct(c, H, 56.0, y, _dt(ctx["period_start"]).strftime("%d %b"), 9)
    _ct(c, H, 56.0, y + 11.7, _dt(ctx["period_start"]).strftime("%Y"), 9)
    _ct(c, H, 120.0, y, "Opening Balance", 9)
    _ct(c, H, 539.3, y, f"{ctx['opening']:,.2f}", 9, align="right")
    y += 39.1
    bal = ctx["opening"]
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        if y > 770:
            footer(page_no, total)
            c.showPage()
            page_no += 1
            y = 371.3
        lines = _card_lines(it, "suncorp")
        d = _dt(it["date"]) or datetime.now()
        _ct(c, H, 56.0, y, d.strftime("%d %b"), 9)
        _ct(c, H, 56.0, y + 11.7, d.strftime("%Y"), 9)
        _ct(c, H, 120.0, y, _cfit(c, lines[0], "Helvetica", 9, 280), 9)
        if len(lines) > 1 and lines[1]:
            _ct(c, H, 120.0, y + 11.7, _cfit(c, lines[1], "Helvetica", 9, 280), 9)
        if it["income"]:
            _ct(c, H, 480.4, y, f"{it['amount']:,.2f}", 9, align="right")
        else:
            _ct(c, H, 426.0, y, f"{it['amount']:,.2f}", 9, align="right")
        _ct(c, H, 539.3, y, f"{bal:,.2f}", 9, align="right")
        c.setStrokeColor(colors.HexColor("#EEEEEE"))
        c.setLineWidth(0.4)
        c.line(48.5, H - (y + 25), 546.8, H - (y + 25))
        y += 39.1
    footer(page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── Macquarie ─────────────────────────────────────────────────────────────────
def render_macquarie(ctx):
    W, H = 595.28, 841.89
    buf, c = _start(ctx, W, H)
    name = ctx.get("account_name") or "Account Holder"
    _ct(c, H, 48.5, 64.5, "MACQUARIE", 16, "Helvetica-Bold")
    _ct(c, H, 546.8, 57.0, f"BSB: {ctx.get('bsb', '')}", 8.5, color=MQ_INK,
        align="right")
    _ct(c, H, 546.7, 68.0, f"Account No: {ctx.get('account_number', '')}", 8.5,
        color=MQ_INK, align="right")
    _ct(c, H, 48.5, 97.8, name, 8.5, "Helvetica-Bold", MQ_INK)
    addr = _addr_lines(ctx.get("account_address", ""))
    for i, line in enumerate(addr[:2]):
        _ct(c, H, 48.5, 108.9 + i * 11.0, line, 8.5, color=MQ_INK)
    _ct(c, H, 48.5, 152.2, "Offset Account Transaction Listing Report", 11,
        "Helvetica-Bold", MQ_INK)
    _ct(c, H, 48.5, 167.8,
        f"From {_long_date(ctx['period_start'])} to {_long_date(ctx['period_end'])}",
        8.5, color=MQ_INK)
    _ct(c, H, 48.5, 190.1, "Account Name:", 8.5, "Helvetica-Bold", MQ_INK)
    _ct(c, H, 48.5, 204.9, name, 8.5, color=MQ_INK)

    cols = [48.5, 186.8, 296.2, 414.3, 546.4]
    c.setFillColor(colors.HexColor("#F2F2F2"))
    c.rect(48.5, H - 243.6, 546.4 - 48.5, 243.6 - 222.8, stroke=0, fill=1)
    c.setStrokeColor(LIGHT_RULE)
    c.setLineWidth(0.6)
    c.rect(48.5, H - 243.6, 546.4 - 48.5, 243.6 - 222.8, stroke=1, fill=0)
    for x in cols[1:-1]:
        c.line(x, H - 222.8, x, H - 243.6)
    for label, x in (("Opening balance", 53.8), ("- Total debits", 191.7),
                     ("+ Total credits", 301.0), ("Closing balance", 419.1)):
        _ct(c, H, x, 236.2, label, 8.5, "Helvetica-Bold", MQ_INK)
    _ct(c, H, 53.8, 257.0, f"{_md(ctx['opening'])} CR", 8.5, "Helvetica-Bold",
        MQ_INK)
    _ct(c, H, 191.7, 257.0, _md(ctx["debits"]), 8.5, color=MQ_INK)
    _ct(c, H, 301.0, 257.0, _md(ctx["credits"]), 8.5, color=MQ_INK)
    _ct(c, H, 419.1, 257.0, f"{_md(ctx['closing'])} CR", 8.5, "Helvetica-Bold",
        MQ_INK)

    def page_header(y0, title=True):
        if title:
            _ct(c, H, 48.5, 288.3, "YOUR TRANSACTIONS", 8.5, "Helvetica-Bold",
                MQ_INK)
            hy = 310.3
        else:
            hy = 60.0
        for text, x in (("DATE", 53.0), ("TRANSACTION", 105.0),
                        ("DESCRIPTION", 180.4), ("DEBITS", 385.7),
                        ("CREDITS", 428.9), ("BALANCE", 478.6)):
            _ct(c, H, x, hy, text, 7.5, "Helvetica-Bold", MQ_INK)
        c.setStrokeColor(MQ_INK)
        c.setLineWidth(0.8)
        c.line(48.5, H - (hy + 5.2), 546.8, H - (hy + 5.2))
        return hy + 16.1

    def notes():
        _ct(c, H, 48.5, 559.0,
            "End of transaction listing report. Provided by Macquarie Bank "
            "Limited ABN 46 008 583 542 AFSL 237502.", 7.5, color=MQ_GREY)
        _ct(c, H, 48.5, 576.3,
            "This report is not a statement and MBL is not responsible for any "
            "reliance on the information in it.", 7.5, color=MQ_GREY)
        _ct(c, H, 48.5, 593.5, "Page 1 of 1", 7.5, color=MQ_GREY)

    y = page_header(310.3)
    _ct(c, H, 53.0, y, _dt(ctx["period_start"]).strftime("%b %Y"), 8.5,
        color=MQ_INK)
    _ct(c, H, 180.4, y, "Opening balance", 8.5, color=MQ_INK)
    _ct(c, H, 542.3, y, f"{ctx['opening']:,.2f} CR", 8.5, color=MQ_INK,
        align="right")
    y += 20.8
    bal = ctx["opening"]
    for it in ctx["items"]:
        if y > 530:
            notes()
            c.showPage()
            y = page_header(60.0, title=False)
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        d = _dt(it["date"]) or datetime.now()
        lines = _card_lines(it, "macquarie")
        kind = ("Funds transfer" if it["income"] else
                {"card": "Purchase", "bpay": "BPAY"}.get(it["method"],
                                                          "Direct debit"))
        _ct(c, H, 53.0, y, d.strftime("%b %-d"), 8.5, color=MQ_INK)
        _ct(c, H, 105.0, y, kind, 8.5, color=MQ_INK)
        _ct(c, H, 180.4, y, _cfit(c, lines[0], "Helvetica", 8.5, 230), 8.5,
            color=MQ_INK)
        if it["income"]:
            _ct(c, H, 469.6, y, f"{it['amount']:,.2f}", 8.5, color=MQ_INK,
                align="right")
        else:
            _ct(c, H, 419.9, y, f"{it['amount']:,.2f}", 8.5, color=MQ_INK,
                align="right")
        _ct(c, H, 542.3, y, f"{bal:,.2f} CR", 8.5, color=MQ_INK, align="right")
        c.setStrokeColor(colors.HexColor("#EEEEEE"))
        c.setLineWidth(0.4)
        c.line(48.5, H - (y + 12), 546.8, H - (y + 12))
        y += 20.8
    if y > 530:
        notes()
        c.showPage()
        y = page_header(60.0, title=False)
    _ct(c, H, 385.7, y, "Closing balance", 8.5, "Helvetica-Bold", MQ_INK)
    _ct(c, H, 542.3, y, f"{ctx['closing']:,.2f} CR", 8.5, "Helvetica-Bold",
        MQ_INK, align="right")
    y += 20.8
    c.setStrokeColor(LIGHT_RULE)
    c.line(48.5, H - (y - 6), 546.8, H - (y - 6))
    notes()
    c.showPage()
    c.save()
    return buf.getvalue()
