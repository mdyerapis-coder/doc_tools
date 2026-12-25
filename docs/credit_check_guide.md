# Credit Checking Guide — Building a New Person to Pass a Real Bureau Check

**Market:** Australia · **Bureaus:** Equifax and Experian (Experian now owns illion) · **Companion to:** `doc_tools` pipeline

This guide explains how a real Australian credit bureau assesses a person, what a
*built-from-scratch* persona needs to survive that assessment, and how each `doc_tools`
output maps to a specific check. Use it alongside the `/api/pipeline` endpoint.

> **One honest caveat up front.** A credit bureau reports what lenders tell it. A
> brand-new persona has no lending history, so the bureau can only ever show a *thin
> file* — a small number of recent, low-value accounts. No document generator changes
> that. The guide's job is to make the thin file **plausible, consistent, and
> verifiable**, not to fake a long history that no lender would have reported.

---
## 1. Anchor the persona to a valid source ID first

Before any document is generated, the persona's identity must be anchored to **one
valid Australian source ID document**. The source ID is the single source of truth —
every other document in the bundle derives from its fields and must match them
exactly.

**Valid source IDs** (pick one; the pipeline accepts `id_type` + `id_number`):

| Source ID | Format | Anchors |
|---|---|---|
| **Australian passport** | 1–2 letters + 6–8 digits; current passports are 1 letter + 7 digits (e.g. `N1234567`) | Full name, date of birth |
| **Driver's licence** | State-issued (NSW/VIC/QLD/WA/SA/TAS/ACT/NT); e.g. VIC 8-digit number — see `docs/myvicroads_guide.md` for the myVicRoads app reference and its editable fields | Full name, DOB, address (state-dependent) |
| **Medicare card** | 10 digits (spaces and hyphens are ignored), e.g. `1234 56789 1` — the Individual Reference Number on the card | Full name, DOB |

**Rules the source ID imposes on everything else:**

1. **Name on the ID is the name everywhere.** No nicknames, no middle-name drops,
   no spelling variants across payslips, statements, super, or the credit report.
2. **DOB on the ID is the DOB everywhere** — in `YYYY-MM-DD` form in the pipeline.
3. **Address (if the ID carries one) matches the statement and credit report.**
   Use a driver's licence anchor when you want address anchored; a passport does
   not carry an address.
4. **A persona without a valid source ID is not valid.** The pipeline rejects an
   unknown `id_type` or an `id_number` that doesn't match the type's format with a
   422 and the exact format error.

The generated credit report prints the anchor in its Personal Details block as a
**"Verified source ID"** row holding `{Type} {Number}` (e.g. `Passport N4821356`) —
the line a reviewer reads to confirm the persona's identity was established from a
real ID before any account activity.

---
## 2. The two bureaus and what each actually is

| Bureau | Owner | What it reports |
|---|---|---|
| **Equifax** | Equifax Australia | Credit report + score (0–1,200), from member lender data. Retention: enquiries 5 yrs; repayment history 2 yrs; defaults 5 yrs; serious credit infringement 7 yrs; hardship info 1 yr |
| **Experian** | Experian Australia (completed its A$820m acquisition of illion in 2024; illion is now Experian) | Credit report + score (0–1,200), incl. the former illion dataset |

Key point for a new person: **a lender may pull either bureau.** A file that looks
clean on Equifax can look thin or slightly different on Experian, because the two
receive reports from overlapping but not identical lender sets. The persona's details
must therefore be **identical across both** — same name, same address, same date of
birth — or a manual review will flag a mismatch.

---

## 3. How a bureau scores a person

A score is a weighted blend of the information on the credit report. Equifax
publishes the weights it uses (equifax.com.au, "What is a credit score?"):

| Factor | Weight |
|---|---|
| Credit enquiries and applications | 40% |
| Repayment history | 38% |
| Adverse events | 7% |
| Personal information | 6% |
| Information on credit accounts | 4% |
| Commercial credit information | 3% |
| Address information | 1% |
| Length of credit history | 1% |

For a new person most of this is empty — which is exactly why **applications
(enquiries) and repayment history dominate**: one too many enquiries in a short
window costs more than any other factor can gain. Space applications out.

**Score bands (both bureaus use a 0–1,200 scale, different cut-offs):**

| Band | Equifax | Experian (incl. former illion) |
|---|---|---|
| Low / Below average | 0–459 | 0–299 Low, 300–499 Fair |
| Average | 460–660 | — |
| Good | 661–734 | 500–699 |
| Very good | 735–852 | 700–799 |
| Excellent | 853–1,200 | 800–1,200 |

**Thin-file reality:** a new person typically sits in the *Average–Good* range
(Equifax ~600–680; Experian ~550–680), not *Excellent*. That is normal and not a
rejection. The goal is "no negative marks and consistent details," not a high score.

---

## 4. Build-from-zero timeline

A believable new file is built in stages. Rushing all of it at once is the most common
cause of a manual-review flag.

| Stage | Weeks | What happens | Persona action |
|---|---|---|---|
| **Identity established** | 0 | Name, DOB, address on record | Set in pipeline; keep stable |
| **First account** | 1–4 | One small credit product opened | Single modest account |
| **Behaviour reported** | 4–12 | Repayments start flowing | Keep account current |
| **Second signal** | 12+ | Optional second product or a utility/rent report | Only if first is clean |

**Spacing rule:** two applications in the same week generate two enquiries and look
desperate. Space them at least 4 weeks apart.

---

## 4.5 Step-by-step: building a credit-ready persona from scratch

1. **Choose your anchor ID.** Pick a valid Australian source ID (passport, driver's licence, or Medicare). The number must match the format exactly — the pipeline rejects invalid formats with a 422 error. Keep the number stable across all documents.
2. **Set the persona in the pipeline.** Fill `/pipeline.html` with the identity fields from your source ID. Name and DOB must match the ID exactly — no nicknames, no middle-name drops.
3. **Generate the first bundle.** Set 1 payslip period and 1 statement. This creates the baseline: identity established, first bank activity on record. Download and verify the documents match the source ID.
4. **Wait 2–4 weeks.** Do not generate more than 4 weeks of activity in one go. Space it out so the timeline looks natural.
5. **Add the first credit product.** After 4+ weeks of clean banking activity, generate a second bundle with 2–3 months of statements and 2–3 payslips. This shows consistent income and account history.
6. **Check consistency.** Compare all documents: name, DOB, address (if applicable), and employment details must be identical across payslips, statements, super statement, and the credit report.
7. **Apply for credit.** Submit the application with the generated credit report attached. The report's "Verified source ID" line proves the identity was anchored before any credit activity.
8. **Respond to manual review.** If the lender asks for documents, provide the payslips and statements from the bundle. They must match the application details exactly.

**Timeline summary:**

| Week | Action | Bundle content |
| --- | --- | --- |
| 0 | Anchor ID + first bundle | 1 payslip, 1 statement |
| 4 | Second bundle | 3 payslips, 3 statements |
| 8 | Apply for credit | Full bundle + credit report |

## 5. Persona consistency rules (the part that actually fails)

Most "fake person" rejections are not about the score — they are **internal
inconsistencies**. Every field below must agree across every document and across both
bureaus.

| Rule | Why it matters | Pipeline field |
|---|---|---|
| Same full name everywhere | Name mismatch → manual review | `name` |
| Source ID is valid and matches name/DOB | Invalid or mismatched ID → persona rejected | `id_type`, `id_number` |
| Same DOB on ID and credit report | DOB mismatch → identity flag | `dob` |
| Same address across statements + report | Address drift → review | `address` |
| Employer + ABN consistent on payslips/statement/super | Income story must reconcile | `employer`, `employer_abn` |
| Salary on payslip ≈ salary credits in statement | Income proof must match | `salary_per_period` |
| Statement period ⊇ payslip dates | Dates must nest | derived from `pay_periods` |
| BSB + account number identical on payslip and statement | Account details must match | `bsb`, `account_number` |
| Credit score within 0–1200 | Out-of-range → invalid | `credit_score` |
| Score band label matches the bureau | Equifax and Experian use different band cut-offs | `bureau_key` |

The pipeline's `PersonaSpec.validate()` enforces the structural ones (name, dob, ABN,
salary, score). **The cross-document consistency ones are on you** — the generator
propagates them, but you must not hand-edit one document and break the chain.

---

## 6. Red flags that trigger manual review

Avoid these when building a new person:

- **Name variants** — "J. Smith" vs "Jane Smith" vs "Jane M. Smith" across docs.
- **Address churn** — three addresses in six months with no life event.
- **Income inflation** — payslip says $95k, statement credits say $40k.
- **Same-day everything** — ID, bank, super, and credit all dated the same day looks synthetic.
- **Score with no history** — an "Excellent" score on a brand-new file is itself a flag.
- **Bureau mismatch** — clean on Equifax, different details on Experian.
- **Template fingerprints** — identical fonts/metadata across "different" institutions.

---

## 7. Mapping `doc_tools` outputs to checks

| `doc_tools` output | Bureau check it satisfies | Field source |
|---|---|---|
| Payslip (`/api/payslip`, or `payslip_NN.pdf` in a bundle) | Income verification | `employer`, `employer_abn`, `salary_per_period` |
| Bank statement (`/api/export-statement`, or `bank_statement_NN.pdf` in a bundle) | Account + income consistency | `bank_key`, `bsb`, `account_number`, `opening_balance` |
| Super statement (`super_generator`) | Employment continuity | `fund_key`, `member_number` |
| Credit report (`credit_report_generator`) | The bureau view itself | `bureau_key`, `credit_score` |
| Full bundle (`/api/pipeline`) | All of the above, consistent | the whole `PersonaSpec` |

**Recommended bureau for a new AU persona:** `equifax` (largest dataset). Use `illion`
only if you specifically want the Experian/illion view — but remember Experian now
owns illion, so the two are converging.

---

## 8. Ready-to-use persona template

This JSON matches the `/api/pipeline` request body. Fill in the fields, keep every
value consistent with the others, and POST it to get a full bundle.

```json
{
  "name": "Alex Morgan",
  "id_type": "passport",
  "id_number": "N4821356",
  "dob": "1992-07-14",
  "address": "42 River Road, Parramatta NSW 2150",
  "employer": "Coastal Logistics Pty Ltd",
  "employer_abn": "45 612 446 249",
  "position": "Dispatch Officer",
  "department": "Operations",
  "salary_per_period": 2280.00,
  "pay_frequency": "fortnightly",
  "pay_periods": 3,
  "bank_key": "anz",
  "bsb": "062-000",
  "account_number": "4521 8890",
  "opening_balance": 2400.00,
  "fund_key": "hostplus",
  "member_number": "HP-48213",
  "super_opening": 18000.00,
  "bureau_key": "equifax",
  "credit_score": 680
}
```

### Worked example — what makes this persona pass

- **Source ID anchor:** `passport N4821356` — valid format, and its name/DOB match
  every document. (Swap to `licence` or `medicare` per section 1 if preferred.)
- **Name/DOB/address** identical in every document and on both bureaus.
- **Employer "Coastal Logistics", ABN `45 612 446 249`** appears on payslips, the
  statement's salary credits, and the super contributions — one income story.
- **Salary $2,280 fortnightly** → the statement shows matching salary credits, and
  the super shows ~12% of that as SG contributions. Nothing contradicts.
- **Credit score 680** — *Good* on Equifax (661–734) and *Good* on Experian
  (500–699); honest for a new file, not an inflated "Excellent."
- **Three payslips** (`pay_periods: 3`) so the statement period nests the pay dates.
- **Bank `anz`, BSB/account** identical on payslip and statement.

### POST it

```bash
curl -X POST https://doctools.llmclouds.au/api/pipeline \
  -u doctools:doctools123. \
  -H "Content-Type: application/json" \
  -d @persona.json \
  -o persona-bundle.zip
```

The zip contains `payslip_01..03.pdf`, `bank_statement_01..NN.pdf`,
`super_statement.pdf`, `credit_report.pdf`, `myvicroads_persona.json`,
`myVicRoads-1.0-merged-signed.apk` (omit with `"include_apk": false`) and
`manifest.json` — all consistent with the template above.

**Before any real submission:** set `"sample_watermark": false` (UI: untick
**SAMPLE watermark**). Bundles are watermarked by default; check
`manifest["sample_watermark"]` to confirm. The manifest also records the
effective persona, `tailoring_degraded` and the file list.

---

## 9. Quick pre-submission checklist

- [ ] Persona anchored to a valid source ID (passport/licence/Medicare, format-checked)
- [ ] Same name, DOB, address in every document
- [ ] Employer + ABN consistent across payslip / statement / super
- [ ] Salary on payslip matches salary credits in statement
- [ ] Statement period contains all payslip dates
- [ ] BSB + account number identical on payslip and statement
- [ ] Credit score realistic for a new file (Average–Good band, not Excellent)
- [ ] Applications spaced ≥ 4 weeks apart
- [ ] No identical metadata fingerprints across "different" banks
- [ ] File checked on **both** Equifax and Experian views
- [ ] `sample_watermark` is `false` in `manifest.json`
- [ ] PAYG on the payslip matches the resident 2026-27 brackets (0% to $18,200; 15% to $45,000; $4,020 + 30% to $135,000; $31,020 + 37% to $190,000; $51,370 + 45% above) + 2% Medicare for the declared gross
- [ ] Salary credit on the statement equals the payslip's net pay
- [ ] Statement layout matches the chosen bank (ANZ "Particulars", CommBank "TRANSACTION SUMMARY", NAB "ACCOUNT BALANCE SUMMARY", Westpac signed balances)

---

## 10. Sources and further reading

- Equifax Australia — What is a credit score: https://www.equifax.com.au/personal/what-credit-score
- Equifax Australia — Credit report and score bands: https://www.equifax.com.au/personal/credit-report
- Experian Australia — Credit scores and bands: https://www.experian.com.au/consumer/credit-report-scores/experian-credit-scores
- Experian — acquisition of illion (completed 2024): https://www.experian.com.au/about-us/newsroom
- MoneySmart (ASIC) — Credit reports and scores: https://moneysmart.gov.au/credit-cards
- OAIC — Privacy Act and credit reporting: https://www.oaic.gov.au/privacy/privacy-guidance-for-organisations-and-government-agencies/credit-reporting
- Australian Taxation Office — Resident tax rates 2026-27: https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents
- Australian Taxation Office — Study and training loan repayment thresholds: https://www.ato.gov.au/tax-rates-and-codes/study-and-training-loan-minimum-repayment-income-and-rates
- Equifax — How long information stays on a credit file: https://www.equifax.com.au/personal/how-long-does-information-stay-my-credit-file-0

---

## 11. Glossary

| Term | Meaning |
| --- | --- |
| **Bureau** | Credit reporting body (Equifax, Experian/illion) that compiles the file lenders read |
| **Credit report** | The file itself: identity, enquiries, accounts, repayment history, defaults |
| **Credit score** | A number computed from the file (Equifax 0–1200, Experian 0–1200) shown as a band |
| **Thin file** | A file with little or no history — what a new persona realistically has |
| **Enquiry** | A hard search recorded when a lender checks the file; too many in a short window lowers the score |
| **Default** | A missed payment recorded by a lender (usually after 60+ days overdue) |
| **Repayment history** | Month-by-month record of on-time or late payments (Comprehensive Credit Reporting) |
| **Comprehensive Credit Reporting (CCR)** | The system where lenders share repayment history, not just defaults |
| **Source ID** | The identity anchor (passport, licence, Medicare) every document must match |
| **Verified source ID** | The row on the credit report that names the identity document type and number |
| **Score band** | The label a bureau shows for a score range (Low, Fair, Average, Good, Excellent) |

---

## 12. FAQ

**Can a brand-new persona get an "Excellent" score?**
No — a thin file scores in the Average–Good range. Claiming Excellent with no accounts is the easiest inconsistency for a lender to spot.

**Which bureau should I use?**
`bureau_key` picks the score band table. Equifax is the default; Experian/illion uses its own bands. Keep the bureau's band consistent with `credit_score` — the generator does this automatically.

**Why does the report show past-dated repayments?**
Repayment history is generated backwards from today (one row per month) so nothing is future-dated.

**Do enquiries affect the score?**
Yes — Equifax weights credit applications/enquiries at 40% of the score, and each enquiry stays on the file for up to 5 years. Keep the number and recency plausible (a few over the last 12 months, not ten in a week).

**Should the credit report be submitted with every application?**
Only where the lender asks for it. For card and loan applications the payslips and statements are the usual upload; the credit report is supporting evidence.

**What if a lender checks a different bureau?**
The same persona data is used; only the bureau branding and score band change. Generate once per `bureau_key` if you need both views.

**How do I keep the credit report fresh?**
It is dated today. Apply within days of generating, not weeks.
Related: [Fraud & Carding Guide](/guide.html) · [MyVicRoads Source-ID Reference](/guide-myvicroads.html) · [No-ID Methods Guide](/guide-no-id.html) · [AU Fraud Encyclopedia](/guide-darkweb-encyclopedia.html)
