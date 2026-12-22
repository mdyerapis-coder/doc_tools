#!/usr/bin/env node
// Functional browser test for pipeline.html using headless Chromium + CDP.
// Skips cleanly when chromium/node WebSocket support is unavailable.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const DIST = path.join(ROOT, "app", "frontend", "dist");

function findChromium() {
  for (const p of ["/usr/bin/chromium", "/usr/bin/chromium-browser",
                   "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable"]) {
    if (fs.existsSync(p)) return p;
  }
  return null;
}

const chrome = findChromium();
if (!chrome || typeof WebSocket === "undefined") {
  console.log("SKIP browser test (no chromium or WebSocket)");
  process.exit(0);
}

const server = http.createServer((req, res) => {
  const file = path.join(DIST, req.url.split("?")[0] === "/" ? "index.html" : req.url.split("?")[0]);
  try {
    const data = fs.readFileSync(file);
    res.writeHead(200, { "Content-Type": file.endsWith(".html") ? "text/html" : "application/octet-stream" });
    res.end(data);
  } catch {
    res.writeHead(404); res.end("nope");
  }
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "doc_tools_chrome_"));
const proc = spawn(chrome, [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
  `--user-data-dir=${profileDir}`, "--remote-debugging-port=0", "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });
let stderr = "";
proc.stderr.on("data", (d) => { stderr += d.toString(); });

async function waitForDevtools() {
  for (let i = 0; i < 100; i++) {
    const m = stderr.match(/DevTools listening on (ws:\/\/[^\s]+)/);
    if (m) return m[1];
    if (proc.exitCode !== null) break;
    await new Promise((r) => setTimeout(r, 100));
  }
  return null;
}

function cdp(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const events = [];
  const ready = new Promise((res) => ws.addEventListener("open", res));
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
    } else if (msg.method) events.push(msg.method);
  });
  return {
    ready, events,
    send(method, params = {}, sessionId = undefined) {
      const myId = ++id;
      return new Promise((resolve, reject) => {
        pending.set(myId, { resolve, reject });
        const msg = { id: myId, method, params };
        if (sessionId) msg.sessionId = sessionId;
        ws.send(JSON.stringify(msg));
      });
    },
    close() { ws.close(); },
  };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const wsUrl = await waitForDevtools();
  if (!wsUrl) {
    console.log("SKIP browser test (chromium could not start: " + stderr.slice(0, 120) + ")");
    proc.kill("SIGKILL");
    server.close();
    return;
  }
  const browser = cdp(wsUrl);
  await browser.ready;
  const { targetId } = await browser.send("Target.createTarget", { url: "about:blank" });
  // Attach to page target via flattened session
  const attach = await browser.send("Target.attachToTarget", { targetId, flatten: true });
  const sessionId = attach.sessionId;
  const send = (method, params = {}) => browser.send(method, params, sessionId);
  await send("Page.enable");
  await send("Runtime.enable");

  const mockScript = `
  (function () {
    window.__calls = [];
    const bundles = [
      { id: "b1", name: "Alpha Person", kind: "bundle", bytes: 2048, created: "2026-12-20T00:00:00Z", params: { name: "Alpha Person" }, archive_key: "doc_tools/bundles/alpha.zip" },
      { id: "b2", name: "Beta Person", kind: "combined", bytes: 1024, created: "2026-12-20T00:01:00Z", params: { name: "Beta Person", bank_key: "retired-bank", layout_bank: "retired-style" } }
    ];
    const json = (o) => new Response(JSON.stringify(o), { status: 200, headers: { "Content-Type": "application/json" } });
    window.fetch = async function (url, opts) {
      const u = String(url);
      window.__calls.push({ url: u, method: (opts && opts.method) || "GET", body: opts && opts.body });
      if (u.includes("/api/settings")) return json({});
      if (u.includes("/api/profiles")) return json({ profiles: [] });
      if (u.includes("/api/bundles/compare/")) return json({ a: "b1", b: "b2", diffs: [{ field: "persona", a: { name: "Alpha Person" }, b: { name: "Beta Person" } }] });
      if (u.includes("/api/bundles")) return json({ bundles: bundles, total: 2, bytes_total: 3072 });
      if (u.includes("/api/pipeline/batch/validate")) return json({ rows: [{ index: 0, ok: true, errors: [] }, { index: 1, ok: false, errors: ["id_number: bad"] }] });
      if (u.includes("/api/pipeline/batch")) return new Response(new Blob(["PK"]), { status: 200 });
      if (u.includes("/api/layout-diff")) return json({ profile_corr: 0.5, band_match: 0.4, ref_pages: 1, gen_pages: 1 });
      return json({});
    };
  })();`;
  await send("Page.addScriptToEvaluateOnNewDocument", { source: mockScript });
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/pipeline.html` });
  await sleep(1200);

  const evalJs = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error("page JS error: " + JSON.stringify(r.exceptionDetails).slice(0, 400));
    return r.result.value;
  };
  let failures = 0;
  const check = (cond, msg) => { if (!cond) { console.error("FAIL:", msg); failures++; } };

  // 1. History list + R2 key + filter request
  const listText = await evalJs(`document.getElementById("bundle-list").textContent`);
  check(listText.includes("Alpha Person") && listText.includes("R2:"), "history renders with archive key: " + listText.slice(0, 120));
  const stale = await evalJs(`(function () {
    const load = Array.from(document.querySelectorAll("#bundle-list button"))
      .filter(b => b.textContent === "Load persona");
    load[1].click();
    const bank = document.getElementById("bank_key");
    const style = document.getElementById("layout_bank");
    const save = document.getElementById("profile-save");
    document.getElementById("profile-name").value = "replacement";
    const saves = () => window.__calls.filter(c => c.url.endsWith("/profiles/replacement"));
    save.click();
    const invalid = bank.selectedIndex < 0 && style.selectedIndex < 0 && !saves().length;
    bank.value = "nab";
    bank.dispatchEvent(new Event("change"));
    save.click();
    const blocked = !saves().length;
    style.value = "";
    style.dispatchEvent(new Event("change"));
    save.click();
    return { invalid, blocked, saved: saves().map(c => JSON.parse(c.body)) };
  })()`);
  check(stale.invalid && stale.blocked, "retired bank and style must be explicitly replaced");
  check(stale.saved.length === 1 && stale.saved[0].bank_key === "nab" && stale.saved[0].layout_bank === "",
        "Same as bank is a valid explicit replacement");
  await evalJs(`(function(){var f=document.getElementById("bundle-filter"); f.value="Alpha"; f.dispatchEvent(new Event("input")); return true;})()`);
  await sleep(300);
  const calls1 = await evalJs(`window.__calls.map(c => c.url).join("\\n")`);
  check(calls1.includes("q=Alpha"), "filter requests q=Alpha");

  // 2. Compare manifests
  await evalJs(`(function(){
    var a=document.getElementById("compare-a"), b=document.getElementById("compare-b");
    a.value="b1"; b.value="b2";
    document.getElementById("compare-btn").click(); return true;})()`);
  await sleep(300);
  const cmpText = await evalJs(`document.getElementById("compare-out").textContent`);
  check(cmpText.includes("persona") && cmpText.includes("Alpha Person"), "compare shows manifest diff: " + cmpText);

  // 3. Batch CSV per-row validation + valid rows only
  await evalJs(`(function(){
    var t=document.getElementById("batch-csv");
    t.value="name,id_number,dob,employer,employer_abn,salary_per_period\\nGood Person,N1234567,1990-01-01,Good Co,51824753556,1000\\nBad Person,!!,1990-01-01,Bad Co,51824753556,1000";
    document.getElementById("batch-btn").click(); return true;})()`);
  await sleep(600);
  const batchStatus = await evalJs(`document.getElementById("batch-status").textContent`);
  check(batchStatus.includes("row 3") || batchStatus.includes("id_number"), "batch shows per-row error: " + batchStatus);
  const batchCall = await evalJs(`(function(){
    var c = window.__calls.filter(x => x.url.endsWith("/api/pipeline/batch")).pop();
    return c ? c.body : "";})()`);
  check(batchCall && JSON.parse(batchCall).length === 1 && JSON.parse(batchCall)[0].name === "Good Person",
        "batch sends only valid rows: " + batchCall);

  // 4. Layout diff UI with synthetic File objects
  await evalJs(`(function(){
    var dt1=new DataTransfer(), dt2=new DataTransfer();
    dt1.items.add(new File(["%PDF-1.4"], "ref.pdf", {type:"application/pdf"}));
    dt2.items.add(new File(["%PDF-1.4"], "gen.pdf", {type:"application/pdf"}));
    document.getElementById("layout-ref").files=dt1.files;
    document.getElementById("layout-gen").files=dt2.files;
    document.getElementById("layout-btn").click(); return true;})()`);
  await sleep(500);
  const layoutOut = await evalJs(`document.getElementById("layout-out").textContent`);
  check(layoutOut.includes("profile_corr"), "layout diff shows metrics: " + layoutOut);

  browser.close();
  proc.kill("SIGKILL");
  server.close();
  if (failures) { console.error(failures + " UI check(s) failed"); process.exit(1); }
  console.log("Browser UI checks passed");
}

main().catch((e) => { console.error(e); try { proc.kill("SIGKILL"); } catch {} server.close(); process.exit(1); });
