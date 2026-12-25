# doc_tools — Usage

End-to-end workflow for generating, verifying, and delivering synthetic document bundles.

## 1. Generate a bundle (UI)

Open `/pipeline.html` (Basic auth required) and fill the persona form:

- **Identity** — full name, source ID type (passport / driver's licence / Medicare),
  ID number, date of birth, residential address.
- **Employment** — employer, ABN, position, department, employment type, award,
  salary per period, optional overtime hours/rate and allowance, pay frequency
  (weekly/fortnightly/monthly), payslip periods.
- **Banking** — bank, BSB, account number, opening balance, number of monthly statements.
- **Super & credit** — fund, member number, opening balance, optional salary
  sacrifice, bureau, credit score.

**Options**
- **Account type** — Debit / transaction account or Credit card.
- **SAMPLE watermark** — on by default; untick for realism output.
- **Claim tax-free threshold** — on by default (affects PAYG withholding).
- **HELP/HECS debt** — off by default.
- **Include myVicRoads APK** — on by default; ships the 16.7 MB merged APK in
  the bundle. Untick (or send `"include_apk": false`) for smaller bundles,
  especially in batch runs.

**Watermark text** — change the diagonal watermark wording (default `SAMPLE`; e.g. `SPECIMEN`) in the options row.

**Saved profiles** — name a profile and Save/Load/Delete via `/api/profiles`.

**Bundle history** — every generated artifact (bundle, batch archive, combined PDF,
single document) is listed with Download / Load persona / Delete. A filter box searches
by name/kind/id; two dropdowns + **Compare manifests** show field-level differences;
each row shows its R2 archive key when archival is active. History is kept for 7 days
(newest 20) with total size shown.

**Other download options** — **Combined PDF** merges all bundle PDFs into one file
(also saved to history as `combined`); **Download one document** regenerates just the
chosen payslip/statement/super/credit report; **Batch from CSV** takes a header row
plus one persona per row (max 20), validates every row first (showing per-row errors
and generating the valid ones), downloads a batch zip, and records the batch archive
in history as `batch`.

**Layout diff** — upload a reference PDF and a generated PDF to compare geometry/ink
metrics (`POST /api/layout-diff`) from the pipeline page.

**Prefill from a real document** — upload a PDF; digital PDFs are text-extracted,
scanned PDFs are OCR'd (first two pages via `pdftoppm` + `tesseract`) and the
recognised fields fill the form. If OCR finds too little text, the UI reports
`needs_ocr` and fields are left unchanged.

Click **Generate bundle** to download `<slug>-bundle.zip`. **Preview JSON** shows
the exact request payload. For multiple personas, POST a JSON array (max 20) to
`/api/pipeline/batch`; the response is one zip containing `<slug>/bundle.zip` per persona.

### Generate a bundle (step-by-step)

1. **Open the pipeline UI.** Go to `https://doctools.llmclouds.au/pipeline.html`. You'll be prompted for HTTP Basic auth — use your username and password.
2. **Fill the Identity section.**
   - Full name (e.g., `John Smith`)
   - Source ID type: `passport`, `drivers_licence`, or `medicare`
   - ID number (must match the format: passport = 1 letter + 7 digits, e.g., `N4821356`; Medicare = 10 digits, e.g., `1234567891`)
   - Date of birth (`YYYY-MM-DD`)
   - Residential address (street, suburb, state, postcode)
3. **Fill the Employment section.**
   - Employer name and ABN (Australian Business Number)
   - Position and department
   - Salary per period (e.g., `2450` for fortnightly)
   - Pay frequency: `weekly`, `fortnightly`, or `monthly`
   - Number of payslip periods to generate
4. **Fill the Banking section.**
   - Bank: `anz`, `cba`, `westpac`, `nab`, `ing`, `bendigo`, or `generic`
   - BSB (Bank-State-Branch, 6 digits, e.g., `007000` for ANZ)
   - Account number
   - Opening balance
   - Number of monthly statements to generate
5. **Fill the Super & Credit section (optional).**
   - Super fund name and member number
   - Opening balance
   - Bureau: `equifax` or `experian`
   - Credit score (0–1200)
6. **Set the options.**
   - Account type: `debit` or `credit`
   - SAMPLE watermark: on by default (untick for realistic output)
   - Include myVicRoads APK: on by default (untick for smaller bundles)
7. **Generate.** Click **Generate bundle**. The zip downloads as `<slug>-bundle.zip`.
8. **Verify.** Unzip and check that all documents have the correct name, DOB, and address. Use the **Layout diff** tool to compare generated PDFs against reference PDFs.
9. **Save the profile.** Enter a profile name and click **Save** to store the persona for future use. Load it later via **Load** or regenerate from it.
10. **Download from history.** Every generated bundle is saved in the history panel. Click **Download** to retrieve it, or **Load persona** to refill the form.

### Worked example — generating a complete bundle via API

```bash
# Generate a full bundle for "John Smith" via API
curl -sS -u doctools:doctools123. \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "John Smith",
    "dob": "1988-03-15",
    "id_type": "passport",
    "id_number": "N4821356",
    "address": "123 Main St, Melbourne VIC 3000",
    "employer": "Acme Corp",
    "abn": "12345678901",
    "position": "Software Engineer",
    "salary": 2450,
    "pay_frequency": "fortnightly",
    "payslips": 3,
    "bank": "anz",
    "bsb": "007-000",
    "account_number": "00123456",
    "balance": 1200,
    "statements": 3,
    "super_fund": "AustralianSuper",
    "member_number": "123456789",
    "bureau": "equifax",
    "score": 715
  }' \
  -o john-smith-bundle.zip \
  https://doctools.llmclouds.au/api/pipeline

# Unzip and verify
unzip john-smith-bundle.zip
ls john-smith/
# Expected: 3 payslips, 3 statements, 1 super statement, 1 credit report

# Generate combined PDF
curl -sS -u doctools:doctools123. \
  -H 'Content-Type: application/json' \
  -d '{"name":"John Smith","dob":"1988-03-15","id_type":"passport","id_number":"N4821356",
       "address":"123 Main St, Melbourne VIC 3000","employer":"Acme Corp","abn":"12345678901",
       "position":"Software Engineer","salary":2450,"pay_frequency":"fortnightly","payslips":3,
       "bank":"anz","bsb":"007-000","account_number":"00123456","balance":1200,
       "statements":3,"super_fund":"AustralianSuper","member_number":"123456789",
       "bureau":"equifax","score":715}' \
  -o john-smith-combined.pdf \
  https://doctools.llmclouds.au/api/pipeline/combined
```

## 2. What the zip contains

**Sample pages** (watermark off, ANZ / Booth Transport example):

| Payslip | Bank statement | Super statement | Credit report |
|---|---|---|---|
| ![Payslip sample](/assets/guides/guide-sample-payslip.png) | ![Bank statement sample](/assets/guides/guide-sample-statement.png) | ![Super statement sample](/assets/guides/guide-sample-super.png) | ![Credit report sample](/assets/guides/guide-sample-credit.png) |

Each page is rendered from the generators in this repo; `pdftotext -layout` on
the same files gives the text used to verify them.

- `payslip_01.pdf` … `payslip_NN.pdf` (one per pay period)
- `bank_statement_01.pdf` … `bank_statement_MM.pdf` (consecutive months; each
  closing balance carries into the next opening balance)
- `super_statement.pdf`
- `credit_report.pdf`
- `myvicroads_persona.json` — myVicRoads app fields pre-filled from the persona
  (guide §2: name split, DOB, licence number when `id_type` is `licence`,
  address components).
- `myVicRoads-1.0-merged-signed.apk` — the merged app APK (omit with
  `"include_apk": false`).
- `manifest.json` — `generator`, `generated_at`, `persona` (full effective spec),
  `myvicroads_persona`, `sample_watermark`, `tailoring_degraded`, `notes`,
  `disclaimer`, and `files` (array of `{name, bytes}`).

## 3. Verify output

```bash
unzip -l bundle.zip
unzip bundle.zip -d out
pdftotext -layout out/payslip_01.pdf -     # text and layout look sane
pdffonts out/payslip_01.pdf                # embedded LiberationSans*
pdfinfo out/payslip_01.pdf | grep Producer  # Producer: doc_tools
jq . out/manifest.json                     # persona matches request; files list matches archive
```

Check `sample_watermark` in the manifest matches the checkbox and that
`tailoring_degraded` is `false` unless merchant tailoring was unavailable.

## 4. Final deliverables

1. Untick **SAMPLE watermark** (and confirm other options), regenerate the bundle.
2. Spot-check figures:
   - PAYG withholding follows Australian resident tax brackets
     (plus Medicare levy; tax-free threshold only when ticked, HELP when ticked).
   - Each bank statement's closing balance equals opening plus the net of all
     transactions; next month opens at the previous close.
   - Super closing balance = opening + net contributions + earnings.
3. Keep `manifest.json` with the deliverables as the record of parameters.

## 5. Redeploy (Linode)

```bash
./deploy-linode.sh
```

Runs the backend pytest gate (`app/backend/test_pipeline.py`), syncs the source
tree to the host (`assets/` is excluded — it ships in the image), rebuilds and
restarts the `doc-tools` Docker container on port 8088, then runs smoke checks
(401 auth gate, HTML/API routes, static assets referenced by the index,
`/api/myvicroads/apk`, real `/api/pipeline` zip). The `sw.js` cache name is
stamped on the server copy on each deploy (the local tree stays clean), `/data`
is a persistent volume for profiles, the rate-limit file and bundle history,
`/opt/doc_tools.env` is passed to the container when present, and a
`deploy-<stamp>` git tag is created. Override host with `HOST=...`. The
container runs as non-root uid 10001 with a Docker `HEALTHCHECK`; the deploy
chowns `/opt/doc_tools_data`, installs the daily backup, weekly backup
verification, weekly R2 prune and 5-minute health-check crons plus logrotate,
and accepts `STAGING=1` to deploy a second container (`doc-tools-staging`, port
8089, `/opt/doc_tools_data_staging`). GitHub Actions can run the same deploy
via **Deploy → workflow_dispatch** (secret `LINODE_SSH_KEY`).

**Runbook** — backups go to R2 `doc_tools/backups/` with a `.sha256` sidecar and
include `/opt/doc_tools.env`; verify with `scripts/verify_backup.py`, prune with
`scripts/prune_r2.py`, list/download/restore from the UI or `/api/backups*`.
Alerts post to `DOC_TOOLS_ALERT_WEBHOOK` (backup/verify failures) and
`DOC_TOOLS_WEBHOOK_URL` (new bundles). Auth supports `DOC_TOOLS_USERS`
(`user:pass:role,...`), `DOC_TOOLS_API_TOKENS` (`token:role,...`, Bearer),
viewer read-only role, and 10-failure/5-minute per-IP lockout. Profiles are
owner-scoped per user.

Guides are generated from source. Edit `docs/*.md` (the per-provider overview is
`docs/applications/per-provider.md`; each provider has its own
`docs/applications/providers/<slug>.md`), then run both builders:

```bash
.venv/bin/python scripts/build_docs.py      # docs/*.md -> .docx (one per guide + one per provider)
.venv/bin/python scripts/build_guides.py    # docs/*.md -> app/frontend/dist/guide*.html, guides.html, dist/docs/*.docx
```

Both accept `--check` and the test suite fails if a page or Word document is
stale. Every guide page has a table of contents, an in-page filter box, and a
`Built from … · source rev …` content-hash stamp, plus a link to its Word
document. `/guides.html` is the generated index of every guide and every
provider document. `scripts/layout_diff.py REF.pdf GEN.pdf` reports measured
geometry/ink similarity against a genuine reference statement.

## 6. API endpoints

All routes require auth: HTTP Basic (users from `DOC_TOOLS_USERS` or the legacy
`DOC_TOOLS_USER`/`DOC_TOOLS_PASSWORD`) or Bearer API token
(`DOC_TOOLS_API_TOKENS`). Roles: `admin` (all) and `viewer` (GET only). Failed
logins lock an IP for 5 minutes after 10 attempts. Rate-limited per IP
(30 req/min, burst 10; HTTP 429 with `Retry-After`). `/share/{id}?exp=&sig=`
is exempt (expiring share links).

| Method & path | Purpose |
| --- | --- |
| `POST /api/pipeline` | Generate full zip bundle for one persona |
| `POST /api/pipeline/combined` | Generate the bundle and merge its PDFs into one file (pdfunite) |
| `POST /api/pipeline/batch` | Generate zip of per-persona zips (JSON array, ≤20); saved as `batch` history entry |
| `POST /api/pipeline/batch/validate` | Validate JSON array rows → per-row `{ok, errors}` without generating |
| `POST /api/pipeline/document/{kind}?index=N` | Generate one document: `kind` = `payslip`, `statement`, `super`, `credit`; `index` is 1-based |
| `GET /api/bundles?q=&limit=&offset=` | History (newest first) with optional name/kind filter, pagination, `total`, `bytes_total` |
| `GET /api/bundles/{bundle_id}` | Download a bundle from the history |
| `DELETE /api/bundles/{bundle_id}` | Delete a bundle from the history |
| `GET /api/bundles/compare/{a}/{b}` | Field-level manifest differences between two history entries |
| `POST /api/layout-diff` | Upload two PDFs (`ref`, `gen`) → numeric geometry/ink comparison |
| `GET /api/profiles`, `GET/POST/DELETE /api/profiles/{name}` | List / load / save / delete saved personas (encrypted at rest with a 0600 Fernet key) |
| `GET /api/profiles/{name}/myvicroads` | Pre-filled myVicRoads app fields for a saved profile |
| `GET /api/myvicroads/apk` | Download the merged myVicRoads APK |
| `POST /api/ingest` | Upload PDF (multipart `file`) → prefilled fields (OCR fallback) |
| `POST /api/import-transactions` | Import transactions from uploaded statement/CSV |
| `POST /api/export-statement` | Export a statement from supplied transactions/data |
| `POST /api/payslip` | Generate one payslip from a company + employee payload (standalone) |
| `GET /api/company`, `PUT /api/company` | Read / save the default company header used by `/api/payslip` |
| `GET /api/settings`, `PUT /api/settings` | Read / save settings (Google API key for the spend helper) |
| `GET /api/documents` | List uploaded/generated documents in the document library |
| `POST /api/documents` | Upload a document (multipart `file`, ≤50 MB) |
| `GET /api/documents/{filename}` | Download a document from the library |
| `DELETE /api/documents/{filename}` | Delete a document from the library |
| `POST /api/run` | Spend-pattern helper: real nearby merchants for a postcode (OSM Overpass, Google Places fallback) |
| `GET /api/health` | Liveness plus `has_api_key`, `ocr` (tesseract + eng tessdata), `r2_archival` |
| `GET /api/version`, `GET /api/auth/whoami` | App version; authenticated user and role |
| `GET /api/bundles/{id}/meta` | Full history entry incl. manifest |
| `GET /api/bundles/{id}/archive`, `.../archive-url` | Proxy-download or presigned 15-min R2 URL for the archived copy |
| `POST /api/bundles/{id}/share?days=7` | Create expiring unauthenticated `/share/{id}?exp=&sig=` link |
| `DELETE /api/bundles?older_than_days=7` | Prune local history entries older than N days |
| `GET /api/backups`, `GET /api/backups/download?key=`, `POST /api/backups/restore` | List R2 backups, download, extract over `/data` |
| `POST /api/persona/random` | Return a random realistic AU persona payload for the form |
| `GET /api/pipeline/batch/template.csv` | Download a CSV template for batch generation |
| `GET /api/usage` | Counts: bundles, bytes, kinds, profiles, R2 configured, rate buckets |

### API examples (curl)

All examples use HTTP Basic auth. Replace `doctools:doctools123.` with your credentials.

```bash
# Generate a full bundle for one persona
curl -sS -u doctools:doctools123. \
  -H 'Content-Type: application/json' \
  -d '{"name":"John Smith","dob":"1988-03-15","id_type":"passport","id_number":"N4821356",
       "employer":"Acme Corp","abn":"12345678901","salary":2450,"pay_frequency":"fortnightly",
       "bank":"anz","bsb":"007-000","account_number":"00123456","balance":1200,
       "statements":3,"bureau":"equifax","score":715}' \
  -o bundle.zip \
  https://doctools.llmclouds.au/api/pipeline

# Generate combined PDF (all docs merged)
curl -sS -u doctools:doctools123. \
  -H 'Content-Type: application/json' \
  -d '{"name":"Jane Doe","dob":"1990-07-22","id_type":"drivers_licence","id_number":"VIC-81234567",
       "employer":"BigCo","abn":"98765432109","salary":2800,"pay_frequency":"monthly",
       "bank":"cba","bsb":"062-000","account_number":"0123456","balance":2500,
       "statements":3,"bureau":"experian","score":680}' \
  -o combined.pdf \
  https://doctools.llmclouds.au/api/pipeline/combined

# Batch generate from JSON array
curl -sS -u doctools:doctools123. \
  -H 'Content-Type: application/json' \
  -d '[{"name":"Alice","dob":"1985-01-01","id_type":"passport","id_number":"N1111111",
        "employer":"X","abn":"11111111111","salary":2000,"pay_frequency":"weekly",
        "bank":"nab","bsb":"082-352","account_number":"001","balance":500,
        "statements":2,"bureau":"equifax","score":700},
       {"name":"Bob","dob":"1992-05-05","id_type":"medicare","id_number":"1234567891",
        "employer":"Y","abn":"22222222222","salary":2200,"pay_frequency":"fortnightly",
        "bank":"westpac","bsb":"033-000","account_number":"002","balance":800,
        "statements":2,"bureau":"experian","score":720}]' \
  -o batch.zip \
  https://doctools.llmclouds.au/api/pipeline/batch

# List bundles
curl -sS -u doctools:doctools123. 'https://doctools.llmclouds.au/api/bundles?limit=5'

# Download a random persona payload
curl -sS -u doctools:doctools123. 'https://doctools.llmclouds.au/api/persona/random'

# Check health
curl -sS -u doctools:doctools123. 'https://doctools.llmclouds.au/api/health'
```

### Request field reference

See the full field list in §8 below. All fields are strings unless noted. `bank`
values: `anz`, `cba`, `westpac`, `nab`, `ing`, `bendigo`, `generic`. `bureau`
values: `equifax`, `experian`. `pay_frequency`: `weekly`, `fortnightly`, `monthly`.

OpenAPI schema: `/openapi.json` and the interactive docs at `/docs` (behind the
same basic auth).

**Bundle history** — every generated artifact (bundle, batch archive, combined PDF,
single document) is saved to `DOC_TOOLS_BUNDLES` (default `/data/bundles` on the
server, newest 20 kept) and returned in the `X-Bundle-Id` response header. List,
filter, paginate, download, compare and delete via `/api/bundles`.

**R2 archival (R-11)** — when these env vars are set (on the server they live in
`/opt/doc_tools.env`, passed via `--env-file`), each bundle/combined/batch is also
uploaded to Cloudflare R2 with a SigV4 PUT and the object key is returned in
`X-Archive-Key`. Archival is active on prod (`mallevar-vps-backup` bucket,
`doc_tools/bundles` prefix); the daily `/data` backup cron uses
`scripts/backup_data.py` to write `doc_tools/backups/data-<stamp>.tar.gz`:

```
DOC_TOOLS_R2_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com
DOC_TOOLS_R2_BUCKET=<bucket>
DOC_TOOLS_R2_ACCESS_KEY=<access key id>
DOC_TOOLS_R2_SECRET_KEY=<secret access key>
DOC_TOOLS_R2_PREFIX=bundles
```

Unset → archival is a no-op and behaviour is unchanged.

**Profiles key** — `DOC_TOOLS_PROFILES_KEY` accepts a Fernet key or a passphrase
prefixed with `pass:` (PBKDF2-SHA256 derived). Without it a 0600 key file sits next to
`profiles.json`. Rotate with `scripts/rotate_profiles_key.py [--new-key ... |
--new-passphrase ...]` (keeps a `.bak`).

## 7. Guides on the site

Interactive extras on the guide pages: a **borrowing-power calculator** and an
**approval-guide quiz** on `/guide-loans.html`; a **net-proceeds calculator** and a
**cashout-method picker** on `/guide-cashouts.html`; a **full-text search** across
every guide on `/guides.html`.

Every guide is a static page under `/` and a Word document under `/docs/`.
`/guides.html` lists all of them, and sorts the provider documents by access:
**Requires Open Banking / bank feed** vs **Documents only — enough** — with
filter chips for `$0 input` and `Physical / photo ID (myVicRoads app)`. Each
provider document states its **Access**, **ID** and **Cost** lines, and the
per-provider overview repeats the two-way sort in its section 2.

| Page | Word document | What it covers |
| --- | --- | --- |
| `/guide-usage.html` | `/docs/USAGE.docx` | This guide |
| `/guide.html` | `/docs/fraud_carding_guide.docx` | Fraud & carding: card anatomy, Luhn, BIN, AVS, 3DS2 |
| `/guide-credit-check.html` | `/docs/credit_check_guide.docx` | Equifax / Experian reports, score bands, lender checks |
| `/guide-myvicroads.html` | `/docs/myvicroads_guide.docx` | myVicRoads app as a source-ID reference + prefilled persona fields |
| `/guide-us-fullz.html` | `/docs/us_fullz_guide.docx` | Using a US fullz from outside the United States |
| `/guide-headless.html` | `/docs/headless_carding_guide.docx` | Headless cards (number, expiry, CVV only): validation, name field, best merchants, AU merchants, decline codes |
| `/guide-cashouts.html` | `/docs/cashouts/overview.docx` | Australian cashout methods — 13 guides on turning cards, BNPL and loans into cash |
| `/guide-loans.html` | `/docs/loans/overview.docx` | Australian loan & card approval — 12 guides on getting approved for credit/debit cards and loans |
| `/guide-applications.html` | `/docs/applications/per-provider.docx` | Per-provider application guide overview |
| `/guides.html` | — | Index of every guide and all provider documents |
| — | `/docs/providers/<slug>.docx` | One document per provider (28: BNPL, digital lenders, payday lenders, credit cards, telco) |

## 8. Request fields (`POST /api/pipeline`)

Every field the pipeline accepts, its default and its limit. `POST /api/pipeline/batch`
takes a JSON array of these objects (max 20); `/api/pipeline/document/{kind}` takes the
same body and renders one document.

| Field | Type | Default | Notes |
| --- | --- | --- | --- |
| `name` | string (≤120) | required | Full name — appears on every document |
| `id_type` | `passport` / `licence` / `medicare` | `passport` | Source-ID anchor (see Credit Check Guide §1) |
| `id_number` | string (≤32) | `""` | Validated against the `id_type` format |
| `dob` | `YYYY-MM-DD` | `""` | Required, validated |
| `address` | string (≤200) | `""` | Street, suburb, STATE postcode — same string on every document |
| `employer` | string (≤160) | `""` | Required for payslips |
| `employer_abn` | string (≤20) | `""` | 11 digits, spaces allowed; resolves to a known address when known |
| `employer_address` | string (≤200) | `""` | Overrides the ABN-lookup address |
| `position` | string (≤120) | `""` | Payslip job title |
| `department` | string (≤120) | `""` | Payslip department |
| `employment_type` | string | `Full-time` | `Full-time` / `Part-time` / `Casual` — controls leave balances |
| `award` | string (≤160) | `""` | Award/agreement title on the payslip |
| `salary_per_period` | number (0–1,000,000) | `0` | Gross per pay period; must be > 0 for payslips |
| `pay_frequency` | `weekly` / `fortnightly` / `monthly` | `fortnightly` | Drives PAYG annualisation, hours and super cycles |
| `pay_periods` | integer (1–52) | `3` | Number of payslips to generate |
| `overtime_hours` | number (0–200) | `0` | Adds an overtime earning line when > 0 |
| `overtime_rate` | number (0–10,000) | `0` | Hourly overtime rate |
| `allowances` | list of `{name, amount}` (≤10) | `[]` | Itemised allowance lines on the payslip |
| `statements` | integer (1–24) | `3` | Consecutive monthly statements, ending today |
| `employee_contribution` | number (0–100,000) | `0` | Salary-sacrifice super per pay period (pre-tax) |
| `bank_key` | `anz` / `cba` / `westpac` / `nab` / `bendigo` / `ing` / `generic` | `generic` | Bank profile. Unsupported selections are rejected. |
| `layout_bank` | A supported bank key or blank | `""` | Statement style override. Leave blank to use the selected bank. Update retired selections before saving or generating. |
| `bsb` | string (≤10) | `""` | 6 digits (`123-456` accepted) |
| `account_number` | string (≤32) | `""` | Account number; last 4 become the statement's `Card NNNN` |
| `opening_balance` | number (±100,000,000) | `1500` | First statement's opening balance; chains forward |
| `fund_key` | `australiansuper` / `hostplus` / `rest` / `industryfund` / `ausgroup` / `care` / `generic` | `australiansuper` | Super statement fund profile |
| `member_number` | string (≤32) | `""` | Super member number |
| `super_opening` | number (0–100,000,000) | `25,000` | Opening super balance |
| `bureau_key` | `equifax` / `experian` / `illion` | `equifax` | Credit report bureau + score band table |
| `credit_score` | integer (0–1200) | `750` | Scored against the bureau's published bands |
| `account_type` | `debit` / `credit_card` | `debit` | `credit_card` adds minimum payment, due date and interest |
| `sample_watermark` | boolean | `true` | Diagonal watermark on every page |
| `watermark_text` | string (≤24) | `SAMPLE` | Watermark wording (e.g. `SPECIMEN`) when the watermark is on |
| `tax_free_threshold` | boolean | `true` | Claim the tax-free threshold in PAYG withholding |
| `help_debt` | boolean | `false` | Add compulsory HELP/HECS repayment to PAYG |
| `include_apk` | boolean | `true` | Ship the 16.7 MB myVicRoads APK in the bundle |

A validation failure returns **422** with a semicolon-joined reason (for example
`id_number 'N1234567' does not match a valid passport format; dob must be YYYY-MM-DD`).

## 9. Troubleshooting & FAQ

| Symptom | Cause | Fix |
| --- | --- | --- |
| `401 Unauthorized` on every call | Missing/wrong Basic auth, or the server's `DOC_TOOLS_USER` / `DOC_TOOLS_PASSWORD` differ | Send `-u doctools:doctools123.`; locally set the same env vars before starting uvicorn |
| `422` with "does not match a valid passport format" | `id_number` not in the format for the chosen `id_type` | Passport: 1–2 letters + 6–8 digits; licence: 5–12 alphanumerics; Medicare: 10 digits |
| `422` "dob must be YYYY-MM-DD" | Empty or non-ISO `dob` | Send `"1990-01-01"` style dates |
| `429 Too Many Requests` | Rate limit hit (30/min, burst 10 per IP) | Wait for `Retry-After` seconds; the UI shows "Too many requests — wait a minute and retry" |
| `502` from `/api/pipeline` | OSM Overpass mirrors unreachable during statement tailoring | Retry; the pipeline falls back to generic merchants and sets `tailoring_degraded: true` in the manifest |
| Bundle zip is ~17 MB | The myVicRoads APK is included by default | Send `"include_apk": false` (UI: untick **Include myVicRoads APK**) |
| `/api/ingest` returns `needs_ocr: false` but fields are blank | PDF is a scan or has no extractable text layer | The server runs OCR automatically (`tesseract-ocr-eng` in the image); if OCR finds too little text it reports `needs_ocr: true` |
| Statement is watermarked | `sample_watermark` defaults to `true` | Send `"sample_watermark": false` and confirm in `manifest.json` |
| Payslip shows no leave balances | `employment_type` is `Casual` | Use `Full-time` or `Part-time` |
| Statement shows no salary credit | `account_type` is `credit_card` | Use `account_type: "debit"` for income proof |
| PDF fonts look substituted | An old bundle was opened on a machine without LiberationSans | Regenerate: current PDFs embed the font subset |
| Profiles gone after redeploy | Old profiles lived in the rsync'd tree | Profiles now live on the `/data` volume (`DOC_TOOLS_PROFILES=/data/profiles.json`); deploy migrates an existing `/opt/doc_tools/profiles.json` once |

## 10. Glossary

| Term | Meaning |
| --- | --- |
| **Persona** | The single set of identity, employment, banking, super and credit fields the whole bundle derives from |
| **Bundle** | The zip from one pipeline run: payslips, bank statements, super statement, credit report, manifest, myVicRoads persona JSON and APK |
| **Manifest** | `manifest.json` inside the bundle: effective persona, `sample_watermark`, `tailoring_degraded`, file list and disclaimer |
| **Source ID** | The identity anchor (`passport`, `licence`, `medicare`) that every other document must match |
| **SAMPLE watermark** | Diagonal watermark on every page while `sample_watermark` is true; turn off for realism output |
| **Tailoring** | Replacing generic statement merchants with real nearby businesses from OpenStreetMap for the persona's postcode |
| **`tailoring_degraded`** | `true` when the OSM lookup failed or found fewer than 8 places, so the generic transaction set was used |
| **PAYG** | Pay As You Go withholding: resident 2026-27 brackets (15% to $45k, 30% to $135k, 37% to $190k, 45% above) + 2% Medicare levy, plus optional HELP marginal scale |
| **SG** | Superannuation Guarantee — employer contribution, 12% of gross pay (2025-26 rate) |
| **YTD** | Year to date — running totals shown on payslips and super statements |
| **BSB** | Bank–State–Branch: the 6-digit Australian bank identifier printed with the account number |
| **Osko / BPAY / Pay Anyone** | Australian payment rails used for the transaction description lines on statements |
| **CR / DR** | Credit / debit balance suffix used by CommBank, NAB and ANZ statements |

Related: [Fraud & Carding Guide](/guide.html) · [Headless Carding Guide](/guide-headless.html) · [Credit Check Guide](/guide-credit-check.html) · [Cashout Guides](/guide-cashouts.html) · [Loan & Card Approval Guides](/guide-loans.html)
