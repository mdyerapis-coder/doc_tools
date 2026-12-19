#!/usr/bin/env python3
"""Check every internal link and anchor in the built HTML pages.

Usage:  .venv/bin/python scripts/check_links.py
Exit 1 if any internal href points at a missing file or a missing anchor.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "app", "frontend", "dist")
HREF = re.compile(r'href="([^"]+)"')


def _file_for(href: str, current: str) -> str:
    if href.startswith("#/"):  # hash-router route in the SPA shell
        return ""
    if href.startswith("#"):
        return current
    path = href.split("#")[0].split("?")[0]
    if path in ("", "/"):
        return os.path.join(DIST, "index.html")
    if path.startswith("/api/"):
        return ""
    return os.path.join(DIST, path.lstrip("/"))


def _anchors(html: str) -> set:
    return set(re.findall(r'\bid="([^"]+)"', html))


def check() -> list:
    pages = sorted(f for f in os.listdir(DIST) if f.endswith(".html"))
    anchors_cache = {}
    problems = []
    for name in pages:
        current = os.path.join(DIST, name)
        html = open(current, encoding="utf-8").read()
        for href in HREF.findall(html):
            if href.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            target = _file_for(href, current)
            if not target:
                continue
            if not os.path.exists(target):
                problems.append(f"{name}: missing file {href}")
                continue
            frag = href.split("#", 1)[1] if "#" in href else ""
            if frag:
                if target not in anchors_cache:
                    anchors_cache[target] = _anchors(open(target, encoding="utf-8").read())
                if frag not in anchors_cache[target]:
                    problems.append(f"{name}: missing anchor {href}")
    return problems


if __name__ == "__main__":
    bad = check()
    if bad:
        print("\n".join(bad))
        sys.exit(1)
    print("internal links ok")
