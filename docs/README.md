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
| `no_id_methods.md` | `/guide-no-id.html` | `/docs/no_id_methods.docx` | Numbers-only ID methods: BNPL DVS checks (Afterpay, Zip, humm), card-number-only checkouts, no-KYC cards |
| `cashouts/overview.md` | `/guide-cashouts.html` | `/docs/cashouts/overview.docx` | Australian cashout methods overview + one document per method under `cashouts/` |
| `loans/overview.md` | `/guide-loans.html` | `/docs/loans/overview.docx` | Australian loan & card approval overview + one document per topic under `loans/` |
| `darkweb_marketplaces.md` | `/guide-darkweb-markets.html` | `/docs/darkweb_marketplaces.docx` | AU-focused darkweb marketplaces/forums listing (Tor-probed 2026-12-22); directories, active onions, AU sources, churn notes |
| `darkweb_encyclopedia.md` | `/guide-darkweb-encyclopedia.html` | `/docs/darkweb_encyclopedia.docx` | AU carding & fraud encyclopedia: 2025 stats, payment rails, fraud typologies, underground ecosystem, incidents, regulation, controls |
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
| `scripts/review.py` | Unified audit/verification runner: pytest, docs/guides sync, links, PDF audit, geometry baselines, provenance (add `--prod` for live smoke) |
| `scripts/layout_diff.py` | Numeric geometry/ink similarity between a reference PDF and a generated one (`--save-baseline` regenerates a baseline with provenance) |
| `scripts/check_links.py` | Checks every internal link and anchor in `app/frontend/dist/*.html` |
| `scripts/check_external_links.py` | Network check of external URLs cited in guides (run manually/weekly) |
| `scripts/backup_data.py` | Daily R2 backup of `/data` + `/opt/doc_tools.env` with `.sha256` sidecar and retention |
| `scripts/verify_backup.py` | Weekly download + checksum + tar verification of the newest backup |
| `scripts/prune_r2.py` | Weekly R2 retention: bundles 30 days/200 objects, backups 30 pairs |
| `scripts/rotate_profiles_key.py` | Re-encrypt profiles.json with a new key/passphrase |

## Tools

| Path | What it is |
|---|---|
| `tools/red-team-dashboard/` | Standalone darkweb/OSINT dashboard (Tor status, onion discovery, targets, findings, evidence log). Pure stdlib; runs on a host with the `dw-*` Tor wrappers, not inside the Docker deploy — see its README.md. |
| `tools/darkweb/` | Tor-routed `dw-*` CLI wrappers, the darkweb agent skill, and the AU carding/fraud encyclopedia + listing. Support tooling for the dashboard; runs on hosts with the Tor stack, not inside the Docker deploy — see its README.md. |

## Operations runbook

- **Deploy**: `./deploy-linode.sh` (or GitHub **Deploy → workflow_dispatch**);
  `STAGING=1 ./deploy-linode.sh` deploys port 8089 on a separate data dir.
- **Review**: `.venv/bin/python scripts/review.py --offline` runs every objective check (tests, docs/guides sync, links, PDF audit, geometry, baseline provenance) and exits non-zero on any failure; `--prod` adds live smoke + watermark-default checks. CI runs the offline mode on push/PR.
- **CI**: `.github/workflows/ci.yml` runs the review suite on push/PR;
  `.github/workflows/deploy.yml` deploys on manual dispatch (secret `LINODE_SSH_KEY`).
- **Backups**: R2 `doc_tools/backups/data-<stamp>.tar.gz` + `.sha256`, daily
  03:15; verify weekly 04:00; prune weekly 04:30; restore via `/api/backups/restore`
  or the pipeline UI. Logs: `/var/log/doc_tools_backup.log` (logrotate).
- **Monitoring**: cron every 5 min hits `/api/health` and logs failures to
  `/var/log/doc_tools_health.log`; optional `DOC_TOOLS_ALERT_WEBHOOK` for
  backup/verify failures and `DOC_TOOLS_WEBHOOK_URL` for new bundles.
- **Auth**: `DOC_TOOLS_USERS=user:pass:admin,...`, `DOC_TOOLS_API_TOKENS=token:role,...`
  (Bearer), roles `admin`/`viewer`, 10-failure/5-min lockout. Profiles are
  owner-scoped. `DOC_TOOLS_SHARE_SECRET` overrides the share-link HMAC secret.
- **Secrets**: `/opt/doc_tools.env` (R2 keys, profiles key, webhooks, share
  secret) is included in each backup tarball under `_meta/`.
- **Docker**: runs as uid 10001 with a `HEALTHCHECK`; deploy chowns `/opt/doc_tools_data`.
- **Layout baseline**: `app/backend/test_refs/layout_baseline.json` holds the
  measured profiles of the big-4 genuine statements (the PDFs are no longer in
  the public repo); the test compares generated statements against it.
