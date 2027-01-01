#!/usr/bin/env python3
"""Check the links of the built site: each file, each anchor, each address of the site map. usage: links.py [FOLDER]

The check does not open links to other sites, because their state must not stop a change. It only wants https there.
"""

import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

ADDRESS = "https://language3.tamnd.com"
LIMIT = 100_000  # bytes of a page with its style and script, without the fonts, from the plan of the site
LESSON = 140_000  # the same for an online lesson, which has the complete player. The browser loads the player one time for all lessons.


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.ids, self.parts = [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("href", "src"):
            if key in attrs:
                self.links.append(attrs[key])
                if tag == "script" or attrs.get("rel") == "stylesheet":
                    self.parts.append(attrs[key])


def main(folder="build"):
    root = pathlib.Path(folder).resolve()
    pages = {p: Page(p.read_text(encoding="utf-8")) for p in root.rglob("*.html")}
    faults, links = [], 0

    def find(path):
        file = root / unquote(path).lstrip("/")
        return file / "index.html" if path.endswith("/") else file

    for file, page in pages.items():
        here = file.relative_to(root)
        faults += [f"{here}: the id {i} is there two times" for i in {i for i in page.ids if page.ids.count(i) > 1}]
        for link in page.links:
            links += 1
            url = urlsplit(link.removeprefix(ADDRESS) or "/")
            if url.scheme or url.netloc:
                if url.scheme != "https":
                    faults.append(f"{here}: {link} is not https")
                continue
            target = find(url.path) if url.path else file
            if url.path and not url.path.startswith("/"):
                faults.append(f"{here}: {link} does not start with /")
            elif not target.is_file():
                faults.append(f"{here}: {link} has no file")
            elif url.fragment and url.fragment not in pages[target].ids:
                faults.append(f"{here}: {link} has no such anchor")
        size = file.stat().st_size + sum(find(p).stat().st_size for p in page.parts if find(p).is_file())
        limit = LESSON if here.parts[0] == "learn" and len(here.parts) == 5 else LIMIT
        if size > limit:
            faults.append(f"{here}: the page has {size} bytes, and the limit is {limit}")

    listed = set(re.findall(r"<loc>(.*?)</loc>", (root / "sitemap.xml").read_text(encoding="utf-8")))
    real = {f"{ADDRESS}/{p.relative_to(root).as_posix()}".removesuffix("index.html") for p in pages if p.name != "404.html"}
    faults += [f"sitemap.xml: {x} is only in one of two places: the map or the pages" for x in sorted(listed ^ real)]

    print("\n".join(faults) or f"links: {links} links on {len(pages)} pages are good")
    return 1 if faults or not pages else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
