# doc_tools — Per-Provider Application Guide

How to use generated payslips, bank statements, super statements and credit reports with Australian telcos, BNPL providers, digital lenders and credit card issuers. Researched 19 December 2026 from provider help pages and published document checklists.

Each provider has its own document (Word `.docx`, linked below). This page is the overview: quick-fit summary, generator settings, common checks and the submission procedure.

## 1. Quick-fit summary

| Provider | Product | Documents required | Fit | Key constraint |
| --- | --- | --- | --- | --- |
| [Zip](providers/zip.docx) | BNPL | Bank statements (PDF upload if bank cannot connect) | Good | Last 90 days minimum; must show both income and expenses |
| [humm](providers/humm.docx) | BNPL | Bank Statements Online (illion); manual fallback | OK | Manual fallback required |
| [Afterpay](providers/afterpay.docx) | BNPL | 100-point ID at sign-up | Weak | Identity-driven, no income upload |
| [Wisr](providers/wisr.docx) | Personal loan | 2 most recent payslips (original PDF); bank statements | Strong | JPEGs not accepted; electronic statements only |
| [Jacaranda Finance](providers/jacaranda-finance.docx) | Personal loan | Last 12 months bank statements | Good | Requires 12 monthly statements |
| [Plenti](providers/plenti.docx) | Personal loan | Bank statements to verify declared info | Good | Electronic statements |
| [Latitude](providers/latitude.docx) | Cards + loans | Payslips or bank statements/other docs (Verify your income section) | Good | Most recent version of document |
| [MoneyMe](providers/moneyme.docx) | Personal loan | Equifax Verification Exchange + banking transaction history | Partial | Closer to automated registry than PDF |
| [Nimble](providers/nimble.docx) | Payday / cash loan | Online income, expenses and bank-feed data; payslips/ID may be requested | Good | Bank feed; 100% online |
| [Swoosh Finance](providers/swoosh-finance.docx) | Payday loan | Checklist: car reg, 2 photo IDs, selfie with ID, 2 payslips + bank statements | Strong | Application incomplete until every item received |
| [Cash Train](providers/cash-train.docx) | Cash / personal loan | Proof of income (90-day bank history, recent payslip or Centrelink statement) | Strong | 90-day bank history reviewed |
| [Cigno](providers/cigno.docx) | Payday loan | Bank statements in your name covering last 90 days | Good | 90-day bank statements |
| [MoneySpot](providers/moneyspot.docx) | Payday loan | Valid ID; bank statements retrieved securely; benefit statement if on benefits | Good | No paperwork — bank retrieved securely |
| [Fundo](providers/fundo.docx) | Payday / cash loan | Bank statements or recent transaction history via secure connection | Good | Bank transaction history is the assessment |
| [Wallet Wizard](providers/wallet-wizard.docx) | Smart loan | Personal details + internet banking details (bank statements collected electronically) | Good | Internet banking details required |
| [Credit24](providers/credit24.docx) | Personal loan | Mobile + email, ID, read-only 3 months bank statements via Illion | Good | PDF bank statements not accepted |
| [City Finance](providers/city-finance.docx) | Payday loan | Online form, proof of income, 90-day bank statements | Good | Applicant must be 21+ |
| [Cash Converters](providers/cash-converters.docx) | Payday / personal loan | Bank statements provided online; income $500+/wk | Good | Less than 50% of income from Centrelink |
| [ANZ](providers/anz.docx) | Credit card | Payslip dated within 30 days OR 3 months bank statements with latest income credit within 30 days | Strong | Recency window: 30 days |
| [NAB](providers/nab.docx) | Credit card | Post-application income verification (payslips/statements upload) | Good | Upload may be requested after application |
| [Virgin Money](providers/virgin-money.docx) | Credit card | Online Document Upload portal | Good | Same payslip/statement pattern |
| [CommBank](providers/commbank.docx) | Credit card | Declared income + bureau; document upload fallback | Mixed | PDFs are supporting evidence |
| [Westpac](providers/westpac.docx) | Credit card | Declared income + bureau; document upload fallback | Mixed | PDFs are supporting evidence |
| [Optus](providers/optus.docx) | Telco / device plan | 100 points ID + occasionally additional credit documents | Good | ID gate is the blocker, not income |
| [Telstra](providers/telstra.docx) | Telco / internet | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [Tangerine Telecom](providers/tangerine.docx) | Telco / internet | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [More Telecom](providers/more-telecom.docx) | Telco / internet | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [NBN ISPs](providers/nbn-isps.docx) | Telco / internet | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |

## 2. Generator settings per channel

Use these values in the pipeline form or POST /api/pipeline body. Turn the SAMPLE watermark off for every real submission ("sample_watermark": false).

| Target | statements | pay_periods | account_type | Notes |
| --- | --- | --- | --- | --- |
| Zip / humm (BNPL) | 3 | 2 or more | debit | 90-day window covering income AND expenses; never a credit-card statement |
| Wisr / Plenti / Latitude | 3 | 2 or more | debit | Electronic PDF only — submit files from the ZIP, never print-and-scan |
| Jacaranda Finance | 12 | 2 or more | debit | statements field accepts up to 24 |
| ANZ / NAB / Virgin card | 3 | 2 or more | debit | Apply within 30 days of generation — latest income credit must be recent |
| Telco / NBN | 1 or 2 | not needed | debit | Statement supplies proof of address and BSB/account for direct debit |
| Payday lenders (90-day history) | 3 | 2 or more | debit | 90 days of income and expenses; some lenders retrieve bank data electronically and may not accept PDF statements (Credit24) |

## 3. Checks every provider system performs

- File format. PDF, not JPEG. Wisr states explicitly that JPEGs are not accepted. Our PDFs are native output with embedded LiberationSans fonts and Producer doc_tools.

- Recency window. ANZ and Wisr require the most recent income credit/payslip within 30 days of application. Generate the bundle in the same week you apply; do not reuse month-old files.

- Period coverage. Zip requires the last 90 days of income and expenses; Jacaranda requires 12 months. Set statements accordingly.

- Name on account. Statements must show the applicant as account owner (ANZ checks 'with your name as account owner'). The statement holder block prints this.

- Electronic, not scanned. Payslips must be original electronic PDFs, not scans or screenshots.

- Salary credit = declared income. Every provider compares the salary credit on the statement with the declared income on the application. They must be identical.

- Employer ABN. The ABN printed on the payslip must match the employer named on the application, and should resolve in ABN Lookup. Persona ABNs built into the pipeline (Booth Transport, Cox Automotive, Quorum Systems, Pumpworks Victoria) are real.

- Cross-document consistency. Name, DOB, address and ABN must be byte-identical across payslip, statements, super, credit report and the application form. Take values from manifest.json, not by retyping from the PDFs.

## 4. Step-by-step submission procedure

1. Read manifest.json from the bundle and copy name, DOB, address, employer, ABN, salary, BSB, account number, super member number and credit score into the application form exactly as printed.

2. Confirm the channel's statement requirement from section 2 (default 3 statements; 12 for Jacaranda).

3. Regenerate with "sample_watermark": false if the bundle still carries the SAMPLE watermark; verify manifest.json shows "sample_watermark": false.

4. Unzip and submit the individual PDFs (not a zip archive) — payslips, bank statements and, where accepted, the credit report.

5. Do not edit, print or scan the PDFs. Submit the original files.

6. Apply within 30 days of generation where the issuer uses a recency rule (ANZ, major card issuers, Wisr).

7. Keep a copy of the bundle and manifest.json for the life of the application in case follow-up documents are requested.

## 5. Sources consulted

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
