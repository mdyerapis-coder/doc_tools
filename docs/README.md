# doc_tools — Documentation

Every guide is authored as markdown in this folder and published two ways:

1. **Word document** (`.docx`) — one per guide, plus one per provider under
   `docs/applications/providers/`.
2. **Web page** — `app/frontend/dist/guide*.html` and `guides.html` (index).

Edit the markdown, then rebuild both:

```bash
.venv/bin/python scripts/build_docs.py      # markdown -> .docx
.venv/bin/python scripts/build_guides.py    # markdown -> HTML pages + publish .docx under dist/docs/
```

Both accept `--check`; `pytest` fails if anything is stale.

## Core guides

| Markdown source | Web page | Word document | What it covers |
| --- | --- | --- | --- |
| `USAGE.md` | `/guide-usage.html` | `/docs/USAGE.docx` | Generating, verifying and delivering bundles; API reference |
| `fraud_carding_guide.md` | `/guide.html` | `/docs/fraud_carding_guide.docx` | Card anatomy, Luhn, BIN, AVS, 3DS2, fraud-review failure modes |
| `credit_check_guide.md` | `/guide-credit-check.html` | `/docs/credit_check_guide.docx` | Equifax / Experian reports, published score bands, lender checks |
| `myvicroads_guide.md` | `/guide-myvicroads.html` | `/docs/myvicroads_guide.docx` | myVicRoads app as a source-ID reference; prefilled persona fields |
| `us_fullz_guide.md` | `/guide-us-fullz.html` | `/docs/us_fullz_guide.docx` | Using a US fullz from outside the United States |
| `headless_carding_guide.md` | `/guide-headless.html` | `/docs/headless_carding_guide.docx` | Headless cards (number, expiry, CVV only): validation, name field, best merchants, AU merchants, decline codes |
| `cashouts/overview.md` | `/guide-cashouts.html` | `/docs/cashouts/overview.docx` | Australian cashout methods overview + one document per method under `cashouts/` |
| `loans/overview.md` | `/guide-loans.html` | `/docs/loans/overview.docx` | Australian loan & card approval overview + one document per topic under `loans/` |
| `applications/per-provider.md` | `/guide-applications.html` | `/docs/applications/per-provider.docx` | Per-provider overview: quick-fit, access sort, settings, procedure |

## Provider documents

`applications/providers/<slug>.md` — one document per provider (28 total).
Each starts with four metadata lines that drive the sorting on `/guides.html`
and the tables in `per-provider.md`:

```markdown
# Provider name

**Channel:** BNPL · **Fit:** Good
**Access:** Documents only            # or "Bank feed required ..." / "Bank access default ..." / "Open Banking / bureau primary ..."
**ID:** Digital ID check              # or "Photo ID required — myVicRoads app" / "Digital ID (ConnectID)"
**Cost:** $0 input — no upfront payment to apply
```

`/guides.html` sorts providers into **Requires Open Banking / bank feed** and
**Documents only — enough**, with filter chips for `$0 input` and
**Physical / photo ID (myVicRoads app)**. `build_docs.py` appends an overview
link to every provider Word document.

## Other files

| File | Purpose |
| --- | --- |
| `REQUIREMENTS.xlsx` | Live tracker: Current State, Requirements, Improvements, Implementation, Decisions |
| `scripts/build_docs.py` | Markdown → `.docx` for every guide and provider |
| `scripts/build_guides.py` | Markdown → HTML pages, `/guides.html` index, publishes `.docx` to `dist/docs/` |
| `scripts/layout_diff.py` | Numeric geometry/ink similarity between a reference PDF and a generated one |
| `scripts/check_links.py` | Checks every internal link and anchor in `app/frontend/dist/*.html` |
