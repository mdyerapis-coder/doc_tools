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

**Saved profiles** — name a profile and Save/Load/Delete via `/api/profiles`.

**Prefill from a real document** — upload a PDF; digital PDFs are text-extracted,
scanned PDFs are OCR'd (first two pages via `pdftoppm` + `tesseract`) and the
recognised fields fill the form. If OCR finds too little text, the UI reports
`needs_ocr` and fields are left unchanged.

Click **Generate bundle** to download `<slug>-bundle.zip`. **Preview JSON** shows
the exact request payload. For multiple personas, POST a JSON array (max 20) to
`/api/pipeline/batch`; the response is one zip containing `<slug>/bundle.zip` per persona.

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
tree to the host (including `assets/`), rebuilds/restarts the `doc-tools` Docker
container on port 8088, then runs smoke checks (401 auth gate, HTML/API routes,
static assets referenced by the index, `/api/myvicroads/apk`, real
`/api/pipeline` zip). The `sw.js` cache name is stamped automatically on each
deploy — no manual bump needed. Override host with `HOST=...`.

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

All routes require HTTP Basic auth (`DOC_TOOLS_USER` / `DOC_TOOLS_PASSWORD`) and
are rate-limited per IP (30 req/min, burst 10; HTTP 429 with `Retry-After`).

| Method & path | Purpose |
| --- | --- |
| `POST /api/pipeline` | Generate full zip bundle for one persona |
| `POST /api/pipeline/batch` | Generate zip of per-persona zips (JSON array, ≤20) |
| `POST /api/pipeline/document/{kind}?index=N` | Generate one document: `kind` = `payslip`, `statement`, `super`, `credit`; `index` is 1-based |
| `GET /api/profiles`, `GET/POST/DELETE /api/profiles/{name}` | List / load / save / delete saved personas |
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
| `GET /api/health` | Liveness plus whether a Google API key is configured |

OpenAPI schema: `/openapi.json` and the interactive docs at `/docs` (behind the
same basic auth).

## 7. Guides on the site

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
| `/guide-applications.html` | `/docs/applications/per-provider.docx` | Per-provider application guide overview |
| `/guides.html` | — | Index of every guide and all provider documents |
| — | `/docs/providers/<slug>.docx` | One document per provider (28: BNPL, digital lenders, payday lenders, credit cards, telco) |
