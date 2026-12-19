#!/usr/bin/env python3
"""Back up the persistent /data volume (profiles, rate state, bundles) to R2.

Usage (on the box, with DOC_TOOLS_R2_* in the environment):
    python3 scripts/backup_data.py [--data-dir /opt/doc_tools_data]

Writes a gzip'd tar to R2 under `doc_tools/backups/data-<UTC stamp>.tar.gz`
plus a `.sha256` sidecar, includes /opt/doc_tools.env when present (so a lost
box can be restored with its keys), and prunes to the newest KEEP backups.
Posts to DOC_TOOLS_ALERT_WEBHOOK on failure.
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app", "backend"))

import archive  # noqa: E402

KEEP = 30


def _tar_bytes(data_dir: str, env_file: str = "") -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        if os.path.isdir(data_dir):
            for name in sorted(os.listdir(data_dir)):
                tar.add(os.path.join(data_dir, name), arcname=name)
        if env_file and os.path.isfile(env_file):
            tar.add(env_file, arcname="_meta/doc_tools.env")
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir",
                    default=os.environ.get("DOC_TOOLS_DATA_DIR", "/opt/doc_tools_data"))
    ap.add_argument("--env-file", default="/opt/doc_tools.env")
    ap.add_argument("--prefix", default="doc_tools/backups")
    ap.add_argument("--keep", type=int, default=KEEP)
    args = ap.parse_args()
    if not archive.configured():
        print("R2 not configured (set DOC_TOOLS_R2_* env vars)", file=sys.stderr)
        archive.alert("R2 not configured")
        return 2
    try:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        key = f"{args.prefix}/data-{stamp}.tar.gz"
        payload = _tar_bytes(args.data_dir, args.env_file)
        archive.put_object(key, payload)
        digest = hashlib.sha256(payload).hexdigest()
        archive.put_object(key + ".sha256", f"{digest}  {os.path.basename(key)}\n".encode())
        removed = archive.prune(args.prefix + "/", keep=args.keep * 2)  # pairs + sidecars
        print(f"backed up {len(payload)} bytes sha256={digest} -> {key} (pruned {removed})")
        return 0
    except Exception as exc:
        print(f"backup failed: {exc}", file=sys.stderr)
        archive.alert(f"failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
