// Open each page of the built site in Chrome and check it. usage: node scripts/pages.mjs
//        node scripts/pages.mjs --shots FOLDER [PATH ...], for pictures of the pages
//
// For each page, with the headers of the file _headers: no message of the browser, no load from another site, nothing
// wider than a small phone, no fault of axe in light and in dark, and a theme that stays. Then the question, with and without a script.
import { readFile, readdir, mkdir } from "node:fs/promises";
import { createServer } from "node:http";
import { availableParallelism } from "node:os";
import { extname, join, resolve } from "node:path";
import { chromium } from "playwright-core";

const root = resolve(import.meta.dirname, "../build");
const shots = process.argv[2] === "--shots" ? process.argv[3] : null;
const axe = await readFile(resolve(import.meta.dirname, "../node_modules/axe-core/axe.min.js"), "utf8");
const types = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".txt": "text/plain", ".xml": "application/xml" };
const PHONE = { width: 320, height: 640 };
const DESKTOP = { width: 1280, height: 900 };

// The rules of the file _headers: a path, then its lines with two spaces.
const rules = [];
for (const line of (await readFile(join(root, "_headers"), "utf8")).split("\n")) {
  if (line.startsWith("/")) rules.push([line.replace("*", ""), []]);
  else if (line.trim() && !line.trim().startsWith("! ")) rules.at(-1)[1].push(line.trim().split(/: (.*)/s).slice(0, 2));
}

const server = createServer(async (request, response) => {
  const path = decodeURIComponent(new URL(request.url, "http://x").pathname);
  for (const [start, headers] of rules) {
    if (path.startsWith(start)) for (const [name, value] of headers) response.setHeader(name, value);
  }
  const file = resolve(root, `.${path}${path.endsWith("/") ? "index.html" : ""}`);
  try {
    if (!file.startsWith(root)) throw new Error("outside");
    const data = await readFile(file);
    response.setHeader("Content-Type", types[extname(file)] ?? "application/octet-stream");
    response.end(data);
  } catch {
    response.statusCode = 404;
    response.end();
  }
});
await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
const origin = `http://127.0.0.1:${server.address().port}`;

const files = (await readdir(root, { recursive: true })).filter((f) => f.endsWith(".html")).sort();
const paths = files.map((f) => `/${f}`.replace(/index\.html$/, ""));
const browser = await chromium.launch({ channel: "chrome" });
const faults = [];

async function open(options, path) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  const say = (text) => faults.push(`${path}: ${text}`);
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && say(m.text()));
  page.on("pageerror", (e) => say(e.message));
  page.on("request", (r) => r.url().startsWith(origin) || say(`the page loads ${r.url()}`));
  await page.goto(origin + path);
  await page.evaluate(() => document.fonts.ready);
  return { context, page, say };
}

async function look(path) {
  const { context, page, say } = await open({ viewport: PHONE }, path);
  const wide = await page.evaluate(() => {
    const limit = document.documentElement.clientWidth;
    return [...document.querySelectorAll("body *")].filter((x) => x.getBoundingClientRect().right > limit + 1).map((x) => x.outerHTML.slice(0, 80));
  });
  if (wide.length) say(`wider than a phone: ${wide[0]}`);
  // axe runs through the debugger, so the page can keep its strict rules for scripts.
  await page.evaluate(axe);
  for (const [viewport, theme] of [[PHONE, "light"], [DESKTOP, "dark"]]) {
    await page.setViewportSize(viewport);
    const button = page.locator(".theme");
    if (theme === "dark") await button.click();
    if ((await page.locator("html").getAttribute("data-theme")) !== theme) say(`the theme is not ${theme}`);
    const radio = page.locator(".choice:not([data-right]) input").first();
    if (await radio.count()) await radio.check(); // so that axe sees a result too
    const { violations } = await page.evaluate(() => window.axe.run({ runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] }));
    for (const v of violations) say(`axe, ${theme}: ${v.help}: ${v.nodes[0].html.slice(0, 120)}`);
  }
  await page.reload();
  if ((await page.locator("html").getAttribute("data-theme")) !== "dark") say("the browser does not keep the dark theme");
  await context.close();
  return true;
}

async function answer(path, javaScriptEnabled) {
  const { context, page, say } = await open({ viewport: PHONE, javaScriptEnabled }, path);
  const form = page.locator(".question").first();
  if (!(await form.count())) {
    await context.close();
    return false;
  }
  const how = javaScriptEnabled ? "with the script" : "without a script";
  const good = async (what, check) => (await check) || say(`${how}: ${what}`);
  const right = form.locator(".choice[data-right]");
  const wrong = form.locator(".choice:not([data-right])").first();
  await good("no result is there before the choice", form.locator(".result:visible").count().then((n) => n === 0));
  await wrong.locator("label").click();
  await good("a wrong line shows its result", wrong.locator(".result").isVisible());
  await right.locator("label").click();
  await good("the right line shows its result", right.locator(".result").isVisible());
  await good("the wrong result goes away", wrong.locator(".result").isHidden());
  await form.locator("summary").click();
  await good("the answer opens", form.locator("details p").isVisible());
  if (javaScriptEnabled) {
    await good("a screen reader gets a message", form.locator(".live").textContent().then((t) => t.length > 3));
    if ((await page.locator(".question").count()) > 1) {
      await form.locator(".next").click();
      await good("the next question comes", page.locator(".question").nth(1).isVisible());
    }
  } else await good("no button without a use", form.locator(".next").isHidden());
  await context.close();
  return true;
}

async function shoot(path) {
  for (const [name, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", DESKTOP]]) {
    for (const theme of ["light", "dark"]) {
      const { context, page } = await open({ viewport }, path);
      if (theme === "dark") await page.locator(".theme").click();
      await page.screenshot({ path: join(shots, `${path.replaceAll("/", "_")}-${name}-${theme}.png`), fullPage: true });
      await context.close();
    }
  }
}

let work;
let asked = 0;
if (shots) {
  await mkdir(shots, { recursive: true });
  work = (process.argv.length > 4 ? process.argv.slice(4) : paths).map((p) => () => shoot(p));
} else {
  work = paths.flatMap((p) => [() => look(p), ...[true, false].map((js) => async () => { if (await answer(p, js)) asked += 1; })]);
}
const jobs = work[Symbol.iterator]();
await Promise.all(Array.from({ length: Math.max(4, availableParallelism()) }, async () => { for (const job of jobs) await job(); }));
await browser.close();
server.close();

if (!shots && !asked) faults.push("no page has a question");
if (faults.length) {
  console.log([...new Set(faults)].join("\n"));
  process.exit(1);
}
console.log(shots ? `pages: pictures of ${work.length} pages` : `pages: ${paths.length} pages are good, ${asked} trials of a question`);
