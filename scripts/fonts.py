#!/usr/bin/env python3
"""Make the fonts of site/static/fonts from the fonts at Google Fonts. usage: uv run --with fonttools==4.63.0 --with brotli scripts/fonts.py

Run it only for new versions or more letters, and commit the files. The signs for Chinese and Japanese titles are not
here: site/build.py takes only the signs that the pages show.
"""

import hashlib
import io
import pathlib
import urllib.parse
import urllib.request

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = pathlib.Path(__file__).resolve().parent.parent / "site/static/fonts"
GOOGLE = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/"
FONTS = {
    "source-sans": ("sourcesans3/SourceSans3[wght].ttf", "042fe2cc0b933e328410d7acbd0aa6a1873dca5aef81875f4bc214b08825c7b9", (400, 700)),
    "baloo": ("baloo2/Baloo2[wght].ttf", "d47a6852548059b1db49a1319d06d499d546c3fa2237cf9eee9c43c8abb025c2", 800),
    "playpen": ("playpensans/PlaypenSans[wght].ttf", "e083f9da8be210e08ea982ab510894641aab37590e70620d6db73f8de881ec4a", 500),
}
# Latin with all its marks, Vietnamese, the signs of sounds, marks to put on a letter, punctuation, arrows, the check mark.
LETTERS = [*range(0x20, 0x250), *range(0x250, 0x2B0), 0x2B0, 0x2B7, 0x2C8, 0x2CC, 0x2D0, *range(0x300, 0x330),
           *range(0x1E00, 0x1F00), *range(0x2010, 0x2028), 0x2030, 0x2039, 0x203A, 0x20AB, 0x20AC, *range(0x2190, 0x2194),
           0x2212, 0x2713, 0x00D7]


def get(path):
    with urllib.request.urlopen(GOOGLE + urllib.parse.quote(path), timeout=120) as r:
        return r.read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (path, sha, weight) in FONTS.items():
        data = get(path)
        if hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit(f"{path} has another sha256")
        whole, fixed = TTFont(io.BytesIO(data), recalcTimestamp=False), io.BytesIO()
        instancer.instantiateVariableFont(whole, {"wght": weight}).save(fixed)
        font = TTFont(fixed, recalcTimestamp=False)
        options = subset.Options(flavor="woff2", layout_features=["kern", "mark", "mkmk", "ccmp", "locl", "liga"], name_IDs=[0, 1, 2, 13, 14])
        cut = subset.Subsetter(options)
        cut.populate(unicodes=LETTERS)
        cut.subset(font)
        font.flavor = "woff2"
        font.save(OUT / f"{name}.woff2")
        (OUT / f"{name}-OFL.txt").write_bytes(get(path.split("/")[0] + "/OFL.txt"))
        print(name, (OUT / f"{name}.woff2").stat().st_size, "bytes", len(font.getBestCmap()), "letters")


if __name__ == "__main__":
    main()
