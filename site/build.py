#!/usr/bin/env python3
"""Build the site into the folder `build`. usage: python3 site/build.py [--courses FOLDER] [--lessons FOLDER] [--out FOLDER]

The course data and the program lhb come in the versions of pins.toml. The books come from the newest release of
language3-handbook, and the online lessons from the newest release of language3-app. The script starts itself again
with uv, so that Python 3.14 and its packages are there. With --courses or --lessons it reads a folder on this computer.
"""

import argparse
import hashlib
import html
import io
import json
import os
import pathlib
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from xml.etree import ElementTree

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CACHE = ROOT / ".cache"
ADDRESS = "https://language3.tamnd.com"
AUTHOR = "Duc-Tam Nguyen"
GITHUB = "https://github.com/tamnd/"
PACKAGES = ("pillow==13.0.0", "fonttools==4.63.0", "brotli==1.2.0")
OPEN = ("read", "heard", "tried")
LEVELS = ("f1", "f2", "f3", "f4", "a1", "a2", "b1", "b2", "c1", "c2")
# The languages in the order of the pages. A language that is not here comes at the end.
ORDER = ("en", "zh", "ja", "ko", "es", "pt", "it", "fr", "de", "hi", "vi", "km", "eo", "la", "sjn")
WARN_FILES = 15_000
LICENCES = {"CC-BY-SA-4.0": "CC BY-SA 4.0"}
# The word data that must be credited with a name and a licence. The key is the start of `evidence`.
SOURCES = {"Eldamo": ("https://pfstrack.github.io/eldamo/", "Paul Strack, CC BY 4.0")}
FONTS = (("Source Sans 3", "https://github.com/adobe-fonts/source-sans", "source-sans-OFL.txt"),
         ("Baloo 2", "https://github.com/EkType/Baloo2", "baloo-OFL.txt"),
         ("Playpen Sans", "https://github.com/TypeTogether/Playpen-Sans", "playpen-OFL.txt"),
         ("Noto Sans SC", "https://github.com/notofonts/noto-cjk", "title-zh-OFL.txt"),
         ("M PLUS Rounded 1c", "https://github.com/coz-m/MPLUS_FONTS", "title-ja-OFL.txt"),
         ("Noto Sans KR", "https://github.com/notofonts/noto-cjk", "title-zh-OFL.txt"))
# The fonts for the signs of titles that are not Latin. The site gets only the signs that it shows.
GOOGLE = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/"
SIGNS = {
    "title-zh.woff2": ("notosanssc/NotoSansSC[wght].ttf", "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"),
    "title-ja.woff2": ("mplusrounded1c/MPLUSRounded1c-ExtraBold.ttf", "990f04475a93ef0c7a3fadbaa3307d449172c75ca7c0f9bd754c614b93190e15"),
    "title-ko.woff2": ("notosanskr/NotoSansKR[wght].ttf", "194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252"),
    "title-hi.woff2": ("baloo2/Baloo2[wght].ttf", "d47a6852548059b1db49a1319d06d499d546c3fa2237cf9eee9c43c8abb025c2"),
}


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--courses", type=pathlib.Path)
    args.add_argument("--lessons", type=pathlib.Path)
    args.add_argument("--out", type=pathlib.Path, default=ROOT / "build")
    args = args.parse_args()
    pins = tomllib.loads((ROOT / "pins.toml").read_text(encoding="utf-8"))
    if os.environ.get("LANGUAGE3_SITE") != "1":
        lhb = f"lhb @ {pins['lhb']['wheel']}#sha256={pins['lhb']['sha256']}"
        packages = [x for p in (lhb, *PACKAGES) for x in ("--with", p)]
        command = ["uv", "run", "-q", "--no-project", "--python", "3.14", *packages, "python", *sys.argv]
        os.execvpe("uv", command, {**os.environ, "LANGUAGE3_SITE": "1"})
    folder = args.courses or fetch(**pins["courses"])
    releases = {"handbook": newest("language3-handbook"), "app": newest("language3-app")}
    lessons = args.lessons or fetch_lessons(releases["app"])
    site = Site(folder, pins, args.out.resolve(), releases, Books(releases["handbook"]), lessons)
    site.write()
    print(f"site: {len(site.pages)} pages, {site.count} files in {site.out}, {len(site.lessons)} lessons, "
          f"books {releases['handbook']}")
    if not site.lessons:
        print(f"site: warning: the app {releases['app']} has no lessons.tar.gz, so no unit has a link", file=sys.stderr)
    if site.count > WARN_FILES:
        print(f"site: warning: the free plan holds 20,000 files, and there are {site.count} now", file=sys.stderr)


# What the build takes from other places

def fetch(repository, commit):
    """The files of one commit. Git compares the content with the commit."""
    folder = CACHE / f"courses-{commit}"
    if not (folder / "languages").is_dir():
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)

        def git(*a):
            subprocess.run(["git", "-C", folder, *a], check=True, stdin=subprocess.DEVNULL)

        git("init", "-q")
        git("fetch", "-q", "--depth", "1", repository, commit)
        git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
    return folder


def ask(address, method="GET"):
    request = urllib.request.Request(address, method=method, headers={"User-Agent": "curl/8"})
    return urllib.request.urlopen(request, timeout=120)


def newest(repository):
    """The tag of the newest release. GitHub sends the address `latest` on to it."""
    with ask(f"{GITHUB}{repository}/releases/latest", "HEAD") as answer:
        return urllib.parse.unquote(answer.url.rsplit("/", 1)[1])


def cached(name, address, sha256=None):
    """A file from another place. It must have the SHA-256, when there is one."""
    file = CACHE / name
    if not file.is_file():
        with ask(address) as answer:
            data = answer.read()
        file.parent.mkdir(parents=True, exist_ok=True)
        part = file.with_name(file.name + ".part")
        part.write_bytes(data)
        part.replace(file)
    if sha256 and hashlib.sha256(file.read_bytes()).hexdigest() != sha256:
        file.unlink()
        raise SystemExit(f"{address} does not have the sha256 {sha256}")
    return file


def fetch_lessons(tag):
    """The folder with the online lessons of a release of the app, or None when the release has no lessons."""
    try:
        file = cached(f"app-{tag}/lessons.tar.gz", f"{GITHUB}language3-app/releases/download/{tag}/lessons.tar.gz")
    except urllib.error.HTTPError as problem:
        if problem.code == 404:
            return None
        raise
    folder = file.parent / "files"
    shutil.rmtree(folder, ignore_errors=True)
    with tarfile.open(file) as archive:
        archive.extractall(folder, filter="data")
    return folder / "lessons"


class Books:
    """The books of one release. The record books.json of the release says which books there are."""

    def __init__(self, tag):
        self.tag, self.all = tag, []
        address = f"{GITHUB}language3-handbook/releases/download/{tag}/"
        data = json.loads(cached(f"handbook-{tag}/books.json", address + "books.json").read_text(encoding="utf-8"))
        for name, record in data.get("books", data).items():
            files = {}
            for file, sha256 in record["files"].items():
                kind = file.rsplit(".", 1)[-1]
                here = CACHE / f"handbook-{tag}" / f"{file}.size"  # the size of a PDF without the PDF
                if kind == "epub":
                    size = cached(f"handbook-{tag}/{file}", address + file, sha256).stat().st_size
                elif here.is_file():
                    size = int(here.read_text())
                else:
                    with ask(address + file, "HEAD") as answer:
                        size = int(answer.headers["Content-Length"])
                    here.write_text(str(size))
                files[kind] = (address + file, size)
            pair = re.fullmatch(r"(\w+)-from-(\w+?)(?:-([a-cf][1-4](?:-\d)?))?", name)
            target, learner, level = pair.groups() if pair else (None, name.rsplit("-", 1)[-1], None)
            title, cover = self.read(CACHE / f"handbook-{tag}" / f"{name}.epub") if "epub" in files else (name, None)
            self.all.append({
                "name": name, "title": title, "cover": cover, "files": files, "date": record["date"],
                "target": record.get("target", target), "learner": record.get("learner", learner),
                "level": (record.get("level") or level or "a1").lower(), "read": record.get("state") in OPEN,
                "story": record.get("subtitle", ""),
            })

    def read(self, file):
        """The title of an EPUB and the bytes of its cover."""
        with zipfile.ZipFile(file) as book:
            package = ElementTree.fromstring(book.read("META-INF/container.xml")).find(".//{*}rootfile").get("full-path")
            tree = ElementTree.fromstring(book.read(package))
            title = tree.find(".//{*}title").text
            for item in tree.iterfind(".//{*}manifest/{*}item"):
                if "cover-image" in item.get("properties", "").split():
                    return title, book.read(posixpath.join(posixpath.dirname(package), urllib.parse.unquote(item.get("href"))))
        return title, None

    def of(self, target, learner=None):
        found = [b for b in self.all if b["target"] == target and learner in (None, b["learner"])]
        return sorted(found, key=lambda b: b["level"])


def picture(data, width=480):
    """A small WebP of a picture, with its size in the page."""
    from PIL import Image

    image, out = Image.open(io.BytesIO(data)).convert("RGB"), io.BytesIO()
    image.thumbnail((width, width * 3))
    image.save(out, "WEBP", quality=80, method=6)
    return out.getvalue(), image.size


def signs(name, letters):
    """The font for the titles in one script, with only these signs. The letters of Hindi need the rules of the font."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    path, sha256 = SIGNS[name]
    font = TTFont(cached(f"fonts/{path.split('/')[1]}", GOOGLE + urllib.parse.quote(path), sha256), recalcTimestamp=False)
    options = subset.Options(layout_features=["*"] if name == "title-hi.woff2" else ["kern", "locl"], name_IDs=[0, 1, 2, 13, 14], notdef_outline=True)
    cut = subset.Subsetter(options)
    cut.populate(text="".join(sorted(letters)))
    cut.subset(font)
    if "fvar" in font:
        middle = io.BytesIO()
        instancer.instantiateVariableFont(font, {"wght": 800}).save(middle)
        font = TTFont(middle, recalcTimestamp=False)
    font.flavor, out = "woff2", io.BytesIO()
    font.save(out)
    return out.getvalue()


# Small parts of HTML

def e(text):
    return html.escape(str(text), quote=True)


def size(number):
    return f"{number / 1e6:.1f} MB"


def upper(text):
    return text[:1].upper() + text[1:]


class Site:
    def __init__(self, folder, pins, out, releases, books, lessons):
        from lhb.data import Courses
        import yaml

        self.pins, self.out, self.releases, self.books = pins, out, releases, books
        self.pages, self.count = {}, 0
        self.places = {}  # the languages of the interface that have a path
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
        self.names = {t["code"]: courses.languages[t["code"]]["texts"]["course"].data["names"] for t in self.texts}
        self.new = tomllib.loads((SITE / "new.toml").read_text(encoding="utf-8"))
        found = {b["target"] for b in books.all} - self.languages.keys() - {None}
        for x in sorted(found - self.new.keys()):
            print(f"site: warning: there is a book for {x}, but site/new.toml has no name for it", file=sys.stderr)
        for x in sorted(found):  # a language with books and no course data yet
            self.languages[x] = {"info": self.info(x), "plan": [], "units": {}}
        self.lesson_folder, self.lessons = lessons, {}
        if lessons:
            for x in json.loads((lessons / "index.json").read_text(encoding="utf-8")):
                path = f"/learn/{x['target']}/{x['level'].lower()}/{x['unit']}/"
                if not (lessons / path.lstrip("/") / "index.html").is_file():
                    raise SystemExit(f"lessons/index.json names {path}, and this page is not there")
                self.lessons[x["target"], x["learner"], x["level"].lower(), int(x["unit"])] = {**x, "path": path}
        self.pictures = {}  # the drawings of the people, with their records, for each language that has some
        for file in sorted((SITE / "pictures").rglob("*.yaml")):
            record = yaml.safe_load(file.read_text(encoding="utf-8"))
            kind = file.name.split("-")[0]
            self.pictures.setdefault(file.parent.name, {}).setdefault(kind, []).append({**record, "file": file.with_suffix(".svg")})

    # Facts about a language

    def info(self, target):
        """The record of a language. A language with a book and no course data has only its names, from new.toml."""
        if target in self.languages:
            return self.languages[target]["info"]
        return {"code": target, "script": "", "direction": "ltr", "name": {"own": self.new.get(target, {}).get("own", target)}}

    def name(self, t, target, sentence=False):
        name = self.names[t["code"]].get(target) or self.new.get(target, {}).get(t["code"]) or self.own(target)
        return name[0].lower() + name[1:] if sentence and t["lower_names"] else name

    def own(self, target):
        return self.info(target)["name"]["own"]

    def fill(self, t, key, target, **more):
        name = self.name(t, target, sentence=True)
        return t[key].format(name=name, Name=upper(name), **more)

    def lang(self, target):
        """The value of `lang` for a text in this language. Two scripts of one language need two different fonts."""
        info = self.info(target)
        return f"{info['code']}-{info['script']}" if info["script"] in ("Hans", "Hant") else info["code"]

    def span(self, target, text, tag="span", more=""):
        direction = ' dir="rtl"' if self.info(target)["direction"] == "rtl" else ""
        return f'<{tag} lang="{self.lang(target)}"{direction}{more}>{text}</{tag}>'

    def licence(self, target):
        """The name of the licence that a course has for itself, and the address of its text. The file there can have limits."""
        name = self.languages[target]["info"].get("licence")
        return name and (LICENCES[name], f"{GITHUB}language3-courses/blob/{self.pins['courses']['commit']}/languages/{target}/LICENSE")

    def is_open(self, target):
        """True when a reader or a teacher has read a unit."""
        return any(u["state"] in OPEN for u in self.languages[target]["units"].values())

    def order(self, t):
        """The languages for the readers of a page. Their own language is the last one."""
        place = {x: i for i, x in enumerate(ORDER)}
        rest = sorted((x for x in self.languages if x not in t["first"] and x != t["code"]), key=lambda x: (place.get(x, len(place)), x))
        return [x for x in (*t["first"], *rest, t["code"]) if x in self.languages]

    def units(self, target, learner):
        """The lessons that exist for these learners: {level: {number: lesson}}."""
        out = {}
        for (x, y, level, unit), lesson in sorted(self.lessons.items(), key=lambda p: (LEVELS.index(p[0][2][:2]), p[0])):
            if (x, y) == (target, learner):
                out.setdefault(level, {})[unit] = lesson
        return out

    def levels(self, target, learner):
        """The levels with a book or with lessons for these learners. The level b1 can have the two books b1-1 and b1-2."""
        found = {b["level"] for b in self.books.of(target, learner)} | self.units(target, learner).keys()
        return sorted(found, key=lambda x: (LEVELS.index(x[:2]), x))

    def first(self, target, learner):
        return next((lesson for level in self.units(target, learner).values() for lesson in level.values()), None)

    def link(self, t, lesson):
        return f"{lesson['path']}?from={t['code']}"

    def by(self, t):
        """The line with the author. A line of text does not break in the name."""
        return e(t["by"]).replace("{author}", f'<span class="author">{e(AUTHOR)}</span>')

    def drawing(self, target, kind, i):
        found = self.pictures.get(target, {}).get(kind, [])
        return found[i] if i < len(found) else None

    def draw(self, t, target, kind, i, alt=True):
        p = self.drawing(target, kind, i)
        if not p:
            return ""
        x, y, width, height = re.search(r'viewBox="([^"]+)"', p["file"].read_text(encoding="utf-8"))[1].split()
        text = e(p["alt"].get(t["code"], "")) if alt else ""
        address = self.assets[f"{target}/{p['file'].name}"]
        return f'<img class="{kind}" src="{address}" alt="{text}" width="{float(width):.0f}" height="{float(height):.0f}">'

    # The pages

    def home(self, t):
        code, rows = t["code"], []
        for target in self.order(t):
            name, own = self.name(t, target), self.own(target)
            has = {x[:2] for x in self.levels(target, code)}
            levels = " ".join(x.upper() for x in LEVELS if x in has)
            small = "" if name == own else f"<span>{e(name)}</span> "
            levels = f'<b class="levels">{levels}</b>' if levels else f'<span class="wait">{e(t["later"])}</span>' if target != code else ""
            rows.append(
                f'<li class="of-{target}"><a href="{t["prefix"]}/learn/{target}/"><div class="disc">{self.draw(t, target, "body", 0, False)}</div>'
                f'<div>{self.span(target, e(own), more=' class="name"')}<small>{small}{levels}</small></div></a></li>')
        names = [self.name(t, x, sentence=True) for x in self.order(t) if x != code]
        names = t["list"][1].join([t["list"][0].join(names[:-1]), names[-1]])
        self.page(t, "/", f"{t['title']}: {t['tagline']}", t["home_about"].format(names=names), f"""\
<h1>{e(t['pick_title'])}</h1>
<p class="lead">{e(t['tagline'])}{t["stop"]}{t["space"]}{self.by(t)}</p>
<ul class="names">{"".join(rows)}</ul>""", "home")

    def draft(self, t, target):
        if self.is_open(target):
            return ""
        expert = "_expert" if self.languages[target]["info"].get("read_by") == "expert" else ""
        return f'<p class="draft"><b>{e(t["draft"])}{t["stop"]}</b>{t["space"]}{e(t["draft_text" + expert])}</p>'

    def files(self, t, book):
        what = f'{self.name(t, book["target"])} {book["level"].upper()}' if book["target"] else book["title"]
        return [f'<a class="file" href="{address}"><span class="hear">{e(what)}: </span>{kind.upper()}<small> {size(number)}</small></a> '
                for kind, (address, number) in sorted(book["files"].items(), reverse=True)]

    def level(self, t, level):
        """The level of a book, and its number when the level has two books."""
        level, _, number = level.partition("-")
        return f"<b>{level.upper()}</b>" + (f" <span>{e(t['book_number'].format(n=number))}</span>" if number else "")

    def shelf(self, t, books, tag="h3"):
        """The covers of some books side by side. Each cover opens the PDF."""
        rows = []
        for b in books:
            about = f"<{tag}>{self.level(t, b['level'])}</{tag}>" if b["target"] else ""
            rows.append(f'<li>{self.covered(b, b["files"]["pdf"][0] if "pdf" in b["files"] else None)}{about}{self.under(t, b)}</li>')
        return f'<ul class="shelf">{"".join(rows)}</ul>'

    def covered(self, book, address):
        """The cover as a link. The title below it is the same link for the keyboard and for a screen reader."""
        cover = self.cover(book, lazy=True)
        return f'<a class="cover" href="{address}" tabindex="-1" aria-hidden="true">{cover}</a>' if address and cover else cover

    def under(self, t, book):
        """The story of a book and its files."""
        story = f"<p>{e(book['story'])}</p>" if book["story"] else ""
        return f'{story}<div class="files">{"".join(self.files(t, book))}</div>'

    def books_online(self, t, target):
        """The books of one language with their lessons. Each one opens its page with the units. path.js writes how many are done."""
        rows, units, books = [], self.units(target, t["code"]), {b["level"]: b for b in self.books.of(target, t["code"])}
        for level in self.levels(target, t["code"]):
            book, lessons = books.get(level), units.get(level, {})
            name = self.level(t, level)
            address = f'{t["prefix"]}/learn/{target}/{level}/' if lessons else book["files"].get("pdf", (None,))[0]
            title = f'<h3><a href="{address}">{name}</a></h3>' if lessons else f"<h3>{name}</h3>"
            count = f'<p class="count" data-way="{target}/{level}" data-units="{" ".join(map(str, lessons))}"><b hidden></b> {e(t["units"].format(n=len(lessons)))}</p>' if lessons else ""
            rows.append(f'<li>{self.covered(book, address) if book else ""}{title}{count}{self.under(t, book) if book else ""}</li>')
        return f'<ul class="shelf">{"".join(rows)}</ul>'

    def cover(self, book, alt="", lazy=False):
        if not book["cover"]:
            return ""
        name, width, height = self.covers[book["name"]]
        return f'<img src="{name}" alt="{e(alt)}" width="{width}" height="{height}"{" loading=\"lazy\"" if lazy else ""}>'

    def way(self, t, target, level, lessons):
        """The units of one level as a line down the page. A unit without a lesson has no link."""
        plan = {int(u["id"].rsplit("u", 1)[1]): u for u in self.languages[target]["plan"] if u["id"].rsplit("-", 1)[0] == level}
        rows, waiting = [], [n for n in sorted(plan) if n not in lessons]
        for n, x in sorted(lessons.items()):
            under = " ".join(filter(None, (e(x.get("subtitle") or ""), f'<span class="quiet">{e(t["minutes"].format(n=x["minutes"]))}</span>' if x.get("minutes") else "")))
            rows.append(f'<li class="ready" data-unit="{target}/{level}/{n}"><b class="number">{n}</b><div>'
                        f'<a class="title" href="{self.link(t, x)}">{self.span(target, e(x["title"]))}</a>'
                        f'<p>{under} <span class="done-word" hidden>{e(t["done"])}</span></p></div></li>')
        if waiting and t["code"] == "en":  # the plan has its texts in English only
            rows += [f'<li class="later"><b class="number">{n}</b><p>{e(upper(plan[n]["can_do"]))}'
                     f'{f""" <span class="wait">{e(t["later"])}</span>""" if n == waiting[0] else ""}</p></li>' for n in waiting]
        elif waiting:
            numbers = "".join(f"<b>{n}</b> " for n in waiting[1:])
            rows.append(f'<li class="later"><b class="number">{waiting[0]}</b><p>{numbers}<span class="wait">{e(t["later"])}</span></p></li>')
        return f'<ol class="path">{"".join(rows)}</ol>'

    def language(self, t, target):
        code, own, name = t["code"], self.own(target), self.name(t, target)
        pairs = {b["learner"] for b in self.books.of(target)} | {y for x, y, _, _ in self.lessons if x == target}
        title = upper(self.fill(t, "page_title", target)) if code != target else name
        units = self.units(target, code)
        others = [o for o in self.texts if o is not t and o["code"] in pairs and o["code"] != target]
        links = "".join(f'<li><a lang="{o["lang"]}" hreflang="{o["lang"]}" href="{o["prefix"]}/learn/{target}/">{e(o["own"])}</a></li>' for o in others)
        links = f'<ul class="row">{links}</ul>'
        cast = "".join(self.draw(t, target, "body", i) for i in range(3))
        cast = f'<div class="cast">{cast}</div>' if cast else ""
        if code == target:
            body = f'<header class="start"><div><h1>{self.span(target, e(own))}</h1><p class="about">{e(t["speak_first"])}</p>{links}</div>{cast}</header>'
        else:
            first, books = self.first(target, code), self.books.of(target, code)
            button = f'<a class="button" data-continue="{e(t["continue"])}" href="{self.link(t, first)}">{e(t["start"])}</a>' if first else ""
            ready = f'<p>{e(t["ready_in"])}</p>{links}' if others and not first and not books else ""
            shelf = f'<section class="part"><h2>{e(t["books"])}</h2>{self.books_online(t, target)}</section>' if books or units else ""
            names = {x[:2] for x in self.levels(target, code)}
            rest = " ".join(x.upper() for x in LEVELS if x[0] != "f" and x not in names)
            rest = f'<p class="levels">{rest} <span class="wait">{e(t["later"])}</span></p>' if rest and names else ""
            soon = f'<p class="part quiet">{e(t["online_later"])}</p>' if books and not units else ""
            body = f"""\
<header class="start"><div><h1>{self.span(target, e(own))}</h1><p class="about">{e(title)}</p>{button}{self.draft(t, target)}{ready}</div>
{cast}</header>
{shelf}
{rest}{soon}
<p class="part">{e(self.fill(t, 'help_text', target))} <a href="{GITHUB}language3-courses/labels/lang%2F{target}">{e(t['help_link'])}</a></p>"""
        self.page(t, f"/learn/{target}/", f"{title} | {t['title']}", f"{title}. {t['tagline']}.", f'<div class="of-{target}">{body}</div>',
                  "language", self.licence(target) and self.fill(t, "footer_licence_own", target, licence=self.licence(target)[0]))

    def learn_index(self, t):
        """All languages with lessons for the readers of this page, and the levels of each one. Both come from the lessons."""
        rows = []
        for target in self.order(t):
            levels = self.units(target, t["code"])
            if not levels:
                continue
            name, own = self.name(t, target), self.own(target)
            small = "" if name == own else f' <small lang="{t["lang"]}">{e(name)}</small>'
            links = "".join(f'<li><a href="{t["prefix"]}/learn/{target}/{x}/">{self.level(t, x)}</a></li> ' for x in levels)
            rows.append(f'<li class="of-{target}"><h2><a href="{t["prefix"]}/learn/{target}/">{self.span(target, e(own), more=' class="name"')}</a>{small}</h2>'
                        f'<ul aria-label="{e(name)}">{links}</ul></li>')
        self.page(t, "/learn/", f"{t['learn_online']} | {t['title']}", f"{t['learn_online']}{t['stop']}{t['space']}{t['learn_text']}", f"""\
<h1>{e(t['learn_online'])}</h1>
<p class="lead">{e(t['learn_text'])}</p>
<ul class="all">{"".join(rows)}</ul>""", "online")

    def book(self, t, target, level, lessons):
        """The page of one book online: all its units, and the ways to its other books and its files."""
        code, own, units = t["code"], self.own(target), lessons[t["code"]]
        name = re.sub(r"<[^>]*>", "", self.level(t, level))
        about = f'{upper(self.fill(t, "page_title", target))}, {name}'
        book = next((b for b in self.books.of(target, code) if b["level"] == level), None)
        story = f'<p class="about">{e(book["story"])}</p>' if book and book["story"] else ""
        online = [x for x in self.levels(target, code) if x in self.units(target, code)]
        others = "".join(f'<li><a href="{t["prefix"]}/learn/{target}/{x}/"{' aria-current="page"' if x == level else ""}>{self.level(t, x)}</a></li>' for x in online)
        others = f'<nav aria-label="{e(t["books"])}"><ul class="row">{others}</ul></nav>' if len(online) > 1 else ""
        files = f'<div class="files">{"".join(self.files(t, book))}</div>' if book else ""
        self.page(t, f"/learn/{target}/{level}/", f"{self.name(t, target)} {name} | {t['title']}", f"{about}. {t['units'].format(n=len(units))}.", f"""\
<div class="of-{target}"><header class="start"><div><h1><a href="{t["prefix"]}/learn/{target}/">{self.span(target, e(own))}</a> <small>{self.level(t, level)}</small></h1>{story}
<a class="button" data-continue="{e(t["continue"])}" href="{self.link(t, next(iter(units.values())))}">{e(t["start"])}</a>{files}{others}</div></header>
<div class="part">{self.way(t, target, level, units)}</div></div>""",
                  "language", self.licence(target) and self.fill(t, "footer_licence_own", target, licence=self.licence(target)[0]),
                  [o for o in self.texts if o["code"] in lessons], f"/learn/{target}/")

    def handbook(self, t):
        """The shelf: the covers of all books for the readers of this page, language by language."""
        code, groups, jumps = t["code"], [], []
        for target in self.order(t):
            books = self.books.of(target, code)
            if not books:
                continue
            name, own = self.name(t, target), self.own(target)
            small = "" if name == own else f' <small lang="{t["lang"]}">{e(name)}</small>'
            jumps.append(f'<li class="of-{target}"><a href="#{target}">{self.span(target, e(own))}</a></li>')
            learn = f'<p class="online"><a href="{t["prefix"]}/learn/{target}/">{e(t["learn_online"])}</a></p>' if self.first(target, code) else ""
            groups.append(f'<section class="of-{target}" id="{target}"><h2>{self.span(target, e(own), more=' class="name"')}{small}</h2>{learn}{self.shelf(t, books)}</section>')
        books = self.books.of(None, code)
        if books:
            groups.append(f'<section id="all"><h2>{e(t["books_general"])}</h2>{self.shelf(t, books)}</section>')
        draft = "" if any(b["read"] for b in self.books.all) else f'<p class="draft"><b>{e(t["draft"])}{t["stop"]}</b>{t["space"]}{e(t["handbook_draft"])}</p>'
        tag, date = self.releases["handbook"], max(b["date"] for b in self.books.all)
        self.page(t, "/handbook/", f"{t['handbook_title']} | {t['title']}", t["handbook_text"], f"""\
<h1>{e(t['handbook_title'])}</h1>
<p class="lead">{e(t['handbook_text'])}{t["space"]}{self.by(t)}</p>
<ul class="jumps">{"".join(jumps)}</ul>
<div class="library">{"".join(groups)}</div>
{draft}
<p>{e(t['updated'])} <time datetime="{e(date)}">{e(date)}</time>, <a href="{GITHUB}language3-handbook/releases/tag/{e(tag)}">{e(tag)}</a>. <a href="{GITHUB}language3-handbook/releases">{e(t['releases'])}</a></p>""", "download")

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
        drawn = {}  # the pictures of one author under one licence, with all that was changed in them
        for p in (p for kinds in self.pictures.values() for x in kinds.values() for p in x):
            group = drawn.setdefault((p["title"].split(": ")[0], p["author"], p["source"], p["licence"], p["licence_url"]), ({}, {}))
            group[0][p["title"].split(": ")[-1]] = None
            group[1].update(dict.fromkeys(p["changes"].split("; ")))
        drawn = "".join(f'<li><b>{e(title)}</b>: {e(", ".join(names))}. {f'<a href="{e(source)}">{e(author)}</a>' if source.startswith("https:") else e(author)}, <a href="{e(address)}">{e(licence)}</a>.'
                        f' {e(t["credits_changes"])} <span lang="en">{e("; ".join(changes))}</span>.</li>'
                        for (title, author, source, licence, address), (names, changes) in drawn.items())
        drawn = f"<h2>{e(t['credits_pictures'])}</h2><ul>{drawn}</ul>" if drawn else ""
        fonts = "".join(f'<li><a href="{address}">{name}</a> (<a href="{self.assets[file]}">OFL</a>)</li>' for name, address, file in FONTS)
        commit = self.pins["courses"]["commit"]
        version = self.pins["lhb"]["wheel"].split("/")[-2]
        made = [(t["credits_courses"], f"courses/tree/{commit}", commit[:12]),
                (t["credits_lhb"], f"agent/releases/tag/{version}", version),
                (t["credits_books"], f"handbook/releases/tag/{self.releases['handbook']}", self.releases["handbook"])]
        if self.lessons:
            made.append((t["credits_app"], f"app/releases/tag/{self.releases['app']}", self.releases["app"]))
        made = "".join(f'<li>{e(a)} <a href="{GITHUB}language3-{b}"><code>{e(c)}</code></a></li>' for a, b, c in made)
        self.page(t, "/credits/", f"{t['credits_title']} | {t['title']}", t["credits_licence_text"], f"""\
<h1>{e(t['credits_title'])}</h1>
<h2>{e(t['credits_people'])}</h2>{people}
<h2>{e(t['credits_sources'])}</h2><p>{e(t['credits_sources_text'])}</p>{sources}
<h2>{e(t['credits_made'])}</h2><ul>{made}</ul>
{drawn}
<h2>{e(t['credits_fonts'])}</h2><p>{e(t['credits_fonts_text'])}</p><ul>{fonts}</ul>
<h2>{e(t['credits_licence'])}</h2><p>{e(t['credits_licence_text'])}</p>{own}""")

    def missing(self, t):
        self.page(t, "/404.html", f"{t['missing_title']} | {t['title']}", t["missing_text"], f"""\
<h1>{e(t['missing_title'])}</h1>
<p>{e(t['missing_text'])}</p>
<p><a href="{t['prefix']}/">{e(t['missing_link'])}</a></p>""")

    def page(self, t, path, title, about, body, kind="text", licence=None, texts=None, instead="/"):
        """One page with its frame. The path exists in each language of `texts`. The other languages have the page `instead`."""
        real, texts = path != "/404.html", texts or self.texts
        self.places[path] = texts
        speak = "".join(
            f'<li><a lang="{o["lang"]}" hreflang="{o["lang"]}" href="{o["prefix"]}{path if real and o in texts else instead}"{' aria-current="true"' if o is t else ""}>{e(o["own"])}</a></li>'
            for o in self.texts)
        links = "".join(f'<link rel="alternate" hreflang="{o["lang"]}" href="{ADDRESS}{o["prefix"]}{path}">\n' for o in texts)
        links += f'<link rel="alternate" hreflang="x-default" href="{ADDRESS}{texts[0]["prefix"]}{path}">\n'
        links += f'<link rel="canonical" href="{ADDRESS}{t["prefix"]}{path}">'
        if not real:
            links = '<meta name="robots" content="noindex">'
        def item(p, key):
            return f'<li><a href="{t["prefix"]}{p}"{' aria-current="page"' if p == path else ""}>{e(t[key])}</a></li>'

        nav = (item("/learn/", "nav_learn") if self.lessons else "") + item("/handbook/", "nav_handbook")
        script = f'<script type="module" src="{self.assets["path.js"]}"></script>\n' if "data-continue=" in body else ""
        self.pages[t["prefix"] + path] = f"""\
<!DOCTYPE html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(about)}">
<meta name="author" content="{AUTHOR}">
<link rel="icon" href="{self.assets['icon.svg']}" type="image/svg+xml">
<link rel="preload" href="{self.assets['baloo.woff2']}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{STYLE}">
<script src="{self.assets['theme.js']}"></script>
{links}
{script}</head>
<body class="{kind}">
<a class="skip" href="#main">{e(t['skip'])}</a>
<header class="top">
<a class="brand" href="{t['prefix']}/">Language 3.0</a>
<nav class="pages" aria-label="{e(t['menu'])}"><ul>{nav}</ul></nav>
<nav class="speak" aria-label="{e(t['i_speak'])}"><span>{e(t['i_speak'])}</span><ul>{speak}</ul></nav>
<button type="button" class="theme" title="{e(t['theme'])}" hidden><span class="to-dark">{e(t['theme_dark'])}</span><span class="to-light">{e(t['theme_light'])}</span></button>
</header>
<main id="main">
{body}
</main>
<footer>
<ul>{item("/credits/", "nav_credits")}<li><a href="{GITHUB}language3-courses/labels/no-code">{e(t['help'])}</a></li><li><a href="{GITHUB}language3">{e(t['footer_source'])}</a></li></ul>
<p><b>{e(t['title'])}{t['stop']}</b>{t['space']}{self.by(t)}</p>
<p>{e(licence or t['footer_licence'])}</p><p>{e(t['footer_privacy'])}</p>
</footer>
</body>
</html>
"""

    # The files

    def asset(self, key, name, data):
        """A file with a part of its hash in the name, so that a browser can keep it for ever."""
        stem, dot, end = name.rpartition(".")
        self.assets[key] = f"/static/{stem}.{hashlib.sha256(data).hexdigest()[:10]}.{end}"
        self.put(self.assets[key], data)
        return self.assets[key]

    def static(self):
        self.assets, self.covers = {}, {}
        for p in sorted(p for p in (SITE / "static").rglob("*") if p.is_file() and p.suffix != ".css"):
            self.asset(p.name, p.name, p.read_bytes())
        licence = cached("fonts/notosanssc-OFL.txt", GOOGLE + "notosanssc/OFL.txt").read_text(encoding="utf-8")
        self.asset("title-zh-OFL.txt", "title-zh-OFL.txt", licence.encode())
        owner = "Copyright 2016 The Rounded M+ Project Authors."  # the folder of this font has no file with the licence
        self.asset("title-ja-OFL.txt", "title-ja-OFL.txt", (owner + "\n" + licence.split("\n", 1)[1]).encode())
        for language, kinds in self.pictures.items():
            for p in (p for x in kinds.values() for p in x):
                self.asset(f"{language}/{p['file'].name}", f"{language}-{p['file'].name}", p["file"].read_bytes())
        for b in self.books.all:
            if b["cover"]:
                data, (width, height) = picture(b["cover"])
                self.covers[b["name"]] = (self.asset(f"cover/{b['name']}", f"{b['name']}.webp", data), width, height)

    def style(self):
        """The style comes after the pages, because its fonts have only the signs that stand in the titles of the pages."""
        letters = {name: set() for name in SIGNS}
        for text in self.pages.values():
            for m in re.finditer(r'<(h[1-3])\b.*?</\1>|<(\w+)[^>]*class="(?:name|title|hand)"[^>]*>.*?</\2>', text, re.S):
                for x in re.sub(r"<[^>]*>", "", m[0]):
                    if "\u0900" <= x <= "\u097f":
                        letters["title-hi.woff2"].add(x)
                    elif "\uac00" <= x <= "\ud7a3":
                        letters["title-ko.woff2"].add(x)
                    elif x >= "\u2e80":
                        letters["title-ja.woff2" if 'lang="ja"' in m[0] else "title-zh.woff2"].add(x)
        for name, found in letters.items():
            self.asset(name, name, signs(name, found | {" "}))
        css = "".join((SITE / "static" / x).read_text(encoding="utf-8") for x in ("tokens.css", "style.css"))
        return self.asset("style.css", "style.css", re.sub(r"url\(([\w.-]+)\)", lambda m: f"url({self.assets[m[1]]})", css).encode())

    def learn(self):
        """Copy the lessons of the player. They must not take the place of a page of the site."""
        for file in sorted(p for p in self.lesson_folder.rglob("*") if p.is_file()):
            path = "/" + file.relative_to(self.lesson_folder).as_posix()
            path = "/lessons/index.json" if path == "/index.json" else path
            if (self.out / path.lstrip("/")).exists() or path in ("/_headers", "/sitemap.xml", "/robots.txt", "/releases.json"):
                raise SystemExit(f"the lessons have the file {path}, and the site has it too")
            self.put(path, file.read_bytes())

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
            if self.lessons:
                self.learn_index(t)
            self.handbook(t)
            self.credits(t)
            self.missing(t)
            for target in self.languages:
                self.language(t, target)
        books = {}
        for (target, learner, level, unit), lesson in sorted(self.lessons.items()):
            books.setdefault((target, level), {}).setdefault(learner, {})[unit] = lesson
        for (target, level), lessons in books.items():
            for t in (t for t in self.texts if t["code"] in lessons):
                self.book(t, target, level, lessons)
        style = self.style()
        for path, text in self.pages.items():
            self.put(path + ("index.html" if path.endswith("/") else ""), text.replace(STYLE, style))
        if self.lessons:
            self.learn()
        entries = "".join(
            f"<url><loc>{ADDRESS}{o['prefix']}{path}</loc>"
            + "".join(f'<xhtml:link rel="alternate" hreflang="{a["lang"]}" href="{ADDRESS}{a["prefix"]}{path}"/>' for a in texts)
            + "</url>\n" for path, texts in self.places.items() if path.endswith("/") for o in texts)
        entries += "".join(f"<url><loc>{ADDRESS}{path}</loc></url>\n" for path in sorted({x["path"] for x in self.lessons.values()}))
        self.put("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                f'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n{entries}</urlset>\n')
        self.put("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {ADDRESS}/sitemap.xml\n")
        self.put("releases.json", json.dumps(self.releases) + "\n")
        self.put("_headers", HEADERS)


STYLE = "/static/style.css"  # the pages have this name until the style is there

# The browser loads only files of this site. It runs no script and no style that stands in a page.
# With `no-transform`, Cloudflare does not add its script that counts visitors to a page.
# The names in /static and /lessons change with their bytes, so the browser keeps these files, and Cloudflare sends them in
# a compressed form. Cloudflare gives the rule of a path to the answer 404 too. So a lesson file that is missing for a
# moment must not stay missing: the browser asks again after five minutes. The service worker of the lessons keeps the
# files of a unit on the device, so this costs almost nothing. Two files of the lessons always have the same name.
HEADERS = """\
/*
  Content-Security-Policy: default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self'; media-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  Strict-Transport-Security: max-age=31536000
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), geolocation=(), microphone=(), payment=(), usb=()
  Cross-Origin-Opener-Policy: same-origin
  Cache-Control: public, max-age=0, must-revalidate, no-transform

/static/*
  ! Cache-Control
  Cache-Control: public, max-age=31536000, immutable

/lessons/*
  ! Cache-Control
  Cache-Control: public, max-age=300

/lessons/index.json
  ! Cache-Control
  Cache-Control: public, max-age=0, must-revalidate

/lessons/licences.txt
  ! Cache-Control
  Cache-Control: public, max-age=0, must-revalidate
"""

if __name__ == "__main__":
    main()
