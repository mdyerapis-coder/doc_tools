"""
Payslip PDF engine — clean black-on-white print layout.

Layout mirrors how AU employers actually print payslips (WA DOE / Fair Work
style): wordmark header, employee detail grid, Pay Summary with Current + YTD
columns, earnings with Units x Rate, deductions, employer superannuation shown
separately, and a disbursement block. Hairline rules instead of colour bands.
"""

import io
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
import pdf_common

WHITE = colors.white
INK       = colors.HexColor("#111111")
INK_SOFT  = colors.HexColor("#444444")
RULE      = colors.HexColor("#BBBBBB")
RULE_LT   = colors.HexColor("#DDDDDD")

SIDE_M = 15 * mm
HEAD_H = 24 * mm          # header text block
TOP_OFF = HEAD_H + 6 * mm


# ── Theme ─────────────────────────────────────────────────────────────────────
@dataclass
class Theme:
    accent: colors.Color   # wordmark underline / small emphasis
    rule:   colors.Color   # section rules


THEMES: dict = {
    "navy":    Theme(accent=colors.HexColor("#1A3C5E"), rule=RULE),
    "slate":   Theme(accent=colors.HexColor("#2D3748"), rule=RULE),
    "forest":  Theme(accent=colors.HexColor("#1B4332"), rule=RULE),
    "minimal": Theme(accent=colors.HexColor("#212121"), rule=RULE_LT),
}


# ── Data classes ──────────────────────────────────────────────────────────────
@dataclass
class EarningItem:
    description: str
    hours:       float = 0.0
    rate:        float = 0.0
    amount:      float = 0.0
    ytd_amount:  float = 0.0


@dataclass
class DeductionItem:
    description: str
    amount:      float
    ytd_amount:  float = 0.0


@dataclass
class CompanyConfig:
    name: str = "Your Company Pty Ltd"
    abn:  str = "XX XXX XXX XXX"
    addr: str = "123 Example Street, Melbourne VIC 3000"

    @classmethod
    def from_file(cls, path: str = "company.json") -> "CompanyConfig":
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Company config not found: {path}\n"
                'Create it with: { "name": "...", "abn": "...", "addr": "..." }'
            )
        with open(path) as f:
            data = json.load(f)
        missing = [k for k in ("name", "abn", "addr") if k not in data]
        if missing:
            raise ValueError(f"company.json missing fields: {missing}")
        return cls(**{k: data[k] for k in ("name", "abn", "addr")})


@dataclass
class PayslipData:
    company_name:     str = "Your Company Pty Ltd"
    company_abn:      str = "XX XXX XXX XXX"
    company_addr:     str = "123 Example Street, Melbourne VIC 3000"
    employee_name:    str = "Jane Smith"
    employee_id:      str = "EMP-001"
    position:         str = "Senior Software Engineer"
    department:       str = "Engineering"
    employment_type:  str = "Full-time"      # Full-time | Part-time | Casual
    award:            str = ""               # award/agreement title (Fair Work reg 3.46)
    tax_file_number:  str = "XXX-XXX-XXX"
    pay_period_start: str = "01/05/2026"
    pay_period_end:   str = "31/05/2026"
    payment_date:     str = "31/05/2026"
    pay_frequency:    str = "Monthly"
    earnings: List[EarningItem] = field(default_factory=lambda: [
        EarningItem("Base Salary", amount=8_333.33),
    ])
    deductions: List[DeductionItem] = field(default_factory=lambda: [
        DeductionItem("Income Tax (PAYG Withholding)", 2_145.00),
    ])
    # Employer contributions (super etc.) shown separately — do NOT reduce net pay
    employer_contributions: List[DeductionItem] = field(default_factory=lambda: [
        DeductionItem("Superannuation (11.5%)", 958.33),
    ])
    # Leave balances in hours (permanent staff only; casuals don't accrue)
    leave_balances:   List[dict] = field(default_factory=list)
    bank_name:      str = "Commonwealth Bank"
    account_name:   str = "Jane Smith"
    bsb:            str = "062-000"
    account_number: str = "XXXX 1234"

    @classmethod
    def with_company(cls, company: CompanyConfig, **kwargs) -> "PayslipData":
        return cls(
            company_name=company.name,
            company_abn=company.abn,
            company_addr=company.addr,
            **kwargs,
        )


# ── Helpers ───────────────────────────────────────────────────────────────────
def _fmt_date(iso: str) -> str:
    """Accepts YYYY-MM-DD or DD/MM/YYYY; returns DD/MM/YYYY."""
    for pat in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(iso, pat).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return iso


def _mask_tfn(tfn: str) -> str:
    digits = "".join(ch for ch in tfn if ch.isdigit())
    if not digits:
        return "—"
    return "··· " + digits[-3:]


def _mask_account(acct: str) -> str:
    digits = "".join(ch for ch in acct if ch.isdigit())
    if len(digits) <= 4:
        return acct
    return "•••• " + digits[-4:]


def fmt(n: float) -> str:
    if n < 0:
        return f"-${abs(n):,.2f}"
    return f"${n:,.2f}"


def _font(c, name, size):        c.setFont(name, size)
def _line(c, x1, y1, x2, y2, col, width=0.5):
    c.setStrokeColor(col); c.setLineWidth(width); c.line(x1, y1, x2, y2)


def _text(c, x, y, txt, align="left"):
    s = str(txt)
    if align == "right":    c.drawRightString(x, y, s)
    elif align == "center": c.drawCentredString(x, y, s)
    else:                   c.drawString(x, y, s)


def _section_label(c, x, y, label, t: Theme):
    """Small-caps section label with a hairline rule under it."""
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica-Bold", 8)
    _text(c, x, y, label.upper())
    _line(c, x, y - 1.6 * mm, x + c.stringWidth(label.upper(), "Helvetica-Bold", 8),
          y - 1.6 * mm, t.accent, 0.8)


def _kv(c, x, y, w, label, value, value_bold=True):
    """Label/value pair: small grey label above bold value."""
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    _text(c, x, y, label)
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold" if value_bold else "Helvetica", 9.5)
    _text(c, x, y - 4.4 * mm, value)


# ── Sections ──────────────────────────────────────────────────────────────────
def draw_header(c, data: PayslipData, W, H, t: Theme):
    # Wordmark + employer identity (left)
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold", 16)
    wordmark = data.company_name
    _text(c, SIDE_M, H - 11 * mm, wordmark)
    _line(c, SIDE_M, H - 12.6 * mm,
          SIDE_M + c.stringWidth(wordmark, "Helvetica-Bold", 16), H - 12.6 * mm,
          t.accent, 1.2)
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 8.5)
    if data.company_abn:
        _text(c, SIDE_M, H - 16.5 * mm, f"ABN {data.company_abn}")
    if data.company_addr:
        _text(c, SIDE_M, H - 20.5 * mm, data.company_addr)

    # PAYSLIP + period (right)
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold", 15)
    _text(c, W - SIDE_M, H - 11 * mm, "PAYSLIP", "right")
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 8.5)
    if data.pay_period_start and data.pay_period_end:
        _text(c, W - SIDE_M, H - 15.5 * mm,
              f"Pay period  {_fmt_date(data.pay_period_start)} – {_fmt_date(data.pay_period_end)}", "right")
    if data.payment_date:
        _text(c, W - SIDE_M, H - 19.5 * mm, f"Payment date  {_fmt_date(data.payment_date)}", "right")

    _line(c, SIDE_M, H - TOP_OFF + 2 * mm, W - SIDE_M, H - TOP_OFF + 2 * mm, RULE, 0.8)


def draw_employee_info(c, data: PayslipData, W, top_y, t: Theme) -> float:
    y = top_y - 3 * mm
    col1, col2 = SIDE_M, W / 2 + 4 * mm
    rh = 11 * mm

    _kv(c, col1, y, col2 - col1 - 4 * mm, "Employee name", data.employee_name)
    _kv(c, col2, y, W - SIDE_M - col2, "Employee ID", data.employee_id)
    y -= rh
    _kv(c, col1, y, col2 - col1 - 4 * mm, "Position", data.position)
    _kv(c, col2, y, W - SIDE_M - col2, "Department", data.department)
    y -= rh
    _kv(c, col1, y, col2 - col1 - 4 * mm, "Employment type",
        data.employment_type or "Full-time")
    _kv(c, col2, y, W - SIDE_M - col2, "Award / agreement", data.award or "—")
    y -= rh
    _kv(c, col1, y, col2 - col1 - 4 * mm, "Pay frequency", data.pay_frequency)
    _kv(c, col2, y, W - SIDE_M - col2, "Tax file number",
        _mask_tfn(data.tax_file_number))
    return y - rh + 3 * mm


def draw_pay_summary(c, data: PayslipData, W, top_y, t: Theme) -> float:
    """Pay Summary block: Current + YTD columns (WA DOE style)."""
    y = top_y - 4 * mm
    gross = sum(i.amount or i.hours * i.rate for i in data.earnings)
    ytd_gross = sum(i.ytd_amount or (i.amount or i.hours * i.rate) for i in data.earnings)
    total_ded = sum(d.amount for d in data.deductions)
    ytd_ded = sum(d.ytd_amount or d.amount for d in data.deductions)
    net = gross - total_ded
    ytd_net = ytd_gross - ytd_ded
    super_total = sum(d.amount for d in data.employer_contributions)
    ytd_super = sum(d.ytd_amount or d.amount for d in data.employer_contributions)

    _section_label(c, SIDE_M, y, "Pay summary", t)
    y -= 6 * mm

    cx, cy = W - 62 * mm, W - SIDE_M      # current / ytd right edges
    row_h = 5.6 * mm
    fs = 9

    def prow(label, cur, yr, bold=False, rule_above=False):
        nonlocal y
        if rule_above:
            _line(c, SIDE_M, y + row_h - 1.4 * mm, W - SIDE_M, y + row_h - 1.4 * mm, RULE, 0.7)
        c.setFillColor(INK)
        _font(c, "Helvetica-Bold" if bold else "Helvetica", fs)
        _text(c, SIDE_M, y, label)
        _font(c, "Helvetica-Bold" if bold else "Helvetica", fs)
        _text(c, cx, y, fmt(cur), "right")
        _text(c, cy, y, fmt(yr), "right")
        y -= row_h

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    _text(c, cx, y, "This pay", "right")
    _text(c, cy, y, "Year to date", "right")
    y -= 5 * mm

    prow("Gross earnings", gross, ytd_gross)
    prow("Less: PAYG withholding", -total_ded, -ytd_ded)
    prow("Net pay", net, ytd_net, bold=True, rule_above=True)
    prow("Employer superannuation", super_total, ytd_super)

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica-Oblique", 7)
    _text(c, SIDE_M, y - 0.5 * mm,
          "Superannuation is paid by the employer on top of salary — not deducted from net pay.")
    return y - 6 * mm


def _money_cell(c, x, y, value, fs, bold=True):
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold" if bold else "Helvetica", fs)
    _text(c, x, y, fmt(value), "right")


def draw_earnings(c, data: PayslipData, W, top_y, t: Theme, template: str) -> float:
    show_ytd = template == "detailed"
    show_units = template != "compact"
    fs = 8 if template == "compact" else 9
    rh = 5.6 * mm if template == "compact" else 6.4 * mm

    y = top_y - 4 * mm
    _section_label(c, SIDE_M, y, "Earnings", t)
    y -= 6 * mm

    # column right edges
    cy = W - SIDE_M                       # amount / period
    ca = W - 52 * mm if show_ytd else W - SIDE_M   # current
    cr = W - 78 * mm if show_units else ca         # rate
    cu = W - 100 * mm if show_units else ca        # units

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    if show_units:
        _text(c, cu, y, "Units", "right")
        _text(c, cr, y, "Rate", "right")
    _text(c, ca, y, "Year to date" if show_ytd else "Amount", "right")
    y -= 5 * mm

    total, ytd_total = 0.0, 0.0
    for item in data.earnings:
        c.setFillColor(INK)
        _font(c, "Helvetica", fs)
        _text(c, SIDE_M, y, item.description)
        if show_units and item.hours:
            _font(c, "Helvetica", fs)
            _text(c, cu, y, f"{item.hours:.1f}", "right")
        if show_units and item.rate:
            _font(c, "Helvetica", fs)
            _text(c, cr, y, fmt(item.rate), "right")
        amt = item.amount or item.hours * item.rate
        _money_cell(c, ca, y, amt, fs)
        if show_ytd:
            _money_cell(c, cy, y, item.ytd_amount or amt, fs, bold=False)
        total += amt
        ytd_total += item.ytd_amount or amt
        y -= rh

    # totals row
    _line(c, SIDE_M, y + rh - 1.4 * mm, W - SIDE_M, y + rh - 1.4 * mm, RULE, 0.7)
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold", fs)
    _text(c, SIDE_M, y, "Total gross earnings")
    _money_cell(c, ca, y, total, fs)
    if show_ytd:
        _money_cell(c, cy, y, ytd_total, fs)
    return y - rh - 2 * mm


def draw_deductions(c, data: PayslipData, W, top_y, t: Theme, template: str) -> float:
    show_ytd = template == "detailed"
    fs = 8 if template == "compact" else 9
    rh = 5.6 * mm if template == "compact" else 6.4 * mm

    y = top_y - 4 * mm
    _section_label(c, SIDE_M, y, "Deductions", t)
    y -= 6 * mm

    cy = W - 52 * mm if show_ytd else W - SIDE_M
    ca = W - SIDE_M

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    if show_ytd:
        _text(c, cy, y, "This pay", "right")
        _text(c, ca, y, "Year to date", "right")
    else:
        _text(c, ca, y, "Amount", "right")
    y -= 5 * mm

    total, ytd_total = 0.0, 0.0
    for item in data.deductions:
        c.setFillColor(INK)
        _font(c, "Helvetica", fs)
        _text(c, SIDE_M, y, item.description)
        _money_cell(c, ca if not show_ytd else cy, y, item.amount, fs)
        if show_ytd:
            _money_cell(c, cy, y, item.ytd_amount or item.amount, fs, bold=False)
        total += item.amount
        ytd_total += item.ytd_amount or item.amount
        y -= rh

    _line(c, SIDE_M, y + rh - 1.4 * mm, W - SIDE_M, y + rh - 1.4 * mm, RULE, 0.7)
    c.setFillColor(INK)
    _font(c, "Helvetica-Bold", fs)
    _text(c, SIDE_M, y, "Total deductions")
    _money_cell(c, ca if not show_ytd else cy, y, total, fs)
    if show_ytd:
        _money_cell(c, cy, y, ytd_total, fs)
    return y - rh - 2 * mm


def draw_employer_contributions(c, data: PayslipData, W, top_y, t: Theme,
                                template: str = "standard") -> float:
    if not data.employer_contributions:
        return top_y

    show_ytd = template == "detailed"
    fs = 9
    rh = 6.4 * mm

    y = top_y - 4 * mm
    _section_label(c, SIDE_M, y, "Employer superannuation", t)
    y -= 6 * mm

    cy = W - 52 * mm if show_ytd else W - SIDE_M
    ca = W - SIDE_M

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    if show_ytd:
        _text(c, cy, y, "This pay", "right")
        _text(c, ca, y, "Year to date", "right")
    else:
        _text(c, ca, y, "Amount", "right")
    y -= 5 * mm

    total, ytd_total = 0.0, 0.0
    for item in data.employer_contributions:
        c.setFillColor(INK)
        _font(c, "Helvetica", fs)
        _text(c, SIDE_M, y, item.description)
        _money_cell(c, ca if not show_ytd else cy, y, item.amount, fs)
        if show_ytd:
            _money_cell(c, cy, y, item.ytd_amount or item.amount, fs, bold=False)
        total += item.amount
        ytd_total += item.ytd_amount or item.amount
        y -= rh

    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica-Oblique", 7)
    _text(c, SIDE_M, y - 0.5 * mm,
          "Superannuation guarantee contributions are paid by the employer in "
          "addition to salary.")
    return y - 6 * mm


def draw_leave_balances(c, data: PayslipData, W, top_y, t: Theme) -> float:
    """Leave balances in hours — only rendered when the employee accrues leave
    (permanent staff). Casuals have no leave block, matching real payslips."""
    if not data.leave_balances:
        return top_y
    y = top_y - 4 * mm
    _section_label(c, SIDE_M, y, "Leave balances", t)
    y -= 6 * mm

    ca = W - 62 * mm
    cy = W - SIDE_M
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7.5)
    _text(c, ca, y, "Accrued (hrs)", "right")
    _text(c, cy, y, "Balance (hrs)", "right")
    y -= 5 * mm

    for item in data.leave_balances:
        c.setFillColor(INK)
        _font(c, "Helvetica", 9)
        _text(c, SIDE_M, y, str(item.get("type", "Leave")))
        _font(c, "Helvetica", 9)
        _text(c, ca, y, f"{float(item.get('accrued', 0)):.2f}", "right")
        _font(c, "Helvetica-Bold", 9)
        _text(c, cy, y, f"{float(item.get('balance', 0)):.2f}", "right")
        y -= 6 * mm
    return y - 2 * mm


def draw_disbursement(c, data: PayslipData, W, top_y, t: Theme) -> float:
    y = top_y - 4 * mm
    _section_label(c, SIDE_M, y, "Disbursement details", t)
    y -= 6 * mm

    col_w = (W - 2 * SIDE_M) / 4
    pairs = [
        ("Bank", data.bank_name),
        ("Account name", data.account_name),
        ("BSB", data.bsb),
        ("Account number", _mask_account(data.account_number)),
    ]
    for i, (label, value) in enumerate(pairs):
        x = SIDE_M + i * col_w
        _kv(c, x, y, col_w - 4 * mm, label, value, value_bold=False)
    return y - 11 * mm - 2 * mm


def draw_footer(c, W, H, t: Theme):
    y = 12 * mm
    _line(c, SIDE_M, y + 4 * mm, W - SIDE_M, y + 4 * mm, RULE_LT, 0.6)
    c.setFillColor(INK_SOFT)
    _font(c, "Helvetica", 7)
    _text(c, SIDE_M, y,
          "This payslip is confidential and intended for the named employee only. "
          "Please retain for your records.")


# ── Public API ────────────────────────────────────────────────────────────────
def generate_payslip_bytes(data: PayslipData, template: str = "standard",
                            theme_name: str = "navy",
                            watermark: bool = False,
                            watermark_text: str = "SAMPLE") -> bytes:
    t = THEMES.get(theme_name, THEMES["navy"])
    buf = io.BytesIO()
    W, H = A4
    c = canvas.Canvas(buf, pagesize=A4)
    pdf_common.set_metadata(c, f"Payslip — {data.company_name}",
                            data.company_name, "Payslip")
    pdf_common.apply_watermark(c, W, H, watermark, watermark_text)
    c.setTitle(f"Payslip – {data.employee_name} – {_fmt_date(data.payment_date)}")

    draw_header(c, data, W, H, t)
    y = H - TOP_OFF - 4 * mm
    y = draw_employee_info(c, data, W, y, t)
    y = draw_pay_summary(c, data, W, y, t)
    y = draw_earnings(c, data, W, y, t, template)
    y = draw_deductions(c, data, W, y, t, template)
    y = draw_employer_contributions(c, data, W, y, t, template)
    y = draw_leave_balances(c, data, W, y, t)
    draw_disbursement(c, data, W, y, t)
    draw_footer(c, W, H, t)

    c.save()
    return buf.getvalue()


def generate_payslip(data: PayslipData, output_path: str = "payslip.pdf",
                     template: str = "standard", theme: str = "navy") -> str:
    pdf_bytes = generate_payslip_bytes(data, template, theme)
    with open(output_path, "wb") as f:
        f.write(pdf_bytes)
    gross = sum(i.amount or i.hours * i.rate for i in data.earnings)
    total_ded = sum(d.amount for d in data.deductions)
    print(f"✅  Payslip saved → {os.path.abspath(output_path)}")
    print(f"   Gross: {fmt(gross)}   |   Deductions: {fmt(total_ded)}   |   Net: {fmt(gross - total_ded)}")
    return output_path