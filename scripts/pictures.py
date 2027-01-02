#!/usr/bin/env python3
"""Copy the line drawings of the people from the books to the site. usage: uv run --with pyyaml scripts/pictures.py FOLDER

FOLDER has one folder for each language, with `face-NAME.svg` and `body-NAME.svg`, and a record `.yaml` beside each one.
The list says who stands in front: the first person is on the first page, with the face. A language that is not in the list shows the
first three of its people in the order of their names. A drawing that does not exist is no fault, so run this again when new ones come.
"""

import pathlib
import re
import shutil
import sys

import yaml

OUT = pathlib.Path(__file__).resolve().parent.parent / "site/pictures"
PEOPLE = {
    "vi": ("lan", "tu", "anna"),
    "en": ("ruth", "sam", "linh"),
    "zh": ("wang", "xiaolan", "tom"),
    "ja": ("haru", "tanaka", "emma"),
    "eo": ("ana", "petro", "mei"),
    "la": ("albus", "tacita", "felix"),
    "sjn": ("idris", "nora", "owen"),
    "ko": ("nana", "noah", "mai"),
    "es": ("ha", "fermin", "abril"),
    "pt": ("hai", "bia", "raimundo"),
    "it": ("wen", "nico", "vito"),
    "fr": ("vy", "josette", "riri"),
    "de": ("kowalski", "mai", "jana"),
    "hi": ("tara", "nana", "naina"),
    "km": ("ta", "lan", "neary"),
}
KEEP = ("title", "author", "source", "licence", "licence_url", "changes", "alt")


def main(root):
    for folder in sorted(p for p in pathlib.Path(root).iterdir() if p.is_dir()):
        found = sorted(p.stem.removeprefix("body-") for p in folder.glob("body-*.svg"))
        order = [n for n in PEOPLE.get(folder.name, found[:3]) if n in found]
        if folder.name == "all":  # a drawing for all languages has no place on the site
            continue
        out = OUT / folder.name
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        for i, name in enumerate(order, 1):
            for kind in ("face", "body") if i == 1 else ("body",):
                source, target = folder / f"{kind}-{name}", out / f"{kind}-{i}-{name}"
                if not source.with_suffix(".svg").exists():
                    continue
                svg = source.with_suffix(".svg").read_text(encoding="utf-8")
                target.with_suffix(".svg").write_text(re.sub(r"\s+$", "", svg) + "\n", encoding="utf-8")
                data = yaml.safe_load(source.with_suffix(".yaml").read_text(encoding="utf-8"))
                text = yaml.safe_dump({k: data[k] for k in KEEP}, allow_unicode=True, sort_keys=False, width=10_000)
                target.with_suffix(".yaml").write_text(text, encoding="utf-8")
        print(folder.name, sum(p.stat().st_size for p in out.iterdir()), "bytes", *order)


if __name__ == "__main__":
    main(*sys.argv[1:])
