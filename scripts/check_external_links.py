#!/usr/bin/env python3
"""Check external URLs cited in docs/*.md and docs/**/*.md (network).

Skips URLs that block bots (403/405/429/503) and reports dead links (404/410/5xx).
Usage: python3 scripts/check_external_links.py [--limit N]
"""
import argparse
import concurrent.futures
import glob
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")


def _fetch(url: str, method: str, headers: dict) -> tuple[int, bool]:
    """Return (status, transport_ok) for one request."""
    req = urllib.request.Request(url, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, True
    except urllib.error.HTTPError as e:
        return e.code, True
    except Exception:
        return 0, False


def _check(url: str) -> tuple[str, int]:
    """HEAD then GET, with one delayed GET retry for flaky bot responses."""
    headers = {"User-Agent": "Mozilla/5.0"}
    code, ok = _fetch(url, "HEAD", headers)
    if ok and code < 400:
        return url, code
    code, ok = _fetch(url, "GET", headers)
    if not ok:
        time.sleep(2.0)
        code, ok = _fetch(url, "GET", headers)
        if not ok:
            return url, 0
    if code in (404, 410, 429, 503):
        time.sleep(1.0)
        code, ok = _fetch(url, "GET", headers)
        if not ok:
            return url, 0
    return url, code


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    urls = set()
    for path in glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True):
        text = open(path, encoding="utf-8").read()
        urls.update(URL_RE.findall(text))
    urls = sorted(u.rstrip(".,;:") for u in urls if "<" not in u)
    if args.limit:
        urls = urls[:args.limit]
    bad = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for url, code in ex.map(_check, urls):
            if code in (403, 405, 429, 503):
                continue  # bot-blocked, not a dead link
            if code == 0 or code in (404, 410, 500, 502, 504) or code >= 520:
                bad.append((url, code))
    print(f"checked {len(urls)} external link(s); {len(bad)} dead")
    for url, code in bad:
        print(f"  {code or 'ERR'} {url}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
