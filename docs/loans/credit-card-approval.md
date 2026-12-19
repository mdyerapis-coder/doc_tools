# Credit Card Approval

**Type:** Unsecured revolving credit · **Approval time:** Minutes–2 days · **Key requirement:** Serviceable limit at the assessment rate · **Best for:** Everyday spending, points, 0% purchase offers

## What the lender checks

| Check | What they look for | Where it comes from |
|---|---|---|
| Identity | 100 points ID, DOB matches bureau | Licence/passport, Medicare |
| Income | Gross salary, payslips within 30 days | Payslips, bank statements |
| Existing debts | Card limits, loans, BNPL, HECS | Credit report |
| Serviceability | Income minus expenses minus debt repayments at the assessment rate | HEM, credit report, form |
| Credit history | No defaults in 12–24 months, low enquiries | Equifax/Experian |
| Employment | Stable, 3–6 months minimum | Payslip employer + ABN |

## Eligibility at a glance

| Criterion | Typical requirement |
|---|---|
| Age | 18+ |
| Residency | Australian resident or visa with income |
| Income | $25,000–$35,000 minimum (premium cards higher) |
| Credit score | 600+ (Good 661–734) for mainstream; 500+ for second-tier |
| Existing defaults | None in last 12 months preferred |
| Employment | Casual OK with 3 months history |

## Documents you need

- 2 recent payslips (dated within 30 days)
- 3 months bank statements showing salary credits
- Credit report (the bundle's report matches the declared score)
- ID details from the persona: licence or passport number, DOB, address

## Step-by-step application

1. Choose the card and the limit — apply for the minimum limit you need; the full limit is assessed.
2. Read `manifest.json`; fill the form from it: name, DOB, address, employer, ABN, gross income, rent, living expenses.
3. Upload 2 payslips and 3 statements as PDFs.
4. Declare existing debts accurately (they are on the credit report).
5. Submit; if the bank requests proof of income after assessment (NAB-style), upload the same payslips.
6. Accept the offer and note the limit and assessment rate; the hard enquiry stays 12 months.

## What improves approval odds

| Lever | Effect |
|---|---|
| Ask for a lower limit | Serviceability tested at the full limit — a lower limit passes easier |
| Clear small debts first | Lower commitments; card limits count even if unused |
| Keep payslips within 30 days | Recency rule |
| Wait 30+ days after a decline | Enquiries are visible; fewer is better |
| Declare rent and living costs honestly | HEM floors low declarations anyway |
| Match employer ABN to the payslip | ABN Lookup cross-check |

## Common decline reasons and fixes

| Decline | Cause | Fix |
|---|---|---|
| "Not enough income" | Serviceability fails at the limit | Lower the limit or clear a card/loan |
| "Too many enquiries" | Several recent applications | Wait 30–90 days |
| "Employment not verified" | Casual/short tenure | Supply 2 payslips + bank statements with salary credits |
| "Existing debts too high" | Card limits count in full | Reduce or close unused limits before applying |
| "ID mismatch" | Name/DOB differs from bureau | Use the exact persona spelling and DOB |
| "Default on file" | Unpaid default in 12 months | Wait or use a second-tier issuer |

## Worked example — Alex Morgan

Alex earns $1,826.90/week gross ($95,000/year), rents at $520/week, no other debts, score 720. Applying for a $4,000 limit:
- Net income after tax ≈ $1,430/week
- HEM + rent ≈ $1,100/week → surplus ≈ $330/week
- $4,000 limit assessed at ~22% p.a. minimum repayments ≈ $45/week → **serviceable**
- Result: approved at $4,000; $8,000 would still pass, $12,000 likely fails.

## Checklist

- [ ] Payslips dated within 30 days, employer ABN on them
- [ ] 3 months statements, salary credit = net pay
- [ ] Declared gross = payslip gross; declared rent = statement rent
- [ ] Name, DOB, address identical across all docs and form
- [ ] Existing card limits disclosed
- [ ] Limit requested is the minimum needed
- [ ] `sample_watermark: false` in manifest

## Glossary

| Term | Meaning |
|---|---|
| Serviceability | The lender's test that income covers the new repayment plus existing debts and living costs. |
| Assessment rate | The interest rate used to test a loan — actual rate plus a buffer (APRA 3.0% for home loans). |
| HEM | Household Expenditure Measure — a benchmark for living costs used by lenders. |
| LVR | Loan-to-value ratio — loan amount divided by the property or vehicle value. |
| LMI | Lenders Mortgage Insurance — charged when the home-loan LVR is above 80%. |
| Genuine savings | Deposit funds held for 3–6 months, not gifted or borrowed. |
| Hard enquiry | A credit check that appears on the bureau file for 12 months. |
| Alt-doc / low-doc | Verification using accountant letters/BAS instead of payslips. |
| Non-conforming | A lender that accepts past credit problems at a higher rate. |
| SACC | Small Amount Credit Contract — payday loan up to $2,000. |
| Protected earnings | The minimum income a payday lender must leave after repayments. |
| PPSR | Personal Property Securities Register — where vehicle/asset finance is recorded. |
| Serviceability | A lender's calculation of how much you can borrow given income, expenses and existing debts. |
| HEM | Household Expenditure Measure — benchmark living costs lenders apply in serviceability checks. |
| LVR | Loan-to-value ratio — loan amount divided by the property or asset value. |
| NCCP | National Consumer Credit Protection Act — the responsible-lending framework lenders must follow. |


## Related guides

- [Cashout Guides](/guide-cashouts.html) — turning cards, BNPL and loans into cash
- [Loan & Card Approval Guides](/guide-loans.html) — getting approved for cards and loans
- [Per-Provider Application Guide](/guide-applications.html) — what each provider wants

## Sources

- ASIC MoneySmart credit cards — https://moneysmart.gov.au/credit-cards
- NAB post-application income verification — https://www.nab.com.au/personal/credit-cards/post-app-income-verification-page
- Virgin Money document upload — https://www.virginmoney.com.au/help-and-support/tools-and-calculators/credit-cards/upload-documents-online
- Equifax Australia — https://www.equifax.com.au/
