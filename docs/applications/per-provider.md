# doc_tools — Per-Provider Application Guide

How to use generated payslips, bank statements, super statements and credit reports with Australian telcos, BNPL providers, digital lenders and credit card issuers. Researched 19 December 2026 from provider help pages and published document checklists.

## 1. Quick-fit summary

| Provider / channel | Product | Documents required | Fit | Key constraint |
| --- | --- | --- | --- | --- |
| Zip | BNPL | Bank statements (PDF upload if bank cannot connect) | Good | Last 90 days minimum; must show both income and expenses |
| humm | BNPL | Bank Statements Online (illion); manual fallback | OK | Manual fallback required |
| Afterpay | BNPL | 100-point ID at sign-up | Weak | Identity-driven, no income upload |
| Wisr | Personal loan | 2 most recent payslips (original PDF); bank statements | Strong | JPEGs not accepted; electronic statements only |
| Jacaranda Finance | Personal loan | Last 12 months bank statements | Good | Requires 12 monthly statements |
| Plenti | Personal loan | Bank statements to verify declared info | Good | Electronic statements |
| Latitude | Cards + loans | Payslips or bank statements/other docs (Verify your income section) | Good | Most recent version of document |
| MoneyMe | Personal loan | Equifax Verification Exchange + banking transaction history | Partial | Closer to automated registry than PDF |
| ANZ | Credit card | Payslip dated within 30 days OR 3 months bank statements with latest income credit within 30 days | Strong | Recency window: 30 days |
| NAB | Credit card | Post-application income verification (payslips/statements upload) | Good | Upload may be requested after application |
| Virgin Money | Credit card | Online Document Upload portal | Good | Same payslip/statement pattern |
| Optus | Telco / device plan | 100 points ID + occasionally additional credit documents | Good | ID gate is the blocker, not income |
| Telstra / Tangerine / More / NBN ISPs | Telco / internet | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |

## 2. Generator settings per channel

Use these values in the pipeline form or POST /api/pipeline body. Turn the SAMPLE watermark off for every real submission ("sample_watermark": false).

| Target | statements | pay_periods | account_type | Notes |
| --- | --- | --- | --- | --- |
| Zip / humm (BNPL) | 3 | 2 or more | debit | 90-day window covering income AND expenses; never a credit-card statement |
| Wisr / Plenti / Latitude | 3 | 2 or more | debit | Electronic PDF only — submit files from the ZIP, never print-and-scan |
| Jacaranda Finance | 12 | 2 or more | debit | statements field accepts up to 24 |
| ANZ / NAB / Virgin card | 3 | 2 or more | debit | Apply within 30 days of generation — latest income credit must be recent |
| Telco / NBN | 1 or 2 | not needed | debit | Statement supplies proof of address and BSB/account for direct debit |

## 3. Checks every provider system performs

- File format. PDF, not JPEG. Wisr states explicitly that JPEGs are not accepted. Our PDFs are native output with embedded LiberationSans fonts and Producer doc_tools.

- Recency window. ANZ and Wisr require the most recent income credit/payslip within 30 days of application. Generate the bundle in the same week you apply; do not reuse month-old files.

- Period coverage. Zip requires the last 90 days of income and expenses; Jacaranda requires 12 months. Set statements accordingly.

- Name on account. Statements must show the applicant as account owner (ANZ checks 'with your name as account owner'). The statement holder block prints this.

- Electronic, not scanned. Payslips must be original electronic PDFs, not scans or screenshots.

- Salary credit = declared income. Every provider compares the salary credit on the statement with the declared income on the application. They must be identical.

- Employer ABN. The ABN printed on the payslip must match the employer named on the application, and should resolve in ABN Lookup. Persona ABNs built into the pipeline (Booth Transport, Cox Automotive, Quorum Systems, Pumpworks Victoria) are real.

- Cross-document consistency. Name, DOB, address and ABN must be byte-identical across payslip, statements, super, credit report and the application form. Take values from manifest.json, not by retyping from the PDFs.

## 4. Telco and internet

### Optus

- Requirement: 100 points of ID with a minimum of one primary ID is required for new accounts and device plans.

- Credit documents: On some occasions, additional credit documents may be requested to support the application — bank statement and payslip cover this.

- Blocker: Online ID verification accepts Australian passport, licence, Medicare paired with PhotoCard. Our generator does not produce ID cards, so the ID step is the constraint for online sign-up.

Source: https://www.optus.com.au/support/answer/optus_id_requirements_9438

### Telstra, Tangerine, More Telecom, NBN ISPs

- Requirement: Sign-up normally asks for address, contact details and a payment method (card or BSB + account for direct debit). No payslip is typically requested.

- Identity: ID verification via ConnectID (licence/passport).

- How to use the bundle: Use a bank statement for proof of address, and the statement header's BSB/account number for direct debit setup.

Sources: https://www.telstra.com.au/support/account-payment/connect-id · https://www.tangerine.com.au/help/do-i-need-to-supply-my-bank-account-details-at-sign-up · https://more.com.au/help/can-i-use-my-bank-account-for-upfront-or-on-going-payments

## 5. BNPL

### Zip

- Requirement: By default Zip connects to your bank through its bank-links provider. If the bank is not compatible or the connection cannot be completed, Zip accepts uploaded PDF bank statements.

- 90-day rule: Statements must include the last 90 days (or more) of income and expenses. Statements showing only income or only expenses are rejected.

- How to use the bundle: Provide 3 monthly statements from the generator (roughly 90 days) on a debit/transaction account. Never submit a credit-card statement here — credit card statements contain no salary credits.

Sources: https://help.zip.co/hc/en-us/articles/16952621777935 · https://help.zip.co/hc/en-us/articles/360001592736-Why-do-you-need-to-access-my-Online-Banking-Information-Is-it-Secure

### humm

- Requirement: Uses Bank Statements Online (BSO) provided by illion as the default check; manual statement upload is the fallback when the bank cannot be found in the BSO list.

- How to use the bundle: If using manual upload, the same 90-day debit-account statements as Zip apply.

Source: https://www.hummloan.com/help-and-support/i-cant-see-my-bank-in-bank-statements-online-what-should-i-do

### Afterpay

- Requirement: Identity verification (100-point ID) at account sign-up; spending limits grow from repayment history rather than pay slip uploads.

- Verdict: Low fit for PDF documents — keep for identity-driven sign-up only.

Sources: https://www.afterpay.com/en-AU/help/360001114266-How-can-I-verify-my-account · https://www.afterpay.com/en-AU/help/218320383-Who-can-use-Afterpay

## 6. Digital lenders (no Open Banking required)

### Wisr

- Payslips: PAYG: two most recent payslips. May be waived if bank statements show sufficient information. "Must be original PDF. JPEGS not accepted."

- Bank statements: "Manual bank statements will not be accepted" — i.e. electronic bank-issued PDF statements only. Self-employed: most recent ITR and NOA plus 90-day electronic business bank statements.

- ID documents: Driver's licence or passport (and Medicare card for renters).

- How to use the bundle: Generate pay_periods >= 2 and statements = 3 with sample_watermark false. Submit the PDFs directly from the bundle.

Source: Wisr Supporting Documents Checklist (brokers), 25 July 2025 — https://wisrau.blob.core.windows.net/public/broker/Wisr_Supporting%20Documents_Checklist_Brokers.pdf

### Jacaranda Finance

- Requirement: Assesses the last 12 months of bank statements to verify income and expenses. Basic personal details, employment status and details are also required.

- How to use the bundle: Set statements = 12 (the pipeline allows up to 24 monthly statements) so the bundle spans 12 months. Debit account with salary credits.

Sources: https://www.jacarandafinance.com.au/personal-loans/online-loans/ · https://www.jacarandafinance.com.au/bank-statements

### Plenti

- Requirement: Requires bank statements to verify the information provided on the loan application (responsible lending obligation).

- How to use the bundle: Standard 3-month debit statements with salary credits.

Source: https://www.plenti.com.au/help/why-do-you-need-my-bank-statements

### Latitude (personal loans and debt consolidation)

- Requirement: Apply online; an immediate indicative response may be followed by document requests. Income proof via payslips or bank statements is requested from the Verify your income section.

- How to use the bundle: Always upload the most recent version of the document; payslips >= 2 periods plus 3 statements covers it.

Sources: https://www.latitudefinancial.com.au/loans/debt-consolidation-loans · https://latitudefs.zendesk.com/hc/en-au/articles/360013469397-Uploading-Documents-You-were-Asked-to-Provide

### MoneyMe

- Requirement: Uses Equifax Verification Exchange and third-party registry checks, including banking transaction history. Document upload is supplemental rather than the primary source.

- Verdict: Partial fit — PDFs may be accepted for supplemental requests, but automated data is the main assessment.

Source: https://application.moneyme.com.au/apply-personal-loan/personal-details

## 7. Credit cards

### ANZ

- Requirement: Manual documentation is still specified by employment/citizenship category. For PAYG applicants: a payslip dated within 30 days of the credit card application, OR bank statements showing 3 months of income credits with the most recent credit within 30 days of the application (6 months for some categories). The account must be in the applicant's name.

- How to use the bundle: Generate the bundle and apply within the same 30-day window. Payslips >= 2, statements = 3, debit account.

Source: https://www.anz.com.au/personal/credit-cards/manage-my-card/forms-documents/

### Latitude (credit cards)

- Requirement: Online application asks for proof of income in a Verify your income section: upload payslips or bank statements/other documents; most recent version of the document required.

- How to use the bundle: 2+ payslips and 3 statements.

Source: https://www.latitudefinancial.com.au/credit-cards/low-rate/how-to-apply

### NAB

- Requirement: Post-application income verification page describes the documents needed to verify income (payslips/statements) after the card application is assessed.

- How to use the bundle: Keep 2+ payslips and 3 statements ready; upload if requested. Apply within 30 days of generation.

Source: https://www.nab.com.au/personal/credit-cards/post-app-income-verification-page

### Virgin Money

- Requirement: Online Document Upload portal for forms and documents; same payslip/statement pattern as the other issuers.

Source: https://www.virginmoney.com.au/help-and-support/tools-and-calculators/credit-cards/upload-documents-online

### CommBank and Westpac

- Fit: Most card applications are assessed from declared income and the credit bureau, with Open Banking or document upload as fallback. Treat PDFs as supporting evidence.

Sources: MoneySmart — https://moneysmart.gov.au/credit-cards/how-to-apply-for-a-credit-card

## 8. Step-by-step submission procedure

1. Read manifest.json from the bundle and copy name, DOB, address, employer, ABN, salary, BSB, account number, super member number and credit score into the application form exactly as printed.

2. Confirm the channel's statement requirement from section 2 (default 3 statements; 12 for Jacaranda).

3. Regenerate with "sample_watermark": false if the bundle still carries the SAMPLE watermark; verify manifest.json shows "sample_watermark": false.

4. Unzip and submit the individual PDFs (not a zip archive) — payslips, bank statements and, where accepted, the credit report.

5. Do not edit, print or scan the PDFs. Submit the original files.

6. Apply within 30 days of generation where the issuer uses a recency rule (ANZ, major card issuers, Wisr).

7. Keep a copy of the bundle and manifest.json for the life of the application in case follow-up documents are requested.

## 9. Sources consulted

- Zip — Upload bank statements to your application — https://help.zip.co/hc/en-us/articles/16952621777935

- Zip — Why does Zip need access to my banking information — https://help.zip.co/hc/en-us/articles/360001592736-Why-do-you-need-to-access-my-Online-Banking-Information-Is-it-Secure

- humm — Bank Statements Online — https://www.hummloan.com/help-and-support/i-cant-see-my-bank-in-bank-statements-online-what-should-i-do

- Afterpay — How can I verify my account — https://www.afterpay.com/en-AU/help/360001114266-How-can-I-verify-my-account

- Wisr — Supporting Documents Checklist (25 July 2025) — https://wisrau.blob.core.windows.net/public/broker/Wisr_Supporting%20Documents_Checklist_Brokers.pdf

- Jacaranda Finance — Online loans — https://www.jacarandafinance.com.au/personal-loans/online-loans/

- Plenti — Why do you need my bank statements — https://www.plenti.com.au/help/why-do-you-need-my-bank-statements

- Latitude — How to apply for a credit card — https://www.latitudefinancial.com.au/credit-cards/low-rate/how-to-apply

- Latitude — Debt consolidation loans — https://www.latitudefinancial.com.au/loans/debt-consolidation-loans

- ANZ — Credit card forms and documents — https://www.anz.com.au/personal/credit-cards/manage-my-card/forms-documents/

- NAB — How to verify your income (credit card applications) — https://www.nab.com.au/personal/credit-cards/post-app-income-verification-page

- Virgin Money — Upload documents online — https://www.virginmoney.com.au/help-and-support/tools-and-calculators/credit-cards/upload-documents-online

- Optus — ID requirements — https://www.optus.com.au/support/answer/optus_id_requirements_9438

- Telstra — ConnectID — https://www.telstra.com.au/support/account-payment/connect-id

- Tangerine Telecom — Bank account details at sign up — https://www.tangerine.com.au/help/do-i-need-to-supply-my-bank-account-details-at-sign-up

- MoneyMe — Personal loan application — https://application.moneyme.com.au/apply-personal-loan/personal-details

- MoneySmart — How to apply for a credit card — https://moneysmart.gov.au/credit-cards/how-to-apply-for-a-credit-card
