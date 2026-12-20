#!/usr/bin/env python3
"""Unified audit + verification review runner.

Runs every objective check this project relies on and prints one review table:

  tests         backend pytest suite
  docs-sync     every guide .docx matches its markdown source
  guides-sync   every published guide page/docx matches its source
  links         internal links and anchors resolve
  ext-links     external guide URLs resolve (skipped with --offline)
  pdf-audit     metadata, embedded fonts, A4 pages, no overlapping text,
                no SAMPLE watermark, required sections on a fresh bundle
  geometry      per-bank generated statements + payslip/super/credit vs their
                reference baselines (thresholds come from each baseline JSON)
  baselines     provenance: schema, sha256 of the vendored reference, url,
                thresholds, A4 page size
  js-behavior   guide inline-script behaviour tests (node)
  ui-browser    headless Chromium pipeline.html test (node, skips w/o chromium)
  perf          bundle generation stays under the time budget
  prod          live deployment smoke + watermark default (with --prod)

Usage:
  .venv/bin/python scripts/review.py [--offline] [--prod] [--json OUT]
                                     [--artifacts DIR]

Exit code 0 only when no check FAILs (WARN does not fail).
"""
import argparse
import base64
import io
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "app" / "backend"
SCRIPTS = ROOT / "scripts"
REFS = BACKEND / "test_refs"
PY = sys.executable

# Fallback thresholds only; each baseline JSON stores its own measured values
# and thresholds (measured ± margin) and review/tests read those.
DEFAULT_THRESHOLDS = {"band": 0.15, "corr": -0.10, "ink": (0.45, 1.10),
                      "score": 0.25}
PERF_BUDGET_S = 25.0

REQUIRED_SECTIONS = {
    "payslip_01.pdf": [
        "PAYSLIP", "ABN", "Pay period", "Payment date", "Employee name",
        "Employee ID", "Residential address", "Tax file number",
        "PAY SUMMARY", "This pay", "Year to date", "EARNINGS",
        "Units", "Rate", "DEDUCTIONS", "EMPLOYER SUPERANNUATION",
        "DISBURSEMENT DETAILS", "Bank", "BSB", "Account number",
    ],
    "bank_statement_01.pdf": [
        "ACCOUNT BALANCE SUMMARY", "Account balance summary",
        "Statement starts", "Statement ends", "Opening balance",
        "Total credits", "Total debits", "Closing balance",
        "Brought forward", "Totals for this statement",
        "Please retain this statement for taxation purposes",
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


def _tail(text: str, n: int = 3) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    for ln in reversed(lines):
        if " passed" in ln or " failed" in ln:
            return ln.strip()
    return " | ".join(lines[-n:]) if lines else ""


def _run(cmd, cwd=None, env=None, timeout=600):
    try:
        p = subprocess.run(cmd, cwd=str(cwd or ROOT), env=env,
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"


def _script_env():
    env = os.environ.copy()
    env.setdefault("DOC_TOOLS_USER", "testuser")
    env.setdefault("DOC_TOOLS_PASSWORD", "testpass")
    return env


def check_tests(_args):
    rc, out = _run([PY, "-m", "pytest", "test_pipeline.py", "-q"],
                   cwd=BACKEND, env=_script_env(), timeout=900)
    return ("PASS" if rc == 0 else "FAIL"), _tail(out)


def check_script(name, args, label=None):
    rc, out = _run([PY, str(SCRIPTS / name), *args], env=_script_env())
    return ("PASS" if rc == 0 else "FAIL"), _tail(out)


def check_ext_links(args):
    if args.offline:
        return "SKIP", "offline"
    rc, out = _run([PY, str(SCRIPTS / "check_external_links.py")],
                   env=_script_env(), timeout=300)
    if rc == 0:
        return "PASS", _tail(out)
    # network failures are a warning, real dead links are a failure
    if "Network" in out or "Timeout" in out or "URLError" in out:
        return "WARN", _tail(out)
    return "FAIL", _tail(out)


def _generate_bundle(bank_key: str = "nab", statements: int = 2):
    """Run the pipeline in-process with the default (no-watermark) settings."""
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DOC_TOOLS_USER", "testuser")
    os.environ.setdefault("DOC_TOOLS_PASSWORD", "testpass")
    import pipeline
    spec = pipeline.PersonaSpec(
        name="Audit Person", id_type="passport", id_number="N1234567",
        dob="1990-01-01", address="12 Bay St, Manly NSW 2095",
        employer="Test Co Pty Ltd", employer_abn="51 824 753 556",
        position="Officer", department="Ops", employment_type="Full-time",
        award="", salary_per_period=2450.50, pay_frequency="fortnightly",
        pay_periods=2, overtime_hours=0, overtime_rate=0, allowances=[],
        statements=statements, employee_contribution=100, bank_key=bank_key,
        bsb="123-456", account_number="1234 5678", opening_balance=8000.0,
        fund_key="hostplus", member_number="HN-1", super_opening=42500.0,
        bureau_key="equifax", credit_score=680, sample_watermark=False,
    )
    res = pipeline.run_pipeline(spec)
    return res.file_map()


def _overlapping_words(pdf_path: str, min_overlap: float = 1.0) -> list:
    """Word bounding boxes intersecting on both axes by more than *min_overlap*.

    Deliberately ignores same-line neighbours that merely touch/abut (tight
    glyph kerning between adjacent words is not an overlap); the 1 pt
    tolerance keeps kerning from producing false positives.
    """
    xml = subprocess.run(["pdftotext", "-bbox-layout", pdf_path, "-"],
                         capture_output=True, text=True).stdout
    pages = re.split(r"<page\s+", xml)[1:] or [xml]
    hits = []
    for page in pages:
        words = [(float(a), float(b), float(c), float(d), e) for a, b, c, d, e in
                 re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" '
                            r'xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', page)]
        for i in range(len(words)):
            for j in range(i + 1, len(words)):
                a, b = words[i], words[j]
                if (min(a[2], b[2]) - max(a[0], b[0]) > min_overlap
                        and min(a[3], b[3]) - max(a[1], b[1]) > min_overlap):
                    hits.append((a[4], b[4]))
    return hits


def _pdfinfo(pdf: str) -> dict:
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    info = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            info[k.strip()] = v.strip()
    return info


def _fonts_embedded(pdf: str) -> tuple[bool, list]:
    out = subprocess.run(["pdffonts", pdf], capture_output=True, text=True).stdout
    bad = []
    for line in out.splitlines()[2:]:
        toks = line.split()
        if len(toks) >= 4 and toks[3] != "yes":
            bad.append(toks[0])
    return (not bad), bad


def check_pdf_audit(_args):
    files = _generate_bundle()
    problems = []
    audited = 0
    with tempfile.TemporaryDirectory() as td:
        for name, data in files.items():
            if not name.endswith(".pdf"):
                continue
            p = Path(td) / name
            p.write_bytes(data)
            audited += 1
            info = _pdfinfo(str(p))
            if "doc_tools" not in info.get("Producer", ""):
                problems.append(f"{name}: producer {info.get('Producer')!r}")
            if "A4" not in info.get("Page size", ""):
                problems.append(f"{name}: page size {info.get('Page size')!r}")
            ok, bad = _fonts_embedded(str(p))
            if not ok:
                problems.append(f"{name}: fonts not embedded {bad}")
            text = subprocess.run(["pdftotext", "-layout", str(p), "-"],
                                  capture_output=True, text=True).stdout
            if "SAMPLE" in text:
                problems.append(f"{name}: watermark present")
            for token in REQUIRED_SECTIONS.get(name, []):
                if token not in text:
                    problems.append(f"{name}: missing section {token!r}")
            hits = _overlapping_words(str(p))
            if hits:
                problems.append(f"{name}: overlapping words {hits[:3]}")
    if problems:
        return "FAIL", "; ".join(problems[:6])
    return "PASS", f"{audited} PDFs audited"


def _layout_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "layout_diff", SCRIPTS / "layout_diff.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _geometry_failures(name, d, th):
    bad = []
    if d["band_match"] < th["band"]:
        bad.append(f"band {d['band_match']} < {th['band']}")
    if d["profile_corr"] < th["corr"]:
        bad.append(f"corr {d['profile_corr']} < {th['corr']}")
    lo, hi = th["ink"]
    if not (lo <= d["ink_ratio"] <= hi):
        bad.append(f"ink {d['ink_ratio']} outside {lo}-{hi}")
    if d["layout_score"] < th["score"]:
        bad.append(f"score {d['layout_score']} < {th['score']}")
    return bad


def _baseline_thresholds(base: dict) -> dict:
    th = base.get("thresholds") or DEFAULT_THRESHOLDS
    return {"band": th["band"], "corr": th["corr"],
            "ink": tuple(th["ink"]), "score": th["score"]}


def _geometry_artifact(args, ld, base, gen_pdf: str, label: str):
    out = getattr(args, "artifacts", None)
    if not out:
        return
    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    ld.save_overlay(base, gen_pdf, str(dest / f"geometry_{label}.png"))


def check_geometry(args):
    sys.path.insert(0, str(BACKEND))
    ld = _layout_mod()
    banks = json.loads((REFS / "layout_baseline.json").read_text())
    problems = []
    with tempfile.TemporaryDirectory() as td:
        for bank, base in banks.items():
            files = _generate_bundle(bank_key=bank, statements=1)
            p = Path(td) / f"{bank}.pdf"
            p.write_bytes(files["bank_statement_01.pdf"])
            d = ld.compare_baseline(str(p), base)
            _geometry_artifact(args, ld, base, str(p), bank)
            for msg in _geometry_failures(bank, d, _baseline_thresholds(base)):
                problems.append(f"{bank}: {msg}")
        files = _generate_bundle(bank_key="nab", statements=1)
        for name, filename in (("payslip", "payslip_01.pdf"),
                               ("super", "super_statement.pdf"),
                               ("credit", "credit_report.pdf")):
            base = json.loads((REFS / f"{name}_baseline.json").read_text())
            p = Path(td) / f"{name}.pdf"
            p.write_bytes(files[filename])
            d = ld.compare_baseline(str(p), base)
            _geometry_artifact(args, ld, base, str(p), name)
            for msg in _geometry_failures(name, d, _baseline_thresholds(base)):
                problems.append(f"{name}: {msg}")
    if problems:
        return "FAIL", "; ".join(problems)
    return "PASS", f"{len(banks)} bank profiles + 3 document baselines within thresholds"


def _check_baseline_entry(label: str, entry: dict, problems: list) -> None:
    required = ("schema", "dpi", "page_size", "created", "source",
                "source_sha256", "source_url", "thresholds", "measured",
                "page_aspect")
    missing = [f for f in required if f not in entry]
    if missing:
        problems.append(f"{label} missing {missing}")
        return
    if entry["schema"] < 3:
        problems.append(f"{label} schema {entry['schema']} < 3")
    src = REFS / "source" / entry["source"]
    if not src.exists():
        problems.append(f"{label} vendored reference missing: {src.name}")
    elif entry["source_sha256"] != hashlib.sha256(src.read_bytes()).hexdigest():
        problems.append(f"{label} sha256 does not match vendored {src.name}")
    w, h = entry["page_size"]
    if abs((w / h) - (827 / 1170)) > 0.03:
        problems.append(f"{label} page aspect {w}/{h} not A4")
    th = entry["thresholds"]
    if not all(k in th for k in ("band", "corr", "ink", "score")):
        problems.append(f"{label} thresholds incomplete")


def check_baselines(_args):
    problems = []
    files = list(REFS.glob("*_baseline.json"))
    for path in files:
        data = json.loads(path.read_text())
        entries = data.items() if path.name == "layout_baseline.json" else [("", data)]
        for key, entry in entries:
            label = f"{path.name}:{key}" if key else path.name
            _check_baseline_entry(label, entry, problems)
    if not files:
        return "FAIL", "no baseline files found"
    if problems:
        return "FAIL", "; ".join(problems)
    return "PASS", f"{len(files)} baseline files, provenance + sha256 verified"


def check_js(_args):
    node = shutil.which("node")
    if not node:
        return "SKIP", "node not installed"
    rc, out = _run([node, str(SCRIPTS / "test_js_behavior.mjs")], env=_script_env())
    return ("PASS" if rc == 0 else "FAIL"), _tail(out)


def check_ui(_args):
    node = shutil.which("node")
    if not node:
        return "SKIP", "node not installed"
    rc, out = _run([node, str(SCRIPTS / "test_ui_browser.mjs")],
                   env=_script_env(), timeout=180)
    if rc == 0 and "SKIP" in out:
        return "SKIP", _tail(out)
    return ("PASS" if rc == 0 else "FAIL"), _tail(out)


def check_perf(_args):
    start = time.monotonic()
    _generate_bundle(bank_key="nab", statements=1)
    elapsed = time.monotonic() - start
    status = "PASS" if elapsed <= PERF_BUDGET_S else "FAIL"
    return status, f"bundle generated in {elapsed:.2f}s (budget {PERF_BUDGET_S:.0f}s)"


def _http(url, auth, data=None, timeout=30):
    """HTTP call with up to 3 retries on 429 (respects Retry-After)."""
    for attempt in range(3):
        req = urllib.request.Request(url, data=data)
        if auth:
            req.add_header("Authorization",
                           "Basic " + base64.b64encode(auth.encode()).decode())
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                wait = float(exc.headers.get("Retry-After") or 5)
                time.sleep(min(wait, 10))
                continue
            raise
    raise RuntimeError("unreachable")


def check_prod(args):
    if not args.prod:
        return "SKIP", "pass --prod to run"
    url = os.environ.get("DOC_TOOLS_URL", "https://doctools.llmclouds.au")
    user = os.environ.get("DOC_TOOLS_USER", "doctools")
    pw = os.environ.get("DOC_TOOLS_PASSWORD", "")
    auth = f"{user}:{pw}" if pw else ""
    try:
        status, body = _http(f"{url}/api/settings", auth)
        settings = json.loads(body)
        if settings.get("sample_watermark") is not False:
            return "FAIL", f"prod sample_watermark={settings.get('sample_watermark')}"
        payload = json.dumps({
            "name": "Audit Person", "id_type": "passport",
            "id_number": "N1234567", "dob": "1990-01-01",
            "address": "12 Bay St, Manly NSW 2095",
            "employer": "Test Co Pty Ltd", "employer_abn": "51 824 753 556",
            "position": "Officer", "salary_per_period": 2450.50,
            "pay_frequency": "fortnightly", "pay_periods": 1, "statements": 1,
            "bank_key": "nab", "bsb": "123-456",
            "account_number": "1234 5678", "opening_balance": 8000,
            "fund_key": "hostplus", "member_number": "HN-1",
            "super_opening": 42500, "bureau_key": "equifax",
            "credit_score": 680, "include_apk": False,
        }).encode()
        status, body = _http(f"{url}/api/pipeline", auth, data=payload, timeout=120)
        z = zipfile.ZipFile(io.BytesIO(body))
        manifest = json.loads(z.read("manifest.json"))
        if manifest.get("sample_watermark") is not False:
            return "FAIL", "prod bundle watermark is not off"
        return "PASS", f"prod healthy, {len(z.namelist())} files, watermark off"
    except Exception as exc:  # network/auth errors
        return "FAIL", str(exc)


CHECKS = [
    ("tests", check_tests),
    ("docs-sync", lambda a: check_script("build_docs.py", ["--check"])),
    ("guides-sync", lambda a: check_script("build_guides.py", ["--check"])),
    ("links", lambda a: check_script("check_links.py", [])),
    ("ext-links", check_ext_links),
    ("pdf-audit", check_pdf_audit),
    ("geometry", check_geometry),
    ("baselines", check_baselines),
    ("js-behavior", check_js),
    ("ui-browser", check_ui),
    ("perf", check_perf),
    ("prod", check_prod),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true",
                    help="skip external link network check")
    ap.add_argument("--prod", action="store_true",
                    help="also verify the live deployment")
    ap.add_argument("--json", metavar="OUT", help="write the report as JSON")
    ap.add_argument("--artifacts", metavar="DIR",
                    help="write geometry visual-diff PNGs to DIR")
    args = ap.parse_args()

    rows = []
    for name, fn in CHECKS:
        status, detail = fn(args)
        rows.append({"check": name, "status": status, "detail": detail})
        print(f"{status:4}  {name:12}  {detail}")

    counts = {s: sum(1 for r in rows if r["status"] == s)
              for s in ("PASS", "WARN", "FAIL", "SKIP")}
    print(f"\n{len(rows)} checks: {counts['PASS']} pass, {counts['WARN']} warn, "
          f"{counts['FAIL']} fail, {counts['SKIP']} skip")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=2) + "\n")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
