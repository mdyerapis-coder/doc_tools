"""Per-bank account statement renderers modelled on genuine Australian bank
statements (Westpac, CommBank, ANZ, NAB, ING, Suncorp, Macquarie, Bendigo/Up).

Each renderer reproduces the bank's real structure: letterhead, holder block,
balance summary wording/notation, transaction table columns, date formats,
opening-row wording, amount/balance notation, sub-lines and footer legal line.
"""
import html
import io
import zlib
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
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


# ── helpers ───────────────────────────────────────────────────────────────────
def _esc(s) -> str:
    return html.escape(str(s or ""), quote=False)


def _p(text, size=8, bold=False, italic=False, align=TA_LEFT,
       color=INK, indent=0, leading=None):
    name = "Helvetica-Bold" if bold else (
        "Helvetica-Oblique" if italic else "Helvetica")
    st = ParagraphStyle("s", fontName=name, fontSize=size,
                        leading=leading or size * 1.25, textColor=color,
                        alignment=align, leftIndent=indent)
    return Paragraph(text, st)


def _pe(text, size=8, bold=False, italic=False, align=TA_LEFT,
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


def _dmon_y(iso):
    d = _dt(iso)
    return f"{d.day} {d.strftime('%b')} {d.year}" if d else iso


def _dd_mon(iso):
    d = _dt(iso)
    return f"{d.day:02d} {d.strftime('%b').upper()}" if d else iso


def _mon_d(iso):
    d = _dt(iso)
    return f"{d.strftime('%b')} {d.day}" if d else iso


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


def _table(data, widths, extra=None, repeat=True):
    t = Table(data, colWidths=widths, repeatRows=1 if repeat else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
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
        c.line(SIDE_M, BOT_M - 3 * mm, W - SIDE_M, BOT_M - 3 * mm)
        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 6)
        right = (right_fmt(doc.page) if right_fmt else f"Page {doc.page}")
        avail = (W - 2 * SIDE_M) - c.stringWidth(right, "Helvetica", 6) - 4 * mm
        txt = footer_left
        while txt and c.stringWidth(txt, "Helvetica", 6) > avail:
            txt = txt[:-2] + "…" if len(txt) > 2 else ""
        c.drawString(SIDE_M, BOT_M - 7 * mm, txt)
        c.drawRightString(W - SIDE_M, BOT_M - 7 * mm, right)
        c.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=left_mm * mm, rightMargin=left_mm * mm,
        topMargin=top_mm * mm, bottomMargin=BOT_M + 6 * mm,
        title=doc_title or f"{bank['name']} Account Statement",
        author=bank.get("full_name", ""), subject="Account Statement")
    doc.build(story, onFirstPage=_on, onLaterPages=_on)
    return buf.getvalue()


def _hdr(text, right=False):
    return _pe(text, 7, bold=True, align=TA_RIGHT if right else TA_LEFT,
               color=INK_SOFT)


def _card_lines(it, bank_key):
    """Description sub-lines matching the bank's genuine transaction layout."""
    if bank_key == "anz":
        if it["income"]:
            return ["ANZ INTERNET BANKING TRANSFER", it["cp"]]
        if it["method"] == "card":
            return [f"VISA PURCHASE {it['name']}"[:48], it["cp"]]
        return [f"ANZ MOBILE BANKING PAYMENT {it['receipt']}", f"TO {it['cp']}"]
    if bank_key == "westpac":
        if it["income"]:
            return [f"Deposit-Salary {it['cp']}"[:50], it["cp"]]
        if it["method"] == "card":
            return [f"Debit Card Purchase {it['name']}"[:50], it["cp"]]
        return [f"Payment By Authority To {it['cp']}"[:50], it["cp"]]
    if bank_key == "cba":
        if it["income"]:
            return [it["name"][:48], it["cp"]]
        if it["method"] == "card":
            return [it["name"][:48], f"Card xx{it['card']}"]
        return [it["name"][:48], "CommBank App m"]
    if bank_key == "nab":
        if it["income"]:
            return [f"Deposit {it['cp']}"[:52], it["cp"]]
        if it["method"] == "card":
            return [f"Visa Purchase {it['name']}"[:52], it["cp"]]
        return [f"Internet Transfer {it['name']}"[:52], it["cp"]]
    return [it["name"][:52], it["cp"]]


# ── NAB ───────────────────────────────────────────────────────────────────────
def _render_nab(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p("NAB", 20, bold=True),
            _pe(ctx["account_name"] or "Account Holder", 9, bold=True)]
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 8))
    left.append(_pe("For further information call 13 22 65 for Personal "
                    "Accounts or 13 10 12 for Business Accounts.", 6.5,
                    color=INK_SOFT))

    def _cr(v):
        return f"${abs(v):,.2f} CR" if v >= 0 else f"${abs(v):,.2f} DR"

    bal = [
        [_pe("Opening balance", 7.5), _pe(_cr(ctx["opening"]), 7.5, bold=True, align=TA_RIGHT)],
        [_pe("Total credits", 7.5), _pe(f"${ctx['credits']:,.2f}", 7.5, align=TA_RIGHT)],
        [_pe("Total debits", 7.5), _pe(f"${ctx['debits']:,.2f}", 7.5, align=TA_RIGHT)],
        [_pe("Closing balance", 7.5), _pe(_cr(ctx["closing"]), 7.5, bold=True, align=TA_RIGHT)],
    ]
    right = [_pe("Account Balance Summary", 9, bold=True),
             _table(bal, [usable * 0.16, usable * 0.13], repeat=False,
                    extra=[("LINEBELOW", (0, 3), (-1, 3), 0.5, RULE)]),
             Spacer(1, 2 * mm),
             _pe(f"Statement starts {_long(ctx['period_start'])}", 7.5),
             _pe(f"Statement ends {_long(ctx['period_end'])}", 7.5)]
    head = Table([[left, right]], colWidths=[usable * 0.58, usable * 0.42])
    head.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm)]

    outlet = [_pe("Outlet Details", 8, bold=True),
              _pe(ctx["account_address"] or "", 7.5)]
    acct = [_pe("Account Details", 8, bold=True),
            _pe(ctx["account_name"] or "Account Holder", 7.5),
            _table([[ _pe("BSB number", 7.5), _pe(ctx["bsb"], 7.5, bold=True)],
                    [ _pe("Account number", 7.5), _pe(ctx["account_number"], 7.5, bold=True)]],
                   [usable * 0.16, usable * 0.20], repeat=False)]
    det = Table([[outlet, acct]], colWidths=[usable * 0.5, usable * 0.5])
    det.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st += [det, Spacer(1, 2 * mm), _pe("Transaction Details", 10, bold=True),
           Spacer(1, 1 * mm)]

    hdr = [_hdr("Date"), _hdr("Particulars"), _hdr("Debits", True),
           _hdr("Credits", True), _hdr("Balance", True)]
    ob = [_pe(""), _pe("Brought forward", 7.5, italic=True), _pe(""),
          _pe(""), _pe(_cr(ctx["opening"]), 7.5, align=TA_RIGHT)]
    data = [hdr, ob]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        lines = _card_lines(it, "nab")
        desc = [_pe(lines[0], 7.5)] + [_pe(x, 6.8, color=INK_SOFT, indent=8)
                                       for x in lines[1:] if x]
        data.append([
            _pe(_dmon_y(it["date"]), 7.5), desc,
            _pe("" if it["income"] else _m(it["amount"]), 7.5, align=TA_RIGHT),
            _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_cr(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.13, usable * 0.47, usable * 0.12, usable * 0.12, usable * 0.16]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    st.append(Spacer(1, 2 * mm))
    st.append(_pe("Please retain this statement for taxation purposes", 6.5,
                  color=INK_SOFT))
    return _build(st, bank, _footer_left(
        bank, f"Statement number {ctx['stmt_no']}"), ctx["doc_title"], ctx)


# ── CommBank ──────────────────────────────────────────────────────────────────
def _render_cba(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    head_l = [_p("Commonwealth Bank of Australia", 11, bold=True),
              _pe("ABN 48 123 123 124 AFSL and Australian credit license 234945",
                  6.5, color=INK_SOFT)]
    head_r = [_pe("Transaction Summary", 11, bold=True, align=TA_RIGHT),
              _pe(f"(Page 1)", 7, align=TA_RIGHT),
              _table([[ _pe("Account Number", 7), _pe(ctx["account_number"], 7)],
                      [ _pe("BSB", 7), _pe(ctx["bsb"], 7)],
                      [ _pe("Statement Period", 7),
                        _pe(f"{_dmy2(ctx['period_start'])}-{_dmy2(ctx['period_end'])}", 7)],
                      [ _pe("Closing Balance", 7),
                        _pe(_md(ctx["closing"]), 7, bold=True)]],
                     [usable * 0.16, usable * 0.20], repeat=False)]
    head = Table([[head_l, head_r]], colWidths=[usable * 0.55, usable * 0.45])
    head.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm)]
    if ctx["account_name"]:
        st.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        st.append(_pe(ctx["account_address"], 8))
    st.append(_pe(ctx["statement_date"] and _dmy(ctx["statement_date"]) or "",
                  8))
    st.append(Spacer(1, 1 * mm))
    st.append(_pe(f"Dear {ctx['account_name'] or 'Customer'},", 8))
    st.append(_pe(f"Here's your account information and a list of transactions "
                  f"from {_dmy2(ctx['period_start'])}-{_dmy2(ctx['period_end'])}.",
                  8))
    st.append(Spacer(1, 1 * mm))
    st.append(_pe("Note: Please check that the entries listed on this statement "
                  "are correct. For further information on your account "
                  "including details of features, fees, any errors or "
                  "complaints, please contact us on the details above.",
                  6.8, color=INK_SOFT))
    st.append(Spacer(1, 2 * mm))
    st.append(_table([
        [ _pe("Account name", 7.5), _pe(ctx["account_name"], 7.5)],
        [ _pe("BSB", 7.5), _pe(ctx["bsb"], 7.5)],
        [ _pe("Account number", 7.5), _pe(ctx["account_number"], 7.5)],
        [ _pe("Account type", 7.5), _pe("Smart Access", 7.5)],
        [ _pe("Date opened", 7.5), _pe("", 7.5)],
    ], [usable * 0.22, usable * 0.40], repeat=False))
    st.append(Spacer(1, 2 * mm))

    hdr = [_hdr("Date"), _hdr("Transaction details"), _hdr("Amount", True),
           _hdr("Balance", True)]
    year = (ctx["period_start"] or "")[:4]
    ob = [_pe(""), _pe(f"{year} OPENING BALANCE", 7.5),
          _pe(""), _pe(_md(ctx["opening"]), 7.5, align=TA_RIGHT)]
    data = [hdr, ob]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        lines = _card_lines(it, "cba")
        desc = [_pe(lines[0], 7.5)] + [_pe(x, 6.8, color=INK_SOFT, indent=8)
                                       for x in lines[1:] if x]
        amt = f"${it['amount']:,.2f}" if it["income"] else f"-${it['amount']:,.2f}"
        data.append([_pe(_dmon_y(it["date"]), 7.5), desc,
                     _pe(amt, 7.5, align=TA_RIGHT),
                     _pe(_md(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.14, usable * 0.56, usable * 0.14, usable * 0.16]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    created = datetime.now().strftime("%d/%m/%y %I:%M%p").lower()
    st.append(Spacer(1, 3 * mm))
    st.append(_pe("While this letter is accurate at the time it's produced, "
                  "we're not responsible for any reliance on this information.",
                  6.5, color=INK_SOFT))
    return _build(st, bank, f"Created {created} (Sydney/Melbourne time)   "
                            "Transaction Summary v1.0.4", ctx["doc_title"], ctx)


# ── ANZ ───────────────────────────────────────────────────────────────────────
def _render_anz(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    st = []
    top = Table([[
        [_p("ANZ ACCESS ADVANTAGE STATEMENT", 11, bold=True)],
        [_pe(f"STATEMENT NUMBER {ctx['stmt_no'].lstrip('ST').lstrip('0') or '1'}",
             8, bold=True, align=TA_RIGHT),
         _pe(f"{_long(ctx['period_start']).upper()} TO "
             f"{_long(ctx['period_end']).upper()}", 7.5, align=TA_RIGHT)]],
    ], colWidths=[usable * 0.55, usable * 0.45])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st += [top, Spacer(1, 3 * mm)]
    if ctx["account_name"]:
        st.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        st.append(_pe(ctx["account_address"], 8))
    st.append(Spacer(1, 3 * mm))
    st.append(_pe("WELCOME TO YOUR ANZ ACCOUNT AT A GLANCE", 10, bold=True))
    st.append(Spacer(1, 1 * mm))
    left = [_pe("Account Details", 8, bold=True),
            _pe(ctx["account_name"] or "Account Holder", 8, bold=True),
            _table([[ _pe("Branch Number (BSB)", 7.5), _pe(ctx["bsb"], 7.5)],
                    [ _pe("Account Number", 7.5), _pe(ctx["account_number"], 7.5)]],
                   [usable * 0.20, usable * 0.25], repeat=False)]
    right = _table([
        [_pe("Opening Balance:", 7.5), _pe(_md(ctx["opening"]), 8, bold=True, align=TA_RIGHT)],
        [_pe("Total Deposits:", 7.5), _pe(_md(ctx["credits"]), 8, bold=True, align=TA_RIGHT)],
        [_pe("Total Withdrawals:", 7.5), _pe(_md(ctx["debits"]), 8, bold=True, align=TA_RIGHT)],
        [_pe("Closing Balance:", 7.5), _pe(_md(ctx["closing"]), 8, bold=True, align=TA_RIGHT)],
    ], [usable * 0.20, usable * 0.18], repeat=False)
    glance = Table([[left, right]], colWidths=[usable * 0.5, usable * 0.5])
    glance.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st += [glance, Spacer(1, 3 * mm)]
    st.append(_pe("NEED TO GET IN TOUCH?", 8, bold=True))
    st.append(_table([[_pe("ANZ Internet Banking", 7.5),
                       _pe("anz.com", 7.5),
                       _pe("Enquiries: 13 13 14", 7.5),
                       _pe("Lost/Stolen Card: 1800 033 844", 7.5)]],
                     [usable * 0.22, usable * 0.18, usable * 0.28, usable * 0.32],
                     repeat=False))
    st += [Spacer(1, 3 * mm), _pe("Transaction Details", 10, bold=True),
           _pe("Please retain this statement for taxation purposes", 6.8,
               color=INK_SOFT), Spacer(1, 1 * mm)]
    hdr = [_hdr("Date"), _hdr("Transaction Details"),
           _hdr("Withdrawals ($)", True), _hdr("Deposits ($)", True),
           _hdr("Balance ($)", True)]
    data = [hdr, [_pe(""), _pe("OPENING BALANCE", 7.5), _pe(""), _pe(""),
                  _pe(_m(ctx["opening"]), 7.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        lines = _card_lines(it, "anz")
        desc = [_pe(lines[0], 7.5)] + [_pe(x, 6.8, color=INK_SOFT, indent=8)
                                       for x in lines[1:] if x]
        data.append([
            _pe(_dd_mon(it["date"]), 7.5), desc,
            _pe("" if it["income"] else _m(it["amount"]), 7.5, align=TA_RIGHT),
            _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_m(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.09, usable * 0.47, usable * 0.15, usable * 0.14, usable * 0.15]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(
        bank, "AFSL 234527. Aust. Credit Licence No. 234527."),
        ctx["doc_title"], ctx)


# ── Westpac ───────────────────────────────────────────────────────────────────
def _render_westpac(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p("Westpac Choice", 12, bold=True)]
    if ctx["account_name"]:
        left.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 8))
    def _sgn(v):
        return f"+ ${v:,.2f}" if v >= 0 else f"- ${abs(v):,.2f}"
    right = [
        _pe("Statement Period", 7, bold=True, align=TA_RIGHT),
        _pe(f"{_long(ctx['period_start'])} - {_long(ctx['period_end'])}", 7.5,
            align=TA_RIGHT),
        Spacer(1, 1 * mm),
        _table([[ _pe("Account Name", 7), _pe(ctx["account_name"], 7, align=TA_RIGHT)],
                [ _pe("Customer ID", 7), _pe(ctx["account_number"], 7, align=TA_RIGHT)],
                [ _pe("BSB", 7), _pe(ctx["bsb"], 7, align=TA_RIGHT)],
                [ _pe("Account Number", 7), _pe(ctx["account_number"], 7, align=TA_RIGHT)]],
               [usable * 0.16, usable * 0.22], repeat=False),
        Spacer(1, 1 * mm),
        _table([[ _pe("Opening Balance", 7.5), _pe(_sgn(ctx["opening"]), 7.5, bold=True, align=TA_RIGHT)],
                [ _pe("Total Credits", 7.5), _pe(f"+ ${ctx['credits']:,.2f}", 7.5, align=TA_RIGHT)],
                [ _pe("Total Debits", 7.5), _pe(f"- ${ctx['debits']:,.2f}", 7.5, align=TA_RIGHT)],
                [ _pe("Closing Balance", 7.5), _pe(_sgn(ctx["closing"]), 7.5, bold=True, align=TA_RIGHT)]],
               [usable * 0.16, usable * 0.22], repeat=False),
    ]
    head = Table([[left, right]], colWidths=[usable * 0.52, usable * 0.48])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 4 * mm),
          _pe("TRANSACTIONS", 10, bold=True),
          _pe("Please check all entries on this statement and promptly inform "
              "Westpac of any possible error or unauthorised transaction", 6.8,
              italic=True, color=INK_SOFT),
          Spacer(1, 1 * mm)]
    hdr = [_hdr("DATE"), _hdr("TRANSACTION DESCRIPTION"), _hdr("DEBIT", True),
           _hdr("CREDIT", True), _hdr("BALANCE", True)]
    data = [hdr, [_pe(""), _pe("STATEMENT OPENING BALANCE", 7.5), _pe(""),
                  _pe(""), _pe(_m(ctx["opening"]), 7.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        lines = _card_lines(it, "westpac")
        desc = [_pe(lines[0], 7.5)] + [_pe(x, 6.8, color=INK_SOFT, indent=8)
                                       for x in lines[1:] if x]
        data.append([
            _pe(_dmy2(it["date"]), 7.5), desc,
            _pe("" if it["income"] else _m(it["amount"]), 7.5, align=TA_RIGHT),
            _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_m(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.10, usable * 0.50, usable * 0.12, usable * 0.12, usable * 0.16]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(
        bank, f"Statement No. {ctx['stmt_no'].lstrip('ST').lstrip('0') or '1'}"),
        ctx["doc_title"], ctx)


# ── ING ───────────────────────────────────────────────────────────────────────
def _render_ing(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p("Orange Everyday statement", 12, bold=True)]
    if ctx["account_name"]:
        left.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 8))
    digits = "".join(c for c in ctx["account_number"] if c.isdigit())
    right = _table([
        [ _pe("Client number:", 7.5), _pe(digits[:8] or "00000000", 7.5)],
        [ _pe("BSB number:", 7.5), _pe(ctx["bsb"], 7.5)],
        [ _pe("Orange Everyday number:", 7.5), _pe(digits, 7.5)],
        [ _pe("Statement number:", 7.5),
          _pe(ctx["stmt_no"].lstrip("ST").lstrip("0") or "1", 7.5)],
        [ _pe("Statement from:", 7.5),
          _pe(f"{_dmy(ctx['period_start'])} to {_dmy(ctx['period_end'])}", 7.5)],
    ], [usable * 0.22, usable * 0.26], repeat=False)
    head = Table([[left, right]], colWidths=[usable * 0.48, usable * 0.52])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm), _pe("Balance", 9, bold=True), Spacer(1, 1 * mm)]
    st.append(_table([[
        _pe("Opening balance", 7), _pe("Total money in", 7),
        _pe("Total money out", 7), _pe("Closing balance", 7)],
        [_pe(_md(ctx["opening"]), 8), _pe(_md(ctx["credits"]), 8),
         _pe(f"-{_md(ctx['debits'])}", 8), _pe(_md(ctx["closing"]), 8)]],
        [usable * 0.25] * 4, repeat=False,
        extra=[("LINEBELOW", (0, 0), (-1, 0), 0.4, RULE_LT)]))
    st += [Spacer(1, 3 * mm), _pe("Transactions", 9, bold=True),
           _pe("Account name: Orange Everyday", 7.5), Spacer(1, 1 * mm)]
    hdr = [_hdr("Date"), _hdr("Details"), _hdr("Money out $", True),
           _hdr("Money in $", True), _hdr("Balance $", True)]
    data = [hdr]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        if it["income"]:
            main = f"Deposit - Receipt {it['receipt']}"
        elif it["method"] == "card":
            main = f"Visa Purchase - Receipt {it['receipt']}"
        elif it["method"] == "bpay":
            main = f"BPAY - Receipt {it['receipt']}"
        else:
            main = f"Internal Transfer - Receipt {it['receipt']}"
        desc = [_pe(main, 7.5), _pe(it["cp"], 6.8, color=INK_SOFT, indent=8)]
        if not it["income"] and it["method"] == "card":
            desc.append(_pe(f"Date {it['eff']} Card {it['card']}", 6.8,
                            color=INK_SOFT, indent=8))
        data.append([
            _pe(_dmy(it["date"]), 7.5), desc,
            _pe(f"-{_m(it['amount'])}" if not it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_m(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.11, usable * 0.47, usable * 0.14, usable * 0.13, usable * 0.15]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(bank), ctx["doc_title"], ctx,
                  right_fmt=lambda p: f"Page {p}")


# ── Suncorp ───────────────────────────────────────────────────────────────────
def _render_suncorp(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p("SUNCORP", 14, bold=True),
            _pe("Everyday Basics Account", 9)]
    right = []
    if ctx["account_name"]:
        right.append(_pe(ctx["account_name"], 8.5, bold=True, align=TA_RIGHT))
    if ctx["account_address"]:
        right.append(_pe(ctx["account_address"], 8, align=TA_RIGHT))
    head = Table([[left, right]], colWidths=[usable * 0.55, usable * 0.45])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm), _pe("Account Summary", 9, bold=True)]
    summary = _table([
        [ _pe("BSB Number", 7.5), _pe(ctx["bsb"], 7.5, bold=True),
          _pe("Opening Balance", 7.5), _pe(_md(ctx["opening"]), 7.5, bold=True, align=TA_RIGHT)],
        [ _pe("Account Number", 7.5), _pe(ctx["account_number"], 7.5, bold=True),
          _pe("Total Withdrawals", 7.5), _pe(f"{_md(ctx['debits'])}-", 7.5, bold=True, align=TA_RIGHT)],
        [ _pe("Statement Period", 7.5),
          _pe(f"{_dmy(ctx['period_start'])} - {_dmy(ctx['period_end'])}", 7.5),
          _pe("Total Deposits", 7.5), _pe(f"{_md(ctx['credits'])}+", 7.5, bold=True, align=TA_RIGHT)],
        [ _pe("", 7.5), _pe("", 7.5), _pe("Closing Balance", 7.5),
          _pe(_md(ctx["closing"]), 7.5, bold=True, align=TA_RIGHT)],
    ], [usable * 0.16, usable * 0.22, usable * 0.22, usable * 0.20], repeat=False)
    st += [summary, Spacer(1, 3 * mm), _pe("Account Transactions", 9, bold=True),
           Spacer(1, 1 * mm)]
    hdr = [_hdr("DATE"), _hdr("TRANSACTION DETAILS"), _hdr("WITHDRAWAL", True),
           _hdr("DEPOSIT", True), _hdr("BALANCE", True)]
    d0 = _dt(ctx["period_start"])
    ob_date = f"{d0.day:02d} {d0.strftime('%b')}" if d0 else ""
    data = [hdr, [_pe(ob_date, 7.5), _pe("Opening Balance", 7.5), _pe(""),
                  _pe(""), _pe(_m(ctx["opening"]), 7.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        d = _dt(it["date"])
        dcell = [_pe(f"{d.day:02d} {d.strftime('%b')}" if d else it["date"], 7.5),
                 _pe(str(d.year) if d else "", 7, color=INK_SOFT)]
        desc = [_pe(it["name"][:44], 7.5)]
        if it["cp"] != it["name"]:
            desc.append(_pe(it["cp"], 6.8, color=INK_SOFT, indent=8))
        data.append([dcell, desc,
                     _pe("" if it["income"] else _m(it["amount"]), 7.5, align=TA_RIGHT),
                     _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
                     _pe(_m(bal), 7.5, align=TA_RIGHT)])
    cw = [usable * 0.10, usable * 0.46, usable * 0.15, usable * 0.14, usable * 0.15]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(bank), ctx["doc_title"], ctx)


# ── Macquarie ─────────────────────────────────────────────────────────────────
def _render_macquarie(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p("MACQUARIE", 14, bold=True)]
    if ctx["account_name"]:
        left.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 8))
    right = _table([[ _pe("BSB:", 7.5), _pe(ctx["bsb"], 7.5)],
                    [ _pe("Account No:", 7.5), _pe(ctx["account_number"], 7.5)]],
                   [usable * 0.12, usable * 0.18], repeat=False)
    head = Table([[left, right]], colWidths=[usable * 0.6, usable * 0.4])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 2 * mm),
          _pe("Offset Account Transaction Listing Report", 10, bold=True),
          _pe(f"From {_long(ctx['period_start'])} to {_long(ctx['period_end'])}", 8),
          Spacer(1, 1 * mm),
          _pe(f"Account Name: {ctx['account_name'] or ''}", 7.5),
          Spacer(1, 1 * mm)]

    def _cr(v):
        return f"{_m(v)} CR" if v >= 0 else f"{_m(v)} DR"

    st.append(_table([[
        _pe("Opening balance", 7), _pe("- Total debits", 7),
        _pe("+ Total credits", 7), _pe("Closing balance", 7)],
        [_pe(_cr(ctx["opening"]), 8), _pe(_m(ctx["debits"]), 8),
         _pe(_m(ctx["credits"]), 8), _pe(_cr(ctx["closing"]), 8)]],
        [usable * 0.25] * 4, repeat=False,
        extra=[("LINEBELOW", (0, 0), (-1, 0), 0.4, RULE_LT)]))
    st += [Spacer(1, 3 * mm), _pe("YOUR TRANSACTIONS", 8, bold=True),
           Spacer(1, 1 * mm)]
    hdr = [_hdr("DATE"), _hdr("TRANSACTION"), _hdr("DESCRIPTION"),
           _hdr("DEBITS", True), _hdr("CREDITS", True), _hdr("BALANCE", True)]
    d0 = _dt(ctx["period_start"])
    data = [hdr, [_pe(f"{d0.strftime('%b %Y')}" if d0 else "", 7.5),
                  _pe("Opening balance", 7.5), _pe(""), _pe(""), _pe(""),
                  _pe(_cr(ctx["opening"]), 7.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        if it["income"]:
            ttype = "Funds transfer"
        elif it["method"] == "card":
            ttype = "Purchase"
        elif it["method"] == "bpay":
            ttype = "BPAY"
        else:
            ttype = "Direct debit"
        data.append([
            _pe(_mon_d(it["date"]), 7.5), _pe(ttype, 7.5),
            _pe(it["cp"][:44], 7.5),
            _pe("" if it["income"] else _m(it["amount"]), 7.5, align=TA_RIGHT),
            _pe(_m(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
            _pe(_cr(bal), 7.5, align=TA_RIGHT)])
    data.append([_pe(""), _pe(""), _pe("Closing balance", 7.5, bold=True),
                 _pe(""), _pe(""),
                 _pe(_cr(ctx["closing"]), 7.5, bold=True, align=TA_RIGHT)])
    cw = [usable * 0.10, usable * 0.17, usable * 0.30, usable * 0.12,
          usable * 0.12, usable * 0.19]
    st.append(_table(data, cw, extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -2), 0.25, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.5, RULE)]))
    st.append(Spacer(1, 2 * mm))
    st.append(_pe("This report is not a statement and MBL is not responsible for "
                  "any reliance on the information in it.", 6.5, color=INK_SOFT))
    return _build(st, bank, _footer_left(
        bank, "End of transaction listing report."), ctx["doc_title"], ctx)


# ── Bendigo / Up ──────────────────────────────────────────────────────────────
def _render_bendigo(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    d = _dt(ctx["period_end"]) or datetime.now()
    left = [_p(f"{d.strftime('%B %Y')} Statement", 14, bold=True),
            _pe("Up is a brand of Bendigo and Adelaide Bank Limited", 6.5,
                color=INK_SOFT),
            _pe("ABN 11 068 049 178, AFSL and Australian Credit Licence No. "
                "237879", 6.5, color=INK_SOFT)]
    right = []
    if ctx["account_name"]:
        right.append(_pe(ctx["account_name"], 8.5, bold=True, align=TA_RIGHT))
    if ctx["account_address"]:
        right.append(_pe(ctx["account_address"], 8, align=TA_RIGHT))
    right.append(_pe(f"BSB {ctx['bsb']}    Account {ctx['account_number']}", 7.5,
                     align=TA_RIGHT))
    head = Table([[left, right]], colWidths=[usable * 0.55, usable * 0.45])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm), _pe("Summary", 9, bold=True)]
    st.append(_table([[
        _pe("Opening Balance", 7), _pe("Money In", 7),
        _pe("Money Out", 7), _pe("Closing Balance", 7)],
        [_pe(_md(ctx["opening"]), 8), _pe(f"+{_md(ctx['credits'])}", 8),
         _pe(_md(ctx["debits"]), 8), _pe(_md(ctx["closing"]), 8)]],
        [usable * 0.25] * 4, repeat=False,
        extra=[("LINEBELOW", (0, 0), (-1, 0), 0.4, RULE_LT)]))
    st += [Spacer(1, 3 * mm), _pe("Transactions", 9, bold=True), Spacer(1, 1 * mm)]
    hdr = [_hdr("Date"), _hdr("Description"), _hdr("Amount", True),
           _hdr("Balance", True)]
    data = [hdr]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        amt = (f"+{_md(it['amount'])}" if it["income"] else _md(it["amount"]))
        data.append([_pe(_dmon_y(it["date"]), 7.5),
                     _pe(it["cp"] or it["name"], 7.5),
                     _pe(amt, 7.5, align=TA_RIGHT),
                     _pe(_md(bal), 7.5, align=TA_RIGHT)])
    st.append(_table(data, [usable * 0.14, usable * 0.50, usable * 0.16,
                            usable * 0.20], extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, "up.com.au", ctx["doc_title"], ctx)


# ── generic fallback ──────────────────────────────────────────────────────────
def _render_generic(ctx):
    bank = ctx["bank"]
    items = ctx["items"]
    usable = W - 2 * SIDE_M
    left = [_p(bank["name"].upper(), 16, bold=True)]
    if ctx["account_name"]:
        left.append(_pe(ctx["account_name"], 8.5, bold=True))
    if ctx["account_address"]:
        left.append(_pe(ctx["account_address"], 8))
    if ctx["bsb"]:
        left.append(_pe(f"BSB {ctx['bsb']}", 7.5))
    if ctx["account_number"]:
        left.append(_pe(f"Account {ctx['account_number']}", 7.5))
    right = [_pe("STATEMENT OF ACCOUNT", 11, bold=True, align=TA_RIGHT),
             _pe(f"Period {_dmy(ctx['period_start'])} – {_dmy(ctx['period_end'])}", 7.5, align=TA_RIGHT),
             _pe(f"Issued {_dmy(ctx['statement_date'])}", 7.5, align=TA_RIGHT)]
    head = Table([[left, right]], colWidths=[usable * 0.55, usable * 0.45])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    st = [head, Spacer(1, 3 * mm)]
    st.append(_table([
        [_pe("Opening balance", 7.5), _pe(_md(ctx["opening"]), 7.5, align=TA_RIGHT)],
        [_pe("Total credits", 7.5), _pe(_md(ctx["credits"]), 7.5, align=TA_RIGHT)],
        [_pe("Total debits", 7.5), _pe(_md(ctx["debits"]), 7.5, align=TA_RIGHT)],
        [_pe("Closing balance", 7.5), _pe(_md(ctx["closing"]), 7.5, align=TA_RIGHT)],
    ], [usable * 0.25, usable * 0.20], repeat=False))
    st.append(Spacer(1, 3 * mm))
    hdr = [_hdr("Date"), _hdr("Description"), _hdr("Debit", True),
           _hdr("Credit", True), _hdr("Balance", True)]
    data = [hdr, [_pe(_dmy(ctx["period_start"]), 7.5),
                  _pe("Opening balance", 7.5), _pe(""), _pe(""),
                  _pe(_md(ctx["opening"]), 7.5, align=TA_RIGHT)]]
    bal = ctx["opening"]
    for it in items:
        bal = bal + it["amount"] if it["income"] else bal - it["amount"]
        data.append([_pe(_dmy(it["date"]), 7.5), _pe(it["name"][:48], 7.5),
                     _pe("" if it["income"] else _md(it["amount"]), 7.5, align=TA_RIGHT),
                     _pe(_md(it["amount"]) if it["income"] else "", 7.5, align=TA_RIGHT),
                     _pe(_md(bal), 7.5, align=TA_RIGHT)])
    st.append(_table(data, [usable * 0.13, usable * 0.45, usable * 0.14,
                            usable * 0.13, usable * 0.15], extra=[
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, INK),
        ("LINEBELOW", (0, 2), (-1, -1), 0.25, RULE_LT)]))
    return _build(st, bank, _footer_left(bank), ctx["doc_title"], ctx)


_RENDERERS = {
    "nab": _render_nab,
    "cba": _render_cba,
    "anz": _render_anz,
    "westpac": _render_westpac,
    "ing": _render_ing,
    "suncorp": _render_suncorp,
    "macquarie": _render_macquarie,
    "bendigo": _render_bendigo,
}


def render_statement(transactions, bank_key, bank, account_name, bsb,
                     account_number, opening_balance, period_start, period_end,
                     statement_date, doc_title, account_address, watermark,
                     watermark_text, stmt_no):
    rows = sorted(transactions, key=lambda t: t.get("date", ""))
    items = _enrich(rows)
    for it in items:
        it["card"] = ("".join(c for c in account_number if c.isdigit())[-4:]
                      if len("".join(c for c in account_number if c.isdigit())) >= 4
                      else "0000")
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
    fn = _RENDERERS.get(bank_key, _render_generic)
    return fn(ctx)
