"""
Australian Bank Statement PDF Generator
Produces clean, black-on-white statements in the style of major AU banks
(Revolut / NAB / CommBank print styles). No colour bands, no zebra striping:
bank wordmark, address block, statement metadata, a balance summary and a
transaction table with running balance — separated by hairline rules only.

Layout per page:
  ┌─────────────────────────────────────────────────────┐
  │  Bank wordmark        STATEMENT OF ACCOUNT          │
  │  address / ABN        stmt no. · period · issued    │
  ├─────────────────────────────────────────────────────┤
  │  Account holder block (left)   Balance summary (rt) │
  ├─────────────────────────────────────────────────────┤
  │  Date │ Description │ Debit │ Credit │ Balance      │
  │  (running balance per row, totals row at bottom)    │
  ├─────────────────────────────────────────────────────┤
  │  fine-print footer: page n · bank · ABN · note      │
  └─────────────────────────────────────────────────────┘
"""

import io
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable,
)
from reportlab.pdfgen import canvas as rl_canvas

W, H = A4
# Clean layout: no colour band. Header is a text block separated by a rule.
HEAD_H  = 26 * mm   # wordmark + statement metadata block
TOP_OFF = HEAD_H + 6 * mm   # space reserved at top before the story
SIDE_M  = 15 * mm
BOT_M   = 16 * mm
INK     = colors.HexColor("#111111")   # primary text
INK_SOFT= colors.HexColor("#444444")   # secondary text
RULE    = colors.HexColor("#BBBBBB")   # hairline rules
RULE_LT = colors.HexColor("#DDDDDD")   # lighter inner rules


# ── Bank definitions ──────────────────────────────────────────────────────────
# The clean print layout uses only identity + column labels; each bank keeps a
# single brand accent used sparingly (wordmark underline) for recognition.
BANKS: dict[str, dict] = {
    "anz": {
        "name": "ANZ", "full_name": "Australia and New Zealand Banking Group Limited",
        "abn": "11 005 357 522", "address": "833 Collins Street, Docklands VIC 3008",
        "phone": "13 13 14", "website": "anz.com.au",
        "col_labels": ("Date", "Particulars", "Withdrawals", "Deposits", "Balance"),
        "accent": "#007DC5",
    },
    "cba": {
        "name": "CommBank", "full_name": "Commonwealth Bank of Australia",
        "abn": "48 123 123 126", "address": "201 Sussex Street, Sydney NSW 2000",
        "phone": "13 2221", "website": "commbank.com.au",
        "col_labels": ("Date", "Description", "Debit", "Credit", "Balance"),
        "accent": "#FFD000",
    },
    "westpac": {
        "name": "Westpac", "full_name": "Westpac Banking Corporation",
        "abn": "33 007 457 141", "address": "275 Kent Street, Sydney NSW 2000",
        "phone": "132 032", "website": "westpac.com.au",
        "col_labels": ("Date", "Transaction Details", "Withdrawal", "Deposit", "Balance"),
        "accent": "#DA1710",
    },
    "nab": {
        "name": "NAB", "full_name": "National Australia Bank Limited",
        "abn": "12 004 044 937", "address": "800 Bourke Street, Docklands VIC 3008",
        "phone": "13 22 65", "website": "nab.com.au",
        "col_labels": ("Date", "Transaction", "Debit", "Credit", "Balance"),
        "accent": "#C8102E",
    },
    "suncorp": {
        "name": "Suncorp Bank", "full_name": "Suncorp Bank (Suncorp-Metway Limited)",
        "abn": "66 010 831 722", "address": "Level 28, 266 George Street, Brisbane QLD 4000",
        "phone": "13 11 75", "website": "suncorp.com.au/banking",
        "col_labels": ("Date", "Description", "Debit", "Credit", "Balance"),
        "accent": "#006838",
    },
    "bendigo": {
        "name": "Bendigo Bank", "full_name": "Bendigo and Adelaide Bank Limited",
        "abn": "11 068 049 178", "address": "The Bendigo Centre, Bendigo VIC 3550",
        "phone": "1300 236 344", "website": "bendigobank.com.au",
        "col_labels": ("Date", "Description", "Debit", "Credit", "Balance"),
        "accent": "#B5121B",
    },
    "ing": {
        "name": "ING", "full_name": "ING Bank (Australia) Limited",
        "abn": "24 000 893 292", "address": "Level 28, 60 Margaret Street, Sydney NSW 2000",
        "phone": "133 464", "website": "ing.com.au",
        "col_labels": ("Date", "Description", "Debit", "Credit", "Balance"),
        "accent": "#FF6600",
    },
    "macquarie": {
        "name": "Macquarie Bank", "full_name": "Macquarie Bank Limited",
        "abn": "46 008 583 542", "address": "Level 6, 50 Martin Place, Sydney NSW 2000",
        "phone": "1800 806 310", "website": "macquarie.com.au",
        "col_labels": ("Date", "Transaction Details", "Debits", "Credits", "Balance"),
        "accent": "#00B2A9",
    },
    "generic": {
        "name": "Account Statement", "full_name": "Financial Statement",
        "abn": "", "address": "", "phone": "", "website": "",
        "col_labels": ("Date", "Description", "Debit", "Credit", "Balance"),
        "accent": "#1e293b",
    },
}


# ── Helpers ───────────────────────────────────────────────────────────────────
def bank_display_name(bank_key: str) -> str:
    """Map a bank key to its display name (used by payslip disbursement block)."""
    return BANKS.get(bank_key, BANKS["generic"]).get("name", bank_key or "Bank")

def _fmt_date(iso: str) -> str:
    """YYYY-MM-DD → DD/MM/YYYY"""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso

def _fmt_date_short(iso: str) -> str:
    """YYYY-MM-DD → DD/MM/YY  (matches how AU banks print it in tables)"""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%y")
    except ValueError:
        return iso

def _fmt_money(v: float) -> str:
    return f"${v:,.2f}"

def _parse_period(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d %B %Y")
    except ValueError:
        return iso


# ── Page template ─────────────────────────────────────────────────────────────
def _make_page_template(bank_key: str, bank: dict,
                         account_name: str, account_number: str,
                         bsb: str, period_start: str, period_end: str,
                         statement_date: str = ""):
    """Return (onFirstPage, onLaterPages) ReportLab callbacks.

    Clean black-on-white print layout: bank wordmark + address top-left,
    statement metadata top-right, a hairline rule, and a fine-print footer.
    """
    # A stable statement number derived from the period + account, so the
    # three monthly statements in a bundle differ but are reproducible.
    key_src = f"{bank_key}{account_number}{period_start}".replace("-", "").replace(" ", "")
    stmt_no = "ST" + str(int(key_src[:9], 36) % 10**8).zfill(8) if key_src else "ST00000000"
    _issued = _fmt_date(statement_date) if statement_date else datetime.now().strftime("%d/%m/%Y")

    def _draw(c: rl_canvas.Canvas, doc):
        c.saveState()

        # ── Header: bank wordmark + address (left) ───────────────────
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 17)
        wordmark = bank.get("name", "Bank").upper()
        c.drawString(SIDE_M, H - 12 * mm, wordmark)
        # single brand accent underline under the wordmark for recognition
        _accent = colors.HexColor(bank.get("accent", "#1e293b"))
        c.setStrokeColor(_accent)
        c.setLineWidth(1.2)
        _wm_w = c.stringWidth(wordmark, "Helvetica-Bold", 17)
        c.line(SIDE_M, H - 13.6 * mm, SIDE_M + _wm_w, H - 13.6 * mm)

        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 6.5)
        addr_lines = []
        if bank.get("full_name"):
            addr_lines.append(bank["full_name"])
        if bank.get("address"):
            addr_lines.append(bank["address"])
        contact = []
        if bank.get("phone"):
            contact.append(f"T {bank['phone']}")
        if bank.get("website"):
            contact.append(bank["website"])
        if contact:
            addr_lines.append("  ·  ".join(contact))
        if bank.get("abn"):
            addr_lines.append(f"ABN {bank['abn']}")
        for i, line in enumerate(addr_lines):
            c.drawString(SIDE_M, H - 16 * mm - i * 3.2 * mm, line)

        # ── Header: statement metadata (right) ───────────────────────
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(W - SIDE_M, H - 12 * mm, "STATEMENT OF ACCOUNT")
        c.setFont("Helvetica", 7)
        c.setFillColor(INK_SOFT)
        meta = [
            f"Statement no.  {stmt_no}",
        ]
        if period_start and period_end:
            meta.append(f"Period  {_fmt_date(period_start)} – {_fmt_date(period_end)}")
        meta.append(f"Issued  {_issued}")
        for i, line in enumerate(meta):
            c.drawRightString(W - SIDE_M, H - 16 * mm - i * 3.2 * mm, line)

        # ── Hairline rule under the header ───────────────────────────
        c.setStrokeColor(RULE)
        c.setLineWidth(0.7)
        c.line(SIDE_M, H - HEAD_H + 4 * mm, W - SIDE_M, H - HEAD_H + 4 * mm)

        # ── Footer: fine print ───────────────────────────────────────
        c.setStrokeColor(RULE_LT)
        c.setLineWidth(0.5)
        c.line(SIDE_M, BOT_M - 3 * mm, W - SIDE_M, BOT_M - 3 * mm)
        c.setFillColor(colors.HexColor("#888888"))
        c.setFont("Helvetica", 5.5)
        left = f"{bank.get('name', 'Bank')} account statement"
        if bank.get("abn"):
            left += f"  ·  ABN {bank['abn']}"
        c.drawString(SIDE_M, BOT_M - 6.5 * mm, left)
        c.drawRightString(W - SIDE_M, BOT_M - 6.5 * mm, f"Page {doc.page}")

        c.restoreState()

    return _draw, _draw


# ── Main generator ────────────────────────────────────────────────────────────
def generate_statement_pdf(
    transactions:    list[dict],
    bank_key:        str   = "generic",
    account_name:    str   = "",
    bsb:             str   = "",
    account_number:  str   = "",
    opening_balance: float = 0.0,
    period_start:    str   = "",
    period_end:      str   = "",
    statement_date:  str   = "",
    doc_title:       str   = "",
    account_address: str   = "",
) -> bytes:

    bank = BANKS.get(bank_key, BANKS["generic"])
    buf  = io.BytesIO()

    rows = sorted(transactions, key=lambda t: t.get("date", ""))

    # Calculate closing balance
    balance = opening_balance
    for r in rows:
        amt = float(r.get("amount", 0))
        balance = balance + amt if r.get("type") == "income" else balance - amt
    closing_balance = balance

    on_first, on_later = _make_page_template(
        bank_key, bank, account_name, account_number,
        bsb, period_start, period_end, statement_date,
    )

    title = doc_title or f"{bank['name']} Account Statement"
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=SIDE_M, rightMargin=SIDE_M,
        topMargin=TOP_OFF, bottomMargin=BOT_M,
        title=title,
        author=bank["full_name"],
        subject="Account Statement",
    )

    # ── Styles ────────────────────────────────────────────────────────────────
    def _sty(name, **kw):
        defaults = dict(fontName="Helvetica", fontSize=8, leading=10)
        defaults.update(kw)
        return ParagraphStyle(name, **defaults)

    normal  = _sty("n")
    bold    = _sty("b",  fontName="Helvetica-Bold")
    right   = _sty("r",  alignment=TA_RIGHT)
    bold_r  = _sty("br", fontName="Helvetica-Bold", alignment=TA_RIGHT)
    small   = _sty("sm", fontSize=7, leading=9, textColor=colors.HexColor("#666666"))

    total_debits  = sum(float(r["amount"]) for r in rows if r.get("type") != "income")
    total_credits = sum(float(r["amount"]) for r in rows if r.get("type") == "income")

    def _bal(v: float) -> str:
        """Balance, printed with a DR suffix when overdrawn (ANZ style)."""
        if v < 0:
            return f"${abs(v):,.2f}DR"
        return f"${v:,.2f}"

    usable_w = W - 2 * SIDE_M
    story    = []

    # ── Holder block (left) + balance summary (right), two columns ────────────
    holder = Paragraph(account_name or "Account Holder", bold)
    holder_rows = []
    if account_address:
        holder_rows.append(("", account_address))
    if bsb:
        holder_rows.append(("BSB", bsb))
    if account_number:
        holder_rows.append(("Account number", account_number))
    holder_data = [[holder]] + [[Paragraph(lbl, small), Paragraph(val, bold)]
                                 for lbl, val in holder_rows]
    holder_tbl = Table(holder_data, colWidths=[usable_w * 0.42])
    holder_tbl.setStyle(TableStyle([
        ("TOPPADDING",    (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
    ]))

    bal_rows = [
        ("Opening balance",  _fmt_money(opening_balance)),
        ("Total money in",   _fmt_money(total_credits)),
        ("Total money out",  _fmt_money(total_debits)),
        ("Closing balance",  _bal(closing_balance)),
    ]
    bal_data = [[Paragraph("Account balance summary", bold)]] + [
        [Paragraph(lbl, small), Paragraph(val, bold_r)] for lbl, val in bal_rows
    ]
    bal_tbl = Table(bal_data, colWidths=[usable_w * 0.26, usable_w * 0.22])
    bal_tbl.setStyle(TableStyle([
        ("TOPPADDING",    (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        # emphasise the closing balance line
        ("LINEABOVE",     (0, -1), (-1, -1), 0.5, RULE),
    ]))

    top_tbl = Table([[holder_tbl, bal_tbl]], colWidths=[usable_w * 0.55, usable_w * 0.45])
    top_tbl.setStyle(TableStyle([
        ("VALIGN",       (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING",   (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 0),
    ]))
    story.append(top_tbl)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Please retain this statement for taxation purposes", small))
    story.append(Spacer(1, 2 * mm))

    # ── Transaction table ─────────────────────────────────────────────────────
    col_l = bank.get("col_labels",
                     ("Date", "Description", "Debit", "Credit", "Balance"))
    cw = [20 * mm, usable_w - 20*mm - 22*mm - 22*mm - 24*mm, 22*mm, 22*mm, 24*mm]

    hdr_style = ParagraphStyle("hdr", fontName="Helvetica-Bold", fontSize=7,
                               leading=9, textColor=INK)
    hdr_r     = ParagraphStyle("hdr_r", fontName="Helvetica-Bold", fontSize=7,
                               leading=9, textColor=INK, alignment=TA_RIGHT)
    header_row = [Paragraph(col_l[0], hdr_style), Paragraph(col_l[1], hdr_style),
                  Paragraph(col_l[2], hdr_r), Paragraph(col_l[3], hdr_r),
                  Paragraph(col_l[4], hdr_r)]

    # Opening balance line, printed like a real statement
    ob_sty = ParagraphStyle("ob", fontName="Helvetica-Oblique", fontSize=7,
                            leading=9, textColor=INK_SOFT)
    ob_r   = ParagraphStyle("ob_r", fontName="Helvetica-Oblique", fontSize=7,
                            leading=9, textColor=INK_SOFT, alignment=TA_RIGHT)
    opening_row = [
        Paragraph((_fmt_date(period_start) if period_start else ""), ob_sty),
        Paragraph("Opening balance", ob_sty),
        Paragraph("", ob_r), Paragraph("", ob_r),
        Paragraph(_fmt_money(opening_balance), ob_r),
    ]

    # Sub-line style — indented merchant / date+card lines, matching how ANZ
    # and ING print multi-line transaction details.
    sub_sty = ParagraphStyle("sub", fontName="Helvetica", fontSize=6.5,
                             leading=8, textColor=INK_SOFT, leftIndent=8)

    # Card suffix, derived from the account so every card transaction on the
    # statement shows the same card (like a real debit card).
    _acct_digits = "".join(ch for ch in account_number if ch.isdigit())
    card_last4 = _acct_digits[-4:] if len(_acct_digits) >= 4 else "0000"

    table_data = [header_row, opening_row]
    run_bal    = opening_balance

    for row in rows:
        amt       = float(row.get("amount", 0))
        is_income = row.get("type") == "income"
        if is_income:
            run_bal    += amt
            debit_str, credit_str = "", _fmt_money(amt)
        else:
            run_bal    -= amt
            debit_str, credit_str = _fmt_money(amt), ""
        name = (row.get("name") or "Unknown")[:58]
        method = row.get("method", "card")
        cp     = row.get("counterparty") or name

        # Receipt number — deterministic per transaction (6 digits, like the
        # receipt references ANZ/ING print on every transaction line).
        import zlib as _zlib
        receipt = 100000 + _zlib.crc32(
            f"{row.get('date','')}{name}{amt}".encode()) % 900000

        # Line 1: transaction type + receipt. Line 2: counterparty.
        # Line 3 (card only): effective date + card suffix.
        if is_income:
            lines = [f"Osko Deposit - Receipt {receipt}", cp]
        elif method == "bpay":
            lines = [f"BPAY - Receipt {receipt}", cp]
        elif method == "transfer":
            lines = [f"Pay Anyone - Receipt {receipt}", f"Transfer To {cp}"]
        else:
            try:
                eff = (datetime.strptime(row.get("date", ""), "%Y-%m-%d")
                       - timedelta(days=1)).strftime("%d/%m/%y")
            except ValueError:
                eff = _fmt_date_short(row.get("date", ""))
            lines = [f"Visa Purchase - Receipt {receipt}", cp,
                     f"Date {eff} Card {card_last4}"]

        desc_cell = [Paragraph(lines[0], normal),
                     *[Paragraph(line, sub_sty) for line in lines[1:]]]

        table_data.append([
            Paragraph(_fmt_date(row.get("date", "")), normal),
            desc_cell,
            Paragraph(debit_str, right),
            Paragraph(credit_str, right),
            Paragraph(_bal(run_bal), bold_r),
        ])

    # Totals row at the bottom of the table
    tot_row = [
        Paragraph("", normal),
        Paragraph("Totals for this statement", ob_sty),
        Paragraph(_fmt_money(total_debits), bold_r),
        Paragraph(_fmt_money(total_credits), bold_r),
        Paragraph(_bal(closing_balance), bold_r),
    ]
    table_data.append(tot_row)
    n_data = len(table_data)

    txn_tbl = Table(table_data, colWidths=cw, repeatRows=1)
    txn_tbl.setStyle(TableStyle([
        # Column header: bold text with a rule under it, no fill
        ("LINEBELOW",     (0, 0), (-1, 0),  0.7, INK),
        ("TOPPADDING",    (0, 0), (-1, 0),  3),
        ("BOTTOMPADDING", (0, 0), (-1, 0),  3),
        # Opening balance line
        ("TOPPADDING",    (0, 1), (-1, 1),  3),
        ("BOTTOMPADDING", (0, 1), (-1, 1),  3),
        # Data rows: hairline separators only, no fill
        ("TOPPADDING",    (0, 2), (-1, -2), 2.5),
        ("BOTTOMPADDING", (0, 2), (-1, -2), 2.5),
        ("LINEBELOW",     (0, 2), (-1, -2), 0.25, RULE_LT),
        # Totals row separated by a stronger rule
        ("LINEABOVE",     (0, -1), (-1, -1), 0.7, RULE),
        ("TOPPADDING",    (0, -1), (-1, -1), 3),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 3),
        ("LEFTPADDING",   (0, 0), (-1, -1), 3),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 3),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(txn_tbl)

    doc.build(story, onFirstPage=on_first, onLaterPages=on_later)
    buf.seek(0)
    return buf.read()
