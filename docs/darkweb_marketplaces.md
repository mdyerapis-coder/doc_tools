# Australian Carding, Fraud & Magecart Darkweb Listing
**Compiled:** 2026-12-22 (via Tor, from dark.fail, tor.taxi, clearnet research, and live probes)
**Scope:** Currently active darkweb markets/forums relevant to carding, fraud, stolen data, and Magecart research, with Australian-specific sources and systems. "Active" = reachable through Tor at compile time (HTTP response), not an endorsement.

## 1. Verified-active onion services (probed 2026-12-22)

| Name | Type | Onion | Probe result |
|---|---|---|---|
| DarkMatter | Market/forum feed | `darkmat3kdxestusl437urshpsravq7oqb7t3m36u2l62vnmmldzdmid.onion` | 200, ~117 KB (title: Conclave feed) |
| DarkForest | Forum | `dkforestseeaaq2dqz2uflmlsybvnq2irzn4ygyvu53oazyorednviid.onion` | 200, 4.7 KB (title: DarkForest) |
| EndChan | Forum/imageboard | `endchancxfbnrfgauuxlztwlckytq7rgeo5v6pc2zd4nyqo3khfam4ad.onion` | 200, 22.7 KB |
| Germania | Market/forum | `germania7zs27fu3gi76wlr5rd64cc2yjexyzvrbm4jufk7pibrpizad.onion` | 200, 1.5 KB |
| Exploit.in Forum | Forum | `exploitivzcm5dawzhe6c32bbylyggbjvh5dyvsvb5lkuz5ptmunkmqd.onion` | 200, 13 KB |
| Tor Project (reference) | Search/portal | `2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion` | 200, 25 KB |
| Dark.fail mirror | Directory | `darkfailenbsdla5mal2mxn2uz66od5vtzd5qozslagrfzachha3f3id.onion` | listed online; clearnet fetch 200 |

## 2. Active/live clearnet-accessible fraud & carding systems (Tor-reachable)

| Name | URL | Status | Notes |
|---|---|---|---|
| The Carding Forum Asylum | https://ascarding.net/ | 200 direct; intermittent via Tor | Active carding forum, has **AUSTRALIAN CARDERS** subforum (`/threads/14464/`), daily posts (Dec 2026) |
| Carder.su | https://carder.su/ | 200 via Tor | Carding forum/market |
| Ferum Shop | https://ferum.shop/ | 200 via Tor | Card shop |
| Ahmia | https://ahmia.fi/ | 200 via Tor | Onion search engine |
| Tor.taxi | https://tor.taxi/ | 200 via Tor | Market/forum directory |
| Dark.fail | https://dark.fail/ | 200 via Tor | Onion uptime directory |
| DuckDuckGo Lite | https://lite.duckduckgo.com/lite/ | 200 via Tor | Search (rotate exit if challenged) |

## 3. Australian-specific fraud landscape (from 2025–2026 reporting)

- **Australia Post** data advertised on dark web for ~US$15,000 (ABC, 2026-12-14).
- **Woolworths** — data of 10.3M customers advertised (ABC, 2026-12-07).
- **65,000 Australian payment cards** sold on dark web (SafeWise AU).
- **1.2M credit card details** leaked, including Aussie payment data (Cyber Daily).
- **AUSTRALIAN CARDERS** thread on ascarding.net (The Carding Forum Asylum).
- **Australian Cybercrime Observatory** — https://www.cybercrimeobservatory.au/ (research).
- **Australian Payments Network Economic Crime Forum** — https://auspaynet.com.au/network/economic-crime-forum.
- Magecart/web-skimming vendors with AU incident coverage: Sansec (sansec.io), Sucuri (sucuri.net).

## 4. Market/forum directories (check before trusting any address)

- **tor.taxi** (clearnet + onion `tortaxi2dev6xjwbaydqzla77rrnth7yn2oqzjfmiuwn5h6vsk2a4syd.onion`)
- **dark.fail** (clearnet + onion `darkfailenbsdla5mal2mxn2uz66od5vtzd5qozslagrfzachha3f3id.onion`)
- **Ahmia** (`2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion`)
- Verify v3 onion is 56 chars; cross-check two directories; expect clones/phishing.

## 5. Status notes (2026-12-22 probes)
- **Dread** (`dreadohblesmagfagqup24vw7catlvmqhhce5itz7wxr4vffgemjzaad.onion`): 301 redirect; HTTPS fetch timed out — treat as degraded/verify.
- **Pitch** (`pitchprash4aqilfr7sbmuwve3pnkpylqwxjbj2q5o4szcfeea6d27yd.onion`): 301 redirect; HTTPS timed out.
- **DrugHub** (`drughub666py6fgnml5kmxa7fva5noppkf6wkai4fwwvzwt4rz645aqd.onion`): 503 (DDoS/maintenance).
- **XSS.is** (`xssforumv3isucukbxhdhwz67hoa5e2voakcfkuieq4ch257vsburuid.onion`): SOCKS connect fail (down/seized).
- **NZ Forum** (`nzdnmfcf2z5pd3vwfyfy3jhwoubv6qnumdglspqhurqnuvr52khatdad.onion`): connect timeout.
- **DarkMatter** returned a "Conclave" feed page — confirm identity before trusting as market.
- dark.fail reported **Archetyp Market seized** (German law enforcement) and showed most listed onions offline at fetch time; re-check before use.

## 5.5 Step-by-step: verifying a darkweb marketplace address

1. **Collect candidate addresses.** From two independent directories (tor.taxi and dark.fail), note the marketplace name and its v3 onion address (56 characters + `.onion`).
2. **Cross-check.** Verify the same address appears in both directories. If addresses differ, the one you're checking is likely a clone/phishing.
3. **Probe liveness.** Through Tor, attempt to reach the address. A 200 response means it's reachable; 301/503 means degraded; timeout means offline.
4. **Verify PGP.** Check the marketplace's published PGP key or canary against a known-good source. This confirms you're reaching the real service, not a lookalike.
5. **Record the result.** Note the probe result (HTTP code, title, timestamp) and the source of the address. Onion status is a snapshot — re-verify before each use.

## 6. How to access (installed on this device)
- `dw-search "query"` — Tor-routed DuckDuckGo Lite search.
- `dw-fetch URL [--text]` — Tor-routed fetch.
- `dw-curl ARGS URL` — curl through SOCKS5 `127.0.0.1:9050`.
- `dw-newexit` — rotate circuit/exit.
- `dw-status` — Tor state + exit IP.
- `https_proxy=http://127.0.0.1:8118` — HTTP proxy for arbitrary tools.
- Chromium: `--proxy-server="socks5://127.0.0.1:9050"`; omp browser: `PUPPETEER_PROXY=socks5://127.0.0.1:9050`.

## Glossary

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

## Sources

Compiled 2026-12-22 via Tor from: dark.fail, tor.taxi, Ahmia, DuckDuckGo Lite (Tor), plus clearnet research on AU-specific sources. Onion statuses are point-in-time probes, not live feeds.

Related: [AU Fraud Encyclopedia](/guide-darkweb-encyclopedia.html) · [Headless Carding Guide](/guide-headless.html) · [No-ID Methods Guide](/guide-no-id.html) · [Fraud & Carding Guide](/guide.html)
