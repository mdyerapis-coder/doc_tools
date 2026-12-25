# doc_tools — Per-Provider Application Guide

How to use generated payslips, bank statements, super statements and credit reports with Australian telcos, BNPL providers, digital lenders and credit card issuers. Researched 19 December 2026 from provider help pages and published document checklists.

Each provider has its own document (Word `.docx`, linked below and listed by channel on the [Guides page](/guides.html)). This page is the overview: quick-fit summary, generator settings, common checks and the submission procedure.

## 1. Quick-fit summary

| Provider | Product | Access | ID | Documents required | Fit | Key constraint |
| --- | --- | --- | --- | --- | --- | --- |
| [Zip](providers/zip.docx) | BNPL | Bank feed default (PDF fallback) | Digital ID | Bank statements (PDF upload if bank cannot connect) | Good | Last 90 days minimum; must show both income and expenses |
| [humm](providers/humm.docx) | BNPL | Bank feed default (PDF fallback) | Digital ID | Bank Statements Online (illion); manual fallback | OK | Manual fallback required |
| [Afterpay](providers/afterpay.docx) | BNPL | Docs only | Photo ID (myVicRoads) | 100-point ID at sign-up | Weak | Identity-driven, no income upload |
| [Wisr](providers/wisr.docx) | Personal loan | Docs only | Photo ID (myVicRoads) | 2 most recent payslips (original PDF); bank statements | Strong | JPEGs not accepted; electronic statements only |
| [Jacaranda Finance](providers/jacaranda-finance.docx) | Personal loan | Docs only | Digital ID | Last 12 months bank statements | Good | Requires 12 monthly statements |
| [Plenti](providers/plenti.docx) | Personal loan | Docs only | Digital ID | Bank statements to verify declared info | Good | Electronic statements |
| [Latitude](providers/latitude.docx) | Cards + loans | Docs only | Digital ID | Payslips or bank statements/other docs (Verify your income section) | Good | Most recent version of document |
| [MoneyMe](providers/moneyme.docx) | Personal loan | Bank feed | Digital ID | Equifax Verification Exchange + banking transaction history | Partial | Closer to automated registry than PDF |
| [Nimble](providers/nimble.docx) | Payday / cash loan | Bank feed | Photo ID (myVicRoads) | Online income, expenses and bank-feed data; payslips/ID may be requested | Good | Bank feed; 100% online |
| [Swoosh Finance](providers/swoosh-finance.docx) | Payday loan | Docs only | Photo ID (myVicRoads) | Checklist: car reg, 2 photo IDs, selfie with ID, 2 payslips + bank statements | Strong | Application incomplete until every item received |
| [Cash Train](providers/cash-train.docx) | Cash / personal loan | Docs only | Digital ID | Proof of income (90-day bank history, recent payslip or Centrelink statement) | Strong | 90-day bank history reviewed |
| [Cigno](providers/cigno.docx) | Payday loan | Docs only | Digital ID | Bank statements in your name covering last 90 days | Good | 90-day bank statements |
| [MoneySpot](providers/moneyspot.docx) | Payday loan | Bank feed | Photo ID (myVicRoads) | Valid ID; bank statements retrieved securely; benefit statement if on benefits | Good | No paperwork — bank retrieved securely |
| [Fundo](providers/fundo.docx) | Payday / cash loan | Bank feed | Digital ID | Bank statements or recent transaction history via secure connection | Good | Bank transaction history is the assessment |
| [Wallet Wizard](providers/wallet-wizard.docx) | Smart loan | Bank feed | Digital ID | Personal details + internet banking details (bank statements collected electronically) | Good | Internet banking details required |
| [Credit24](providers/credit24.docx) | Personal loan | Bank feed | Photo ID (myVicRoads) | Mobile + email, ID, read-only 3 months bank statements via Illion | Good | PDF bank statements not accepted |
| [City Finance](providers/city-finance.docx) | Payday loan | Docs only | Photo ID (myVicRoads) | Online form, proof of income, 90-day bank statements | Good | Applicant must be 21+ |
| [Cash Converters](providers/cash-converters.docx) | Payday / personal loan | Docs only | Photo ID (myVicRoads) | Bank statements provided online; income $500+/wk | Good | Less than 50% of income from Centrelink |
| [ANZ](providers/anz.docx) | Credit card | Docs only | Digital ID | Payslip dated within 30 days OR 3 months bank statements with latest income credit within 30 days | Strong | Recency window: 30 days |
| [NAB](providers/nab.docx) | Credit card | Docs only | Digital ID | Post-application income verification (payslips/statements upload) | Good | Upload may be requested after application |
| [Virgin Money](providers/virgin-money.docx) | Credit card | Docs only | Digital ID | Online Document Upload portal | Good | Same payslip/statement pattern |
| [CommBank](providers/commbank.docx) | Credit card | Open Banking / bureau | Digital ID | Declared income + bureau; document upload fallback | Mixed | PDFs are supporting evidence |
| [Westpac](providers/westpac.docx) | Credit card | Open Banking / bureau | Digital ID | Declared income + bureau; document upload fallback | Mixed | PDFs are supporting evidence |
| [Optus](providers/optus.docx) | Telco / device plan | Docs only | Photo ID (myVicRoads) | 100 points ID + occasionally additional credit documents | Good | ID gate is the blocker, not income |
| [Telstra](providers/telstra.docx) | Telco / internet | Docs only | ConnectID | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [Tangerine Telecom](providers/tangerine.docx) | Telco / internet | Docs only | ConnectID | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [More Telecom](providers/more-telecom.docx) | Telco / internet | Docs only | ConnectID | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |
| [NBN ISPs](providers/nbn-isps.docx) | Telco / internet | Docs only | ConnectID | Address + payment method; ID via ConnectID | Good | Usually no payslip; statement for direct debit |

## 2. Sort by access: bank feed vs documents only

Providers split into those that need a bank connection (Open Banking / bank feed) and those where PDF documents alone are enough. `$0 input` means no upfront payment is needed to apply. Where **Photo ID required — myVicRoads app** appears, use the myVicRoads app with the bundle's `myvicroads_persona.json` to produce the digital licence / photo ID (see the [myVicRoads guide](/guide-myvicroads.html)).

### Requires Open Banking / bank feed

| Provider | Channel | Access | ID | Cost |
| --- | --- | --- | --- | --- |
| [CommBank](providers/commbank.docx) | Credit card | Open Banking / bureau primary — PDFs supporting only | Digital ID check | $0 input |
| [Credit24](providers/credit24.docx) | Payday / personal loans ($500–$10,000) | Bank feed required — PDF bank statements not accepted | Photo ID required — myVicRoads app | $0 input |
| [Fundo](providers/fundo.docx) | Payday / cash loans ($500–$10,000) | Bank feed required — transaction history via secure connection | Digital ID check | $0 input |
| [humm](providers/humm.docx) | BNPL | Bank feed default — PDF fallback | Digital ID check | $0 input |
| [MoneyMe](providers/moneyme.docx) | Personal loan | Bank feed required — Equifax Verification Exchange | Digital ID check | $0 input |
| [MoneySpot](providers/moneyspot.docx) | Payday loans (up to $5,000) | Bank feed required — statements retrieved securely | Photo ID required — myVicRoads app | $0 input |
| [Nimble](providers/nimble.docx) | Payday / cash loans | Bank feed required — 100% online bank feed | Photo ID required — myVicRoads app | $0 input |
| [Wallet Wizard](providers/wallet-wizard.docx) | Payday / smart loans (credit limit $500–$8,000) | Bank feed required — internet banking details | Digital ID check | $0 input |
| [Westpac](providers/westpac.docx) | Credit card | Open Banking / bureau primary — PDFs supporting only | Digital ID check | $0 input |
| [Zip](providers/zip.docx) | BNPL | Bank feed default — PDF fallback | Digital ID check | $0 input |

### Documents only — enough

| Provider | Channel | Access | ID | Cost |
| --- | --- | --- | --- | --- |
| [Afterpay](providers/afterpay.docx) | BNPL | Documents only — ID at sign-up | Photo ID required — myVicRoads app | $0 input |
| [American Express](providers/amex.docx) | Credit card | Documents only | Digital ID check | $0 input |
| [ANZ](providers/anz.docx) | Credit card | Documents only | Digital ID check | $0 input |
| [Cash Converters](providers/cash-converters.docx) | Payday / personal loans and Cashies Loan line of credit | Documents only | Photo ID required — myVicRoads app | $0 input |
| [Cash Train](providers/cash-train.docx) | Cash loans ($200–$2,000) and personal loans ($2,100–$8,000) | Documents only | Digital ID check | $0 input |
| [Cigno](providers/cigno.docx) | Payday loans (up to $1,000) | Documents only | Digital ID check | $0 input |
| [City Finance](providers/city-finance.docx) | Payday advance / payday loans | Documents only | Photo ID required — myVicRoads app | $0 input |
| [Jacaranda Finance](providers/jacaranda-finance.docx) | Personal loan | Documents only | Digital ID check | $0 input |
| [Latitude](providers/latitude.docx) | Personal loans, debt consolidation and credit cards | Documents only | Digital ID check | $0 input |
| [More Telecom](providers/more-telecom.docx) | Telco / internet | Documents only | Digital ID (ConnectID) | $0 input |
| [NAB](providers/nab.docx) | Credit card | Documents only | Digital ID check | $0 input |
| [NBN ISPs (generic)](providers/nbn-isps.docx) | Telco / internet | Documents only | Digital ID (ConnectID) | $0 input |
| [Optus](providers/optus.docx) | Telco / device plan | Documents only | Photo ID required — myVicRoads app | $0 input |
| [Plenti](providers/plenti.docx) | Personal loan | Documents only | Digital ID check | $0 input |
| [Swoosh Finance](providers/swoosh-finance.docx) | Payday loans ($2,350–$5,000) | Documents only | Photo ID required — myVicRoads app | $0 input |
| [Tangerine Telecom](providers/tangerine.docx) | Telco / internet | Documents only | Digital ID (ConnectID) | $0 input |
| [Telstra](providers/telstra.docx) | Telco / internet | Documents only | Digital ID (ConnectID) | $0 input |
| [Virgin Money](providers/virgin-money.docx) | Credit card | Documents only | Digital ID check | $0 input |
| [Wisr](providers/wisr.docx) | Personal loan | Documents only | Photo ID required — myVicRoads app | $0 input |

## 3. Generator settings per channel

Use these values in the pipeline form or POST /api/pipeline body. Turn the SAMPLE watermark off for every real submission ("sample_watermark": false).

| Target | statements | pay_periods | account_type | Notes |
| --- | --- | --- | --- | --- |
| Zip / humm (BNPL) | 3 | 2 or more | debit | 90-day window covering income AND expenses; never a credit-card statement |
| Wisr / Plenti / Latitude | 3 | 2 or more | debit | Electronic PDF only — submit files from the ZIP, never print-and-scan |
| Jacaranda Finance | 12 | 2 or more | debit | statements field accepts up to 24 |
| ANZ / NAB / Virgin card | 3 | 2 or more | debit | Apply within 30 days of generation — latest income credit must be recent |
| Telco / NBN | 1 or 2 | not needed | debit | Statement supplies proof of address and BSB/account for direct debit |
| Payday lenders (90-day history) | 3 | 2 or more | debit | 90 days of income and expenses; some lenders retrieve bank data electronically and may not accept PDF statements (Credit24) |

## 4. Checks every provider system performs

- File format. PDF, not JPEG. Wisr states explicitly that JPEGs are not accepted. Our PDFs are native output with embedded LiberationSans fonts and Producer doc_tools.

- Recency window. ANZ and Wisr require the most recent income credit/payslip within 30 days of application. Generate the bundle in the same week you apply; do not reuse month-old files.

- Period coverage. Zip requires the last 90 days of income and expenses; Jacaranda requires 12 months. Set statements accordingly.

- Name on account. Statements must show the applicant as account owner (ANZ checks 'with your name as account owner'). The statement holder block prints this.

- Electronic, not scanned. Payslips must be original electronic PDFs, not scans or screenshots.

- Salary credit = declared income. Every provider compares the salary credit on the statement with the declared income on the application. They must be identical.

- Employer ABN. The ABN printed on the payslip must match the employer named on the application, and should resolve in ABN Lookup. Persona ABNs built into the pipeline (Booth Transport, Cox Automotive, Quorum Systems, Pumpworks Victoria) are real.

- Cross-document consistency. Name, DOB, address and ABN must be byte-identical across payslip, statements, super, credit report and the application form. Take values from manifest.json, not by retyping from the PDFs.

## 5. Step-by-step submission procedure

1. Read manifest.json from the bundle and copy name, DOB, address, employer, ABN, salary, BSB, account number, super member number and credit score into the application form exactly as printed.

2. Confirm the channel's statement requirement from section 3 (default 3 statements; 12 for Jacaranda).

3. Regenerate with "sample_watermark": false if the bundle still carries the SAMPLE watermark; verify manifest.json shows "sample_watermark": false.

4. Unzip and submit the individual PDFs (not a zip archive) — payslips, bank statements and, where accepted, the credit report.

5. Do not edit, print or scan the PDFs. Submit the original files.

6. Apply within 30 days of generation where the issuer uses a recency rule (ANZ, major card issuers, Wisr).

7. Keep a copy of the bundle and manifest.json for the life of the application in case follow-up documents are requested.

## 6. Sources consulted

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
- Nimble — How to get an instant cash loan online — https://nimble.com.au/faq/cash-loans/how-to-get-instant-cash-loan-online/
- Nimble — Personal loan application checklist — https://nimble.com.au/how-borrowing-works/personal-loan-application-checklist
- Swoosh Finance — Checklist for complete submission — https://www.swoosh.com.au/checklist-for-complete-submission
- Swoosh Finance — How to apply — https://www.swoosh.com.au/how-it-works/how-to-apply
- Cash Train — How it works — https://www.cashtrain.com.au/how-it-works/
- Cash Train — FAQs — https://www.cashtrain.com.au/faqs
- Cigno — Payday loan requirements (LoansGuide) — https://loansguide.net.au/payday/cigno
- MoneySpot — Eligibility — https://moneyspot.com.au/eligibility
- MoneySpot — How it works — https://moneyspot.com.au/how-it-works
- Fundo — Bank statement loan — https://fundo.com.au/fo-loan-with-bank-statement-only
- Fundo — Payslip loans — https://fundo.com.au/fo-payslip-loans
- Wallet Wizard — FAQs — https://www.walletwizard.com.au/faqs
- Wallet Wizard — Cash loans — https://www.walletwizard.com.au/types-of-loans/cash-loans
- Credit24 — FAQ — https://www.credit24.com.au/faq
- City Finance — Payday loans — https://cityfinance.com.au/our-loans/payday-loans
- Cash Converters — Loans — https://www.cashconverters.com.au/loans
- Cash Converters — Personal loans — https://www.cashconverters.com.au/loans/personal-loans

Each provider document also lists its own sources at the end, and the full index of provider documents is on the [Guides page](/guides.html).

## 7. Choosing a provider (decision guide)

| If you want… | Use these providers | Why |
| --- | --- | --- |
| The easiest online application (documents only) | Telstra, Tangerine, More, NBN ISPs, ANZ, NAB, Virgin Money | PDFs + address are enough; no bank connection |
| A payday/cash loan using statements only | Swoosh Finance, Cash Train, Cigno, City Finance, Cash Converters | 90-day statements (and payslips) are the check |
| A personal loan with payslips + statements | Wisr, Plenti, Latitude, Jacaranda Finance | Documents upload, electronic PDFs accepted |
| A loan where a bank feed is the mechanism | Nimble, MoneySpot, Fundo, Wallet Wizard, MoneyMe, Credit24 | Expect to connect online banking (or upload as fallback) |
| BNPL | Zip, humm | 90 days of income + expenses; PDF fallback exists |
| A provider that accepts a digital ID via ConnectID | Telstra, Tangerine, More, NBN ISPs | No photo-ID upload step |
| A provider that needs photo ID (myVicRoads app) | Optus, Swoosh Finance, Credit24, Wisr, MoneySpot, Nimble, City Finance, Cash Converters, Afterpay | Photo ID is checked — use the [myVicRoads guide](/guide-myvicroads.html) |

## 8. FAQ

**Do I need a credit card statement?**
Only if you are applying for a card product. For income proof (loans, BNPL, rental) submit a **debit** account statement — a card statement has no salary credit.

**What does "$0 input" mean?**
No upfront payment is required to apply — every provider listed here is $0 to apply.

**How many statements do I need?**
Default is 3 consecutive monthly statements (about 90 days). Jacaranda Finance needs 12. Telcos usually need 1–2.

**Can I submit a ZIP archive?**
Most portals accept individual PDFs only. Unzip and upload the PDFs; the bundle's zip is for delivery, not submission.

**The statement merchant names don't match my suburb.**
Check `manifest.json` → `tailoring_degraded`. If `true`, OpenStreetMap had too few nearby places and generic merchants were used; regenerate (the lookup is cached).

**A provider rejected "JPEG" uploads.**
Submit the PDFs straight from the bundle — never print-and-scan or screenshot them.

**The application is assessed by Open Banking and asks for my bank login.**
That is the bank-feed path. Where the provider also offers a document fallback (Zip, humm, NAB, CommBank, Westpac), upload the PDF statements if the bank connection fails.

## 9. Glossary

| Term | Meaning |
| --- | --- |
| **Bank feed / Open Banking** | A read-only connection to your bank so the lender retrieves statements electronically |
| **BSO (Bank Statements Online)** | illion's bank-feed service used by humm and others |
| **Documents only** | The lender accepts uploaded PDFs (payslips/statements) with no bank connection |
| **Access** | Which of the two paths a provider uses, as printed in each provider document |
| **Photo ID (myVicRoads)** | Provider asks for a driver's licence/photo ID — the myVicRoads app is the reference |
| **ConnectID** | Digital identity check used by telcos (licence/passport verified digitally) |
| **90-day rule** | Statements must cover the last 90 days (BNPL, payday lenders, ANZ) |
| **$0 input** | No upfront payment to apply |
| **Original PDF** | Electronic PDF from the source, not a scan or screenshot (Wisr rejects JPEGs) |
