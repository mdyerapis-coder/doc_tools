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


def _credit_table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if header:
        style += [("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                  ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE)]
    t.setStyle(TableStyle(style))
    return t


def _credit_meta_block(story, usable_w, subject_name, date_of_birth, address,
                       source_id, report_ref, small, bold, normal):
    def _long_date(iso):
        try:
            return datetime.strptime(iso, "%Y-%m-%d").strftime("%d %B %Y")
        except ValueError:
            return iso or "—"

    txn_id = "TX" + report_ref[-8:]
    rows = [
        [Paragraph("Report for", small), Paragraph(subject_name or "—", bold),
         Paragraph("Data level", small), Paragraph("Comprehensive", bold)],
        [Paragraph("Date of birth", small), Paragraph(_long_date(date_of_birth), normal),
         Paragraph("Date generated", small),
         Paragraph(datetime.now().strftime("%d %b %Y - %H:%M"), normal)],
        [Paragraph("Address", small), Paragraph(address or "—", normal),
         Paragraph("Transaction ID", small), Paragraph(txn_id, normal)],
        [Paragraph("Verified source ID", small), Paragraph(source_id or "—", normal),
         Paragraph("Permission type", small),
         Paragraph("Consumer report + Commercial report", normal)],
    ]
    tbl = Table(rows, colWidths=[usable_w * 0.16, usable_w * 0.36,
                                 usable_w * 0.18, usable_w * 0.30])
    tbl.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -2), 0.25, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story += [tbl, Spacer(1, 4 * mm),
              Paragraph("Summary &nbsp;·&nbsp; Identity details &nbsp;·&nbsp; "
                        "Credit enquiries &nbsp;·&nbsp; Accounts &amp; repayments "
                        "&nbsp;·&nbsp; Insolvencies &amp; court actions", small),
              Spacer(1, 3 * mm)]


def _credit_score_block(story, usable_w, score, band_label, subject_name,
                        bold, small):
    story.append(Paragraph("Summary", ParagraphStyle(
        "sec", fontName="Helvetica-Bold", fontSize=9.5, leading=12,
        textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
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
    story += [score_tbl,
              Paragraph("Score scale 0–1200. A higher score indicates a lower "
                        "assessed credit risk.", small),
              Spacer(1, 3 * mm)]
    factors = [
        ("Historical Consumer Credit Application Information",
         "The type and frequency of historical credit applications can be an "
         "indicator of risk."),
        ("Account Repayment History",
         "Repayment history information can have an impact on risk."),
        ("Lack of Consumer Adverse Information",
         "Having no consumer adverse information can have an impact on risk."),
        ("Consumer Credit Application Pattern",
         "The type and frequency of credit applications can impact risk."),
    ]
    ft = Table([[Paragraph("Score key contributing factors", bold), ""]] +
               [[Paragraph(a, bold), Paragraph(b, small)] for a, b in factors],
               colWidths=[usable_w * 0.42, usable_w * 0.58])
    ft.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 0.5, RULE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story += [ft, Spacer(1, 4 * mm)]


def _credit_headlines_block(story, usable_w, enquiries, accounts, repayments,
                            small, bold, right):
    total_limit = sum(float(a.get("limit", 0)) for a in accounts)
    n_accounts, n_enquiries = len(accounts), len(enquiries)
    n_defaults = sum(1 for r in repayments
                     if "default" in str(r.get("status", "")).lower())
    today_dt = datetime.now()

    def _within(days):
        cnt = 0
        for e in enquiries:
            try:
                d = datetime.strptime(str(e.get("date", ""))[:10], "%Y-%m-%d")
            except ValueError:
                continue
            if (today_dt - d).days <= days:
                cnt += 1
        return cnt

    n_3m, n_5y = _within(90), _within(365 * 5)
    story.append(Paragraph("Headlines", ParagraphStyle(
        "sec2", fontName="Helvetica-Bold", fontSize=9.5, leading=12,
        textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    rows = [
        [Paragraph("Adverse on file", small), Paragraph("Yes" if n_defaults else "No", bold),
         Paragraph("Credit enquiries", small), Paragraph(str(n_enquiries), bold)],
        [Paragraph("Accounts", small), Paragraph(str(n_accounts), bold),
         Paragraph("Defaults", small), Paragraph(str(n_defaults), bold)],
        [Paragraph("Total limit", small), Paragraph(_fmt_money(total_limit), bold),
         Paragraph("Worst RHI status last 24m", small), Paragraph("0", bold)],
    ]
    ht = Table(rows, colWidths=[usable_w * 0.22, usable_w * 0.28,
                                usable_w * 0.28, usable_w * 0.22])
    ht.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEBELOW", (0, 0), (-1, -2), 0.25, RULE_LT),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story += [ht, Spacer(1, 4 * mm)]
    return total_limit, n_accounts, n_enquiries, n_defaults, n_3m, n_5y


def _credit_extra_tables(story, usable_w, accounts, total_limit, n_accounts,
                         n_enquiries, n_defaults, n_3m, n_5y, normal, bold_r,
                         right, small):
    story.append(Paragraph("Credit enquiries & defaults", ParagraphStyle(
        "sec3", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(f"No. of enquiries: {n_enquiries} "
                           f"&nbsp;&nbsp; No. of defaults: {n_defaults}", small))
    ed = [[Paragraph("Data", normal), Paragraph("Enquiries in last 3 months", bold_r),
           Paragraph("Enquiries in last 5 years", bold_r), Paragraph("Defaults", bold_r)],
          [Paragraph("Consumer", normal), Paragraph(str(n_3m), right),
           Paragraph(str(n_5y), right), Paragraph(str(n_defaults), right)]]
    story += [_credit_table(ed, [usable_w * 0.22, usable_w * 0.26,
                                 usable_w * 0.26, usable_w * 0.26]),
              Spacer(1, 4 * mm)]
    story.append(Paragraph("Personal insolvencies & court actions", ParagraphStyle(
        "sec4", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    insol = [[Paragraph("Data", normal), Paragraph("No. of actions", bold_r)],
             [Paragraph("Personal insolvency", normal), Paragraph("0", right)],
             [Paragraph("Default judgement", normal), Paragraph("0", right)],
             [Paragraph("Other court actions", normal), Paragraph("0", right)]]
    story += [_credit_table(insol, [usable_w * 0.6, usable_w * 0.4]),
              Spacer(1, 4 * mm)]
    story.append(Paragraph("Accounts & repayments", ParagraphStyle(
        "sec5", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(f"No. of accounts: {n_accounts} &nbsp;&nbsp; Worst RHI "
                           f"status last 24m: 0 &nbsp;&nbsp; Total limit: "
                           f"{_fmt_money(total_limit)}", small))
    story.append(Spacer(1, 1.5 * mm))
    acc = [[Paragraph("Account type", normal), Paragraph("No. of accounts", bold_r),
            Paragraph("Total current limits", bold_r),
            Paragraph("Worst repayment status", bold_r)]]
    by_type = {}
    for a in accounts:
        t = str(a.get("type", "Other"))
        cnt, lim = by_type.get(t, (0, 0.0))
        by_type[t] = (cnt + 1, lim + float(a.get("limit", 0)))
    acc.append([Paragraph("All consumer accounts", normal), Paragraph(str(n_accounts), right),
                Paragraph(_fmt_money(total_limit), right), Paragraph("0", right)])
    for t, (cnt, lim) in by_type.items():
        acc.append([Paragraph(t, normal), Paragraph(str(cnt), right),
                    Paragraph(_fmt_money(lim), right), Paragraph("0", right)])
    story += [_credit_table(acc, [usable_w * 0.4, usable_w * 0.2,
                                  usable_w * 0.22, usable_w * 0.18]),
              Spacer(1, 4 * mm)]


def _credit_identity_block(story, usable_w, subject_name, date_of_birth,
                           address, source_id, normal):
    story.append(Paragraph("Identity details", ParagraphStyle(
        "sec6", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=INK)))
    story.append(Spacer(1, 1.5 * mm))
    ident = [[Paragraph("ID source", normal), Paragraph("Names", normal),
              Paragraph("Date of birth", normal), Paragraph("Address", normal)],
             [Paragraph(source_id or "Primary", normal),
              Paragraph(subject_name or "—", normal),
              Paragraph(_fmt_date(date_of_birth) if date_of_birth else "—", normal),
              Paragraph(address or "—", normal)]]
    story += [_credit_table(ident, [usable_w * 0.22, usable_w * 0.28,
                                    usable_w * 0.18, usable_w * 0.32]),
              Spacer(1, 4 * mm)]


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

    # ── Report metadata / summary / headlines / identity overview ─────
    _credit_meta_block(story, usable_w, subject_name, date_of_birth, address,
                       source_id, report_ref, small, bold, normal)
    _credit_score_block(story, usable_w, score, band_label, subject_name,
                        bold, small)
    _total_limit, _n_accounts, _n_enquiries, _n_defaults, _n_3m, _n_5y = \
        _credit_headlines_block(story, usable_w, enquiries, accounts,
                                repayments, small, bold, right)
    _credit_extra_tables(story, usable_w, accounts, _total_limit, _n_accounts,
                         _n_enquiries, _n_defaults, _n_3m, _n_5y,
                         normal, bold_r, right, small)
    _credit_identity_block(story, usable_w, subject_name, date_of_birth,
                           address, source_id, normal)

    # ── Personal details ──────────────────────────────────────────────
    _section("Personal details")
    prows = [["Subject name", subject_name or "—",
              "Date of birth", _fmt_date(date_of_birth) if date_of_birth else "—"]]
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
    story.append(_credit_table(edata,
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
    story.append(_credit_table(adata,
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
    story.append(_credit_table(rdata,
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