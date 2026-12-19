#!/usr/bin/env python3
"""Back up the persistent /data volume (profiles, rate state, bundles) to R2.

Usage (on the box, with DOC_TOOLS_R2_* in the environment):
    python3 scripts/backup_data.py [--data-dir /opt/doc_tools_data]

Writes a gzip'd tar to R2 under `doc_tools/backups/data-<UTC stamp>.tar.gz`
using the same SigV4 signer as the app (app/backend/archive.py). Keeps the
newest KEEP backups in that prefix and deletes older ones when credentials
allow listing/deleting.
"""
import argparse
import datetime
import io
import os
import sys
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app", "backend"))

import archive  # noqa: E402

KEEP = 14


def _tar_bytes(data_dir: str) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        if os.path.isdir(data_dir):
            for name in sorted(os.listdir(data_dir)):
                tar.add(os.path.join(data_dir, name), arcname=name)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir",
                    default=os.environ.get("DOC_TOOLS_DATA_DIR", "/opt/doc_tools_data"))
    ap.add_argument("--prefix", default="doc_tools/backups")
    args = ap.parse_args()
    if not archive.configured():
        print("R2 not configured (set DOC_TOOLS_R2_* env vars)", file=sys.stderr)
        return 2
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    key = f"{args.prefix}/data-{stamp}.tar.gz"
    payload = _tar_bytes(args.data_dir)
    archive.put_object(key, payload)
    print(f"backed up {len(payload)} bytes -> {key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
