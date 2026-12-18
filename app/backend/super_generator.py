"""
Superannuation Statement PDF Generator
Produces a member statement in the clean black-on-white print style of major
AU super funds: fund wordmark header, member details, balance summary with
investment option and unit pricing, contributions table with a running
closing balance, and a fine-print fund contact footer.
"""

import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
)
from reportlab.pdfgen import canvas as rl_canvas

W, H = A4
SIDE_M = 15 * mm
BOT_M = 16 * mm
HEAD_H = 26 * mm

INK       = colors.HexColor("#111111")
INK_SOFT  = colors.HexColor("#444444")
RULE      = colors.HexColor("#BBBBBB")
RULE_LT   = colors.HexColor("#DDDDDD")

# Investment option defaults per fund (name, unit price at period start)
INVESTMENT_OPTIONS = {
    "australiansuper": ("AustralianSuper Index — Balanced", 1.8420),
    "hostplus":        ("Hostplus Diversified — Balanced", 1.7265),
    "rest":            ("Rest Super — Balanced", 1.9014),
    "industryfund":    ("Industry Fund — Balanced", 1.6188),
    "ausgroup":        ("AustralianSuper Group — Balanced", 1.8420),
    "care":            ("Care Super — Balanced", 1.5542),
    "generic":         ("Balanced Option", 1.7500),
}

# ── Fund definitions ──────────────────────────────────────────────────────────
FUNDS: dict[str, dict] = {
    "australiansuper": {
        "name":      "AustralianSuper",
        "full_name": "AustralianSuper Pty Ltd",
        "abn":       "58 618 507 240",
        "address":   "Level 12, 40 Market Street, Sydney NSW 2000",
        "phone":     "1300 367 200",
        "website":   "aussiesuper.com",
        "accent":    "#E2001A",
    },
    "hostplus": {
        "name":      "Hostplus",
        "full_name": "Hostplus Trustees Pty Ltd",
        "abn":       "77 16 068 330",
        "address":   "Level 6, 10 Northcline Avenue, North Sydney NSW 2060",
        "phone":     "1300 300 123",
        "website":   "hostplus.com.au",
        "accent":    "#00539F",
    },
    "rest": {
        "name":      "Rest Super",
        "full_name": "Rest Industry Proprietary Limited",
        "abn":       "45 612 446 249",
        "address":   "Level 10, 171 Collins Street, Melbourne VIC 3000",
        "phone":     "1300 300 999",
        "website":   "rest.com.au",
        "accent":    "#00A651",
    },
    "industryfund": {
        "name":      "Industry Fund",
        "full_name": "Industry Fund Australia",
        "abn":       "31 089 721 386",
        "address":   "GPO Box 4788, Melbourne VIC 3001",
        "phone":     "1300 363 669",
        "website":   "industryfund.com.au",
        "accent":    "#00305E",
    },
    "ausgroup": {
        "name":      "AustralianSuper Group",
        "full_name": "AustralianSuper Group Pty Ltd",
        "abn":       "58 618 507 241",
        "address":   "Level 12, 40 Market Street, Sydney NSW 2000",
        "phone":     "1300 367 200",
        "website":   "aussiesuper.com",
        "accent":    "#8B0000",
    },
    "care": {
        "name":      "Care Super",
        "full_name": "Care Super Pty Ltd",
        "abn":       "92 160 223 928",
        "address":   "Level 5, 213 Edward Street, Brisbane QLD 4000",
        "phone":     "1300 550 130",
        "website":   "caresuper.com.au",
        "accent":    "#F58220",
    },
    "generic": {
        "name":      "Superannuation Fund",
        "full_name": "Superannuation Fund",
        "abn":       "",
        "address":   "",
        "phone":     "",
        "website":   "",
        "accent":    "#1e293b",
    },
}

FREQ_DAYS = {
    "weekly": 7, "fortnightly": 14, "fortnight": 14,
    "monthly": 30, "quarterly": 91, "annual": 365,
}

CONTRIB_LABELS = {
    "sg":                  "Superannuation Guarantee",
    "salary_sacrifice":    "Salary sacrifice",
    "employer_additional": "Employer additional",
}


def _fmt_date(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso


def _fmt_money(v: float) -> str:
    if v < 0:
        return f"-${abs(v):,.2f}"
    return f"${v:,.2f}"


def generate_super_pdf(
    member_name:    str,
    fund_key:       str   = "australiansuper",
    member_number:  str   = "",
    member_address: str   = "",
    opening_balance: float = 0.0,
    period_start:   str   = "",
    period_end:     str   = "",
    contributions:  list[dict] | None = None,
    doc_title:      str   = "",
) -> bytes:
    """contributions: list of {date, employer, amount, type} where type is
    'sg' (super guarantee), 'salary_sacrifice', or 'employer_additional'."""
    fund = FUNDS.get(fund_key, FUNDS["generic"])
    contributions = contributions or []
    buf = io.BytesIO()

    total_contrib = sum(float(c.get("amount", 0)) for c in contributions)
    total_employer = sum(
        float(c["employer_amount"]) if "employer_amount" in c
        else (0.0 if c.get("type") == "salary_sacrifice" else float(c.get("amount", 0)))
        for c in contributions)
    total_employee = total_contrib - total_employer
    # Investment earnings estimated at 6.2% p.a. pro-rated over the period
    try:
        d0 = datetime.strptime(period_start, "%Y-%m-%d")
        d1 = datetime.strptime(period_end, "%Y-%m-%d")
        days = max((d1 - d0).days, 0)
    except ValueError:
        days = 0
    # Real funds deduct 15% contributions tax on employer contributions, a
    # weekly administration fee, investment fees on the balance, and monthly
    # insurance premiums — all reduce the amount actually invested.
    contribs_tax = round(total_employer * 0.15, 2)
    admin_fees = round(1.50 * days / 7, 2)
    invest_fees = round(opening_balance * 0.0065 * days / 365, 2)
    insurance = round(42.00 * days / 30, 2)
    net_contrib = round(total_contrib - contribs_tax - admin_fees
                        - invest_fees - insurance, 2)
    earnings = round((opening_balance + net_contrib * 0.5) * 0.062 * days / 365, 2)
    closing = round(opening_balance + net_contrib + earnings, 2)

    # Member statement number — derived from member number + period so the
    # same member gets a different number each statement, reproducible across
    # runs (mirrors how funds print statement references).
    _key_src = f"{member_number}{period_start}".replace("-", "").replace(" ", "")
    if _key_src:
        stmt_no = "MS" + str(int(_key_src[:9], 36) % 10**8).zfill(8)
    else:
        stmt_no = "MS00000000"

    # Investment option + units
    opt_name, unit_price = INVESTMENT_OPTIONS.get(fund_key, INVESTMENT_OPTIONS["generic"])
    units_open = round(opening_balance / unit_price, 2) if unit_price else 0.0
    units_added = round(net_contrib / unit_price, 2) if unit_price else 0.0
    units_close = round(units_open + units_added, 2)

    def _draw(c: rl_canvas.Canvas, doc):
        c.saveState()
        # ── Header: fund wordmark + identity (left) ──────────────────
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 17)
        wordmark = fund["name"]
        c.drawString(SIDE_M, H - 12 * mm, wordmark)
        # brand accent underline under the wordmark
        c.setStrokeColor(colors.HexColor(fund["accent"]))
        c.setLineWidth(1.2)
        c.line(SIDE_M, H - 13.6 * mm,
               SIDE_M + c.stringWidth(wordmark, "Helvetica-Bold", 17), H - 13.6 * mm)

        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 8.5)
        if fund.get("full_name"):
            c.drawString(SIDE_M, H - 17.5 * mm, fund["full_name"])
        if fund.get("abn"):
            c.drawString(SIDE_M, H - 21.5 * mm, f"ABN {fund['abn']}")
        contact_bits = []
        if fund.get("phone"):
            contact_bits.append(f"T {fund['phone']}")
        if fund.get("website"):
            contact_bits.append(fund["website"])
        if contact_bits:
            c.drawString(SIDE_M, H - 25.5 * mm, "  ·  ".join(contact_bits))

        # ── Header: statement title + metadata (right) ───────────────
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 12)
        c.drawRightString(W - SIDE_M, H - 12 * mm, "SUPER STATEMENT")
        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 8.5)
        c.drawRightString(W - SIDE_M, H - 16.5 * mm, f"Statement no. {stmt_no}")
        if period_start and period_end:
            c.drawRightString(W - SIDE_M, H - 20.5 * mm,
                              f"Period  {_fmt_date(period_start)} – {_fmt_date(period_end)}")
        if member_number:
            c.drawRightString(W - SIDE_M, H - 24.5 * mm,
                              f"Member  {member_number}")

        # rule under the header block
        c.setStrokeColor(RULE)
        c.setLineWidth(0.8)
        c.line(SIDE_M, H - HEAD_H, W - SIDE_M, H - HEAD_H)

        # ── Footer ────────────────────────────────────────────────────
        c.setStrokeColor(RULE_LT)
        c.setLineWidth(0.6)
        c.line(SIDE_M, BOT_M - 4 * mm, W - SIDE_M, BOT_M - 4 * mm)
        c.setFillColor(INK_SOFT)
        c.setFont("Helvetica", 7)
        left = f"{fund['full_name']} super statement"
        if fund.get("abn"):
            left += f" · ABN {fund['abn']}"
        c.drawString(SIDE_M, BOT_M - 8 * mm, left)
        c.drawRightString(W - SIDE_M, BOT_M - 8 * mm, f"Page {doc.page}")
        c.restoreState()

    title = doc_title or f"{fund['name']} Superannuation Statement"
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=SIDE_M, rightMargin=SIDE_M,
        topMargin=HEAD_H + 6 * mm, bottomMargin=BOT_M,
        title=title, author=fund["full_name"], subject="Superannuation Statement",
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

    usable_w = W - 2 * SIDE_M
    story = []

    # ── Member details ────────────────────────────────────────────────
    mrows = [["Member name", member_name or "—", "Member number", member_number or "—"]]
    if member_address:
        mrows.append(["Member address", member_address, "", ""])
    if period_start and period_end:
        mrows.append(["Statement period",
                      f"{_fmt_date(period_start)} – {_fmt_date(period_end)}", "", ""])
    mt = Table(mrows, colWidths=[usable_w * 0.25, usable_w * 0.30,
                                 usable_w * 0.22, usable_w * 0.23])
    mt.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(mt)
    story.append(Spacer(1, 5 * mm))

    # ── Balance summary ───────────────────────────────────────────────
    story.append(Paragraph("Balance summary", _sty("h2", fontName="Helvetica-Bold",
                                                   fontSize=9.5, leading=12,
                                                   textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    bsrows = [
        [Paragraph("Opening balance", small), Paragraph(_fmt_money(opening_balance), bold_r)],
        [Paragraph("Employer contributions", small), Paragraph(_fmt_money(total_employer), bold_r)],
        [Paragraph("Employee contributions", small), Paragraph(_fmt_money(total_employee), bold_r)],
        [Paragraph("Total contributions", small), Paragraph(_fmt_money(total_contrib), bold_r)],
        [Paragraph("Contributions tax (15%)", small), Paragraph(_fmt_money(-contribs_tax), right)],
        [Paragraph("Administration fees", small), Paragraph(_fmt_money(-admin_fees), right)],
        [Paragraph("Investment fees", small), Paragraph(_fmt_money(-invest_fees), right)],
        [Paragraph("Insurance premiums", small), Paragraph(_fmt_money(-insurance), right)],
        [Paragraph("Investment earnings", small), Paragraph(_fmt_money(earnings), bold_r)],
        [Paragraph("Closing balance", bold), Paragraph(_fmt_money(closing), bold_r)],
    ]
    bt = Table(bsrows, colWidths=[usable_w * 0.6, usable_w * 0.4])
    bt.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(bt)
    story.append(Spacer(1, 5 * mm))

    # ── Investment option / unit pricing ──────────────────────────────
    story.append(Paragraph("Investment option", _sty("h3", fontName="Helvetica-Bold",
                                                     fontSize=9.5, leading=12,
                                                     textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    inv_rows = [
        [Paragraph("Option", small), Paragraph(opt_name, normal)],
        [Paragraph("Unit price (start of period)", small), Paragraph(f"{unit_price:.4f}", right)],
        [Paragraph("Units held at start", small), Paragraph(f"{units_open:,.2f}", right)],
        [Paragraph("Units purchased this period", small), Paragraph(f"{units_added:,.2f}", right)],
        [Paragraph("Units held at end", small), Paragraph(f"{units_close:,.2f}", bold_r)],
    ]
    it = Table(inv_rows, colWidths=[usable_w * 0.6, usable_w * 0.4])
    it.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(it)
    story.append(Spacer(1, 5 * mm))

    # ── Contributions (with running closing balance) ──────────────────
    story.append(Paragraph("Contributions", _sty("h4", fontName="Helvetica-Bold",
                                                 fontSize=9.5, leading=12,
                                                 textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    tdata = [[
        Paragraph("Date", _sty("hd", fontName="Helvetica-Bold", fontSize=7.5,
                               leading=10, textColor=INK)),
        Paragraph("Source", _sty("hd2", fontName="Helvetica-Bold", fontSize=7.5,
                                 leading=10, textColor=INK)),
        Paragraph("Type", _sty("hd3", fontName="Helvetica-Bold", fontSize=7.5,
                               leading=10, textColor=INK)),
        Paragraph("Employer", _sty("hd4", fontName="Helvetica-Bold", fontSize=7.5,
                                   leading=10, textColor=INK, alignment=TA_RIGHT)),
        Paragraph("Employee", _sty("hd5", fontName="Helvetica-Bold", fontSize=7.5,
                                   leading=10, textColor=INK, alignment=TA_RIGHT)),
        Paragraph("Total", _sty("hd6", fontName="Helvetica-Bold", fontSize=7.5,
                                leading=10, textColor=INK, alignment=TA_RIGHT)),
    ]]
    running = opening_balance
    for row in sorted(contributions, key=lambda r: r.get("date", "")):
        if "employer_amount" in row:
            emp, empl = float(row["employer_amount"]), float(row.get("employee_amount", 0))
        elif row.get("type") == "salary_sacrifice":
            emp, empl = 0.0, float(row.get("amount", 0))
        else:
            emp, empl = float(row.get("amount", 0)), 0.0
        row_total = emp + empl
        running = round(running + row_total, 2)
        tdata.append([
            Paragraph(_fmt_date(row.get("date", "")), normal),
            Paragraph(str(row.get("employer", ""))[:40], normal),
            Paragraph(CONTRIB_LABELS.get(str(row.get("type", "sg")), "Contribution"), normal),
            Paragraph(_fmt_money(emp), right),
            Paragraph(_fmt_money(empl), right),
            Paragraph(_fmt_money(row_total), bold_r),
        ])
    # Totals row
    tdata.append([
        Paragraph("Total for period", bold),
        Paragraph("", normal),
        Paragraph("", normal),
        Paragraph(_fmt_money(total_employer), bold_r),
        Paragraph(_fmt_money(total_employee), bold_r),
        Paragraph(_fmt_money(total_contrib), bold_r),
    ])
    ct = Table(tdata, colWidths=[22 * mm, usable_w - 22 * mm - 26 * mm - 22 * mm - 22 * mm - 22 * mm,
                                 26 * mm, 22 * mm, 22 * mm, 22 * mm], repeatRows=1)
    ct.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE_LT),
        ("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(ct)

    doc.build(story, onFirstPage=_draw, onLaterPages=_draw)
    buf.seek(0)
    return buf.read()