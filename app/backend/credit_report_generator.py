"""
Credit Report PDF Generator
Produces an Equifax-style personal credit report in a clean black-on-white
print layout: bureau wordmark header with report reference, score summary with
band, personal details, enquiries with dates and amounts, accounts with
limit/balance/status/age, repayment history, and a responsible-lending note.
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
import pdf_common

W, H = A4
SIDE_M = 15 * mm
BOT_M = 16 * mm
HEAD_H = 24 * mm

INK       = colors.HexColor("#111111")
INK_SOFT  = colors.HexColor("#444444")
RULE      = colors.HexColor("#BBBBBB")
RULE_LT   = colors.HexColor("#DDDDDD")

BUREAUS: dict[str, dict] = {
    "equifax": {
        "name":      "Equifax",
        "full_name": "Equifax Australia",
        "address":   "Level 4, 338 Sussex Street, Sydney NSW 2000",
        "phone":     "13 23 03",
        "accent":    "#003DA6",
    },
    "illion": {
        "name":      "Illion",
        "full_name": "Illion Credit Australia",
        "address":   "Level 12, 225 Georgina Street, Brisbane QLD 4000",
        "phone":     "13 11 75",
        "accent":    "#5B2D8E",
    },
    "generic": {
        "name":      "Credit Bureau",
        "full_name": "Credit Bureau Australia",
        "address":   "",
        "phone":     "",
        "accent":    "#1e293b",
    },
}

# (low, high, label) — 0–1200 scale. Published bands:
# Equifax: below average 0–459, average 460–660, good 661–734,
#          very good 735–852, excellent 853–1200 (equifax.com.au).
# Experian (incl. former illion): low 0–299, fair 300–499, good 500–699,
#          very good 700–799, excellent 800–1200 (experian.com.au).
SCORE_BANDS = [
    (0,    459,  "Below average"),
    (460,  660,  "Average"),
    (661,  734,  "Good"),
    (735,  852,  "Very good"),
    (853,  1200, "Excellent"),
]
SCORE_BANDS_EXPERIAN = [
    (0,    299,  "Low"),
    (300,  499,  "Fair"),
    (500,  699,  "Good"),
    (700,  799,  "Very good"),
    (800,  1200, "Excellent"),
]

ACCOUNT_TYPES = ["Credit Card", "Personal Loan", "Home Loan", "Car Loan",
                 "Overdraft", "Lease", "Mobile Phone"]


def _fmt_date(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso


def _fmt_money(v: float) -> str:
    if v < 0:
        return f"-${abs(v):,.2f}"
    return f"${v:,.2f}"


def _score_band(score: int, bureau_key: str = "equifax") -> str:
    bands = (SCORE_BANDS_EXPERIAN if bureau_key in ("illion", "experian")
             else SCORE_BANDS)
    for lo, hi, label in bands:
        if lo <= score <= hi:
            return label
    return "Good"


def _account_age(opened: str, as_at: str) -> str:
    """Months since the account was opened, e.g. '3y 2m'."""
    try:
        d0 = datetime.strptime(opened, "%Y-%m-%d")
        d1 = datetime.strptime(as_at, "%Y-%m-%d")
    except ValueError:
        return "—"
    months = max((d1.year - d0.year) * 12 + (d1.month - d0.month), 0)
    if months >= 12:
        return f"{months // 12}y {months % 12}m"
    return f"{months}m"


def generate_credit_report_pdf(
    subject_name:  str,
    bureau_key:    str  = "equifax",
    score:         int  = 750,
    date_of_birth: str  = "",
    address:       str  = "",
    enquiries:     list[dict] | None = None,
    accounts:      list[dict] | None = None,
    repayments:    list[dict] | None = None,
    source_id:     str  = "",
    doc_title:     str  = "",
    seed:          int  | None = None,
    watermark:     bool = False,
    watermark_text: str = "SAMPLE",
) -> bytes:
    """enquiries:    [{date, lender, amount, type}]
    accounts:       [{type, lender, limit, balance, status, opened}]
    repayments:     [{date, lender, amount, status}] — M-13 repayment history
    source_id:      the verified source ID anchoring the identity, e.g. "Passport N1234567" """
    bureau = BUREAUS.get(bureau_key, BUREAUS["generic"])
    enquiries = enquiries or []
    accounts = accounts or []
    repayments = repayments or []
    buf = io.BytesIO()

    today_iso = datetime.now().strftime("%Y-%m-%d")
    band_label = _score_band(score, bureau_key)

    # Report reference — deterministic from subject + date so the same report
    # regenerates identically, like a real bureau reference.
    _key_src = f"{subject_name}{date_of_birth}{today_iso}".replace("-", "").replace(" ", "")
    report_ref = "CR" + str(int(_key_src[:9], 36) % 10**9).zfill(9) if _key_src else "CR000000000"

    left = [l for l in [
        bureau.get("full_name", ""),
        "  ·  ".join(x for x in [bureau.get("address", ""),
                                 f"T {bureau['phone']}" if bureau.get("phone")
                                 else ""] if x),
    ] if l]
    _draw = pdf_common.make_page_drawer(dict(
        W=W, H=H, bot_m=BOT_M, watermark=watermark,
        watermark_text=watermark_text,
        doc_title=doc_title, author=bureau["full_name"],
        subject="Credit Report",
        wordmark=bureau["name"], accent=bureau["accent"],
        left_lines=left, title="CREDIT REPORT",
        right_lines=[f"Report reference {report_ref}",
                     f"Report date {_fmt_date(today_iso)}"],
        head_h=HEAD_H / mm,
        footer_text=f"{bureau['full_name']} credit report"))

    title = doc_title or "Credit Report"
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=SIDE_M, rightMargin=SIDE_M,
        topMargin=HEAD_H + 6 * mm, bottomMargin=BOT_M,
        title=title, author=bureau["full_name"], subject="Credit Report",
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

    def _section(label):
        story.append(Paragraph(label, _sty("sec", fontName="Helvetica-Bold",
                                           fontSize=9.5, leading=12,
                                           textColor=INK)))
        story.append(Spacer(1, 1.5 * mm))

    def _clean_table(rows, col_widths, header=True, totals_last=False):
        t = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
        style = [
            ("TEXTCOLOR", (0, 0), (-1, -1), INK),
            ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE_LT),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        if header:
            style.append(("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"))
            style.append(("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE))
        if totals_last:
            style.append(("LINEABOVE", (0, -1), (-1, -1), 0.75, RULE))
        t.setStyle(TableStyle(style))
        return t

    # ── Score summary ─────────────────────────────────────────────────
    _section("Score summary")
    score_tbl = Table(
        [[Paragraph("Credit score", bold),
          Paragraph(str(score), ParagraphStyle("sc", fontName="Helvetica-Bold",
                  fontSize=20, leading=24, alignment=TA_CENTER, textColor=INK)),
          Paragraph(f"Band: {band_label}", bold),
          Paragraph(f"Subject: {subject_name or '—'}", small)]],
        colWidths=[usable_w * 0.25, usable_w * 0.2, usable_w * 0.25, usable_w * 0.3],
    )
    score_tbl.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(score_tbl)
    story.append(Paragraph(
        "Score scale 0–1200. A higher score indicates a lower assessed credit risk.",
        small))
    story.append(Spacer(1, 5 * mm))

    # ── Personal details ──────────────────────────────────────────────
    _section("Personal details")
    prows = [["Subject name", subject_name or "—",
              "Date of birth", date_of_birth or "—"]]
    if source_id:
        prows.append(["Verified source ID", source_id, "", ""])
    if address:
        prows.append(["Residential address", address, "", ""])
    pt = Table(prows, colWidths=[usable_w * 0.22, usable_w * 0.38,
                                 usable_w * 0.18, usable_w * 0.22])
    pt.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(pt)
    story.append(Spacer(1, 5 * mm))

    # ── Credit enquiries ──────────────────────────────────────────────
    _section("Credit enquiries")
    edata = [[
        Paragraph("Date", normal),
        Paragraph("Lender", normal),
        Paragraph("Type", normal),
        Paragraph("Amount", bold_r),
    ]]
    for row in sorted(enquiries, key=lambda r: r.get("date", "")):
        edata.append([
            Paragraph(_fmt_date(row.get("date", "")), normal),
            Paragraph(str(row.get("lender", ""))[:40], normal),
            Paragraph(str(row.get("type", "Credit enquiry")), normal),
            Paragraph(_fmt_money(float(row.get("amount", 0))), right),
        ])
    story.append(_clean_table(edata,
        [24 * mm, usable_w - 24 * mm - 34 * mm - 26 * mm, 34 * mm, 26 * mm]))
    story.append(Spacer(1, 5 * mm))

    # ── Credit accounts ───────────────────────────────────────────────
    _section("Credit accounts")
    adata = [[
        Paragraph("Type", normal),
        Paragraph("Lender", normal),
        Paragraph("Limit", bold_r),
        Paragraph("Balance", bold_r),
        Paragraph("Status", normal),
        Paragraph("Age", normal),
    ]]
    for row in accounts:
        adata.append([
            Paragraph(str(row.get("type", "Credit")), normal),
            Paragraph(str(row.get("lender", ""))[:36], normal),
            Paragraph(_fmt_money(float(row.get("limit", 0))), right),
            Paragraph(_fmt_money(float(row.get("balance", 0))), right),
            Paragraph(str(row.get("status", "Current")), normal),
            Paragraph(_account_age(str(row.get("opened", "")), today_iso), normal),
        ])
    story.append(_clean_table(adata,
        [26 * mm, usable_w - 26 * mm - 26 * mm - 26 * mm - 24 * mm - 18 * mm,
         26 * mm, 26 * mm, 24 * mm, 18 * mm]))
    story.append(Spacer(1, 5 * mm))

    # ── Repayment history ─────────────────────────────────────────────
    _section("Repayment history")
    rdata = [[
        Paragraph("Date", normal),
        Paragraph("Lender", normal),
        Paragraph("Amount", bold_r),
        Paragraph("Status", normal),
    ]]
    for row in sorted(repayments, key=lambda r: r.get("date", "")):
        rdata.append([
            Paragraph(_fmt_date(row.get("date", "")), normal),
            Paragraph(str(row.get("lender", ""))[:36], normal),
            Paragraph(_fmt_money(float(row.get("amount", 0))), right),
            Paragraph(str(row.get("status", "Paid on time")), normal),
        ])
    story.append(_clean_table(rdata,
        [24 * mm, usable_w - 24 * mm - 26 * mm - 30 * mm, 26 * mm, 30 * mm]))
    story.append(Spacer(1, 5 * mm))

    # ── Responsible lending note ──────────────────────────────────────
    note = Paragraph(
        "Responsible lending: the lender must assess whether this credit is "
        "suitable for the borrower's objectives, needs and financial situation, "
        "including their ability to repay without hardship. Figures above are "
        "drawn from the subject's declared income and stated commitments.",
        ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=7,
                       leading=10, textColor=colors.HexColor("#666666")))
    story.append(note)

    doc.build(story, onFirstPage=_draw, onLaterPages=_draw)
    buf.seek(0)
    return buf.read()