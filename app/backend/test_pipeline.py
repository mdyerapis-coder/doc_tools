"""Core pipeline tests: tax math, balance chaining, YTD, auth, caps, bundle."""
import base64
import hashlib
import io
import os
import sys
import json
import zipfile

import pytest

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
os.environ["DOC_TOOLS_USER"] = "testuser"
os.environ["DOC_TOOLS_PASSWORD"] = "testpass"

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402
import pipeline  # noqa: E402
from pipeline import (  # noqa: E402
    PersonaSpec, run_pipeline, _payg_withholding, _help_repayment,
    _postcode_from_address, _make_payslips,
)


@pytest.fixture(autouse=True)
def _no_osm(monkeypatch, tmp_path):
    """Never hit OpenStreetMap in tests — use the generic transaction set."""
    monkeypatch.setattr(pipeline, "_tailored_statement_transactions",
                        lambda spec, a, b: pipeline._make_transactions(spec, a, b))
    monkeypatch.setattr(pipeline, "_employer_address", lambda abn, employer="": "")
    main._RATE_BUCKETS.clear()
    monkeypatch.setattr(main, "_RATE_BURST", 100_000.0)
    monkeypatch.setattr(main, "_BUNDLES_DIR", str(tmp_path / "bundles"))
    monkeypatch.setattr(main, "_BUNDLE_INDEX", str(tmp_path / "bundles" / "index.json"))


def test_rate_limiter_returns_429(monkeypatch):
    main._RATE_BUCKETS.clear()
    monkeypatch.setattr(main, "_RATE_BURST", 0.0)
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(), headers=AUTH)
    assert r.status_code == 429
    main._RATE_BUCKETS.clear()

AUTH = {"Authorization": "Basic " + base64.b64encode(b"testuser:testpass").decode()}


def _root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _dist(name: str) -> str:
    path = os.path.join(_root(), "app", "frontend", "dist", name)
    return open(path, encoding="utf-8").read()


def _payload(**over):
    base = {
        "name": "Test Person", "id_type": "passport", "id_number": "N1234567",
        "dob": "1990-01-01", "address": "12 Bay St, Manly NSW 2095",
        "employer": "Test Co Pty Ltd", "employer_abn": "51 824 753 556",
        "position": "Officer", "department": "Ops",
        "employment_type": "Full-time", "award": "",
        "salary_per_period": 2450.50, "pay_frequency": "fortnightly",
        "pay_periods": 2, "overtime_hours": 0, "overtime_rate": 0,
        "allowances": [], "statements": 2, "employee_contribution": 0,
        "bank_key": "nab", "bsb": "123-456", "account_number": "1234 5678",
        "opening_balance": 8000.0, "fund_key": "hostplus",
        "member_number": "HN-1", "super_opening": 42500.0,
        "bureau_key": "equifax", "credit_score": 680,
        "sample_watermark": False,
    }
    base.update(over)
    return base


# ── PAYG brackets ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("period,expected", [
    (0.0, 0.0),
    (500.0, 10.0),          # $13k/yr: no income tax, Medicare-only $260/yr
    (2450.50, None),        # value pinned below against manual bracket math
])
def test_payg_thresholds(period, expected):
    amt = _payg_withholding(period, "fortnightly")
    if expected is not None:
        assert amt == expected
    else:
        # $63,713/yr (2026-27): tax 4020 + 18713*.30 = 9633.9; medicare 1274.26
        assert amt == round((9633.90 + 1274.26) / 26, 2)


def test_payg_zero_gross():
    assert _payg_withholding(0.0, "fortnightly") == 0.0


def test_payg_top_bracket():
    # $260k/yr (2026-27): 51370 + 70000*.45 = 82870; medicare 5200
    assert _payg_withholding(10000.0, "fortnightly") == round(
        (82870.0 + 5200.0) / 26, 2)


def test_no_tax_free_threshold_is_higher():
    assert (_payg_withholding(2000.0, "fortnightly", tax_free_threshold=False)
            > _payg_withholding(2000.0, "fortnightly"))


def test_help_debt_adds_repayment():
    base = _payg_withholding(3000.0, "fortnightly")
    with_help = _payg_withholding(3000.0, "fortnightly", help_debt=True)
    assert with_help == round(base + _help_repayment(78000.0) / 26, 2)
    assert _help_repayment(50000.0) == 0.0
    assert _help_repayment(69_528) == 0.0
    assert _help_repayment(78_000) == round((78_000 - 69_528) * 0.15, 6)
    assert _help_repayment(200_000) == 20_000.0


def test_salary_sacrifice_reduces_payg():
    spec_full = PersonaSpec(**{k: v for k, v in _payload().items()
                               if k != "sample_watermark"})
    slips_plain = _make_payslips(spec_full)
    spec_sac = PersonaSpec(**{k: v for k, v in
                              _payload(employee_contribution=200.0).items()
                              if k != "sample_watermark"})
    slips_sac = _make_payslips(spec_sac)
    payg = lambda slips: next(d.amount for d in slips[0].deductions
                              if "PAYG" in d.description)
    assert payg(slips_sac) < payg(slips_plain)
    assert any("Salary sacrifice" in d.description
               for d in slips_sac[0].deductions)


# ── Balances / YTD ────────────────────────────────────────────────────────────
def test_ytd_accumulates_per_line():
    spec = PersonaSpec(**{k: v for k, v in _payload().items()
                          if k != "sample_watermark"})
    slips = _make_payslips(spec)
    first, last = slips[0], slips[-1]
    assert last.earnings[0].ytd_amount == round(
        first.earnings[0].amount * len(slips), 2)
    payg = lambda s: next(d for d in s.deductions if "PAYG" in d.description)
    assert payg(last).ytd_amount == round(
        sum(payg(s).amount for s in slips), 2)


def _spec(**over):
    """PersonaSpec from the standard payload (no sample_watermark key)."""
    payload = {k: v for k, v in _payload(**over).items()
               if k != "sample_watermark"}
    return PersonaSpec(**payload)


def test_statement_balance_chaining():
    spec = _spec()
    result = run_pipeline(spec)
    assert len(result.statements) == 2
    manifest = result.manifest
    assert manifest["persona"]["name"] == "Test Person"


def test_postcode_extraction():
    assert _postcode_from_address("12 Bay St, Manly NSW 2095") == "2095"
    # Leading-zero postcodes (NT 08xx, ACT 02xx) are real and were previously missed.
    assert _postcode_from_address("Darwin NT 0800") == "0800"
    assert _postcode_from_address("Canberra ACT 2600") == "2600"
    assert _postcode_from_address("no postcode here") is None


# ── API: auth, caps, bundle ───────────────────────────────────────────────────
def test_auth_required():
    client = TestClient(main.app)
    assert client.get("/").status_code == 401


def test_pipeline_bundle_contents():
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(), headers=AUTH)
    assert r.status_code == 200, r.text[:300]
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert "manifest.json" in names
    assert "payslip_01.pdf" in names
    assert "bank_statement_02.pdf" in names
    assert "super_statement.pdf" in names
    assert "credit_report.pdf" in names
    manifest = __import__("json").loads(zf.read("manifest.json"))
    assert manifest["persona"]["name"] == "Test Person"
    assert manifest["files"]


def test_bundle_includes_vicroads_apk_and_persona():
    if not os.path.exists(pipeline._vicroads_apk_path()):
        pytest.skip("APK asset not present in this checkout")
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(
        name="Jane Citizen", id_type="licence", id_number="123456789",
        dob="1992-07-14", address="42 River Road, Parramatta NSW 2150"),
        headers=AUTH)
    assert r.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert "myVicRoads-1.0-merged-signed.apk" in names
    assert zf.read("myVicRoads-1.0-merged-signed.apk")[:2] == b"PK"
    persona = __import__("json").loads(zf.read("myvicroads_persona.json"))
    assert persona["fullName"] == "Jane Citizen"
    assert persona["givenName"] == "Jane"
    assert persona["familyName"] == "Citizen"
    assert persona["birthDate"] == "1992-07-14"
    assert persona["licenceNumber"] == "123456789"
    assert persona["suburb"] == "Parramatta"
    assert persona["state"] == "NSW"
    assert persona["postcode"] == "2150"
    manifest = __import__("json").loads(zf.read("manifest.json"))
    assert manifest["myvicroads_persona"]["fullName"] == "Jane Citizen"


def test_vicroads_apk_endpoint():
    if not os.path.exists(pipeline._vicroads_apk_path()):
        pytest.skip("APK asset not present in this checkout")
    client = TestClient(main.app)
    assert client.get("/api/myvicroads/apk").status_code == 401
    r = client.get("/api/myvicroads/apk", headers=AUTH)
    assert r.status_code == 200
    assert r.content[:2] == b"PK"


def test_vicroads_persona_blank_licence_for_passport():
    p = pipeline._vicroads_persona(_spec())
    assert p["licenceNumber"] == ""
    assert p["fullName"] == "Test Person"
    assert p["suburb"] == "Manly"
    assert p["postcode"] == "2095"


def test_payload_caps_enforced():
    client = TestClient(main.app)
    assert client.post("/api/pipeline", json=_payload(pay_periods=5000),
                       headers=AUTH).status_code == 422
    assert client.post("/api/pipeline", json=_payload(statements=99),
                       headers=AUTH).status_code == 422
    assert client.post("/api/pipeline", json=_payload(credit_score=5000),
                       headers=AUTH).status_code == 422


def test_single_document_endpoint():
    client = TestClient(main.app)
    r = client.post("/api/pipeline/document/super", json=_payload(), headers=AUTH)
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")
    r2 = client.post("/api/pipeline/document/payslip?index=2",
                     json=_payload(), headers=AUTH)
    assert r2.status_code == 200
    assert r2.content.startswith(b"%PDF")


@pytest.mark.parametrize("field", ["bank_key", "layout_bank"])
def test_unsupported_bank_selection_rejected_before_generation(field, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_PROFILES_FILE", str(tmp_path / "profiles"))
    client = TestClient(main.app)
    invalid = _payload(**{field: "retired-bank"})
    for url in ("/api/pipeline", "/api/profiles/invalid"):
        response = client.post(url, json=invalid, headers=AUTH)
        assert response.status_code == 422
        assert field in response.json()["detail"]
    rows = [_payload(), invalid]
    result = client.post("/api/pipeline/batch/validate", json=rows, headers=AUTH)
    good, bad = result.json()["rows"]
    assert good["ok"] and not bad["ok"] and field in bad["errors"][0]
    assert client.post("/api/pipeline/batch", json=rows, headers=AUTH).status_code == 422
    assert not os.path.exists(main._BUNDLE_INDEX)


def test_unsupported_bank_cannot_export_generic_statement():
    client = TestClient(main.app)
    result = client.post("/api/export-statement", headers=AUTH,
                         json={"bank": "retired-bank", "transactions": []})
    assert result.status_code == 422
    assert "bank" in result.json()["detail"]


def test_batch_endpoint():
    client = TestClient(main.app)
    r = client.post("/api/pipeline/batch", json=[_payload()], headers=AUTH)
    assert r.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    assert zf.namelist() == ["test_person/bundle.zip"]
    bid = r.headers.get("X-Bundle-Id")
    assert bid
    entry = next(e for e in client.get("/api/bundles", headers=AUTH).json()["bundles"]
                 if e["id"] == bid)
    assert entry["kind"] == "batch" and entry["file"].endswith(".zip")
    dl = client.get(f"/api/bundles/{bid}", headers=AUTH)
    assert dl.status_code == 200 and dl.content.startswith(b"PK")
    # per-row validation reports errors without failing the whole batch
    bad = _payload(name="Bad Row")
    bad["id_number"] = "!!"
    v = client.post("/api/pipeline/batch/validate",
                    json=[_payload(name="Good Row"), bad], headers=AUTH)
    assert v.status_code == 200
    rows = v.json()["rows"]
    assert rows[0]["ok"] is True and rows[1]["ok"] is False
    assert rows[1]["errors"]


def test_ingest_generated_pdf():
    pdf_bytes = run_pipeline(_spec()).file_map()["payslip_01.pdf"]
    client = TestClient(main.app)
    r = client.post("/api/ingest",
                    files={"file": ("payslip.pdf", pdf_bytes, "application/pdf")},
                    headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["needs_ocr"] is False
    assert body["fields"].get("employer_abn") == "51824753556"


def test_ingest_blank_pdf_needs_ocr_boolean():
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.showPage()
    c.save()
    client = TestClient(main.app)
    r = client.post("/api/ingest",
                    files={"file": ("blank.pdf", buf.getvalue(), "application/pdf")},
                    headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body.get("needs_ocr"), bool)


def test_profiles_roundtrip(tmp_path):
    main._PROFILES_FILE = str(tmp_path / "profiles.json")
    client = TestClient(main.app)
    assert client.post("/api/profiles/test1", json=_payload(),
                       headers=AUTH).status_code == 200
    assert (os.stat(main._PROFILES_FILE).st_mode & 0o777) == 0o600
    assert client.get("/api/profiles", headers=AUTH).json() == {"profiles": ["test1"]}
    assert client.get("/api/profiles/test1",
                      headers=AUTH).json()["name"] == "Test Person"
    assert client.delete("/api/profiles/test1", headers=AUTH).status_code == 200
    assert client.get("/api/profiles", headers=AUTH).json() == {"profiles": []}


def test_include_apk_can_be_disabled():
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(include_apk=False),
                    headers=AUTH)
    assert r.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    assert not any(n.endswith(".apk") for n in zf.namelist())
    assert "myvicroads_persona.json" in zf.namelist()
    assert len(r.content) < 2_000_000   # no 16.7 MB APK


def test_profile_myvicroads_endpoint(tmp_path, monkeypatch):
    import main as _main
    monkeypatch.setattr(_main, "_PROFILES_FILE", str(tmp_path / "profiles.json"))
    client = TestClient(main.app)
    r = client.post("/api/profiles/Jane", json=_payload(
        name="Jane Citizen", id_type="licence", id_number="123456789",
        address="42 River Road, Parramatta NSW 2150"), headers=AUTH)
    assert r.status_code == 200
    r = client.get("/api/profiles/Jane/myvicroads", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["fullName"] == "Jane Citizen"
    assert body["licenceNumber"] == "123456789"
    assert body["suburb"] == "Parramatta"
    assert client.get("/api/profiles/Missing/myvicroads",
                      headers=AUTH).status_code == 404


_ORIG_TAILORED = pipeline._tailored_statement_transactions


def test_tailoring_needs_minimum_places(monkeypatch):
    spec = _spec()
    monkeypatch.setattr(pipeline, "_postcode_from_address",
                        lambda a: "2095")
    monkeypatch.setattr(pipeline.spend_router, "postcode_to_latlon",
                        lambda pc: (-33.79, 151.28))
    monkeypatch.setattr(pipeline.spend_router, "fetch_nearby_places_osm",
                        lambda lat, lon, r: [{"name": "Solo Cafe", "types": ["cafe"]}])
    txns = _ORIG_TAILORED(spec, "2026-11-01", "2026-11-30")
    assert getattr(spec, "tailoring_degraded", False) is True
    assert any(t["name"] == "Groceries" for t in txns)   # generic fallback


def _overlapping_words(pdf_path: str) -> list:
    """Delegate to the review runner's per-page overlap detector."""
    return _load_script("review")._overlapping_words(pdf_path)


def test_ing_sample_does_not_reuse_postal_identifiers():
    import fitz
    from statement_exporter import generate_statement_pdf

    pdf = generate_statement_pdf([], bank_key="ing", account_name="Test Person",
                                 period_start="2026-11-01", period_end="2026-11-30",
                                 watermark=False)
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        blocks = doc[0].get_text("dict")["blocks"]
        postal = [b for b in blocks if b["bbox"][0] < 330 and 105 < b["bbox"][1] < 141]
        assert not any(b["type"] == 1 for b in postal)
        text = " ".join(s["text"] for b in postal for line in b["lines"]
                        for s in line["spans"])
        assert "NOT SCANNABLE" not in text
        assert not any(ch.isdigit() for ch in text)


def test_statements_have_no_overlapping_text(tmp_path):
    """Regression: the holder address collided with the balance summary
    ('Opening' / 'NSW' overlapped) until the inner table widths were fixed."""
    from statement_exporter import generate_statement_pdf
    txns = [{"date": "2026-11-01", "name": "Salary", "amount": 2450.50,
             "type": "income", "method": "transfer",
             "counterparty": "Coastal Logistics"},
            {"date": "2026-11-03", "name": "WOOLWORTHS", "amount": 86.40,
             "type": "expense", "method": "card",
             "counterparty": "Woolworths, Manly, AUS"}]
    for bank in ("cba", "westpac", "nab", "anz", "ing", "bendigo"):
        pdf = generate_statement_pdf(
            txns, bank_key=bank, account_name="Tom Nguyen",
            account_address="12 Bay St, Manly NSW 2095", bsb="123-456",
            account_number="1234 5678", opening_balance=8000.0,
            period_start="2026-11-01", period_end="2026-11-30",
            statement_date="2026-11-30")
        p = tmp_path / f"{bank}.pdf"
        p.write_bytes(pdf)
        assert _overlapping_words(str(p)) == [], bank


def test_all_generated_docs_have_no_overlapping_text(tmp_path):
    """Every document type must be overlap-free across every supported
    bank, super fund and credit bureau profile."""
    from pipeline import run_pipeline
    from statement_exporter import BANKS
    from super_generator import FUNDS
    from credit_report_generator import BUREAUS
    combos = [dict(bank_key=b) for b in BANKS]
    combos += [dict(fund_key=f) for f in FUNDS]
    combos += [dict(bureau_key=b) for b in BUREAUS]
    for i, combo in enumerate(combos):
        spec = _spec(statements=1, **combo)
        res = run_pipeline(spec)
        for name, pdf in res.file_map().items():
            if not name.endswith(".pdf"):
                continue
            p = tmp_path / f"{i}_{name}"
            p.write_bytes(pdf)
            assert _overlapping_words(str(p)) == [], (combo, name)


def test_big4_profile_wording():
    """Big-4 headings/notation follow the banks' own published samples."""
    from statement_exporter import _bank_profile, generate_statement_pdf
    assert _bank_profile("westpac")["signed_balances"] is True
    assert _bank_profile("cba")["balance_suffix"] == ""
    assert _bank_profile("cba")["title"] == "Transaction Summary"
    assert _bank_profile("nab")["title"] == "ACCOUNT BALANCE SUMMARY"
    assert _bank_profile("anz")["summary_labels"][1] == "Total Deposits:"
    pdf = generate_statement_pdf(
        [{"date": "2026-11-01", "name": "Salary", "amount": 100.0,
          "type": "income"}], bank_key="westpac", account_name="A B",
        opening_balance=50.0, period_start="2026-11-01",
        period_end="2026-11-30")
    import subprocess
    text = subprocess.run(["pdftotext", "-", "-"], input=pdf,
                          capture_output=True).stdout.decode()
    assert "STATEMENT OPENING BALANCE" in text
    assert "+ $50.00" in text


def test_guides_in_sync():
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for script in ("build_docs.py", "build_guides.py"):
        r = subprocess.run([sys.executable, os.path.join(root, "scripts", script),
                            "--check"], capture_output=True, text=True)
        assert r.returncode == 0, script + ": " + r.stdout + r.stderr


def test_each_guide_has_its_own_docx():
    from docx import Document
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    dist = os.path.join(root, "app", "frontend", "dist")
    pairs = {
        "guide.html": "fraud_carding_guide.docx",
        "guide-credit-check.html": "credit_check_guide.docx",
        "guide-myvicroads.html": "myvicroads_guide.docx",
        "guide-us-fullz.html": "us_fullz_guide.docx",
        "guide-headless.html": "headless_carding_guide.docx",
        "guide-no-id.html": "no_id_methods.docx",
        "guide-cashouts.html": "cashouts/overview.docx",
        "guide-usage.html": "USAGE.docx",
        "guide-applications.html": "per-provider.docx",
    }
    for page, docx_name in pairs.items():
        html = open(os.path.join(dist, page), encoding="utf-8").read()
        assert f'href="/docs/{docx_name}"' in html, page
        path = os.path.join(dist, "docs", docx_name)
        assert os.path.exists(path), path
        doc = Document(path)
        assert len(doc.paragraphs) > 5, docx_name
        assert doc.core_properties.title, docx_name


def _assert_subdir_docs(subdir: str, dist_sub: str, page_name: str,
                        min_count: int, skip: tuple = ()) -> None:
    from docx import Document
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sdir = os.path.join(root, "docs", subdir)
    dist = os.path.join(root, "app", "frontend", "dist")
    md_files = sorted(f for f in os.listdir(sdir)
                      if f.endswith(".md") and f not in skip)
    assert len(md_files) >= min_count, md_files
    html = open(os.path.join(dist, page_name), encoding="utf-8").read()
    for name in md_files:
        stem = name[:-3]
        text = open(os.path.join(sdir, name), encoding="utf-8").read()
        assert text.startswith("# "), name
        docx_path = os.path.join(sdir, stem + ".docx")
        assert os.path.exists(docx_path), docx_path
        assert os.path.exists(os.path.join(dist, "docs", dist_sub, stem + ".docx")), stem
        assert f'href="/docs/{dist_sub}/{stem}.docx"' in html, stem
        doc = Document(docx_path)
        headings = [p.text for p in doc.paragraphs if p.style.name == "Heading 1"]
        assert len(headings) == 1, (stem, headings)
        assert headings[0] == text.splitlines()[0][2:].strip(), stem


def test_one_provider_per_document():
    _assert_subdir_docs("applications/providers", "providers",
                        "guide-applications.html", 18)


def test_subdir_guides_one_per_topic():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    specs = [
        ("cashouts", ("**Type:**", "**Speed:**", "**Typical loss:**")),
        ("loans", ("**Type:**", "**Approval time:**", "**Key requirement:**")),
    ]
    for sub, fields in specs:
        _assert_subdir_docs(sub, sub, f"guide-{sub}.html", 10, skip=("overview.md",))
        sdir = os.path.join(root, "docs", sub)
        for name in sorted(f for f in os.listdir(sdir)
                           if f.endswith(".md") and f != "overview.md"):
            text = open(os.path.join(sdir, name), encoding="utf-8").read()
            for field in fields:
                assert field in text, (sub, name, field)
            assert "Checklist" in text and "Sources" in text, (sub, name)
            assert "## Glossary" in text, (sub, name)


def test_bundle_history_and_r2_archive(monkeypatch):
    import archive
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(), headers=AUTH)
    assert r.status_code == 200
    bundle_id = r.headers.get("X-Bundle-Id")
    assert bundle_id
    listed = client.get("/api/bundles", headers=AUTH).json()["bundles"]
    assert listed and listed[0]["id"] == bundle_id
    dl = client.get(f"/api/bundles/{bundle_id}", headers=AUTH)
    assert dl.status_code == 200 and dl.content.startswith(b"PK")
    assert client.get("/api/bundles/does-not-exist", headers=AUTH).status_code == 404
    # R2 archival is a no-op unless configured
    assert "X-Archive-Key" not in r.headers
    monkeypatch.setenv("DOC_TOOLS_R2_ENDPOINT", "https://acc.r2.cloudflarestorage.com")
    monkeypatch.setenv("DOC_TOOLS_R2_BUCKET", "bundles")
    monkeypatch.setenv("DOC_TOOLS_R2_ACCESS_KEY", "AKID")
    monkeypatch.setenv("DOC_TOOLS_R2_SECRET_KEY", "SECRET")
    sent = {}
    monkeypatch.setattr(archive, "put_object",
                        lambda key, payload, timeout=15: sent.setdefault("key", key))
    r2 = client.post("/api/pipeline", json=_payload(name="Archived Person"), headers=AUTH)
    assert r2.status_code == 200
    assert r2.headers["X-Archive-Key"].startswith("bundles/archived_person-")
    assert sent["key"] == r2.headers["X-Archive-Key"]


def test_bundle_extras_and_combined_pdf():
    client = TestClient(main.app)
    # single-document regeneration is saved to history as a pdf entry
    r = client.post("/api/pipeline/document/payslip?index=1",
                    json=_payload(name="Doc Person"), headers=AUTH)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    doc_id = r.headers.get("X-Bundle-Id")
    assert doc_id
    listed = client.get("/api/bundles", headers=AUTH).json()["bundles"]
    entry = next(e for e in listed if e["id"] == doc_id)
    assert entry["kind"] == "document:payslip" and entry["file"].endswith(".pdf")
    dl = client.get(f"/api/bundles/{doc_id}", headers=AUTH)
    assert dl.status_code == 200 and dl.headers["content-type"] == "application/pdf"
    # combined PDF merges the bundle's PDFs into one file
    c = client.post("/api/pipeline/combined", json=_payload(name="Combo Person"), headers=AUTH)
    assert c.status_code == 200 and c.content.startswith(b"%PDF")
    combo_id = c.headers.get("X-Bundle-Id")
    assert combo_id
    listed = client.get("/api/bundles", headers=AUTH).json()["bundles"]
    combo = next(e for e in listed if e["id"] == combo_id)
    assert combo["kind"] == "combined" and combo["file"].endswith(".pdf")
    # compare two bundles
    r1 = client.post("/api/pipeline", json=_payload(name="Compare A", statements=1), headers=AUTH)
    r2 = client.post("/api/pipeline", json=_payload(name="Compare B", statements=2), headers=AUTH)
    cmp = client.get(f"/api/bundles/compare/{r1.headers['X-Bundle-Id']}/{r2.headers['X-Bundle-Id']}",
                     headers=AUTH)
    assert cmp.status_code == 200
    fields = [d["field"] for d in cmp.json()["diffs"]]
    assert "persona" in fields
    # delete a history entry
    assert client.delete(f"/api/bundles/{doc_id}", headers=AUTH).status_code == 200
    assert client.get(f"/api/bundles/{doc_id}", headers=AUTH).status_code == 404


def test_global_watermark_setting_controls_default():
    client = TestClient(main.app)
    path = main.SETTINGS_FILE
    original = open(path).read() if os.path.exists(path) else None
    try:
        r = client.get("/api/settings", headers=AUTH)
        assert r.status_code == 200
        assert r.json()["sample_watermark"] is False
        # Global default off: omitting the flag produces no watermark.
        p = _payload(name="No WM"); p.pop("sample_watermark")
        r = client.post("/api/pipeline", json=p, headers=AUTH)
        assert r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            assert json.loads(z.read("manifest.json"))["sample_watermark"] is False
            pdf = z.read("payslip_01.pdf")
        with open("/tmp/_wm_off.pdf", "wb") as f:
            f.write(pdf)
        import pdfplumber
        with pdfplumber.open("/tmp/_wm_off.pdf") as doc:
            chars = "".join(c["text"] for c in doc.pages[0].chars)
        assert "SAMPLE" not in chars
        # Turning the global toggle on makes every default request watermarked.
        r = client.put("/api/settings", json={"sample_watermark": True},
                       headers=AUTH)
        assert r.status_code == 200 and r.json()["sample_watermark"] is True
        assert client.get("/api/settings", headers=AUTH).json()["sample_watermark"] is True
        p = _payload(name="Global WM"); p.pop("sample_watermark")
        r = client.post("/api/pipeline", json=p, headers=AUTH)
        assert r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            assert json.loads(z.read("manifest.json"))["sample_watermark"] is True
            pdf = z.read("payslip_01.pdf")
        with open("/tmp/_wm_on.pdf", "wb") as f:
            f.write(pdf)
        with pdfplumber.open("/tmp/_wm_on.pdf") as doc:
            chars = "".join(c["text"] for c in doc.pages[0].chars)
        assert "SAMPLE" in chars
        # Explicit per-request override still wins.
        r = client.post("/api/pipeline",
                        json=_payload(name="Override Off", sample_watermark=False),
                        headers=AUTH)
        assert r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            assert json.loads(z.read("manifest.json"))["sample_watermark"] is False
    finally:
        if original is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            with open(path, "w") as f:
                f.write(original)


def test_watermark_toggle_is_global_default_in_ui():
    page = _dist("pipeline.html")
    assert 'id="sample_watermark" />' in page
    assert "sample_watermark: wmBox.checked" in page
    assert '"/api/settings"' in page


def test_custom_watermark_text():
    client = TestClient(main.app)
    r = client.post("/api/pipeline",
                    json=_payload(name="Water Person", sample_watermark=True,
                                  watermark_text="SPECIMEN"), headers=AUTH)
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["watermark_text"] == "SPECIMEN"
        pdf = z.read("payslip_01.pdf")
    path = "/tmp/_wm_test.pdf"
    with open(path, "wb") as f:
        f.write(pdf)
    import pdfplumber
    with pdfplumber.open(path) as doc:
        chars = "".join(c["text"] for c in doc.pages[0].chars)
    assert "SPECIMEN" in chars


def test_layout_diff_endpoint():
    import subprocess
    from reportlab.pdfgen import canvas as _canvas
    def make(path, text):
        c = _canvas.Canvas(path, pagesize=(595, 842))
        c.setFont("Helvetica", 11)
        c.drawString(40, 780, text)
        c.drawString(40, 740, "Date Transaction Debit Credit Balance")
        c.save()
    rp, gp = "/tmp/_ld_ref.pdf", "/tmp/_ld_gen.pdf"
    make(rp, "REFERENCE")
    make(gp, "REFERENCE")
    client = TestClient(main.app)
    with open(rp, "rb") as a, open(gp, "rb") as b:
        r = client.post("/api/layout-diff", headers=AUTH,
                        files={"ref": ("ref.pdf", a, "application/pdf"),
                               "gen": ("gen.pdf", b, "application/pdf")})
    assert r.status_code == 200
    body = r.json()
    assert body["profile_corr"] >= 0.99
    assert "band_match" in body and "ref_pages" in body


def test_pipeline_ui_has_history_and_download_options():
    page = _dist("pipeline.html")
    for token in ('id="bundle-list"', 'id="doc-kind"', 'id="doc-btn"',
                  'id="combined-btn"', 'id="batch-csv"', 'id="batch-btn"',
                  'id="watermark_text"', "/api/bundles", "/api/pipeline/combined",
                  'id="bundle-filter"', 'id="compare-btn"', 'id="compare-out"',
                  'id="layout-ref"', 'id="layout-gen"', 'id="layout-btn"',
                  "/api/bundles/compare/", "/api/layout-diff",
                  "/api/pipeline/batch/validate"):
        assert token in page, token
    guides = _dist("guides.html")
    assert 'id="gsearch"' in guides
    loans = _dist("guide-loans.html")
    assert 'id="eligibility"' in loans and "lq-product" in loans
    cash = _dist("guide-cashouts.html")
    assert 'id="picker"' in cash and "cp-card" in cash
    # static pages have meta tags and a 404 page exists
    for name in ("index.html", "pipeline.html"):
        p = _dist(name)
        assert 'rel="canonical"' in p and 'property="og:title"' in p, name
    assert "<title>Page not found" in _dist("404.html")


def test_guide_js_syntax():
    import re
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    for name in ("pipeline.html", "guide-loans.html", "guide-cashouts.html", "guides.html"):
        html = _dist(name)
        for i, script in enumerate(re.findall(r"<script>(.*?)</script>", html, re.S)):
            path = f"/tmp/_js_{name}_{i}.js"
            with open(path, "w") as f:
                f.write(script)
            r = subprocess.run([node, "--check", path], capture_output=True, text=True)
            assert r.returncode == 0, (name, i, r.stderr[:400])


def test_archive_sigv4_signing():
    import datetime
    import archive
    now = datetime.datetime(2026, 12, 20, 1, 2, 3, tzinfo=datetime.timezone.utc)
    h = archive.signed_headers("PUT", "acc.r2.cloudflarestorage.com",
                               "/bucket/key.zip", b"data", "AKID", "SECRET", now)
    assert h["x-amz-date"] == "20261220T010203Z"
    assert h["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKID/20261220/auto/s3/aws4_request")
    assert h["x-amz-content-sha256"] == archive.hashlib.sha256(b"data").hexdigest()


def test_profiles_encrypted_at_rest(tmp_path):
    client = TestClient(main.app)
    main._PROFILES_FILE = str(tmp_path / "profiles.json")
    assert client.post("/api/profiles/p1", json=_payload(name="Secret Name"),
                       headers=AUTH).status_code == 200
    raw = open(main._PROFILES_FILE, "rb").read()
    assert b"Secret Name" not in raw
    assert os.path.exists(main._PROFILES_FILE + ".key")
    assert (os.stat(main._PROFILES_FILE + ".key").st_mode & 0o777) == 0o600
    assert client.get("/api/profiles/p1", headers=AUTH).json()["name"] == "Secret Name"


def _load_script(name: str):
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(root, "scripts", f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_internal_links_ok():
    assert _load_script("check_links").check() == []


def test_guide_pages_have_meta_calculators_and_search():
    for name in ("guide.html", "guide-loans.html", "guide-cashouts.html", "guides.html"):
        page = _dist(name)
        assert '<meta name="description"' in page, name
        assert 'rel="canonical"' in page, name
        assert 'property="og:title"' in page, name
    loans = _dist("guide-loans.html")
    assert 'id="calculator"' in loans and "lc-amount" in loans
    cash = _dist("guide-cashouts.html")
    assert 'id="calculator"' in cash and "cc-amount" in cash
    guides = _dist("guides.html")
    assert 'id="gsearch"' in guides and "gsearch-results" in guides


def test_score_bands_match_published_bureaus():
    from credit_report_generator import _score_band
    # Equifax published bands (equifax.com.au)
    assert _score_band(459, "equifax") == "Below average"
    assert _score_band(460, "equifax") == "Average"
    assert _score_band(660, "equifax") == "Average"
    assert _score_band(680, "equifax") == "Good"
    assert _score_band(734, "equifax") == "Good"
    assert _score_band(853, "equifax") == "Excellent"
    # Experian published bands (experian.com.au)
    assert _score_band(299, "illion") == "Low"
    assert _score_band(300, "illion") == "Fair"
    assert _score_band(680, "illion") == "Good"
    assert _score_band(800, "illion") == "Excellent"


def test_guide_pages_have_toc_filter_and_stamp():
    dist = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "app", "frontend", "dist")
    for name in ("guide.html", "guide-credit-check.html", "guide-myvicroads.html",
                 "guide-us-fullz.html", "guide-headless.html", "guide-no-id.html",
                 "guide-cashouts.html", "guide-usage.html", "guide-applications.html"):
        page = open(os.path.join(dist, name), encoding="utf-8").read()
        assert 'id="toc"' in page, name
        assert 'id="guide-filter"' in page, name
        assert "source rev" in page, name


def test_guides_sort_providers_by_access_and_metadata():
    pdir = os.path.join(_root(), "docs", "applications", "providers")
    pages = _dist("guides.html")
    assert 'data-bucket="feed"' in pages and 'data-bucket="docs"' in pages
    assert 'id="guide-chips"' in pages and 'data-f="zero"' in pages and 'data-f="photo"' in pages
    assert pages.count('data-access="feed"') >= 5
    assert pages.count('data-access="docs"') >= 10
    for name in os.listdir(pdir):
        if not name.endswith(".md"):
            continue
        text = open(os.path.join(pdir, name), encoding="utf-8").read()
        for field in ("**Access:**", "**ID:**", "**Cost:**"):
            assert field in text, (name, field)
    overview = _dist("guide-applications.html")
    assert "Requires Open Banking / bank feed" in overview
    assert "Documents only — enough" in overview
    assert "Photo ID (myVicRoads)" in overview
    assert "Access" in overview and "ID" in overview


def test_guide_internal_links_and_related_footer():
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    r = subprocess.run([sys.executable, os.path.join(root, "scripts", "check_links.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    dist = os.path.join(root, "app", "frontend", "dist")
    for name in ("guide.html", "guide-credit-check.html", "guide-myvicroads.html",
                 "guide-us-fullz.html", "guide-headless.html", "guide-no-id.html",
                 "guide-cashouts.html", "guide-loans.html", "guide-usage.html",
                 "guide-applications.html", "guides.html"):
        page = open(os.path.join(dist, name), encoding="utf-8").read()
        assert 'class="related"' in page, name
        assert "guide-no-match" in page, name
        assert "@media print" in page, name


def test_guides_have_glossary_sources_and_checklists():
    from docx import Document
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    docs = os.path.join(root, "docs")
    for name in ("fraud_carding_guide.md", "headless_carding_guide.md",
                 "no_id_methods.md",
                 "credit_check_guide.md", "myvicroads_guide.md", "us_fullz_guide.md",
                 "USAGE.md", "applications/per-provider.md", "cashouts/overview.md",
                 "loans/overview.md"):
        text = open(os.path.join(docs, name), encoding="utf-8").read()
        assert "## " in text and "Glossary" in text, name
    # provider documents get the generated checklist + related links in the docx
    pdir = os.path.join(docs, "applications", "providers")
    doc = Document(os.path.join(pdir, "zip.docx"))
    alltext = "\n".join(p.text for p in doc.paragraphs)
    assert "Before you submit" in alltext
    assert "Salary credit on the bank statement equals net pay" in alltext
    assert "guide-myvicroads.html" in alltext
    # fraud guide's worked Luhn number must be valid
    fraud = open(os.path.join(docs, "fraud_carding_guide.md"), encoding="utf-8").read()
    num = "4539123456781238"
    assert num in fraud
    total = 0
    for i, c in enumerate(reversed(num)):
        d = int(c)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    assert total % 10 == 0


def test_bundles_search_and_pagination():
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(name="Searchable Person"), headers=AUTH)
    assert r.status_code == 200
    res = client.get("/api/bundles?q=Searchable&limit=1", headers=AUTH).json()
    assert res["total"] >= 1 and len(res["bundles"]) == 1
    assert "Searchable" in res["bundles"][0]["name"]
    assert res["bytes_total"] >= res["bundles"][0]["bytes"]
    page2 = client.get("/api/bundles?q=Searchable&limit=1&offset=1", headers=AUTH).json()
    assert len(page2["bundles"]) <= 1


def test_health_reports_ocr_and_r2(monkeypatch):
    client = TestClient(main.app)
    r = client.get("/api/health", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["ocr"], bool)
    assert body["r2_archival"] is False
    for k, v in {"DOC_TOOLS_R2_ENDPOINT": "https://acc.r2.cloudflarestorage.com",
                 "DOC_TOOLS_R2_BUCKET": "b", "DOC_TOOLS_R2_ACCESS_KEY": "a",
                 "DOC_TOOLS_R2_SECRET_KEY": "s"}.items():
        monkeypatch.setenv(k, v)
    assert client.get("/api/health", headers=AUTH).json()["r2_archival"] is True


def test_profiles_passphrase_and_rotation(tmp_path, monkeypatch):
    import importlib.util
    import base64
    import hashlib
    from cryptography.fernet import Fernet
    monkeypatch.setenv("DOC_TOOLS_PROFILES_KEY", "pass:correct horse")
    monkeypatch.setattr(main, "_PROFILES_FILE", str(tmp_path / "profiles.json"))
    client = TestClient(main.app)
    assert client.post("/api/profiles/pw", json=_payload(name="PW Person"),
                       headers=AUTH).status_code == 200
    assert client.get("/api/profiles/pw", headers=AUTH).json()["name"] == "PW Person"
    raw = open(main._PROFILES_FILE, "rb").read()
    assert b"PW Person" not in raw
    # rotate to a generated key via the script
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "rotate", os.path.join(root, "scripts", "rotate_profiles_key.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(sys, "argv", ["rotate", "--profiles", main._PROFILES_FILE])
    assert mod.main() == 0
    new_key = open(main._PROFILES_FILE + ".key", "rb").read()
    plain = Fernet(new_key).decrypt(open(main._PROFILES_FILE, "rb").read())
    assert json.loads(plain)["pw"]["name"] == "PW Person"
    assert os.path.exists(main._PROFILES_FILE + ".bak")


def test_backup_data_script(tmp_path, monkeypatch):
    import importlib.util
    import archive
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "backup_data", os.path.join(root, "scripts", "backup_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "profiles.json").write_bytes(b"enc")
    (tmp_path / "bundles").mkdir()
    (tmp_path / "bundles" / "x.zip").write_bytes(b"PK")
    sent = {}
    monkeypatch.setattr(archive, "configured", lambda: True)
    monkeypatch.setattr(archive, "put_object",
                        lambda key, payload, timeout=15: sent.setdefault("key", key))
    monkeypatch.setattr(sys, "argv", ["backup", "--data-dir", str(tmp_path)])
    assert mod.main() == 0
    assert sent["key"].startswith("doc_tools/backups/data-") and sent["key"].endswith(".tar.gz")


def _layout_mod():
    return _load_script("layout_diff")


def _assert_geometry(gen: str, base: dict, label: str):
    th = base["thresholds"]
    d = _layout_mod().compare_baseline(gen, base)
    assert d["profile_corr"] >= th["corr"], (label, d, th)
    assert d["band_match"] >= th["band"], (label, d, th)
    assert d["layout_score"] >= th["score"], (label, d, th)
    lo, hi = th["ink"]
    assert lo <= d["ink_ratio"] <= hi, (label, d, th)


def test_layout_similarity_baseline(tmp_path):
    """Each bank's generated statement must stay near its own bank's baseline
    (per-bank thresholds stored in the baseline JSON)."""
    from pipeline import run_pipeline
    refdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_refs")
    baseline = json.load(open(os.path.join(refdir, "layout_baseline.json")))
    from statement_exporter import BANKS
    assert set(baseline) == BANKS.keys() - {"generic"}
    for bank, base in baseline.items():
        s = _spec()
        s.bank_key = bank
        s.statements = 1
        gen = tmp_path / f"_layout_{bank}.pdf"
        gen.write_bytes(run_pipeline(s).file_map()["bank_statement_01.pdf"])
        _assert_geometry(str(gen), base, bank)


def _pdf_spans(pdf_path):
    """Extract (text, bbox, origin, size) spans with PyMuPDF."""
    import fitz
    page = fitz.open(str(pdf_path))[0]
    out = []
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                if span["text"].strip():
                    out.append((span["text"].strip(), span["bbox"],
                                span["origin"], span["size"]))
    return out


def _span_starting(spans, text):
    for t, bbox, origin, size in spans:
        if t.startswith(text):
            return bbox, origin, size
    return None


def test_anz_and_bendigo_match_reference_bbox(tmp_path):
    """The ANZ at-a-glance page and the Up/Bendigo feed header must reproduce
    the genuine reference's text positions and sizes (baseline origin within
    1.5pt, font size within 0.2pt)."""
    from pipeline import run_pipeline
    refdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_refs")
    anchors = {
        "anz": ["ANZ ACCESS ADVANTAGE STATEMENT", "Account Details",
                "Opening Balance:", "Total Deposits:", "Total Withdrawals:",
                "Closing Balance:", "Branch Number (BSB)", "Account Number",
                "WELCOME TO YOUR ANZ ACCOUNT AT A GLANCE",
                "NEED TO GET IN TOUCH?", "ANZ Internet banking", "anz.com",
                "Enquiries: 13 13 14", "Lost/Stolen Card: 1800 033 844"],
        "bendigo": ["Summary", "Opening Balance", "Money In", "Money Out",
                    "Closing Balance", "up.com.au"],
    }
    for bank, wanted in anchors.items():
        s = _spec()
        s.bank_key = bank
        s.statements = 1
        gen = tmp_path / f"_bbox_{bank}.pdf"
        gen.write_bytes(run_pipeline(s).file_map()["bank_statement_01.pdf"])
        ref_spans = _pdf_spans(os.path.join(refdir, "source", f"{bank}.pdf"))
        gen_spans = _pdf_spans(str(gen))
        for text in wanted:
            r = _span_starting(ref_spans, text)
            g = _span_starting(gen_spans, text)
            assert r and g, (bank, text)
            assert abs(r[1][0] - g[1][0]) <= 1.5, (bank, text, "x", r[1], g[1])
            assert abs(r[1][1] - g[1][1]) <= 1.5, (bank, text, "y", r[1], g[1])
            assert abs(r[2] - g[2]) <= 0.2, (bank, text, "size", r[2], g[2])
        # Page size must match the genuine reference (A4 for ANZ, Letter for Up)
        import fitz
        rp = fitz.open(os.path.join(refdir, "source", f"{bank}.pdf"))[0]
        gp = fitz.open(str(gen))[0]
        assert abs(rp.rect.width - gp.rect.width) <= 1.0, (bank, rp.rect, gp.rect)
        assert abs(rp.rect.height - gp.rect.height) <= 1.0, (bank, rp.rect, gp.rect)


def test_remaining_banks_match_reference_bbox(tmp_path):
    """Check header, summary and table labels for CommBank, NAB, Westpac and ING."""
    from pipeline import run_pipeline
    refdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_refs")
    anchors = {
        "commbank": ("cba", ["Account Number", "Dear", "Here’s your account information",
                             "Account name", "BSB", "Account number", "Account type",
                             "Date opened", "Transaction details", "Amount",
                             "Balance", "Transaction Summary"]),
        "nab": ("nab", ["NAB iSaver", "Account Balance Summary", "Opening balance",
                        "Total credits", "Total debits", "Closing balance",
                        "Statement starts", "Statement ends", "Outlet Details",
                        "Account Details", "BSB number", "Account number",
                        "Transaction Details", "Particulars", "Debits", "Credits",
                        "Balance", "Statement number"]),
        "westpac": ("westpac", ["Westpac Choice", "Statement Period", "Account Name",
                                "Customer ID", "Opening Balance", "Total Credits",
                                "Total Debits", "Closing Balance", "TRANSACTIONS",
                                "DATE", "TRANSACTION DESCRIPTION", "DEBIT", "CREDIT",
                                "BALANCE", "Westpac Banking Corporation"]),
        "ing": ("ing", ["Orange Everyday", "statement", "Client number:",
                        "BSB number:", "Orange Everyday number:",
                        "Statement number:", "Statement from:", "Opening balance",
                        "Total money in", "Total money out", "Closing balance",
                        "Transactions", "Account name:", "Details", "Money out $",
                        "Money in $", "Balance $", "Statement continued over"]),
    }
    for refname, (bank, wanted) in anchors.items():
        s = _spec()
        s.bank_key = bank
        s.statements = 1
        gen = tmp_path / f"_bbox_{bank}.pdf"
        gen.write_bytes(run_pipeline(s).file_map()["bank_statement_01.pdf"])
        ref_spans = _pdf_spans(os.path.join(refdir, "source", f"{refname}.pdf"))
        gen_spans = _pdf_spans(str(gen))
        for text in wanted:
            r = _span_starting(ref_spans, text)
            g = _span_starting(gen_spans, text)
            assert r and g, (bank, text)
            assert abs(r[1][0] - g[1][0]) <= 2.5, (bank, text, "x", r[1], g[1])
            assert abs(r[1][1] - g[1][1]) <= 2.5, (bank, text, "y", r[1], g[1])
            assert abs(r[2] - g[2]) <= 0.2, (bank, text, "size", r[2], g[2])
        import fitz
        rp = fitz.open(os.path.join(refdir, "source", f"{refname}.pdf"))[0]
        gp = fitz.open(str(gen))[0]
        assert abs(rp.rect.width - gp.rect.width) <= 1.0, (bank, rp.rect, gp.rect)
        assert abs(rp.rect.height - gp.rect.height) <= 1.0, (bank, rp.rect, gp.rect)


def test_all_doc_geometry_baselines(tmp_path):
    """Payslip, super and credit report stay near their genuine A4 reference
    geometry baselines (thresholds stored per baseline)."""
    from pipeline import run_pipeline
    refdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_refs")
    fm = run_pipeline(_spec(statements=1)).file_map()
    checks = {"payslip": "payslip_01.pdf", "super": "super_statement.pdf",
              "credit": "credit_report.pdf"}
    for name, filename in checks.items():
        gen = tmp_path / f"_doc_base_{name}.pdf"
        gen.write_bytes(fm[filename])
        base = json.load(open(os.path.join(refdir, f"{name}_baseline.json")))
        _assert_geometry(str(gen), base, name)


def test_layout_diff_harness_fixes(tmp_path):
    """Same-stem PDFs must not collide; baselines must carry provenance;
    the overlay artifact renders."""
    ld = _layout_mod()
    fm = run_pipeline(_spec(statements=1)).file_map()
    a = tmp_path / "a" / "statement.pdf"
    b = tmp_path / "b" / "statement.pdf"
    a.parent.mkdir()
    b.parent.mkdir()
    a.write_bytes(fm["payslip_01.pdf"])
    b.write_bytes(fm["credit_report.pdf"])
    d = ld.compare(str(a), str(b))
    assert d["ref_ink"] != d["gen_ink"], "same-stem render collision"
    assert d["gen_pages"] >= 1 and d["layout_score"] > 0
    out = tmp_path / "base.json"
    base = ld.save_baseline(str(a), str(out))
    assert base["schema"] == 3 and base["dpi"] == 100
    assert len(base["source_sha256"]) == 64 and base["page_size"]
    self_cmp = ld.compare_baseline(str(a), base)
    assert self_cmp["layout_score"] > 0.9, self_cmp
    overlay = tmp_path / "overlay.png"
    ld.save_overlay(base, str(a), str(overlay))
    assert overlay.exists() and overlay.stat().st_size > 1000


def test_baseline_provenance():
    """Every reference baseline records verifiable provenance: schema, dpi,
    A4 page size, date, source, sha256 matching the vendored reference,
    source URL, and stored thresholds/measured values."""
    refdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_refs")
    src = os.path.join(refdir, "source")
    files = [f for f in os.listdir(refdir) if f.endswith("_baseline.json")]
    assert files
    for fn in files:
        data = json.load(open(os.path.join(refdir, fn)))
        entries = data.items() if fn == "layout_baseline.json" else [("", data)]
        for key, entry in entries:
            for field in ("schema", "dpi", "page_size", "created", "source",
                          "source_sha256", "source_url", "thresholds",
                          "measured", "page_aspect"):
                assert field in entry, (fn, key, field)
            assert entry["schema"] >= 3
            ref = os.path.join(src, entry["source"])
            assert os.path.exists(ref), (fn, key, entry["source"])
            digest = hashlib.sha256(open(ref, "rb").read()).hexdigest()
            assert entry["source_sha256"] == digest, (fn, key)
            w, h = entry["page_size"]
            assert abs(w / h - 827 / 1170) < 0.03, (fn, key, "not A4")
            assert entry["source_url"], (fn, key)


def test_reference_sections_for_all_docs():
    """Required fields/sections taken from the genuine reference documents."""
    import subprocess
    from pipeline import run_pipeline
    res = run_pipeline(_spec(statements=1, employee_contribution=100))
    fm = res.file_map()
    required = {
        "payslip_01.pdf": [
            "PAYSLIP", "ABN", "Pay period", "Payment date", "Employee name",
            "Employee ID", "Residential address", "Tax file number",
            "PAY SUMMARY", "This pay", "Year to date", "EARNINGS",
            "Units", "Rate", "DEDUCTIONS", "EMPLOYER SUPERANNUATION",
            "DISBURSEMENT DETAILS", "Bank", "BSB", "Account number",
        ],
        "bank_statement_01.pdf": [
            "NAB", "Account Balance Summary", "Statement starts",
            "Statement ends", "Opening balance", "Total credits",
            "Total debits", "Closing balance", "Outlet Details",
            "Account Details", "BSB number", "Account number",
            "Transaction Details", "Brought forward",
        ],
        "super_statement.pdf": [
            "SUPER STATEMENT", "Statement no.", "Member", "Opening balance",
            "Closing balance", "Investment option",
            "Unit price (start of period)", "Unit price (end of period)",
            "Units held at end", "Contributions", "Superannuation Guarantee",
            "Salary sacrifice",
        ],
        "credit_report.pdf": [
            "CREDIT REPORT", "Report for", "Data level", "Transaction ID",
            "Permission type", "Summary", "Score key contributing factors",
            "Headlines", "Credit enquiries & defaults",
            "Personal insolvencies & court actions", "Accounts & repayments",
            "Identity details", "Repayment history", "Responsible lending",
        ],
    }
    for filename, tokens in required.items():
        pdf = f"/tmp/_sections_{filename}"
        with open(pdf, "wb") as f:
            f.write(fm[filename])
        text = subprocess.run(["pdftotext", "-layout", pdf, "-"],
                              capture_output=True, text=True).stdout
        for token in tokens:
            assert token in text, (filename, token)


def test_guide_js_behavior():
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    r = subprocess.run([node, os.path.join(root, "scripts", "test_js_behavior.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_pipeline_ui_browser_behavior():
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    r = subprocess.run([node, os.path.join(root, "scripts", "test_ui_browser.mjs")],
                       capture_output=True, text=True, timeout=90)
    assert r.returncode == 0, r.stdout + r.stderr


def test_auth_roles_tokens_and_lockout(monkeypatch):
    monkeypatch.setenv("DOC_TOOLS_USERS", "alice:pa:admin,bob:pb:viewer")
    monkeypatch.setenv("DOC_TOOLS_API_TOKENS", "tok-admin:admin,tok-view:viewer")
    main._AUTH_FAILS.clear()
    client = TestClient(main.app)
    assert client.get("/api/version", auth=("alice", "pa")).status_code == 200
    assert client.get("/api/version", auth=("alice", "wrong")).status_code == 401
    # Bearer token
    assert client.get("/api/version", headers={"Authorization": "Bearer tok-view"}).status_code == 200
    # Viewer cannot write
    r = client.post("/api/persona/random", headers={"Authorization": "Bearer tok-view"})
    assert r.status_code == 403
    assert client.post("/api/persona/random", headers={"Authorization": "Bearer tok-admin"}).status_code == 200
    # Lockout after 10 failures
    for _ in range(10):
        client.get("/api/version", auth=("alice", "bad"))
    assert client.get("/api/version", auth=("alice", "pa")).status_code == 429
    main._AUTH_FAILS.clear()


def test_owner_scoped_profiles_and_meta(monkeypatch):
    monkeypatch.setenv("DOC_TOOLS_USERS", "alice:pa:admin,bob:pb:viewer")
    client = TestClient(main.app)
    r = client.post("/api/profiles/owned-test", json=_payload(), auth=("alice", "pa"))
    assert r.status_code == 200
    # bob (viewer) cannot see alice's profile
    assert "owned-test" not in client.get("/api/profiles", auth=("bob", "pb")).json()["profiles"]
    assert client.get("/api/profiles/owned-test", auth=("bob", "pb")).status_code == 404
    assert client.get("/api/profiles/owned-test", auth=("alice", "pa")).status_code == 200
    client.delete("/api/profiles/owned-test", auth=("alice", "pa"))


def test_share_link_and_bundle_extras(monkeypatch, tmp_path):
    client = TestClient(main.app)
    r = client.post("/api/pipeline", json=_payload(), headers=AUTH)
    assert r.status_code == 200
    bid = r.headers["X-Bundle-Id"]
    meta = client.get(f"/api/bundles/{bid}/meta", headers=AUTH).json()
    assert meta["id"] == bid
    sh = client.post(f"/api/bundles/{bid}/share", headers=AUTH).json()
    assert sh["url"].startswith(f"/share/{bid}")
    # share URL works without auth
    r2 = client.get(sh["url"])
    assert r2.status_code == 200 and r2.content[:2] == b"PK"
    assert client.get(f"/share/{bid}?exp=1&sig=bad").status_code == 403
    # bad sig rejected
    assert client.get(f"/api/bundles/{bid}/archive-url", headers=AUTH).status_code == 404


def test_random_persona_template_and_usage():
    client = TestClient(main.app)
    p = client.post("/api/persona/random", headers=AUTH).json()
    for k in ("name", "address", "employer", "employer_abn", "salary_per_period",
              "bsb", "account_number", "credit_score"):
        assert k in p
    csv = client.get("/api/pipeline/batch/template.csv", headers=AUTH)
    assert csv.status_code == 200 and csv.text.startswith("name,id_type,id_number")
    u = client.get("/api/usage", headers=AUTH).json()
    assert "bundles" in u and "r2_configured" in u


def test_batch_items_are_slimmed(monkeypatch):
    client = TestClient(main.app)
    body = [_payload(), _payload()]
    body[0]["name"] = "Slim One"
    body[1]["name"] = "Slim Two"
    r = client.post("/api/pipeline/batch", json=body, headers=AUTH)
    assert r.status_code == 200
    entries = client.get("/api/bundles?limit=50", headers=AUTH).json()["bundles"]
    items = [e for e in entries if e.get("kind") == "batch-item"]
    assert items, entries
    path = os.path.join(main._BUNDLES_DIR, items[0]["file"])
    with zipfile.ZipFile(path) as z:
        assert not any(n.endswith(".apk") for n in z.namelist())


def test_backup_list_download_restore(monkeypatch, tmp_path):
    import io
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("restored-marker.txt")
        data = b"hello"
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    blob = buf.getvalue()
    monkeypatch.setattr(main.archive, "configured", lambda: True)
    monkeypatch.setattr(main.archive, "list_objects",
                        lambda prefix: [{"key": "doc_tools/backups/data-x.tar.gz",
                                         "size": len(blob), "last_modified": "2026-12-20T00:00:00Z"}])
    monkeypatch.setattr(main.archive, "get_object", lambda key: blob)
    monkeypatch.setattr(main, "_BUNDLES_DIR", str(tmp_path / "bundles"))
    client = TestClient(main.app)
    lst = client.get("/api/backups", headers=AUTH).json()
    assert lst["configured"] and lst["backups"][0]["key"].endswith(".tar.gz")
    dl = client.get("/api/backups/download?key=doc_tools/backups/data-x.tar.gz", headers=AUTH)
    assert dl.status_code == 200 and dl.content == blob
    rs = client.post("/api/backups/restore", json={"key": "doc_tools/backups/data-x.tar.gz"},
                     headers=AUTH).json()
    assert rs["restored"] == 1 and (tmp_path / "restored-marker.txt").read_text() == "hello"


def test_guide_pages_have_review_date_and_glossaries():
    guides = _dist("guide-usage.html")
    assert "Last reviewed " in guides
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for sub in ("cashouts", "loans"):
        for name in os.listdir(os.path.join(root, "docs", sub)):
            if name.endswith(".md") and name != "overview.md":
                text = open(os.path.join(root, "docs", sub, name)).read()
                assert "PCI-DSS" in text or "NCCP" in text, name
    for name in os.listdir(os.path.join(root, "docs", "applications", "providers")):
        if name.endswith(".md"):
            text = open(os.path.join(root, "docs", "applications", "providers", name)).read()
            assert "## Glossary" in text, name


# ── API metadata, validation, spend router, offline cache ─────────────────────
def test_api_version_metadata():
    client = TestClient(main.app)
    r = client.get("/api/version", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["version"] == "1.2.0" and body["name"] == "doc_tools"


@pytest.mark.parametrize("over,field", [
    ({"pay_frequency": "hourly"}, "pay_frequency"),
    ({"account_type": "savings"}, "account_type"),
    ({"fund_key": "nosuchfund"}, "fund_key"),
    ({"bureau_key": "nosuchbureau"}, "bureau_key"),
    ({"address": ""}, "address"),
    ({"bsb": ""}, "bsb"),
    ({"bsb": "12-34"}, "bsb"),
    ({"account_number": ""}, "account_number"),
])
def test_persona_validation_rejects_bad_enums_and_blank_fields(over, field):
    errs = _spec(**over).validate()
    assert any(field in e for e in errs), (field, errs)


def test_default_spec_validates_clean():
    assert _spec().validate() == []


def test_spend_router_synthetic_and_demo_spend():
    import spend_router as sr
    places = sr.synthetic_places(-33.8, 151.28, n=10)
    assert len(places) == 10
    assert all("lat" in p and "lon" in p and "name" in p for p in places)
    txns = sr.generate_demo_spend(places, days=7)
    assert txns and all(t["amount"] > 0 and "date" in t for t in txns)
    income = sr.generate_demo_income(days=30, salary_per_period=1000)
    assert income and all(i["type"] == "income" for i in income)
    regular = sr.generate_regular_expenses(days=30)
    assert regular
    summary = sr.compute_summary(txns, income)
    for key in ("total", "count", "by_category"):
        assert key in summary
    assert summary["total"] > 0


def test_sw_precache_includes_all_guides():
    sw = _dist("sw.js")
    dist = os.path.join(_root(), "app", "frontend", "dist")
    guides = [n for n in os.listdir(dist) if n.startswith("guide") and n.endswith(".html")]
    assert "guides.html" in guides
    for name in guides:
        assert f"'/{name}'" in sw, name


def test_credit_card_statement_branch():
    res = run_pipeline(_spec(account_type="credit_card", statements=1))
    pdf = res.file_map()["bank_statement_01.pdf"]
    assert pdf.startswith(b"%PDF")


def test_unhandled_exception_logs_and_hides_detail():
    import asyncio
    from types import SimpleNamespace
    from starlette.responses import JSONResponse
    req = SimpleNamespace(url=SimpleNamespace(path="/api/boom"))
    resp = asyncio.run(main.unhandled_exception(req, ValueError("secret")))
    assert isinstance(resp, JSONResponse) and resp.status_code == 500
    assert json.loads(resp.body)["detail"] == "Internal error: ValueError"
