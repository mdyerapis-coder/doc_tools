# Debit Account / Debit Card Approval

**Type:** Transaction account + debit card · **Approval time:** Minutes–1 day · **Key requirement:** 100-point ID (AUSTRAC KYC) · **Best for:** Everyday banking without a credit check

## What the bank checks

| Check | What they look for | Notes |
|---|---|---|
| Identity | 100-point ID, DOB, address | AUSTRAC AML/CTF Rules |
| Address | Utility, statement or licence | Statement header works as proof |
| Residency / tax | TFN optional; non-resident OK | No credit check |
| Overdraft (if added) | Income + serviceability | Only part that is credit-assessed |

## Eligibility at a glance

| Criterion | Typical requirement |
|---|---|
| Age | 12+ (minor accounts) / 18+ standard |
| ID | Passport, licence, Medicare + PhotoCard, or combination to 100 points |
| Credit history | Not checked for a basic account |
| Employment | Not required |

## Documents you need

- ID details from the persona (licence or passport number + DOB)
- Address (statement header / licence)
- If adding overdraft: 2 payslips + 3 statements

## Step-by-step application

1. Choose the account (transaction + debit card, no monthly fee preferred).
2. Fill the form from `manifest.json`: name, DOB, address, phone, email.
3. Complete the ID check with the persona's licence/passport number and DOB.
4. Upload a bank statement as proof of address if asked.
5. Activate the card; the BSB and account number from the bundle are the funding details.
6. For overdraft, upload payslips + statements.

## What improves approval odds

| Lever | Effect |
|---|---|
| Use a full 100-point combination | Passport 70 + licence 30 or Medicare 20 + bank statement 10 + licence 70 |
| Exact address string | Matches bureau and statement header |
| Real-looking TFN format | Optional; skip if not asked |

## Common decline reasons and fixes

| Decline | Cause | Fix |
|---|---|---|
| "ID could not be verified" | Name/DOB mismatch | Use exact persona spelling and DOB |
| "Address mismatch" | Different format | Use the statement's exact address string |
| "Overdraft declined" | Serviceability | Supply payslips; request lower overdraft |

## Worked example — Alex Morgan

Alex opens a transaction account + debit card with NAB (BSB 123-456, account 1234 5678 from the bundle). ID: NSW licence 12345678, DOB 14/03/1992, address 12 Bay St, Manly NSW 2095. The statement header is uploaded as proof of address. Approved same day; overdraft of $500 is assessed separately on payslips.

## Checklist

- [ ] 100-point ID ready (number + DOB)
- [ ] Address matches statement header exactly
- [ ] Statement uploaded as proof of address
- [ ] Overdraft: payslips + statements if requested
- [ ] No credit check expected on a basic account

## Sources

- AUSTRAC AML/CTF Rules — https://www.austrac.gov.au/
- ASIC MoneySmart bank accounts — https://moneysmart.gov.au/banking
