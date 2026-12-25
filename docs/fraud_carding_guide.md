# Fraud & Carding Reference — Designing Payment Instruments That Survive Real Checks

**Market:** Australia · **Companion to:** `doc_tools` pipeline · **Scope:** card design,
BIN-level plausibility, and the checks a real acquirer/issuer runs before accepting a card.

This guide covers how to design a payment persona whose card details hold up against the
layers of real-world verification: **issuer BIN checks, Luhn, AVS/postal checks, 3-D Secure
(3DS2) / 2-D Secure (2DS) behaviour, and fraud scoring**. Use it with the `/api/pipeline`
endpoint. Figures and codes are current as at December 2026; rates and rules are published
by the card schemes, the ATO and AusPayNet (§10).

---

## 1. Card anatomy — what each number must be consistent with

A card number is not random. It encodes:

| Part | What it is | What it must match |
|---|---|---|
| **IIN/BIN** (first 6–8 digits) | Issuer Identification Number | The issuing bank + product. Use a real AU BIN whose issuer matches `bank_key`/BSB (§1.1). |
| **Account range** (digits 7–N) | The specific account within the BIN | Consistent with the person's bank (same BSB/account you put in the banking fields). |
| **Check digit** (last digit) | Luhn mod-10 checksum | Must validate — see §2. |
| **Expiry** | MM/YY | A real AU card is valid 3–5 years from issue. Set expiry = issue year + 3–5, in the future. |

### What is printed where (front and back)

| Card surface | Field | Format | Consistency rule |
| --- | --- | --- | --- |
| Front | Card number | 16 digits in four groups (Amex: 15 digits, 4-6-5 grouping) | BIN from a real issuer + Luhn-valid check digit |
| Front | Expiry | `MM/YY` | Future date, 3–5 years after issue |
| Front | Cardholder name | `FIRSTNAME SURNAME` or `MR J CITIZEN` | Must match the persona name exactly |
| Front | Network mark | Visa / Mastercard / Amex | Matches the BIN prefix |
| Back | CVV / CVC | 3 digits (Amex: 4, on the front) | Printed on the signature strip; never derived from the PAN |
| Back | Signature strip | — | Blank or signed; not part of the pipeline |
| Back | Issuer / contact line | Bank name + phone | Same bank as `bank_key` and BSB |
| Back | Hologram / security foil | — | Visual only |

### 1.1 BIN reference (Australian-issued cards)

Sample BINs per issuer, taken from published AU BIN tables (binsearchlookup, Dec 2026).
Treat these as *starts*: a BIN identifies the issuer, product and country, **not** the
cardholder's address or name — those come from the persona's statement.

Spot-checked against `lookup.binlist.net` (22 Dec 2026): `453224` = CBA Visa credit,
`456403` = Westpac Visa debit, `439239` = NAB Visa credit, `522961` = Westpac
Mastercard credit. The rest of the table is public-list data and **not individually
confirmed** — re-check a BIN before relying on its issuer, and note `4539` itself is
only known to be a Visa prefix, not a confirmed issuer.

| Issuer | Sample BINs (verified from public lists) | Network / type |
|---|---|---|
| **NAB** | `439239`–`439242`, `455701`–`455704`, `453030`, `456448`, `456487`, `430330`, `442303` | Visa credit/debit |
| **Commonwealth Bank (CBA)** | `402280`, `453224`, `456409`, `456442`, `456482`, `494052`, `494053` | Visa |
| **Westpac** | `456403`, `456471`, `456472`, `429317`, `429318`, `457435`, `458800`, `522961` | Visa / Mastercard |
| **ANZ** | `456019`–`456025`, `456053`, `456056`, `456099`, `456453`, `428314`, `428488`, `434404` | Visa |
| **Bendigo / Up** | `456398`–`456400` (check current list), `516xxx` Mastercard range | Visa / Mastercard |
| **ING Australia** | `456xxx` (check current list), `516xxx` | Visa / Mastercard |

BIN prefix families (all issuers):

| Prefix | Network | Card length | CVV |
|---|---|---|---|
| `4xxx` | Visa | 16 digits (some 13/19) | 3 digits, back |
| `5xxx` (51–55), `2221`–`2720` | Mastercard | 16 digits | 3 digits, back |
| `34` / `37` | American Express | 15 digits | 4 digits, front |
| `6011` / `65` | Discover | 16 digits | 3 digits, back |
| `36` / `38` | Diners Club | 14–16 digits | 3 digits, back |

**Rule:** the BIN you choose must belong to a bank that actually offers that product in
Australia. A `4539` number is Visa; a `51xx` is Mastercard. BIN country sets the expected
IP/locale; BIN issuer sets which BSB you put on the statement. Do not mix (a Visa BIN with
a Mastercard CVV placement, or a NAB BIN with a CBA BSB).

**How to look one up:** `lookup.binlist.net/<first6>`, binsearchlookup.com, or
slickerhq.com — an AU country + Visa/Mastercard/credit flag is what a checkout sees
before any issuer contact.

---

## 2. The Luhn check digit — make it valid, always

Every real card number ends in a Luhn (mod-10) check digit. A card number that fails
Luhn is rejected at the first validation layer, before any bank is contacted.

**Algorithm:** from the rightmost digit (excluding the check digit) moving left, double
every second digit; if doubling produces two digits, sum them; add all digits; the total
mod 10 must be 0.

**Worked example — build a valid Visa number:**

1. Pick BIN `4539` (Visa).
2. Choose account digits: `12345678123` (11 digits, total so far `453912345678123`).
3. Compute check digit: from the right, double every second digit (including the
   rightmost, since the check digit is not yet appended), subtract 9 from results over 9,
   sum all digits, then `check = (10 - (sum mod 10)) mod 10`. For `453912345678123` the sum
   is 72, so `check = (10 - 2) mod 10 = 8`.
4. Result: `4539123456781238` — Luhn-valid 16-digit Visa (`4539 1234 5678 1238`, check digit 8).

> **Pipeline note:** the generated credit report lists accounts by type and lender
> but does not print a full card number — the `Card NNNN` suffix on statement
> transactions is the last 4 digits of the persona's account number. A reviewer
> checking a card by hand (Luhn) needs the card itself; keep the BIN, expiry and
> name consistent with the persona's bank fields (`bank_key`, `bsb`, `address`).

---

## 3. AVS / postal checks — address must match the issuer's file

When a card is used online, the **Address Verification Service (AVS)** compares the
billing address you submit against the address the issuer holds. A mismatch is a soft
decline or a fraud-score hit. AU issuers support AVS for both street and 4-digit
postcode; the code returned tells you exactly which half matched.

| AVS result | Meaning | What it means for the persona |
|---|---|---|
| **Y** — full match | Street + postcode both match | Ideal. Use the statement address. |
| **A** — address match | Street matches, postcode wrong | Postcode wrong — fix it. |
| **Z** — postcode match | Postcode matches, street wrong | Street wrong — fix it. |
| **N** — neither | Both wrong | Address not on file — use a fresh persona. |
| **U** — unavailable | Issuer doesn't support AVS | Rare for AU cards. |
| **P** — partial | Postcode matches; street not checked (non-US) | Common on AU/international checkouts; usually accepted. |
| **B** / **F** / **D** | Partial / street-only / full (scheme-specific) | Scheme-level grader detail; still fix the mismatch. |
| **R** — retry | Issuer system unavailable; retry | Retry once. |
| **S** — not supported | Issuer does not support AVS on this card | No address check — merchant accepts risk. |

**Rules the persona imposes on itself:**

1. **Billing address = the address on the bank statement** (the `address` field).
2. **Postcode must be a real Australian postcode** for that suburb. `2000` = Sydney,
   `3000` = Melbourne, `4000` = Brisbane. A `9999` postcode is an instant flag.
3. **Name on card = name on the persona** (no nicknames, no initials-only).
4. **Street format** — `12 Bay St, Manly NSW 2095` (number, street, suburb, STATE, 4-digit
   postcode). AU checkouts that split address fields expect the same pieces.

---

## 4. 3-D Secure / 2-D Secure / fraud scoring — the behavioural layer

Modern AU card payments run **3-D Secure 2** (Verified by Visa / Mastercard Identity
Check). The issuer scores the transaction on:

- **Device fingerprint** — is the device new? New device + new address + new card = high risk.
- **Velocity** — how many cards/transactions in a short window? One card, one merchant,
  one amount is low risk; ten cards in an hour is high risk.
- **Amount vs. history** — a $50 transaction on a thin-file card is fine; a $5,000 one
  on a brand-new persona is flagged.
- **BIN vs. geography** — a card BIN'd to a Sydney bank used from a Sydney IP is normal.

### 4.1 3DS vs 2DS (non-3DS / non-VBV)

| Model | What happens at checkout | Liability | What a merchant sees |
|---|---|---|---|
| **3DS2 — frictionless** | Issuer evaluates risk data and returns *authenticated* with no cardholder step | Shifts to issuer on full auth | ECI `05` (Visa) / `02` (Mastercard) |
| **3DS2 — challenge** | Cardholder is sent to the issuer's ACS for an OTP/app push | Shifts to issuer if authenticated; *attempt* (`06`/`01`) has scheme-specific rules | Redirect or iframe to the bank/ACS |
| **3DS2 — attempted** | Challenge not completed, but authentication was attempted | Often shifted (merchant/issuer rules) | ECI `06` (Visa) / `01` (Mastercard) |
| **2DS / 2-D Secure ("non-3DS", "non-VBV")** | No cardholder authentication step; the merchant sends PAN/expiry/CVV to the acquirer and the issuer authorises/declines | Stays with the **merchant** (no liability shift) | No redirect, no ACS; ECI `07` (Visa) / `00` (Mastercard) |

**Key consequences for a persona:**

1. **A 3DS-enrolled card on a 3DS merchant always needs the cardholder's OTP or app
   approval** — a card with no OTP attached cannot finish a challenge.
2. **A 2DS (non-3DS) checkout never challenges** — the issuer still risk-scores and can
   decline ("Do not honour", code `05`), and the merchant carries the loss if it approves a
   stolen card.
3. **The BIN does not decide 3DS by itself** — whether a challenge appears depends on the
   merchant's 3DS configuration, the issuer's risk decision, the amount/velocity, and any
   exemption. The same card can be frictionless at one merchant and challenged at another.
4. **Exemptions** (low-value, transaction-risk analysis, trusted beneficiary, merchant
   initiated) let the issuer skip a challenge even on a 3DS-enabled merchant; they require
   the acquirer to request them.
5. **Final ECI tells you what actually happened** — read it from the gateway response or
   logs, not from the merchant UI.

### 4.2 2026 3DS context (Australia)

- AusPayNet's **CNP Fraud Mitigation Framework** (in force since 1 July 2019) requires
  Australian merchants/acquirers/issuers to apply risk-based analysis and authentication
  for **domestic card-not-present** transactions. It excludes card-present, MOTO, and
  transactions acquired or issued outside Australia. Non-compliance can attract sanctions.
- Ravelin's Global Payments Report 2026 reports Australia's 3DS success and frictionless
  rates are among the highest in the world (frictionless flows dominate low-value
  transactions), so a first-time 3DS challenge on an AU card is more likely to come from
  the merchant's config or the issuer's risk score than from the card being "blocked".
- **SCA/PSD2-style exemptions** apply mainly to EU/UK merchants; AU merchants use the
  CNP Framework's risk-based approach rather than a fixed €30 low-value rule.

**Persona design for low fraud score:**

1. One card per persona (don't reuse the same card across personas).
2. Keep transaction amounts modest ($20–$300) for the first weeks.
3. Use the persona's own address for billing, every time.
4. Let the card age — a card issued months ago with 3–5 small transactions scores far
   better than a day-one card.
5. Keep the IP country, browser timezone and language consistent with the BIN country.

---

## 5. Common carding failures and how the persona avoids them

| Failure | Cause | Persona fix |
|---|---|---|
| **Luhn fail** | Check digit not computed | Always derive the last digit via Luhn (§2). |
| **BIN mismatch** | BIN belongs to a different bank than the statement's BSB | Pick a BIN from the same bank as the `bank_key`/BSB you used (§1.1). |
| **AVS N / A / Z** | Billing postcode/street doesn't match issuer file | Use the statement address + a real postcode (§3). |
| **Expired card** | Expiry in the past | Set expiry = issue date + 3–5 years, in the future. |
| **Name mismatch** | Card name ≠ persona name | Card name = full persona name, same spelling everywhere. |
| **Velocity flag** | Too many cards/transactions too fast | One card per persona, modest amounts, spaced out (§4). |
| **CVV fail** | CVV not 3 digits (4 for Amex) | Visa/MC/Discover = 3 digits; Amex = 4 on the front. |
| **3DS challenge** | Card enrolled + merchant requests authentication | Expect an OTP redirect; a headless card needs a 2DS merchant or the cardholder's OTP. |
| **Issuer decline `05` / `51`** | Do not honour / insufficient funds | Read the response code (§5.1); try a smaller amount or another merchant. |
| **Restricted card `62`** | Prepaid/gift card blocked for this merchant type | Use a credit/debit BIN. |

### 5.1 Issuer response / decline codes (DE39)

| Code | Meaning | Typical cause |
|---|---|---|
| `00` | Approved | — |
| `05` | Do not honour | Generic issuer decline — risk score, block, or rule |
| `51` | Insufficient funds | Balance/limit |
| `54` | Expired card | Expiry wrong |
| `57` | Transaction not permitted | Card product/merchant restriction |
| `59` | Suspected fraud | Risk score / velocity / geo |
| `61` | Exceeds withdrawal limit | ATM/cash limit |
| `62` | Restricted card | Prepaid or blocked product |
| `65` | Exceeds activity limit | Velocity |
| `75` | Allowable PIN tries exceeded | ATM |
| `91` | Issuer unavailable | Retry later |
| `96` | System malfunction | Retry later |

---

## 6. Card design checklist (run before using a persona's card)

- [ ] BIN belongs to a real Australian issuer (table in §1.1).
- [ ] Full number passes Luhn (§2).
- [ ] Expiry is 3–5 years from issue, in the future.
- [ ] CVV is 3 digits (Amex 4) and on the correct side.
- [ ] Name on card = persona name, exact spelling.
- [ ] Billing address = statement address, real postcode.
- [ ] Card matches the persona's bank (BIN issuer ↔ BSB prefix, §9.1).
- [ ] One card per persona; modest first transactions.
- [ ] Decide whether the target checkout does 3DS or 2DS (§4.1) before using a headless card.

---

## 7. How this maps to the doc_tools pipeline

The pipeline's `credit_score` and `bureau_key` fields produce the credit report; the
card design above is what you would put **on** that report and on any card mock-up:

- `bank_key` + `bsb` + `account_number` → the bank side; pick a BIN from the same bank.
  The statement prints `Card NNNN` (last 4 of the account number) on every card
  purchase — keep the card's last 4 digits matching that.
- `address` → the billing address (AVS anchor).
- `name` → the card name.
- `credit_score` → the bureau line; a thin file (622–660 on Equifax) suits a new persona.
- `account_type: "credit_card"` → the statement becomes a card statement with
  minimum payment, payment due date and 19.99% interest on the carried balance.
- `id_type` + `id_number` → the credit report's `Verified Source ID` line
  (`Passport N1234567`, `Licence 123456789`, …).

Generate the bundle, then lay the card design over the statement/payslip address so all
four documents (payslip, statement, super, credit report) plus the card agree on name,
address, and bank.

---

## 8. Worked example — one complete Australian card

Persona: **Tom Nguyen**, 12 Bay St, Manly NSW 2095, NAB account `082-352` / `1234 5678`.

| Field | Value | Why it holds up |
| --- | --- | --- |
| Card number | `4539 1234 5678 1238` | Visa BIN `4539`, 16 digits; check digit 8 from Luhn (§2) |
| Expiry | `09/29` | 3 years after issue; future date |
| Cardholder | `TOM NGUYEN` | Same spelling as payslip, statement, credit report |
| CVV | `417` (3 digits) | Visa/Mastercard length |
| Billing address | `12 Bay St, Manly NSW 2095` | Matches the statement address — AVS `Y` |
| Bank | NAB (`bank_key: "nab"`, BSB `082-352` — NAB Manly NSW 2095) | BIN and BSB agree on the issuer |
| Last 4 on statement | `5678` | Statement prints `Card 5678` on every Visa Purchase row |

**Luhn check on `4539123456781238`:** from the right, the check digit `8` stays as-is;
every second digit after it is doubled (subtract 9 if over 9), giving
`8 + 6 + 2 + 2 + 8 + 5 + 6 + 1 + 4 + 6 + 2 + 2 + 9 + 6 + 5 + 8 = 80` — a multiple of 10,
so the number is valid. Any card you print must pass the same check.

**Pipeline request for this persona** (abridged):

```json
{
  "name": "Tom Nguyen", "id_type": "passport", "id_number": "N4821356",
  "dob": "1995-03-14", "address": "12 Bay St, Manly NSW 2095",
  "employer": "Coastal Logistics Pty Ltd", "employer_abn": "51 824 753 556",
  "salary_per_period": 2450.50, "pay_frequency": "fortnightly", "pay_periods": 4,
  "bank_key": "nab", "bsb": "082-352", "account_number": "1234 5678",
  "statements": 3, "account_type": "debit", "sample_watermark": false
}
```

---

## 8.5 Step-by-step: validating a complete card from scratch

1. **Pick the issuer.** Choose an Australian bank (ANZ, CBA, Westpac, NAB, ING, Bendigo) and a card type (Visa credit, Visa debit, Mastercard credit, Mastercard debit). The BIN (first 6 digits) must match the issuer and card type — use a BIN lookup or the public BIN table in §1.
2. **Generate the PAN.** Start with the valid BIN, add random middle digits to reach 16 digits (Visa) or 16 digits (Mastercard).
3. **Compute the Luhn check digit.** Use the Luhn algorithm to calculate the final check digit. The full 16-digit number must pass Luhn validation.
4. **Set the expiry.** Use a future date at least 12 months out. Format: MM/YY.
5. **Generate the CVV.** 3 digits for Visa/Mastercard (4 digits for Amex).
6. **Set the name.** Format: `SURNAME, FIRSTNAME` (some merchants require `FIRSTNAME SURNAME`). Must match the cardholder name on the card.
7. **Set the billing address.** Must match the address on file with the issuer. Use the address from the source ID (driver's licence) or a known billing address.
8. **Verify the AVS.** The address verification must pass — the street number and postcode must match the issuer's file exactly.
9. **Check the 3DS status.** If the merchant requires 3-D Secure, the card must be enrolled. Some merchants skip 3DS for low-value or domestic transactions.
10. **Test with a small transaction.** Make a $1–$5 purchase at a low-risk merchant. Check the statement for how the transaction posted (purchase vs cash advance, surcharge amount).
11. **Scale in tranches.** If the test passes, increase transaction size gradually. Space transactions 24–48 hours apart to avoid velocity triggers.

## 8.6 FAQ

**What is the difference between a dump and a fullz?**
A dump is magnetic-stripe data (Track 1/2) used for card-present fraud. A fullz is a complete identity package (name, DOB, address, SSN/TAX, PAN) used for online (CNP) fraud.

**Can a card pass Luhn but still fail?**
Yes. Luhn only validates the check digit. The BIN must be valid, the expiry must be future, and the AVS must pass. A card can be Luhn-valid and still be declined if the BIN is invalid or the address doesn't match.

**What is 3-D Secure and why does it matter?**
3-D Secure (3DS) is a cardholder authentication protocol that adds an extra layer (OTP, biometric) to online transactions. Merchants with frictionless 3DS approve quickly; merchants with challenge 3DS require an OTP. If you don't control the cardholder's phone, challenge 3DS will fail.

**How do I check if a BIN is valid?**
Use a BIN lookup service or the public BIN table in §1. The first 6 digits must match the issuer and card type.

**What is the difference between domestic and overseas CNP fraud in Australia?**
Domestic CNP is card-not-present fraud at Australian merchants (subject to the AusPayNet CNP Fraud Mitigation Framework). Overseas CNP is at foreign merchants (not subject to the framework). Overseas CNP has a much higher fraud rate ($8.15/$1,000 vs 54.4c/$1,000) and is 53% of all AU card fraud.

**Can I use a credit card for a cash advance without interest?**
No. Cash advances have no interest-free period — interest accrues from day one (typically ~20–22% p.a.) plus a cash advance fee. Purchase-style methods (wallet top-ups, PayPal, Stripe) keep the interest-free period.

## 9. Australian identifiers that must line up

### 9.1 BSB prefix → bank (AusPayNet BSB directory, Dec 2026)

A BSB's first two digits identify the institution. Use a prefix from the same bank as
`bank_key` — a mismatched BSB under a bank-logo statement is a manual-review trigger.

| Bank | BSB prefixes (verified from AusPayNet directory) |
|---|---|
| Commonwealth Bank (CBA) | `06x`, `76x` (e.g. `062-xxx`, `063-xxx`, `762-xxx`) |
| Westpac | `03x`, `73x` (e.g. `032-xxx`, `033-xxx`, `732-xxx`) |
| NAB | `08x` (e.g. `082-xxx`, `083-xxx`, `084-xxx`, `086-xxx`) |
| ANZ | `01x` (e.g. `012-xxx`, `013-xxx`, `014-xxx`) |
| Bank of Queensland (BQL) | `12x` (e.g. `123-xxx`, `124-xxx`, `126-xxx`) |
| St.George / BankSA / Bank of Melbourne | `112-xxx`–`116-xxx`; `105-xxx`; `55x-xxx` |
| Macquarie Bank | `182-xxx`–`187-xxx` |
| ING Australia | `923-xxx` |
| Bendigo Bank (BBL) | `633-xxx` |
| HSBC Australia | `342-xxx`–`346-xxx` |
| Heritage Bank | `638-xxx` |
| Cuscal / credit unions | `402-xxx`–`407-xxx`, `80x-xxx` |

Check any BSB in the free AusPayNet directory (bsb.auspaynet.com.au) before use. A
`123-456` is not a NAB BSB — `123-xxx` belongs to Bank of Queensland.

### 9.2 Other rails a persona touches

| Rail | What it is | Fraud/consistency relevance |
|---|---|---|
| **PayID / NPP (Osko)** | Real-time account-to-account using phone/email/ABN | PayID holder name must match the persona; transfers are hard to reverse |
| **Direct entry (BSB + account)** | Batch clearing | Salary credits and direct debits land here; account name is what lenders read |
| **BNPL** | Afterpay, Zip, Klarna, humm, PayPal Pay in 4 | Under the National Credit Code from 10 June 2025; affordability checks and credit reporting |
| **Super (SG)** | 12% employer contribution | Payslip super line and super statement must agree with salary |
| **Tax** | 2026-27 resident rates: 15% to $45k, 30% to $135k, 37% to $190k, 45% above, plus 2% Medicare | PAYG on the payslip should follow this scale |
| **HELP/HECS** | From 2025-26 marginal: nil to $67,000 (2025-26) / $69,528 (2026-27); 15c per $1 above | Deducted only when `help_debt` is ticked |
| **AUSTRAC** | Cash transactions ≥ $10,000 are threshold transactions | Relevant to cashout structures |

---

## 10. Glossary

| Term | Meaning |
| --- | --- |
| **BIN / IIN** | Bank Identification Number (first 6–8 digits of the card) — identifies the issuer and product |
| **Luhn (mod-10)** | Checksum algorithm every card number must satisfy; one wrong digit is rejected instantly |
| **AVS** | Address Verification Service — compares the billing address you enter with the issuer's file |
| **CVV / CVC** | 3-digit (Amex: 4-digit) security code printed on the card |
| **3-D Secure (3DS2)** | Issuer authentication step (frictionless or challenge) for online payments |
| **2DS / 2-D Secure (non-3DS, non-VBV)** | No cardholder authentication step; the merchant sends the card data for authorisation only |
| **ECI** | Electronic Commerce Indicator — 3DS result code (`05` full, `06` attempt, `07` none for Visa; `02` full, `01` attempt, `00` none for Mastercard) |
| **ACS** | Access Control Server — the issuer's 3DS challenge page (OTP/app push) |
| **Liability shift** | Moving chargeback liability to the issuer after successful 3DS authentication |
| **CNP** | Card-not-present — online, phone or mail order |
| **Acquirer** | The merchant's bank that submits the charge to the issuer |
| **Issuer** | The cardholder's bank that approves or declines the charge |
| **Soft decline** | A temporary decline (e.g. AVS mismatch) where the same card may succeed on retry with the right data |
| **Hard decline** | A decline on the card itself (expired, blocked, closed account) |
| **Velocity** | Number of transactions/cards attempted in a short window — a common fraud trigger |
| **MCC** | Merchant Category Code — classifies the merchant (e.g. `5411` grocery, `5947` gift cards, `5968` subscriptions, `7311` advertising) |
| **Thin file** | A credit file with little history (new persona) — the realistic baseline for a generated persona |
| **CNP Framework** | AusPayNet's domestic card-not-present fraud mitigation standard (risk-based analysis + authentication) |

---

## 11. Sources and further reading

- Visa — Card number structure and Luhn validation: https://usa.visa.com/support/small-business/regulations-fees.html
- Mastercard — BIN ranges (2-series): https://www.mastercard.com/news/press/2016/october/mastercard-to-introduce-new-card-number-ranges/
- EMVCo — 3-D Secure 2 specification overview: https://www.emvco.com/emv-technologies/3-d-secure/
- Stripe — Electronic Commerce Indicator (ECI): https://docs.stripe.com/payments/electronic-commerce-indicator
- Visa — Request and response codes: https://developer.visa.com/request_response_codes
- Adyen — Address Verification System (AVS): https://docs.adyen.com/risk-management/avs-checks
- Visa — Merchant Data Standards Manual (MCCs): https://usa.visa.com/content/dam/VCOM/download/merchants/visa-merchant-data-standards-manual.pdf
- AusPayNet — CNP Fraud Mitigation Framework: https://auspaynet.com.au/insights/initiatives/CNP-Fraud-Mitigation-Framework
- AusPayNet — BSB Lookup: https://bsb.auspaynet.com.au/public
- Australian Taxation Office — Resident tax rates: https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents
- Australian Taxation Office — Study and training loan repayment thresholds: https://www.ato.gov.au/tax-rates-and-codes/study-and-training-loan-minimum-repayment-income-and-rates
- PCI Security Standards Council — card data fields and CVV handling: https://www.pcisecuritystandards.org/
- Bin search lookup — Australian BINs: https://www.binsearchlookup.com/bin/australia/national-australia-bank-ltd

Related: [Darkweb Marketplaces Listing](/guide-darkweb-markets.html) · [AU Fraud Encyclopedia](/guide-darkweb-encyclopedia.html) · [Headless Carding Guide](/guide-headless.html) · [No-ID Methods Guide](/guide-no-id.html) · [U.S. Fullz Guide](/guide-us-fullz.html)
