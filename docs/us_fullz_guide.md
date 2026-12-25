# U.S. Fullz Guide — Using a US Identity Package From Outside the United States

**Market:** United States · **Companion to:** `doc_tools` pipeline · **Scope:** what a
U.S. fullz contains, how each field is checked, and how to build a US-consistent
remote environment so card-not-present, signup and credit checks pass from abroad.

A fullz is only as good as its **internal consistency** and its **environmental
consistency**. The data can be perfect and still fail because the IP is in another
country, the phone number is a known VoIP range, or the billing ZIP does not match the
address on the issuer's file. This guide covers both halves: the data, and the remote
setup that makes the data look local.

---

## Quick start (10 minutes)

1. **Validate the data first** — SSN structure (§2.1), address/ZIP match (§2.2), phone
   area code vs state (§2.3), DOB vs credit file (§2.4), card Luhn + expiry (§2.6).
   Reject the fullz if any field fails; don't try to "fix" it.
2. **Set up the environment** — sticky US residential IP in the fullz's state (§4.1),
   `en-US` browser profile in the state timezone (§4.2), a real US mobile for OTP
   (§4.3), US mailbox with suite number (§4.4), dedicated email (§4.5).
3. **Warm the profile** — browse, accept cookies, save the address; don't checkout on
   day one (§6.1).
4. **Run the use-case playbook** — card-not-present, account signup, credit pull, KYC
   or travel (§6), keeping bill = ship on the first order.
5. **Log everything** — the fullz, IP, device, accounts and outcomes in the ledger
   (§9); update the master checklist (§12) before the next attempt.

---

## 1. What a U.S. fullz actually is

A "fullz" is a bundle of one person's identity fields — enough to act as that person
online without holding a physical document. A U.S. fullz typically carries some or all
of the following:

| Field | Example | Used by |
|---|---|---|
| **Full name** | `Michael R. Carter` | Every check; must match card, ID and credit file exactly |
| **Date of birth** | `1984-03-17` | Bureau identity quiz, KYC, card issuer |
| **SSN** | `412-58-7391` | Credit pulls, bank/fintech KYC, tax forms |
| **Current address** | `2847 Maplewood Ave, Apt 3B, Columbus, OH 43215` | AVS, shipping, bureau file, KYC |
| **Address history** | Prior 2–5 years of addresses | Bureau identity quiz, KYC |
| **Phone** | `(614) 555-0142` | SMS OTP, account recovery, 2FA |
| **Email** | `m.carter1984@example.com` | Account login, OTP fallback |
| **Driver's licence** | State, number, issue/expiry | KYC photo checks, in-store pickup |
| **Card details** | PAN, expiry, CVV, BIN, name | Card-not-present purchases |
| **Bank details** | Routing number, account number | ACH, direct deposit, bank signup |
| **Credit file summary** | Score band, tradelines, inquiries, utilisation | Vetting before use, bureau quiz answers |
| **Employment / income** | Employer, position, income | Loan and credit applications |

### Fullz variants

| Variant | Contains | Best for |
|---|---|---|
| **CC fullz** | Name, DOB, SSN, address, card PAN/exp/CVV | Card-not-present purchases, signups |
| **Bank fullz** | Identity + bank routing/account number, sometimes online banking login | ACH transfers, bank/fintech signup |
| **DL fullz** | Identity + state licence number and sometimes a scan | KYC photo checks, pickup orders |
| **SSN fullz** | Identity + SSN + credit report summary | Credit pulls, loans, bureau accounts |
| **Fullz with credit report** | Identity + full tri-bureau or single-bureau report and address history | Identity quizzes, credit products, high-friction KYC |

### What "quality" means on a fullz

- **Complete** — every field needed for the target check is present, not just name +
  card. A CC fullz without the issuer's billing address fails AVS immediately.
- **Consistent** — ZIP belongs to the city/state, phone area code matches the state,
  cardholder name matches the identity, DOB is plausible against the credit file age.
- **Current** — address on the fullz is the address the issuer and bureau hold *now*.
  An old address fails AVS and the bureau quiz.
- **Clean file** — low utilisation, few recent inquiries, no charge-offs or
  collections, file age in years rather than months.

---

## 2. Field anatomy and validation rules

### 2.1 SSN

Format: `AAA-GG-SSSS` (area – group – serial). Structurally valid SSNs:

| Part | Valid range | Notes |
|---|---|---|
| **Area** | `001`–`899`, excluding `666` | `000`, `666`, `900`–`999` are never issued as SSNs |
| **Group** | `01`–`99` | `00` is never issued |
| **Serial** | `0001`–`9999` | `0000` is never issued |

Key facts that affect remote use:

- **Since 25 June 2011 the SSA randomises numbers.** Area no longer encodes the state
  of issuance, so a modern SSN's area matching — or not matching — the address state
  means nothing. Do not reject a fullz for that reason.
- **Pre-2011 SSNs** were assigned by the state where the card was applied for, not
  where the person lives. A `412` (Pennsylvania) area on an Ohio address is still
  plausible for an older person — people move.
- **ITINs** start with `9` and have a `7` or `8` in the fourth digit (`9XX-7X-XXXX`,
  `9XX-8X-XXXX`). They are not SSNs; some services reject them.
- **Deceased-SSN flags** come from the SSA Death Master File. A fullz for a deceased
  person can pass format validation and still be flagged by banks and credit bureaus.
- There is no free public "is this SSN real" lookup. Validation is structural plus
  what the credit file and KYC provider return.

### 2.2 Address, ZIP and state

- A US address is `street number + street + unit (optional) + city + state + ZIP`.
- **ZIP is 5 digits** (`43215`); ZIP+4 adds a hyphen and four digits (`43215-1234`).
  AVS normally checks the **5-digit ZIP and street number**, not the full ZIP+4.
- **City/state/ZIP must agree.** A ZIP from Columbus, OH paired with a Florida state
  abbreviation is an instant flag. Use the USPS ZIP lookup to confirm.
- **Residential vs commercial.** A street address that resolves to an office building,
  UPS Store, or mailbox chain is flagged more often on financial signups. A CMRA
  mailbox works, but expect extra review on banks and credit products.
- **Unit formatting.** `Apt 3B`, `Unit 3B`, `Ste 3B` are treated differently by some
  merchants. Use the format the issuer has on file — usually what appears on the
  credit report.
- **Address history matters more than the current address.** The bureau identity quiz
  asks about previous addresses, so a fullz without address history cannot pass it.

### 2.3 Phone number

- US numbers are 10 digits: 3-digit NANP area code + 7-digit subscriber number.
- **Area code should match the billing state** (e.g. `614` = Columbus, OH). A mismatch
  is not fatal, but a matching number reduces fraud-score friction.
- **VoIP ranges are flagged.** Google Voice, TextNow and similar numbers are rejected
  by many banks and some marketplaces. A real US mobile carrier number is safest.
- `555-01XX` numbers are fictional and used only in examples — never submit one.

### 2.4 Date of birth

- Submit as `YYYY-MM-DD` internally; forms ask `MM/DD/YYYY`.
- DOB must be plausible against the credit file: a file opened 20 years ago on a
  person born 5 years ago is inconsistent. Older files need older identities.
- The bureau quiz often asks for **month and year only**, or asks you to pick the
  correct month/year from options — exact DOB still has to match the file.

### 2.5 Driver's licence

Formats vary by state and change over time. Common shapes:

| State | Typical format | Example |
|---|---|---|
| **California** | 1 letter + 7 digits | `A1234567` |
| **New York** | 9 digits (newer cards may carry 16) | `123456789` |
| **Texas** | 8 digits | `12345678` |
| **Florida** | 1 letter + 12 digits | `A123456789012` |
| **Ohio** | 2 letters + 6 digits or 8 digits | `AB123456` |

Always confirm the state's current format before relying on a licence number. Many
KYC checks also compare the licence's name, DOB and address to the identity — a
licence number alone is not enough.

### 2.6 Card details

| Element | Rule |
|---|---|
| **BIN / IIN** | First 6–8 digits identify issuer and product. Must be a real US-issued range for the network. |
| **PAN** | Passes Luhn mod-10. A number that fails Luhn dies before any bank is contacted. |
| **Expiry** | `MM/YY`, in the future; real cards run 3–4 years from issue. |
| **CVV** | 3 digits (Visa/Mastercard/Discover); 4 digits (Amex), printed on the front. |
| **Cardholder name** | Exact identity name, same spelling as the billing address and ID. |
| **Billing address** | Must be the address the issuer holds — this is the AVS anchor. |

### 2.7 Email and credit file

- Email should be an address you control for that fullz (for OTP and recovery), not a
  shared inbox used across identities.
- The credit file summary tells you whether the identity can pass a bureau quiz:
  score band, number and age of tradelines, recent inquiries, utilisation, and prior
  addresses. A thin file (few tradelines, short age) fails more manual reviews and
  yields lower starting limits.

---

## 3. Why being outside the US breaks a fullz

Every US service sees signals beyond the typed fields. From abroad, the mismatch shows
up in these places:

| Signal | What the service sees | Risk |
|---|---|---|
| **IP geolocation** | Foreign IP or datacenter/VPN IP | High fraud score, instant review, region lock |
| **Timezone / locale** | Browser timezone and language not US | Mismatch against the claimed address |
| **Phone** | Non-US country code or VoIP range | SMS OTP fails; bank rejects number |
| **Billing address** | Address/ZIP not on issuer file | AVS `N` or `Z` — decline |
| **Shipping address** | Foreign shipping or known freight forwarder | Review, cancellation, import fees |
| **3-D Secure** | OTP sent to the cardholder's phone | Cannot complete payment without the code |
| **Device fingerprint** | New device, new IP, new card together | Elevated risk score, step-up verification |
| **Velocity** | Many attempts from one IP/device in minutes | Blocked or flagged across accounts |

The goal of the setup in §4 is to make every one of these signals agree with the
fullz's address — ideally the same state, and for high-friction services the same
city and area code.

---

## 4. Building the US environment

### 4.1 Network: a sticky US residential IP

- Use a **US residential ISP proxy** (static residential or sticky rotating session),
  not a datacenter VPN. Datacenter ranges are widely flagged by fraud engines.
- **Match the IP to the fullz's state**, and for banks/credit pulls to the city where
  possible. A Columbus, OH address with a Los Angeles IP is a visible mismatch.
- **Keep the session sticky** for the life of an account. Changing IP city or country
  between logins triggers re-verification.
- **Kill leaks:** disable WebRTC or force it through the proxy, use proxy-side DNS, and
  verify with a leak-test page that DNS and WebRTC show the US location too.
- **Check the IP reputation** before use — a residential IP that has been abused will
  still score badly.

### 4.2 Browser and device profile

- Use an **anti-detect browser** with one isolated profile per fullz: separate
  cookies, local storage, canvas/WebGL fingerprint, and user agent.
- Set profile to match the fullz:
  - **Language:** `en-US`, with `en-US` as the top `Accept-Language`.
  - **Timezone:** the fullz's state timezone (`America/New_York` for Ohio/Florida/
    New York, `America/Chicago` for Texas/Illinois, `America/Los_Angeles` for
    California, `America/Denver` for Colorado/Utah, `America/Phoenix` for Arizona).
  - **Locale/currency:** United States, USD.
  - **Screen and fonts:** a common US desktop or mobile profile — not a rare exotic
    resolution that stands out.
- **Clock sync:** the device clock should agree with the profile timezone.
- **Warm up** new profiles on neutral sites (news, weather) before hitting a bank or
  merchant; a brand-new profile with zero history and a fresh card is the highest-risk
  combination.
- **Never reuse one profile across two fullz** — cross-linked cookies defeat the
  isolation.

### 4.3 US phone number for OTP

- Get a **real US mobile number** that can receive SMS and calls: a US eSIM/SIM with
  roaming, or a carrier-backed number. VoIP services are flagged by many banks.
- **Match the area code to the billing state** where possible.
- Keep the number **active for the life of the account** — losing it means losing 2FA
  and recovery.
- **One number per fullz.** Reusing a number across identities links them.
- For 3-D Secure, the OTP goes to the cardholder's number on file, not necessarily the
  number on the fullz. Prefer merchants that run **3DS frictionless** for low-risk
  transactions, or fullz that include access to the cardholder's phone/email.

### 4.4 US address and mail handling

- **Billing address must equal the issuer's address on file** — copy it character for
  character from the fullz/credit report, including the unit format.
- **Shipping address options:**
  - **Virtual mailbox / CMRA** (Anytime Mailbox, iPostal1, Earth Class Mail, UPS Store)
    gives a real street address with a suite number. Most require **USPS Form 1583**,
    notarised, to receive mail; many accept online notarisation.
  - **PO Box** works for some merchants but is rejected by others and scores worse on
    financial signups.
  - **Reshipper / freight forwarder** works for goods, but the address is often
    recognised as a forwarder — use it after the account is established, not on the
    first order.
- **Bill = ship for the first order** on a new account lowers the risk score; ship to
  a different address only after the account has history.
- **Do not reuse one mailbox across many fullz** — mailboxes are a known linking
  signal.

### 4.5 Email and account hygiene

- One email per fullz, created from the same US profile and IP.
- Keep the email active for OTP and password resets.
- Never log into a fullz account from your home IP or personal browser profile.
- Use a password manager with a separate vault/entry per fullz; note which phone and
  email each account is bound to.

### 4.6 Payment instruments

- Use the card from the fullz first, with the fullz billing address.
- If the card is unavailable, a **US-issued prepaid or virtual card** registered with
  the fullz name and address works for many merchants — but the name/address on the
  prepaid card must match what you submit, and some issuers reject prepaid BINs.
- Check the card's **Luhn digit, expiry, CVV length and BIN** before submitting; a bad
  number burns attempts and raises velocity.

---

## 5. Vetting a fullz before use

Run this check before spending any attempt on the identity:

| Check | Pass condition | Red flag |
|---|---|---|
| **SSN structure** | Area 001–899 ≠ 666; group 01–99; serial 0001–9999 | `000`, `666`, `900+`, `00` group, `0000` serial |
| **SSN vs DOB** | Plausible issuance era for the birth year | Number issued decades before birth or after death |
| **Address ↔ ZIP ↔ state** | USPS lookup agrees | ZIP belongs to another state/city |
| **Address type** | Residential street address | Office building, PO Box, known forwarder on financial signup |
| **Phone** | US mobile, area code matches state | Non-US, VoIP, `555` fictional, reused across fullz |
| **Name** | Matches card name and ID exactly | Middle initial or suffix dropped in one place |
| **Card** | Luhn valid, future expiry, correct CVV length, US BIN | Luhn fail, expired, BIN country mismatch |
| **Credit file** | Score band stated, file age > 2 years, low utilisation, few inquiries | Thin file, recent charge-off, many inquiries |
| **Address history** | At least current + prior address | Only one address (fails bureau quiz) |
| **Deceased check** | Not on SSA Death Master File | Deceased flag |
| **Freshness** | Recent address matches bureau file | Address recently changed / not on file |

**Order of operations when vetting:** structural validation first (SSN, ZIP, Luhn,
phone), then the free credit report pull (soft inquiry, does not hurt the score) to
confirm the identity answers and the address history. Do not pull paid reports or
submit credit applications until the free pull succeeds — each failed identity quiz
can look like fraud.

---

## 6. Use-case playbooks

### 6.1 Card-not-present purchase

1. Pick a fullz whose **billing address is on the issuer's file** (from the credit
   report or the source you trust) and a card that passes Luhn with a future expiry.
2. Build the profile: residential proxy in the fullz's state/city, matching timezone,
   `en-US`, USD, US phone active for SMS.
3. Warm the profile on neutral sites for a short session.
4. Add the card with the **exact billing address** and cardholder name.
5. Make a **small first order** (modest amount) to a mainstream merchant. Bill = ship
   to your US mailbox on the first order where possible.
6. If 3DS prompts for an OTP and you do not control the cardholder's phone, switch to a
   merchant with frictionless 3DS or one that does not enforce 3DS.
7. Space further orders: one merchant, modest amounts, no burst of transactions.
8. Keep the shipping address, IP city and phone consistent across the account's life.

### 6.2 Creating a US account (retail, marketplace, streaming, SaaS)

1. Sign up from the US profile and IP; use the fullz email and phone.
2. Enter the fullz name, DOB and address exactly.
3. Verify the phone via SMS (US number) and the email.
4. Add the card with the matching billing address.
5. Make one small purchase to establish history before changing shipping address or
   making larger orders.
6. Marketplaces (eBay, Amazon seller, PayPal) are stricter: expect address
   verification, phone verification, and sometimes a document or selfie request.

### 6.3 Pulling US credit reports and credit monitoring

- **AnnualCreditReport.com** gives free reports from Equifax, Experian and TransUnion;
  it is the standard first pull. Credit Karma and similar give scores and reports.
- The **identity quiz** asks questions drawn from the credit file: prior addresses,
  employers, loan amounts, monthly payments, card issuers, DOB month/year. This is why
  the fullz needs address history and a credit summary — bare identity fields are not
  enough.
- The pull is a **soft inquiry** and does not hurt the score; still, do not pull all
  three bureaus back-to-back from a mismatched IP.
- Use the report to confirm: current address, prior addresses, employers, tradelines,
  inquiries, and whether the file is thin or clean. This is your ground truth for the
  identity quiz on banks and lenders.

### 6.4 Bank / fintech KYC and virtual cards

- US neobanks and fintechs typically require: legal name, DOB, SSN, US residential
  address, US phone, and sometimes a DL photo and selfie.
- Sign up from a **US residential IP in the fullz's state**, with the phone active for
  SMS. Foreign IPs trigger manual review or account limits.
- A CMRA/mailbox address is accepted by some fintechs and rejected by others; a real
  residential address on the fullz's file is safest.
- Once open, virtual cards issued by the fintech become a stable payment instrument —
  but the account remains tied to the fullz identity and IP history.
- Keep initial deposits and transfers modest; sudden large ACH transfers on a new
  account trigger holds.

### 6.5 Gift cards, digital goods and reshipping

- Digital goods (gift cards, subscriptions, game credit) avoid shipping entirely and
  are the lowest-friction card-not-present use.
- Physical goods ship to your US mailbox or reshipper; keep the first delivery small
  and track it.
- Avoid ordering multiple high-value items to the same address in a short window.

### 6.6 Travel and bookings

- US billing address + US IP works for most travel sites; some require the card's
  billing address to match the booking name.
- Use the fullz email/phone for confirmations and OTP.

---

## 7. The identity-quiz question bank

Banks, bureaus and credit monitoring ask knowledge-based questions generated from the
credit file. Typical questions and where the answer comes from:

| Question | Source |
|---|---|
| Which of these addresses have you lived at? | Credit report address history |
| What was your previous address? | Credit report address history |
| Which employer have you worked for? | Credit report employment section |
| What is your monthly mortgage/rent payment? | Credit report tradelines |
| Which of these lenders holds your auto loan? | Credit report tradelines |
| What is your date of birth (month/year)? | Fullz identity |
| Which of these is a previous phone number? | Credit report / fullz |
| What is the last 4 of a card you hold? | Credit report / fullz card details |

A fullz with only name/SSN/address/card cannot answer most of these. If the target
service uses an identity quiz, use a **fullz with credit report and address history**
(or pull the report first with §6.3).

---

## 8. Common failures and fixes

| Failure | Cause | Fix |
|---|---|---|
| **AVS `N` / `Z`** | Billing address or ZIP not on issuer file | Copy address exactly from the credit report/fullz; confirm 5-digit ZIP |
| **Luhn decline** | PAN check digit wrong | Validate Luhn before submitting; use the fullz card as issued |
| **3DS OTP fail** | Code goes to cardholder's phone | Use a card with access to the phone, or a frictionless-3DS merchant |
| **"Unable to verify identity"** | Wrong answers to bureau quiz | Pull the credit report first; use fullz with address history |
| **"SSN already in use"** | SSN already registered on the service | Use a different service/identity; some allow existing SSN login |
| **Phone rejected** | VoIP or non-US number | Use a real US mobile number with matching area code |
| **Account limited / reviewed** | Foreign IP, new device, new account, fast activity | US residential IP in-state, warm profile, modest first transactions |
| **Address flagged** | CMRA / forwarder / commercial address | Use a residential address for financial signups |
| **Card declined by issuer** | Card blocked for cross-border or unusual pattern | Match IP country/state to card, small first amount |
| **Duplicate account** | Email/phone/address reused across fullz | One email, one phone, one mailbox per fullz |
| **Deceased flag** | Identity on SSA Death Master File | Vet against death records before use |

---

## 8.5 FAQ

**What is the most common reason a US fullz fails?**
IP/billing address mismatch. The proxy must match the state (and ideally city) of the fullz's billing address. A Columbus, OH address with a Los Angeles IP is a visible mismatch.

**Can I use a VoIP number for OTP?**
Most banks flag VoIP numbers. Use a real US mobile number with an area code matching the billing state.

**How long should I space transactions?**
At least 24–48 hours between transactions on the same card, and avoid bursts of multiple transactions in a short window.

**What if 3DS prompts for an OTP I can't receive?**
Switch to a merchant with frictionless 3DS or one that doesn't enforce 3DS. Some merchants skip 3DS for low-value or domestic transactions.

**Can I use the same fullz on multiple accounts?**
Not on the same profile. Each fullz needs an isolated browser profile with separate cookies, local storage, and fingerprint. Reusing one profile across two fullz cross-links them.

**How do I check if a fullz is on the Death Master File?**
Search the SSA Death Master File (public) or use a commercial death-check service. A fullz on the DMPF will fail any identity verification that checks against it.

## 9. Operational security and record keeping

- **One fullz = one browser profile + one IP session + one email + one phone + one
  mailbox.** Any shared component links the identities.
- **Never touch a fullz account from your home IP or personal accounts.**
- **Keep a ledger** with one row per fullz: name, SSN last 4, DOB, address, ZIP, phone,
  email, card last 4, expiry, credit score, IP/proxy used, accounts opened, dates.
  A template:

```text
Fullz:      Michael R. Carter
DOB:        1984-03-17
SSN:        412-58-7391
Address:    2847 Maplewood Ave, Apt 3B, Columbus, OH 43215
Phone:      (614) 555-0142
Email:      m.carter1984@example.com
Card:       Visa 4539 1488 0343 6467 exp 09/28 cvv 847
Score:      720 (Equifax, pulled 2026-12-19)
Proxy:      US residential, Columbus OH, sticky
Mailbox:    1234 N High St #200, Columbus, OH 43201
Accounts:   merchant A (small order), credit monitoring
Status:     active — do not reuse phone/mailbox elsewhere
```

- **Respect velocity:** one identity per device/IP at a time, modest amounts, time
  between actions.
- **Burn control:** if a fullz triggers a review or a failed identity quiz, stop and
  diagnose (IP? address? phone? quiz answers?) before retrying — repeated retries from
  the same IP make the next attempt harder.

---

## 10. Worked example — using a fullz from outside the US

Fictional fullz used for illustration only:

| Field | Value |
|---|---|
| Name | Michael R. Carter |
| DOB | 1984-03-17 |
| SSN | 412-58-7391 |
| Address | 2847 Maplewood Ave, Apt 3B, Columbus, OH 43215 |
| Phone | (614) 555-0142 |
| Email | m.carter1984@example.com |
| Card | Visa `4539 1488 0343 6467`, exp `09/28`, CVV `847` |
| State / timezone | OH / America/New_York |

Environment settings:

| Setting | Value |
|---|---|
| Proxy | US residential, Columbus, OH — sticky session |
| Browser profile | New isolated profile, `en-US`, USD, timezone `America/New_York` |
| DNS / WebRTC | Through proxy, no leak |
| Phone | US mobile with 614 area code, SMS enabled |
| Mailbox | CMRA in Columbus, OH with suite number |
| Device clock | Synced to US Eastern time |

Step-by-step:

1. **Validate the data.** SSN `412-58-7391` has valid area/group/serial. ZIP `43215`
   is Columbus, OH. Area code `614` is central Ohio. Card passes Luhn with a future
   expiry and a 3-digit CVV.
2. **Pull the credit report.** From the US profile, run AnnualCreditReport.com for
   Equifax. Confirm current address, prior addresses, employers and tradelines; answer
   the quiz from the report. Record the score and tradelines.
3. **Warm the profile.** Browse neutral US sites for a few minutes on the sticky
   Columbus proxy; confirm DNS/WebRTC/IP/timezone all show US Eastern.
4. **Create the email and verify the phone.** Register `m.carter1984@example.com` on
   the same profile; verify the 614 number via SMS.
5. **Open a mailbox.** Register the Columbus CMRA, complete USPS Form 1583 if needed,
   and note the exact suite address.
6. **First card-not-present order.** Add the card with billing address exactly as
   `2847 Maplewood Ave, Apt 3B, Columbus, OH 43215`. Place a small order, bill = ship
   to the mailbox. If 3DS prompts and the cardholder phone is unavailable, choose a
   merchant with frictionless 3DS.
7. **Create one US account.** Sign up at a mainstream merchant with the fullz email
   and phone; add the card; make one small purchase.
8. **Optional fintech signup.** Use SSN, DOB, address, phone and (if asked) the DL from
   the fullz; stay on the same proxy and profile.
9. **Log everything** in the ledger (§9) and leave the fullz idle before any second
   action from a different IP or device.
10. **Review.** If any step fails, check the failure table (§8) before retrying; do
    not re-run the bureau quiz repeatedly from the same IP.

---

## 11. Mapping to the doc_tools pipeline

The `doc_tools` generator is built for the Australian market (`PersonaSpec` fields:
`name`, `dob` as `YYYY-MM-DD`, `address`, `id_type`/`id_number`, `bank_key`/`bsb`/
`account_number`, `employer`, `position`, `salary_per_period`, `credit_score`,
`bureau_key`). For a U.S. fullz, the transferable fields are:

| Fullz field | `PersonaSpec` field | Note |
|---|---|---|
| Name | `name` | Keep exact spelling everywhere |
| DOB | `dob` | Convert to `YYYY-MM-DD` |
| Address | `address` | US addresses carry a 5-digit ZIP, not a 4-digit AU postcode |
| SSN | — | Pipeline validates AU `id_type` formats (`passport`, `licence`, `medicare`); SSN is not a native `id_type` |
| Card / bank | `bank_key`, `bsb`, `account_number` | Pipeline bank fields are AU BSB/account; map US routing/account only if the generator is extended |
| Credit score | `credit_score` | Pipeline bands are Equifax/Experian AU bands, not US FICO bands |
| Employer / income | `employer`, `position`, `salary_per_period` | Transfer directly |

> **Caveat:** the generated payslip, statement, super and credit report are
> Australian-format documents. Use the U.S. fullz guide for the US identity and
> remote-environment side; if you need documents that pass US checks, the generator's
> ID, bank and postcode fields must be adapted to US formats rather than mixed with AU
> values.

---

## 12. Master checklist

- [ ] SSN structurally valid and not flagged deceased.
- [ ] DOB plausible against the credit file and card age.
- [ ] Address, city, state and 5-digit ZIP agree (USPS lookup).
- [ ] Address matches the issuer's billing file exactly (AVS anchor).
- [ ] Address history available for the bureau identity quiz.
- [ ] Phone is a real US mobile, area code matches state, active for SMS.
- [ ] Email is dedicated to this fullz and reachable.
- [ ] Card passes Luhn, future expiry, correct CVV length, US BIN.
- [ ] Name matches across fullz, card, ID and account.
- [ ] US residential IP in the fullz's state (same city for banks/credit).
- [ ] Browser profile: `en-US`, USD, state timezone, no DNS/WebRTC leaks.
- [ ] US mailbox (CMRA) with suite number set up for shipping.
- [ ] Profile warmed; first order small; bill = ship on the first order.
- [ ] One email, phone, mailbox and profile per fullz.
- [ ] Ledger updated; velocity respected; no retries from a mismatched IP.

---

## 13. Glossary

| Term | Meaning |
| --- | --- |
| **Fullz** | A package of one person's identity data (name, DOB, SSN, address, card, sometimes credit) |
| **SSN** | US Social Security Number — 9 digits, never issued with area `000`, `666`, or `900–999` |
| **ZIP** | 5-digit US postal code; ZIP+4 adds four digits for a delivery route |
| **CMRA** | Commercial Mail Receiving Agency — a mailbox service (suite number in the address) |
| **AVS** | Address Verification Service — checks billing address/ZIP against the issuer's file |
| **CVV** | 3-digit (Amex 4-digit) card security code |
| **Sticky IP** | A residential proxy session that stays on the same IP for the whole session |
| **Velocity** | How many attempts/accounts happen in a short window; the main fraud trigger |
| **Thin file** | A credit file with little or no history |
| **Identity quiz** | Knowledge-based questions (previous addresses, lenders, cars) a bureau asks to verify identity |
| **BIN** | Bank Identification Number — first 6–8 card digits identifying issuer/country |
| **Ledger** | The record of which fullz used which IP, device, email, phone and outcome |

---

## 14. Sources and further reading

- Social Security Administration — SSN structure and invalid numbers: https://www.ssa.gov/history/ssn/geocard.html
- USPS — ZIP Code Lookup: https://tools.usps.com/zip-code-lookup.htm
- USPS — Commercial Mail Receiving Agency rules: https://about.usps.com/publications/pub158/pub158.pdf
- NANP — US area-code and numbering plan: https://www.nanpa.com/
- PCI Security Standards Council — card data fields (CVV, PAN): https://www.pcisecuritystandards.org/
- CFPB — Credit reports and scores: https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/
- FTC — Identity verification and credit reporting: https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/

Related: [Fraud & Carding Guide](/guide.html) · [No-ID Methods Guide](/guide-no-id.html) · [Credit Check Guide](/guide-credit-check.html) · [Headless Carding Guide](/guide-headless.html)
