"""Spend Visualiser — FastAPI backend.

Turns a postcode into realistic demo spending data:

  1. Geocode the postcode (Nominatim, cached).
  2. Fetch real nearby places from OpenStreetMap via Overpass (key-free,
     queried concurrently across mirrors; cached). Falls back to Google
     Places (when an API key is configured) then to synthetic demo places.
  3. Generate spend transactions, recurring bills, and income; compute a
     summary the frontend charts.

Endpoints:
  POST /api/run    — postcode → full spend dataset
  GET  /api/health — liveness + whether a Google key is configured
"""
import os
import json
import time
import random
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import requests as http_requests
import pandas as pd
from geopy.geocoders import Nominatim
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# ── Config ────────────────────────────────────────────────────────────────────
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR   = os.environ.get("BOOTH_DATA_DIR")  # set by production launcher

# Dev: cache next to backend; settings two levels up.
# Prod: everything under $BOOTH_DATA_DIR (~/.config/booth-tools/).
CACHE_DIR     = os.path.join(_DATA_DIR or _SCRIPT_DIR, ".spend_cache")
SETTINGS_FILE = (
    os.path.join(_DATA_DIR, "settings.json")
    if _DATA_DIR
    else os.path.join(_SCRIPT_DIR, "..", "..", "settings.json")
)


def _get_api_key() -> str:
    """Load the Google API key fresh from settings.json on every call so GUI
    changes take effect immediately without a server restart."""
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE) as f:
                key = json.load(f).get("google_api_key", "")
            if key and key not in ("", "YOUR_API_KEY_HERE"):
                return key
    except Exception:
        pass
    return os.getenv("GOOGLE_API_KEY", "YOUR_API_KEY_HERE")


# ── Constants ─────────────────────────────────────────────────────────────────
PLACE_TYPES = [
    "restaurant", "cafe", "supermarket", "grocery_store",
    "convenience_store", "bakery", "meal_takeaway", "bar", "pharmacy",
]

# OpenStreetMap amenity values → our canonical categories (key-free source).
_OSM_AMENITY_MAP = {
    "restaurant": "restaurant",
    "cafe":       "cafe",
    "supermarket": "supermarket",
    "grocery":    "grocery_store",
    "convenience": "convenience_store",
    "bakery":     "bakery",
    "fast_food":  "meal_takeaway",
    "bar":        "bar",
    "pub":        "bar",
    "pharmacy":   "pharmacy",
}

# Overpass mirrors, queried concurrently — first non-empty result wins.
# Observed 2026-12-19: overpass-api.de works but is slow (~50s); kumi and
# private.coffee blip with HTML error pages; osm.ch answers valid JSON but
# with a stale (empty) database. All four are kept as fallbacks.
_OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.osm.ch/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)

CATEGORY_COLOURS = {
    "restaurant":             "#e63946",
    "cafe":                   "#f4a261",
    "supermarket":            "#2a9d8f",
    "grocery_store":          "#2a9d8f",
    "grocery_or_supermarket": "#2a9d8f",
    "convenience_store":      "#457b9d",
    "bakery":                 "#e9c46a",
    "meal_takeaway":          "#e76f51",
    "bar":                    "#6d6875",
    "pharmacy":               "#a8dadc",
    # ── Lender-visible categories ──
    "streaming":              "#7c3aed",  # purple — Netflix/Spotify/Stan
    "utilities":              "#0369a1",  # blue   — electricity/gas/internet
    "transport":              "#d97706",  # amber  — petrol/toll/Uber
    "insurance":              "#0891b2",  # teal   — health/car insurance
    "tax":                    "#c77dff",  # violet — PAYG (from payslip)
    "other":                  "#adb5bd",
}

INCOME_COLOURS = {
    "salary":       "#06d6a0",
    "freelance":    "#118ab2",
    "investments":  "#ffd166",
    "rental":       "#a8dadc",
    "other_income": "#8ecae6",
}

# Plausible spend amounts per category (min, max AUD).
AMOUNT_RANGES = {
    "restaurant":             (12, 85),
    "cafe":                   (4,  22),
    "supermarket":            (15, 180),
    "grocery_or_supermarket": (15, 180),
    "convenience_store":      (3,  40),
    "bakery":                 (3,  18),
    "meal_takeaway":          (10, 45),
    "bar":                    (8,  60),
    "pharmacy":               (5,  55),
    "other":                  (5,  50),
}

_PAY_FREQ_DAYS = {"weekly": 7, "fortnightly": 14, "monthly": 30}


# ── Cache helpers ─────────────────────────────────────────────────────────────
def _cache_path(key: str) -> str:
    return os.path.join(CACHE_DIR, hashlib.md5(key.encode()).hexdigest() + ".json")


def _load_cache(key: str):
    path = _cache_path(key)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None


def _save_cache(key: str, data) -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(_cache_path(key), "w") as f:
        json.dump(data, f)


def _cache_hit(key: str):
    """Cached data if present — including an EMPTY list, which is a valid
    result (e.g. no named places within the radius). None means cache miss."""
    return _load_cache(key)


# ── Utilities ─────────────────────────────────────────────────────────────────
def primary_category(types: list) -> str:
    """First type that maps to a known category, else 'other'."""
    for t in types:
        if t in CATEGORY_COLOURS:
            return t
    return "other"


# ── Geocoding ─────────────────────────────────────────────────────────────────
def postcode_to_latlon(postcode: str) -> tuple[float, float]:
    """Resolve a postcode to (lat, lon) via Nominatim, cached per postcode."""
    cache_key = f"geo:{postcode}"
    cached = _cache_hit(cache_key)
    if cached is not None:
        return cached["lat"], cached["lon"]

    geolocator = Nominatim(user_agent="spend_visualiser_gui/1.0")
    location = None
    for attempt in range(3):
        try:
            location = geolocator.geocode(postcode, country_codes=["au", "gb", "us", "nz"])
            break
        except Exception:
            if attempt == 2:
                raise HTTPException(500, f"Geocoding failed for postcode {postcode!r}")
            time.sleep(1)

    if location is None:
        raise HTTPException(400, f"Could not geocode postcode: {postcode!r}")

    result = {"lat": location.latitude, "lon": location.longitude}
    _save_cache(cache_key, result)
    return result["lat"], result["lon"]


# ── Places: OpenStreetMap Overpass (key-free, preferred) ──────────────────────
def fetch_nearby_places_osm(lat: float, lon: float, radius_m: int) -> list[dict]:
    """Real nearby places from OpenStreetMap via the Overpass API — no key needed.

    Queries all mirrors concurrently: the first mirror with a non-empty result
    wins (the official instance is slow but authoritative); valid-but-empty
    results from stale mirrors are kept only as a last-resort fallback. If
    every mirror fails outright, raises 502 so callers can fall back.
    """
    cache_key = f"places_osm:{lat:.5f},{lon:.5f},{radius_m}"
    cached = _cache_hit(cache_key)
    if cached is not None:
        return cached

    amenity_re = "|".join(_OSM_AMENITY_MAP)
    query = (
        "[out:json][timeout:25];"
        f'(node["amenity"~"^({amenity_re})$"](around:{radius_m},{lat:.5f},{lon:.5f});'
        f'way["amenity"~"^({amenity_re})$"](around:{radius_m},{lat:.5f},{lon:.5f});'
        ");out center 80;"
    )

    def _query_mirror(mirror: str) -> dict:
        resp = http_requests.post(
            mirror,
            data={"data": query},
            headers={"User-Agent": "doc_tools/1.0 (spend visualiser)"},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()  # raises on HTML error pages → that mirror is skipped

    data = None
    last_err: Exception | None = None
    with ThreadPoolExecutor(max_workers=len(_OVERPASS_MIRRORS)) as pool:
        futures = {pool.submit(_query_mirror, m): m for m in _OVERPASS_MIRRORS}
        for fut in as_completed(futures):
            try:
                result = fut.result()
                if result.get("elements"):
                    data = result
                    break  # non-empty result — stop waiting on the rest
                if data is None:
                    data = result  # keep first valid-but-empty as fallback
            except Exception as exc:
                last_err = exc  # this mirror failed; others may still succeed

    if data is None:
        raise HTTPException(502, f"Overpass API unreachable: {last_err}")

    places: list[dict] = []
    seen: set[str] = set()
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name", "").strip()
        if not name or name in seen:
            continue
        cat = _OSM_AMENITY_MAP.get(tags.get("amenity", ""))
        if not cat:
            continue
        seen.add(name)
        loc = el.get("center") or el
        places.append({
            "place_id": f"osm_{el.get('type', 'node')}_{el.get('id', 0)}",
            "name":     name,
            "types":    [cat],
            "lat":      loc.get("lat", lat),
            "lon":      loc.get("lon", lon),
            "vicinity": tags.get("addr:street", "")
                        or f"{tags.get('amenity', '').replace('_', ' ')} near {lat:.3f},{lon:.3f}",
        })

    _save_cache(cache_key, places)
    return places


# ── Places: Google Places API (New) — optional fallback ───────────────────────
# https://developers.google.com/maps/documentation/places/web-service/nearby-search
def fetch_nearby_places(lat: float, lon: float, radius_m: int) -> list[dict]:
    """Nearby places from Google Places API (New). Only used when an API key
    is configured; OSM is preferred and key-free."""
    cache_key = f"places_v2:{lat:.5f},{lon:.5f},{radius_m}"
    cached = _cache_hit(cache_key)
    if cached is not None:
        return cached

    url     = "https://places.googleapis.com/v1/places:searchNearby"
    api_key = _get_api_key()
    headers = {
        "X-Goog-Api-Key":  api_key,
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.types,"
            "places.location,places.formattedAddress"
        ),
        "Content-Type": "application/json",
    }

    places: list[dict] = []
    seen: set[str] = set()
    for place_type in PLACE_TYPES:
        payload = {
            "includedTypes":      [place_type],
            "maxResultCount":     20,
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": lat, "longitude": lon},
                    "radius": float(radius_m),
                }
            },
        }
        resp = http_requests.post(url, json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        if "error" in data:
            err = data["error"]
            raise HTTPException(
                400,
                f"Places API error {err.get('code', '?')}: {err.get('message', 'unknown')}",
            )

        for r in data.get("places", []):
            pid = r.get("id", "")
            if pid and pid not in seen:
                seen.add(pid)
                places.append({
                    "place_id": pid,
                    "name":     r.get("displayName", {}).get("text", "Unknown"),
                    "types":    r.get("types", []),
                    "lat":      r["location"]["latitude"],
                    "lon":      r["location"]["longitude"],
                    "vicinity": r.get("formattedAddress", ""),
                })

    _save_cache(cache_key, places)
    return places


def synthetic_places(lat: float, lon: float, n: int = 60) -> list[dict]:
    """Demo places when no real source is reachable — spread around the centre."""
    places = []
    for i in range(n):
        dlat = random.uniform(-0.015, 0.015)
        dlon = random.uniform(-0.018, 0.018)
        t    = PLACE_TYPES[i % len(PLACE_TYPES)]
        places.append({
            "place_id": f"synthetic_{i}",
            "name":     f"Demo {t.replace('_', ' ').title()} {i + 1}",
            "types":    [t],
            "lat":      lat + dlat,
            "lon":      lon + dlon,
            "vicinity": f"{abs(dlat * 111_000):.0f}m from centre",
        })
    return places


# ── Spend generation ──────────────────────────────────────────────────────────
def generate_demo_spend(places: list[dict], days: int) -> list[dict]:
    """Location-based spend: each place visited a few times over the window."""
    start = datetime.now() - timedelta(days=days)
    records = []
    for _ in range(min(200, len(places) * 4)):
        place = random.choice(places)
        cat   = primary_category(place["types"])
        date  = start + timedelta(days=random.randint(0, days))
        lo, hi = AMOUNT_RANGES.get(cat, (5, 50))
        records.append({
            "date":     date.strftime("%Y-%m-%d"),
            "place_id": place["place_id"],
            "name":     place["name"],
            "category": cat,
            "lat":      place["lat"],
            "lon":      place["lon"],
            "vicinity": place["vicinity"],
            "amount":   round(random.uniform(lo, hi), 2),
        })
    return sorted(records, key=lambda r: r["date"])


# ── Income generation ─────────────────────────────────────────────────────────
def generate_demo_income(days: int = 90, salary_per_period: float = 0,
                         pay_frequency: str = "fortnightly") -> list[dict]:
    """Income transactions for the past `days` days.

    If salary_per_period > 0 the user's real figure is used; otherwise a
    random demo amount is chosen. Adds occasional freelance, investment
    dividends, and (sometimes) rental income for realism.
    """
    start       = datetime.now() - timedelta(days=days)
    now         = datetime.now()
    freq_days   = _PAY_FREQ_DAYS.get(pay_frequency.lower(), 14)
    salary_base = (salary_per_period if salary_per_period > 0
                   else round(random.uniform(3_800, 7_500), 2))
    records     = []

    pay_date = start
    while pay_date <= now:
        records.append({
            "date":     pay_date.strftime("%Y-%m-%d"),
            "name":     "Salary",
            "category": "salary",
            "amount":   round(salary_base + random.uniform(-80, 80), 2),
            "type":     "income",
        })
        pay_date += timedelta(days=freq_days)

    for _ in range(random.randint(0, 3)):
        records.append({
            "date":     (start + timedelta(days=random.randint(0, days))).strftime("%Y-%m-%d"),
            "name":     "Freelance Payment",
            "category": "freelance",
            "amount":   round(random.uniform(400, 2_500), 2),
            "type":     "income",
        })

    if days >= 60:
        records.append({
            "date":     (start + timedelta(days=random.randint(30, days))).strftime("%Y-%m-%d"),
            "name":     "Investment Dividends",
            "category": "investments",
            "amount":   round(random.uniform(120, 650), 2),
            "type":     "income",
        })

    if random.random() > 0.5:
        for month in range(days // 30):
            records.append({
                "date":     (start + timedelta(days=month * 30)).strftime("%Y-%m-%d"),
                "name":     "Rental Income",
                "category": "rental",
                "amount":   round(random.uniform(800, 2_000), 2),
                "type":     "income",
            })

    return sorted(records, key=lambda r: r["date"])


# ── Regular lender-friendly expenses ─────────────────────────────────────────
# Predictable, recurring transactions a mortgage lender's serviceability
# assessment expects to see. Lender-safe: no gambling, no payday loans, no BNPL.
_STREAMING_OPTIONS = [
    {"name": "NETFLIX.COM",        "amount": 22.99},
    {"name": "SPOTIFY AU",         "amount": 12.99},
    {"name": "STAN ENTERTAINMENT", "amount": 14.00},
    {"name": "DISNEY PLUS",        "amount": 13.99},
    {"name": "YOUTUBE PREMIUM",    "amount": 17.99},
    {"name": "APPLE TV+",          "amount": 12.99},
]

_REGULAR_BILLS = [
    # Utilities — monthly direct debit
    {"name": "TELSTRA BROADBAND",     "category": "utilities", "lo": 89,  "hi": 109, "freq": 30},
    {"name": "OPTUS MOBILE",          "category": "utilities", "lo": 49,  "hi": 75,  "freq": 30},
    {"name": "AGL ELECTRICITY",       "category": "utilities", "lo": 110, "hi": 230, "freq": 30},
    {"name": "ORIGIN ENERGY GAS",     "category": "utilities", "lo": 55,  "hi": 135, "freq": 30},
    # Insurance — monthly
    {"name": "MEDIBANK HEALTH COVER", "category": "insurance", "lo": 145, "hi": 275, "freq": 30},
    {"name": "NRMA CAR INSURANCE",    "category": "insurance", "lo": 90,  "hi": 160, "freq": 30},
    # Transport — petrol fortnightly, tolls monthly
    {"name": "AMPOL PETROL",          "category": "transport", "lo": 70,  "hi": 115, "freq": 14},
    {"name": "LINKT E-TOLL",          "category": "transport", "lo": 18,  "hi": 55,  "freq": 30},
]

_GROCERY_NAMES = [
    "WOOLWORTHS SUPERMARKET",
    "COLES SUPERMARKET",
    "ALDI STORES",
    "COLES ONLINE",
    "WOOLWORTHS ONLINE",
    "IGA SUPERMARKET",
]


def generate_regular_expenses(days: int = 90) -> list[dict]:
    """Recurring monthly/fortnightly expenses for a realistic person.

    Covers HEM benchmark categories: communication, utilities, insurance,
    transport — plus weekly grocery shopping at alternating supermarkets.
    """
    start   = datetime.now() - timedelta(days=days)
    now     = datetime.now()
    records = []

    # 2–3 streaming services
    for svc in random.sample(_STREAMING_OPTIONS, random.randint(2, 3)):
        pay = start + timedelta(days=random.randint(0, 6))
        while pay <= now:
            records.append({
                "date":     pay.strftime("%Y-%m-%d"),
                "name":     svc["name"],
                "category": "streaming",
                "type":     "expense",
                "amount":   svc["amount"],
                "source":   "demo",
            })
            pay += timedelta(days=30)

    # Regular bills with slight day-of-month jitter
    for bill in _REGULAR_BILLS:
        pay = start + timedelta(days=random.randint(1, 8))
        while pay <= now:
            records.append({
                "date":     pay.strftime("%Y-%m-%d"),
                "name":     bill["name"],
                "category": bill["category"],
                "type":     "expense",
                "amount":   round(random.uniform(bill["lo"], bill["hi"]), 2),
                "source":   "demo",
            })
            pay += timedelta(days=bill["freq"])

    # Weekly grocery shopping, alternating supermarkets
    grocery_date = start + timedelta(days=random.randint(0, 3))
    week = 0
    while grocery_date <= now:
        store = _GROCERY_NAMES[week % len(_GROCERY_NAMES)]
        records.append({
            "date":     grocery_date.strftime("%Y-%m-%d"),
            "name":     store,
            "category": "supermarket",
            "type":     "expense",
            "amount":   round(random.uniform(75, 215), 2),
            "source":   "demo",
        })
        grocery_date += timedelta(days=7)
        week += 1

    return sorted(records, key=lambda r: r["date"])


# ── Summary stats ─────────────────────────────────────────────────────────────
def compute_summary(transactions: list[dict], income: list[dict]) -> dict:
    """Aggregate spend + income into the numbers the frontend charts."""
    df  = pd.DataFrame(transactions)
    idf = pd.DataFrame(income) if income else pd.DataFrame(columns=["date", "amount", "category"])

    df["date_dt"] = pd.to_datetime(df["date"])
    if len(idf):
        idf["date_dt"] = pd.to_datetime(idf["date"])

    # Spend stats
    by_cat     = df.groupby("category")["amount"].sum().round(2).to_dict()
    top_places = (
        df.groupby("name")["amount"].sum()
        .sort_values(ascending=False).head(5).round(2)
        .reset_index().rename(columns={"amount": "total"}).to_dict("records")
    )
    daily_spend = df.groupby("date_dt")["amount"].sum().reset_index()
    daily_spend["date"] = daily_spend["date_dt"].dt.strftime("%Y-%m-%d")

    # Income stats
    total_income  = round(float(idf["amount"].sum()), 2) if len(idf) else 0.0
    income_by_cat = (idf.groupby("category")["amount"].sum().round(2).to_dict()
                     if len(idf) else {})

    # Monthly income vs spend
    df["month"] = df["date_dt"].dt.strftime("%Y-%m")
    monthly_spend = df.groupby("month")["amount"].sum().round(2)
    if len(idf):
        idf["month"] = idf["date_dt"].dt.strftime("%Y-%m")
        monthly_income = idf.groupby("month")["amount"].sum().round(2)
    else:
        monthly_income = pd.Series(dtype=float)

    all_months = sorted(set(monthly_spend.index) | set(monthly_income.index))
    monthly = [
        {
            "month":  m,
            "spend":  round(float(monthly_spend.get(m, 0)), 2),
            "income": round(float(monthly_income.get(m, 0)), 2),
        }
        for m in all_months
    ]

    # Running net balance
    total_spend = round(float(df["amount"].sum()), 2)
    net_savings = round(total_income - total_spend, 2)
    savings_rate = round((net_savings / total_income * 100), 1) if total_income > 0 else 0.0

    all_dates = pd.date_range(df["date_dt"].min(), df["date_dt"].max(), freq="D")
    spend_by_day  = df.groupby("date_dt")["amount"].sum().reindex(all_dates, fill_value=0)
    income_by_day = (idf.groupby("date_dt")["amount"].sum().reindex(all_dates, fill_value=0)
                     if len(idf) else pd.Series(0, index=all_dates))
    running_balance = (income_by_day - spend_by_day).cumsum().round(2)
    daily_balance = [
        {"date": d.strftime("%Y-%m-%d"), "balance": float(v)}
        for d, v in running_balance.items()
    ]

    return {
        # Spend
        "total":            total_spend,
        "count":            int(len(df)),
        "avg":              round(float(df["amount"].mean()), 2),
        "date_min":         df["date"].min(),
        "date_max":         df["date"].max(),
        "by_category":      by_cat,
        "top_places":       top_places,
        "daily":            daily_spend[["date", "amount"]].to_dict("records"),
        # Income
        "total_income":     total_income,
        "income_count":     int(len(idf)),
        "income_by_category": income_by_cat,
        "net_savings":      net_savings,
        "savings_rate":     savings_rate,
        # Combined
        "monthly":          monthly,
        "daily_balance":    daily_balance,
    }


# ── Router ────────────────────────────────────────────────────────────────────
router = APIRouter()


class RunRequest(BaseModel):
    postcode:          str
    radius:            int   = 2000
    days:              int   = 90
    salary_per_period: float = 0                # 0 = generate random demo amount
    pay_frequency:     str   = "fortnightly"    # weekly | fortnightly | monthly


@router.post("/api/run")
async def run(body: RunRequest):
    lat, lon  = postcode_to_latlon(body.postcode)
    has_api   = _get_api_key() not in ("YOUR_API_KEY_HERE", "", None)
    using_api = False
    source    = "osm"
    api_error: str | None = None

    # Preferred: OpenStreetMap Overpass (real places, no key). Fall back to
    # Google Places if a key is configured, then to synthetic demo places.
    try:
        places = fetch_nearby_places_osm(lat, lon, body.radius)
    except Exception as exc:
        api_error = f"OSM: {exc}"
        if has_api:
            try:
                places    = fetch_nearby_places(lat, lon, body.radius)
                using_api = True
                source    = "google"
            except Exception as exc2:
                api_error += f" | Google: {exc2}"
                places    = synthetic_places(lat, lon, n=60)
                source    = "synthetic"
        else:
            places = synthetic_places(lat, lon, n=60)
            source = "synthetic"

    # Merge location-based spend with realistic recurring bills
    location_txns = generate_demo_spend(places, days=body.days)
    regular_txns  = generate_regular_expenses(days=body.days)
    txns          = sorted(location_txns + regular_txns, key=lambda r: r["date"])

    income  = generate_demo_income(
        days=body.days,
        salary_per_period=body.salary_per_period,
        pay_frequency=body.pay_frequency,
    )
    summary = compute_summary(txns, income)

    return {
        "centre":       {"lat": lat, "lon": lon},
        "postcode":     body.postcode,
        "places_count": len(places),
        "source":       source,
        "using_api":    using_api,
        "api_error":    api_error,
        "transactions": txns,
        "income":       income,
        "summary":      summary,
    }


def _ocr_ready() -> bool:
    import glob
    import shutil
    if not (shutil.which("tesseract") and shutil.which("pdftoppm")):
        return False
    bases = [os.environ.get("TESSDATA_PREFIX", "")]
    bases += glob.glob("/usr/share/tesseract-ocr/*/tessdata")
    bases += glob.glob("/usr/share/tessdata")
    return any(os.path.exists(os.path.join(b, "eng.traineddata"))
               for b in bases if b)


@router.get("/api/health")
async def health():
    try:
        import archive
        r2 = archive.configured()
    except Exception:
        r2 = False
    return {
        "status":      "ok",
        "has_api_key": _get_api_key() not in ("YOUR_API_KEY_HERE", "", None),
        "ocr":         _ocr_ready(),
        "r2_archival": r2,
    }