# PayPal Invoice Cashout

**Type:** Card cashout · **Speed:** 1–3 days · **Typical loss:** 2–4% · **Best for:** Credit cards, debit cards

## 1. What it is

Send yourself a PayPal invoice (or create a payment link) and pay it with your card. PayPal charges the fee on the payment, credits your PayPal balance, and you withdraw the balance to your bank account. The card charge posts as a **purchase** (not a cash advance), so a credit card keeps its interest-free period.

It is one of the cheapest cashouts available in Australia — the cost is PayPal's fee plus any card surcharge — but it depends on a working PayPal account and can attract holds for new accounts.

## 2. When to use it

- You have a **credit card** and want cash at ~2–4% without cash-advance interest.
- You have a **debit card** and want a bank transfer rather than an ATM withdrawal.
- You can wait 1–3 days for the PayPal withdrawal to clear to your bank.
- The amount is modest ($50–$1,000 per transaction) — larger amounts attract review.

Avoid if your PayPal account is brand new (holds), if the card issuer codes PayPal as a cash advance (test with $20 first), or if you cannot explain a self-invoice if asked.

## 3. Step-by-step

1. **Create the PayPal account** (personal account is enough) in the persona's name, verified email and phone.
2. **Create an invoice or payment link** — PayPal → Request → Create invoice, or "PayPal.Me" link. Use a simple description (e.g. "Consulting services — November").
3. **Pay it with your card** — open the invoice link, choose card payment (not PayPal balance), enter the card details and the persona name/address.
4. **Wait for the payment to clear** — PayPal may hold funds for a new account (typically 21 days) or release instantly for established accounts.
5. **Withdraw to your bank account** — PayPal → Transfer → bank account; standard withdrawal takes 1–3 business days (instant withdrawal may cost a fee).
6. **Record** — card last 4, invoice amount, PayPal fee, net received, date.

## 4. Costs and haircut (Australia)

| Cost | Typical amount |
| --- | --- |
| PayPal commercial rate (AU domestic) | **2.90% + fixed fee** (PayPal AU merchant rates, May 2025; card-funded personal invoices may differ — check current rates) |
| Card surcharge | If you pay by credit card, PayPal may add a surcharge; debit may be lower |
| Withdrawal | Free to bank account (standard); instant withdrawal may cost ~1% |
| Currency conversion | Only if charged in a foreign currency — keep it AUD |

**Net haircut:** ~3–4% all-in on a domestic AUD commercial payment.

## 5. Limits and velocity

- **New account holds** — PayPal commonly holds funds for up to 21 days on new accounts or high-value sales; build history with small payments first.
- **Per-transaction / monthly limits** — unverified accounts have sending/receiving limits; verify identity (ID, bank) to lift them.
- **Card limits** — stay well below the card limit; split into tranches.
- **Invoice pattern** — don't invoice yourself the same amount repeatedly on the same day; vary descriptions and dates.

## 6. What fails / triggers checks

| Failure | Cause | Fix |
| --- | --- | --- |
| Funds held 21 days | New account / high-value invoice | Small first payments; verify account |
| Card declined | Issuer flags PayPal or velocity | Smaller amount, wait, different card |
| Coded as cash advance | Some issuers treat wallet funding as cash advance | Test $20 and check statement |
| Account limited | Unverified identity or unusual activity | Complete PayPal verification |
| Withdrawal blocked | Bank account name mismatch | Use bank account in the same name as PayPal |

## 7. Checklist

- [ ] PayPal account verified (email, phone, ID if required)
- [ ] Invoice describes a plausible service
- [ ] Card payment posted as purchase (check statement)
- [ ] Amount within PayPal and card limits
- [ ] Bank account name matches PayPal name
- [ ] Ledger updated

## 8. Sources

- PayPal AU — Fees: https://www.paypal.com/au/webapps/mpp/paypal-fees
- PayPal AU — Create an invoice: https://www.paypal.com/au/business/invoicing
- PayPal AU — Withdraw money: https://www.paypal.com/au/cshelp/article/withdraw-money-HELP271
- PayPal AU — Payment holds: https://www.paypal.com/au/cshelp/article/payment-holds-HELP347
- MoneySmart — Credit cards: https://moneysmart.gov.au/credit-cards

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
| Goods & Services | PayPal payment type with buyer protection; fees ~2.6% + fixed. |
| Friends & Family | PayPal payment without buyer protection; lower or no fee. |
| Chargeback window | Time allowed to dispute a card transaction (typically 90–120 days from statement). |
| MCC | Merchant category code — the classification card networks use to identify a merchant type. |
| 3-D Secure (3DS) | Extra cardholder authentication step some online merchants require (OTP/biometric). |
| PCI-DSS | Card-data security standard merchants/acquirers must meet when handling card details. |


## Related guides

- [Cashout Guides](/guide-cashouts.html) — turning cards, BNPL and loans into cash
- [Loan & Card Approval Guides](/guide-loans.html) — getting approved for cards and loans
- [Per-Provider Application Guide](/guide-applications.html) — what each provider wants

Related: [Stripe/Square merchant cashout](/guide-cashouts.html) · [Wallet top-up cashout](/guide-cashouts.html) · [No-ID Methods Guide](/guide-no-id.html)
