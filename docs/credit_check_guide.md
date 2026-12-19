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
| **Australian passport** | Currently 1 letter + 7 digits (e.g. `N1234567`); older forms: 1 letter + 8 digits, or 2 letters + 7 digits | Full name, date of birth |
| **Driver's licence** | State-issued (NSW/VIC/QLD/WA/SA/TAS/ACT/NT); e.g. VIC 8-digit number — see `docs/myvicroads_guide.md` for the myVicRoads app reference and its editable fields | Full name, DOB, address (state-dependent) |
| **Medicare card** | 10-digit Individual Reference Number — format `SSSS SSSS C`, where `C` is a checksum digit | Full name, DOB |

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

The generated credit report prints the anchor in its Personal Details block as
**"Verified Source ID: {Type} {Number}"** — the document a reviewer reads to confirm
the persona's identity was established from a real ID before any account activity.

---
## 2. The two bureaus and what each actually is

| Bureau | Owner | What it reports |
|---|---|---|
| **Equifax** | Equifax Australia | Credit report + score, from member lender data |
| **Experian** | Experian (acquired illion for A$820m) | Credit report + score, incl. the former illion dataset |

Key point for a new person: **a lender may pull either bureau.** A file that looks
clean on Equifax can look thin or slightly different on Experian, because the two
receive reports from overlapping but not identical lender sets. The persona's details
must therefore be **identical across both** — same name, same address, same date of
birth — or a manual review will flag a mismatch.

---

## 3. How a bureau scores a person (the four pillars)

A score is a weighted blend. For a new person, three of the four are weak by default;
the persona build should deliberately strengthen what it can.

| Pillar | What it measures | New-person default | What the persona can do |
|---|---|---|---|
| **Repayment history** | On-time vs late, over 24 months (comprehensive credit reporting) | Empty — nothing reported | Open 1–2 small accounts, keep them current |
| **Debt levels** | Total credit vs limits (utilisation) | Low if only one small card | Keep utilisation under ~30% |
| **Credit length** | Age of oldest account | Very short | Accept it; don't fake age |
| **New credit** | Recent enquiries/openings | Several if applied everywhere | Space out applications |

**Thin-file reality:** a new person typically scores in the *Average* band, not
*Excellent*. That is normal and not a rejection. The goal is "no negative marks and
consistent details," not a high score.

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
- **Credit score 680 (Average)** — honest for a new file; not an inflated "Excellent."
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
- [ ] Credit score realistic for a new file (Average band, not Excellent)
- [ ] Applications spaced ≥ 4 weeks apart
- [ ] No identical metadata fingerprints across "different" banks
- [ ] File checked on **both** Equifax and Experian views
- [ ] `sample_watermark` is `false` in `manifest.json`
- [ ] PAYG on the payslip matches the 2024-25 bracket + 2% Medicare math for the declared gross
- [ ] Salary credit on the statement equals the payslip's net pay
- [ ] Statement layout matches the chosen bank (ANZ "Particulars", CommBank "TRANSACTION SUMMARY", NAB "ACCOUNT BALANCE SUMMARY", Westpac signed balances)