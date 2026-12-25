# BNPL Approval (Account & Limit)

**Type:** Buy Now Pay Later account · **Approval time:** Minutes · **Key requirement:** Affordability check (NCCP since June 2025) · **Best for:** Splitting purchases, building a payment history

## What the provider checks

| Check | What they look for |
|---|---|
| Identity | 100-point ID, DOB, mobile — usually a DVS **numbers-only** match (licence/passport/Medicare number + name + DOB); providers with a biometric gate ask for an ID scan + selfie |
| Affordability | Income vs expenses vs other BNPL/credit commitments |
| Bank history | 90 days statements if bank feed fails (Zip/humm/Cash Train) |
| Credit file | Since 10 June 2025 BNPL is under the NCCP — credit check & reporting |
| Existing BNPL | Open plans and limits across providers |
| Payment history | On-time repayments raise limits |

## Eligibility at a glance

| Criterion | Typical requirement |
|---|---|
| Age | 18+ |
| Income | $20,000+ (varies) |
| ID | 100 points; some require photo ID (myVicRoads app) |
| Bank | Transaction account (debit) with 90 days history |
| Credit | No unpaid defaults |

## Documents you need

- 3 monthly statements (`statements: 3`) — must show **income and expenses** over 90 days
- Payslip or income proof
- ID from persona
- Debit card details for repayments

## Step-by-step application

1. Choose the provider (Afterpay, Zip, humm, Klarna, PayPal Pay in 4).
2. Fill sign-up from `manifest.json`: name, DOB, address, mobile.
3. Complete ID — type the document number (licence/passport/Medicare) for a DVS match; if the flow demands a photo/selfie, that provider is photo-gated ([No-ID methods guide](/guide-no-id.html)).
4. If a bank feed is required and fails, upload the 3 statements (90 days, income + expenses).
5. Set the spending limit; first purchase confirms the limit.
6. Pay on time — limits grow with repayment history.

## What improves approval odds

| Lever | Effect |
|---|---|
| 90-day statements with salary + expenses | Satisfies manual affordability check |
| Low existing BNPL plans | Fewer commitments |
| Consistent address/phone | ID and bureau match |
| Smaller first purchase | Builds history before a limit increase |

## Common decline reasons and fixes

| Decline | Cause | Fix |
|---|---|---|
| "Could not verify bank" | Bank not in feed list | Upload 3 PDF statements (Zip manual fallback) |
| "Affordability" | Expenses high vs income | Reduce expenses / use another provider |
| "ID mismatch" | Name/DOB/address differ | Use exact persona details |
| "Too many BNPL accounts" | Open plans | Close one, wait |
| "Default" | Credit file default | Use provider that checks less or wait |

## Worked example — Alex Morgan

Alex signs up with Zip: salary $1,826.90/week (net $1,430), rent $520, HEM ~$600 → surplus ~$310/week. Bank feed unavailable → uploads 3 statements (90 days) showing salary credits and merchant debits. Approved for a $1,000 limit. Zip Pay's first payment is due per the chosen repayment schedule (nothing upfront).

## Checklist

- [ ] 3 statements covering 90 days (income AND expenses)
- [ ] Salary credits match payslip net pay
- [ ] 100-point ID (photo ID if provider requires it)
- [ ] Declared expenses realistic
- [ ] No open plans with the same provider
- [ ] Payment method ready

## Glossary

| Term | Meaning |
|---|---|
| Serviceability | The lender's test that income covers the new repayment plus existing debts and living costs. |
| Assessment rate | The interest rate used to test a loan — actual rate plus a buffer (APRA 3.0% for home loans). |
| HEM | Household Expenditure Measure — a benchmark for living costs used by lenders. |
| LVR | Loan-to-value ratio — loan amount divided by the property or vehicle value. |
| LMI | Lenders Mortgage Insurance — charged when the home-loan LVR is above 80%. |
| Genuine savings | Deposit funds held for 3–6 months, not gifted or borrowed. |
| Hard enquiry | A credit check that appears on the bureau file for up to 5 years. |
| Alt-doc / low-doc | Verification using accountant letters/BAS instead of payslips. |
| Non-conforming | A lender that accepts past credit problems at a higher rate. |
| SACC | Small Amount Credit Contract — payday loan up to $2,000. |
| Protected earnings | The minimum income a payday lender must leave after repayments. |
| PPSR | Personal Property Securities Register — where vehicle/asset finance is recorded. |
| NCCP | National Consumer Credit Protection Act — the responsible-lending framework lenders must follow. |


## Related guides

- [Cashout Guides](/guide-cashouts.html) — turning cards, BNPL and loans into cash
- [Loan & Card Approval Guides](/guide-loans.html) — getting approved for cards and loans
- [Per-Provider Application Guide](/guide-applications.html) — what each provider wants

## Sources

- ASIC MoneySmart BNPL — https://moneysmart.gov.au/loans
- Zip — https://zip.co/au/buy-now-pay-later
- Afterpay — https://www.afterpay.com/en-AU/payments-and-benefits
- Klarna AU — https://www.klarna.com/au/

Related: [No-ID Methods Guide](/guide-no-id.html) · [Personal Loan Approval Guide](/guide-loans.html) · [Cashout Guides](/guide-cashouts.html) · [Fraud & Carding Guide](/guide.html)
