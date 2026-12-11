#!/usr/bin/env node
// Takes the README's screenshots from the example project's showcase (example/README.md): 1600×1000 at 2×, in the
// dashboard theme, on a copy of the example project's database (signing in and the audit activity write to it):
//
//   cp example/db.sqlite3 /tmp/shots.sqlite3 && cd example
//   DATABASE_PATH=/tmp/shots.sqlite3 .venv/bin/python manage.py shell < ../docs/screenshots/stage.py
//   DATABASE_PATH=/tmp/shots.sqlite3 .venv/bin/python manage.py runserver 8010
//   .venv/bin/python manage.py collectstatic --noinput          # what WhiteNoise serves with DEBUG off (error-page):
//   DEBUG=false DATABASE_PATH=/tmp/shots.sqlite3 .venv/bin/python manage.py runserver 8011
//
// then, from the repository's root:
//
//   node docs/screenshots/take.mjs                 every shot
//   node docs/screenshots/take.mjs theme-list      the shots named
//   node docs/screenshots/take.mjs --probe /portal/showcase/payment/ "document.title"   what a page evaluates to
//
// Signs in with the example project's ?dev-login=1 (DEBUG and this machine only). Dark shots get the page as dark
// without changing the demo account's saved theme. Drawers and dialogs are opened, never submitted; the two import
// shots send a file the page only checks (the gallery's sample import, and a YAML file the import refuses).
// Needs Node 22+ (its WebSocket) and Chrome (CHROME=/path/to/chrome to point at another one).

import { spawn } from "node:child_process";
import { once } from "node:events";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.env.SHOTS_BASE ?? "http://localhost:8010";
const ERRORS = process.env.SHOTS_ERRORS ?? "http://localhost:8011";
const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const OUT = dirname(fileURLToPath(import.meta.url));
const VIEWPORT = { width: 1600, height: 1000, deviceScaleFactor: 2, mobile: false };
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const SUCCESS_TOAST = '<div class="el-toast" data-ui-toast role="status"><svg class="el-ic" width="16" height="16" ' +
  'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.875" stroke-linecap="round" ' +
  'stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/></svg>' +
  '<span data-toast-text></span></div>';

async function launch() {
  const profile = mkdtempSync(join(tmpdir(), "shots-"));
  const chrome = spawn(CHROME, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--remote-debugging-port=0",
    `--user-data-dir=${profile}`, "--no-first-run", "--lang=en-US", "--accept-lang=en-US", "about:blank"],
    { stdio: "ignore", env: { ...process.env, LANG: "en_US.UTF-8", LC_ALL: "en_US.UTF-8" } }); // 0.00, not 0,00
  const portFile = join(profile, "DevToolsActivePort");
  for (let tries = 0; !existsSync(portFile) && tries < 100; tries++) await sleep(100);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = new Page(targets.find((target) => target.type === "page").webSocketDebuggerUrl);
  await page.open();
  const close = async () => {
    chrome.kill();
    await once(chrome, "exit");
    rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
  };
  return { page, close, profile };
}

class Page {
  constructor(url) { this.url = url; this.id = 0; this.waiting = new Map(); this.listeners = []; this.dark = false; }

  async open() {
    this.socket = new WebSocket(this.url);
    await new Promise((done) => this.socket.addEventListener("open", done));
    this.socket.addEventListener("message", ({ data }) => this.receive(JSON.parse(data)));
    await this.send("Page.enable");
    await this.send("Runtime.enable");
    await this.send("Emulation.setDeviceMetricsOverride", VIEWPORT);
    await this.send("Emulation.setLocaleOverride", { locale: "en-US" }); // number inputs: 0.00, not this machine's 0,00
    await this.send("Fetch.enable", { patterns: [{ resourceType: "Document", requestStage: "Response" }] });
    this.listeners.push(["Fetch.requestPaused", (event) => this.document(event)]);
    // A form left with a file chosen asks before the page goes (the leave guard): nothing here is worth keeping.
    this.listeners.push(["Page.javascriptDialogOpening", () => this.send("Page.handleJavaScriptDialog", { accept: true })]);
    await this.goto("/portal/?dev-login=1");
  }

  receive(message) {
    if (message.id && this.waiting.has(message.id)) {
      const { done, fail } = this.waiting.get(message.id);
      this.waiting.delete(message.id);
      message.error ? fail(new Error(message.error.message)) : done(message.result);
    } else if (message.method) {
      for (const [method, listener] of this.listeners) if (method === message.method) listener(message.params);
    }
  }

  send(method, params = {}) {
    const id = ++this.id;
    this.socket.send(JSON.stringify({ id, method, params }));
    return new Promise((done, fail) => this.waiting.set(id, { done, fail }));
  }

  // Every page as the server sends it, or as dark: the demo account's saved theme stays as it is.
  async document({ requestId, responseStatusCode, responseHeaders }) {
    if (!this.dark || responseStatusCode >= 300) return this.send("Fetch.continueResponse", { requestId });
    const { body, base64Encoded } = await this.send("Fetch.getResponseBody", { requestId });
    const html = (base64Encoded ? Buffer.from(body, "base64").toString("utf8") : body)
      .replace('data-ui-theme="light"', 'data-ui-theme="dark"').replace(/(<html[^>]*class=")light/, "$1dark");
    await this.send("Fetch.fulfillRequest", { requestId, responseCode: responseStatusCode, responseHeaders,
      body: Buffer.from(html).toString("base64") });
  }

  async goto(path) {
    const loaded = new Promise((done) => this.listeners.push(["Page.loadEventFired", done]));
    await this.send("Page.navigate", { url: new URL(path, BASE).href });
    await loaded;
    this.listeners = this.listeners.filter(([method]) => method !== "Page.loadEventFired");
    await this.until("document.documentElement.classList.contains('ui-ready')").catch(() => {}); // error pages: no Alpine
    await sleep(800); // the page's fade, charts drawing, fonts
  }

  // Runs one of this script's own expressions in the headless page (CDP Runtime.evaluate), never outside input.
  async evaluate(expression) {
    const { result, exceptionDetails } = await this.send("Runtime.evaluate",
      { expression, awaitPromise: true, returnByValue: true, userGesture: true });
    if (exceptionDetails) throw new Error(`${expression}: ${exceptionDetails.exception?.description ?? exceptionDetails.text}`);
    return result.value;
  }

  async until(expression, timeout = 8000) {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(100)) {
      if (await this.evaluate(`!!(${expression})`)) return;
    }
    throw new Error(`Timed out waiting for ${expression}`);
  }

  async click(selector, settle = 700) {
    await this.until(`document.querySelector(${JSON.stringify(selector)})`);
    await this.evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
    await sleep(settle);
  }

  async clickText(selector, text, settle = 1200) {
    const found = `[...document.querySelectorAll(${JSON.stringify(selector)})].find((e) => e.textContent.includes(${JSON.stringify(text)}))`;
    await this.until(found);
    await this.evaluate(`${found}.click()`);
    await sleep(settle);
  }

  async upload(selector, file) {
    const { root } = await this.send("DOM.getDocument", { depth: -1 });
    const { nodeId } = await this.send("DOM.querySelector", { nodeId: root.nodeId, selector });
    await this.send("DOM.setFileInputFiles", { files: [file], nodeId });
    await this.evaluate(`document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new Event("change", { bubbles: true }))`);
    await sleep(500);
  }

  async type(text, settle = 700) {
    await this.send("Input.insertText", { text });
    await sleep(settle);
  }

  async key(key, code, modifiers = 0) {
    for (const type of ["keyDown", "keyUp"]) await this.send("Input.dispatchKeyEvent", { type, key, code, modifiers });
    await sleep(500);
  }

  async scrollTo(selector) {
    await this.evaluate(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({ block: "start" }); scrollBy(0, -88)`);
    await sleep(500);
  }

  // A success toast as the page shows one after a save (ui/components/toast.html, rendered with text=), without saving.
  async toast(text) {
    await this.evaluate(`(() => {
      document.getElementById("ui-toasts").insertAdjacentHTML("beforeend", ${JSON.stringify(SUCCESS_TOAST)});
      document.querySelector("#ui-toasts [data-toast-text]").textContent = ${JSON.stringify(text)};
    })()`);
    await sleep(500);
  }

  async shoot(name) {
    // Chrome draws a number input in the machine's region format (107,51) whatever its language: as text it shows the
    // value as the page has it (107.51), as an English-language browser does.
    await this.evaluate(`document.querySelectorAll('input[type="number"]').forEach((input) => { input.type = "text"; })`);
    const { data } = await this.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `${name}.png`), Buffer.from(data, "base64"));
    console.log(`${name}.png`);
  }
}

// name: what to do before the shot (the page is fresh and light; set page.dark first for a dark shot).
const PAYMENTS = "/portal/showcase/payment/";
const INVOICES = "/portal/showcase/invoice/";
const GALLERY = "/portal/ui/gallery/";
const AUDIT = "/portal/admin_portal/auditevent/";

async function open(page, path, selector, settle = 1200) {
  await page.goto(path);
  await page.click(selector, settle);
}

async function firstPayment(page) {
  await page.goto(PAYMENTS);
  await page.goto(await page.evaluate("document.querySelector('#main-content tbody a[href$=\"/change/\"]').getAttribute('href')"));
}

async function firstCustomer(page) {
  await firstPayment(page);
  await page.goto(await page.evaluate(`document.querySelector('#main-content a[href*="/customer/"][href$="/change/"]').getAttribute("href")`));
}

async function onCustomer(page, selector) {
  await firstCustomer(page);
  await page.click(selector, 1200);
}

// A file for the import shots, in the browser's profile folder (removed with it).
function sampleFile(name, text) {
  const file = join(PROFILE, name);
  writeFileSync(file, text);
  return file;
}

// The audit shots first: every run signs in, and the import shots record what they tried.
const SHOTS = {
  "audit-trail": (page) => page.goto(AUDIT),
  "settings-audit": (page) => page.goto(`${AUDIT}?kind=changes`),
  "theme-list": (page) => page.goto(PAYMENTS),
  "theme-list-dark": (page) => page.goto(PAYMENTS),
  "theme-record": firstPayment,
  "theme-add-drawer": (page) => open(page, PAYMENTS, "a[data-ui-primary]"),
  "theme-edit-drawer": (page) => onCustomer(page, 'a[href$="?_edit=1"]'),
  "theme-section-dialog": (page) => onCustomer(page, 'a[href$="?_fieldset=billing-information"]'),
  "theme-columns": (page) => open(page, PAYMENTS, ".el-tset-btn", 700),
  "theme-account-menu": (page) => open(page, PAYMENTS, ".el-acct-btn", 700),
  "search-palette": async (page) => {
    await open(page, PAYMENTS, ".el-search", 700);
    await page.type("inv", 1200);
  },
  "theme-export-dialog": (page) => open(page, INVOICES, "a[data-ui-export]"),
  "theme-import-dialog": (page) => open(page, INVOICES, 'a[data-tip="Import"]'),
  "theme-import-preview": async (page) => {
    await open(page, `${GALLERY}#g-exchange`, 'a[href$="?part=import"]');
    await page.upload('input[type="file"]', sampleFile("invoices.csv", "number,customer,status,total\n,C-10992,draft,75.00\n"));
    await page.clickText("button", "Check the rows", 1800);
  },
  "theme-import-refused-dark": async (page) => {
    await open(page, INVOICES, 'a[data-tip="Import"]');
    await page.upload('input[type="file"]', sampleFile("invoices.yaml", "- &row {customer: 1, status: draft}\n- *row\n"));
    await page.clickText("button", "Check the rows", 1800);
  },
  "theme-gallery": (page) => page.goto(GALLERY),
  "theme-structured-input": async (page) => {
    await page.goto(GALLERY);
    await page.scrollTo("#g-structured");
    await page.evaluate(`document.querySelector("#g-structured").parentElement.querySelector(".el-ecard-edit").click()`);
    await sleep(700);
  },
  "theme-diff": async (page) => {
    await page.goto(GALLERY);
    await page.scrollTo("#g-diff");
  },
  "theme-diff-dark": (page) => SHOTS["theme-diff"](page),
  "admin-home-dark": (page) => page.goto("/portal/showcase/"),
  "settings-page": (page) => page.goto("/portal/settings/"),
  "settings-saved": async (page) => {
    await page.goto("/portal/settings/general/");
    await page.toast("Saved");
  },
  "settings-groups-dark": (page) => page.goto("/portal/settings/mail/"),
  "secret-and-markdown-widgets": (page) => page.goto("/portal/settings/paymentsettings/"),
  "error-page": (page) => page.goto(`${ERRORS}/portal/this-page-does-not-exist/`),
};

let PROFILE;

async function main() {
  const args = process.argv.slice(2);
  const { page, close, profile } = await launch();
  PROFILE = profile;
  try {
    if (args[0] === "--probe") {
      await page.goto(args[1]);
      console.log(JSON.stringify(await page.evaluate(args[2]), null, 2));
      return;
    }
    for (const name of args.length ? args : Object.keys(SHOTS)) {
      if (!SHOTS[name]) throw new Error(`No shot called ${name}: ${Object.keys(SHOTS).join(", ")}`);
      page.dark = name.includes("dark");
      // Pages that follow the system's mode (the error pages) as the shot wants, whatever this machine is set to.
      await page.send("Emulation.setEmulatedMedia",
        { features: [{ name: "prefers-color-scheme", value: page.dark ? "dark" : "light" }] });
      await SHOTS[name](page);
      await page.shoot(name);
    }
  } finally {
    await close();
  }
}

await main();
