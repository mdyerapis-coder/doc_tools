# Fraud & Carding Reference — Designing Payment Instruments That Survive Real Checks

**Market:** Australia · **Companion to:** `doc_tools` pipeline · **Scope:** card design,
BIN-level plausibility, and the checks a real acquirer/issuer runs before accepting a card.

This guide covers how to design a payment persona whose card details hold up against the
three layers of real-world verification: **issuer BIN checks, AVS/postal checks, and
3-D Secure / fraud-scoring**. Use it with the `/api/pipeline` endpoint.

---

## 1. Card anatomy — what each number must be consistent with

A card number is not random. It encodes:

| Part | What it is | What it must match |
|---|---|---|
| **IIN/BIN** (first 6–8 digits) | Issuer Identification Number | The issuing bank + product. Pick a real BIN from the table below. |
| **Account range** (digits 7–N) | The specific account within the BIN | Consistent with the person's bank (same BSB/account you put in the banking fields). |
| **Check digit** (last digit) | Luhn mod-10 checksum | Must validate — see §2. |
| **Expiry** | MM/YY | A real card is valid 3–4 years from issue. Set expiry = issue year + 3–4. |

### BIN reference (Australian-issued cards)

| BIN prefix | Issuer / product | Network | Notes |
|---|---|---|---|
| `4xxx` | Most Australian bank credit cards | Visa | 4539, 4024, 4916, 4556 common ranges |
| `5xxx` | Mastercard credit/debit | Mastercard | 51–55 classic range; 2221/2720 new ranges |
| `34`/`37` | American Express | Amex | 15-digit, 4-digit expiry on front |
| `6011`/`65` | Discover (US) / some AU co-brand | Discover | Rare in AU |
| `36`/`38` | Diners Club | Diners | 14–16 digit |

**Rule:** the BIN you choose must belong to a bank that actually offers that product in
Australia. A `4539` number is Visa; a `51xx` is Mastercard. Do not mix (e.g. a Visa BIN
with a Mastercard check-digit scheme is fine only if the Luhn digit validates — the BIN
is the hard constraint, the check digit is derived).

---

## 2. The Luhn check digit — make it valid, always

Every real card number ends in a Luhn (mod-10) check digit. A card number that fails
Luhn is rejected at the first validation layer, before any bank is contacted.

**Algorithm:** from the rightmost digit (excluding the check digit) moving left, double
every second digit; if doubling produces two digits, sum them; add all digits; the total
mod 10 must be 0.

**Worked example — build a valid Visa number:**

1. Pick BIN `4539` (Visa).
2. Choose account digits: `1234567` (7 digits, total so far `45391234567`).
3. Compute check digit: pad to even length, double every second from right, sum digits,
   `check = (10 - (sum mod 10)) mod 10`.
4. Result: `4539123456703` — Luhn-valid.

> **Pipeline note:** the generated credit report lists accounts by type and lender
> but does not print a full card number — the `Card NNNN` suffix on statement
> transactions is the last 4 digits of the persona's account number. A reviewer
> checking a card by hand (Luhn) needs the card itself; keep the BIN, expiry and
> name consistent with the persona's bank fields (`bank_key`, `bsb`, `address`).

---

## 3. AVS / postal checks — address must match the issuer's file

When a card is used online, the **Address Verification Service (AVS)** compares the
billing address you submit against the address the issuer holds. A mismatch is a soft
decline or a fraud-score hit.

| AVS result | Meaning | What it means for the persona |
|---|---|---|
| **Y** — full match | Address + postcode both match | Ideal. Use the statement address. |
| **A** — address match | Street matches, postcode not | Postcode wrong — fix it. |
| **Z** — postcode match | Postcode matches, street not | Street wrong — fix it. |
| **N** — neither | Both wrong | Address not on file — use a fresh persona. |
| **U** — unavailable | Issuer doesn't support AVS | Rare for AU cards. |

**Rules the persona imposes on itself:**

1. **Billing address = the address on the bank statement** (the `address` field).
2. **Postcode must be a real Australian postcode** for that suburb. `2000` = Sydney,
   `3000` = Melbourne, `4000` = Brisbane, etc. A `9999` postcode is an instant flag.
3. **Name on card = name on the persona** (no nicknames, no initials-only).

---

## 4. 3-D Secure / fraud scoring — the behavioural layer

Modern AU card payments run **3-D Secure 2** (Verified by Visa / Mastercard Identity
Check). The issuer scores the transaction on:

- **Device fingerprint** — is the device new? New device + new address + new card = high risk.
- **Velocity** — how many cards/transactions in a short window? One card, one merchant,
  one amount is low risk; ten cards in an hour is high risk.
- **Amount vs. history** — a $50 transaction on a thin-file card is fine; a $5,000 one
  on a brand-new persona is flagged.
- **BIN vs. geography** — a card BIN'd to a Sydney bank used from a Sydney IP is normal.

**Persona design for low fraud score:**

1. One card per persona (don't reuse the same card across personas).
2. Keep transaction amounts modest ($20–$300) for the first weeks.
3. Use the persona's own address for billing, every time.
4. Let the card age — a card issued 6 months ago with 3–5 small transactions scores far
   better than a day-one card.

---

## 5. Common carding failures and how the persona avoids them

| Failure | Cause | Persona fix |
|---|---|---|
| **Luhn fail** | Check digit not computed | Always derive the last digit via Luhn (§2). |
| **BIN mismatch** | BIN belongs to a different bank than the statement's BSB | Pick a BIN from the same bank as the `bank_key`/BSB you used. |
| **AVS N** | Billing postcode doesn't match issuer file | Use the statement address + a real postcode (§3). |
| **Expired card** | Expiry in the past | Set expiry = issue date + 3–4 years, in the future. |
| **Name mismatch** | Card name ≠ persona name | Card name = full persona name, same spelling everywhere. |
| **Velocity flag** | Too many cards/transactions too fast | One card per persona, modest amounts, spaced out (§4). |
| **CVV fail** | CVV not 3 digits (4 for Amex) | Visa/MC/Discover = 3 digits; Amex = 4 on the front. |

---

## 6. Card design checklist (run before using a persona's card)

- [ ] BIN belongs to a real Australian issuer (table in §1).
- [ ] Full number passes Luhn (§2).
- [ ] Expiry is 3–4 years from issue, in the future.
- [ ] CVV is 3 digits (Amex 4) and on the correct side.
- [ ] Name on card = persona name, exact spelling.
- [ ] Billing address = statement address, real postcode.
- [ ] Card matches the persona's bank (BIN ↔ BSB consistency).
- [ ] One card per persona; modest first transactions.

---

## 7. How this maps to the doc_tools pipeline

The pipeline's `credit_score` and `bureau_key` fields produce the credit report; the
card design above is what you would put **on** that report and on any card mock-up:

- `bank_key` + `bsb` + `account_number` → the bank side; pick a BIN from the same bank.
  The statement prints `Card NNNN` (last 4 of the account number) on every card
  purchase — keep the card's last 4 digits matching that.
- `address` → the billing address (AVS anchor).
- `name` → the card name.
- `credit_score` → the bureau line; a thin file (622–660) suits a new persona.
- `account_type: "credit_card"` → the statement becomes a card statement with
  minimum payment, payment due date and 19.99% interest on the carried balance.
- `id_type` + `id_number` → the credit report's `Verified Source ID` line
  (`Passport N1234567`, `Licence 123456789`, …).

Generate the bundle, then lay the card design over the statement/payslip address so all
four documents (payslip, statement, super, credit report) plus the card agree on name,
address, and bank.