# No-ID Methods — Card Number Only (No Photo Upload, No Digital ID)

**Market:** Australia · **Companion to:** `doc_tools` pipeline · **Scope:** ways to open a BNPL account or pay online by **typing numbers only** — card PAN, ID document number, DOB, mobile, email — with **no photo of an ID, no scan, no selfie and no digital-ID app**.

"No ID required" is three different gates. Most confusion comes from mixing them:

| Gate | What you provide | Photo / upload? | Where it applies |
|---|---|---|---|
| **Card checkout** | PAN, expiry, CVV, sometimes billing postcode | No | Gift cards, app-store credit, subscriptions, 2DS/non-3DS checkouts |
| **Identity number match (DVS)** | Document number + name + DOB | **No** | BNPL and finance sign-ups that verify against government records |
| **Photo / biometric check** | Scan or photo of licence/passport, selfie/liveness | **Yes** | Higher-assurance BNPL flows (Zip biometrics, Klarna app), manual reviews |

This guide covers the first two only: everything is typed as numbers or plain text. Beyond BNPL it lists **DVS-only providers** (§3.1), telco Schedule 1 methods (§3.2), card-number-only checkouts (§4), no-KYC cards (§5) and other number identifiers (§6).

---

## 1. Quick-fit summary — BNPL and card checkouts

| Method | What you type | Photo upload | Guaranteed numbers-only? | Notes |
|---|---|---|---|---|
| **Zip Pay** | Email, AU mobile, driver licence **or** AU passport number + name + DOB | No on the DVS path; Zip can switch to OCR Labs **biometric** verification | No — biometric may be forced | 2026 Finflags report: licence/passport/proof-of-age number goes to DVS. Zip help: facial recognition via OCR Labs, or verified PayPal/bank alternative |
| **Afterpay (Pay in 4)** | Email, AU mobile, AU bank card, ID number (driver licence, Medicare or passport) | No on the standard DVS path; a copy of ID may be requested if verification fails | Usually — DVS number match | Mandatory ID verification; DVS named in Afterpay's privacy policy |
| **humm** | Email, mobile, AU driver licence or passport number, income/expenses, debit card or bank account | No biometric documented | Usually — DVS number match | Some merchants accept Medicare + secondary ID (veteran/pensioner card) |
| **Klarna AU** | Email/phone, or bank login, or licence/passport/Medicare number | **Yes** — app asks for a selfie and a scan of photo ID | No | Treat Klarna as photo-gated when the app asks; alternatives are OTP or bank login |
| **PayPal Pay in 4** | PayPal login | No at checkout, **but** the PayPal account itself needed KYC setup | No (account gate) | Not a no-ID method if you are creating the PayPal account from scratch |
| **Gift-card / app-credit / 2DS checkout** | Card PAN, expiry, CVV; optional postcode | No — and **no ID at all** | Yes — no identity gate | See [Headless Carding Guide](/guide-headless.html) §4.6 and §5 |
| **Telstra / Boost Mobile prepaid** | Driver licence, passport or Medicare **number** via DVS (or ConnectID / card authorisation) | No on DVS path | Usually — DVS number match | Schedule 1 methods; see §3.1 and §3.2 |
| **ALDI Mobile prepaid** | Card/PayPal recharge (primary) or DVS document number (secondary) | No | Yes — numbers-only | Card must be debit/credit, not prepaid; see §3.2 |
| **EnergyAustralia account** | Name, DOB, ID details — DVS match | No on DVS path | Usually | DVS participation agreement; see §3.1 |
| **USI / myID** | Passport, licence or Medicare number | No | Yes | myID photo verification is a separate step |
| **Micro-deposit bank link** | BSB + account number, then deposit amounts | No | Yes — no identity check | Proves account control only; see §6.1 |
| **ANZ credit card** | Two of: driver licence, Medicare, passport, visa — document numbers; DLCN mandatory | No on online ID check | Usually — electronic match | Hard credit check still applies; see §3.3 |
| **CommBank / Coles / Qudos credit cards** | Licence or passport details in-app/form; electronic verification | No in base flow | Usually | Credit check + income docs; see §3.3 |

---

## 2. BNPL with numbers-only ID (detail)

### 2.1 Zip Pay

What the flow takes (reported 2026, confirm at sign-up):

- Email address.
- Australian mobile number (SMS verification — a number, not a document).
- Australian **driver licence** or **Australian passport** number, plus name and date of birth.
- The ID number is checked through the **Document Verification Service (DVS)** — a government 1:1 match, no image.

Caveats:

- Zip's own help centre describes **biometric verification via OCR Labs** — a photo of a government photo ID plus a face video. If Zip forces that step, the application is no longer numbers-only.
- Zip's Pay alternative is a **verified PayPal or bank account** in your name — that skips the biometric only if you already have one.
- Zip customer service (2026) says **only an Australian driver licence or Australian passport** is accepted — a proof-of-age or Medicare card has been refused. Treat those as not accepted for Zip.
- Needs a job and regular income, a good credit history, and a credit check (Zip Pay is regulated credit since June 2025).

### 2.2 Afterpay (Pay in 4)

What the flow takes:

- Email address and verifiable Australian mobile number.
- Australian bank-issued debit or credit card for repayments.
- ID verification: driver licence, Medicare card or passport. Afterpay's privacy policy names the **DVS** (and government record holders) for identity matching, and its terms reserve the right to verify identity for AML/CTF.
- If the automated verification fails, Afterpay support "may ask you to provide a copy of your ID" — that is the fallback, not the base flow.

Caveats:

- Pay Monthly is a different product: it runs a **hard credit check through Experian** — still numbers, but it leaves an enquiry.
- Afterpay says verification is mandatory and passing it does not guarantee approval.
- The base flow is numbers-based; the photo-copy step only appears when DVS fails.

### 2.3 humm

What the flow takes:

- Email address, mobile number.
- **Australian driver's licence or Australian passport**; some merchants accept **Medicare plus secondary ID** (veteran's card, pensioner's card).
- Proof of income; details of expenses, credit cards or loans; debit card or bank account.
- Identity is matched against government records (DVS-class check) — no selfie flow documented by humm.

Caveats:

- humm runs a credit check, not just an ID check.
- Income verification defaults to Bank Statements Online (illion BSO) with manual PDF upload as fallback — that is document upload for **income**, not for ID.
- Limits start small and grow with repayment history.

### 2.4 Klarna AU — usually photo-gated

Klarna's own help page lists the ways it may verify:

- email one-time code, phone one-time code, bank login, **or a selfie plus a photo-ID scan in the app**.

If Klarna asks for the selfie/scan, it is not a numbers-only method. Use Zip/Afterpay/humm first; use Klarna only if the flow offers email/mobile/bank verification.

---

## 3. Exact numbers a DVS check compares

A 1:1 DVS match compares the document number and biographic fields with the issuing agency's record. Have these exact values ready; even one mismatch fails the check.

| Document | Fields typically required | Source |
|---|---|---|
| **Australian driver licence** | State/territory of issue; licence **number**; card number (where issued); surname; given name(s); date of birth | Service NSW document examples; Business Victoria DVS guide; USI DVS list |
| **Australian passport** | Family name; given name(s); date of birth; gender; **document number** (expiry where asked) | USI "Verifying your identity" DVS fields |
| **Medicare card** | Medicare card **number**; individual reference number (IRN); name; date of birth; expiry | Services Australia / DVS guidance |
| **Proof of age card** | Card number; name; date of birth | State proof-of-age card record (accepted by some BNPL, not Zip) |

Rules for entering them:

1. **Exact spelling** — the DVS matches hyphens and apostrophes in names; copy the name from the document exactly. Put middle names where asked.
2. **One issuer, one document** — do not mix a licence number with a different name or DOB.
3. **Same identity everywhere** — the name/DOB/address on the BNPL application must match the card, bank account and any statements submitted.
4. **State of issue matters** for a licence — a NSW licence number is not valid as a VIC licence.
5. **No images needed** — DVS is a data match; the provider only needs an image if it escalates to biometrics or manual review.

### What is *not* DVS

- **100-point ID checks** at banks and telcos are a points checklist over document types; they may be done by number entry or by upload.
- **Biometric / OCR labs** (Zip, Klarna app) capture the document image and face — that is the photo gate.
- **Digital ID** (ConnectID / myID / myVicRoads) shares verified attributes from a government app — no photo upload, but requires the app and the document; see [myVicRoads guide](/guide-myvicroads.html) and [per-provider guide](/guide-applications.html).

### 3.1 DVS-only providers (numbers, no photo)

Providers that publicly document a **Document Verification Service** match (document number + biographic data against the issuing agency's record) — the flow is numbers-only unless it escalates.

| Provider | Where the DVS check applies | Numbers you type | Photo / biometric? |
|---|---|---|---|
| **Telstra** | Prepaid mobile activation and identity checks; uses verification partners (e.g. GBG) to reach DVS | Name, DOB, and a driver licence / passport / Medicare number | No on the DVS path; in-store checks can sight documents |
| **Boost Mobile (Telstra network)** | Prepaid SIM/eSIM activation online | Driver licence, AU or international passport, Medicare card; or ConnectID | Online ID entry; in-store may sight |
| **ALDI Mobile** | Prepaid activation — **DVS is the secondary method** after a successful card/PayPal recharge | Full name, address, contact, DOB, and a driver licence / Medicare / passport number | No |
| **EnergyAustralia** | Online energy account application — DVS participation agreement | Name, DOB and ID details (driver licence/passport/Medicare) | No on the online DVS path |
| **USI (Unique Student Identifier)** | Creating a USI — DVS check against passport / driver licence / Medicare | Document number, name, DOB | No |
| **myID (Digital ID app)** | Building a Digital ID — DVS match for licence/passport/Medicare | Licence: state, licence number, card number, name, DOB; passport: name, DOB, gender, number | Photo verification is a **separate** step to reach Strong strength |
| **Afterpay / humm / Zip Pay** | BNPL sign-up (see §2) | Licence / passport / Medicare number | Afterpay/humm: no; Zip: OCR Labs biometric may be forced |
| **myGov / Centrelink linking** | Linking Centrelink to myGov | CRN + identity questions (payment history, bank details) | No |

### 3.3 Credit cards and lines of credit — DVS/electronic verification (numbers only)

Card issuers are required under AML/CTF to verify identity, and the mainstream banks do it by an **electronic 1:1 match** against government records — document number, name, DOB. No photo upload in the base flow; a photo/scan only appears if the match fails or the customer is in a branch.

| Issuer / product | ID flow | What you type | Photo / scan? |
|---|---|---|---|
| **ANZ credit card** (and deposit accounts, personal loans) | **Online ID check** — enter details of **any two** of: Australian driver licence, Medicare card, Australian passport, Australian visa. Confirms against "registered external agencies". Reference number sent by SMS/email | Two document numbers + name + DOB; **Driver Licence Card Number (DLCN) is mandatory** for a licence | No — numbers only. Branch/other ID only if the match fails |
| **CommBank credit card** (new customer) | ID check in the CommBank app / NetBank — "provide **one** of: Australian driver's licence, Passport" | Licence or passport details in-app | In-app check; branch if it cannot be completed |
| **Coles Credit Card** | Application form — identity verified from licence/passport details | Australian driver's licence number, Australian passport or foreign passport (Flybuys number optional) | No — numbers/entry; documents (payslips/statements) only for income |
| **Qudos Bank credit card** | Electronic identity verification "through a third party provider" | Driver's licence or passport details | No — third-party electronic check |
| **Westpac** (accounts/cards) | Online verification via Westpac Online Banking; branch documents if online fails | ID details entered online | Online path no upload; branch path needs original/certified docs |
| **Afterpay Pay Monthly** | Existing Afterpay account + Experian hard check | Uses the Afterpay ID already verified | Same as Pay in 4 (§2.2) — no extra photo |
| **Credit24 Line of Credit** | Online application | Mobile, email, **driver's licence, Medicare or passport details**, plus 90-day bank statement via online banking | No photo ID documented; bank statement is a bank-feed/document step, not ID |
| **humm / Latitude / BNPL-style credit lines** | Same as BNPL (§2) | Licence/passport/Medicare number | Usually no; see §2 per provider |

**What is still required even when ID is numbers-only:**

- **A hard credit enquiry** — every credit card and line-of-credit application lodges one with Equifax/Experian (visible up to 5 years). ID numbers-only does not skip the credit check.
- **Income evidence** — payslips and/or bank statements; the card issuer may ask for PDF uploads for these. That is income verification, not ID.
- **Address and phone** — must match the bureau/statement; a mismatch sends the application to manual review (often a photo/upload request).
- **A visa check** — non-citizens must give a passport number so the issuer can confirm visa status (CommBank, ANZ).

**Lines of credit vs credit cards:** both are credit products and both run a credit check. "Line of credit" covers cards, overdrafts, BNPL credit accounts and lender facilities (e.g. Credit24, IMB personal line of credit); the ID gate is the same DVS/electronic match. The **no-credit-check** options remain prepaid cards and no-KYC virtual cards (§5), which are not lines of credit.

**How to tell a provider is DVS-only:** its privacy/identity page names the **Document Verification Service**, **DVS**, **IDMatch**, or a verification partner (GBG, Equifax, etc.) that does a 1:1 match; the sign-up asks for a **document number** field, not an upload widget.

**How to tell it is photo-gated:** the page says *scan*, *take a photo of your ID*, *selfie*, *liveness*, *facial recognition* (Zip/OCR Labs, Klarna app, bank apps).

### 3.2 Telco Schedule 1 — other numbers-only activation methods

Australian prepaid mobile activation must use a method in **Schedule 1 of the Prepaid Determination 2017**. Besides DVS, these are numbers/data-only:

| Schedule 1 method | What it needs | Numbers-only? |
|---|---|---|
| **Government online verification service (DVS)** | Document number, issuer, required dates matched to the agency record | Yes |
| **Real-time financial transaction** | A debit/credit card (not prepaid) or PayPal in the customer's name — a small authorisation returns a transaction code | Yes — card/PayPal numbers |
| **Time-delayed financial transaction** | Bank transfer from the customer's account; one service, temporarily activated, confirmed within two business days | Yes — BSB + account number |
| **Existing eligible prepaid account** | Account details for a service the provider already verified (no direct debit: service ≤ 24 months old, < 5 services activated this way) | Yes — account number |
| **White-listed email service** | Active `.edu.au` or `.gov.au` email address confirmed by a code | Yes — email + code |
| **Existing post-paid account** | Account details plus proof you hold it (e.g. password) | Yes |
| **Visual identity document check** | 1 category A or 2 category B documents shown (in store/video) | No — visual |
| **Government-accredited Digital ID** (since 16 Dec 2025) | Consent + verification through an accredited Digital ID provider (ConnectID etc.) | App-based, no upload |

Practical upshot: **ALDI Mobile** verifies a new prepaid activation first by a **real-time card/PayPal recharge**, falling back to **DVS by document number** — both numbers-only. Telstra/Boost accept **DVS by document number** or **ConnectID**. A `.edu.au`/`.gov.au` email is a numbers-only gate for some telco activations.

---

## 4. Card-number-only checkouts (no identity check at all)

If the goal is simply to pay with a card number and nothing else, BNPL is not required: many online checkouts only take the card fields.

What a numbers-only checkout looks like:

- Asks **PAN + expiry + CVV**, optional cardholder name, optional billing postcode.
- **No account, no email verification, no ID** — guest checkout.
- **2DS / non-3DS** — no OTP redirect; the card goes straight to authorisation.
- **AVS off** — no address match; or AVS accepts postcode only (`Z`/`P`).

Best categories for pure card-number entry:

| Category | Examples | Why it works |
|---|---|---|
| Gift cards / e-vouchers | AU retail e-gift cards, Giftz, Everyday Gift Cards | Code delivered by email; no shipping address |
| App-store credit | Apple, Google Play, Steam, PlayStation, Xbox, Nintendo eShop | Small denominations, no address |
| Prepaid mobile top-up | Optus, Telstra, Boost recharge | Instant digital, low AOV |
| Streaming / subscriptions | Netflix, Spotify, Disney+ | Small first charge; often no 3DS |
| Crypto on-ramps / exchanges | MoonPay, Banxa, Coinbase and similar | Often no 3DS on small amounts; BIN-dependent |

Worked flow:

1. Choose a merchant in the card's country (AU BIN → AU site, AUD, AU IP).
2. Add a digital item ≤ $50–$120.
3. Checkout as guest; type PAN, expiry, CVV.
4. If asked for a name, type any plausible name matching the card's country; if asked for a postcode, use one from that country.
5. If the page redirects to a bank/3DS page, this merchant is 3DS for that card — abandon and pick another.

Details on Luhn, AVS codes, 2DS detection, ECI values and decline codes are in the [Headless Carding Guide](/guide-headless.html) §2, §4.6, §5, §7 and §9.

---

## 5. No-KYC virtual cards and prepaid (number-only at purchase)

These issue a card number without asking for a passport or ID. They are funded with crypto, so the purchase is numbers-only; creating the card is an email/Telegram sign-up, not an identity check.

| Service | Sign-up | Funding | Card | Claimed terms (verify before relying) |
|---|---|---|---|---|
| **TrustVCC** | Email code or Telegram | USDT on TRON (TRC-20) | Prepaid Mastercard (Shopping) or Visa (Advertising) | "No KYC, no documents"; no verification at any top-up; identity confirmation optional for account recovery |
| **CardoraPay** | Email | Crypto | Australian reloadable virtual card | Marketed as a no-KYC Australian reloadable card (listing ~$123); verify current KYC threshold |
| **Bitsika** | Account | Crypto | Prepaid virtual card advertised for Australia | "No KYC needed to top up" (product page returned 404 on 2026-12-23 — verify) |
| **HodlGiftCards** | Email | Crypto | Virtual prepaid **Visa (AUD)** | Reseller/denominations; check fees and limits |

Why they are not bank cards:

- Prepaid BINs are often declined for **subscriptions/recurring** charges and some merchants block prepaid origin.
- No deposit insurance; balance risk sits with the issuer.
- Fees: issuance + top-up + FX + inactivity — read the fee schedule before loading.
- A card BIN still exposes the issuer country; keep IP/currency consistent.
- No-KYC status can change without notice — the provider sets the threshold.

Who accepts them: merchants that accept prepaid Visa/Mastercard online. Test with a small purchase before loading a large balance.

---

## 6. Other numbers-only identifiers (obscure but real)

These are identifiers a provider may accept as a *number* without an image. None of them is a universal ID; each works only where the provider's form asks for it.

| Identifier | Format | Where it is used | Notes |
|---|---|---|---|
| **Medicare number + IRN** | 10-digit Medicare number + 1-digit Individual Reference Number (IRN) | DVS checks, Medicare linking, some BNPL (Afterpay/humm), telco | IRN identifies the person on a shared card; expiry `MM/YYYY` (or `DD/MM/YYYY` for interim/reciprocal cards) |
| **Centrelink CRN** | 9 digits + letter, e.g. `123 456 789A` | myGov linking, Centrelink services, some lenders | Not a DVS document; used with identity questions (payment history, bank details) |
| **TFN** | 9 digits | Employer payroll, super, ATO, some lenders | Not an ID document; a TFN check is not a DVS match |
| **ABN** | 11 digits | Business/self-employed applications, invoicing | Business identifier, not a personal ID |
| **BSB + account number** | 6-digit BSB (`XXX-XXX`) + account number | Bank transfers, direct debit, micro-deposit verification, telco time-delayed activation | Validated against the AusPayNet BSB directory; not an identity check |
| **PayID** | Phone number, email, or ABN | Real-time payments (NPP/Osko) | Resolves to an account name; not an ID check |
| **Card PAN + expiry + CVV** | 16 digits (Amex 15) | Card checkouts | Luhn + BIN; see Headless guide §2 |
| **VIN / rego / policy number** | varies | Vehicle, insurance, toll accounts | Account-linking identifiers, not ID |
| **Student/education email** | `.edu.au` | Some telco/student activations | Schedule 1 white-listed email method |
| **myID document fields** | Licence: state, licence number, card number, name, DOB. Passport: name, DOB, gender, number | myID app | Photo verification is separate |

### 6.1 Micro-deposit / bank-number verification

Some payment platforms verify a bank account without any ID document:

1. You type **BSB + account number** (numbers only).
2. The platform sends **one or two small deposits** (cents) to the account.
3. You type the **amounts** back to confirm ownership.

This is account-ownership verification, not identity verification — it proves control of the account, not who you are. Examples: Pay.com.au "Get Paid" linking, payroll and direct-debit platforms. Prepaid cards generally cannot be used for the real-time financial transaction method.

### 6.2 Sign-up gates that look like ID but are numbers-only

- **Email one-time code** — a number, not a document.
- **SMS one-time code** to an Australian mobile — a number.
- **Bank login / Open Banking consent** — no photo, but you need online-banking credentials.
- **Card authorisation (real-time financial transaction)** — a small charge on a debit/credit card in your name; ALDI Mobile's primary method.
- **White-listed `.edu.au` / `.gov.au` email** — a code to an institutional address (telco Schedule 1).
- **Micro-deposit amounts** — bank account ownership.
- **myGov / Centrelink identity questions** — CRN + payment history + bank details, no photo.

---

## 7. Step-by-step: BNPL with only ID numbers

1. **Pick the provider** — 1st choice Afterpay (Pay in 4) or humm for Medicare acceptance; Zip Pay if you have an AU driver licence or passport and the flow stays on DVS.
2. **Prepare the identity numbers** — exact legal name, DOB, address, AU mobile, email, and the document numbers from §3.
3. **Start the sign-up in the app or web** — type the ID number when asked; the provider runs the DVS match.
4. **If a biometric prompt appears** — the provider has escalated to a photo/selfie gate. Stop and switch provider rather than uploading anything.
5. **Complete affordability** — income and expenses; if a bank feed is required, connect or use the provider's statement fallback (90 days debit-account statements showing income and expenses).
6. **Add a repayment card** — Australian debit or credit card in the same name.
7. **First purchase small** — limits grow with on-time repayment; a low first limit is normal.
8. **Pay on time** — since 10 June 2025 BNPL is under the National Credit Code; late fees and credit reporting apply.

### Provider comparison for numbers-only

| Provider | ID document accepted | DVS numbers-only | Biometric risk | Income check |
|---|---|---|---|---|
| **Afterpay** | Licence, Medicare, passport | Yes | Low (copy requested only if verification fails) | Credit check; Pay in 4 affordability |
| **humm** | Licence, passport; Medicare at some merchants | Yes | Low | Income + expenses; credit check |
| **Zip Pay** | AU driver licence or AU passport only | Reported | **High** — OCR Labs face + ID scan can be forced | Income + credit check |
| **Klarna** | Licence, passport, Medicare | Possible | **High** — app selfie + ID scan | Credit check |

---

## 7.5 FAQ

**What is the difference between DVS and photo ID?**
DVS (Document Verification Service) matches numbers you type (document number, name, DOB) against the issuer's database. Photo ID requires uploading a scan or selfie of the ID. DVS is numbers-only; photo ID is not.

**Can Afterpay Pay Monthly be used without a hard credit check?**
No. Pay Monthly requires an Experian hard check. Pay in 4 does not require a hard check but may require DVS verification (Medicare, passport, or licence number).

**Does Zip Pay require a photo of your ID?**
Zip's help centre says it can force biometric verification (OCR Labs: ID photo + face video), even though its 2026 Finflags submission says DVS. Confirm the live prompt at sign-up.

**Can I use a no-KYC virtual card for any purchase?**
No. No-KYC virtual cards (TrustVCC, CardoraPay, Bitsika) are typically restricted to specific merchants or categories. Check the card's terms before using it for a specific purchase.

**What is the difference between 2DS and 3DS?**
2DS (2-D Secure) is the older version of cardholder authentication (usually a simple OTP). 3DS (3-D Secure) is the current version with more sophisticated authentication. Some merchants still use 2DS; others use 3DS. Non-VBV (Verified by Visa) checkouts accept cards without either.

**Can I use a BNPL account without providing an ID number?**
Some BNPL providers (Afterpay Pay in 4, Klarna AU) may allow you to proceed without an ID number on the first transaction, but most will require DVS verification before approving a second or larger transaction.

## 7.6 Worked example — applying for Afterpay Pay in 4 with numbers-only ID

1. **Gather the numbers.** You need:
   - Full name (as on the ID)
   - Date of birth
   - Driver's licence number (or Medicare card number, or passport number)
   - Address
   - Phone number
   - Email address
2. **Go to afterpay.com.au.** Sign up with your email and phone.
3. **Enter your ID number.** Afterpay will ask for your driver's licence number (or Medicare, or passport). Type the number exactly — no spaces, no hyphens, no extra characters.
4. **Enter your name and DOB.** Match the name and DOB exactly as they appear on the ID.
5. **Verify.** Afterpay will check your details against the DVLA (for driver's licences) or Services Australia (for Medicare). If the numbers match, you're verified.
6. **First purchase.** Your first limit will be low (typically $100–$300). Make a small purchase at an Afterpay merchant to establish history.
7. **Limit increase.** After 4–8 successful payments, your limit will increase automatically.

**Key points:**
- The ID number must match the issuer's database exactly.
- The name and DOB must match the ID exactly.
- No photo upload required for the numbers-only path.
- If verification fails, Afterpay may ask for a photo of your ID.

## 8. Failure modes and fixes

| Symptom | Cause | Fix |
|---|---|---|
| **"We couldn't verify your identity"** | DVS mismatch — name spelling, DOB, doc number, state of issue | Re-enter exactly as on the document; check middle name handling |
| **Flow demands a photo / selfie** | Provider using biometric verification (Zip OCR Labs, Klarna app) | Switch provider; do not upload |
| **Medicare number rejected** | Provider only accepts licence/passport (Zip) | Use Afterpay/humm, or a licence/passport number |
| **"Proof of age card not supported"** | Zip 2026 customer service reply | Use a licence or passport |
| **Verified but limit is tiny** | New account, no repayment history | Buy small, repay on time, limit grows |
| **"We need a copy of your ID"** | Manual review after failed DVS/quality check | Correct the number first; the copy request is the fallback |
| **Phone/email code not received** | SMS/email verification gate | Use an AU mobile and working email; the code is numbers-only and fine |
| **Bank feed can't find the bank** | Small/online bank not in the feed list | Use the provider's manual 90-day statement fallback |
| **Card prepaid declined** | Prepaid BIN blocked for recurring/merchant type | Use a credit/debit BIN or another merchant |

---

## 9. Checklist

- [ ] Chosen gate: card checkout, DVS BNPL, or no-KYC card
- [ ] Exact name, DOB and document number from §3 ready
- [ ] Provider accepts that document type (licence / passport / Medicare)
- [ ] AU mobile and verifiable email for OTP (number-only)
- [ ] If biometric prompt appears — flagged as photo gate, provider switched
- [ ] Income/expense evidence ready (90-day statements if feed fails)
- [ ] Repayment card in the same name
- [ ] First purchase small; repayment on time

---

## 10. Glossary

| Term | Meaning |
|---|---|
| **DVS** | Document Verification Service — government 1:1 match of a document number and biographic data against the issuing agency's record |
| **1:1 match** | Checks a claimed identity against the document it names (as opposed to face matching) |
| **OCR Labs** | Biometric verification vendor Zip uses: ID photo + face video |
| **Biometric gate** | Verification that needs a photo/scan of an ID and a selfie/liveness check |
| **100-point ID** | Australian identity standard combining document types to a points total |
| **ConnectID / myID** | Digital ID services that share verified identity attributes without a photo upload |
| **2DS / non-3DS** | Checkout with no cardholder authentication step (no OTP redirect) |
| **AVS** | Address Verification Service — compares billing address/postcode with the issuer |
| **No-KYC card** | Prepaid virtual card issued without an identity document; funded by crypto |
| **BNPL** | Buy Now Pay Later — regulated under the National Credit Code since 10 June 2025 |

---

## 11. Sources

- Zip — Applying for a Zip Pay account: ID verification: https://help.zip.co/hc/en-us/articles/4413894883343-Applying-for-a-Zip-Pay-account-ID-Verification
- Zip — Who can apply: https://help.zip.co/hc/en-us/articles/360001595076-Who-can-apply-for-a-Zip-account
- Zip — customer service reply on accepted ID (ProductReview, 2026): https://www.productreview.com.au/listings/zip-pay/q-and-a
- Zip Pay flow summary (Finflags, 2026): https://finflags.com/zip-pay
- Afterpay AU — How can I verify my account: https://www.afterpay.com/en-AU/help/360001114266-How-can-I-verify-my-account
- Afterpay AU — Applying (Pay in 4 / Pay Monthly): https://www.afterpay.com/en-AU/help/218320403-I-want-to-use-Afterpay-how-do-I-apply
- Afterpay AU — Customer Privacy Policy (DVS): https://www.afterpay.com/en-AU/privacy
- humm — What do I need to apply: https://www.hummloan.com/help-and-support/what-do-i-need-to-apply-for-humm/
- humm — Eligibility criteria: https://www.hummloan.com/eligibility-criteria/
- Klarna AU — Why does Klarna ask me to verify my identity: https://www.klarna.com/au/help/fraud-and-security/why-do-i-need-to-verify-my-details-when-paying/
- Klarna AU — Privacy Policy (ID numbers): https://www.klarna.com/au/privacy-policy
- USI — Verifying your identity (DVS fields): https://www.usi.gov.au/students/identification
- Service NSW — Document examples (licence card number and licence number): https://www.service.nsw.gov.au/verifying-your-identity/document-examples
- IDMatch / Attorney-General's Department — Identity verification services: https://www.ag.gov.au/national-security/identity-security/identity-verification-services
- TrustVCC — No-KYC virtual card: https://trustvcc.com/en/no-kyc-virtual-card
- CardoraPay — Australian reloadable card: https://cardorapay.com/virtual-cards/australian-reloadable-card
- HodlGiftCards — Prepaid Visa AUD: https://hodlgiftcards.com/gift-cards/prepaid-cards/prepaid-visa-au
- ASIC / National Credit Code — BNPL regulation from 10 June 2025 (via Afterpay BNPL regulation notice): https://help.business.afterpay.com/hc/en-au/articles/47396555515033-Afterpay-BNPL-Regulation-Information
- Telstra — Identity verification services (DVS, partners, ConnectID): https://www.telstra.com.au/consumer-advice/your-information/identity-verification-services
- Telstra — Valid forms of ID for verification: https://www.telstra.com.au/support/account-payment/id-verification
- Telstra — ConnectID verification: https://www.telstra.com.au/support/account-payment/connect-id
- Boost Mobile — ID verification: https://boost.com.au/help/getting-started/id-verification
- Boost Mobile — Where to find ID numbers: https://boost.com.au/help/getting-started/id-document-numbers
- ALDI Mobile — Identity Verification Policy (DVS secondary, card/PayPal primary): https://m3.aldimobile.com.au/docs/identity_verification_policy.pdf
- ACMA — Digital ID verification for prepaid telcos (Dec 2025): https://www.acma.gov.au/articles/2025-12/acma-strengthens-consumer-protections-digital-id-verification
- Identomat — Australian telecom compliance guide (Schedule 1 methods): http://www.identomat.com/compliance-guide/guide/telecom-mobile-services-compliance-in-australia
- EnergyAustralia — Identity verification services collection notice (DVS): https://www.energyaustralia.com.au/Identity-verification-services
- myID — Verifying your ID (licence/passport/Medicare fields): https://www.myid.gov.au/verifying-your-id-in-myid
- USI — Verifying your identity (DVS): https://www.usi.gov.au/students/create-your-usi/verifying-your-identity
- Services Australia — Centrelink CRN: https://www.servicesaustralia.gov.au/centrelink-customer-reference-number-crn
- Services Australia — Link Centrelink to myGov with CRN: https://www.servicesaustralia.gov.au/mygov-help-link-centrelink-to-mygov-if-you-have-customer-reference-number
- Pay.com.au — Micro-deposits and sub-$1 transactions: https://help.pay.com.au/hc/en-au/articles/16074640861199-Understanding-micro-deposits-and-sub-1-00-transactions
- Service NSW — Document examples (licence number vs card number): https://www.service.nsw.gov.au/verifying-your-identity/document-examples
- ANZ — Online ID check (any two of licence/Medicare/passport/visa): https://www.anz.com.au/support/online-banking/account-management/online-id-check
- ANZ — ANZ eVerify (Driver Licence Card Number): https://www.anz.com.au/support/online-banking/account-management/anz-eVerify/
- ANZ — How to get a credit card: https://www.anz.com.au/personal/credit-cards/credit-card-education/how-to-get-credit-card/
- CommBank — What you'll need when applying for a CommBank credit card: https://www.commbank.com.au/credit-cards/what-you-need-to-apply.html
- CommBank — ID check: https://www.commbank.com.au/banking/id-check/id-check-1.html
- Coles — What information and documents do I need to apply for a Coles Credit Card: https://www.coles.com.au/credit-cards/help/apply/what-information-and-documents-do-i-need-to-apply-for-a-coles-credit-card
- Qudos Bank — Credit card application: https://apply.qudosbank.com.au/Apply/credit-card
- Westpac — What documentation do you need to open a bank account: https://www.westpac.com.au/bank-accounts/idverification
- Credit24 — Line of Credit: https://www.credit24.com.au/line-of-credit

Related: [Headless Carding Guide](/guide-headless.html) · [BNPL Approval Guide](/guide-loans.html) · [Per-Provider Application Guide](/guide-applications.html) · [myVicRoads Source-ID Reference](/guide-myvicroads.html) · [AU Fraud Encyclopedia](/guide-darkweb-encyclopedia.html)
