// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/scripts/check-no-browser-dialogs.mjs), Kandidat für @basicbar/ui.

// Guard: no browser dialogs (window.confirm/alert/prompt or bare confirm(/alert(/prompt() in src/.
// Use useConfirm() or the in-page Dialog instead. Run from frontend/:  node scripts/check-no-browser-dialogs.mjs
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { transformSync } from "esbuild";

// Any reference to window/globalThis/self .confirm/.alert/.prompt (called or not, optional chaining, .call, bracket
// form), and a bare confirm(/alert(/prompt( call. Exception: confirm({ ... }) is the useConfirm() result called
// with an options object (the browser function takes a string); alert/prompt get no exception. Member calls like
// x.confirm() and names like useConfirm/onConfirm pass.
const DOT = /\b(?:window|globalThis|self)\s*\??\.\s*(confirm|alert|prompt)\b/g;
const BRACKET = /\b(?:window|globalThis|self)\s*(?:\?\.)?\s*\[\s*['"`](confirm|alert|prompt)['"`]\s*\]/g;
const BARE = /(?<![\w$.])(?<!\.\s+)(confirm(?!\s*\(\s*\{)|alert|prompt)\s*\(/g;

/** Comments blanked, string literals kept (needed for the window['confirm'] form). */
function stripComments(src) {
  return src.replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, (m) => m.replace(/[^\n]/g, " "));
}

/** Replace comments and string/template literals by spaces (newlines kept) so only real code is scanned. */
export function stripNonCode(src, keepStrings = false) {
  if (keepStrings) return stripComments(src);
  let out = "", i = 0;
  while (i < src.length) {
    const c = src[i], n = src[i + 1];
    if (c === "/" && n === "/") { while (i < src.length && src[i] !== "\n") { out += " "; i++; } }
    else if (c === "/" && n === "*") {
      while (i < src.length && !(src[i] === "*" && src[i + 1] === "/")) { out += src[i] === "\n" ? "\n" : " "; i++; }
      out += "  "; i += 2;
    } else if (c === '"' || c === "'") {
      out += " "; i++;
      while (i < src.length && src[i] !== c && src[i] !== "\n") { if (src[i] === "\\") { out += " "; i++; } out += " "; i++; }
      out += " "; i++;
    } else if (c === "`") {
      // Template text is blanked, but ${...} expressions stay code (nesting handled by brace counting).
      out += " "; i++;
      while (i < src.length && src[i] !== "`") {
        if (src[i] === "\\") { out += "  "; i += 2; continue; }
        if (src[i] === "$" && src[i + 1] === "{") {
          let depth = 1; out += "  "; i += 2;
          while (i < src.length && depth) { if (src[i] === "{") depth++; else if (src[i] === "}") depth--; out += depth ? src[i] : " "; i++; }
          continue;
        }
        out += src[i] === "\n" ? "\n" : " "; i++;
      }
      out += " "; i++;
    } else { out += c; i++; }
  }
  return out;
}

export function findDialogCalls(src) {
  const code = stripNonCode(src);
  const withStrings = stripNonCode(src, true);
  const hits = [];
  for (const [re, text] of [[DOT, code], [BARE, code], [BRACKET, withStrings]]) {
    for (const m of text.matchAll(re)) hits.push({ call: m[1], line: text.slice(0, m.index).split("\n").length });
  }
  return hits;
}

function* walk(dir) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) yield* walk(p);
    else if (/\.(tsx?|jsx?)$/.test(name)) yield p;
  }
}

let failed = 0;
const eq = (label, got, want) => { if (got !== want) { failed++; console.error(`FAIL ${label}: got ${got}, want ${want}`); } };

// The detector itself.
const n = (s) => findDialogCalls(s).length;
eq("window.confirm", n("if (!window.confirm(t('x'))) return;"), 1);
eq("bare confirm", n("if (!confirm('x')) return;"), 1);
eq("alert", n("alert('x');"), 1);
eq("window.prompt spaced", n("window . prompt ('x')"), 1);
eq("inside template expr", n("const s = `a ${window.alert('x')}`;"), 1);
eq("window?.confirm", n("window?.confirm('x')"), 1);
eq("window.confirm?.(", n("window.confirm?.('x')"), 1);
eq("window['confirm']", n("window['confirm']('x')"), 1);
eq("window?.['alert']", n("window?.[\"alert\"]('x')"), 1);
eq("window.confirm.call", n("window.confirm.call(window, 'x')"), 1);
eq("globalThis.alert", n("globalThis.alert('x')"), 1);
eq("reference const c = window.confirm", n("const c = window.confirm;"), 1);
eq("reference .then(window.alert)", n("p.then(window.alert)"), 1);
eq("alert({ })", n("alert({ a: 1 })"), 1);
eq("prompt({ })", n("prompt({ a: 1 })"), 1);
eq("confirm(string)", n("confirm('x')"), 1);
eq("confirm({ }) via useConfirm ok", n("const confirm = useConfirm(); await confirm({ title: 'x' });"), 0);
eq("onConfirm / useConfirm / members", n("onConfirm(a); useConfirm(); props.confirm(x); x.alert(1)"), 0);
eq("comment", n("// window.confirm('x')\n/* alert('y') */"), 0);
eq("string", n("const s = 'window.confirm(1)'; const u = \"alert(2)\";"), 0);
eq("template text", n("const s = `call alert(1) now`;"), 0);
eq("line number", findDialogCalls("a\nb\nalert('x')")[0]?.line, 3);

// Queue logic of ConfirmProvider (pure, src/confirmQueue.ts).
const qcode = transformSync(readFileSync(new URL("../src/confirmQueue.ts", import.meta.url), "utf8"), { loader: "ts", format: "cjs" }).code;
const qm = { exports: {} };
new Function("module", "exports", qcode)(qm, qm.exports);
const { enqueue, answerEntry, cancelAll, shared } = qm.exports;
const log = [];
const mk = (id) => ({ id, resolve: (ok) => log.push(`${id}:${ok}`) });
let q = enqueue(enqueue(enqueue([], mk(1)), mk(2)), mk(3));
eq("queue order", q.map((e) => e.id).join(), "1,2,3");
q = answerEntry(q, 1, true);
eq("answer removes only that request", q.map((e) => e.id).join(), "2,3");
q = answerEntry(q, 1, false);
eq("repeated answer ignored", log.join(), "1:true");
q = answerEntry(q, 3, false);
eq("answer by id, not by position", q.map((e) => e.id).join(), "2");
q = cancelAll(enqueue(q, mk(4)));
eq("cancelAll resolves false and empties", `${q.length} ${log.join()}`, "0 1:true,3:false,2:false,4:false");

// Duplicate requests share one promise; a new one is allowed after settling.
{
  const pend = new Map();
  let made = 0, resolveFirst;
  const create = () => { made++; return new Promise((r) => { resolveFirst = r; }); };
  const a = shared(pend, "k", create), b = shared(pend, "k", create), c = shared(pend, "other", create);
  eq("duplicate shares promise", `${a === b} ${a === c} ${made}`, "true false 2");
}
{
  const pend = new Map();
  let r1;
  const p1 = shared(pend, "k", () => new Promise((r) => { r1 = r; }));
  r1(false); await p1; await new Promise((r) => setTimeout(r, 0));
  eq("key reusable after settle", pend.size, 0);
}

for (const file of walk(new URL("../src", import.meta.url).pathname)) {
  for (const { call, line } of findDialogCalls(readFileSync(file, "utf8"))) {
    failed++;
    console.error(`FAIL ${file.replace(/.*\/frontend\//, "")}:${line}: browser dialog ${call}() — use useConfirm() or Dialog`);
  }
}
if (failed) { console.error(`${failed} failure(s)`); process.exit(1); }
console.log("check-no-browser-dialogs: ok");
