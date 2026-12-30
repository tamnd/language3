# Language 3.0

The website of Language 3.0, and the place where the work is planned: the milestones and their checklists are issues here.

Language 3.0 is a free and open way to learn a language. It has a path of small units, a handbook that explains the grammar, stories with the same people in each unit, and data that other projects can use. The first languages are Vietnamese, English, Chinese, Japanese, Esperanto, Latin and Neo-Sindarin, for people who speak English, Vietnamese or Chinese.

## State

The site is online at [language3.tamnd.com](https://language3.tamnd.com). No course is open, because no native reader has read a unit yet. The pages say so.

## The repositories

| Repository | Content |
| --- | --- |
| [language3](https://github.com/tamnd/language3) | The website of Language 3.0, and the place where the work is planned |
| [language3-courses](https://github.com/tamnd/language3-courses) | The courses of Language 3.0 as data |
| [language3-handbook](https://github.com/tamnd/language3-handbook) | The books of Language 3.0 |
| [language3-data](https://github.com/tamnd/language3-data) | Open language data of other projects that is under share-alike terms, with its sources, its licences and the scripts that fetch it |
| [language3-agent](https://github.com/tamnd/language3-agent) | The tools of Language 3.0 |
| [language3-app](https://github.com/tamnd/language3-app) | The app of Language 3.0 and its engine |

The plan of the work is in the [milestone issues of tamnd/language3](https://github.com/tamnd/language3/issues?q=is%3Aissue+label%3Akind%2Ftracking).

## Build the site

You need [uv](https://docs.astral.sh/uv/) and Git. The checks also need Node 24 and Google Chrome.

```sh
python3 site/build.py   # writes the pages to the folder build
scripts/ci.sh           # builds the site and runs all checks
node scripts/pages.mjs --shots /tmp/shots / /vi/learn/ja/   # pictures for a phone and a desktop, light and dark
```

The result is static files: HTML, one style sheet, two small scripts and one font. The pages work without the scripts, but then the button for the dark theme is not there. The file `_headers` lets a page load only files of this site, and it blocks scripts and styles that stand in a page.

## The design

The page is white, and the names of the languages are the design. There are no boxes, no lines, no round corners and no pictures. A button changes the page to dark, and the browser keeps this choice. The colours are at the start of [site/static/style.css](site/static/style.css).

The font is [Commissioner](https://github.com/kosbarts/Commissioner). It has the letters of Vietnamese, Esperanto, Latin and Sindarin. Its axis `FLAR` gives the large words their wide ends. The file in this repository has the axes `wght` from 400 to 800 and `FLAR`, and only the Latin letters and the signs of sounds. Chinese and Japanese text uses the fonts of the device.

## Put the site online

The job `deploy` of [ci.yml](.github/workflows/ci.yml) runs after each merge to `main`. It takes the files that passed the checks and puts them on Cloudflare as static files. The settings are in [deploy/wrangler.toml](deploy/wrangler.toml). The keys are in the GitHub environment `production`, and only the branch `main` can use them. Then `scripts/online.py` compares each file online with the build, and it checks the headers and the page for a wrong address. A page that a reader opens with http goes to https with the script `theme.js`, because Cloudflare has one switch for this for all sites of the domain.

## Where the data comes from

The site has no course text of its own. The file [pins.toml](pins.toml) names one commit of [language3-courses](https://github.com/tamnd/language3-courses) and one release of `lhb` from [language3-agent](https://github.com/tamnd/language3-agent) with its SHA-256. The build fetches exactly these two and joins each language with the texts for each group of learners, as `lhb join` does. To take newer data, change the commit in `pins.toml`. To try data on your computer, use `python3 site/build.py --courses FOLDER`.

## Add a language

- **A language to learn:** add its folder to language3-courses and change the pin. The site then has a page for it in each language of the interface, with no change here. The page shows a question when the language has a unit.
- **A language of the interface:** copy `site/text/en.toml` to a new file and translate it. The build stops when a line is missing. The course data must have texts for these learners too.

## The checks

- `scripts/links.py`: each internal link and anchor, the site map, and at most 100 KB for a page without its fonts.
- `html-validate`: the HTML of each page.
- `scripts/pages.mjs`: each page in Chrome with the headers of `_headers`. It looks for messages of the browser, loads from other sites, parts that are wider than a small phone, faults that axe finds in light and in dark, and a theme that does not stay. It also answers a question with and without a script.

## Help

You can help without code. A person who grew up with a language can read one unit in one or two hours. Look at the issues with the label [no-code](https://github.com/tamnd/language3/labels/no-code), and read [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The code is under the MIT licence. The course data is under CC BY-SA 4.0, and it comes from [language3-courses](https://github.com/tamnd/language3-courses/blob/main/LICENSE). For the Neo-Sindarin course this licence covers our own work, and not the words from the works of J.R.R. Tolkien. This course is not official, and the Tolkien Estate has not approved it.
