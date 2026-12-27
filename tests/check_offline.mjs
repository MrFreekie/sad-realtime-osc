// Proves the web app works with no network after one online visit, in real
// Chromium. It serves the site the way GitHub Pages does (under
// /sad-realtime-osc/), visits it once, then closes the browser and reopens
// the app from the same browser profile: first with a network that stalls
// partway through every file, then with the server stopped.
//
// The Pyodide CDN is answered from the npm "pyodide" package (same files),
// so the check needs no internet itself. Needs, in one npm prefix:
//   npm install --prefix <dir> pyodide@<version in engine.js> playwright
//   npx --prefix <dir> playwright install --only-shell chromium
//   node tests/check_offline.mjs <dir>

import { execFileSync } from "node:child_process";
import { createServer } from "node:http";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { PYODIDE_BASE, PYODIDE_VERSION } from "../web/js/engine.js";

const ROOT = fileURLToPath(new URL("../", import.meta.url));
const SITE = "/sad-realtime-osc/";
const LOAD_TIMEOUT_MS = 30000;
// One 4 s network timeout plus loading, with room for a slow CI machine.
// Waiting out the timeout at every loading step takes 16 s or more.
const STALLED_OPEN_MS = 10000;

const prefix = process.argv[2];
if (!prefix) {
  console.error("usage: node tests/check_offline.mjs <npm prefix holding pyodide and playwright>");
  process.exit(2);
}
const { chromium } = createRequire(join(resolve(prefix), "package.json"))("playwright");
const cdnDir = join(resolve(prefix), "node_modules", "pyodide");
const cdnVersion = JSON.parse(await readFile(join(cdnDir, "package.json"), "utf-8")).version;
if (cdnVersion !== PYODIDE_VERSION) {
  console.error(`pyodide ${cdnVersion} installed, but engine.js pins ${PYODIDE_VERSION}`);
  process.exit(1);
}

const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
  ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json",
  ".webmanifest": "application/manifest+json", ".wasm": "application/wasm",
};

// network: "up" answers; "stalled" sends the headers and the first bytes of
// each file, then nothing more (venue Wi-Fi that connects but doesn't work).
let network = "up";

async function startSite(root) {
  const server = createServer(async (req, res) => {
    let path = normalize(decodeURIComponent(new URL(req.url, "http://x").pathname));
    if (path.endsWith("/")) path += "index.html";
    const file = path.startsWith(SITE) ? path.slice(SITE.length) : "";
    try {
      const body = await readFile(join(root, file));
      res.writeHead(200, { "Content-Type": TYPES[extname(file)] ?? "application/octet-stream", "Cache-Control": "max-age=600", "Content-Length": body.length });
      if (network === "stalled") res.write(body.subarray(0, 50));
      else res.end(body);
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  return {
    url: `http://localhost:${server.address().port}${SITE}`,
    stop: () => new Promise((ok) => { server.close(ok); server.closeAllConnections(); }),
  };
}

async function openBrowser(profile) {
  const context = await chromium.launchPersistentContext(profile, { acceptDownloads: true });
  // Playwright routes the service worker's requests too, not just the page's.
  await context.route(`${PYODIDE_BASE}**`, async (route) => {
    if (network !== "up") return route.abort("internetdisconnected");
    const name = route.request().url().slice(PYODIDE_BASE.length);
    await route.fulfill({
      body: await readFile(join(cdnDir, name)),
      headers: { "Content-Type": TYPES[extname(name)] ?? "application/octet-stream", "Access-Control-Allow-Origin": "*" },
    });
  });
  return context;
}

async function waitReady(page) {
  await page.waitForFunction(() => ["ready", "error"].includes(document.getElementById("status")?.dataset.state),
    null, { timeout: LOAD_TIMEOUT_MS });
  const status = await page.locator("#status").textContent();
  if (!status.startsWith("Ready")) throw new Error(`app status: ${status}`);
}

let failed = 0;
async function check(name, fn) {
  const t0 = performance.now();
  try {
    await fn();
    console.log(`PASS ${name} (${((performance.now() - t0) / 1000).toFixed(1)} s)`);
  } catch (e) {
    failed++;
    console.log(`FAIL ${name}\n    ${String(e.message).split("\n")[0]}`);
  }
}

const temp = await mkdtemp(join(tmpdir(), "sadrt-offline-"));
const profile = join(temp, "profile");
execFileSync("bash", [join(ROOT, ".github", "stage-site.sh"), join(temp, "site")]);
const site = await startSite(join(temp, "site"));
let context = await openBrowser(profile);
try {
  await check("one online visit", async () => {
    const page = await context.newPage();
    await page.goto(site.url);
    await waitReady(page);
    // Both service workers (site root and web/) have finished installing.
    await page.waitForFunction(async () =>
      (await navigator.serviceWorker.getRegistrations()).filter((r) => r.active).length === 2,
      null, { timeout: LOAD_TIMEOUT_MS });
  });
  await context.close();

  network = "stalled";
  context = await openBrowser(profile);
  await check(`stalled Wi-Fi: the app page opens within ${STALLED_OPEN_MS / 1000} s`, async () => {
    const page = await context.newPage();
    const t0 = performance.now();
    await page.goto(`${site.url}web/`, { waitUntil: "commit" });
    await waitReady(page);
    const ms = performance.now() - t0;
    if (ms > STALLED_OPEN_MS) throw new Error(`took ${(ms / 1000).toFixed(1)} s`);
  });
  await context.close();

  await site.stop();
  network = "off";
  context = await openBrowser(profile);

  for (const [name, path] of [["the README link", ""], ["the app page", "web/"]]) {
    await check(`offline: ${name} opens the app`, async () => {
      const page = await context.newPage();
      await page.goto(site.url + path);
      await waitReady(page);
    });
  }
  await check("offline: self-test passes every parity case", async () => {
    const page = await context.newPage();
    await page.goto(`${site.url}web/selftest.html`);
    await page.waitForFunction(() => document.documentElement.dataset.selftest, null, { timeout: LOAD_TIMEOUT_MS });
    const summary = await page.locator("#summary").textContent();
    if (await page.evaluate(() => document.documentElement.dataset.selftest) !== "pass") throw new Error(summary);
  });
} finally {
  await context.close();
  await site.stop().catch(() => {});
  await rm(temp, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
