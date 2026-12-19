#!/usr/bin/env python3
"""Check external URLs cited in docs/*.md and docs/**/*.md (network).

Skips URLs that block bots (403/405/429) and reports dead links (404/410/5xx).
Usage: python3 scripts/check_external_links.py [--limit N]
"""
import argparse
import concurrent.futures
import glob
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")


def _check(url: str) -> tuple[str, int]:
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "doc_tools-linkcheck/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return url, r.status
    except urllib.error.HTTPError as e:
        if e.code in (403, 405, 429):
            return url, e.code
        return url, e.code
    except Exception:
        return url, 0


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
            if code == 0 or code >= 500 or code in (404, 410):
                bad.append((url, code))
    print(f"checked {len(urls)} external link(s); {len(bad)} dead")
    for url, code in bad:
        print(f"  {code or 'ERR'} {url}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
