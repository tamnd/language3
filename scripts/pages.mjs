// Open each page of the built site in Chrome and check it. usage: node scripts/pages.mjs
//        node scripts/pages.mjs --shots FOLDER [PATH ...], for pictures of the pages
//
// For each page, with the headers of the file _headers: no message of the browser, no load from another site, nothing
// wider than a small phone, no fault of axe in light and in dark, and a theme that stays. Then the way of the units: a
// unit that waits has no link, the page of a book shows which units this browser has done, and the page of a language
// counts them. A reader comes from the first page to each lesson by links. A lesson of the player has its own checks in
// language3-app, so here the first and the last one of each book only open, with no message of the browser.
import { readFile, readdir, mkdir } from "node:fs/promises";
import { createServer } from "node:http";
import { availableParallelism } from "node:os";
import { extname, join, resolve } from "node:path";
import { chromium } from "playwright-core";

const root = resolve(import.meta.dirname, "../build");
const shots = process.argv[2] === "--shots" ? process.argv[3] : null;
const axe = await readFile(resolve(import.meta.dirname, "../node_modules/axe-core/axe.min.js"), "utf8");
const types = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".txt": "text/plain", ".xml": "application/xml", ".json": "application/json", ".webp": "image/webp", ".mp3": "audio/mpeg", ".m4a": "audio/mp4" };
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
const lesson = (path) => /^\/learn\/\w+\/[a-cf][1-4](-\d)?\/\d+\/$/.test(path);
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
  // The site wants 4.5 to 1 for large words too.
  await page.evaluate(() => window.axe.configure({ checks: [{ id: "color-contrast", options: { contrastRatio: { large: { expected: 4.5 } } } }] }));
  for (const [viewport, theme] of [[PHONE, "light"], [DESKTOP, "dark"]]) {
    await page.setViewportSize(viewport);
    const button = page.locator(".theme");
    if (theme === "dark") await button.click();
    if ((await page.locator("html").getAttribute("data-theme")) !== theme) say(`the theme is not ${theme}`);
    const { violations } = await page.evaluate(() => window.axe.run({ runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] }));
    for (const v of violations) say(`axe, ${theme}: ${v.help}: ${v.nodes[0].html.slice(0, 120)}`);
  }
  await page.reload();
  if ((await page.locator("html").getAttribute("data-theme")) !== "dark") say("the browser does not keep the dark theme");
  await context.close();
  return true;
}

// The units on the page of a book and on the page of a language: with no unit done, with the first one done, and with the
// last unit of the first book done.
async function follow(path) {
  const { context, page, say } = await open({ viewport: PHONE }, path);
  if (await page.locator(".path .later a").count()) say("a unit that waits has a link");
  const button = page.locator("[data-continue]");
  const keys = await page.evaluate(() => [...document.querySelectorAll("[data-unit], [data-units]")].flatMap((x) =>
    x.dataset.unit ?? x.dataset.units.split(" ").map((n) => `${x.dataset.way}/${n}`)));
  const marks = page.locator(".done-word:visible, .count b:visible");
  const goes = async (key) => new URL(await button.evaluate((b) => b.href)).pathname === `/learn/${key}/`;
  const reach = async (key) => {
    await page.evaluate((unit) => localStorage.setItem("lessons", JSON.stringify({ [unit]: 1 })), key);
    await page.reload();
    if ((await marks.count()) !== 1) say(`the page does not show that the unit ${key} is done`);
  };
  if (keys.length) {
    if (!(await goes(keys[0]))) say("the button does not start the first unit");
    if (await marks.count()) say("a unit is done before the reader did it");
    await reach(keys[0]);
    if (keys.length > 1 && !(await goes(keys[1]))) say("the button does not go on with the next unit");
    await reach(keys.at(-1));
    if (keys.length > 1 && !(await goes(keys[0]))) say("the button does not go back to the first unit that is not done");
    if ((await page.goto(await button.evaluate((b) => b.href))).status() !== 200) say("the first unit does not open");
  }
  await context.close();
  return keys.length && (await readFile(join(root, path, "index.html"), "utf8")).split("data-unit=").length - 1;
}

// The units that a reader can find: the links in the menu and in the text of each page of the site.
async function reachable() {
  const linked = new Set();
  for (const path of paths.filter((p) => !lesson(p))) {
    const text = await readFile(join(root, path.endsWith("/") ? `${path}index.html` : path), "utf8");
    // The menu of the site counts, and the links to the same page in another language do not.
    const body = text.slice(text.indexOf('<nav class="pages"'), text.indexOf('<nav class="speak"')) + text.slice(text.indexOf("<main"), text.indexOf("</main>"));
    for (const [, to] of body.matchAll(/href="([^"?#]*)/g)) linked.add(to);
  }
  for (const path of paths) if (path.includes("/learn/") && !linked.has(path)) faults.push(`${path}: no page has a link to this page`);
}

async function visit(path) {
  const { context } = await open({ viewport: PHONE }, path);
  await context.close();
}

async function shoot(path) {
  for (const [name, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", DESKTOP]]) {
    for (const theme of ["light", "dark"]) {
      const { context, page } = await open({ viewport }, path);
      if (theme === "dark") await page.locator(".theme").click();
      await page.evaluate(() => Promise.all([...document.images].map((x) => { x.loading = "eager"; return x.decode(); })));
      await page.screenshot({ path: join(shots, `${path.replaceAll("/", "_")}-${name}-${theme}.png`), fullPage: true });
      await context.close();
    }
  }
}

let work;
let units = 0;
let opened = 0;
if (shots) {
  await mkdir(shots, { recursive: true });
  work = (process.argv.length > 4 ? process.argv.slice(4) : paths.filter((p) => !lesson(p))).map((p) => () => shoot(p));
} else {
  await reachable();
  // All lessons have the same code and links.py looks for their files, so the first and the last unit of each book are enough.
  const ends = new Set(Object.values(Object.groupBy(paths.filter(lesson), (p) => p.replace(/\d+\/$/, ""))).flatMap((all) => {
    const inOrder = all.toSorted((a, b) => a.localeCompare(b, "en", { numeric: true }));
    return [inOrder[0], inOrder.at(-1)];
  }));
  opened = ends.size;
  work = paths.flatMap((p) => lesson(p) ? (ends.has(p) ? [() => visit(p)] : []) : [() => look(p), async () => { const links = await follow(p); units += links; }]);
}
const jobs = work[Symbol.iterator]();
await Promise.all(Array.from({ length: Math.min(4, availableParallelism()) }, async () => { for (const job of jobs) await job(); }));
await browser.close();
server.close();

if (faults.length) {
  console.log([...new Set(faults)].join("\n"));
  process.exit(1);
}
console.log(shots ? `pages: pictures of ${work.length} pages` : `pages: ${paths.filter((p) => !lesson(p)).length} pages are good, with ${units} links to units, and ${opened} of ${paths.filter(lesson).length} lessons opened`);
