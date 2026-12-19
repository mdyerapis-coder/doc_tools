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
import pdf_common

W, H = A4
# Clean layout: no colour band. Header is a text block separated by a rule.
HEAD_H  = 32 * mm   # wordmark + 4 identity lines + statement metadata block
TOP_OFF = HEAD_H + 5 * mm   # space reserved at top before the story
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

# Per-bank print conventions measured from the big-4's published statement
# samples (CommBank, Westpac, NAB, ANZ) — wording, balance notation and
# column headings come straight from those documents.
#   balance_suffix — CR/DR suffix (CommBank and NAB print "CR"; ANZ prints
#                    "DR" on overdrawn balances)
#   signed_balances — Westpac prints "+ $1,020.00" / "- $847.01"
#   date_style     — "short" (DD/MM/YY) or "long" (DD/MM/YYYY)
#   summary_labels — wording of the balance summary lines
#   title          — the statement heading the bank uses
_BANK_PROFILES = {
    "cba": {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total credits",
                           "Total debits", "Closing balance"),
        "title": "Transaction Summary",
        "col_fracs": (0.093, 0.568, 0.119, 0.106, 0.114),
    },
    "westpac": {
        "balance_suffix": "", "signed_balances": True, "date_style": "short",
        "summary_labels": ("Opening Balance", "Total Credits",
                           "Total Debits", "Closing Balance"),
        "title": "ELECTRONIC STATEMENT",
        "col_fracs": (0.105, 0.50, 0.12, 0.12, 0.155),
    },
    "nab": {
        "balance_suffix": "CR", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total credits",
                           "Total debits", "Closing balance"),
        "title": "ACCOUNT BALANCE SUMMARY",
        "col_fracs": (0.115, 0.444, 0.118, 0.14, 0.183),
    },
    "anz": {
        "balance_suffix": "DR", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening Balance:", "Total Deposits:",
                           "Total Withdrawals:", "Closing Balance:"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": (0.12, 0.47, 0.13, 0.13, 0.15),
    },
    "ing": {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total money in",
                           "Total money out", "Closing balance"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": (0.115, 0.495, 0.125, 0.13, 0.135),
    },
    "suncorp": {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total deposits",
                           "Total withdrawals", "Closing balance"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": (0.11, 0.48, 0.13, 0.13, 0.15),
    },
    "bendigo": {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total credits",
                           "Total debits", "Closing balance"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": (0.12, 0.475, 0.13, 0.125, 0.15),
    },
    "macquarie": {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total credits",
                           "Total debits", "Closing balance"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": (0.105, 0.50, 0.125, 0.13, 0.14),
    },
}


_DEFAULT_COL_FRACS = (0.13, 0.47, 0.13, 0.13, 0.14)


def _bank_profile(bank_key: str) -> dict:
    return _BANK_PROFILES.get(bank_key, {
        "balance_suffix": "", "signed_balances": False, "date_style": "short",
        "summary_labels": ("Opening balance", "Total money in",
                           "Total money out", "Closing balance"),
        "title": "STATEMENT OF ACCOUNT",
        "col_fracs": _DEFAULT_COL_FRACS,
    })


def _parse_period(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d %B %Y")
    except ValueError:
        return iso


def _metadata_lines(bank_key: str, stmt_no: str, period_start: str,
                    period_end: str, account_number: str,
                    issued: str) -> list[str]:
    """Right-hand header block, worded as each bank words it (measured from
    the big-4's published samples): NAB "Statement starts/ends", ANZ
    "STATEMENT NUMBER", CommBank/Westpac "Statement Period"."""
    no = stmt_no.lstrip("ST").lstrip("0") or "1"
    if bank_key == "nab":
        out = [f"Statement number {no}"]
        if period_start:
            out.append(f"Statement starts {_parse_period(period_start)}")
        if period_end:
            out.append(f"Statement ends {_parse_period(period_end)}")
        return out
    if bank_key == "anz":
        out = [f"STATEMENT NUMBER {no}"]
        if period_start and period_end:
            out.append(f"{_parse_period(period_start).upper()} TO "
                       f"{_parse_period(period_end).upper()}")
        return out
    if bank_key in ("cba", "westpac"):
        out = []
        if period_start and period_end:
            out.append(f"Statement Period  {_fmt_date(period_start)} – "
                       f"{_fmt_date(period_end)}")
        if account_number:
            out.append(f"Account Number  {account_number}")
        return out
    out = [f"Statement no. {stmt_no}"]
    if period_start and period_end:
        out.append(f"Period  {_fmt_date(period_start)} – "
                   f"{_fmt_date(period_end)}")
    out.append(f"Issued {issued}")
    return out


# ── Page template ─────────────────────────────────────────────────────────────
def _make_page_template(bank_key: str, bank: dict, ctx: dict):
    """Return (onFirstPage, onLaterPages) ReportLab callbacks.

    Clean black-on-white print layout: bank wordmark + address top-left,
    statement metadata top-right, a hairline rule, and a fine-print footer.
    ctx carries account_name/account_number/bsb/period/statement_date/
    watermark/doc_title.
    """
    account_name    = ctx["account_name"]
    account_number  = ctx["account_number"]
    bsb             = ctx["bsb"]
    period_start    = ctx["period_start"]
    period_end      = ctx["period_end"]
    statement_date  = ctx["statement_date"]
    watermark       = ctx["watermark"]
    watermark_text  = ctx.get("watermark_text", "SAMPLE")
    doc_title       = ctx["doc_title"]
    # A stable statement number derived from the period + account, so the
    # three monthly statements in a bundle differ but are reproducible.
    key_src = f"{bank_key}{account_number}{period_start}".replace("-", "").replace(" ", "")
    stmt_no = "ST" + str(int(key_src[:9], 36) % 10**8).zfill(8) if key_src else "ST00000000"
    _issued = _fmt_date(statement_date) if statement_date else datetime.now().strftime("%d/%m/%Y")

    left = [l for l in [
        bank.get("full_name", ""), bank.get("address", ""),
        "  ·  ".join(x for x in [f"T {bank['phone']}" if bank.get("phone")
                                 else "", bank.get("website", "")] if x),
        f"ABN {bank['abn']}" if bank.get("abn") else "",
    ] if l]
    right = _metadata_lines(bank_key, stmt_no, period_start, period_end,
                            account_number, _issued)
    _draw = pdf_common.make_page_drawer(dict(
        W=W, H=H, bot_m=BOT_M, watermark=watermark,
        watermark_text=watermark_text,
        doc_title=doc_title, author=bank.get("full_name", ""),
        subject="Account Statement",
        wordmark=bank.get("name", "Bank").upper(),
        accent=bank.get("accent", "#1e293b"),
        left_lines=left, title=_bank_profile(bank_key).get("title", "STATEMENT OF ACCOUNT"),
        right_lines=right, head_h=HEAD_H / mm,
        footer_text=f"{bank.get('name', 'Bank')} account statement"
                    + (f"  ·  ABN {bank['abn']}" if bank.get("abn") else ""),
        rule_off=3.0, text_off=6.5, footer_font=5.5))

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
    watermark:       bool  = False,
    watermark_text:  str   = "SAMPLE",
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

    on_first, on_later = _make_page_template(bank_key, bank, dict(
        account_name=account_name, account_number=account_number, bsb=bsb,
        period_start=period_start, period_end=period_end,
        statement_date=statement_date, watermark=watermark,
        watermark_text=watermark_text,
        doc_title=doc_title))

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
    prof = _bank_profile(bank_key)
    bal_suffix = prof["balance_suffix"]
    signed = prof.get("signed_balances", False)

    def _bal(v: float) -> str:
        """Balance in the bank's own notation (measured from its statements):
        Westpac signs every figure "+ $x" / "- $x"; ANZ adds DR when
        overdrawn; CommBank and NAB add CR to credit balances."""
        if signed:
            return f"+ ${v:,.2f}" if v >= 0 else f"- ${abs(v):,.2f}"
        if v < 0:
            return f"${abs(v):,.2f}DR"
        if bal_suffix == "CR":
            return f"${v:,.2f}CR"
        return f"${v:,.2f}"

    def _amt(v: float) -> str:
        """Money in the summary block: Westpac signs totals the same way."""
        if signed:
            return f"+ ${v:,.2f}"
        return _fmt_money(v)

    usable_w = W - 2 * SIDE_M
    story    = []

    # ── Holder block (left) + balance summary (right), two columns ────────────
    left_w  = usable_w * 0.52
    right_w = usable_w * 0.48
    holder_rows = []
    if bsb:
        holder_rows.append(("BSB", bsb))
    if account_number:
        holder_rows.append(("Account number", account_number))
    holder_data = [[Paragraph(account_name or "Account Holder", bold), ""]]
    n_span = 1
    if account_address:
        holder_data.append([Paragraph(account_address, small), ""])
        n_span = 2
    holder_data += [[Paragraph(lbl, small), Paragraph(val, bold)]
                    for lbl, val in holder_rows]
    holder_tbl = Table(holder_data, colWidths=[left_w * 0.34, left_w * 0.66])
    holder_tbl.setStyle(TableStyle(
        [("TOPPADDING",    (0, 0), (-1, -1), 1.5),
         ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
         ("LEFTPADDING",   (0, 0), (-1, -1), 0),
         ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
         ("VALIGN",        (0, 0), (-1, -1), "TOP")]
        # name (and address when present) span both columns
        + [("SPAN", (0, r), (1, r)) for r in range(n_span)]))

    lbl = prof["summary_labels"]
    bal_rows = [
        (lbl[0], _amt(opening_balance)),
        (lbl[1], _amt(total_credits)),
        (lbl[2], ("- " + _fmt_money(total_debits)) if signed
                 else _fmt_money(total_debits)),
        (lbl[3], _bal(closing_balance)),
    ]
    bal_data = [[Paragraph("Account balance summary", bold), ""]] + [
        [Paragraph(lbl, small), Paragraph(val, bold_r)] for lbl, val in bal_rows
    ]
    bal_tbl = Table(bal_data, colWidths=[right_w * 0.56, right_w * 0.44])
    bal_tbl.setStyle(TableStyle([
        ("SPAN",          (0, 0), (1, 0)),
        ("TOPPADDING",    (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        # emphasise the closing balance line
        ("LINEABOVE",     (0, -1), (-1, -1), 0.5, RULE),
    ]))

    top_tbl = Table([[holder_tbl, bal_tbl]], colWidths=[left_w, right_w])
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
    fracs = _bank_profile(bank_key).get("col_fracs") or _DEFAULT_COL_FRACS
    cw = [usable_w * f for f in fracs]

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
    # Each bank words the first transaction row differently: CommBank prints
    # "<year> OPENING BALANCE", ANZ "OPENING BALANCE", NAB "Brought forward",
    # Westpac "STATEMENT OPENING BALANCE".
    _ob_wording = {
        "cba": (f"{period_start[:4]} OPENING BALANCE" if period_start
                else "OPENING BALANCE"),
        "anz": "OPENING BALANCE",
        "nab": "Brought forward",
        "westpac": "STATEMENT OPENING BALANCE",
    }.get(bank_key, "Opening balance")
    opening_row = [
        Paragraph((_fmt_date(period_start) if period_start else ""), ob_sty),
        Paragraph(_ob_wording, ob_sty),
        Paragraph("", ob_r), Paragraph("", ob_r),
        Paragraph(_bal(opening_balance), ob_r),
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
            if bank_key == "cba":
                lines = [f"Visa Purchase - Receipt {receipt}", cp,
                         f"Card xx{card_last4}"]
            else:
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


# ── Credit card statement ─────────────────────────────────────────────────────
def generate_credit_card_statement_pdf(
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
    watermark:       bool  = False,
    watermark_text:  str   = "SAMPLE",
) -> bytes:
    """Credit card statement: balance is money OWED (positive = debt).

    Adds the elements debit statements don't have — minimum repayment, payment
    due date, interest charged. All passed transactions are shown: purchases
    increase the debt and credits/payments reduce it."""
    bank = BANKS.get(bank_key, BANKS["generic"])
    buf = io.BytesIO()

    rows = sorted(transactions, key=lambda t: t.get("date", ""))
    purchases = round(sum(float(r["amount"]) for r in rows
                          if r.get("type") != "income"), 2)
    payments  = round(sum(float(r["amount"]) for r in rows
                          if r.get("type") == "income"), 2)
    # Interest at 19.99% p.a. on the carried balance, charged on statement date.
    carried = max(opening_balance + purchases - payments, 0.0)
    interest = round(carried * 0.1999 * 30 / 365, 2) if carried > 0 else 0.0
    closing_balance = round(opening_balance + purchases - payments + interest, 2)
    min_payment = 0.0 if closing_balance <= 0 else round(
        max(25.0, closing_balance * 0.02), 2)
    try:
        due_date = (datetime.strptime(statement_date or period_end, "%Y-%m-%d")
                    + timedelta(days=20)).strftime("%d/%m/%Y")
    except ValueError:
        due_date = ""

    on_first, on_later = _make_page_template(bank_key, bank, dict(
        account_name=account_name, account_number=account_number, bsb=bsb,
        period_start=period_start, period_end=period_end,
        statement_date=statement_date, watermark=watermark,
        watermark_text=watermark_text,
        doc_title=doc_title))
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=SIDE_M, rightMargin=SIDE_M,
        topMargin=TOP_OFF, bottomMargin=BOT_M,
        title=doc_title or f"{bank['name']} Credit Card Statement",
        author=bank["full_name"], subject="Credit Card Statement",
    )

    def _sty(name, **kw):
        d = dict(fontName="Helvetica", fontSize=8, leading=10)
        d.update(kw)
        return ParagraphStyle(name, **d)

    normal  = _sty("n")
    bold    = _sty("b",  fontName="Helvetica-Bold")
    right   = _sty("r",  alignment=TA_RIGHT)
    bold_r  = _sty("br", fontName="Helvetica-Bold", alignment=TA_RIGHT)
    small   = _sty("sm", fontSize=7, leading=9, textColor=colors.HexColor("#666666"))
    sub_sty = ParagraphStyle("sub", fontName="Helvetica", fontSize=6.5,
                             leading=8, textColor=INK_SOFT, leftIndent=8)
    usable_w = W - 2 * SIDE_M
    story = []

    # ── Account summary + payment due ─────────────────────────────────────────
    summary_rows = [
        ("Previous balance",    _fmt_money(opening_balance)),
        ("Payments and credits", _fmt_money(payments)),
        ("Purchases and debits", _fmt_money(purchases)),
        ("Interest charged",    _fmt_money(interest)),
        ("Closing balance",     _fmt_money(closing_balance)),
    ]
    sum_tbl = Table([[Paragraph(l, small), Paragraph(v, bold_r)]
                     for l, v in summary_rows],
                    colWidths=[usable_w * 0.6, usable_w * 0.4])
    sum_tbl.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    pay_tbl = Table([
        [Paragraph("Minimum payment due", bold),
         Paragraph(_fmt_money(min_payment), bold_r)],
        [Paragraph("Payment due date", small),
         Paragraph(due_date, bold_r)],
    ], colWidths=[usable_w * 0.6, usable_w * 0.4])
    pay_tbl.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(Paragraph("Account summary", bold))
    story.append(Spacer(1, 1.5 * mm))
    story.append(sum_tbl)
    story.append(Spacer(1, 3 * mm))
    story.append(pay_tbl)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Please retain this statement for taxation purposes", small))
    story.append(Spacer(1, 2 * mm))

    # ── Transactions (debt increases with purchases) ──────────────────────────
    labels = bank.get("col_labels", ("Date", "Transaction", "Debit", "Credit", "Balance"))
    def _c(label, align=TA_LEFT):
        return Paragraph(label, ParagraphStyle(
            f"c{align}", fontName="Helvetica-Bold", fontSize=7.5, leading=10,
            textColor=INK, alignment=align))
    table_data = [[_c(labels[0]), _c(labels[1]), _c(labels[2], TA_RIGHT),
                   _c(labels[3], TA_RIGHT), _c(labels[4], TA_RIGHT)]]
    run_bal = opening_balance
    for row in rows:
        amt = float(row.get("amount", 0))
        is_credit = row.get("type") == "income"
        run_bal = round(run_bal - amt if is_credit else run_bal + amt, 2)
        name = (row.get("name") or "Unknown")[:58]
        cp = row.get("counterparty") or name
        desc = [Paragraph(name, normal), Paragraph(cp, sub_sty)]
        table_data.append([
            Paragraph(_fmt_date(row.get("date", "")), normal),
            desc,
            Paragraph("" if is_credit else _fmt_money(amt), right),
            Paragraph(_fmt_money(amt) if is_credit else "", right),
            Paragraph(_fmt_money(run_bal), bold_r),
        ])
    if interest > 0:
        table_data.append([
            Paragraph(_fmt_date(statement_date or period_end), normal),
            [Paragraph("Interest charged", normal),
             Paragraph("On carried balance at 19.99% p.a.", sub_sty)],
            Paragraph(_fmt_money(interest), right),
            Paragraph("", right),
            Paragraph(_fmt_money(closing_balance), bold_r),
        ])
    table_data.append([
        Paragraph("", normal), Paragraph("Totals for this statement", bold),
        Paragraph(_fmt_money(purchases + interest), bold_r),
        Paragraph(_fmt_money(payments), bold_r),
        Paragraph(_fmt_money(closing_balance), bold_r),
    ])
    card_fracs = _bank_profile(bank_key).get("col_fracs") or _DEFAULT_COL_FRACS
    txn_tbl = Table(table_data,
                    colWidths=[usable_w * f for f in card_fracs],
                    repeatRows=1)
    txn_tbl.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(txn_tbl)

    doc.build(story, onFirstPage=on_first, onLaterPages=on_later)
    buf.seek(0)
    return buf.read()
