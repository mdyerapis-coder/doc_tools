import base64
import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import pathlib

logger = logging.getLogger("doc_tools")

# Ensure the backend directory is first on sys.path so our local modules
# are found before any same-named files in parent directories.
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import io
import pandas as pd

from fastapi import FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse, StreamingResponse, JSONResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Optional

from spend_router import router as spend_router
from payslip_generator import (
    PayslipData, EarningItem, DeductionItem,
    generate_payslip_bytes,
)
from pipeline import PersonaSpec, run_pipeline, _vicroads_apk_path
import pipeline as pipeline_module
import archive

app = FastAPI(title="doc_tools API", version="1.2.0")

import re

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://localhost:\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Auth (env-driven): Basic users, Bearer API tokens, roles, lockout ---
_DOC_TOOLS_USER = os.environ.get("DOC_TOOLS_USER", "admin")
_DOC_TOOLS_PASSWORD = os.environ.get("DOC_TOOLS_PASSWORD", "change-me")
if _DOC_TOOLS_PASSWORD == "change-me":
    logger.warning("DOC_TOOLS_PASSWORD is the default 'change-me'; set it in the environment")
_AUTH_FAILS: dict[str, list[float]] = {}
_AUTH_MAX_FAILS = 10
_AUTH_LOCK_SECONDS = 300


def _auth_users() -> dict[str, tuple[str, str]]:
    """Map username -> (password, role). DOC_TOOLS_USERS='u:p:admin,v:p:viewer'."""
    raw = os.environ.get("DOC_TOOLS_USERS", "").strip()
    users: dict[str, tuple[str, str]] = {}
    if raw:
        for part in raw.split(","):
            bits = part.split(":")
            if len(bits) >= 2 and bits[0]:
                users[bits[0].strip()] = (bits[1], (bits[2] if len(bits) > 2 else "admin").strip())
    if not users:
        users[_DOC_TOOLS_USER] = (_DOC_TOOLS_PASSWORD, "admin")
    return users


def _auth_tokens() -> dict[str, str]:
    """Map API token -> role. DOC_TOOLS_API_TOKENS='tok:admin,tok2:viewer'."""
    raw = os.environ.get("DOC_TOOLS_API_TOKENS", "").strip()
    out: dict[str, str] = {}
    if raw:
        for part in raw.split(","):
            bits = part.split(":")
            if bits and bits[0].strip():
                out[bits[0].strip()] = (bits[1] if len(bits) > 1 else "viewer").strip()
    return out


def _client_ip(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd
            else (request.client.host if request.client else "unknown"))


# --- Per-IP rate limiting (token bucket; persisted so a deploy doesn't reset) ---
_RATE_BUCKETS: dict[str, tuple[float, float]] = {}
_RATE_LIMIT = 30.0        # requests per minute per IP for /api routes
_RATE_BURST = 10.0
_RATE_STATE_FILE = os.path.join(
    os.environ.get("DOC_TOOLS_DATA_DIR") or "/tmp", ".doc_tools_rate.json")


def _rate_load() -> None:
    """Reload buckets written by the previous process (survives restarts)."""
    import time
    try:
        with open(_RATE_STATE_FILE) as f:
            saved = json.load(f)
    except Exception:
        return
    now = time.monotonic()
    wall = time.time()
    for ip, rec in saved.items():
        tokens = float(rec.get("tokens", 0.0))
        # Wall-clock epoch lets a restart keep the tokens earned since then.
        elapsed = max(0.0, wall - float(rec.get("epoch", wall)))
        tokens = min(_RATE_BURST, tokens + elapsed * _RATE_LIMIT / 60.0)
        _RATE_BUCKETS[ip] = (tokens, now)


_last_rate_save = 0.0


def _rate_save(throttled: bool = True) -> None:
    """Persist buckets; throttled to at most once every 2 s to avoid I/O on
    every request."""
    import time
    global _last_rate_save
    now = time.time()
    if throttled and now - _last_rate_save < 2.0:
        return
    _last_rate_save = now
    try:
        tmp = _RATE_STATE_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({ip: {"tokens": t, "epoch": now}
                       for ip, (t, _ts) in _RATE_BUCKETS.items()}, f)
        os.replace(tmp, _RATE_STATE_FILE)
    except OSError:
        pass


_rate_load()


_RATE_COST = {"/api/pipeline/batch": 3.0, "/api/pipeline/combined": 2.0,
              "/api/layout-diff": 2.0, "/api/ingest": 2.0}


@app.middleware("http")
async def rate_limit_gate(request, call_next):
    if request.url.path.startswith("/api/"):
        fwd = request.headers.get("x-forwarded-for", "")
        ip = (fwd.split(",")[0].strip() if fwd
              else (request.client.host if request.client else "unknown"))
        import time
        now = time.monotonic()
        cost = _RATE_COST.get(request.url.path, 1.0)
        tokens, ts = _RATE_BUCKETS.get(ip, (_RATE_BURST, now))
        tokens = min(_RATE_BURST, tokens + (now - ts) * _RATE_LIMIT / 60.0)
        if tokens < cost:
            _RATE_BUCKETS[ip] = (tokens, now)
            _rate_save()
            wait = max(1, int((cost - tokens) / (_RATE_LIMIT / 60.0)) + 1)
            return Response(status_code=429, content="Rate limit exceeded",
                            media_type="text/plain",
                            headers={"Retry-After": str(wait)})
        _RATE_BUCKETS[ip] = (tokens - cost, now)
        _rate_save()
    return await call_next(request)


@app.middleware("http")
async def basic_auth_gate(request, call_next):
    import time
    path = request.url.path
    if path.startswith("/share/"):
        return await call_next(request)
    ip = _client_ip(request)
    now = time.monotonic()
    fails = [t for t in _AUTH_FAILS.get(ip, []) if now - t < _AUTH_LOCK_SECONDS]
    if len(fails) >= _AUTH_MAX_FAILS:
        wait = max(1, int(_AUTH_LOCK_SECONDS - (now - fails[0])) + 1)
        return Response(status_code=429, content="Too many failed logins",
                        media_type="text/plain", headers={"Retry-After": str(wait)})
    auth = request.headers.get("authorization", "")
    user = role = None
    if auth.startswith("Basic "):
        try:
            u, _, password = base64.b64decode(auth[6:]).decode("utf-8").partition(":")
        except Exception:
            u = password = ""
        rec = _auth_users().get(u)
        if rec and hmac.compare_digest(password, rec[0]):
            user, role = u, rec[1]
    elif auth.startswith("Bearer "):
        token = auth[7:].strip()
        tokens = _auth_tokens()
        if token in tokens:
            user, role = "token", tokens[token]
    if user is None:
        fails.append(now)
        _AUTH_FAILS[ip] = fails
        return Response(
            status_code=401,
            content="Authentication required",
            media_type="text/plain",
            headers={"WWW-Authenticate": 'Basic realm="doc_tools"'},
        )
    _AUTH_FAILS.pop(ip, None)
    if role == "viewer" and request.method not in ("GET", "HEAD", "OPTIONS"):
        return JSONResponse({"detail": "Viewer role cannot modify"}, status_code=403)
    request.state.user = user
    request.state.role = role
    return await call_next(request)


def _req_user(request: Request) -> tuple[str, str]:
    return getattr(request.state, "user", "admin"), getattr(request.state, "role", "admin")

app.include_router(spend_router)


@app.get("/api/version")
def api_version():
    return {"version": app.version, "name": "doc_tools"}


@app.get("/api/auth/whoami")
def auth_whoami(request: Request):
    user, role = _req_user(request)
    return {"user": user, "role": role}


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse({"detail": f"Internal error: {type(exc).__name__}"}, status_code=500)

_SCRIPT_DIR    = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR      = os.environ.get("BOOTH_DATA_DIR")  # set by production launcher

COMPANY_FILE   = (
    os.path.join(_DATA_DIR, "company.json")
    if _DATA_DIR
    else os.path.join(_SCRIPT_DIR, "..", "..", "company.json")
)
SETTINGS_FILE  = (
    os.path.join(_DATA_DIR, "settings.json")
    if _DATA_DIR
    else os.path.join(_SCRIPT_DIR, "..", "..", "settings.json")
)

# First-run seed: when running a packaged build (BOOTH_DATA_DIR set), if the
# data dir has no settings.json yet but the app ships a default one next to the
# backend (e.g. with a pre-filled API key), copy it so the app works out of the
# box. User edits in the data dir always win on subsequent runs.
_SEED_SETTINGS = os.path.join(_SCRIPT_DIR, "settings.json")
if _DATA_DIR and not os.path.exists(SETTINGS_FILE) and os.path.exists(_SEED_SETTINGS):
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        with open(_SEED_SETTINGS) as _src, open(SETTINGS_FILE, "w") as _dst:
            _dst.write(_src.read())
    except OSError:
        pass

# Documents are always stored in the user's config dir — never shipped with the app
_DOCS_DIR: pathlib.Path = (
    pathlib.Path(_DATA_DIR) if _DATA_DIR
    else pathlib.Path.home() / ".config" / "booth-tools"
) / "documents"


# ── Pydantic models ───────────────────────────────────────────────────────────
class EarningModel(BaseModel):
    description: str
    hours:      float = 0.0
    rate:       float = 0.0
    amount:     float = 0.0
    ytd_amount: float = 0.0


class DeductionModel(BaseModel):
    description: str
    amount:     float
    ytd_amount: float = 0.0


class CompanyModel(BaseModel):
    name: str
    abn:  str
    addr: str

class SettingsModel(BaseModel):
    google_api_key: Optional[str] = None
    sample_watermark: Optional[bool] = None


class PayslipRequest(BaseModel):
    company:          CompanyModel
    employee_name:    str
    employee_id:      str
    position:         str
    department:       str
    tax_file_number:  str
    pay_period_start: str
    pay_period_end:   str
    payment_date:     str
    pay_frequency:    str
    earnings:               List[EarningModel]
    deductions:             List[DeductionModel]
    employer_contributions: List[DeductionModel] = []
    bank_name:              str
    account_name:     str
    bsb:              str
    account_number:   str
    template:         str = "standard"
    theme:            str = "navy"
    sample_watermark: Optional[bool] = None


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/api/company")
def get_company():
    if os.path.exists(COMPANY_FILE):
        with open(COMPANY_FILE) as f:
            return json.load(f)
    return {"name": "", "abn": "", "addr": ""}


@app.put("/api/company")
def save_company(body: CompanyModel):
    with open(COMPANY_FILE, "w") as f:
        json.dump(body.dict(), f, indent=2)
    return {"ok": True}


def _settings_data() -> dict:
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE) as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def _global_watermark() -> bool:
    """Global default for the SAMPLE watermark (off unless enabled in settings)."""
    return bool(_settings_data().get("sample_watermark", False))


@app.get("/api/settings")
def get_settings():
    data = _settings_data()
    key = data.get("google_api_key", "")
    return {
        "google_api_key": key,
        "has_api_key":    bool(key and key not in ("", "YOUR_API_KEY_HERE")),
        "sample_watermark": bool(data.get("sample_watermark", False)),
    }


@app.put("/api/settings")
def save_settings(body: SettingsModel):
    existing = _settings_data()
    if body.google_api_key is not None:
        existing["google_api_key"] = body.google_api_key
    if body.sample_watermark is not None:
        existing["sample_watermark"] = bool(body.sample_watermark)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(existing, f, indent=2)
    return {"ok": True, "sample_watermark": bool(existing.get("sample_watermark", False))}


@app.post("/api/payslip")
def generate(req: PayslipRequest):
    if not req.earnings:
        raise HTTPException(400, "At least one earning item is required")

    data = PayslipData(
        company_name=req.company.name,
        company_abn=req.company.abn,
        company_addr=req.company.addr,
        employee_name=req.employee_name,
        employee_id=req.employee_id,
        position=req.position,
        department=req.department,
        tax_file_number=req.tax_file_number,
        pay_period_start=req.pay_period_start,
        pay_period_end=req.pay_period_end,
        payment_date=req.payment_date,
        pay_frequency=req.pay_frequency,
        earnings=[EarningItem(**e.dict()) for e in req.earnings],
        deductions=[DeductionItem(**d.dict()) for d in req.deductions],
        employer_contributions=[DeductionItem(**ec.dict()) for ec in req.employer_contributions],
        bank_name=req.bank_name,
        account_name=req.account_name,
        bsb=req.bsb,
        account_number=req.account_number,
    )

    wm = _global_watermark() if req.sample_watermark is None else req.sample_watermark
    pdf_bytes = generate_payslip_bytes(data, template=req.template, theme_name=req.theme,
                                       watermark=wm)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="payslip.pdf"'},
    )


# ── Document library ──────────────────────────────────────────────────────────
_DOC_TYPES = {
    "payslip":   ["payslip", "pay_slip", "payroll", "wage", "salary", "earnings"],
    "statement": ["statement", "bank", "anz", "westpac", "cba", "nab",
                  "commbank", "bendigo", "ing"],
}

def _classify_doc(name: str) -> str:
    nl = name.lower()
    for doc_type, keywords in _DOC_TYPES.items():
        if any(k in nl for k in keywords):
            return doc_type
    return "document"

def _safe_doc_path(filename: str) -> pathlib.Path:
    """Return a resolved path inside _DOCS_DIR, raising 400 on traversal attempts."""
    safe_name = re.sub(r"[^\w\s\-\.]", "_", os.path.basename(filename)).lstrip(".") or "document"
    resolved  = (_DOCS_DIR / safe_name).resolve()
    if not str(resolved).startswith(str(_DOCS_DIR.resolve())):
        raise HTTPException(400, "Invalid filename")
    return resolved

@app.get("/api/documents")
def list_documents():
    _DOCS_DIR.mkdir(parents=True, exist_ok=True)
    docs = []
    for f in sorted(_DOCS_DIR.iterdir()):
        if f.is_file():
            stat = f.stat()
            docs.append({
                "name":     f.name,
                "size":     stat.st_size,
                "modified": stat.st_mtime,
                "type":     _classify_doc(f.name),
                "ext":      f.suffix.lower().lstrip("."),
            })
    return {"documents": docs}

@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    if (file.size or 0) > 50 * 1024 * 1024:
        raise HTTPException(413, "File exceeds 50 MB limit")
    _DOCS_DIR.mkdir(parents=True, exist_ok=True)

    base = re.sub(r"[^\w\s\-\.]", "_", os.path.basename(file.filename or "document")).lstrip(".")
    dest = (_DOCS_DIR / base).resolve()
    # Deduplicate
    if dest.exists():
        stem, suffix = pathlib.Path(base).stem, pathlib.Path(base).suffix
        i = 1
        while (_DOCS_DIR / f"{stem}_{i}{suffix}").exists():
            i += 1
        dest = (_DOCS_DIR / f"{stem}_{i}{suffix}").resolve()

    content = await file.read()
    dest.write_bytes(content)
    return {"name": dest.name, "size": len(content), "type": _classify_doc(dest.name)}

@app.get("/api/documents/{filename}")
def serve_document(filename: str):
    path = _safe_doc_path(filename)
    if not path.exists():
        raise HTTPException(404, "Document not found")
    return FileResponse(str(path), filename=filename)

@app.delete("/api/documents/{filename}")
def delete_document(filename: str):
    path = _safe_doc_path(filename)
    if not path.exists():
        raise HTTPException(404, "Document not found")
    path.unlink()
    return {"ok": True}


# ── Transaction import ────────────────────────────────────────────────────────
_IMPORT_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    # ── Groceries ──
    "supermarket":       ["woolworths", "coles", "aldi", "iga", "costco", "foodworks",
                          "spudshed", "harris farm", "drakes", "ritchies", "spar",
                          "foodland", "metcash"],
    # ── Café & coffee ──
    "cafe":              ["coffee", "cafe", "starbucks", "gloria jean", "hudsons",
                          "muffin break", "the grounds", "espresso", "barista", "roasters"],
    # ── Dining ──
    "restaurant":        ["restaurant", "bistro", "grill", "mcdonalds", "mcdonald",
                          "kfc", "hungry jacks", "nandos", "pizza", "dominos",
                          "subway", "oporto", "guzman", "taco", "yum cha", "sushi",
                          "thai", "indian", "italian", "chinese", "japanese"],
    # ── Takeaway / delivery ──
    "meal_takeaway":     ["uber eats", "deliveroo", "doordash", "menulog", "takeaway",
                          "menulog", "hey you", "just eat"],
    # ── Alcohol & nightlife ──
    "bar":               ["pub ", "hotel", "tavern", " bar ", "bottle shop",
                          "liquorland", "bws", "dan murphy", "first choice", "vintage"],
    # ── Pharmacy ──
    "pharmacy":          ["chemist", "pharmacy", "priceline", "terry white",
                          "amcal", "guardian", "chemist warehouse", "blooms"],
    # ── Convenience / petrol ──
    "convenience_store": ["7-eleven", "7eleven", "on the run", "night owl"],
    # ── Petrol / fuel ──
    "transport":         ["ampol", "bp petrol", "shell petrol", "caltex", "puma energy",
                          "united petroleum", "metro petroleum", "liberty oil",
                          "uber trip", "didi", "ola ", "13cabs", "silver top",
                          "linkt", "e-toll", "eastlink", "citylink", "opal",
                          "myki", "translink", "go card", "metro trains", "transperth"],
    # ── Bakery ──
    "bakery":            ["bakery", "bakers delight", "bread top", "brumby", "breadtop"],
    # ── Streaming & subscriptions ──
    "streaming":         ["netflix", "spotify", "stan.com", "disney", "apple tv",
                          "youtube premium", "amazon prime", "binge", "paramount",
                          "foxtel", "kayo sports", "shudder", "hayu", "britbox"],
    # ── Utilities ──
    "utilities":         ["agl ", "origin energy", "red energy", "energyaustralia",
                          "alinta energy", "powershop", "simply energy",
                          "sydney water", "yarra valley water", "water corp",
                          "jemena", "ausnet", "ausnetservices",
                          "telstra", "optus", "vodafone", "tpg ", "aussie broadband",
                          "belong ", "catch connect", "amaysim", "kogan mobile",
                          "internode", "iinet", "dodo ", "superloop"],
    # ── Insurance ──
    "insurance":         ["nrma insur", "aami ", "racv ", "racq ", "rac insur",
                          "budget direct", "allianz", "comminsure",
                          "medibank", "bupa ", "hcf ", "nib ", "ahm health",
                          "teachers health", "defense health", "qantas assure",
                          "cgu ", "youi ", "real insurance"],
    # ── Income ──
    "salary":            ["payroll", "salary", "wages", "pay credit", "employer pay",
                          "direct credit", "net pay", "payment - thank you"],
    "freelance":         ["freelance", "invoice", "consulting fee", "abn payment"],
    "investments":       ["dividend", "interest credit", "investment", "etf", "shares",
                          "vanguard", "commsec", "selfwealth", "stake ", "pearler"],
    "rental":            ["rent ", "rental income", "property income", "airbnb"],
    "other_income":      ["refund", "cashback", "rebate", "transfer in", "centrelink",
                          "ato refund", "tax return", "family payment"],
}

def _infer_category(description: str, is_income: bool) -> str:
    dl = description.lower()
    for cat, kws in _IMPORT_CATEGORY_KEYWORDS.items():
        if any(kw in dl for kw in kws):
            return cat
    return "other_income" if is_income else "other"

def _parse_df_to_transactions(df: pd.DataFrame) -> list[dict]:
    """Auto-detect columns in a DataFrame and return normalised transaction dicts."""
    col_map = {c.lower().strip().replace(" ", "_"): c for c in df.columns}
    cl      = list(col_map.keys())

    def _find(*needles):
        for needle in needles:
            for k in cl:
                if needle in k:
                    return col_map[k]
        return None

    date_col   = _find("date", "posted", "transaction_date", "when")
    desc_col   = _find("desc", "narr", "detail", "merchant", "payee",
                       "particulars", "transaction", "reference", "memo")
    amount_col = _find("amount_(aud)", "amount_(nzd)", "amount_(usd)",
                       "amount_(gbp)", "amount_(cad)", "amount")
    debit_col  = _find("debit", "withdrawal", "payment", "spent")
    credit_col = _find("credit", "deposit", "received")

    if not date_col or not desc_col:
        raise HTTPException(
            422,
            f"Could not detect Date/Description columns. Found: {list(df.columns)}"
        )

    txns: list[dict] = []
    for _, row in df.iterrows():
        # ── Date ──
        raw_date = row.get(date_col)
        if pd.isna(raw_date) or str(raw_date).strip() == "":
            continue
        try:
            date_str = pd.to_datetime(str(raw_date), dayfirst=True).strftime("%Y-%m-%d")
        except Exception:
            continue

        # ── Amount ──
        amount:    float | None = None
        is_income: bool         = False

        if amount_col:
            raw = str(row.get(amount_col, "")).replace("$", "").replace(",", "").strip()
            try:
                val = float(raw)
                is_income = val > 0
                amount    = abs(val)
            except ValueError:
                pass

        if amount is None and (debit_col or credit_col):
            def _to_f(c):
                if not c:
                    return 0.0
                try:
                    return abs(float(str(row.get(c, 0) or 0)
                                    .replace("$", "").replace(",", "").strip()))
                except ValueError:
                    return 0.0
            debit  = _to_f(debit_col)
            credit = _to_f(credit_col)
            if credit > 0:
                amount, is_income = credit, True
            elif debit > 0:
                amount, is_income = debit, False

        if not amount:
            continue

        name = str(row.get(desc_col, "Unknown")).strip() or "Unknown"
        txns.append({
            "date":     date_str,
            "name":     name,
            "category": _infer_category(name, is_income),
            "type":     "income" if is_income else "expense",
            "amount":   round(amount, 2),
            "source":   "imported",
        })

    return sorted(txns, key=lambda t: t["date"])


@app.post("/api/import-transactions")
async def import_transactions(file: UploadFile = File(...)):
    content  = await file.read()
    filename = (file.filename or "").lower()

    # 10 MB guard
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "File exceeds 10 MB limit")

    try:
        if filename.endswith(".csv"):
            df   = pd.read_csv(io.BytesIO(content), dtype=str)
            txns = _parse_df_to_transactions(df)

        elif filename.endswith((".xlsx", ".xls")):
            df   = pd.read_excel(io.BytesIO(content), dtype=str)
            txns = _parse_df_to_transactions(df)

        elif filename.endswith(".pdf"):
            try:
                import pdfplumber
            except ImportError:
                raise HTTPException(422, "PDF import requires pdfplumber (run: pip install pdfplumber)")
            all_rows: list[list] = []
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                for page in pdf.pages:
                    for tbl in (page.extract_tables() or []):
                        all_rows.extend(tbl)
            if len(all_rows) < 2:
                raise HTTPException(422, "No tables found in PDF — try exporting as CSV instead")
            header = [str(h or f"col{i}") for i, h in enumerate(all_rows[0])]
            df     = pd.DataFrame(all_rows[1:], columns=header, dtype=object)
            txns   = _parse_df_to_transactions(df)

        elif filename.endswith(".docx"):
            try:
                import docx as _docx
            except ImportError:
                raise HTTPException(422, "DOCX import requires python-docx (run: pip install python-docx)")
            doc      = _docx.Document(io.BytesIO(content))
            all_rows = []
            for tbl in doc.tables:
                for row in tbl.rows:
                    all_rows.append([c.text.strip() for c in row.cells])
            if len(all_rows) < 2:
                raise HTTPException(422, "No tables found in DOCX — try saving as CSV instead")
            df   = pd.DataFrame(all_rows[1:], columns=all_rows[0], dtype=object)
            txns = _parse_df_to_transactions(df)

        else:
            raise HTTPException(400, f"Unsupported format '{file.filename}'. Use CSV, XLSX, PDF or DOCX.")

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, f"Parse error: {exc}")

    if not txns:
        raise HTTPException(422, "No transactions found — check the file has Date, Description and Amount columns")

    return {"transactions": txns, "count": len(txns)}


# ── Statement export ──────────────────────────────────────────────────────────
class ExportStatementRequest(BaseModel):
    transactions:    list[dict]
    bank:            str   = "generic"
    account_name:    str   = ""
    bsb:             str   = ""
    account_number:  str   = ""
    opening_balance: float = 0.0
    period_start:    str   = ""
    period_end:      str   = ""
    sample_watermark: Optional[bool] = None

@app.post("/api/export-statement")
def export_statement(req: ExportStatementRequest):
    from statement_exporter import BANKS, generate_statement_pdf
    if req.bank not in BANKS:
        raise HTTPException(422, "bank: choose a supported bank")
    try:
        wm = _global_watermark() if req.sample_watermark is None else req.sample_watermark
        pdf_bytes = generate_statement_pdf(
            transactions    = req.transactions,
            bank_key        = req.bank,
            account_name    = req.account_name,
            bsb             = req.bsb,
            account_number  = req.account_number,
            opening_balance = req.opening_balance,
            period_start    = req.period_start,
            period_end      = req.period_end,
            watermark       = wm,
        )
    except Exception as exc:
        raise HTTPException(500, f"PDF generation failed: {exc}")

    safe_bank = re.sub(r"[^\w\-]", "", req.bank) or "statement"
    return Response(
        content     = pdf_bytes,
        media_type  = "application/pdf",
        headers     = {"Content-Disposition": f'attachment; filename="statement-{safe_bank}.pdf"'},
    )


# ── Pipeline: one persona -> consistent document bundle ───────────────────────
class PipelineRequest(BaseModel):
    name:              str = Field(max_length=120)
    id_type:           str = "passport"
    id_number:         str = Field(default="", max_length=32)
    dob:               str = Field(default="", max_length=10)
    address:           str = Field(default="", max_length=200)
    employer:          str = Field(default="", max_length=160)
    employer_abn:      str = Field(default="", max_length=20)
    employer_address:  str = Field(default="", max_length=200)
    position:          str = Field(default="", max_length=120)
    department:        str = Field(default="", max_length=120)
    employment_type:   str = "Full-time"
    award:             str = Field(default="", max_length=160)
    salary_per_period: float = Field(default=0.0, ge=0, le=1_000_000)
    pay_frequency:     str = "fortnightly"
    pay_periods:       int = Field(default=3, ge=1, le=52)
    overtime_hours:    float = Field(default=0.0, ge=0, le=200)
    overtime_rate:     float = Field(default=0.0, ge=0, le=10_000)
    allowances:        list = Field(default=[], max_length=10)
    statements:        int = Field(default=3, ge=1, le=24)
    employee_contribution: float = Field(default=0.0, ge=0, le=100_000)
    bank_key:          str = "generic"
    layout_bank:       str = Field(default="", max_length=40)
    bsb:               str = Field(default="", max_length=10)
    account_number:    str = Field(default="", max_length=32)
    opening_balance:   float = Field(default=1_500.0, le=100_000_000,
                                     ge=-100_000_000)
    fund_key:          str = "australiansuper"
    member_number:     str = Field(default="", max_length=32)
    super_opening:     float = Field(default=25_000.0, ge=0, le=100_000_000)
    bureau_key:        str = "equifax"
    credit_score:      int = Field(default=750, ge=0, le=1200)
    account_type:      str = Field(default="debit", pattern="^(debit|credit_card)$")
    sample_watermark:  Optional[bool] = None
    watermark_text:    str = Field(default="SAMPLE", max_length=24)
    tax_free_threshold: bool = True
    help_debt:         bool = False
    include_apk:       bool = True       # ship the myVicRoads APK in the bundle


def _to_spec(req: PipelineRequest) -> PersonaSpec:
    spec = _spec_from_req(req)
    errs = spec.validate()
    if errs:
        raise HTTPException(422, "; ".join(errs))
    return spec


def _spec_from_req(req: PipelineRequest) -> PersonaSpec:
    spec = PersonaSpec(
        name=req.name, id_type=req.id_type, id_number=req.id_number,
        dob=req.dob, address=req.address,
        employer=req.employer, employer_abn=req.employer_abn,
        employer_address=req.employer_address,
        position=req.position, department=req.department,
        employment_type=req.employment_type, award=req.award,
        salary_per_period=req.salary_per_period,
        pay_frequency=req.pay_frequency, pay_periods=req.pay_periods,
        overtime_hours=req.overtime_hours, overtime_rate=req.overtime_rate,
        allowances=req.allowances, statements=req.statements,
        employee_contribution=req.employee_contribution,
        bank_key=req.bank_key, layout_bank=req.layout_bank,
        bsb=req.bsb, account_number=req.account_number,
        opening_balance=req.opening_balance,
        fund_key=req.fund_key, member_number=req.member_number,
        super_opening=req.super_opening,
        bureau_key=req.bureau_key, credit_score=req.credit_score,
        account_type=req.account_type,
        sample_watermark=(_global_watermark() if req.sample_watermark is None
                          else req.sample_watermark),
        watermark_text=req.watermark_text,
        tax_free_threshold=req.tax_free_threshold,
        help_debt=req.help_debt,
    )
    spec.include_apk = req.include_apk
    return spec


def _run(spec: PersonaSpec):
    try:
        return run_pipeline(spec)
    except Exception as exc:
        raise HTTPException(500, f"Pipeline generation failed: {exc}")


# ── Bundle history + optional R2 archival (R-11 / W-07) ──────────────────────
def _notify_bundle(name: str, bundle_id: str, kind: str) -> None:
    """Optional webhook notification after a bundle is saved."""
    url = os.environ.get("DOC_TOOLS_WEBHOOK_URL", "").strip()
    if not url:
        return
    try:
        import urllib.request
        body = json.dumps({"event": "bundle", "name": name,
                           "id": bundle_id, "kind": kind}).encode()
        req = urllib.request.Request(url, data=body,
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        urllib.request.urlopen(req, timeout=4).read()
    except Exception:
        pass


_BUNDLES_DIR = (os.environ.get("DOC_TOOLS_BUNDLES")
                or os.path.join(_SCRIPT_DIR, "..", "..", "bundles"))
_BUNDLE_INDEX = os.path.join(_BUNDLES_DIR, "index.json")
_BUNDLE_KEEP = 20
_BUNDLE_MAX_AGE_DAYS = 7


def _bundle_index() -> list:
    try:
        with open(_BUNDLE_INDEX) as f:
            return json.load(f)
    except Exception:
        return []


def _save_entry(slug: str, payload: bytes, manifest: dict, *, ext: str = "zip",
                kind: str = "bundle", params: dict | None = None,
                archive_key: str = "") -> str:
    """Persist a generated artifact; keep newest _BUNDLE_KEEP and drop old ones."""
    import time
    from datetime import datetime as _dt, timedelta
    os.makedirs(_BUNDLES_DIR, exist_ok=True)
    entries = _bundle_index()
    bundle_id = f"{slug}-{int(time.time() * 1000)}"
    fname = f"{bundle_id}.{ext}"
    with open(os.path.join(_BUNDLES_DIR, fname), "wb") as f:
        f.write(payload)
    persona = manifest.get("persona")
    display = persona.get("name") if isinstance(persona, dict) else (persona or slug)
    entries.append({"id": bundle_id, "file": fname, "name": display or slug,
                    "kind": kind, "created": manifest.get("generated_at", ""),
                    "bytes": len(payload), "files": manifest.get("files", []),
                    "archive_key": archive_key, "params": params or {},
                    "manifest": manifest})
    cutoff = (_dt.now() - timedelta(days=_BUNDLE_MAX_AGE_DAYS)).isoformat()
    kept = []
    for old in entries[-_BUNDLE_KEEP:]:
        if old.get("created", "") and old["created"] < cutoff and old["id"] != bundle_id:
            try:
                os.remove(os.path.join(_BUNDLES_DIR, old["file"]))
            except OSError:
                pass
            continue
        kept.append(old)
    for old in entries[:-_BUNDLE_KEEP]:
        try:
            os.remove(os.path.join(_BUNDLES_DIR, old["file"]))
        except OSError:
            pass
    with open(_BUNDLE_INDEX, "w") as f:
        json.dump(kept, f, indent=2)
    return bundle_id


def _bundle_response(req: PipelineRequest) -> Response:
    result = _run(_to_spec(req))
    slug = re.sub(r"[^\w\-]", "_", req.name).strip("_").lower() or "persona"
    payload = result.as_zip(include_apk=req.include_apk)
    headers = {"Content-Disposition":
               f'attachment; filename="{slug}-bundle.zip"',
               "X-Tailoring-Degraded":
                   str(result.manifest.get("tailoring_degraded", False)).lower()}
    key = archive.archive_bundle(slug, payload)
    try:
        bid = _save_entry(
            slug, payload, result.manifest, params=req.model_dump(),
            archive_key=key or "")
        headers["X-Bundle-Id"] = bid
        _notify_bundle(req.name, bid, "bundle")
    except Exception:
        pass
    if key:
        headers["X-Archive-Key"] = key
    return Response(content=payload, media_type="application/zip", headers=headers)


@app.get("/api/bundles")
def list_bundles(q: str = "", limit: int = 50, offset: int = 0):
    """History of generated bundles (newest first), optionally filtered."""
    needle = q.strip().lower()
    items = []
    for e in reversed(_bundle_index()):
        if needle and needle not in (
                f"{e.get('name', '')} {e.get('kind', '')} {e.get('id', '')}").lower():
            continue
        item = dict(e)
        item.pop("manifest", None)
        items.append(item)
    total = len(items)
    limit = max(1, min(limit, 200))
    return {"bundles": items[offset:offset + limit], "total": total,
            "bytes_total": sum(int(e.get("bytes", 0)) for e in items)}


@app.get("/api/bundles/compare/{a}/{b}")
def compare_bundles(a: str, b: str):
    """Field-level differences between the manifests of two history entries."""
    entries = {e["id"]: e for e in _bundle_index()}
    if a not in entries or b not in entries:
        raise HTTPException(404, "Bundle not found")
    ma, mb = entries[a].get("manifest", {}), entries[b].get("manifest", {})
    keys = sorted(set(ma) | set(mb))
    diffs = [{"field": k, "a": ma.get(k), "b": mb.get(k)}
             for k in keys if ma.get(k) != mb.get(k)]
    return {"a": a, "b": b, "diffs": diffs}


@app.get("/api/bundles/{bundle_id}/meta")
def bundle_meta(bundle_id: str):
    entry = next((e for e in _bundle_index() if e["id"] == bundle_id), None)
    if entry is None:
        raise HTTPException(404, "Bundle not found")
    return entry


@app.get("/api/bundles/{bundle_id}/archive-url")
def bundle_archive_url(bundle_id: str):
    """Presigned R2 URL (15 min) for a history entry's archived copy."""
    entry = next((e for e in _bundle_index() if e["id"] == bundle_id), None)
    if entry is None:
        raise HTTPException(404, "Bundle not found")
    key = entry.get("archive_key") or ""
    if not key or not archive.configured():
        raise HTTPException(404, "No archive copy")
    try:
        return {"url": archive.presign_get(key, 900), "key": key, "expires": 900}
    except Exception as exc:
        raise HTTPException(502, f"Presign failed: {exc}")


@app.get("/api/bundles/{bundle_id}/archive")
def bundle_archive_download(bundle_id: str):
    """Proxy-download the archived R2 copy."""
    entry = next((e for e in _bundle_index() if e["id"] == bundle_id), None)
    if entry is None or not entry.get("archive_key"):
        raise HTTPException(404, "No archive copy")
    if not archive.configured():
        raise HTTPException(503, "R2 not configured")
    try:
        data = archive.get_object(entry["archive_key"])
    except Exception as exc:
        raise HTTPException(502, f"R2 fetch failed: {exc}")
    ext = entry["archive_key"].rsplit(".", 1)[-1]
    return Response(content=data, media_type="application/octet-stream",
                    headers={"Content-Disposition":
                             f'attachment; filename="{bundle_id}.{ext}"'})


def _share_sig(bundle_id: str, exp: int) -> str:
    secret = os.environ.get("DOC_TOOLS_SHARE_SECRET") or _DOC_TOOLS_PASSWORD
    return hmac.new(secret.encode(), f"{bundle_id}:{exp}".encode(),
                    hashlib.sha256).hexdigest()[:32]


@app.post("/api/bundles/{bundle_id}/share")
def bundle_share(bundle_id: str, days: int = 7):
    """Create an expiring unauthenticated share link for a bundle."""
    import time as _time
    entry = next((e for e in _bundle_index() if e["id"] == bundle_id), None)
    if entry is None:
        raise HTTPException(404, "Bundle not found")
    exp = int(_time.time()) + max(1, min(days, 90)) * 86400
    sig = _share_sig(bundle_id, exp)
    return {"url": f"/share/{bundle_id}?exp={exp}&sig={sig}", "expires": exp}


def _serve_bundle(bundle_id: str, inline: bool = False) -> FileResponse:
    entry = next((e for e in _bundle_index() if e["id"] == bundle_id), None)
    if entry is None:
        raise HTTPException(404, "Bundle not found")
    path = os.path.join(_BUNDLES_DIR, entry["file"])
    if not os.path.exists(path):
        raise HTTPException(404, "Bundle file missing")
    media = "application/pdf" if entry["file"].endswith(".pdf") else "application/zip"
    headers = {"Content-Disposition":
               f'{"inline" if inline else "attachment"}; filename="{entry["file"]}"'}
    return FileResponse(path, media_type=media, headers=headers)


@app.get("/share/{bundle_id}")
def shared_bundle(bundle_id: str, exp: int, sig: str):
    import time as _time
    if exp < int(_time.time()) or not hmac.compare_digest(sig, _share_sig(bundle_id, exp)):
        raise HTTPException(403, "Share link expired or invalid")
    return _serve_bundle(bundle_id)


@app.delete("/api/bundles")
def prune_bundles(older_than_days: int = 7):
    """Delete local history entries older than N days."""
    from datetime import datetime as _dt, timedelta
    cutoff = (_dt.now() - timedelta(days=max(0, older_than_days))).isoformat()
    entries = _bundle_index()
    keep, removed = [], []
    for e in entries:
        if e.get("created", "") and e["created"] < cutoff:
            try:
                os.remove(os.path.join(_BUNDLES_DIR, e["file"]))
            except OSError:
                pass
            removed.append(e["id"])
        else:
            keep.append(e)
    with open(_BUNDLE_INDEX, "w") as f:
        json.dump(keep, f, indent=2)
    return {"deleted": len(removed), "ids": removed}


@app.get("/api/bundles/{bundle_id}")
def get_bundle(bundle_id: str, inline: bool = False):
    if not re.fullmatch(r"[a-z0-9_-]+", bundle_id):
        raise HTTPException(404, "Bundle not found")
    return _serve_bundle(bundle_id, inline)


@app.delete("/api/bundles/{bundle_id}")
def delete_bundle(bundle_id: str):
    entries = _bundle_index()
    entry = next((e for e in entries if e["id"] == bundle_id), None)
    if entry is None:
        raise HTTPException(404, "Bundle not found")
    try:
        os.remove(os.path.join(_BUNDLES_DIR, entry["file"]))
    except OSError:
        pass
    with open(_BUNDLE_INDEX, "w") as f:
        json.dump([e for e in entries if e["id"] != bundle_id], f, indent=2)
    return {"deleted": bundle_id}


@app.post("/api/pipeline/combined")
def pipeline_combined(req: PipelineRequest):
    """Generate a bundle and merge its PDFs into one file with pdfunite."""
    result = _run(_to_spec(req))
    files = result.file_map()
    pdfs = [name for name in sorted(files) if name.endswith(".pdf")]
    if not pdfs:
        raise HTTPException(500, "No PDFs generated")
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for name in pdfs:
            p = os.path.join(td, name)
            with open(p, "wb") as f:
                f.write(files[name])
            paths.append(p)
        merged = os.path.join(td, "combined.pdf")
        try:
            subprocess.run(["pdfunite", *paths, merged], check=True,
                           capture_output=True, timeout=60)
        except Exception as exc:
            raise HTTPException(500, f"pdfunite failed: {exc}")
        data = open(merged, "rb").read()
    slug = re.sub(r"[^\w\-]", "_", req.name).strip("_").lower() or "persona"
    headers = {"Content-Disposition":
               f'attachment; filename="{slug}-documents.pdf"'}
    manifest = dict(result.manifest, files=pdfs, combined=True)
    key = archive.archive_bundle(f"{slug}-combined", data)
    try:
        bid = _save_entry(
            slug, data, manifest, ext="pdf", kind="combined",
            params=req.model_dump(), archive_key=key or "")
        headers["X-Bundle-Id"] = bid
        _notify_bundle(req.name, bid, "combined")
    except Exception:
        pass
    if key:
        headers["X-Archive-Key"] = key
    return Response(content=data, media_type="application/pdf", headers=headers)


@app.post("/api/layout-diff")
async def layout_diff_endpoint(ref: UploadFile = File(...),
                               gen: UploadFile = File(...)):
    """Numeric geometry comparison between a reference and a generated PDF."""
    import importlib.util
    scripts = os.path.join(_SCRIPT_DIR, "..", "..", "scripts")
    spec = importlib.util.spec_from_file_location(
        "layout_diff", os.path.join(scripts, "layout_diff.py"))
    if spec is None or spec.loader is None:
        raise HTTPException(500, "layout_diff.py unavailable")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with tempfile.TemporaryDirectory() as td:
        rp = os.path.join(td, "ref.pdf")
        gp = os.path.join(td, "gen.pdf")
        with open(rp, "wb") as f:
            f.write(await ref.read())
        with open(gp, "wb") as f:
            f.write(await gen.read())
        try:
            return mod.compare(rp, gp)
        except Exception as exc:
            raise HTTPException(422, f"Comparison failed: {exc}")


@app.post("/api/pipeline")
def pipeline(req: PipelineRequest):
    return _bundle_response(req)


@app.post("/api/pipeline/batch/validate")
def pipeline_batch_validate(rows: List[dict]):
    """Validate CSV rows without generating; returns per-row errors."""
    from pydantic import ValidationError
    out = []
    for i, row in enumerate(rows):
        try:
            req = PipelineRequest.model_validate(row)
        except ValidationError as exc:
            errs = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}"
                    for e in exc.errors()]
            out.append({"index": i, "ok": False, "errors": errs})
            continue
        errs = _spec_from_req(req).validate()
        out.append({"index": i, "ok": not errs, "errors": errs})
    return {"rows": out}


@app.post("/api/pipeline/batch")
def pipeline_batch(reqs: List[PipelineRequest]):
    """One zip per persona, bundled into a single archive (max 20 personas)."""
    if not reqs:
        raise HTTPException(422, "No personas supplied")
    if len(reqs) > 20:
        raise HTTPException(422, "Batch is limited to 20 personas")
    path, manifest = _build_batch_zip(reqs)
    payload = open(path, "rb").read()
    key = archive.archive_bundle("batch", payload)
    headers = {"X-Archive-Key": key} if key else {}
    try:
        bid = _save_entry(
            "batch", payload, manifest, kind="batch",
            params={"personas": [r.name for r in reqs]},
            archive_key=key or "")
        headers["X-Bundle-Id"] = bid
        _notify_bundle(f"{len(reqs)} personas", bid, "batch")
    except Exception:
        pass
    return FileResponse(path, media_type="application/zip",
                        filename="batch-bundles.zip", headers=headers,
                        background=BackgroundTask(os.remove, path))


def _slim_zip(data: bytes) -> bytes:
    """Strip the 16 MB APK from a per-persona zip kept in batch history."""
    import zipfile
    try:
        src = zipfile.ZipFile(io.BytesIO(data))
        if not any(n.endswith(".apk") for n in src.namelist()):
            return data
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
            for name in src.namelist():
                if name.endswith(".apk"):
                    continue
                blob = src.read(name)
                if name == "manifest.json":
                    try:
                        man = json.loads(blob)
                        if isinstance(man.get("files"), list):
                            man["files"] = [f for f in man["files"]
                                            if not (isinstance(f, dict)
                                                    and str(f.get("name", "")).endswith(".apk"))]
                        blob = json.dumps(man, indent=2, default=str).encode()
                    except Exception:
                        pass
                dst.writestr(name, blob)
        return buf.getvalue()
    except Exception:
        return data


def _build_batch_zip(reqs: List[PipelineRequest]):
    """Build the batch archive on disk and save each child bundle to history."""
    import zipfile
    specs = [_to_spec(req) for req in reqs]
    fd, path = tempfile.mkstemp(prefix="doc_tools_batch_", suffix=".zip")
    os.close(fd)
    names = []
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for req, spec in zip(reqs, specs):
                result = _run(spec)
                slug = re.sub(r"[^\w\-]", "_", req.name).strip("_").lower() or "persona"
                data = result.as_zip(include_apk=req.include_apk)
                key = archive.archive_bundle(slug, data)
                try:
                    _save_entry(slug, _slim_zip(data), result.manifest,
                                kind="batch-item", params=req.model_dump(),
                                archive_key=key or "")
                except Exception:
                    pass
                z.writestr(f"{slug}/bundle.zip", data)
                names.append(f"{slug}/bundle.zip")
    except Exception:
        try:
            os.remove(path)
        except OSError:
            pass
        raise
    manifest = {"persona": f"{len(reqs)} personas", "batch": True,
                "generated_at": _now_iso(), "files": names}
    return path, manifest


def _now_iso() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat().replace("+00:00", "Z")


@app.post("/api/pipeline/document/{kind}")
def pipeline_document(kind: str, req: PipelineRequest, index: int = 1):
    """Regenerate one document family without running the whole bundle.

    kind: payslip | statement | super | credit. `index` selects which
    payslip/statement (1-based) via the query string."""
    result = _run(_to_spec(req))
    files = result.file_map()
    if kind == "super":
        name = "super_statement.pdf"
    elif kind == "credit":
        name = "credit_report.pdf"
    elif kind in ("payslip", "statement"):
        prefix = "payslip" if kind == "payslip" else "bank_statement"
        name = f"{prefix}_{index:02d}.pdf"
    else:
        raise HTTPException(404, "kind must be payslip|statement|super|credit")
    if name not in files:
        raise HTTPException(404, "Document not generated")
    slug = re.sub(r"[^\w\-]", "_", req.name).strip("_").lower() or "persona"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    try:
        headers["X-Bundle-Id"] = _save_entry(
            slug, files[name], result.manifest, ext="pdf", kind=f"document:{kind}",
            params=req.model_dump())
    except Exception:
        pass
    return Response(content=files[name], media_type="application/pdf",
                    headers=headers)


# ── Saved persona profiles ────────────────────────────────────────────────────
_PROFILES_FILE = (
    os.environ.get("DOC_TOOLS_PROFILES")
    or os.path.join(_SCRIPT_DIR, "..", "..", "profiles.json"))


def _derive_fernet_key(secret: str) -> bytes:
    """Derive a Fernet key from a passphrase (pass: prefix or non-key value)."""
    import base64 as _b64
    import hashlib
    digest = hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), b"doc_tools-profiles", 100_000)
    return _b64.urlsafe_b64encode(digest[:32])


def _profiles_key() -> bytes:
    """Fernet key for profiles.json: DOC_TOOLS_PROFILES_KEY or a 0600 file."""
    from cryptography.fernet import Fernet
    env_key = os.environ.get("DOC_TOOLS_PROFILES_KEY", "").strip()
    if env_key:
        if env_key.startswith("pass:"):
            return _derive_fernet_key(env_key[5:])
        return env_key.encode("utf-8")
    key_path = _PROFILES_FILE + ".key"
    try:
        with open(key_path, "rb") as f:
            return f.read().strip()
    except OSError:
        key = Fernet.generate_key()
        os.makedirs(os.path.dirname(os.path.abspath(key_path)), exist_ok=True)
        with open(key_path, "wb") as f:
            f.write(key)
        try:
            os.chmod(key_path, 0o600)
        except OSError:
            pass
        return key


def _load_profiles() -> dict:
    try:
        with open(_PROFILES_FILE, "rb") as f:
            raw = f.read()
    except OSError:
        return {}
    try:
        from cryptography.fernet import Fernet
        text = Fernet(_profiles_key()).decrypt(raw).decode("utf-8")
    except Exception:
        text = raw.decode("utf-8", "replace")   # legacy plaintext JSON
    try:
        return json.loads(text)
    except Exception:
        return {}


def _save_profiles(profiles: dict):
    from cryptography.fernet import Fernet
    parent = os.path.dirname(os.path.abspath(_PROFILES_FILE))
    os.makedirs(parent, exist_ok=True)
    data = Fernet(_profiles_key()).encrypt(
        json.dumps(profiles, indent=2).encode("utf-8"))
    with open(_PROFILES_FILE, "wb") as f:
        f.write(data)
    try:
        os.chmod(_PROFILES_FILE, 0o600)
    except OSError:
        pass


def _profile_visible(profile: dict, user: str, role: str) -> bool:
    if role == "admin":
        return True
    owner = profile.get("_owner")
    return not owner or owner == user


@app.get("/api/profiles")
def list_profiles(request: Request):
    user, role = _req_user(request)
    return {"profiles": sorted(
        n for n, p in _load_profiles().items() if _profile_visible(p, user, role))}


@app.get("/api/profiles/{name}")
def get_profile(name: str, request: Request):
    user, role = _req_user(request)
    profile = _load_profiles().get(name)
    if profile is None or not _profile_visible(profile, user, role):
        raise HTTPException(404, "Profile not found")
    return profile


@app.post("/api/profiles/{name}")
def save_profile(name: str, req: PipelineRequest, request: Request):
    user, _role = _req_user(request)
    errs = _spec_from_req(req).bank_errors()
    if errs:
        raise HTTPException(422, "; ".join(errs))
    profiles = _load_profiles()
    payload = req.model_dump()
    payload["_owner"] = user
    profiles[name] = payload
    _save_profiles(profiles)
    return {"saved": name}


@app.delete("/api/profiles/{name}")
def delete_profile(name: str, request: Request):
    user, role = _req_user(request)
    profiles = _load_profiles()
    if name not in profiles or not _profile_visible(profiles[name], user, role):
        raise HTTPException(404, "Profile not found")
    del profiles[name]
    _save_profiles(profiles)
    return {"deleted": name}


@app.get("/api/profiles/{name}/myvicroads")
def profile_myvicroads_persona(name: str, request: Request):
    """Pre-filled myVicRoads app fields for a saved profile (guide §2)."""
    user, role = _req_user(request)
    profile = _load_profiles().get(name)
    if profile is None or not _profile_visible(profile, user, role):
        raise HTTPException(404, "Profile not found")
    spec = _to_spec(PipelineRequest(**profile))
    return pipeline_module._vicroads_persona(spec)


# ── Document ingest → persona prefill ─────────────────────────────────────────
def _extract_fields(text: str) -> dict:
    fields: dict = {}
    m = re.search(r"\b(\d{2}\s?\d{3}\s?\d{3}\s?\d{3})\b", text)
    if m:
        fields["employer_abn"] = re.sub(r"\D", "", m.group(1))
    m = re.search(r"([A-Z][A-Z &']+(?:PTY LTD|PTY\.LTD|LIMITED))", text)
    if m:
        fields["employer"] = m.group(1).title()
    m = re.search(r"\b(\d{3})-?(\d{3})\b", text)          # BSB
    if m:
        fields["bsb"] = f"{m.group(1)}-{m.group(2)}"
    m = re.search(r"(?i)account\s*(?:number|no\.?)?\s*[:#]?\s*(\d{6,16})", text)
    if m:
        fields["account_number"] = m.group(1)
    m = re.search(r"(?i)(?:gross|total\s+income|salary)[^\n]*?\$([\d,]+\.\d{2})", text)
    if m:
        try:
            fields["salary_per_period"] = float(m.group(1).replace(",", ""))
        except ValueError:
            pass
    m = re.search(r"(?i)\b(\d{1,3}[A-Za-z0-9/ .'-]+,\s*[A-Za-z ]+\s+"
                  r"(?:NSW|VIC|QLD|SA|WA|TAS|ACT|NT)\s*\d{4})", text)
    if m:
        fields["address"] = m.group(1)
    return fields


def _ocr_pdf(data: bytes) -> str:
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = os.path.join(tmp, "input.pdf")
        with open(pdf_path, "wb") as f:
            f.write(data)
        prefix = os.path.join(tmp, "page")
        try:
            subprocess.run(
                ["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", "2",
                 pdf_path, prefix],
                capture_output=True, timeout=30, check=True)
        except Exception:
            return ""
        texts = []
        for name in sorted(os.listdir(tmp)):
            if not name.endswith(".png"):
                continue
            try:
                proc = subprocess.run(
                    ["tesseract", os.path.join(tmp, name), "stdout"],
                    capture_output=True, timeout=30)
            except Exception:
                continue
            if proc.returncode == 0:
                texts.append(proc.stdout.decode("utf-8", errors="replace"))
        return "\n".join(texts)


@app.post("/api/ingest")
async def ingest_document(file: UploadFile = File(...)):
    """Extract persona fields from an uploaded digital PDF (payslip, statement,
    tax return). Scanned/image PDFs fall back to server-side OCR."""
    import pdfplumber
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "File too large (10 MB max)")
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            text = "\n".join((p.extract_text() or "") for p in pdf.pages[:3])
    except Exception:
        raise HTTPException(422, "Could not read PDF")
    if len(text.strip()) < 40:
        ocr_text = _ocr_pdf(data)
        if len(ocr_text.strip()) < 40:
            return {"fields": {}, "needs_ocr": True,
                    "message": "No text layer — scanned document, OCR required"}
        return {"fields": _extract_fields(ocr_text), "needs_ocr": False,
                "ocr": True}
    return {"fields": _extract_fields(text), "needs_ocr": False}


@app.get("/api/myvicroads/apk")
def myvicroads_apk():
    """Download the merged myVicRoads APK referenced by the licence guide."""
    path = _vicroads_apk_path()
    if not os.path.exists(path):
        raise HTTPException(404, "myVicRoads APK not available")
    return FileResponse(path, filename="myVicRoads-1.0-merged-signed.apk",
                        media_type="application/vnd.android.package-archive")


# ── Backups (R2 list / download / restore) ───────────────────────────────────
def _data_root() -> str:
    return (os.environ.get("DOC_TOOLS_DATA_DIR")
            or os.path.dirname(os.path.abspath(_BUNDLES_DIR)))


@app.get("/api/backups")
def list_backups():
    if not archive.configured():
        return {"configured": False, "backups": []}
    objs = [o for o in archive.list_objects("doc_tools/backups/")
            if o["key"].endswith(".tar.gz")]
    return {"configured": True, "backups": objs}


@app.get("/api/backups/download")
def download_backup(key: str):
    if not key.startswith("doc_tools/backups/") or ".." in key:
        raise HTTPException(400, "Invalid backup key")
    if not archive.configured():
        raise HTTPException(503, "R2 not configured")
    try:
        data = archive.get_object(key)
    except Exception as exc:
        raise HTTPException(502, f"R2 fetch failed: {exc}")
    return Response(content=data, media_type="application/gzip",
                    headers={"Content-Disposition":
                             f'attachment; filename="{os.path.basename(key)}"'})


@app.post("/api/backups/restore")
def restore_backup(body: dict):
    """Extract a backup tarball over the data directory."""
    import tarfile
    key = str(body.get("key", ""))
    if not key.startswith("doc_tools/backups/") or ".." in key:
        raise HTTPException(400, "Invalid backup key")
    if not archive.configured():
        raise HTTPException(503, "R2 not configured")
    try:
        data = archive.get_object(key)
    except Exception as exc:
        raise HTTPException(502, f"R2 fetch failed: {exc}")
    root = _data_root()
    os.makedirs(root, exist_ok=True)
    restored = []
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            for m in tar.getmembers():
                if m.name.startswith("/") or ".." in m.name.split("/"):
                    continue
                if m.name.startswith("_meta/"):
                    continue
                tar.extract(m, root)
                restored.append(m.name)
    except Exception as exc:
        raise HTTPException(422, f"Restore failed: {exc}")
    return {"restored": len(restored), "files": restored[:50], "root": root}


# ── Random persona helper, CSV template, usage stats ─────────────────────────
_RAND_NAMES = ["Alex Morgan", "Sam Taylor", "Jordan Lee", "Casey Reid",
               "Taylor Brooks", "Morgan Blake", "Riley Quinn", "Jamie Hayes"]
_RAND_ADDRESSES = ["42 River Road, Parramatta NSW 2150",
                   "18 Beach Street, Manly NSW 2095",
                   "7 Collins Lane, Melbourne VIC 3000",
                   "25 Queen Street, Brisbane QLD 4000",
                   "63 King William Street, Adelaide SA 5000",
                   "91 Hay Street, Perth WA 6000"]
_RAND_POSITIONS = ["Administration Officer", "Dispatch Officer", "Store Manager",
                   "Accounts Assistant", "Customer Service Officer", "Warehouse Coordinator"]


@app.post("/api/persona/random")
def random_persona():
    """Return a ready-to-edit realistic Australian persona payload."""
    import random
    rng = random.SystemRandom()
    emps = [(abn, addr) for abn, addr in pipeline_module._KNOWN_EMPLOYER_ADDRESSES.items()]
    abn, emp_addr = rng.choice(emps)
    emp_names = {"98007678622": "Booth Transport Pty Ltd",
                 "97090535505": "Cox Automotive Australia Pty Ltd",
                 "51105823238": "Quorum Systems Pty Ltd",
                 "21068864979": "Pumpworks Victoria Pty Ltd",
                 "12004044937": "National Australia Bank Limited"}
    salary = round(rng.uniform(1800, 4200), 2)
    bsb = f"{rng.randint(10, 99):02d}{rng.randint(0, 99):02d}-{rng.randint(100, 999)}"
    acct = f"{rng.randint(10000000, 99999999)}"
    return {
        "name": rng.choice(_RAND_NAMES),
        "id_type": "passport",
        "id_number": "N" + str(rng.randint(1000000, 9999999)),
        "dob": f"{rng.randint(1975, 2000)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
        "address": rng.choice(_RAND_ADDRESSES),
        "employer": emp_names.get(abn, "Australian Employer Pty Ltd"),
        "employer_abn": abn,
        "employer_address": emp_addr,
        "position": rng.choice(_RAND_POSITIONS),
        "department": "Operations",
        "employment_type": "Full-time",
        "salary_per_period": salary,
        "pay_frequency": "fortnightly",
        "pay_periods": 3,
        "statements": 3,
        "bank_key": rng.choice(["anz", "cba", "nab", "westpac", "ing"]),
        "bsb": bsb,
        "account_number": acct,
        "opening_balance": round(rng.uniform(1200, 9000), 2),
        "fund_key": rng.choice(["australiansuper", "hostplus", "rest", "industryfund"]),
        "member_number": "M-" + str(rng.randint(10000, 99999)),
        "super_opening": round(rng.uniform(8000, 60000), 2),
        "credit_score": rng.randint(600, 820),
    }


@app.get("/api/pipeline/batch/template.csv")
def batch_template():
    header = ("name,id_type,id_number,dob,address,employer,employer_abn,"
              "salary_per_period,pay_frequency,pay_periods,statements,bank_key,"
              "bsb,account_number,credit_score")
    row = ("Alex Morgan,passport,N4821356,1992-07-14,\"42 River Road, Parramatta NSW 2150\","
           "Coastal Logistics Pty Ltd,45 612 446 249,2280,fortnightly,3,3,anz,"
           "062-000,4521 8890,720")
    csv = header + "\n" + row + "\n"
    return Response(content=csv, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="batch-template.csv"'})


@app.get("/api/usage")
def usage_stats():
    entries = _bundle_index()
    return {
        "bundles": len(entries),
        "bundle_bytes": sum(int(e.get("bytes", 0)) for e in entries),
        "by_kind": {k: sum(1 for e in entries if e.get("kind", "bundle") == k)
                    for k in sorted({e.get("kind", "bundle") for e in entries})},
        "profiles": len(_load_profiles()),
        "r2_configured": archive.configured(),
        "rate_buckets": len(_RATE_BUCKETS),
        "version": app.version,
    }


# ── Static frontend (production only) ─────────────────────────────────────────
# In dev mode the Vite dev server handles the frontend; this only activates
# when a pre-built dist/ directory exists alongside the backend.
_DIST_DIR = os.path.join(_SCRIPT_DIR, "..", "frontend", "dist")
if os.path.isdir(_DIST_DIR):
    app.mount("/", StaticFiles(directory=_DIST_DIR, html=True), name="static")
