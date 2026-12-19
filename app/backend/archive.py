"""Optional Cloudflare R2 archival for generated bundles (R-11 / W-07).

R2 exposes an S3-compatible API, so signed requests are all that is needed —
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
import re
import urllib.error
import urllib.parse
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


def alert(message: str) -> None:
    """Best-effort POST to DOC_TOOLS_ALERT_WEBHOOK (never raises)."""
    import json
    url = os.environ.get("DOC_TOOLS_ALERT_WEBHOOK", "").strip()
    if not url:
        return
    try:
        req = urllib.request.Request(
            url, data=json.dumps({"text": f"doc_tools: {message}"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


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


def _quote_path(path: str) -> str:
    return "/".join(urllib.parse.quote(seg, safe="-_.~") for seg in path.split("/"))


def _canonical_query(query: str) -> str:
    if not query:
        return ""
    pairs = urllib.parse.parse_qsl(query, keep_blank_values=True)
    return "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
        for k, v in sorted(pairs))


def signed_headers(method: str, host: str, path: str, payload: bytes,
                   access: str, secret: str, now: datetime.datetime,
                   region: str = "auto", service: str = "s3",
                   query: str = "", content_type: str = "application/zip") -> dict:
    """Return headers for an AWS SigV4 signed request (query-aware)."""
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()
    cq = _canonical_query(query)
    canonical = (
        f"{method}\n{path}\n{cq}\n"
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
        "Content-Type": content_type,
    }


def _request(method: str, key: str = "", query: str = "", payload: bytes = b"",
             timeout: int = 15) -> bytes:
    cfg = _config()
    host = cfg["endpoint"].split("://", 1)[-1]
    path = "/" + _quote_path(f"{cfg['bucket']}/{key.lstrip('/')}") if key else \
        "/" + _quote_path(cfg["bucket"])
    url = f"{cfg['endpoint']}{path}" + (f"?{query}" if query else "")
    headers = signed_headers(method, host, path, payload, cfg["access"],
                             cfg["secret"],
                             datetime.datetime.now(datetime.timezone.utc),
                             query=query)
    req = urllib.request.Request(url, data=payload if method in ("PUT", "POST") else None,
                                 headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def put_object(key: str, payload: bytes, timeout: int = 15) -> str:
    """Upload payload to R2 under key; return the object key."""
    _request("PUT", key, payload=payload, timeout=timeout)
    return key


def get_object(key: str, timeout: int = 30) -> bytes:
    """Download an object from R2."""
    return _request("GET", key, timeout=timeout)


def delete_object(key: str, timeout: int = 15) -> None:
    _request("DELETE", key, timeout=timeout)


def list_objects(prefix: str, timeout: int = 15) -> list[dict]:
    """List objects under prefix (newest first) with key/size/last_modified."""
    q = urllib.parse.urlencode({"list-type": "2", "prefix": prefix, "max-keys": "1000"})
    try:
        xml = _request("GET", "", query=q, timeout=timeout).decode("utf-8", "replace")
    except Exception:
        return []
    out = []
    for block in re.findall(r"<Contents>(.*?)</Contents>", xml, re.S):
        key = re.search(r"<Key>(.*?)</Key>", block, re.S)
        size = re.search(r"<Size>(.*?)</Size>", block, re.S)
        lm = re.search(r"<LastModified>(.*?)</LastModified>", block, re.S)
        if key:
            out.append({"key": key.group(1), "size": int(size.group(1)) if size else 0,
                        "last_modified": lm.group(1) if lm else ""})
    out.sort(key=lambda o: o.get("last_modified", ""), reverse=True)
    return out


def presign_get(key: str, expires: int = 900, timeout: int = 15) -> str:
    """Return a presigned GET URL valid for `expires` seconds."""
    cfg = _config()
    host = cfg["endpoint"].split("://", 1)[-1]
    path = "/" + _quote_path(f"{cfg['bucket']}/{key.lstrip('/')}")
    now = datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date = now.strftime("%Y%m%d")
    scope = f"{date}/auto/s3/aws4_request"
    params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{cfg['access']}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(int(expires)),
        "X-Amz-SignedHeaders": "host",
    }
    cq = _canonical_query(urllib.parse.urlencode(params))
    canonical = f"GET\n{path}\n{cq}\nhost:{host}\n\nhost\nUNSIGNED-PAYLOAD"
    to_sign = (f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n"
               + hashlib.sha256(canonical.encode("utf-8")).hexdigest())
    sig = hmac.new(_signing_key(cfg["secret"], date, "auto", "s3"),
                   to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{cfg['endpoint']}{path}?{cq}&X-Amz-Signature={sig}"


def prune(prefix: str, keep: int = 30) -> int:
    """Keep the newest `keep` objects under prefix; delete the rest."""
    objs = list_objects(prefix)
    removed = 0
    for obj in objs[keep:]:
        try:
            delete_object(obj["key"])
            removed += 1
        except Exception:
            pass
    return removed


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
