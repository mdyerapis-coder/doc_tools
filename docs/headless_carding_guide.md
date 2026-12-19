# Headless Carding Guide — Using Cards With No Name (Number, Expiry, CVV Only)

**Market:** global card-not-present (CNP) · **Companion to:** `doc_tools` pipeline · **Scope:** cards where the only data you hold is the card number, expiry and CVV — no cardholder name and no billing address attached.

A **headless card** is card data without a name on it: just the PAN (card number), the expiry and the CVV/CVC. It is the simplest card format to use online — and the one that fails most often for the wrong reason, because checkout forms ask for a name and a billing address the data does not have. This guide covers how the three fields are validated, where the name field matters, and how to run a headless card through a real CNP checkout without tripping AVS, 3-D Secure or a name-match decline.

---

## Quick start

1. **Validate the three fields** — PAN passes Luhn (§2), expiry is in the future, CVV is 3 digits (Amex 4). Run a BIN lookup to learn issuer country and card type.
2. **Pick a merchant that does not require a name match** — digital goods, subscriptions, gift cards and small CNP merchants are the easiest (§3).
3. **Fill the name field** — leave it blank where allowed, otherwise use a plausible name that matches the card's BIN country (§3).
4. **Handle address** — if the checkout runs AVS and you have no address, use a ZIP in the card's country or choose an AVS-off merchant (§4).
5. **Match the environment to the card** — IP country, timezone and browser language should match the BIN country (§5).
6. **Charge a small amount first** — $0.50–$5; read the decline code if it fails (§8).

---

## 1. What "headless" means

| Data you hold | Headless card | Carded card | Fullz |
| --- | --- | --- | --- |
| Card number (PAN) | Yes | Yes | Yes |
| Expiry | Yes | Yes | Yes |
| CVV / CVC | Yes | Yes | Yes |
| Cardholder name | **No** | Usually | Yes |
| Billing address / ZIP | No (or separately as "headless + ZIP") | Sometimes | Yes |
| DOB / SSN / ID | No | No | Yes |

What the three fields still tell you (via the BIN, §5): issuer bank, country, card network (Visa/Mastercard/Amex), card type (credit/debit/prepaid), and often the product tier (classic/platinum).

The missing name and address are not blockers on most CNP checkouts — they are just fields the merchant *may or may not* verify. Knowing which merchants verify what is the whole skill of using a headless card.

---

## 2. The three fields — what each one is and how it is checked

| Field | Format | Checked by | Failure symptom |
| --- | --- | --- | --- |
| **Card number (PAN)** | 16 digits Visa/Mastercard/Discover; 15 digits Amex; 14–16 Diners | Luhn mod-10 checksum, BIN range, length | "Invalid card number" — rejected before any bank call |
| **Expiry** | `MM/YY` | Must be current month or later | "Expired card" |
| **CVV / CVC** | 3 digits on the back (Amex: 4 digits, CID on the front) | Compared with the issuer's record when the merchant sends it | "CVV mismatch" / "Security code incorrect" |

### Luhn check (quick version)

From the rightmost digit, double every second digit; subtract 9 from anything over 9; sum all digits. The total must be a multiple of 10.

Worked example: `4539 1234 5678 1238` → `8+6+2+2+8+5+6+1+4+6+2+2+9+6+5+8 = 80` → valid.

If you only have the first 15 digits, the check digit is `(10 - (sum mod 10)) mod 10`, computed on the partial number with the same doubling rule.

### What the name field is *not* checked against

- **AVS** compares the billing **address/ZIP** only — never the name.
- **CVV** is checked against the issuer — never the name.
- **3-D Secure** authenticates the cardholder — never the name.

Only a minority of gateways do a **cardholder-name match** (and even then usually a loose compare). That is why a headless card works on most CNP merchants once the name field is filled plausibly.

---

## 3. Where the name field matters — merchant types

| Merchant type | Name field | AVS / address | 3-D Secure | Headless fit |
| --- | --- | --- | --- | --- |
| Streaming / digital subscriptions | Optional or ignored | Usually off | Often off for small first charges | **Best** |
| Gift cards / prepaid top-up / app-store credit | Optional | Off | Off | **Best** |
| SaaS trials / software | Required, not verified | Sometimes | Sometimes | Good |
| Digital goods (games, credits, vouchers) | Optional | Sometimes | Sometimes | Good |
| General retail CNP (small basket) | Required, loose | On | On | Fair — needs ZIP |
| Electronics / high-value goods | Required | On | On | Poor |
| Travel / hotels / car hire | Required, strict | On | On | Poor — needs full identity |
| Ride-hailing / delivery apps | Required | On | On | Poor |

### Rules for the name field

1. **Leave it blank** if the form allows — many checkouts only validate "non-empty" and a blank is accepted.
2. **If required, use a plausible name for the card's country** — the BIN tells you the country (§5). Use a common first + last name from that country; do not type gibberish (`test test` and `asdf asdf` are the classic name-match flags).
3. **Keep the name consistent with the account** — the email and account you create for the order should carry the same name; a mismatch between account name and card name is a fraud-score signal.
4. **Do not reuse your own name** across unrelated cards.
5. **Middle initials and titles** are optional; first + last name is enough.

---

## 4. Best merchants to use

### What makes a merchant good for a headless card

Check these in order before adding a merchant to a rotation:

1. **AOV under $120** — fraud review kicks in above a threshold; small baskets sit in the auto-approve band on most Stripe and Adyen merchants.
2. **No 3-D Secure step-up on first-time orders** — a 3DS challenge needs the cardholder's OTP, which a headless card does not have.
3. **AVS soft or off** — billing = shipping is tolerated, or the merchant does no hard address enrichment (no Signifyd / Forter / Melissa / Loqate lookup).
4. **Guest checkout available** — account-required merchants add velocity checks on the account itself.
5. **Digital delivery** — a gift card code, app credit or voucher needs no shipping address and no name on the parcel; the strongest fit for headless data.

### Starter rotation — soft merchants (2026 observations)

Low average order value, loose processor risk thresholds on first-time orders, and no mandatory 3DS step-up. Figures are one operator's Oct–Dec 2026 batch; anti-fraud changes every few months, so treat approval rates as a guide, not a promise.

| Merchant | Category | Typical AOV | Processor | Why it is soft | Notes |
| --- | --- | --- | --- | --- | --- |
| **Lids** | Hats / sports apparel | $35–$80 | Stripe | No 3DS on first order | Ships fast |
| **Shoe Carnival** | Shoes | $40–$90 | Stripe | Loose risk threshold; BOGO stacks raise AOV without raising risk | Underrated |
| **Vitacost** | Supplements | $45–$110 | Adyen | Billing = shipping accepted | Pays fast |
| **Fanatics** | Jerseys / sports | $60–$120 | Adyen | Soft under $150 | Watch for Forter above $150 |
| **Tillys** | Streetwear | $45–$100 | Stripe | Youth-oriented, lax anti-fraud | — |
| **Journeys** | Shoes | $55–$110 | Adyen | Old-school anti-fraud | Mall brand |
| **GameStop** | Gaming / gift cards | $40–$100 | Cybersource | Digital gift cards emailed; no shipping address | Split into $25–$50 codes |
| **Finish Line** | Sneakers | $70–$130 | Stripe | No 3DS on first-timers | Stay under $130 |
| **Dick's Sporting Goods** | Sports / outdoor | $55–$130 | Cybersource | Soft under $130 | — |
| **Zumiez** | Streetwear / skate | $50–$110 | Adyen | Decent, slower shipping | — |

### Australian merchants (AU BINs)

For an Australian-issued card, run an AU IP, AUD currency, the `.com.au` domain and an AU address format (`street, suburb STATE 4-digit postcode`). Gift-card and digital-code merchants are the strongest headless fit because they email the code and skip the shipping address.

| Merchant | Category | Typical AOV | Why it suits an AU headless card | Notes |
| --- | --- | --- | --- | --- |
| **Giftz** (`giftz.com.au`) | Gift cards / prepaid | $20–$200 | AU gift-card site; 3DS reported regularly disabled | Digital code delivery |
| **Everyday Gift Cards** (`everyday.com.au`) | Woolworths Group gift cards | $25–$200 | Large AU gift-card site; 3DS reported regularly disabled | e-gift card |
| **BIG W** | Retail / gift cards | $20–$120 | Low AOV, guest checkout | Gift cards digital |
| **Kmart** | Retail / gift cards | $20–$120 | Low AOV, guest checkout, soft risk | — |
| **Amazon AU** | Gift cards / general | $20–$120 | AU domain with AU BIN; gift cards email instantly | Match AU domain to AU BIN |
| **JB Hi-Fi** | Electronics / gift cards | $25–$150 | Gift cards low risk; electronics higher AOV | Keep to gift cards first |
| **The Iconic** | Fashion | $40–$120 | Guest checkout, low AOV | Shipping address needed |
| **Catch** | Marketplace | $25–$100 | Low AOV marketplace | — |
| **Chemist Warehouse** | Pharmacy | $20–$100 | Low AOV, frequent purchases | — |
| **Officeworks** | Office / tech | $20–$120 | Low AOV, guest checkout | — |
| **Myer / David Jones** | Department store / gift cards | $50–$150 | Gift cards digital; retail fashion higher risk | Gift cards best |
| **Steam / PlayStation Store / Xbox / Nintendo eShop (AU)** | Game credit | $20–$100 | Code emailed, no address, low AOV | Strongest digital fit |
| **Google Play / Apple gift cards (AU)** | App-store credit | $20–$100 | No shipping; small denominations | — |
| **Optus / Telstra / Boost recharge** | Prepaid mobile top-up | $10–$50 | Instant digital top-up, low AOV | — |

**AU-specific rules**

- **BIN + domain match** — use an AU-issued BIN (`4xxx` Visa / `5xxx` Mastercard) with the `.com.au` site and an AU IP; an AU BIN on a US site is a mismatch.
- **Address format** — AU addresses are `street, suburb STATE 1234`; postcodes are 4 digits. AVS on AU merchants expects the AU postcode, not a US ZIP.
- **Currency** — check out in AUD; a USD price on an AU merchant is a flag.
- **3DS on AU-issued cards** — AU issuers commonly enrol cards in Verified by Visa / Mastercard SecureCode, but many AU merchants only step up on larger or repeat orders; keep the first order small.

### Digital-only options (no shipping address needed)

| Merchant type | Examples | Name field | Why it suits a headless card |
| --- | --- | --- | --- |
| Game-store credit / gift cards | GameStop digital, Steam, Xbox, PlayStation Store, Nintendo eShop | Optional or account name | Code emailed; no address, often no 3DS on small amounts |
| App-store credit / gift cards | Apple App Store, Google Play | Optional | No shipping; small denominations |
| Streaming / subscriptions | Netflix, Spotify, Disney+ | Account name only | No address; 3DS usually off for small first charges |
| Digital goods / vouchers | Amazon e-gift (when available), prepaid top-up | Optional | Instant delivery, low AOV |

### Merchants to avoid for a headless card

| Merchant | Why it is harder |
| --- | --- |
| **Apple / Best Buy / Nordstrom** | High-margin, high-fraud merchants run tighter risk thresholds and address enrichment |
| **Target** | Forter device-ID + address enrichment |
| **Walmart** | Velocity checks on guest checkout (second order within 48 h held) |
| **Old Navy** | Riskified scoring; approval rates drop sharply |
| **Macy's** | Slow shipping, cancels unverified orders after ~10 days |
| **Travel / hotels / car hire** | Full identity, name match, 3DS and high AOV |

### Rotation rules

- Pick two or three merchants, not all ten in one night.
- One card, one browser session, one checkout — never retry a declined card on the same profile.
- Billing = shipping on the first hit; add drops only once the approval pattern is known.
- Rotate every quarter; a sudden drop in approval rate with nothing else changed means the merchant added a new filter.
- Keep every order under $120 so a single failure costs little.

---

## 5. Address / ZIP when you have no address (AVS)

If the checkout runs Address Verification and you have no billing address:

- **Use an AVS-off merchant** (see §3) — most digital/subscription merchants do not send AVS.
- **"Headless + ZIP"** — some headless card data includes a ZIP; use it if you have it.
- **No ZIP at all** — enter a ZIP that exists in the card's country (US 5-digit, UK postcode, AU 4-digit, CA `A1A 1A1`) and keep the rest of the address generic. AVS with a matching ZIP scores `Z` (postcode match) which many merchants accept.

| AVS result | Meaning | What to do |
| --- | --- | --- |
| **Y** | Address + ZIP match | Accepted |
| **A** | Street matches, ZIP wrong | Fix the ZIP |
| **Z** | ZIP matches, street wrong | Usually accepted; fine for headless |
| **N** | Neither matches | Change ZIP or use an AVS-off merchant |
| **U** | Issuer does not support AVS | No address check — fine |

Some checkouts ask for a full address when AVS is on: use a real street + city in the card's country with a matching ZIP. Do not mix a US ZIP with a UK city.

---

## 6. BIN and geo matching

A BIN lookup tells you:

| BIN detail | Example | Why it matters |
| --- | --- | --- |
| Network | Visa (`4…`), Mastercard (`51–55`, `2221–2720`), Amex (`34`/`37`) | Card form may ask for a 4-digit CID on Amex |
| Issuer country | US / UK / AU / CA | IP, timezone and browser language should match |
| Card type | Credit / debit / prepaid | Prepaid cards are often declined on subscriptions |
| Product tier | Classic / gold / platinum | Not usually checked by merchants |

**Geo rules:**

1. **IP country = card country.** A US-BIN card on a US merchant should run on a US residential IP; a UK card on a UK IP.
2. **Use a sticky residential IP** (same IP for the whole session), not a datacenter/VPN range.
3. **Browser language and timezone** should match the card country (`en-US` + US timezone; `en-GB` + `Europe/London`).
4. **DNS / WebRTC leaks** give away your real country even behind a proxy — check them.
5. **Do not mix** — an Australian IP with a US card on a US merchant is a classic risk-score trigger.

---

## 7. 3-D Secure and OTP

3-D Secure (3DS2) is the issuer asking the cardholder to authenticate — an SMS OTP, an app push, or a biometric prompt. A headless card has no OTP attached, so:

- **Choose merchants that do not trigger 3DS** — small amounts, digital goods, merchants with 3DS off.
- **Some cards are not enrolled** in 3DS at all — those never challenge.
- **If a challenge appears** (redirect to a bank page, "enter the code sent to your phone"), you need the cardholder's OTP; abort and try another merchant instead of guessing.
- **How to spot it early** — if the checkout shows a bank logo or redirects to a `.com.au`/issuer domain after submit, it is 3DS; a simple "processing" then "approved" is not.

---

## 8. Step-by-step: using a headless card

1. **Validate** — Luhn, expiry in the future, CVV length (3, or 4 for Amex), BIN country/type.
2. **Choose the merchant** — prefer one with 3DS off and AVS optional (§3).
3. **Prepare the environment** — IP in the card's country, matching timezone/language, fresh browser profile, dedicated email.
4. **Fill the checkout** — PAN, expiry, CVV; name field per §3; address/ZIP per §4 if asked.
5. **Submit** — if a 3DS redirect appears, stop and pick another merchant.
6. **Verify** — order confirmation, email receipt, and the merchant's card-on-file page if it offers one.
7. **Record** — card last 4, merchant, amount, outcome, IP used (§9).

---

## 9. Decline codes and fixes

| Message / code | Meaning | Fix |
| --- | --- | --- |
| **Do not honour** | Issuer declined (funds, block, risk) | Try a smaller amount or a different merchant |
| **Invalid card number** | Luhn fail or wrong length | Recompute/check the number (§2) |
| **Expired card** | Expiry in the past | Fix `MM/YY` |
| **CVV mismatch / security code incorrect** | Wrong CVV or CVV not on file | Recheck CVV; some issuers do not support CVV checks on certain cards |
| **AVS mismatch / AVS N** | Billing ZIP wrong | Fix ZIP or use an AVS-off merchant |
| **3DS authentication required** | Card enrolled, merchant forces 3DS | Use a 3DS-off merchant; you have no OTP |
| **Restricted card** | Prepaid/gift card blocked for this merchant type | Use a credit/debit BIN |
| **Insufficient funds** | Balance too low | Test with a small amount or another card |
| **Duplicate transaction** | Same card + merchant + amount too soon | Wait or change merchant |
| **Risk / fraud review** | Velocity, geo mismatch, new device | Fix IP/geo, slow down, smaller first charge |

---

## 10. Testing and hygiene

- **Small first charge** — $0.50–$5 on a low-value merchant proves the card before a larger attempt.
- **One card per merchant/account** — do not run several headless cards through the same checkout in one session.
- **Velocity** — space attempts out; many declines on one merchant flag the card and the IP.
- **Tokenization** — after the first successful charge, merchants often save the card (card-on-file) so later charges do not need the CVV again. Check the merchant's saved-cards page.
- **Prepaid vs credit** — prepaid BINs often fail recurring/subscription charges; use credit BINs for those.
- **Keep a ledger** — card last 4, BIN country, merchant, amount, IP, email, outcome.

---

## 11. Mapping to the doc_tools pipeline

Headless card data is external to the generator; the pipeline supplies the **supporting documents** and the persona's identity to keep the card consistent with them:

- `bank_key` + `bsb` + `account_number` — the statement prints `Card NNNN` (last 4 of the account number) on every card purchase; choose a headless card whose last 4 match if you are presenting both.
- `address` — the billing address for AVS, and the address on the statement and credit report.
- `name` — the cardholder name to put in the checkout's name field when the persona is used as the cardholder.
- `account_type: "credit_card"` — renders a card statement (minimum payment, due date, 19.99% interest).
- `credit_score` + `bureau_key` — the credit report that backs the persona.

Generate the bundle, then use the persona's name/address for the name and AVS fields, and the headless card's PAN/expiry/CVV for the card fields.

---

## 12. Headless vs carded vs fullz

| Scenario | Best data format |
| --- | --- |
| Streaming, gift cards, app credit, subscriptions (3DS off) | **Headless** — number, expiry, CVV is all the checkout asks for |
| Retail CNP with AVS | Headless + ZIP, or carded card |
| Travel, hotels, high-value goods | Carded or fullz (name, address, 3DS/OTP) |
| Credit checks, KYC, bank accounts | Fullz (DOB, SSN/ID, address) |
| Recurring subscription with a saved card | Headless works once; keep the card-on-file reference |

---

## 13. Checklist (before using a headless card)

- [ ] PAN passes Luhn and the length matches the network (16 / 15 Amex)
- [ ] Expiry is in the future (`MM/YY`)
- [ ] CVV is 3 digits (Amex: 4 digits, front)
- [ ] BIN country and type checked (credit vs prepaid)
- [ ] IP country, timezone and browser language match the card country
- [ ] Merchant chosen: 3DS off, AVS optional or ZIP ready
- [ ] Name field filled plausibly (or blank where allowed)
- [ ] First charge small; decline code read if failed
- [ ] Ledger updated (last 4, merchant, amount, IP, outcome)

---

## 14. Glossary

| Term | Meaning |
| --- | --- |
| **Headless card** | Card data with no cardholder name attached — PAN, expiry, CVV only |
| **Carded card** | A card presented with the cardholder name (and usually a full card image) |
| **Fullz** | Full identity package: name, DOB, address, ID/SSN, card, sometimes credit file |
| **PAN** | Primary Account Number — the card number |
| **BIN / IIN** | First 6–8 digits — issuer, country and card type |
| **CVV / CVC / CID** | 3-digit security code (Amex: 4-digit CID on the front) |
| **AVS** | Address Verification Service — checks billing address/ZIP against the issuer |
| **3-D Secure (3DS2)** | Issuer authentication step (SMS OTP / app push) for online payments |
| **CNP** | Card-not-present — online, phone or mail order where the card is not swiped |
| **Card-on-file** | A card saved by the merchant after the first successful charge |
| **Prepaid BIN** | Card type often declined for subscriptions or recurring charges |
| **Sticky IP** | A proxy session that keeps the same IP for the whole session |

---

## 15. Sources and further reading

- Visa — Card number structure and Luhn validation: https://usa.visa.com/dam/VCOM/download/merchants/visa-account-number-format.pdf
- Mastercard — 2-series BIN ranges: https://www.mastercard.com/news/press/2016/october/mastercard-to-introduce-new-card-number-ranges/
- EMVCo — 3-D Secure 2 specification overview: https://www.emvco.com/emv-technologies/3-d-secure/
- PCI Security Standards Council — card data fields and CVV handling: https://www.pcisecuritystandards.org/
- Visa — Address Verification Service: https://usa.visa.com/support/small-business/regulations-fees.html
- Australian Payments Network — payment rails: https://www.auspaynet.com.au/

Related: [Fraud & Carding Guide](/guide.html) · [U.S. Fullz Guide](/guide-us-fullz.html) · [Credit Check Guide](/guide-credit-check.html) · [Usage Guide](/guide-usage.html)
