#!/usr/bin/env python3
"""Prune old objects in R2: bundles keep N days/count; backups keep KEEP pairs."""
import argparse
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app", "backend"))

import archive  # noqa: E402


def _older_than(ts: str, days: int) -> bool:
    if not ts or days <= 0:
        return False
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return False
    return dt < datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundles-prefix", default=os.environ.get("DOC_TOOLS_R2_PREFIX", "bundles") + "/")
    ap.add_argument("--backups-prefix", default="doc_tools/backups/")
    ap.add_argument("--bundle-days", type=int, default=30)
    ap.add_argument("--bundle-keep", type=int, default=200)
    ap.add_argument("--backup-keep", type=int, default=30)
    args = ap.parse_args()
    if not archive.configured():
        print("R2 not configured", file=sys.stderr)
        return 2
    removed = 0
    bundles = archive.list_objects(args.bundles_prefix)
    for i, obj in enumerate(bundles):
        if i >= args.bundle_keep or _older_than(obj["last_modified"], args.bundle_days):
            try:
                archive.delete_object(obj["key"])
                removed += 1
            except Exception:
                pass
    backups = archive.list_objects(args.backups_prefix)
    for obj in backups[args.backup_keep * 2:]:
        try:
            archive.delete_object(obj["key"])
            removed += 1
        except Exception:
            pass
    print(f"pruned {removed} object(s) from R2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
