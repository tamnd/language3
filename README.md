# Language 3.0

The website of Language 3.0, and the place where the work is planned: the milestones and their checklists are issues here.

Language 3.0 is a free and open way to learn a language. It has a path of small units, a handbook that explains the grammar, stories with the same people in each unit, and data that other projects can use. The first languages are Vietnamese, English, Chinese, Japanese, Esperanto, Latin and Neo-Sindarin, for people who speak English, Vietnamese or Chinese.

## State

The site is online at [language3.tamnd.com](https://language3.tamnd.com). It has the way of the units for each language, the books as PDF and EPUB, and the online lessons when [language3-app](https://github.com/tamnd/language3-app) has a release with them. All courses are drafts, because no native reader has read a unit yet. The pages say so.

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
python3 site/build.py                      # writes the pages to the folder build
python3 site/build.py --lessons FOLDER     # the same, with the lessons of a folder on this computer
scripts/ci.sh                              # builds the site and runs all checks
node scripts/pages.mjs --shots /tmp/shots / /vi/learn/ja/   # pictures for a phone and a desktop, light and dark
```

The result is static files: HTML, one style sheet, two small scripts, the fonts and the drawings. The pages work without the scripts, but then the button for the dark theme and the marks for the units that you did are not there. The file `_headers` lets a page load only files of this site, and it blocks scripts and styles that stand in a page.

## The design

The page is white. The names of the languages and the line drawings of the people are the design. There are no boxes, no fields of colour, no round corners and no photos. Colour stands in small places: the name of a language, a link, one button, the units. A button changes the page to dark, and the browser keeps this choice.

The colours and the fonts are in [site/static/tokens.css](site/static/tokens.css). The lessons of language3-app use a copy of this file, so that both look the same. The text has the font Source Sans 3, the titles have Baloo 2, and the words of a person have Playpen Sans. `scripts/fonts.py` makes these files from Google Fonts. For titles in Chinese and Japanese, the build takes only the signs that the pages show, from Noto Sans SC and M PLUS Rounded 1c. All these fonts have the SIL Open Font License. Other Chinese and Japanese text uses the fonts of the device.

The drawings are in `site/pictures/`, each one with a record of its author, its source and its licence. `scripts/pictures.py` copies them from the pictures of the books. The page with the credits shows the records. The site also works when a language has no drawings.

## Put the site online

The job `deploy` of [ci.yml](.github/workflows/ci.yml) runs after each merge to `main`. It takes the files that passed the checks and puts them on Cloudflare as static files. The settings are in [deploy/wrangler.toml](deploy/wrangler.toml). The keys are in the GitHub environment `production`, and only the branch `main` can use them. One deploy runs at a time, and a run with an older commit than `main` puts nothing online. Then `scripts/online.py` compares each file online with the build, and it checks the headers and the page for a wrong address. A page that a reader opens with http goes to https with the script `theme.js`, because Cloudflare has one switch for this for all sites of the domain.

A new release of the books or of the lessons comes to the site without a hand. The file `releases.json` of the site names the two releases that it has. Each hour, [refresh.yml](.github/workflows/refresh.yml) compares it with the newest releases, and it starts `ci.yml` when one is new. You can also start `ci.yml` by hand. When a run on `main` or the refresh fails, `scripts/alarm.sh` opens an issue with the label `kind/ci`, or it writes a comment on the open one, at most one time in 20 hours.

## Where the data comes from

The site has no course text of its own.

- **The courses:** the file [pins.toml](pins.toml) names one commit of [language3-courses](https://github.com/tamnd/language3-courses) and one release of `lhb` from [language3-agent](https://github.com/tamnd/language3-agent) with its SHA-256. To take newer data, change the commit. To try data on your computer, use `python3 site/build.py --courses FOLDER`.
- **The books:** the build reads `books.json` in the newest release of [language3-handbook](https://github.com/tamnd/language3-handbook). The names of the files say the language, the learners and the level, as `vi-from-en-a1`. A name without a level is a book of A1. The build takes the cover and the title from each EPUB and compares the EPUB with its SHA-256. The links go to the files on GitHub.
- **The lessons:** the build takes the file `lessons.tar.gz` from the newest release of [language3-app](https://github.com/tamnd/language3-app). It holds the folder `lessons/`, and `lessons/index.json` in it names each lesson. The page of a language links only the lessons that exist. The other units of the plan have the word "later" and no link. A release without this file gives a site without lessons, and the build says so.

## Add a language

- **A language to learn:** add its folder to language3-courses and change the pin. The site then has a page for it in each language of the interface. Give it a colour in `tokens.css` and a line in `style.css`, or it has the colour of the site. Its drawings are optional.
- **A language of the interface:** copy `site/text/en.toml` to a new file and translate it. The build stops when a line is missing. The course data must have texts for these learners too.

## The checks

- `scripts/links.py`: each internal link and anchor, the site map, and at most 100 KB for a page without its fonts.
- `html-validate`: the HTML of each page.
- `scripts/pages.mjs`: each page in Chrome with the headers of `_headers`. It looks for messages of the browser, loads from other sites, parts that are wider than a small phone, faults that axe finds in light and in dark, and a theme that does not stay. It wants a contrast of 4.5 to 1 for all text. It also follows the way of the units: a unit that waits has no link, and a unit that is done has a mark. Each page of a book and each lesson must have a link from another page. The lessons have their own checks in language3-app, so here only the first and the last lesson of each book open.

## Help

You can help without code. A person who grew up with a language can read one unit in one or two hours. Look at the issues with the label [no-code](https://github.com/tamnd/language3/labels/no-code), and read [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The code is under the MIT licence. The course data is under CC BY-SA 4.0, and it comes from [language3-courses](https://github.com/tamnd/language3-courses/blob/main/LICENSE). For the Neo-Sindarin course this licence covers our own work, and not the words from the works of J.R.R. Tolkien. This course is not official, and the Tolkien Estate has not approved it.
