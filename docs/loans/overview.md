# Loan & Card Approval Guides

**What this is:** 12 in-depth guides on getting approved for Australian credit cards, debit accounts and loans — what each lender checks, the documents that satisfy it, and how to fix the usual decline reasons. Each guide is also a separate Word document below.

## 1. Quick-fit table

| Guide | Product | Approval time | Hardest hurdle | Document |
|---|---|---|---|---|
| [Credit card approval](loans/credit-card-approval.docx) | Credit card | Minutes–2 days | Serviceability at limit × buffer | One document |
| [Debit account approval](loans/debit-card-account-approval.docx) | Debit card / transaction account | Minutes–1 day | 100-point ID (AUSTRAC KYC) | One document |
| [Personal loan approval](loans/personal-loan-approval.docx) | Unsecured personal loan | 1–3 days | Income + existing commitments | One document |
| [Car loan approval](loans/car-loan-approval.docx) | Secured vehicle finance | 1–3 days | Vehicle age, LVR, insurance | One document |
| [Home loan approval](loans/home-loan-approval.docx) | Mortgage | 1–4 weeks | Serviceability buffer + genuine savings | One document |
| [Payday loan approval](loans/payday-loan-approval.docx) | Small amount credit contract | Same day | 90-day bank history + protected earnings | One document |
| [BNPL approval](loans/bnpl-approval.docx) | BNPL account / limit | Minutes | Affordability since June 2025 | One document |
| [Balance transfer & limit increase](loans/balance-transfer-approval.docx) | Card transfer / higher limit | Minutes–1 day | Reassessed serviceability | One document |
| [Business loan approval](loans/business-loan-approval.docx) | Unsecured business finance | 1–5 days | ABN age + revenue evidence | One document |
| [Overdraft / line of credit](loans/overdraft-approval.docx) | Overdraft facility | 1–3 days | Repayment capacity on the limit | One document |
| [Self-employed / low-doc](loans/self-employed-loan-approval.docx) | Alt-doc personal or home loan | 2–10 days | 2 years ABN + tax returns | One document |
| [Bad credit / non-conforming](loans/bad-credit-loan-approval.docx) | Near-prime loan | 1–5 days | Explaining defaults and judgements | One document |

## 2. Choosing the right guide

| You want… | Start with | Why |
|---|---|---|
| A card for everyday spending | Credit card approval | Limit is assessed on income and debts |
| A card that just works | Debit account approval | No credit check on a basic transaction account |
| Cash for a specific purchase | Personal loan approval | Purpose + fixed term is easiest to approve |
| Money for a car | Car loan approval | Secured loan is cheaper but vehicle rules apply |
| A house | Home loan approval | Biggest deposit + serviceability bar |
| Fast small money | Payday loan approval | Same day, but strict 90-day history check |
| To split a purchase | BNPL approval | Instant, affordability check |
| To move debt or raise a limit | Balance transfer & limit increase | Serviceability is reassessed |
| Money for the business | Business loan approval | ABN age and revenue evidence |
| A buffer on your account | Overdraft / line of credit | Assessed as a revolving facility |
| No payslips | Self-employed / low-doc | Alt-doc verification |
| Past credit problems | Bad credit / non-conforming | Specialist lenders price the risk |

## 3. Rules that apply to every Australian application

1. **Name and address must match across every document and the form.** Lenders match the application against payslips, bank statements and the credit bureau by name, DOB and address.
2. **Salary credit on the bank statement equals net pay on the payslip.** This is the single most-checked number.
3. **Statements must cover the pay dates.** 3 months (90 days) is the standard ask; 6–12 months for home, business and self-employed.
4. **Recency matters.** Most lenders want a payslip dated within 30 days and a statement credit within 30 days.
5. **Credit bureau consent.** Every credit application (not a debit account) lodges a hard enquiry with Equifax/Experian. Enquiries stay on the file up to **5 years**; repayment history **2 years**; defaults **5 years** (paid or not); serious credit infringements **7 years** (Equifax retention, Nov 2025).
6. **Serviceability uses buffers.** Credit cards are assessed on the full limit (typically at 3.0–3.8% + buffer), personal loans on the actual repayment, home loans at the assessment rate plus a 3.0% APRA buffer.
7. **Verify the bundle before submitting.** `manifest.json` carries the persona; `sample_watermark: false`; submit the original PDFs from the zip, never scans or screenshots.

## 4. How to use the doc_tools bundle

| Document | What it proves | Where lenders read it |
|---|---|---|
| Payslips | Income, employer, PAYG, net pay, YTD | Gross income, employment type, ABN |
| Bank statements | Salary credits, rent, expenses, savings pattern | Net pay, rent/mortgage, spending |
| Credit report | Score band, enquiries, accounts, repayments | Credit history, existing limits |
| Super statement | Employment history (weak evidence) | Occasionally requested for ID |

Generate the bundle with the matching persona settings:

```json
{
  "name": "Alex Morgan",
  "employer": "Booth Transport Pty Ltd",
  "employer_abn": "98 007 678 622",
  "salary_per_period": 1826.90,
  "pay_frequency": "weekly",
  "pay_periods": 4,
  "statements": 3,
  "bank_key": "nab",
  "credit_score": 720,
  "sample_watermark": false
}
```

## 5. Step-by-step: applying with a generated bundle

1. Read `manifest.json` — persona name, DOB, address, employer, ABN, bank, BSB/account, score.
2. Fill the application form from the manifest — never retype from the PDFs.
3. Pick the documents the guide asks for (most: 2 payslips + 3 statements).
4. Check the three consistency numbers: gross on payslip = declared income; net pay = statement salary credit; rent = statement rent line.
5. Upload the original PDFs from the zip.
6. Answer the ID check from the same persona (licence number, passport number, DOB).
7. Keep the bundle untouched for follow-up requests; apply within 30 days.

## 6. FAQ

**Do I need a payslip for a debit account?** No — a basic transaction account only needs 100-point ID. An overdraft or credit check on the account needs income.

**Why does my card application ask for the limit I want?** Lenders assess serviceability on the full limit at the assessment rate, not on what you plan to spend.

**Will multiple applications hurt?** Yes — each is a hard enquiry. Space applications 30+ days apart; enquiries stay visible for up to 5 years.

**Can I apply with a credit report from the bundle?** Yes — the report matches the persona's score. Lenders also run their own bureau check, so the declared score must match what they see.

**What if I have no savings history?** Home loans want genuine savings (3–6 months); personal loans and cards don't. Show 3 months of statements with regular salary credits.

**How much can I borrow?** Rule of thumb: unsecured debt repayments ≤ 30–40% of net income; home loans are assessed on net income minus HEM minus other debts at the buffered rate.

## 7. Glossary

| Term | Meaning |
|---|---|
| Serviceability | Lender's test that you can repay the loan from income |
| Assessment rate | Rate used to test a loan (actual rate + buffer) |
| HEM | Household Expenditure Measure — benchmark living costs |
| LVR | Loan-to-value ratio — loan ÷ property value |
| LMI | Lenders Mortgage Insurance — charged above 80% LVR |
| Buffer | Margin added to the rate when testing (home loans 3.0% APRA) |
| Genuine savings | Money held 3+ months, not gifted/borrowed |
| Hard enquiry | Credit check that appears on the bureau file |
| Alt-doc / low-doc | Loan verified with accountant letters/BAS instead of payslips |
| Non-conforming | Lender that accepts past credit problems |
| SACC | Small Amount Credit Contract (payday loan) up to $2,000 |
| Protected earnings | Amount of income a payday lender must leave you |

## 8. Sources

- ASIC MoneySmart — https://moneysmart.gov.au/
- APRA serviceability buffer — https://www.apra.gov.au/
- NCCP Act 2009 — https://www.legislation.gov.au/C2009A00134
- Equifax Australia — https://www.equifax.com.au/
- Experian Australia — https://www.experian.com.au/
- AFCA — https://www.afca.org.au/

Related: [Cashout Guides](/guide-cashouts.html) · [Credit Check Guide](/guide-credit-check.html) · [Per-Provider Application Guide](/guide-applications.html) · [MyVicRoads Source-ID Reference](/guide-myvicroads.html)
