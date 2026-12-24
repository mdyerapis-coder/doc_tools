"""Canvas-based renderers for the remaining Australian bank statements.

Each renderer reproduces the exact page geometry (text positions, font sizes,
rules, fills and images) measured from the genuine reference statement in
``test_refs/source``: CommBank Transaction Summary, NAB iSaver, Westpac
Choice and ING Orange Everyday.
"""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.pdfgen import canvas as rl_canvas

import pdf_common
from statement_render import (_ct, _cimg, _cfit, _card_lines, _dt, _md,
                              _dmy, _dmy2, _split_address, _nab_footer, INK)

GREY_BOX = colors.HexColor("#E6E6E6")
GREY_FILL = colors.HexColor("#F0F0F0")
MAROON = colors.HexColor("#611A4A")
ORANGE = colors.HexColor("#ff6600")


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
CBA_YEL = colors.HexColor("#FFC425")


def _cba_table_header(c, H):
    c.setFillColor(CBA_YEL)
    c.rect(56.6, H - 369.7, 538.6 - 56.6, 369.7 - 350.5, stroke=0, fill=1)
    _ct(c, H, 59.5, 363.4, "Date", 10, "Helvetica-Bold")
    _ct(c, H, 124.1, 363.4, "Transaction details", 10, "Helvetica-Bold")
    _ct(c, H, 420.0, 363.4, "Amount", 10, "Helvetica-Bold")
    _ct(c, H, 497.5, 363.4, "Balance", 10, "Helvetica-Bold")


def _cba_footer(c, H):
    _ct(c, H, 56.6, 813.2,
        f"Created {datetime.now().strftime('%d/%m/%y %I:%M%p').lower()} "
        "(Sydney/Melbourne time)", 6)
    _ct(c, H, 56.6, 820.2,
        "While this letter is accurate at the time it’s produced,", 6)
    _ct(c, H, 56.6, 827.1,
        "we’re not responsible for any reliance on this information.", 6)
    _ct(c, H, 458.9, 827.6, "Transaction Summary v1.0.4", 6)


def _cba_subs(it):
    return len([ln for ln in _card_lines(it, "cba")[1:] if ln])


def _count_pages(rows, start, limit, measure):
    """Page count mirroring a draw loop's break rule.

    ``measure(it)`` returns ``(advance, tail)``: the row breaks onto a new
    page when ``yy + tail > limit``, then consumes ``advance``.
    """
    total, yy = 1, start
    for it, _bal in rows:
        advance, tail = measure(it)
        if yy + tail > limit:
            total += 1
            yy = start
        yy += advance
    return total


def _cba_page_count(rows):
    return _count_pages(rows, 382.4, 790, lambda it: (
        18.7 + 11.6 * _cba_subs(it), 11.6 * _cba_subs(it)))


def _cba_draw_row(c, H, it, bal, yy):
    lines = _card_lines(it, "cba")
    subs = [ln for ln in lines[1:] if ln]
    _ct(c, H, 59.5, yy, _short_date(it["date"]), 10)
    _ct(c, H, 124.1, yy, _cfit(c, lines[0], "Helvetica", 10, 300), 10)
    amt = _md(it["amount"]) if it["income"] else f"-{_md(it['amount'])}"
    _ct(c, H, 458.0, yy, amt, 10, align="right")
    _ct(c, H, 535.9, yy, _md(bal), 10, align="right")
    last = yy
    for ln in subs:
        last += 11.6
        _ct(c, H, 124.1, last, _cfit(c, ln, "Helvetica", 10, 300), 10)
    return last


def render_cba(ctx):
    W, H = 595.0, 842.0
    buf, c = _start(ctx, W, H)
    YEL = CBA_YEL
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

    total = _cba_page_count(rows)
    _ct(c, H, 443.0, 92.5, f"1 of {total}", 10)

    _cba_table_header(c, H)
    y = 382.4
    page_no = 1
    for it, bal in rows:
        if y + 11.6 * _cba_subs(it) > 790:
            _cba_footer(c, H)
            c.showPage()
            page_no += 1
            _ct(c, H, 354.5, 75.9, "Account Number", 10)
            _ct(c, H, 443.0, 75.9, f"{bsb6} {acct}", 10)
            _ct(c, H, 354.5, 92.5, "Page", 10)
            _ct(c, H, 443.0, 92.5, f"{page_no} of {total}", 10)
            _cba_table_header(c, H)
            y = 382.4
        last = _cba_draw_row(c, H, it, bal, y)
        c.setStrokeColor(YEL)
        c.setLineWidth(0.7)
        c.line(56.6, H - (last + 6), 538.6, H - (last + 6))
        y = last + 18.7
    _cba_footer(c, H)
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
    # Barcode strips measured from the genuine statement (postal sort marks).
    _cimg(c, H, "nab_barcode_left.png", 8.6, 109.7, 28.7, 202.6)
    _cimg(c, H, "nab_barcode_vert.png", 17.0, 652.0, 21.0, 742.2)
    _cimg(c, H, "nab_barcode_top.png", 72.1, 144.4, 278.2, 158.3)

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

    rows = []
    bal = ctx["opening"]
    rows.append((None, "Brought forward", 0.0, 0.0, bal))
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        deb = it["amount"] if not it["income"] else 0.0
        cre = it["amount"] if it["income"] else 0.0
        rows.append((it, None, deb, cre, bal))

    # Genuine NAB rows: particulars on the first line, dotted leader + amount
    # on the second; the date prints only on a day's first row and the running
    # balance only on its last row.
    txns = [r for r in rows if r[0] is not None]
    last_of_day = set()
    for idx in range(len(txns) - 1, -1, -1):
        day = txns[idx][0]["date"]
        if not any(txns[j][0]["date"] == day for j in range(idx + 1, len(txns))):
            last_of_day.add(idx)

    def row_pages():
        n, yy = 1, 395.7  # 384.7 brought-forward row + 11
        for _ in txns:
            if yy > 758:
                n += 1
                yy = 395.7
            yy += 22
        return n

    def draw_txn(it, bal, yy, show_date, show_bal):
        lines = _card_lines(it, "nab")
        if show_date:
            _ct(c, H, 95.0, yy, _short_date(it["date"]), 10, "Serif",
                align="right")
        _ct(c, H, 104.2, yy, _cfit(c, lines[0], "Serif", 10, 260), 10, "Serif")
        yy += 11
        if it["income"]:
            amt_x, amt = 471.6, f"{it['amount']:,.2f}"
        else:
            amt_x, amt = 397.0, f"{it['amount']:,.2f}"
        start = amt_x - c.stringWidth(amt, "Serif", 10) - 3
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(0.5)
        c.setDash(0.8, 2.2)
        c.line(104.2, H - yy, start, H - yy)
        c.restoreState()
        _ct(c, H, amt_x, yy, amt, 10, "Serif", align="right")
        if show_bal:
            _ct(c, H, 552.8, yy, f"{bal:,.2f} Cr", 10, "Serif", align="right")

    total = row_pages()
    page_no = 1
    y = 384.7
    _ct(c, H, 95.0, y, _short_date(ctx["period_start"]), 10, "Serif",
        align="right")
    _ct(c, H, 104.2, y, "Brought forward", 10, "Serif")
    _ct(c, H, 552.8, y, f"{_md(ctx['opening'])} Cr", 10, "Serif", align="right")
    y += 11
    prev_date = None
    for idx, (it, _label, _deb, _cre, bal) in enumerate(txns):
        if y > 758:
            _ct(c, H, 104.2, y + 11, "Carried forward", 10, "Serif-Bold")
            _ct(c, H, 552.8, y + 11, f"{bal:,.2f} Cr", 10, "Serif-Bold",
                align="right")
            _nab_footer(c, H, ctx, page_no, total)
            c.showPage()
            page_no += 1
            y = 384.7
            _ct(c, H, 104.2, y, "Brought forward", 10, "Serif")
            _ct(c, H, 552.8, y, f"{bal:,.2f} Cr", 10, "Serif", align="right")
            y += 11
            prev_date = None
        show_date = it["date"] != prev_date
        draw_txn(it, bal, y, show_date, idx in last_of_day)
        prev_date = it["date"]
        y += 22
    _nab_footer(c, H, ctx, page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()


# ── Westpac ───────────────────────────────────────────────────────────────────
WP_PITCH = 14.4


def _wp_nlines(it):
    if it == "open":
        return 1
    return 1 + len([ln for ln in _card_lines(it, "westpac")[1:] if ln])


def _wp_page_count(rows):
    return _count_pages(rows, 364.7, 730, lambda it: (
        _wp_nlines(it) * WP_PITCH, (_wp_nlines(it) - 1) * WP_PITCH))


def _wp_footer(c, H, ctx, page_no, total):
    _ct(c, H, 62.3, 774.8,
        "Westpac Banking Corporation ABN 33 007 457 141 AFSL and "
        "Australian credit licence 233714", 6.98)
    _ct(c, H, 536.1, 774.8,
        f"Statement No. {ctx['stmt_no'].lstrip('ST').lstrip('0') or '1'}"
        f"    Page {page_no} of {total}", 9.94, "Helvetica-Bold",
        align="right")


def _wp_draw_entry(c, H, it, bal, y, shade, open_date=""):
    lines = [] if it == "open" else _card_lines(it, "westpac")
    n = _wp_nlines(it)
    if shade:
        c.setFillColor(GREY_FILL)
        c.rect(57.5, H - (y + 5.9), 556.2 - 57.5,
               17.8 + WP_PITCH * (n - 1), stroke=0, fill=1)
    if it == "open":
        _ct(c, H, 67.1, y, _dmy2(open_date), 9, "Helvetica-Bold")
        _ct(c, H, 115.1, y, "STATEMENT OPENING BALANCE", 9, "Helvetica-Bold")
        _ct(c, H, 541.9, y, _md(bal), 9, "Helvetica-Bold", align="right")
        return y + WP_PITCH
    _ct(c, H, 67.1, y, _dmy2(it["date"]), 9)
    _ct(c, H, 115.1, y, _cfit(c, lines[0], "Helvetica", 9, 250), 9)
    last = y
    for ln in lines[1:]:
        if ln:
            last += WP_PITCH
            _ct(c, H, 115.1, last, _cfit(c, ln, "Helvetica", 9, 250), 9)
    if not it["income"]:
        _ct(c, H, 393.3, last, f"{it['amount']:,.2f}", 9, align="right")
    else:
        _ct(c, H, 474.7, last, f"{it['amount']:,.2f}", 9, align="right")
    _ct(c, H, 541.9, last, f"{bal:,.2f}", 9, align="right")
    return last + WP_PITCH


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
    _ct(c, H, 311.7, 274.4, "Closing Balance", 9.94)
    _ct(c, H, 541.4, 274.4, _signed(ctx["closing"]), 9.94,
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

    rows = [("open", ctx["opening"])]
    bal = ctx["opening"]
    for it in ctx["items"]:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        rows.append((it, bal))

    total = _wp_page_count(rows)
    y = 364.7
    page_no = 1
    for idx, (it, bal) in enumerate(rows):
        if y + (_wp_nlines(it) - 1) * WP_PITCH > 730:
            _wp_footer(c, H, ctx, page_no, total)
            c.showPage()
            page_no += 1
            y = 364.7
        y = _wp_draw_entry(c, H, it, bal, y, idx % 2 == 0,
                           ctx["period_start"])
    _wp_footer(c, H, ctx, page_no, total)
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
    # Vector bar band matching the genuine postal-barcode area; no digits or
    # postal identifiers are reproduced, even when the watermark is off.
    c.setFillColor(colors.HexColor("#666666"))
    x = 74.9
    i = 0
    while x < 284.2:
        height = 14.4 if i % 3 else 9.6
        width = 1.5 if i % 4 else 2.4
        c.rect(x, H - 129.2, width, height, stroke=0, fill=1)
        x += width + (1.4 if i % 2 else 2.2)
        i += 1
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
    bsb = ctx.get("bsb", "")
    pairs = [
        ("Client number: ", "Not issued"),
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
    # Page count uses the same break rule as the draw loop.
    total, yy = 1, 523.2
    for it, _bal in rows:
        nlines = 1 + len([ln for ln in _card_lines(it, "ing")[1:] if ln])
        if yy + nlines * 10.61 > 780:
            total += 1
            yy = 523.2
        yy += nlines * 10.61

    y = 523.2
    page_no = 1
    for it, bal in rows:
        lines = _card_lines(it, "ing")
        nlines = 1 + len([ln for ln in lines[1:] if ln])
        if y + nlines * 10.61 > 780:
            footer(page_no, total)
            c.showPage()
            page_no += 1
            y = 523.2
        _ct(c, H, 38.4, y, _dmy(it["date"]), 10.2)
        _ct(c, H, 103.4, y, _cfit(c, lines[0], "Helvetica", 10.2, 180), 10.2)
        if it["income"]:
            _ct(c, H, 389.8, y, f"{it['amount']:,.2f}", 10.2)
        else:
            _ct(c, H, 293.5, y, f"-{it['amount']:,.2f}", 10.2)
        _ct(c, H, 477.6, y, f"{bal:,.2f}", 10.2)
        yy = y
        for ln in lines[1:]:
            if ln:
                yy += 10.61
                _ct(c, H, 103.4, yy, _cfit(c, ln, "Helvetica", 10.2, 180), 10.2)
        y += nlines * 10.61
    footer(page_no, total)
    c.showPage()
    c.save()
    return buf.getvalue()
