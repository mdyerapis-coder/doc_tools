#!/usr/bin/env python3
"""Local red-teaming dashboard server.

Loops over the local darkweb/OSINT tooling installed on this box and presents
status, targets, findings, and an evidence log in one page. No third-party
dependencies.
"""
from __future__ import annotations

import json, os, subprocess, tempfile, threading, time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
EVIDENCE = DATA / "evidence.jsonl"
TARGETS = DATA / "targets.json"
FINDINGS = DATA / "findings.jsonl"
BIN = Path.home() / ".local/bin"
STATE = DATA / "status.json"
PORT = int(os.environ.get("DASH_PORT", "8787"))
_LOCK = threading.Lock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(cmd: list[str], timeout: int = 20) -> dict:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {"ok": p.returncode == 0, "rc": p.returncode,
                "out": p.stdout.strip()[:4000], "err": p.stderr.strip()[:1000]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "rc": -1, "out": "", "err": "timeout"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "rc": -1, "out": "", "err": str(e)}


def append_jsonl(path: Path, obj: dict) -> None:
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"raw": line})
    return out


def tor_status() -> dict:
    st = run([str(BIN / "dw-status")], timeout=25)
    is_tor, ip = False, ""
    r = run([str(BIN / "dw-curl"), "-sS", "-m", "20",
             "https://check.torproject.org/api/ip"], timeout=25)
    if r["ok"]:
        try:
            j = json.loads(r["out"])
            is_tor, ip = bool(j.get("IsTor")), str(j.get("IP", ""))
        except Exception:  # noqa: BLE001
            ip = r["out"][:120]
    svc = run(["systemctl", "--user", "is-active", "tor-darkweb.service"], timeout=10)
    return {"service": svc["out"] or svc["err"], "is_tor": is_tor, "ip": ip,
            "status": st.get("out", "")}


def discover(term: str) -> dict:
    term = (term or "").strip()
    if not term:
        return {"ok": False, "err": "empty query"}
    return run([str(BIN / "dw-search"), term], timeout=90)


def probe(url: str) -> dict:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "err": "url must start http(s)"}
    fd, tmp = tempfile.mkstemp(prefix="dash_probe_", suffix=".html")
    os.close(fd)
    try:
        r = run([str(BIN / "dw-curl"), "-sSL", "-m", "35", "-o", tmp,
                 "-w", "%{http_code} %{size_download} %{time_total}", url], timeout=45)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    code = ""
    if r["ok"] and r["out"]:
        code = r["out"]
    return {"ok": r["ok"] and code.split(" ")[0] == "200", "probe": code,
            "err": r["err"]}


def fetch(url: str, text: bool = True) -> dict:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "err": "url must start http(s)"}
    cmd = [str(BIN / "dw-fetch"), url]
    if text:
        cmd.append("--text")
    return run(cmd, timeout=70)


def load_targets() -> list[dict]:
    if not TARGETS.exists():
        return []
    try:
        return json.loads(TARGETS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []


def save_targets(t: list[dict]) -> None:
    TARGETS.parent.mkdir(parents=True, exist_ok=True)
    TARGETS.write_text(json.dumps(t, indent=2, ensure_ascii=False), encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "RedTeamDash/1.0"

    def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json")

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path == "/":
            body = (ROOT / "static" / "index.html").read_bytes()
            self._send(200, body, "text/html; charset=utf-8")
        elif u.path == "/static/app.js":
            self._send(200, (ROOT / "static" / "app.js").read_bytes(), "application/javascript")
        elif u.path == "/static/style.css":
            self._send(200, (ROOT / "static" / "style.css").read_bytes(), "text/css")
        elif u.path == "/api/status":
            tor = tor_status()
            data = {
                "tor": tor,
                "targets": load_targets(),
                "findings": load_jsonl(FINDINGS)[-200:],
                "evidence": load_jsonl(EVIDENCE)[-200:],
                "generated": now(),
            }
            self._json(data)
        elif u.path == "/api/discover":
            qs = parse_qs(u.query)
            self._json(discover((qs.get("q") or [""])[0]))
        elif u.path == "/api/probe":
            qs = parse_qs(u.query)
            res = probe((qs.get("url") or [""])[0])
            append_jsonl(EVIDENCE, {"ts": now(), "kind": "probe", "url": qs.get("url", [""])[0], "result": res})
            self._json(res)
        elif u.path == "/api/fetch":
            qs = parse_qs(u.query)
            res = fetch((qs.get("url") or [""])[0], (qs.get("text") or ["1"])[0] == "1")
            append_jsonl(EVIDENCE, {"ts": now(), "kind": "fetch", "url": qs.get("url", [""])[0],
                                    "ok": res.get("ok"), "bytes": len(res.get("out", "") or "")})
            self._json(res)
        elif u.path == "/api/rotatenext":
            res = run([str(BIN / "dw-newexit")], timeout=25)
            self._json({"ok": res["ok"], "out": res["out"], "err": res["err"]})
        else:
            self._json({"ok": False, "err": "not found"}, 404)

    def do_POST(self) -> None:
        u = urlparse(self.path)
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            self._json({"ok": False, "err": "cross-origin rejected"}, 403)
            return
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            self._json({"ok": False, "err": "application/json required"}, 415)
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            body = {}
        if u.path == "/api/targets":
            targets = load_targets()
            t = {
                "id": body.get("id") or f"t{int(time.time()*1000)}",
                "name": str(body.get("name", "")).strip()[:120],
                "url": str(body.get("url", "")).strip()[:400],
                "kind": str(body.get("kind", "site")).strip()[:40],
                "notes": str(body.get("notes", "")).strip()[:500],
                "added": now(),
            }
            if not t["name"] and not t["url"]:
                self._json({"ok": False, "err": "name or url required"}, 400)
                return
            targets.append(t)
            save_targets(targets)
            self._json({"ok": True, "target": t})
        elif u.path == "/api/findings":
            f = {
                "ts": now(),
                "title": str(body.get("title", "")).strip()[:200],
                "severity": str(body.get("severity", "info")).strip()[:20],
                "target": str(body.get("target", "")).strip()[:200],
                "detail": str(body.get("detail", "")).strip()[:2000],
            }
            if not f["title"]:
                self._json({"ok": False, "err": "title required"}, 400)
                return
            append_jsonl(FINDINGS, f)
            self._json({"ok": True, "finding": f})
        elif u.path == "/api/targets/delete":
            tid = body.get("id")
            targets = [t for t in load_targets() if t.get("id") != tid]
            save_targets(targets)
            self._json({"ok": True})
        elif u.path == "/api/findings/delete":
            idx = body.get("index")
            items = load_jsonl(FINDINGS)
            if not isinstance(idx, int) or not (0 <= idx < len(items)):
                self._json({"ok": False, "err": "invalid index"}, 400)
                return
            del items[idx]
            with _LOCK:
                tmp = FINDINGS.with_suffix(".jsonl.tmp")
                tmp.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
                tmp.replace(FINDINGS)
            self._json({"ok": True})
        else:
            self._json({"ok": False, "err": "not found"}, 404)

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"red-team dashboard: http://127.0.0.1:{PORT}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
