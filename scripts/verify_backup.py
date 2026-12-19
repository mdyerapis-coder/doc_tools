#!/usr/bin/env python3
"""Verify the newest R2 backup: checksum + tar readability. Alerts on failure."""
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

PREFIX = "doc_tools/backups/"


def main() -> int:
    if not archive.configured():
        print("R2 not configured", file=sys.stderr)
        return 2
    try:
        objs = [o for o in archive.list_objects(PREFIX)
                if o["key"].endswith(".tar.gz")]
        if not objs:
            raise RuntimeError("no backups found")
        key = objs[0]["key"]
        data = archive.get_object(key)
        digest = hashlib.sha256(data).hexdigest()
        sidecar = archive.get_object(key + ".sha256").decode().split()[0]
        if digest != sidecar:
            raise RuntimeError(f"checksum mismatch for {key}")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            names = tar.getnames()
        if not names:
            raise RuntimeError("empty archive")
        print(f"OK {key} {len(data)} bytes sha256={digest[:12]} files={len(names)}")
        return 0
    except Exception as exc:
        print(f"verify failed: {exc}", file=sys.stderr)
        archive.alert(f"verify failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
