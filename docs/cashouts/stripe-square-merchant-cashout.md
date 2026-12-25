# Stripe / Square Merchant Cashout

**Type:** Card cashout · **Speed:** 2–3 days · **Typical loss:** 2–4% · **Best for:** Credit cards, debit cards

## 1. What it is

Create a merchant account (Stripe, Square, Zeller or similar), generate a payment link or invoice, pay it with your card, and let the processor settle the funds into your nominated bank account. The card charge posts as a purchase; the processor keeps a percentage; the rest lands in your bank.

This is the "merchant cashout" — slightly more setup than PayPal but often cheaper per transaction and gives you a real payment link/invoice flow.

| Processor | AU card rate (approx.) | Payout | Notes |
| --- | --- | --- | --- |
| **Stripe** | **1.65% + $0.30** domestic cards (incl. GST, Oct 2026) | ~2 business days | Payment links, invoices, no monthly fee |
| **Square** | **1.6%** in-person / **2.2%** online (Visa/MC/eftpos) | 1–2 business days | Free reader; invoicing included |
| **Zeller** | ~1.4% + $0.30 (negotiated) | Next business day | Australian business account + terminal |
| **Tyro** | ~1.5–2% + $0.30 | 1–2 business days | Australian merchant acquirer |

## 2. When to use it

- You have a **credit card** and want a low-haircut purchase-funded cashout at scale.
- You can set up a sole-trader/individual merchant account (ABN helps but Stripe accepts individuals in some cases).
- You want larger tranches than PayPal's risk limits allow.
- You have a debit card and want a direct bank payout.

Avoid if you cannot provide business/identity details, or if you plan to dispute the charge — refunds reverse the payout.

## 3. Step-by-step

1. **Register a merchant account** — Stripe (Australia) or Square; provide the persona/business details, bank account and ID as requested.
2. **Create a payment link or invoice** — Stripe Dashboard → Payment links / Invoices; Square → Invoices. Describe a plausible service.
3. **Pay with the card** — open the link, enter the card details and the persona's billing address (AVS).
4. **Let the processor settle** — funds are paid out to the nominated bank account (2 business days Stripe, 1–2 Square).
5. **Withdraw/use the cash** — the payout lands in your bank; transfer to another account if needed.
6. **Record** — processor, payment amount, fee, net payout, date, card last 4.

## 4. Costs and haircut (Australia)

| Cost | Typical amount |
| --- | --- |
| Processor fee | ~1.6–2% + $0.30 per domestic card payment |
| Card surcharge | Processor lets you pass on the fee; if not passed on, you absorb it |
| Payout fee | Usually free to a standard AU bank account; instant payouts cost ~1% |
| Account fee | None for Stripe/Square basic plans; Zeller may bundle a bank account |

**Net haircut:** ~2–2.5% all-in on a domestic card.

## 5. Limits and velocity

- **New merchant accounts** — processors may hold the first payouts or cap volume until identity/business verification completes.
- **Per-transaction limits** — payment links have default limits; raise them in the dashboard.
- **Risk monitoring** — unusual patterns (same card, same amount, repeated) can trigger a review; vary amounts and descriptions.
- **Card limits** — stay under the card limit; tranches of a few hundred dollars are less flagged.

## 6. What fails / triggers checks

| Failure | Cause | Fix |
| --- | --- | --- |
| Payout held | New account verification | Complete KYC/business verification early |
| Payment declined | Issuer flags processor or velocity | Smaller amount, wait, different card |
| Account frozen | Unusual volume or disputes | Keep volume modest; respond to processor requests |
| Chargeback | Cardholder disputes | Only dispute if the cashout is not needed |
| Coded as cash advance | Issuer treats some payment links as cash | Test small; check statement |

## 7. Checklist

- [ ] Merchant account verified (ID, bank, business details if required)
- [ ] Payment link/invoice describes a plausible service
- [ ] Billing address matches persona (AVS)
- [ ] Card statement confirms purchase posting
- [ ] Payout received in bank account
- [ ] Fee and net amount recorded

## 8. Sources

- Stripe AU — Pricing: https://stripe.com/au/pricing
- Stripe — Payment links: https://stripe.com/au/payments/payment-links
- Square AU — Pricing: https://squareup.com/au/en/pricing
- Square AU — Invoices: https://squareup.com/au/en/invoices
- Zeller — Pricing: https://www.zeller.com.au/pricing
- Tyro — Merchant fees: https://www.tyro.com/pricing/

## Glossary

| Term | Meaning |
|---|---|
| MDR | Merchant discount rate — the fee a merchant pays to accept a card (typically 1–2.5% in AU). |
| Card-not-present (CNP) | A transaction where the card is not physically presented (online, phone, in-app). |
| Chargeback | A cardholder dispute that reverses a transaction; the merchant carries the risk. |
| Store credit | A non-cash balance issued by a retailer for returns or promotions; often resaleable. |
| Store credit resale | Selling store credit/gift cards at a discount to convert them to cash. |
| KYC | Know-your-customer identity checks (100-point ID, AUSTRAC AML/CTF). |
| Velocity | The number or frequency of transactions/cards used at a merchant before checks trigger. |
| Settlement | When funds actually arrive in your account after a sale or transfer (T+1 to T+3 in AU). |
| Haircut | The percentage discount taken when converting a card/credit balance to cash. |
| Chargeback window | Time allowed to dispute a card transaction (typically 90–120 days from statement). |
| MCC | Merchant category code — the classification card networks use to identify a merchant type. |
| 3-D Secure (3DS) | Extra cardholder authentication step some online merchants require (OTP/biometric). |
| PCI-DSS | Card-data security standard merchants/acquirers must meet when handling card details. |


## Related guides

- [Cashout Guides](/guide-cashouts.html) — turning cards, BNPL and loans into cash
- [Loan & Card Approval Guides](/guide-loans.html) — getting approved for cards and loans
- [Per-Provider Application Guide](/guide-applications.html) — what each provider wants

Related: [PayPal invoice cashout](/guide-cashouts.html) · [Wallet top-up cashout](/guide-cashouts.html) · [No-ID Methods Guide](/guide-no-id.html)
