#!/usr/bin/env python3
"""Build the site into the folder `build`. usage: python3 site/build.py [--courses FOLDER] [--out FOLDER]

The script takes the course data and the program lhb in the versions of pins.toml. It starts itself again with uv, so
that Python 3.14 and lhb are there. With --courses it reads a folder on this computer, for a trial.
"""

import argparse
import hashlib
import html
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ADDRESS = "https://language3.tamnd.com"
GITHUB = "https://github.com/tamnd/"
OPEN = ("read", "heard", "tried")
WARN_FILES = 15_000
LICENCES = {"CC-BY-SA-4.0": "CC BY-SA 4.0"}
# The word data that must be credited with a name and a licence. The key is the start of `evidence`.
SOURCES = {"Eldamo": ("https://pfstrack.github.io/eldamo/", "Paul Strack, CC BY 4.0")}


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--courses", type=pathlib.Path)
    args.add_argument("--out", type=pathlib.Path, default=ROOT / "build")
    args = args.parse_args()
    pins = tomllib.loads((ROOT / "pins.toml").read_text(encoding="utf-8"))
    if os.environ.get("LANGUAGE3_SITE") != "1":
        lhb = f"lhb @ {pins['lhb']['wheel']}#sha256={pins['lhb']['sha256']}"
        command = ["uv", "run", "-q", "--no-project", "--python", "3.14", "--with", lhb, "python", *sys.argv]
        os.execvpe("uv", command, {**os.environ, "LANGUAGE3_SITE": "1"})
    folder = args.courses or fetch(**pins["courses"])
    site = Site(folder, pins, args.out.resolve())
    site.write()
    print(f"site: {len(site.pages)} pages, {site.count} files in {site.out}")
    if site.count > WARN_FILES:
        print(f"site: warning: the free plan holds 20,000 files, and there are {site.count} now", file=sys.stderr)


def fetch(repository, commit):
    """The files of one commit. Git compares the content with the commit."""
    folder = ROOT / ".cache" / f"courses-{commit}"
    if not (folder / "languages").is_dir():
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)

        def git(*a):
            subprocess.run(["git", "-C", folder, *a], check=True, stdin=subprocess.DEVNULL)

        git("init", "-q")
        git("fetch", "-q", "--depth", "1", repository, commit)
        git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
    return folder


# Small parts of HTML

def e(text):
    return html.escape(str(text), quote=True)


def code(text):
    """A shared text. The words between two backticks are examples."""
    return re.sub(r"`([^`]+)`", r"<b>\1</b>", e(text))


def number(text):
    """A number from 0 to 2^32 that is always the same for a text. It mixes the choices of a question."""
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


class Site:
    def __init__(self, folder, pins, out):
        from lhb.data import Courses
        from lhb.join import join

        self.pins, self.out, self.pages, self.count = pins, out, {}, 0
        courses = Courses(folder)
        texts = [tomllib.loads(p.read_text(encoding="utf-8")) for p in (SITE / "text").glob("*.toml")]
        self.texts = sorted(texts, key=lambda t: t["order"])
        for t in self.texts:
            missing = self.texts[0].keys() ^ t.keys()
            if missing:
                raise SystemExit(f"site/text/{t['code']}.toml: these lines are only in one of two files: {missing}")
        self.languages = {}
        for name, part in courses.languages.items():
            self.languages[name] = {
                "info": part["files"]["language"].data,
                "plan": part["files"]["plan"].data["units"],
                "units": {u: f.data for u, f in part["units"].items()},
            }
        self.sources = courses.sources()
        self.courses = {(t, t2["code"]): join(courses, f"{t}-from-{t2['code']}")
                        for t in self.languages for t2 in self.texts if t != t2["code"] and t2["code"] in self.sources}
        self.names = {t["code"]: courses.languages[t["code"]]["texts"]["course"].data["names"] for t in self.texts}

    # Facts about a language

    def name(self, t, target, sentence=False):
        name = self.names[t["code"]].get(target) or self.languages[target]["info"]["name"]["own"]
        return name[0].lower() + name[1:] if sentence and t["lower_names"] else name

    def fill(self, t, key, target, **more):
        name = self.name(t, target, sentence=True)
        return t[key].format(name=name, Name=name[0].upper() + name[1:], **more)

    def lang(self, target):
        """The value of `lang` for a text in this language. Two scripts of one language need two different fonts."""
        info = self.languages[target]["info"]
        return f"{info['code']}-{info['script']}" if info["script"] in ("Hans", "Hant") else info["code"]

    def span(self, target, text, tag="span", more=""):
        info = self.languages[target]["info"]
        direction = ' dir="rtl"' if info["direction"] == "rtl" else ""
        return f'<{tag} lang="{self.lang(target)}"{direction}{more}>{text}</{tag}>'

    def licence(self, target):
        """The name of the licence that a course has for itself, and the address of its text. The file there can have limits."""
        name = self.languages[target]["info"].get("licence")
        return name and (LICENCES[name], f"{GITHUB}language3-courses/blob/{self.pins['courses']['commit']}/languages/{target}/LICENSE")

    def open_units(self, target):
        return [u for u in self.languages[target]["units"].values() if u["state"] in OPEN]

    # One question from the data. It works with no script: a radio button shows the text behind it.

    def exercises(self, t, target):
        course = self.courses.get((target, t["code"]))
        out = []
        for unit in course["units"] if course else ():
            by_id = {s["id"]: s for s in unit["sentences"]}
            known = [s for s in by_id.values() if s["meaning"] and 2 <= len(s["words"]) <= 9]
            for q in unit["questions"]:
                right = by_id.get(q["of"])
                if right not in known:
                    continue
                mine = set(right["words"])
                others = [s for s in known if s is not right and s["meaning"] != right["meaning"]]
                others.sort(key=lambda s: (-len(mine & set(s["words"])) / len(mine | set(s["words"])), number(s["id"])))
                lines = sorted([right, *others[:2]], key=lambda s: number(q["id"] + s["id"]))
                if len(lines) == 3:
                    out.append((course, right, lines))
        return out[:3]

    def reading(self, course):
        """The reading that the first units show over the text."""
        rules = course["rules"].get("readings", {})
        return next((r for r, d in rules.items() if d.get("show_until")), next(iter(rules), None))

    def sentence(self, course, s):
        """The text with its reading over each word."""
        reading, at, out = self.reading(course), 0, []
        above = s.get("readings", {}).get(reading, [""] * len(s["words"]))
        for word, sound in zip(s["words"], above, strict=True):
            start = s["text"].lower().index(word.lower(), at)
            shown = s["text"][start:start + len(word)]
            out.append(e(s["text"][at:start]))
            out.append(f"<ruby>{e(shown)}<rt>{e(sound)}</rt></ruby>" if sound and sound != word else e(shown))
            at = start + len(word)
        return "".join([*out, e(s["text"][at:])])

    def gloss(self, target, s):
        rows = "".join(f"<span>{self.span(target, e(w), 'b')}<small>{e(g or w)}</small></span>"
                       for w, g in zip(s["words"], s["gloss"], strict=True))
        return f'<span class="gloss">{rows}</span>'

    def exercise(self, t, target):
        found = self.exercises(t, target)
        if not found:
            return ""
        expert = self.languages[target]["info"].get("read_by") == "expert"
        parts = []
        for i, (course, right, lines) in enumerate(found):
            menu = dict(zip(right["words"], right["gloss"], strict=True))
            menu = "".join(f"<div><dt>{self.span(target, e(w))}</dt><dd>{e(g)}</dd></div>" for w, g in menu.items() if g)
            choices = []
            for j, s in enumerate(lines):
                here = f"q{i}-{j}"
                result = (f"<b>{e(t['try_right'])}</b> {self.gloss(target, s)}" if s is right else
                          f"<b>{e(t['try_wrong'])}</b> {e(s['meaning'])}")
                choices.append(
                    f'<div class="choice"{" data-right" if s is right else ""}><input type="radio" name="q{i}" id="{here}">'
                    f'<label for="{here}">{self.span(target, self.sentence(course, s))}</label>'
                    f'<p class="result">{result}</p></div>')
            parts.append(f"""\
<div class="question"{' hidden' if i else ''}>
<fieldset>
<legend><span class="ask">{e(t['try_ask'])}</span> <q>{e(right['meaning'])}</q></legend>
{"".join(choices)}
</fieldset>
<div class="menu"><p>{e(t['try_words'])}</p><dl>{menu}</dl></div>
<details><summary>{e(t['try_answer'])}</summary><p>{self.span(target, self.sentence(course, right))}</p></details>
<p class="live" role="status"></p>
<button type="button" class="next" hidden>{e(t['try_next'])}</button>
</div>""")
        note = t["try_note_expert"] if expert else t["try_note"]
        return f"""\
<section class="try" aria-labelledby="try">
<h2 id="try">{e(self.fill(t, 'try_title', target))}</h2>
<div>{"".join(parts)}</div>
{'' if self.open_units(target) else f'<p class="note">{e(note)}</p>'}
</section>"""

    # The pages

    def home(self, t):
        code_, rows = t["code"], []
        order = [*t["first"], *(x for x in self.languages if x not in t["first"] and x != code_), code_]  # the own is last
        for target in (x for x in order if x in self.languages):
            d = self.languages[target]
            opened = len(self.open_units(target))
            state = (f"{opened} {t['course_open']}" if opened else t["sample_ready"] if d["units"] else t["sample_none"])
            rows.append(
                f'<li><a href="{t["prefix"]}/learn/{target}/">{self.span(target, e(d["info"]["name"]["own"]), "strong")} '
                f'<span><b>{e(self.name(t, target))}</b> {e(state)}</span></a></li>')
        names = [self.name(t, x, sentence=True) for x in order if x in self.languages and x != code_]
        names = t["list"][1].join([t["list"][0].join(names[:-1]), names[-1]])
        first = next((x for x in order if x != code_ and self.exercises(t, x)), None)
        how = "".join(f"<li><h3>{e(a)}</h3><p>{e(b)}</p></li>" for a, b in t["how"])
        any_open = any(self.open_units(x) for x in self.languages)
        about = t["home_about"].format(names=names)
        self.page(t, "/", f"{t['title']}: {t['tagline']}", about, f"""\
<h1>{e(t['tagline'])}</h1>
<p class="lead">{e(about)}</p>
<section id="languages" aria-labelledby="pick">
<h2 id="pick">{e(t['pick_title'])}</h2>
{'' if any_open else f"<p>{e(t['pick_none'])}</p>"}
<ul class="names">{"".join(rows)}</ul>
</section>
{self.exercise(t, first) if first else ""}
<section aria-labelledby="how"><h2 id="how">{e(t['how_title'])}</h2><ol class="how">{how}</ol></section>
{self.help(t)}""", "home")

    def help(self, t):
        return f"""\
<section id="help" class="help" aria-labelledby="help-title">
<h2 id="help-title">{e(t['help_title'])}</h2>
<p>{e(t['help_text'])}</p>
<p><a href="{GITHUB}language3-courses/labels/no-code">{e(t['help_link'])}</a></p>
<p><small>{code(t['help_no_code'])}</small></p>
</section>"""

    def state(self, t, target):
        d = self.languages[target]
        expert = "_expert" if d["info"].get("read_by") == "expert" else ""
        opened, waiting = len(self.open_units(target)), len(d["units"]) - len(self.open_units(target))
        lines = [self.fill(t, "state_open", target, open=opened) if opened else t["state_closed"],
                 self.fill(t, "state_planned", target, planned=len(d["plan"]))]
        if waiting:
            lines.append(self.fill(t, "state_written" + expert, target, written=waiting))
        elif not opened:
            lines.append(t["state_none"])
        if not any(u["state"] in ("heard", "tried") for u in d["units"].values()):
            lines.append(t["state_heard"])
        first, *rest = lines
        return f"<p><b>{e(first)}</b></p><p>{e(t['space'].join(rest))}</p>"

    def language(self, t, target):
        d, course = self.languages[target], self.courses.get((target, t["code"]))
        own, name = d["info"]["name"]["own"], self.name(t, target)
        parts = [f"""\
<section class="state" aria-labelledby="state"><h2 id="state">{e(t['state_title'])}</h2>{self.state(t, target)}
<p><b>{e(t['readers_wanted'])}</b>{t['space']}{e(self.fill(t, 'readers_text', target))}{t['space']}<a href="{GITHUB}language3-courses/labels/lang%2F{target}">{e(t['help_link'])}</a></p>
</section>"""]
        if course:
            if course["about"]:
                parts.insert(0, f'<section aria-labelledby="about"><h2 id="about">{e(t["about_title"])}</h2><p>{e(course["about"])}</p></section>')
            parts.append(self.exercise(t, target))
            unread = "" if course["state"] in OPEN else f'<p class="note">{e(t["notes_unread"])}</p>'
            points = [p for p in course["grammar"] if p["title"] and p["text"] and p.get("yours")]
            if points:
                rows = "".join(
                    f"<li><h3>{code(p['title'])}</h3><div><p><i>{e(self.fill(t, 'different_new', target))}</i>{code(p['text'])}</p>"
                    f"<p><i>{e(t['different_yours'])}</i>{code(p['yours'])}</p></div></li>" for p in points)
                parts.append(f'<section aria-labelledby="different"><h2 id="different">{e(t["different_title"])}</h2>{unread}'
                             f'<ol class="points">{rows}</ol></section>')
            sounds = sorted((x for x in course["sounds"] if x["text"]), key=lambda x: not x["hard"])
            if sounds:
                rows = "".join(
                    f"<li><p>{code(x['text'])}{' <mark>' + e(t['sounds_hard']) + '</mark>' if x['hard'] else ''}</p><ul>"
                    + "".join("<li>" + " ".join(self.span(target, e(w), "b") for w in group) + "</li>" for group in x["examples"])
                    + "</ul></li>" for x in sounds)
                parts.append(f'<section aria-labelledby="sounds"><h2 id="sounds">{e(t["sounds_title"])}</h2>'
                             f'<p>{e(t["sounds_text"])}</p>{unread}<ul class="sounds">{rows}</ul></section>')
        else:
            links = "".join(f'<li><a lang="{o["lang"]}" hreflang="{o["lang"]}" href="{o["prefix"]}/learn/{target}/">{e(o["own"])}</a></li>'
                            for o in self.texts if (target, o["code"]) in self.courses)
            parts.append(f'<section aria-labelledby="same"><h2 id="same">{e(t["same_title"])}</h2>'
                         f'<p>{e(self.fill(t, "same_text", target))}</p><ul class="row">{links}</ul></section>')
        title = self.fill(t, "page_title", target) if course else name
        title = title[0].upper() + title[1:]
        about = f"{title}. {t['state_open'].format(open=len(self.open_units(target))) if self.open_units(target) else t['state_closed']}"
        under = "" if own == name and course is None else f'<p>{e(title if course else name)}</p>'
        self.page(t, f"/learn/{target}/", f"{title} | {t['title']}", about, f"""\
<header class="big"><h1>{self.span(target, e(own))}</h1>{under}</header>
{"".join(parts)}""", "language", self.licence(target) and self.fill(t, "footer_licence_own", target, licence=self.licence(target)[0]))

    def handbook(self, t):
        self.page(t, "/handbook/", f"{t['handbook_title']} | {t['title']}", t["handbook_text"], f"""\
<h1>{e(t['handbook_title'])}</h1>
<p class="lead">{e(t['handbook_text'])}</p>
<p class="state">{e(t['handbook_state'])}</p>
<p><a href="{GITHUB}language3-handbook/releases/latest">{e(t['handbook_get'])}</a></p>
<p>{e(t['handbook_where'])}{t['space']}<a href="{GITHUB}language3-handbook">{e(t['handbook_more'])}</a></p>""")

    def credits(self, t):
        readers, books = {}, {}
        for target, d in self.languages.items():
            for u in d["units"].values():
                for r in u.get("readers", ()):
                    readers.setdefault(r, []).append(target)
                for w in u["words"]:
                    if w.get("evidence"):
                        books.setdefault(target, {}).setdefault(w["evidence"].split(",")[0], set()).add(w["id"])
        people = (f"<p>{e(t['credits_readers'])}</p><ul>" + "".join(
            f"<li>{e(r)}: {e(', '.join(self.name(t, x) for x in dict.fromkeys(where)))}</li>" for r, where in readers.items())
            + "</ul>") if readers else f"<p>{e(t['credits_nobody'])}</p>"
        def book(b):
            return f'<a href="{SOURCES[b][0]}">{e(b)}</a> ({e(SOURCES[b][1])})' if b in SOURCES else e(b)

        sources = "".join(f"<li>{e(self.name(t, x))}: {book(b)}, {len(ids)} {e(t['credits_words'])}</li>"
                          for x, d in books.items() for b, ids in sorted(d.items()))
        sources = f"<ul>{sources}</ul>" if sources else f"<p>{e(t['credits_no_sources'])}</p>"
        own = "".join(f'<li>{e(self.name(t, x))}: <a href="{self.licence(x)[1]}">{e(self.licence(x)[0])}</a></li>'
                      for x in self.languages if self.licence(x))
        own = f"<p>{e(t['credits_licence_own'])}</p><ul>{own}</ul>" if own else ""
        commit = self.pins["courses"]["commit"]
        version = self.pins["lhb"]["wheel"].split("/")[-2]
        self.page(t, "/credits/", f"{t['credits_title']} | {t['title']}", t["credits_fonts"], f"""\
<h1>{e(t['credits_title'])}</h1>
<h2>{e(t['credits_people'])}</h2>{people}
<h2>{e(t['credits_sources'])}</h2><p>{e(t['credits_sources_text'])}</p>{sources}
<h2>{e(t['credits_made'])}</h2>
<ul>
<li>{e(t['credits_courses'])} <a href="{GITHUB}language3-courses/tree/{commit}"><code>{commit[:12]}</code></a></li>
<li>{e(t['credits_lhb'])} <a href="{GITHUB}language3-agent/releases/tag/{version}"><code>{version}</code></a></li>
</ul>
<p>{e(t['credits_fonts'])} <a href="{self.assets['commissioner-OFL.txt']}">{e(t['credits_fonts_licence'])}</a></p>
<h2>{e(t['credits_licence'])}</h2><p>{e(t['credits_licence_text'])}</p>{own}""")

    def missing(self, t):
        self.page(t, "/404.html", f"{t['missing_title']} | {t['title']}", t["missing_text"], f"""\
<h1>{e(t['missing_title'])}</h1>
<p class="lead">{e(t['missing_text'])}</p>
<p><a href="{t['prefix']}/">{e(t['missing_link'])}</a></p>""")

    def page(self, t, path, title, about, body, kind="text", licence=None):
        """One page with its frame. The same path exists in each language of the interface."""
        real = path != "/404.html"
        speak = "".join(
            f'<li><a lang="{o["lang"]}" hreflang="{o["lang"]}" href="{o["prefix"]}{path if real else "/"}"{' aria-current="true"' if o is t else ""}>{e(o["own"])}</a></li>'
            for o in self.texts)
        links = "".join(f'<link rel="alternate" hreflang="{o["lang"]}" href="{ADDRESS}{o["prefix"]}{path}">\n' for o in self.texts)
        links += f'<link rel="alternate" hreflang="x-default" href="{ADDRESS}{self.texts[0]["prefix"]}{path}">\n'
        links += f'<link rel="canonical" href="{ADDRESS}{t["prefix"]}{path}">'
        if not real:
            links = '<meta name="robots" content="noindex">'
        nav = "".join(f'<li><a href="{t["prefix"]}{p}"{' aria-current="page"' if p == path else ""}>{e(t[k])}</a></li>'
                      for p, k in (("/#languages", "nav_languages"), ("/handbook/", "nav_handbook"),
                                   ("/credits/", "nav_credits"), ("/#help", "nav_help")))
        script = f'<script type="module" src="{self.assets["try.js"]}"></script>\n' if 'class="question"' in body else ""
        self.pages[t["prefix"] + path] = f"""\
<!DOCTYPE html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(about)}">
<link rel="icon" href="{self.assets['icon.svg']}" type="image/svg+xml">
<link rel="preload" href="{self.assets['commissioner.woff2']}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{self.assets['style.css']}">
<script src="{self.assets['theme.js']}"></script>
{links}
{script}</head>
<body class="{kind}">
<a class="skip" href="#main">{e(t['skip'])}</a>
<header class="top">
<a class="brand" href="{t['prefix']}/">Language 3.0</a>
<nav class="pages" aria-label="{e(t['menu'])}"><ul>{nav}</ul></nav>
<nav class="speak" aria-label="{e(t['i_speak'])}"><ul>{speak}</ul></nav>
<button type="button" class="theme" title="{e(t['theme'])}" hidden><span class="to-dark">{e(t['theme_dark'])}</span><span class="to-light">{e(t['theme_light'])}</span></button>
</header>
<main id="main">
{body}
</main>
<footer><p>{e(licence or t['footer_licence'])}</p><p>{e(t['footer_privacy'])}{t['space']}<a href="{GITHUB}language3">{e(t['footer_source'])}</a></p></footer>
</body>
</html>
"""

    # The files

    def static(self):
        """Copy the files of site/static. The name has a part of the hash, so a browser can keep the file for ever."""
        self.assets = {}
        files = sorted((p for p in (SITE / "static").rglob("*") if p.is_file()), key=lambda p: p.suffix == ".css")
        for p in files:
            data = p.read_bytes()
            if p.suffix == ".css":
                data = re.sub(r"url\(([\w.-]+)\)", lambda m: f"url({self.assets[m[1]]})", data.decode())
                data = data.encode()
            name = f"/static/{p.stem}.{hashlib.sha256(data).hexdigest()[:10]}{p.suffix}"
            self.assets[p.name] = name
            self.put(name, data)

    def put(self, path, data):
        file = self.out / path.lstrip("/")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data if isinstance(data, bytes) else data.encode())
        self.count += 1

    def write(self):
        if self.out.exists():
            shutil.rmtree(self.out)
        self.static()
        for t in self.texts:
            self.home(t)
            self.handbook(t)
            self.credits(t)
            self.missing(t)
            for target in self.languages:
                self.language(t, target)
        for path, text in self.pages.items():
            self.put(path + ("index.html" if path.endswith("/") else ""), text)
        entries = "".join(
            f"<url><loc>{ADDRESS}{o['prefix']}{path}</loc>"
            + "".join(f'<xhtml:link rel="alternate" hreflang="{a["lang"]}" href="{ADDRESS}{a["prefix"]}{path}"/>' for a in self.texts)
            + "</url>\n" for path in self.pages if path.endswith("/") and not path.startswith(tuple(o["prefix"] + "/" for o in self.texts if o["prefix"]))
            for o in self.texts)
        self.put("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                f'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n{entries}</urlset>\n')
        self.put("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {ADDRESS}/sitemap.xml\n")
        self.put("_headers", HEADERS)


# The browser loads only files of this site. It runs no script and no style that stands in a page.
# With `no-transform`, Cloudflare does not add its script that counts visitors to a page.
HEADERS = """\
/*
  Content-Security-Policy: default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  Strict-Transport-Security: max-age=31536000
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), geolocation=(), microphone=(), payment=(), usb=()
  Cross-Origin-Opener-Policy: same-origin
  Cache-Control: public, max-age=0, must-revalidate, no-transform

/static/*
  ! Cache-Control
  Cache-Control: public, max-age=31536000, immutable
"""

if __name__ == "__main__":
    main()
