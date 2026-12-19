"""Optional Cloudflare R2 archival for generated bundles (R-11 / W-07).

R2 exposes an S3-compatible API, so a signed PUT is all that is needed —
no boto3 dependency. Configure with environment variables:

    DOC_TOOLS_R2_ENDPOINT    https://<account-id>.r2.cloudflarestorage.com
    DOC_TOOLS_R2_BUCKET      bucket name
    DOC_TOOLS_R2_ACCESS_KEY  R2 access key id
    DOC_TOOLS_R2_SECRET_KEY  R2 secret access key
    DOC_TOOLS_R2_PREFIX      optional key prefix (default "bundles")

When any variable is missing, archive_bundle() returns None and the app
behaves exactly as before.
"""

import datetime
import hashlib
import hmac
import os
import urllib.error
import urllib.request

_EMPTY_SHA = hashlib.sha256(b"").hexdigest()


def _config() -> dict:
    return {
        "endpoint": os.environ.get("DOC_TOOLS_R2_ENDPOINT", "").rstrip("/"),
        "bucket": os.environ.get("DOC_TOOLS_R2_BUCKET", ""),
        "access": os.environ.get("DOC_TOOLS_R2_ACCESS_KEY", ""),
        "secret": os.environ.get("DOC_TOOLS_R2_SECRET_KEY", ""),
        "prefix": os.environ.get("DOC_TOOLS_R2_PREFIX", "bundles").strip("/"),
    }


def configured() -> bool:
    cfg = _config()
    return all(cfg[k] for k in ("endpoint", "bucket", "access", "secret"))


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret: str, date: str, region: str, service: str) -> bytes:
    k = _sign(("AWS4" + secret).encode("utf-8"), date)
    k = _sign(k, region)
    k = _sign(k, service)
    return _sign(k, "aws4_request")


def signed_headers(method: str, host: str, path: str, payload: bytes,
                   access: str, secret: str, now: datetime.datetime,
                   region: str = "auto", service: str = "s3") -> dict:
    """Return headers for an AWS SigV4 signed request."""
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()
    canonical = (
        f"{method}\n{path}\n\n"
        f"host:{host}\nx-amz-content-sha256:{payload_hash}\n"
        f"x-amz-date:{amz_date}\n\n"
        "host;x-amz-content-sha256;x-amz-date\n"
        f"{payload_hash}"
    )
    scope = f"{date}/{region}/{service}/aws4_request"
    to_sign = (
        f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n"
        + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    )
    sig = hmac.new(_signing_key(secret, date, region, service),
                   to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "Host": host,
        "x-amz-date": amz_date,
        "x-amz-content-sha256": payload_hash,
        "Authorization": (
            f"AWS4-HMAC-SHA256 Credential={access}/{scope}, "
            f"SignedHeaders=host;x-amz-content-sha256;x-amz-date, "
            f"Signature={sig}"
        ),
        "Content-Type": "application/zip",
    }


def put_object(key: str, payload: bytes, timeout: int = 15) -> str:
    """Upload payload to R2 under key; return the object key."""
    cfg = _config()
    host = cfg["endpoint"].split("://", 1)[-1]
    path = f"/{cfg['bucket']}/{key.lstrip('/')}"
    url = f"{cfg['endpoint']}{path}"
    headers = signed_headers("PUT", host, path, payload, cfg["access"],
                             cfg["secret"], datetime.datetime.now(datetime.timezone.utc))
    req = urllib.request.Request(url, data=payload, headers=headers, method="PUT")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status not in (200, 201):
            raise RuntimeError(f"R2 upload failed: HTTP {resp.status}")
    return key


def archive_bundle(name: str, payload: bytes) -> str | None:
    """Archive a bundle zip to R2 when configured; return its key or None.

    Never raises: archival is best-effort and must not break a generation.
    """
    if not configured():
        return None
    cfg = _config()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)[:60]
    key = f"{cfg['prefix']}/{safe}-{stamp}.zip"
    try:
        return put_object(key, payload)
    except Exception:
        return None
