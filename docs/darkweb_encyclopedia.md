# Australian Carding & Fraud Encyclopedia

**Compiled:** 2026-12-22 · **Updated:** 2026-12-26 (merged into doc_tools) · **Scope:** Australia-focused carding, payment fraud, scams, data breaches, the underground ecosystem, controls and regulation. Research/reference document. Figures are from public sources cited inline; onion statuses were probed through Tor on 2026-12-22.

---

## 1. Executive summary (2025 data, published 2026)

- **Card fraud on Australian-issued cards:** **$673m** in 2025, down 14% YoY — the first YoY decline since 2022. Fraud rate **54.5c per $1,000** spent, down from 68.0c (2024). Total card spend **$1.23t** (+7%). (AusPayNet, *Australian Payment Fraud 2026*)
- **CNP fraud** = **$601.9m** (89% of all card fraud): domestic CNP $248m (-19%, record-low 54.4c/$1,000), **overseas CNP $354m** (-11%, but **53% of all card fraud** while only ~4% of spend; rate $8.15/$1,000 ≈ 15× domestic).
- **Card-present categories:** lost/stolen $39.8m (-27%), counterfeit/skimming $6.2m (+24%), cards never received $2.0m (-13%), fraudulent applications $1.7m (+42%), other $21.5m (+26%).
- **Scams (NASC Targeting Scams 2025):** **$2.18b** reported losses (+7.8%), **481,523 reports**. Investment scams highest-loss type at **$837.7m**. Scamwatch payment channels: crypto/DCE **$121.3m (36.2%)** overtook bank transfer **$118.1m**.
- **Data breaches (OAIC):** **1,205** notifiable breaches in 2025 — record high, up ~8% on 2024's ~1,112. Jul–Dec 2025: 670 notifications, 405 (60%) malicious or criminal attacks.
- **Threat context (ASD ACSC 2025–26):** >82,000 cybercrime reports via ReportCyber in FY2025–26; most cybercrime likely unreported.

---

## 2. Australian payments rails (what carding/fraud targets)

| Rail | Notes relevant to fraud |
|---|---|
| **Visa / Mastercard credit & debit** | Issued by AU banks; BINs in 4xxxxx (Visa) / 5xxxxx (Mastercard). ~2,700 distinct AU BINs across ~800 Visa BINs. |
| **eftpos** | Domestic debit scheme; BIN ranges e.g. 507730-series; contactless/PIN. |
| **Digital wallets** | Apple Pay / Google Pay tokenisation; account-takeover can provision virtual cards to attacker devices. |
| **PayID / NPP (Osko)** | Real-time account-to-account by phone/email/ABN; major scam payout rail, hard to reverse. |
| **BSB + account number** | Direct-entry / bank transfer identifiers; mule account targets. |
| **Cheques** | Legacy: $161b value, 11m cheques in 2025 (-27%); fraud $1.8m (record low). Phase-out: issuance ends 30 Jun 2028, acceptance 30 Sep 2029. |
| **Crypto / DCE** | Top Scamwatch loss channel 2025 ($121.3m); kiosks and exchanges. |

**Card data anatomy:** PAN (16 digits), expiry, CVV/CVC2, cardholder name, billing address (AVS), 3-D Secure OTP, PIN (for card-present), track data (dumps). AU-specific: BIN identifies issuing bank; **BIN + country** is what buyers filter for "AU" cards/dumps/fullz.

**AU card fraud patterns:**
- **Card-present (CP):** contactless tap-and-go below PIN threshold using lost/stolen cards; ATM/POS skimming; counterfeit cards; cards intercepted in post ("never received").
- **Card-not-present (CNP):** stolen PANs used online; **overseas merchants** are the weak point (no SCA, no CNP Framework) — ~50% of overseas CNP fraud originates from US merchants; top MCCs: advertising (7311), direct marketing/subscriptions (5968), business services (7399). Advertising MCC concentration indicates stolen AU cards funding scam infrastructure (e.g. fake ads targeting AU consumers).
- **Account takeover (ATO):** stolen credentials → virtual card provisioning, OTP interception via vishing/SIM swap.
- **First-party misuse (FPM):** friendly fraud / chargeback abuse; subscriptions and household use; openly shared chargeback methods on social media.

---

## 3. Carding & fraud typologies (with AU lens)

| Type | How it works | AU angle |
|---|---|---|
| **Carding** | Buying/using stolen card details to purchase goods/gift cards | AU BINs/fullz sold in markets; buyers use AU addresses/merchants |
| **Dumps** | Track 1/2 magstripe data for counterfeit cards | POS/ATM skimming; legacy but persists |
| **CVV / CNP** | PAN + expiry + CVV sold for online use | Overseas CNP is 53% of AU card fraud |
| **Fullz** | Complete identity kit (name, DOB, address, SSN/TFN, card, DL) | AU fullz used for KYC bypass, fraudulent applications |
| **Carding shops** | Automated storefronts selling dumps/CVV | Clearnet + Tor storefronts, invite/escrow models |
| **Skimming / Magecart** | Inject JS on e-commerce checkout to exfiltrate card data | Web skimming on AU retailers; supply-chain scripts (Magecart crews) |
| **ATM/POS skimming** | Hardware overlay + PIN capture | Physical skimming on AU ATMs/terminals |
| **Vishing / SIM swap** | Call victim, impersonate bank, capture OTP; swap SIM | Scattered Spider-style vishing against AU telcos; Optus/Qantas |
| **Account takeover** | Credential stuffing / phishing / infostealer → bank/wallet access | Virtual card provisioning; PayID redirection |
| **Scams / social engineering** | Investment, romance, tech-support, fake ads | $2.18b reported; investment scams #1 |
| **Mule accounts** | Recruited bank accounts receiving scam/carding proceeds | AU "money mules"; PayID/NPP transfers |
| **Chargeback / FPM** | Dispute legitimate purchases | AU small-business impact; Visa CE / Mastercard FPT programs |
| **Fraudulent applications** | Synthetic/borrowed identity to open accounts | +42% to $1.7m in 2025; AI-forged documents |
| **Ransomware + data sale** | Breach → sell PII/cards on forums/markets | Australia Post, Woolworths, Latitude, Medibank, Optus |

---

## 4. Magecart / web skimming

**What it is:** JavaScript injected into checkout/payment pages to capture card details (and sometimes keystrokes) and exfiltrate to attacker servers. Named collective/crews ("Magecart"); now a TTP used by many actors.

**Mechanisms:**
- Compromised third-party scripts (analytics, chat, tag managers) — supply-chain injection.
- Magento/Shopify/WooCommerce plugin vulnerabilities; CMS admin credential theft.
- Fake payment forms / overlay; iframe injection.
- Skimmer persistence via admin backdoors, cron jobs, obfuscated base64 payloads.
- Card data sent via image beacons, WebSocket, or DNS.

**Detection:**
- Monitor checkout DOM changes; SRI for scripts; CSP; integrity hashing.
- Egress monitoring for card-like strings (Luhn-valid 13–19 digit patterns) in requests.
- Vendor advisories: **Sansec** (sansec.io), **Sucuri** (sucuri.net), **Riskified**, **Flashpoint**.

**AU relevance:** AU e-commerce merchants using Magento/Shopify; overseas-acquired CNP fraud often routes stolen AU card data through skimmer-infected merchant sites. AU breach reporting (OAIC) captures resulting data breaches.

---

## 5. Underground ecosystem (AU-relevant, probed 2026-12-22)

### 5.1 Directories / search (Tor)
| Name | Address / URL | Notes |
|---|---|---|
| **tor.taxi** | `https://tor.taxi/` · `tortaxi2dev6xjwbaydqzla77rrnth7yn2oqzjfmiuwn5h6vsk2a4syd.onion` | Curated market/forum links; status colours (red/orange). |
| **dark.fail** | `https://dark.fail/` · `darkfailenbsdla5mal2mxn2uz66od5vtzd5qozslagrfzachha3f3id.onion` | Uptime + PGP-verified onions; warned **Archetyp Market seized** (German LE). |
| **Ahmia** | `https://ahmia.fi/` · `2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion` | Onion search engine (JS-heavy UI). |
| **DuckDuckGo Lite** | `https://lite.duckduckgo.com/lite/` (via Tor) | `dw-search` uses this; rotate exit if bot-challenged. |

### 5.2 Markets / forums observed live on 2026-12-22 (HTTP probe via Tor)
| Name | Onion | Probe |
|---|---|---|
| **DarkMatter** | `darkmat3kdxestusl437urshpsravq7oqb7t3m36u2l62vnmmldzdmid.onion` | 200 (~117 KB, "Conclave" feed — verify identity) |
| **DarkForest** | `dkforestseeaaq2dqz2uflmlsybvnq2irzn4ygyvu53oazyorednviid.onion` | 200 (forum) |
| **EndChan** | `endchancxfbnrfgauuxlztwlckytq7rgeo5v6pc2zd4nyqo3khfam4ad.onion` | 200 (imageboard/forum) |
| **Exploit.in Forum** | `exploitivzcm5dawzhe6c32bbylyggbjvh5dyvsvb5lkuz5ptmunkmqd.onion` | 200 |
| **Germania** | `germania7zs27fu3gi76wlr5rd64cc2yjexyzvrbm4jufk7pibrpizad.onion` | 200 |

**Degraded/offline at probe:** Dread (301, HTTPS timeout), Pitch (301, timeout), DrugHub (503), XSS.is (SOCKS fail), NZ Forum (timeout), dump.li (redirect).

### 5.3 Clearnet-accessible carding/fraud systems (Tor-reachable)
| Name | URL | Notes |
|---|---|---|
| **The Carding Forum Asylum** | `https://ascarding.net/` | Active carding forum; **AUSTRALIAN CARDERS** subforum (`/threads/14464/`); daily posts Dec 2026. Direct 200; intermittent via Tor. |
| **Carder.su** | `https://carder.su/` | 200 via Tor |
| **Ferum Shop** | `https://ferum.shop/` | 200 via Tor |
| **Ahmia / tor.taxi / dark.fail** | see 5.1 | directories |

**Market churn:** 2025–26 saw Archetyp seized (June 2025), Abacus exit (July 2025), XSS admin arrested (Kyiv, 22 Jul 2025), DarkForums growth (~600% Apr–Jun 2025 absorbing BreachForums users), BidenCash takedown (June 2025; ~$17m revenue, 15m+ cards). The Archetyp seizure and the 2025–26 churn dates come from **dark.fail's banner plus secondary reporting**, not from a primary LE release checked here — confirm before citing. Treat any address as ephemeral; verify via two directories + PGP.

### 5.4 Terminology
- **CVV shop / carding shop** — storefront selling card data.
- **Dumps** — magstripe track data; **fullz** — full identity record.
- **BIN** — first 6–8 digits; identifies issuer/country/card type.
- **Checker** — tool to validate card live.
- **Drop** — address/person receiving shipped goods.
- **Cashout** — converting stolen value (goods, gift cards, crypto).
- **Escrow** — market-held funds until delivery.
- **Exit scam** — operator absconds with escrow.
- **Mule** — recruited bank account for proceeds.
- **OTP / 3DS** — one-time passcode / 3-D Secure.
- **SCA** — Strong Customer Authentication (PSD2; absent in US).
- **FPM** — first-party misuse.

---

## 6. Australia-specific incidents & actors (recent)

| Incident / actor | Detail | Source |
|---|---|---|
| **Scattered Spider / "Trinity of Chaos"** | Social engineering/vishing; Qantas contact-centre breach (Jul 2025, ~6m accounts), M&S, aviation targets; FBI alerts. | ABC, Reuters, FT (2025) |
| **Optus** | 2022 breach (~9.8m customers); 2025 vishing; ACMA penalty **$826,320** (Nov 2025) for telco anti-scam rule breaches. | ACMA, 2025 |
| **Qantas** | 2025 vishing breach; OAIC preliminary inquiry. | OAIC, iTnews |
| **Australia Post** | Data advertised on dark web for ~US$15,000 (Dec 2026). | ABC, 2026-12-14 |
| **Woolworths** | Data of 10.3m customers advertised (Dec 2026). | ABC, 2026-12-07 |
| **Latitude Financial** | 2023 breach (~14m records). | public reporting |
| **Medibank** | 2022 breach (~9.7m). | public reporting |
| **AU payment cards** | 65,000 AU payment cards sold on dark web; 1.2m card details leaked incl. AU data. | SafeWise AU; Cyber Daily |
| **AUSTRALIAN CARDERS** | Active AU thread on ascarding.net. | ascarding.net |

**Research bodies:** Australian Cybercrime Observatory (cybercrimeobservatory.au), AusPayNet Economic Crime Forum, ASD ACSC, National Anti-Scam Centre (NASC), IDCARE, Australian Financial Crimes Exchange (AFCX).

---

## 7. Controls, regulation & dispute paths

| Body / instrument | Role |
|---|---|
| **AusPayNet** | Self-regulatory payments body; runs **CNP Fraud Mitigation Framework** (since 1 Jul 2019), **IAC Code Set**, thresholds/penalties via Sanctions Tribunal; Economic Crime Forum; AES migration program (target 2030/31). |
| **CNP Framework** | Minimum authentication/risk-based analysis for AU merchants/acquirers/issuers; 3DS/SCA; breach thresholds trigger corrective action. Does **not** cover overseas-acquired or CP. |
| **ePayments Code** (ASIC) | Consumer protections for unauthorised transactions, liability, dispute time limits; applies to subscribers. |
| **AFCA** | External dispute resolution for card/bank disputes; considers ePayments Code and scheme chargeback rules. |
| **Scams Prevention Framework Act 2025** | Enforceable obligations on banks, telcos, digital platforms (prevent/detect/disrupt/report/respond); most obligations from **31 Mar 2027**; sector designations 2025/2026; ACCC/ASIC enforcement; internal dispute resolution + compensation. |
| **OAIC** | Notifiable Data Breaches scheme; privacy enforcement. |
| **ACMA** | Telco anti-scam rules (e.g. Optus penalty). |
| **ACCC / NASC** | Scamwatch, Targeting Scams reports, National Anti-Scam Centre. |
| **ASD ACSC / ReportCyber** | Threat reporting, Annual Cyber Threat Report. |
| **RBA** | Payments system regulation; card scheme interchange/SCA reviews. |
| **Scheme rules** | Visa Compelling Evidence (CE), Mastercard First Party Trust (FPT); chargeback timelines; tokenisation mandates. |

**Consumer/dispute flow (AU):** report to bank/issuer → bank investigates under ePayments Code & scheme rules → chargeback (card) or recall (NPP limited) → AFCA if unresolved.

---

## 8. Fraud statistics quick reference

| Metric (2025 unless noted) | Value | Source |
|---|---|---|
| Card spend on AU-issued cards | $1.23t (+7%) | AusPayNet 2026 |
| Total card fraud (AU-issued) | $673m (-14%) | AusPayNet 2026 |
| Card fraud rate | 54.5c / $1,000 (-20%) | AusPayNet 2026 |
| CNP fraud total | $601.9m (-14%) | AusPayNet 2026 |
| Domestic CNP | $248m (-19%); 54.4c/$1,000 | AusPayNet 2026 |
| Overseas CNP | $354m (-11%); $8.15/$1,000; 53% of fraud | AusPayNet 2026 |
| Lost/stolen | $39.8m (-27%) | AusPayNet 2026 |
| Counterfeit/skimming | $6.2m (+24%) | AusPayNet 2026 |
| Cards never received | $2.0m (-13%) | AusPayNet 2026 |
| Fraudulent applications | $1.7m (+42%) | AusPayNet 2026 |
| Other card fraud | $21.5m (+26%) | AusPayNet 2026 |
| Cheque fraud | $1.8m (-33%, record low) | AusPayNet 2026 |
| Scam losses (reported) | $2.18b (+7.8%) | NASC 2025 |
| Scam reports | 481,523 | NASC 2025 |
| Investment scam losses | $837.7m (top type) | NASC 2025 |
| Scamwatch crypto/DCE | $121.3m (36.2%) | NASC 2025 |
| Scamwatch bank transfer | $118.1m | NASC 2025 |
| Notifiable data breaches | 1,205 (record) | OAIC 2025 |
| Jul–Dec 2025 breaches | 670; 405 (60%) malicious/criminal | OAIC 2025 |
| Cybercrime reports FY2025–26 | >82,000 | ASD ACSC 2025–26 |
| Cheques (2025) | $161b; 11m; -27% vol | AusPayNet 2026 |
| AU BINs (approx) | ~2,700 across ~800 Visa BINs | BIN directories |

---

## 9. Accessing this via the installed Tor stack

| Command | Purpose |
|---|---|
| `dw-status` | Tor service state + exit IP |
| `dw-search "query"` | DuckDuckGo Lite via Tor (rotate exit if challenged) |
| `dw-fetch URL [--text]` | Fetch via Tor; strip HTML to text |
| `dw-curl ARGS URL` | curl via SOCKS5 `127.0.0.1:9050` |
| `dw-newexit` | New circuit/exit (`NEWNYM`), wait ~10s |
| `torify PROG ARGS` | torsocks wrapper for any binary |
| `https_proxy=http://127.0.0.1:8118` | HTTP proxy for HTTP-only tools |
| Chromium | `--proxy-server="socks5://127.0.0.1:9050"` |
| omp browser | `PUPPETEER_PROXY=socks5://127.0.0.1:9050` |

**Skill:** `~/.omp/agent/skills/darkweb/SKILL.md` (OPSEC rules, directories, sourcing).
**Related listing:** [Darkweb Marketplaces Listing](/guide-darkweb-markets.html).

---

## 9.2 Step-by-step: accessing the darkweb research stack

1. **Check Tor status.** Run `dw-status` to confirm the Tor daemon is active and note the exit IP. If `IsTor` is false, restart `tor-darkweb.service`.
2. **Search for targets.** Use `dw-search "query"` for DuckDuckGo Lite search through Tor. If the query returns a bot challenge, rotate the exit with `dw-newexit` and retry.
3. **Fetch pages.** Use `dw-fetch URL --text` to read a page through Tor. For onion URLs, use `dw-curl -sS URL` for full control over the request.
4. **Probe marketplaces.** Use the red-team dashboard at `http://127.0.0.1:8787/` to probe target URLs (HTTP status, size, time) and record evidence.
5. **Rotate exits between targets.** Run `dw-newexit` and wait 10–15 seconds before probing a new, unrelated target. This reduces correlation risk.
6. **Record evidence.** Save URLs, timestamps, and SHA256 hashes of any saved pages (`sha256sum page.html`). Store in a file, not in chat.
7. **Verify addresses.** Cross-check every onion address against two directories (tor.taxi + dark.fail) and the site's PGP key before interacting.

## 9.5 Glossary

| Term | Meaning |
|---|---|
| **CVV shop** | Market/store selling PAN+expiry+CVV (CNP) data |
| **Dumps** | Magnetic-stripe data (Track 1/2), used for card-present fraud |
| **Fullz** | Complete identity package (name, DOB, address, SSN/TAX, PAN) |
| **Checker** | Tool that tests card numbers against merchants |
| **Drop** | Person/location that receives goods bought with stolen cards |
| **Cashout** | Converting card data/value into usable currency |
| **Escrow** | Market-held payment release after delivery/verification |
| **Exit scam** | Market operator closes shop with user balances |
| **Mule** | Account/person that moves stolen value |
| **3DS / 2DS** | 3-D Secure cardholder authentication challenge |
| **Non-VBV** | Checkout that accepts cards without 3DS verification |
| **ECI** | Electronic Commerce Indicator — flags 3DS authentication status |
| **DVS** | Document Verification Service — number-only ID match, no photo |
| **CNP** | Card-not-present (online) transaction |
| **CP** | Card-present (in-store) transaction |
| **AVS** | Address Verification System |
| **BIN** | Bank Identification Number — first 6–8 digits of a card |
| **PAN** | Primary Account Number (full card number) |
| **SCA** | Strong Customer Authentication |
| **ATO** | Account Takeover |
| **FPM** | Fraudulent Payment Method / chargeback abuse |
## 10. Sources

- AusPayNet, *Australian Payment Fraud 2026* — https://auspaynet.com.au/sites/default/files/2026-11/2026_Australian_Payment_Fraud_Report.pdf
- AusPayNet, *Payment Fraud Statistics Jul 2024–Jun 2025* — https://auspaynet.com.au/resources/fraud-statistics/July-2024-June-2025
- NASC, *Targeting Scams 2025* (Mar 2026) — https://www.nasc.gov.au/system/files/targeting-scams-report-2025.pdf
- ACCC/NASC media release — https://www.nasc.gov.au/news/continued-action-critical-to-combat-fraud-as-annual-scam-losses-exceed-2-billion
- OAIC, *Data breach notifications all-time high 2025* — https://www.oaic.gov.au/news/media-centre/data-breach-notifications-increase-to-all-time-high-in-2025,-new-ndb-stats-show
- ASD ACSC, *Annual Cyber Threat Report 2025–26* — https://www.cyber.gov.au/publication/annual-cyber-threat-report-2025-26
- Scams Prevention Framework Act 2025 — https://www.legislation.gov.au/C2025A00015
- ACCC Scams Prevention Framework — https://www.accc.gov.au/about-us/scams-prevention-framework
- ASIC ePayments Code — https://asic.gov.au/regulatory-resources/financial-services/epayments-code
- AFCA Unauthorised transactions — https://www.afca.org.au/about-afca/publications/fact-sheet-unauthorised-transactions
- ABC News: Australia Post (2026-12-14), Woolworths (2026-12-07)
- Group-IB *AUNZ Intelligence Insights* (Mar 2026) — https://www.group-ib.com/resources/research-hub/aunz-intelligence-insights-report-march-2026/
- Sansec — https://sansec.io/ ; Sucuri — https://sucuri.net/
- Onion statuses: live probes via Tor, 2026-12-22 (tor.taxi, dark.fail, direct curl).

Related: [Darkweb Marketplaces Listing](/guide-darkweb-markets.html) · [Headless Carding Guide](/guide-headless.html) · [Fraud & Carding Guide](/guide.html) · [No-ID Methods Guide](/guide-no-id.html)
