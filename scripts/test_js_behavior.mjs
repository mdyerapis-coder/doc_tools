#!/usr/bin/env node
// Functional checks for the inline guide scripts (calculators, picker, quiz, search)
// using a minimal DOM stub and node:vm. Run: node scripts/test_js_behavior.mjs
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const DIST = path.join(ROOT, "app", "frontend", "dist");

function makeEl(tag = "DIV") {
  const listeners = {};
  const el = {
    tagName: tag,
    value: "",
    innerHTML: "",
    textContent: "",
    children: [],
    style: {},
    _classes: new Set(),
    classList: {
      add(c) { el._classes.add(c); },
      remove(c) { el._classes.delete(c); },
      contains(c) { return el._classes.has(c); },
      toggle(c, on) { if (on) el._classes.add(c); else el._classes.delete(c); },
    },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    dispatch(type) { (listeners[type] || []).forEach((fn) => fn()); },
    querySelectorAll() { return []; },
    appendChild(c) { el.children.push(c); return c; },
  };
  return el;
}

function runPage(htmlName, setup, defaults = {}) {
  const html = fs.readFileSync(path.join(DIST, htmlName), "utf8");
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const els = new Map();
  const getEl = (id) => {
    if (!els.has(id)) els.set(id, makeEl());
    return els.get(id);
  };
  for (const [id, v] of Object.entries(defaults)) getEl(id).value = v;
  const document = { getElementById: getEl, createElement: (t) => makeEl(t) };
  const ctx = vm.createContext({ document, console });
  setup?.(getEl, ctx);
  for (const s of scripts) vm.runInContext(s, ctx);
  return { getEl, ctx };
}

function assert(cond, msg) {
  if (!cond) { console.error("FAIL:", msg); process.exitCode = 1; }
}

// Loan repayment calculator + eligibility quiz
{
  const { getEl } = runPage("guide-loans.html", null, {
    "lq-product": "credit-card", "lq-emp": "payg", "lq-credit": "good",
    "lq-deposit": "20",
  });
  for (const [id, v] of Object.entries({
    "lc-income": "2000", "lc-rent": "400", "lc-debt": "0",
    "lc-amount": "500000", "lc-rate": "6", "lc-term": "30",
  })) getEl(id).value = v;
  getEl("lc-income").dispatch("input");
  const out = getEl("lc-out").innerHTML;
  assert(out.includes("Monthly repayment:"), "loan calc renders");
  assert(out.includes("at +3% buffer:"), "loan calc shows buffer");
  assert(out.includes("Likely serviceable"), "loan calc verdict for comfortable income: " + out);
  getEl("lc-amount").value = "5000000";
  getEl("lc-amount").dispatch("input");
  assert(getEl("lc-out").innerHTML.includes("Shortfall"), "loan calc shortfall path");
  getEl("lq-product").value = "home";
  getEl("lq-emp").value = "payg";
  getEl("lq-credit").value = "good";
  getEl("lq-deposit").value = "20";
  getEl("lq-product").dispatch("change");
  const q = getEl("lq-out").innerHTML;
  assert(/home-loan-approval|Home Loan/.test(q), "loan quiz recommends home guide: " + q);
}

// Cashout fee calculator + method picker
{
  const { getEl } = runPage("guide-cashouts.html", null, {
    "cp-card": "debit", "cp-speed": "standard",
  });
  getEl("cc-amount").value = "1000";
  getEl("cc-fee").value = "5";
  getEl("cc-fixed").value = "0";
  getEl("cc-amount").dispatch("input");
  const out = getEl("cc-out").innerHTML;
  assert(out.includes("$950.00"), "cashout calc net: " + out);
  assert(out.includes("$50.00"), "cashout calc cost: " + out);
  getEl("cp-card").value = "credit";
  getEl("cp-amount").value = "1000";
  getEl("cp-speed").value = "standard";
  getEl("cp-card").dispatch("change");
  const pick = getEl("cp-out").innerHTML;
  assert(pick.includes("paypal-invoice-cashout"), "picker ranks paypal for credit: " + pick);
  getEl("cp-speed").value = "instant";
  getEl("cp-speed").dispatch("change");
  assert(getEl("cp-out").innerHTML.includes("<ol"), "picker renders ordered list");
}

// Guide filter (search)
{
  let root;
  const { getEl } = runPage("guide.html", (g) => {
    root = makeEl("DIV");
    const p1 = makeEl("P"); p1.textContent = "gift card resale method";
    const p2 = makeEl("P"); p2.textContent = "unrelated paragraph";
    root.children = [p1, p2];
    g("guide").children = root.children;
    g("guide-no-match");
  });
  const box = getEl("guide-filter");
  box.value = "gift";
  box.dispatch("input");
  const kids = getEl("guide").children;
  assert(kids[0].classList.contains("hidden-by-filter") === false, "matching block stays visible");
  assert(kids[1].classList.contains("hidden-by-filter") === true, "non-matching block hidden");
  box.value = "zzzz-no-match";
  box.dispatch("input");
  assert(kids[0].classList.contains("hidden-by-filter") === true, "no-match hides all");
}

if (!process.exitCode) console.log("JS behavior checks passed");
