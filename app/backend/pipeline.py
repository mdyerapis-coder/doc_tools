"""
Pipeline orchestration — one persona spec in, a consistent document bundle out.

A single persona definition fans out into:
  - N payslips      (same employer, ABN, pay frequency, salary)
  - bank statements (same name, matching dates and balances)
  - super statement (same name and period)
  - credit report   (same name)

`PersonaSpec.validate()` checks the schema before any PDF is drawn; statement
running balances are chained inside the renderer.
"""

import io
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from payslip_generator import PayslipData, EarningItem, DeductionItem, generate_payslip_bytes
from statement_exporter import (BANKS, bank_display_name, generate_statement_pdf,
                                generate_credit_card_statement_pdf)
from super_generator import FUNDS as SUPER_FUNDS, generate_super_pdf
from credit_report_generator import BUREAUS as CREDIT_BUREAUS, generate_credit_report_pdf
import spend_router

# AU postcodes: 0200–0299 ACT, 0800–0899 NT, 1000–7999 states/territories,
# 8000–9999 PO-box ranges. The previous pattern's `0[289]\d{2|…}` branch also
# missed 08xx (Darwin) and 0300–0799.
_AU_POSTCODE_RE = re.compile(r"\b(0[0-9]\d{2}|[1-7]\d{3}|[89]\d{3})\b")


def _postcode_from_address(address: str) -> str | None:
    """Pull a 4-digit Australian postcode out of a free-text address."""
    m = _AU_POSTCODE_RE.search(address or "")
    return m.group(1) if m else None


# Minimum OSM places before the merchant set is considered credible enough to
# tailor a statement to; below this, the generic transaction set is used.
_MIN_TAILORED_PLACES = 8


# ── Persona spec ──────────────────────────────────────────────────────────────
# Valid Australian source IDs the persona identity may be anchored to.
# id_number patterns are checked in validate(); keep loose — real numbers vary.
_ID_TYPES = {
    "passport": re.compile(r"^[A-Z]{1,2}\d{6,8}$"),   # e.g. N1234567
    "licence":  re.compile(r"^[A-Z0-9\- ]{5,12}$"),   # state-issued, varies
    "medicare": re.compile(r"^\d{10}$"),              # 10-digit IRN incl. check digit
}


@dataclass
class PersonaSpec:
    # Identity — anchored to a valid source ID document
    name:            str
    id_type:         str = "passport"     # passport | licence | medicare
    id_number:       str = ""
    dob:             str = ""            # YYYY-MM-DD
    address:         str = ""
    # Employment
    employer:        str = ""
    employer_abn:    str = ""
    position:        str = ""
    department:      str = ""
    employment_type: str = "Full-time"    # Full-time | Part-time | Casual
    award:           str = ""             # award/agreement title
    salary_per_period: float = 0.0
    pay_frequency:   str = "fortnightly"
    pay_periods:     int = 3             # number of payslips to emit
    overtime_hours:  float = 0.0         # M-14: overtime hours per period
    overtime_rate:   float = 0.0         # M-14: $/hr; 0 = auto (1.5× base hourly)
    allowances:      list = field(default_factory=list)  # M-14: [{"name","amount"}]
    statements:      int = 3             # M-11: consecutive monthly bank statements
    employee_contribution: float = 0.0   # M-12: salary sacrifice per period
    # Banking
    bank_key:        str = "generic"
    layout_bank:     str = ""            # optional statement style override
    bsb:             str = ""
    account_number:  str = ""
    opening_balance: float = 1_500.0
    # Super
    fund_key:        str = "australiansuper"
    member_number:   str = ""
    super_opening:   float = 25_000.0
    # Credit
    bureau_key:      str = "equifax"
    credit_score:    int = 750
    # Options
    account_type:    str = "debit"       # debit | credit_card
    sample_watermark: bool = False       # diagonal watermark on every PDF
    watermark_text:  str = "SAMPLE"      # watermark wording (SAMPLE, SPECIMEN…)
    tax_free_threshold: bool = True      # claim the tax-free threshold
    help_debt:       bool = False        # HELP/HECS repayment withheld
    include_apk:     bool = True         # ship the myVicRoads APK in the bundle
    employer_address: str = ""           # resolved from ABN Lookup when blank

    def bank_errors(self) -> list[str]:
        errs = []
        if self.bank_key not in BANKS:
            errs.append("bank_key: choose a supported bank")
        if self.layout_bank and self.layout_bank not in BANKS:
            errs.append("layout_bank: choose a supported style or leave it blank")
        return errs

    def validate(self) -> list[str]:
        """Return a list of human-readable problems; empty list == valid."""
        return (self.bank_errors()
                + _identity_errors(self)
                + _employment_errors(self)
                + _account_errors(self))


# ── Derived documents ─────────────────────────────────────────────────────────
_FREQ_DAYS = {
    "weekly": 7, "fortnightly": 14, "fortnight": 14,
    "monthly": 30, "quarterly": 91, "annual": 365,
}


def _identity_errors(spec: PersonaSpec) -> list[str]:
    errs = []
    if not spec.name.strip():
        errs.append("name is required")
    if spec.id_type not in _ID_TYPES:
        errs.append("id_type must be one of %s (got %r)"
                    % ("/".join(sorted(_ID_TYPES)), spec.id_type))
    id_digits = re.sub(r"[\s\-]", "", spec.id_number or "")
    if not _ID_TYPES.get(spec.id_type, _ID_TYPES["passport"]).match(id_digits):
        errs.append("id_number %r does not match a valid %s format"
                    % (spec.id_number, spec.id_type))
    if not (spec.dob and re.match(r"^\d{4}-\d{2}-\d{2}$", spec.dob)):
        errs.append("dob must be YYYY-MM-DD (got %r)" % spec.dob)
    if not (spec.address or "").strip():
        errs.append("address is required")
    return errs


def _employment_errors(spec: PersonaSpec) -> list[str]:
    errs = []
    if not spec.employer.strip():
        errs.append("employer is required")
    digits = re.sub(r"\D", "", spec.employer_abn or "")
    if len(digits) != 11:
        errs.append("employer_abn must be 11 digits, optionally space-"
                    "grouped (got %r)" % spec.employer_abn)
    if spec.pay_periods < 1:
        errs.append("pay_periods must be >= 1")
    if spec.salary_per_period <= 0:
        errs.append("salary_per_period must be > 0")
    if spec.pay_frequency not in _FREQ_DAYS:
        errs.append("pay_frequency must be one of weekly/fortnightly/"
                    "fortnight/monthly/quarterly/annual (got %r)"
                    % spec.pay_frequency)
    if spec.overtime_hours < 0:
        errs.append("overtime_hours must be >= 0")
    if spec.employee_contribution < 0:
        errs.append("employee_contribution must be >= 0")
    for a in spec.allowances:
        if not isinstance(a, dict) or float(a.get("amount", 0)) <= 0:
            errs.append("each allowance needs a positive 'amount'")
            break
    return errs


def _account_errors(spec: PersonaSpec) -> list[str]:
    errs = []
    if spec.credit_score < 0 or spec.credit_score > 1200:
        errs.append("credit_score must be between 0 and 1200")
    if spec.statements < 1:
        errs.append("statements must be >= 1")
    if spec.account_type not in ("debit", "credit_card"):
        errs.append("account_type must be debit or credit_card (got %r)"
                    % spec.account_type)
    if spec.fund_key not in SUPER_FUNDS:
        errs.append("fund_key: choose a supported fund")
    if spec.bureau_key not in CREDIT_BUREAUS:
        errs.append("bureau_key: choose a supported bureau")
    bsb_digits = re.sub(r"[\s\-]", "", spec.bsb or "")
    if not bsb_digits or len(bsb_digits) != 6 or not bsb_digits.isdigit():
        errs.append("bsb must be 6 digits, optionally space/hyphen-grouped "
                    "(got %r)" % spec.bsb)
    if not (spec.account_number or "").strip():
        errs.append("account_number is required")
    return errs



def _derive_dates(spec: PersonaSpec) -> tuple[str, str]:
    """Statement period spanning the payslip run (ends today)."""
    end = datetime.now()
    start = end - timedelta(days=_FREQ_DAYS.get(spec.pay_frequency, 14)
                             * spec.pay_periods)
    return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


_PAY_PERIOD_HOURS = {
    "weekly": 38, "fortnightly": 76, "fortnight": 76,
    "monthly": 0, "quarterly": 0, "annual": 0,
}


def _build_earnings(spec: PersonaSpec, a: dict) -> list[EarningItem]:
    hours = _PAY_PERIOD_HOURS.get(spec.pay_frequency, 0)
    hourly = round(a["salary_amt"] / hours, 2) if hours else 0.0
    earnings = [EarningItem(description="Salary", hours=hours, rate=hourly,
                            amount=a["salary_amt"], ytd_amount=a["ytd_salary"])]
    if a["overtime_amt"]:
        earnings.append(EarningItem(description="Overtime",
                                    hours=spec.overtime_hours, rate=a["rate"],
                                    amount=a["overtime_amt"],
                                    ytd_amount=a["ytd_ot"]))
    for name, amt in a["allowance_items"]:
        earnings.append(EarningItem(description=name, hours=0.0, rate=0.0,
                                    amount=amt,
                                    ytd_amount=a["ytd_allow"][name]))
    return earnings


def _make_payslips(spec: PersonaSpec) -> list[PayslipData]:
    out: list[PayslipData] = []
    freq_days = _FREQ_DAYS.get(spec.pay_frequency, 14)
    today = datetime.now()

    # M-09: YTD is a true running total across the whole run — accumulate
    # per-period gross and deductions instead of a linear ×(i+1) estimate.
    # M-14: overtime line (auto rate = 1.5× the base hourly) and allowance
    # lines are synthesized as extra EarningItems; all templates render them.
    overtime_amt = 0.0
    rate = 0.0
    if spec.overtime_hours > 0:
        rate = spec.overtime_rate or round(spec.salary_per_period / 38, 2) * 1.5
        overtime_amt = round(spec.overtime_hours * rate, 2)
    allowance_items = [(str(a.get("name", "Allowance")).strip() or "Allowance",
                        round(float(a.get("amount", 0)), 2))
                       for a in spec.allowances if a.get("amount")]

    ytd_gross = 0.0
    ytd_payg = 0.0
    ytd_super = 0.0
    ytd_salary = 0.0
    ytd_ot = 0.0
    ytd_allow = {a[0]: 0.0 for a in allowance_items}
    ytd_sacrifice = 0.0
    sacrifice = round(spec.employee_contribution, 2)  # pre-tax super per period
    super_rate = 12.0   # Superannuation Guarantee rate
    # Permanent staff accrue annual + personal leave; casuals don't.
    is_permanent = (spec.employment_type or "").strip().lower() != "casual"
    leave_al = 76.0     # opening annual leave hours
    leave_pl = 38.0     # opening personal/carer's leave hours
    for i in range(spec.pay_periods):
        pay_date = today - timedelta(days=freq_days * (spec.pay_periods - 1 - i))
        period_start = pay_date - timedelta(days=freq_days)

        salary_amt = round(spec.salary_per_period, 2)
        gross = round(salary_amt + overtime_amt
                      + sum(amt for _, amt in allowance_items), 2)
        # Salary sacrifice comes out pre-tax: PAYG is assessed on the reduced
        # taxable gross; the sacrifice itself is a separate deduction line.
        payg = _payg_withholding(round(gross - sacrifice, 2), spec.pay_frequency,
                                 spec.tax_free_threshold, spec.help_debt)
        super_amt = round(gross * super_rate / 100, 2)
        ytd_sacrifice = round(ytd_sacrifice + sacrifice, 2)
        ytd_gross = round(ytd_gross + gross, 2)
        ytd_payg = round(ytd_payg + payg, 2)
        ytd_super = round(ytd_super + super_amt, 2)
        ytd_salary = round(ytd_salary + salary_amt, 2)
        ytd_ot = round(ytd_ot + overtime_amt, 2)
        for a_name, a_amt in allowance_items:
            ytd_allow[a_name] = round(ytd_allow[a_name] + a_amt, 2)

        earnings = _build_earnings(spec, dict(
            salary_amt=salary_amt, overtime_amt=overtime_amt, rate=rate,
            allowance_items=allowance_items, ytd_salary=ytd_salary,
            ytd_ot=ytd_ot, ytd_allow=ytd_allow))

        out.append(PayslipData(
            company_name=spec.employer,
            company_abn=spec.employer_abn,
            company_addr=(spec.employer_address
                          or _employer_address(spec.employer_abn, spec.employer)),
            employee_name=spec.name,
            employee_id=f"{spec.name.split()[0][:3].upper()}{1000 + i}",
            employee_address=spec.address,
            position=spec.position,
            department=spec.department,
            employment_type=spec.employment_type,
            award=spec.award,
            tax_file_number=f"{100000000 + (i * 7919 + 1234567) % 800000000:09d}",
            pay_period_start=period_start.strftime("%Y-%m-%d"),
            pay_period_end=pay_date.strftime("%Y-%m-%d"),
            payment_date=pay_date.strftime("%Y-%m-%d"),
            pay_frequency=spec.pay_frequency,
            earnings=earnings,
            deductions=(
                ([DeductionItem(description="Salary sacrifice super (pre-tax)",
                                amount=sacrifice, ytd_amount=ytd_sacrifice)]
                 if sacrifice > 0 else [])
                + [DeductionItem(description="PAYG Withholding",
                                 amount=payg, ytd_amount=ytd_payg)]),
            employer_contributions=[DeductionItem(
                description=f"Superannuation Guarantee ({super_rate:.0f}%)",
                amount=super_amt, ytd_amount=ytd_super)],
            leave_balances=(
                [{"type": "Annual leave", "accrued": 2.92, "balance": round(leave_al, 2)},
                 {"type": "Personal/carer's leave", "accrued": 1.46,
                  "balance": round(leave_pl, 2)}] if is_permanent else []),
            bank_name=bank_display_name(spec.bank_key),
            account_name=spec.name,
            bsb=spec.bsb,
            account_number=spec.account_number,
        ))
        if is_permanent:
            leave_al += 2.92   # ~4 weeks/year accrual per fortnight
            leave_pl += 1.46   # ~10 days/year personal leave
    return out


def _help_repayment(annual_income: float) -> float:
    """HELP/HECS annual repayment, 2026-27 marginal scale (ATO).

    From 2025-26 repayments are marginal: nil to $69,528; 15c per $1 above
    $69,528 up to $129,717; then $9,028 + 17c per $1 above $129,717 up to
    $186,050; 10% of total repayment income above $186,050.
    """
    if annual_income <= 69_528:
        return 0.0
    if annual_income <= 129_717:
        return (annual_income - 69_528) * 0.15
    if annual_income <= 186_050:
        return 9_028 + (annual_income - 129_717) * 0.17
    return annual_income * 0.10


def _payg_withholding(period_gross: float, pay_frequency: str,
                      tax_free_threshold: bool = True,
                      help_debt: bool = False) -> float:
    """PAYG withholding per period using the 2026-27 resident tax scale
    plus the 2% Medicare levy, with optional no-tax-free-threshold scale
    and HELP/HECS repayment.

    Annualises the period gross, applies the bracket scale, then divides
    back across the year's pay periods — the same approach as ATO
    withholding schedules. 2026-27 rates (ATO, tax rates — Australian
    residents): 0% to $18,200; 15% to $45,000; $4,020 + 30% to $135,000;
    $31,020 + 37% to $190,000; $51,370 + 45% above $190,000."""
    periods = {"weekly": 52, "fortnightly": 26, "fortnight": 26,
               "monthly": 12, "quarterly": 4, "annual": 1}.get(pay_frequency, 26)
    annual = period_gross * periods
    if tax_free_threshold:
        if annual <= 18_200:
            tax = 0.0
        elif annual <= 45_000:
            tax = (annual - 18_200) * 0.15
        elif annual <= 135_000:
            tax = 4_020 + (annual - 45_000) * 0.30
        elif annual <= 190_000:
            tax = 31_020 + (annual - 135_000) * 0.37
        else:
            tax = 51_370 + (annual - 190_000) * 0.45
    else:
        # No tax-free threshold claimed — tax from the first dollar.
        if annual <= 45_000:
            tax = annual * 0.15
        elif annual <= 135_000:
            tax = 6_750 + (annual - 45_000) * 0.30
        elif annual <= 190_000:
            tax = 33_750 + (annual - 135_000) * 0.37
        else:
            tax = 54_100 + (annual - 190_000) * 0.45
    medicare = annual * 0.02
    help_rep = _help_repayment(annual) if help_debt else 0.0
    return round((tax + medicare + help_rep) / periods, 2)


def _suburb_from_address(address: str) -> str:
    """'12 Bay St, Manly NSW 2095' → 'Manly' (used for merchant locations)."""
    import re
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    if len(parts) < 2:
        return ""
    tail = re.sub(r"\b(NSW|VIC|QLD|SA|WA|TAS|ACT|NT)\b", "", parts[-1], flags=re.I)
    tail = re.sub(r"\b\d{4}\b", "", tail).strip(" ,")
    return tail


def _net_pay_per_period(spec: PersonaSpec) -> float:
    """Net pay for one period — the amount a real statement credits.

    Mirrors the payslip maths: gross (salary + overtime + allowances), minus
    pre-tax salary sacrifice and PAYG withholding. A statement that credits
    gross instead of net fails the first consistency check a lender runs.
    """
    overtime_amt = 0.0
    if spec.overtime_hours > 0:
        rate = spec.overtime_rate or round(spec.salary_per_period / 38, 2) * 1.5
        overtime_amt = round(spec.overtime_hours * rate, 2)
    allowance_total = sum(
        round(float(a.get("amount", 0)), 2)
        for a in spec.allowances if a.get("amount"))
    sacrifice = round(spec.employee_contribution, 2)
    gross = round(spec.salary_per_period + overtime_amt + allowance_total, 2)
    payg = _payg_withholding(round(gross - sacrifice, 2), spec.pay_frequency,
                             spec.tax_free_threshold, spec.help_debt)
    return round(gross - sacrifice - payg, 2)


def _make_transactions(spec: PersonaSpec, start: str, end: str) -> list[dict]:
    """Salary credits + plausible living-cost debits across the period.

    Each row carries the counterparty / reference / payment-method fields a
    real statement prints as Reference:/To:/From:/Card: sub-lines."""
    import random as _random
    rng = _random.Random(f"{spec.name}:{start}")
    freq_days = _FREQ_DAYS.get(spec.pay_frequency, 14)
    d0 = datetime.strptime(start, "%Y-%m-%d")
    d1 = datetime.strptime(end, "%Y-%m-%d")
    txns: list[dict] = []
    # Salary — direct credit of net pay from the employer
    net_pay = _net_pay_per_period(spec)
    pay = d0
    while pay <= d1:
        txns.append({"date": pay.strftime("%Y-%m-%d"), "name": "Salary",
                     "amount": net_pay, "type": "income",
                     "ref": "Salary", "counterparty": spec.employer,
                     "method": "transfer"})
        pay += timedelta(days=freq_days)
    # Recurring living costs — amounts jitter like real spending; rent is
    # fixed because real rent doesn't move.
    for label, cp, method, amt, freq, jitter in [
            ("Groceries", "Woolworths Supermarkets", "card", 120, 7, 0.45),
            ("Fuel", "Ampol Service Station", "card", 80, 14, 0.35),
            ("Utilities", "Origin Energy", "bpay", 160, 30, 0.50),
            ("Rent/Mortgage", "Real Estate Agent", "transfer", 900, 30, 0.0)]:
        day = d0 + timedelta(days=2)
        while day <= d1:
            amount = round(amt * (1.0 + rng.uniform(-jitter, jitter)), 2)
            txns.append({"date": day.strftime("%Y-%m-%d"), "name": label,
                         "amount": amount, "type": "expense",
                         "ref": str(rng.randint(10**11, 10**12 - 1)),
                         "counterparty": cp, "method": method})
            day += timedelta(days=freq)
    return sorted(txns, key=lambda t: t["date"])


def _tailored_statement_transactions(spec: PersonaSpec, start: str,
                                     end: str) -> list[dict]:
    """Statement transactions grounded in the persona's real postcode.

    Uses OpenStreetMap places near the persona's address so the generated
    bank statement shows real local merchants (cafes, supermarkets, etc.)
    instead of generic labels. Falls back to the generic set if the postcode
    can't be resolved or Overpass is unreachable.
    """
    postcode = _postcode_from_address(spec.address)
    if not postcode:
        spec.tailoring_degraded = True   # type: ignore[attr-defined]
        return _make_transactions(spec, start, end)
    try:
        lat, lon = spend_router.postcode_to_latlon(postcode)
        places   = spend_router.fetch_nearby_places_osm(lat, lon, 2000)
    except Exception:
        spec.tailoring_degraded = True   # type: ignore[attr-defined]
        return _make_transactions(spec, start, end)
    # Thin-OSM regions can return only a handful of places — not enough to
    # make a believable merchant mix. Fall back to the generic set instead.
    if len(places) < _MIN_TAILORED_PLACES:
        spec.tailoring_degraded = True   # type: ignore[attr-defined]
        return _make_transactions(spec, start, end)

    d0 = datetime.strptime(start, "%Y-%m-%d")
    d1 = datetime.strptime(end, "%Y-%m-%d")
    days = max((d1 - d0).days, 1)
    txns: list[dict] = []
    suburb = _suburb_from_address(spec.address)

    # Salary credits — net pay, matching the payslips
    freq_days = _FREQ_DAYS.get(spec.pay_frequency, 14)
    net_pay = _net_pay_per_period(spec)
    pay = d0
    while pay <= d1:
        txns.append({"date": pay.strftime("%Y-%m-%d"), "name": "Salary",
                     "amount": net_pay, "type": "income",
                     "ref": "Salary", "counterparty": spec.employer,
                     "method": "transfer"})
        pay += timedelta(days=freq_days)

    # Real local merchants from the persona's postcode — sampled so the
    # statement stays readable (one visit per merchant, spread over period)
    import random as _random
    rng = _random.Random(f"{spec.name}:{postcode}")
    picks = rng.sample(places, min(14, len(places)))
    # Real shoppers cluster errands on a handful of days rather than spreading
    # one purchase across every calendar day — keeps the feed believable.
    shopping_days = sorted(rng.sample(range(days + 1), min(7, days + 1)))
    for i, place in enumerate(picks):
        cat = spend_router.primary_category(place["types"])
        lo, hi = spend_router.AMOUNT_RANGES.get(cat, (5, 50))
        day = d0 + timedelta(days=rng.choice(shopping_days))
        cp = f"{place['name']}, {suburb}, AUS" if suburb else place["name"]
        txns.append({"date": day.strftime("%Y-%m-%d"), "name": place["name"],
                     "amount": round(rng.uniform(lo, hi), 2), "type": "expense",
                     "ref": str(rng.randint(10**11, 10**12 - 1)),
                     "counterparty": cp, "method": "card"})

    # Keep a couple of recurring bills for realism (rent/utilities)
    for label, cp, method, amt, freq, jitter in [
            ("Rent/Mortgage", "Real Estate Agent", "transfer", 900, 30, 0.0),
            ("Utilities", "Origin Energy", "bpay", 160, 30, 0.50)]:
        day = d0 + timedelta(days=2)
        while day <= d1:
            amount = round(amt * (1.0 + rng.uniform(-jitter, jitter)), 2)
            txns.append({"date": day.strftime("%Y-%m-%d"), "name": label,
                         "amount": amount, "type": "expense",
                         "ref": str(rng.randint(10**11, 10**12 - 1)),
                         "counterparty": cp, "method": method})
            day += timedelta(days=freq)
    return sorted(txns, key=lambda t: t["date"])


def _make_card_transactions(spec: PersonaSpec, start: str, end: str) -> list[dict]:
    """Credit-card feed: merchant/bill purchases (no salary credits) plus one
    monthly payment received."""
    import random as _random
    base = _tailored_statement_transactions(spec, start, end)
    txns = [t for t in base
            if t.get("type") != "income" and t.get("method") != "transfer"]
    purchases = round(sum(float(t["amount"]) for t in txns), 2)
    rng = _random.Random(f"{spec.name}:{start}")
    payment = round(purchases * rng.uniform(0.75, 0.95), 2)
    if payment > 0:
        pay_date = (datetime.strptime(end, "%Y-%m-%d")
                    - timedelta(days=rng.randint(1, 2)))
        txns.append({"date": pay_date.strftime("%Y-%m-%d"),
                     "name": "Payment received", "amount": payment,
                     "type": "income", "ref": "Direct Debit",
                     "counterparty": "Direct Debit", "method": "transfer"})
    return sorted(txns, key=lambda t: t["date"])


def _make_contributions(spec: PersonaSpec, start: str, end: str) -> list[dict]:
    """M-12: SG employer contributions per pay cycle, plus any salary-sacrifice
    (employee contribution) rows. Rows carry employer/employee amounts so the
    statement can show the split."""
    freq_days = _FREQ_DAYS.get(spec.pay_frequency, 14)
    d0 = datetime.strptime(start, "%Y-%m-%d")
    d1 = datetime.strptime(end, "%Y-%m-%d")
    contribs: list[dict] = []
    pay = d0
    while pay <= d1:
        sg = round(spec.salary_per_period * 0.12, 2)
        contribs.append({"date": pay.strftime("%Y-%m-%d"),
                         "employer": spec.employer,
                         "amount": sg,
                         "employer_amount": sg,
                         "employee_amount": 0.0,
                         "type": "sg"})
        if spec.employee_contribution > 0:
            ss = round(spec.employee_contribution, 2)
            contribs.append({"date": pay.strftime("%Y-%m-%d"),
                             "employer": spec.name,
                             "amount": ss,
                             "employer_amount": 0.0,
                             "employee_amount": ss,
                             "type": "salary_sacrifice"})
        pay += timedelta(days=freq_days)
    return contribs


# ── Bundle builder ────────────────────────────────────────────────────────────
@dataclass
class PipelineResult:
    payslips:   list[bytes] = field(default_factory=list)
    statements: list[bytes] = field(default_factory=list)   # M-11: one per month
    super_stmt: bytes = b""
    credit_report: bytes = b""
    manifest:   dict = field(default_factory=dict)

    def file_map(self) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for i, p in enumerate(self.payslips, 1):
            out[f"payslip_{i:02d}.pdf"] = p
        for i, s in enumerate(self.statements, 1):
            out[f"bank_statement_{i:02d}.pdf"] = s
        if self.super_stmt:
            out["super_statement.pdf"] = self.super_stmt
        if self.credit_report:
            out["credit_report.pdf"] = self.credit_report
        return out

    def as_zip(self, include_apk: bool = True) -> bytes:
        buf = io.BytesIO()
        extras: dict[str, bytes] = {}
        persona_json = self.manifest.get("myvicroads_persona")
        if persona_json is not None:
            extras["myvicroads_persona.json"] = json.dumps(
                persona_json, indent=2, default=str).encode()
        if include_apk:
            apk = _vicroads_apk_bytes()
            if apk:
                extras[os.path.basename(_vicroads_apk_path())] = apk
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            manifest = dict(self.manifest)
            manifest["files"] = [
                {"name": name, "bytes": len(data)}
                for name, data in sorted({**self.file_map(), **extras}.items())]
            z.writestr("manifest.json",
                       json.dumps(manifest, indent=2, default=str))
            for name, data in {**self.file_map(), **extras}.items():
                z.writestr(name, data)
        buf.seek(0)
        return buf.read()


# Verified public head-office addresses for ABNs used in persona bundles
# (company websites / official directories, fetched 2026-12).
_KNOWN_EMPLOYER_ADDRESSES: dict[str, str] = {
    "98007678622": "183 Fitzgerald Road, Laverton North VIC 3026",   # Booth Transport
    "97090535505": "Level 2, 111 Coventry Street, Southbank VIC 3006",  # Cox Automotive
    "51105823238": "Level 6, 89 York Street, Sydney NSW 2000",       # Quorum Systems
    "21068864979": "Unit 3, 39 Susan Street, Eltham VIC 3095",       # Pumpworks Victoria
    "12004044937": "395 Bourke Street, Melbourne VIC 3000",          # NAB
}

_EMPLOYER_ADDR_CACHE: dict[str, str] = {}


def _geocode_employer(employer: str) -> str:
    """Optional OpenStreetMap Nominatim lookup (DOC_TOOLS_GEOCODE=1)."""
    if os.environ.get("DOC_TOOLS_GEOCODE") != "1" or not employer:
        return ""
    try:
        import urllib.parse
        import urllib.request
        q = urllib.parse.urlencode({"q": f"{employer}, Australia",
                                    "format": "json", "limit": 1})
        req = urllib.request.Request(
            f"https://nominatim.openstreetmap.org/search?{q}",
            headers={"User-Agent": "doc_tools/1.0 (statement generator)"})
        data = json.loads(urllib.request.urlopen(req, timeout=4).read())
        if data and data[0].get("display_name"):
            parts = [p.strip() for p in data[0]["display_name"].split(",")]
            return ", ".join(parts[:3])
    except Exception:
        pass
    return ""


def _employer_address(abn: str, employer: str = "") -> str:
    """Employer business address: a known ABN uses its verified street address;
    optional Nominatim geocode when enabled; otherwise ABN Lookup supplies the
    state + postcode locality only. Cached per ABN; returns "" on failure."""
    digits = re.sub(r"\D", "", abn or "")
    if len(digits) != 11:
        return ""
    if digits in _EMPLOYER_ADDR_CACHE:
        return _EMPLOYER_ADDR_CACHE[digits]
    known = _KNOWN_EMPLOYER_ADDRESSES.get(digits)
    if known:
        _EMPLOYER_ADDR_CACHE[digits] = known
        return known
    geo = _geocode_employer(employer)
    if geo:
        _EMPLOYER_ADDR_CACHE[digits] = geo
        return geo
    addr = ""
    try:
        import urllib.request
        url = f"https://abr.business.gov.au/ABN/View?abn={digits}"
        req = urllib.request.Request(url, headers={"User-Agent": "doc_tools/1.0"})
        html_text = urllib.request.urlopen(req, timeout=6).read().decode(
            "utf-8", errors="replace")
        m = re.search(r'itemprop="addressLocality">([^<]+)</span>', html_text)
        if m:
            addr = m.group(1).strip()
            if re.match(r"^[A-Z]{2,3}\s+\d{4}$", addr):
                addr = f"{addr[:3].strip()} {addr[3:].strip()}"
    except Exception:
        addr = ""
    _EMPLOYER_ADDR_CACHE[digits] = addr
    return addr


def _vicroads_apk_path() -> str:
    env = os.environ.get("DOC_TOOLS_APK")
    if env:
        return env
    # backend/ -> app/ -> project root/assets/
    return os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "..", "assets", "myVicRoads-1.0-merged-signed.apk"))


_APK_CACHE: dict[str, bytes] = {}


def _vicroads_apk_bytes() -> bytes | None:
    """The merged myVicRoads APK shipped in every bundle, or None if absent."""
    path = _vicroads_apk_path()
    if path in _APK_CACHE:
        return _APK_CACHE[path]
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    _APK_CACHE[path] = data
    return data


_ADDR_RE = re.compile(
    r"^(?P<line>.*?),\s*(?P<suburb>[^,]+?)\s+(?P<state>NSW|VIC|QLD|SA|WA|TAS|ACT|NT)"
    r"\s+(?P<postcode>\d{4})\s*$")


def _vicroads_persona(spec: PersonaSpec) -> dict:
    """Editable myVicRoads app fields pre-filled from the persona (guide §2)."""
    name = " ".join((spec.name or "").split())
    parts = name.split(" ")
    given = parts[0] if len(parts) > 1 else ""
    family = " ".join(parts[1:]) if len(parts) > 1 else name
    m = _ADDR_RE.match(spec.address or "")
    return {
        "fullName": name,
        "givenName": given,
        "familyName": family,
        "birthDate": spec.dob,
        "licenceNumber": (spec.id_number
                          if spec.id_type == "licence" else ""),
        "addressLine": spec.address,
        "suburb": m.group("suburb") if m else "",
        "state": m.group("state") if m else "",
        "postcode": m.group("postcode") if m else "",
        "postalCode": m.group("postcode") if m else "",
        "emailAddress": "",
        "phoneNumber": "",
    }


def _render_payslips(spec: PersonaSpec, wm: bool) -> list[bytes]:
    return [generate_payslip_bytes(data, template="standard",
                                   theme_name="navy", watermark=wm,
                                   watermark_text=spec.watermark_text)
            for data in _make_payslips(spec)]


def _render_statements(spec: PersonaSpec, end: str, wm: bool) -> list[bytes]:
    # N consecutive monthly statements ending today. Each month's closing
    # balance becomes the next month's opening — one continuous history.
    n_months = max(1, spec.statements)
    end_d = datetime.strptime(end, "%Y-%m-%d")
    balance = spec.opening_balance
    out: list[bytes] = []
    for m in range(n_months):
        m_end = end_d - timedelta(days=30 * (n_months - 1 - m))
        m_start = m_end - timedelta(days=30)
        if spec.account_type == "credit_card":
            txns = _make_card_transactions(spec,
                                           m_start.strftime("%Y-%m-%d"),
                                           m_end.strftime("%Y-%m-%d"))
        else:
            txns = _tailored_statement_transactions(spec,
                                                    m_start.strftime("%Y-%m-%d"),
                                                    m_end.strftime("%Y-%m-%d"))
        closing = round(balance + sum(float(t["amount"]) for t in txns
                                      if t.get("type") == "income")
                        - sum(float(t["amount"]) for t in txns
                              if t.get("type") != "income"), 2)
        kwargs = dict(
            transactions=txns, bank_key=spec.layout_bank or spec.bank_key,
            account_name=spec.name, bsb=spec.bsb,
            account_number=spec.account_number, opening_balance=balance,
            period_start=m_start.strftime("%Y-%m-%d"),
            period_end=m_end.strftime("%Y-%m-%d"),
            statement_date=m_end.strftime("%Y-%m-%d"),
            account_address=spec.address, watermark=wm,
            watermark_text=spec.watermark_text,
            doc_title=f"{spec.name} — Account Statement "
                      f"({m_start.strftime('%B %Y')})")
        if spec.account_type == "credit_card":
            out.append(generate_credit_card_statement_pdf(**kwargs))
        else:
            out.append(generate_statement_pdf(**kwargs))
        balance = closing
    return out


def _render_super(spec: PersonaSpec, start: str, end: str, wm: bool) -> bytes:
    return generate_super_pdf(
        member_name=spec.name, fund_key=spec.fund_key,
        member_number=spec.member_number, member_address=spec.address,
        opening_balance=spec.super_opening,
        period_start=start, period_end=end,
        contributions=_make_contributions(spec, start, end),
        watermark=wm,
        watermark_text=spec.watermark_text,
        doc_title=f"{spec.name} — Superannuation Statement")


_CREDIT_BANKS = ["National Australia Bank", "Commonwealth Bank", "Westpac", "ANZ"]


def _credit_enquiries(rng, start_d) -> list[dict]:
    lenders = _CREDIT_BANKS + ["Latitude Financial Services",
                               "Telstra Corporation", "Optus", "Afterpay"]
    first_lender = rng.choice(_CREDIT_BANKS + ["Latitude Financial Services"])
    rest_lenders = [l for l in lenders if l != first_lender]
    enquiry_lenders = [first_lender] + rng.sample(rest_lenders, 2)
    options = [
        ("Credit card application", (3_000, 5_000, 8_000, 10_000, 15_000)),
        ("Personal loan application", (5_000, 10_000, 15_000, 20_000)),
        ("Home loan application", (350_000, 450_000, 550_000)),
        ("Overdraft application", (1_000, 2_000, 5_000)),
    ]
    out = []
    for i, lender in enumerate(enquiry_lenders):
        if lender in _CREDIT_BANKS or lender == "Latitude Financial Services":
            typ, amounts = rng.choice(options)
            amt = rng.choice(amounts)
        else:
            typ, amt = "Service enquiry", 0
        out.append({
            "date": (start_d - timedelta(days=(12, 74, 141)[i])).strftime("%Y-%m-%d"),
            "lender": lender, "amount": amt, "type": typ,
        })
    return out


def _credit_accounts(rng, start_d) -> list[dict]:
    card_lender, loan_lender = rng.sample(
        _CREDIT_BANKS + ["Latitude Financial Services"], 2)
    card_limit = rng.choice((3_000, 5_000, 8_000, 10_000, 15_000))
    loan_limit = rng.choice((10_000, 15_000, 20_000, 25_000, 30_000))
    return [
        {"type": "Credit Card", "lender": card_lender, "limit": card_limit,
         "balance": round(card_limit * rng.choice((0.12, 0.2, 0.35, 0.5)), 2),
         "status": "Current",
         "opened": (start_d - timedelta(
             days=rng.choice((190, 240, 430, 600, 900, 1400)))).strftime("%Y-%m-%d")},
        {"type": "Personal Loan", "lender": loan_lender, "limit": loan_limit,
         "balance": round(loan_limit * rng.choice((0.15, 0.25, 0.4, 0.55, 0.7)), 2),
         "status": "Current",
         "opened": (start_d - timedelta(
             days=rng.choice((90, 190, 320, 520, 800)))).strftime("%Y-%m-%d")},
    ]


def _credit_repayments(rng, start_d, accounts: list[dict]) -> list[dict]:
    card_lender = accounts[0]["lender"]
    loan_lender = accounts[1]["lender"]
    repay_pools = {
        card_lender: (80, 120, 150, 200, 250, 320),
        loan_lender: (320, 380, 450, 520, 600),
    }
    out = []
    for k in range(1, 7):
        lender = rng.choice((card_lender, loan_lender))
        out.append({
            "date": (start_d - timedelta(days=30 * k)).strftime("%Y-%m-%d"),
            "lender": lender, "amount": rng.choice(repay_pools[lender]),
            "status": "Paid on time",
        })
    return out


def _render_credit(spec: PersonaSpec, start: str, wm: bool) -> bytes:
    import random as _random
    rng = _random.Random(f"{spec.name}:{spec.dob}")
    start_d = datetime.strptime(start, "%Y-%m-%d")
    accounts = _credit_accounts(rng, start_d)
    return generate_credit_report_pdf(
        subject_name=spec.name, bureau_key=spec.bureau_key,
        score=spec.credit_score, date_of_birth=spec.dob,
        address=spec.address,
        source_id="%s %s" % (spec.id_type.capitalize(), spec.id_number),
        enquiries=_credit_enquiries(rng, start_d),
        accounts=accounts,
        repayments=_credit_repayments(rng, start_d, accounts),
        watermark=wm,
        watermark_text=spec.watermark_text,
        doc_title=f"{spec.name} — Credit Report")


def run_pipeline(spec: PersonaSpec) -> PipelineResult:
    from concurrent.futures import ThreadPoolExecutor
    from dataclasses import asdict

    errs = spec.validate()
    if errs:
        raise ValueError("Persona validation failed: " + "; ".join(errs))

    start, end = _derive_dates(spec)
    res = PipelineResult()
    wm = spec.sample_watermark

    # Independent document families render concurrently (network-bound OSM
    # lookups in the statement batch overlap the CPU-bound payslip renders).
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_pay = pool.submit(_render_payslips, spec, wm)
        f_stmt = pool.submit(_render_statements, spec, end, wm)
        f_super = pool.submit(_render_super, spec, start, end, wm)
        f_credit = pool.submit(_render_credit, spec, start, wm)
        res.payslips = f_pay.result()
        res.statements = f_stmt.result()
        res.super_stmt = f_super.result()
        res.credit_report = f_credit.result()

    degraded = bool(getattr(spec, "tailoring_degraded", False))
    res.manifest = {
        "generator": "doc_tools",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "persona": asdict(spec),
        "myvicroads_persona": _vicroads_persona(spec),
        "sample_watermark": wm,
        "watermark_text": spec.watermark_text,
        "tailoring_degraded": degraded,
        "notes": ([
            "Merchant tailoring unavailable; generic transaction set used."
        ] if degraded else []),
        "disclaimer": ("Synthetic documents generated for testing. Not issued "
                       "by the named employers, banks, funds or bureaus."),
    }
    return res